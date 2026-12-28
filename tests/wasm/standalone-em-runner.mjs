/* Shared guest assertions for the extracted full interpreter in Node and browsers. */
function check(ok, message) {
    if (!ok) throw new Error(message);
}

function bytes(base64) {
    return Uint8Array.from(atob(base64), c => c.charCodeAt(0));
}

async function rejected(action, code) {
    try { await action(); }
    catch (error) {
        check(error.code === code, 'expected ' + code + ', got ' + (error.code ?? error.message));
        return error;
    }
    throw new Error('expected rejection: ' + code);
}

async function qualifyStdout(runner, artifact) {
    const ready = [114, 101, 97, 100, 121, 10];
    const same = (a, b) => a.length === b.length && a.every((byte, i) => byte === b[i]);
    const observed = [];
    const stop = new AbortController();
    await rejected(() => runner.run({artifact, args: ['spin']}, {timeoutMs: 10000, signal: stop.signal,
        onStdout(chunk) {
            observed.push(...chunk);
            if (observed.length >= ready.length) stop.abort();
        }}), 'ABORTED');
    check(same(observed, ready), 'the live line must precede cancellation of the running guest');

    const burst = new TextEncoder().encode('ready\n' + 'prelude\n'.repeat(30) + 'ready-after-burst\npartial');
    const observedBurst = [];
    const stopAfterBurst = new AbortController();
    await rejected(() => runner.run({artifact, args: ['burst']}, {timeoutMs: 10000, signal: stopAfterBurst.signal,
        onStdout(chunk) {
            observedBurst.push(...chunk);
            if (observedBurst.length >= burst.length) stopAfterBurst.abort();
        }}), 'ABORTED');
    check(same(observedBurst, burst), 'the running interpreter must flush its tail after the last guest write');

    const observerError = new Error('stop from output observer');
    let failure;
    try {
        await runner.run({artifact, args: ['spin']}, {timeoutMs: 10000, onStdout() { throw observerError; }});
    } catch (error) { failure = error; }
    check(failure === observerError, 'a throwing observer must terminate the worker and reject the run');

    const prefix = [];
    await rejected(() => runner.run({artifact, args: ['flood'], maxOutputBytes: 5},
        {onStdout: bytes => prefix.push(...bytes)}), 'OUTPUT_LIMIT');
    check(same(prefix, ready.slice(0, 5)), 'stdout must flush the accepted prefix before the combined output limit');

    let notifications = 0;
    const streamed = [];
    const result = await runner.run({artifact, args: ['flood']}, {onStdout(chunk) {
        check(chunk instanceof Uint8Array && chunk.length > 0 && chunk.length <= 4096, 'invalid stdout chunk');
        notifications++;
        streamed.push(...chunk);
        chunk.fill(85); // No shared storage with a later notification or the final result.
    }});
    const expected = [...ready, ...new Array(9000).fill(10), 0, 233, 255];
    check(same(streamed, expected) && same(result.stdout, expected), 'ordered stdout bytes differ after recovery');
    check(result.exitCode === 7 && new TextDecoder().decode(result.stderr) === 'diagnostic', 'exit or stderr changed');
    check(notifications < 1000, 'rapid tiny lines must be coalesced');
    await rejected(() => runner.run({artifact}, {onStdout: true}), 'INVALID_REQUEST');

    const timeoutMs = 5000;
    const timedOutPrefix = [];
    const watchdog = new AbortController();
    const timer = setTimeout(() => watchdog.abort(), timeoutMs + 5000);
    try {
        const timeout = await rejected(() => runner.run({artifact, args: ['spin']}, {
            timeoutMs, signal: watchdog.signal, onStdout: chunk => timedOutPrefix.push(...chunk)
        }), 'TIMEOUT');
        check(timeout.name === 'TimeoutError' && same(timedOutPrefix, ready),
            'the host deadline must stop a running guest after delivering its readiness marker');
    } finally {
        clearTimeout(timer);
    }

    const request = {artifact, args: ['read-byte'], instructionLimit: 100000};
    const received = await runner.run({...request, stdin: Uint8Array.of(255)});
    check(received.exitCode === 0 && same(received.stdout, [...ready, 255]) && !received.stderr.length,
        'buffered input must preserve an unsigned byte');
    const eof = await runner.run(request);
    check(eof.exitCode === 4 && same(eof.stdout, ready) && !eof.stderr.length,
        'exhausted buffered input must report EOF');
    return {name: 'live-stdout', stoppedAfter: 'ready\\n', streamedBytes: streamed.length,
        burstBytesBeforeStop: observedBurst.length, notifications, exitCode: result.exitCode,
        limitPrefixBytes: prefix.length, bufferedInputExit: received.exitCode, eofExit: eof.exitCode,
        hostDeadline: {timeoutMs, code: 'TIMEOUT',
            readyHex: timedOutPrefix.map(byte => byte.toString(16).padStart(2, '0')).join('')}};
}

export async function qualifyFileStorage(runner, artifact) {
    const decode = bytes => new TextDecoder().decode(bytes);
    const files = Object.fromEntries(Array.from({length: 128}, (_, index) =>
        [`input-${index}.bin`, new Uint8Array()]));
    for (const [mode, inputs, code] of [
        ['file-count', files, 'FILE_LIMIT'],
        ['file-overflow', {}, 'FILE_LIMIT'],
        ['file-unlinked', {}, 'FILE_LIMIT'],
        ['file-image', {}, 'FILE_PATH'],
    ]) {
        const observed = [];
        await rejected(() => runner.run({artifact, args: [mode], files: inputs},
            {onStdout: bytes => observed.push(...bytes)}), code);
        check(decode(Uint8Array.from(observed)) === 'ready\n', `${mode}: guest continued after its file limit`);
        const recovered = await runner.run({artifact});
        check(recovered.exitCode === 0 && decode(recovered.stdout) === 'ready\n' &&
            Object.keys(recovered.files).length === 0, `${mode}: file limit affected a fresh run`);
    }

    const overwrite = await runner.run({artifact, args: ['file-overwrite']});
    const filled = overwrite.files['large.bin'];
    check(overwrite.exitCode === 0 && decode(overwrite.stdout) === 'ready\ndone\n' &&
        filled?.length === 5 * 1024 * 1024 - 4096 && filled[0] === 66 && filled.at(-1) === 65,
        'the file storage bound must allow overwrites in an existing extent');
    const released = await runner.run({artifact, args: ['file-released']});
    const remaining = released.files['remaining.bin'];
    check(released.exitCode === 0 && decode(released.stdout) === 'ready\ndone\n' &&
        remaining?.length === 3 * 1024 * 1024 && remaining.at(-1) === 67 &&
        Object.keys(released.files).length === 1,
        'closing an unlinked file must return its storage to the run');
    const truncated = await runner.run({artifact, args: ['file-truncated']});
    check(truncated.exitCode === 0 && truncated.files['large.bin']?.length === 0 &&
        truncated.files['remaining.bin']?.length === remaining.length,
        'truncating a file must return its storage to the run');
    return {name: 'file-storage', liveRefusals: 4, overwriteBytes: filled.length,
        releasedBytes: remaining.length, freshRuns: 4};
}

export async function qualify(baseURL, payload) {
    const {createEmRunner} = await import(new URL('em.mjs', baseURL));
    // Exercise the default relative asset URLs from the relocated entry point.
    const runner = createEmRunner({expectedManifestSha256: payload.manifestSha256});
    if (runner.sessionCapabilities) {
        const {version, stdin, files} = runner.sessionCapabilities;
        check(version === 1 && stdin === 'buffered-eof' && files === 'bounded',
            'unexpected standalone session capabilities');
    }
    const controls = [];
    const images = Object.fromEntries(payload.cases.map(item => [item.id, bytes(item.image)]));
    const decode = data => new TextDecoder('utf-8', {fatal: true}).decode(data);
    const sentinel = Uint8Array.of(0, 127, 128, 255);
    async function execute(item, withFile = false) {
        const result = await runner.run({artifact: images[item.id], args: item.args, clockMs: item.clockMs,
            files: withFile ? {'sentinel.bin': sentinel} : {}});
        check(result.exitCode === item.exitCode, item.id + ': exit was ' + result.exitCode);
        check(result.stdout instanceof Uint8Array && decode(result.stdout) === item.stdout,
            item.model + ': unexpected console output');
        check(result.stderr instanceof Uint8Array && result.stderr.length === 0, item.model + ': unexpected stderr');
        check(result.model === item.model && result.target === item.model, item.model + ': wrong model or target');
        check(result.manifestSha256 === payload.manifestSha256
            && result.runner.moduleSha256 === payload.moduleSha256
            && result.runner.wasmSha256 === payload.wasmSha256, 'unexpected runtime identity');
        check(JSON.stringify(result.source) === JSON.stringify(payload.source), 'unexpected runtime source');
        const filesHex = Object.fromEntries(Object.entries(result.files).map(([name, data]) => {
            check(data instanceof Uint8Array, 'unexpected file representation for ' + name);
            return [name, Array.from(data, byte => byte.toString(16).padStart(2, '0')).join('')];
        }));
        const expectedFiles = withFile ? {'sentinel.bin': '007f80ff'} : item.filesHex;
        check(Object.keys(filesHex).length === Object.keys(expectedFiles).length
            && Object.entries(expectedFiles).every(([name, value]) => filesHex[name] === value),
            item.id + ': incorrect guest file names or contents');
        return {id: item.id, model: result.model, imageSha256: item.imageSha256, exitCode: result.exitCode,
            stdout: decode(result.stdout), stderr: decode(result.stderr), files: Object.keys(filesHex), filesHex};
    }

    try {
        const runs = [];
        for (const item of payload.cases) runs.push(await execute(item));
        if (images['stream-io']) {
            controls.push(await qualifyStdout(runner, images['stream-io']));
            controls.push(await qualifyFileStorage(runner, images['stream-io']));
        }
        const original = images.em44;
        const unsupported = original.slice();
        unsupported[8] = 2; // EM24 word/pointer pair.
        const badVersion = original.slice();
        badVersion[6] = 2;
        for (const [name, artifact, code] of [
            ['truncated-header', original.subarray(0, 16), 'INVALID_REQUEST'],
            ['unsupported-version', badVersion, 'UNSUPPORTED_IMAGE_VERSION'],
            ['unsupported-em24', unsupported, 'UNSUPPORTED_OPTION'],
        ]) {
            await rejected(() => runner.run({artifact}), code);
            controls.push({name, code});
        }
        const stop = await rejected(() => runner.run({artifact: original, instructionLimit: 1}), 'INSTRUCTION_LIMIT');
        check(stop.exitCode === 152 && stop.instructionsExecuted === 1 && Number.isSafeInteger(stop.nextPC)
            && stop.nextPC >= 0 && stop.stdout instanceof Uint8Array && stop.stdout.length === 0,
            'incorrect instruction stop context');
        const diagnostic = decode(stop.stderr);
        check(diagnostic.endsWith('instruction limit of 1 exceeded (1 executed, next EM PC ' + stop.nextPC + ')\n'),
            'incorrect instruction stop diagnostic: ' + diagnostic);
        controls.push({name: 'instruction-limit', code: stop.code, exitCode: stop.exitCode,
            instructionsExecuted: stop.instructionsExecuted, nextPC: stop.nextPC, stderr: diagnostic});
        const sameImage = payload.cases.find(item => item.id === 'em44');
        runs.push(await execute(sameImage, true), await execute(sameImage));
        return {runs, controls, sessionCapabilities: runner.sessionCapabilities};
    } finally {
        runner.dispose();
    }
}

async function compileStdoutFixture(compiler) {
    const {readFile} = await import('node:fs/promises');
    const source = await readFile(new URL('em44-stdout.c', import.meta.url));
    const {artifact} = await compiler.compile({language: 'c', target: 'em44', optimize: 0, files: {'stream.c': source}});
    return {source, artifact};
}

export async function qualifyPackagedStdout(compiler, baseURL) {
    const {artifact} = await compileStdoutFixture(compiler);
    const {createEmRunner} = await import(new URL('em.mjs', baseURL));
    const runner = createEmRunner();
    try {
        const stdout = await qualifyStdout(runner, artifact);
        return {...stdout, fileStorage: await qualifyFileStorage(runner, artifact)};
    } finally {
        runner.dispose();
    }
}

async function nodeMain() {
    const {pathToFileURL} = await import('node:url');
    const {readFile, writeFile} = await import('node:fs/promises');
    const {resolve} = await import('node:path');
    const [action, packageDir, jsonFile] = process.argv.slice(2);
    const baseURL = pathToFileURL(resolve(packageDir) + '/');
    if (action === 'fixtures' || action === 'fixtures-with-host-io') {
        const {createCompiler} = await import(new URL('ack.mjs', baseURL));
        const compiler = createCompiler();
        try {
            const cases = [];
            const {createHash} = await import('node:crypto');
            const record = (id, model, source, artifact, args, exitCode, stdout, filesHex, clockMs) => {
                const image = Buffer.from(artifact);
                cases.push({id, model, args, exitCode, stdout, filesHex, clockMs,
                    sourceSha256: createHash('sha256').update(source).digest('hex'),
                    imageSha256: createHash('sha256').update(image).digest('hex'), image: image.toString('base64')});
            };
            for (const [model, name] of [['em22', 'program22'], ['em44', 'program']]) {
                const fixture = suffix => new URL('../external-em/' + name + suffix, import.meta.url);
                const source = await readFile(fixture('.e'));
                const result = await compiler.compile({language: 'em', model, target: model,
                    runtime: 'c', optimize: 0, files: {[name + '.e']: source}});
                record(model, model, source, result.artifact, [], 42, await readFile(fixture('.stdout'), 'utf8'), {});
            }
            if (action === 'fixtures-with-host-io') {
                const source = await readFile(new URL('../int/host.c', import.meta.url));
                const result = await compiler.compile({language: 'c', target: 'em44', optimize: 0, files: {'host.c': source}});
                record('host-io', 'em44', source, result.artifact, ['marker', 'host.bin'], 0,
                    'argv=marker\nfile=4 bytes\ndouble=3.375\nsigned=-2147483648\nunsigned=4294967295\n',
                    {'host.bin': '4100420a'});
                const stream = await compileStdoutFixture(compiler);
                record('stream-io', 'em44', stream.source, stream.artifact, [], 0, 'ready\n', {});
                const clock = await readFile(new URL('../int/fixed-clock.c', import.meta.url));
                for (const [model, clockMs, expected] of [
                    ['em22', 0, '0.000'],
                    ['em44', 2147483647999, '2147483647.999'],
                ]) {
                    const {artifact} = await compiler.compile({language: 'c', target: model, optimize: 0,
                        files: {'fixed-clock.c': clock}});
                    record(`fixed-clock-${model}`, model, clock, artifact, [], 0, expected + '\n', {}, clockMs);
                }
            }
            await writeFile(jsonFile, JSON.stringify(cases));
        } finally { compiler.dispose(); }
    } else if (action === 'run') {
        const result = await qualify(baseURL, JSON.parse(await readFile(jsonFile, 'utf8')));
        console.log(JSON.stringify({...result, version: process.versions.node}));
    } else throw new Error('expected fixtures or run');
}

if (typeof process !== 'undefined' && process.versions?.node && process.argv[1]) {
    const {pathToFileURL} = await import('node:url');
    if (import.meta.url === pathToFileURL(process.argv[1]).href) await nodeMain();
}
