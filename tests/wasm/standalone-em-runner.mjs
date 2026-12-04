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

export async function qualify(baseURL, payload) {
    const {createEmRunner} = await import(new URL('em.mjs', baseURL));
    // Exercise the default relative asset URLs from the relocated entry point.
    const runner = createEmRunner();
    const controls = [];
    const images = Object.fromEntries(payload.cases.map(item => [item.model, bytes(item.image)]));
    const decode = data => new TextDecoder('utf-8', {fatal: true}).decode(data);
    const sentinel = Uint8Array.of(0, 127, 128, 255);
    async function execute(item, withFile = false) {
        const result = await runner.run({artifact: images[item.model],
            files: withFile ? {'sentinel.bin': sentinel} : {}});
        check(result.exitCode === 42, item.model + ': exit was ' + result.exitCode);
        check(result.stdout instanceof Uint8Array && decode(result.stdout) === item.stdout,
            item.model + ': unexpected console output');
        check(result.stderr instanceof Uint8Array && result.stderr.length === 0, item.model + ': unexpected stderr');
        check(result.model === item.model && result.target === item.model, item.model + ': wrong model or target');
        check(result.manifestSha256 === payload.manifestSha256
            && result.runner.moduleSha256 === payload.moduleSha256
            && result.runner.wasmSha256 === payload.wasmSha256, 'unexpected runtime identity');
        check(JSON.stringify(result.source) === JSON.stringify(payload.source), 'unexpected runtime source');
        const fileNames = Object.keys(result.files);
        if (withFile) {
            const data = result.files['sentinel.bin'];
            check(fileNames.length === 1 && data instanceof Uint8Array && data.length === sentinel.length
                && sentinel.every((byte, i) => data[i] === byte), 'sentinel did not round-trip');
        } else check(fileNames.length === 0, 'unexpected guest files');
        return {model: result.model, imageSha256: item.imageSha256, exitCode: result.exitCode,
            stdout: decode(result.stdout), stderr: decode(result.stderr), files: fileNames};
    }

    try {
        const runs = [];
        for (const item of payload.cases) runs.push(await execute(item));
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
        const sameImage = payload.cases.find(item => item.model === 'em44');
        runs.push(await execute(sameImage, true), await execute(sameImage));
        return {runs, controls};
    } finally {
        runner.dispose();
    }
}

if (typeof process !== 'undefined' && process.versions?.node) {
    const {pathToFileURL} = await import('node:url');
    const {readFile, writeFile} = await import('node:fs/promises');
    const {resolve} = await import('node:path');
    const [action, packageDir, jsonFile] = process.argv.slice(2);
    const baseURL = pathToFileURL(resolve(packageDir) + '/');
    if (action === 'fixtures') {
        const {createCompiler} = await import(new URL('ack.mjs', baseURL));
        const compiler = createCompiler();
        try {
            const cases = [];
            const {createHash} = await import('node:crypto');
            for (const [model, name] of [['em22', 'program22'], ['em44', 'program']]) {
                const fixture = suffix => new URL('../external-em/' + name + suffix, import.meta.url);
                const source = await readFile(fixture('.e'));
                const result = await compiler.compile({language: 'em', model, target: model,
                    runtime: 'c', optimize: 0, files: {[name + '.e']: source}});
                const image = Buffer.from(result.artifact);
                cases.push({model, sourceSha256: createHash('sha256').update(source).digest('hex'),
                    imageSha256: createHash('sha256').update(image).digest('hex'), image: image.toString('base64'),
                    stdout: await readFile(fixture('.stdout'), 'utf8')});
            }
            await writeFile(jsonFile, JSON.stringify(cases));
        } finally { compiler.dispose(); }
    } else if (action === 'run') {
        const result = await qualify(baseURL, JSON.parse(await readFile(jsonFile, 'utf8')));
        console.log(JSON.stringify({...result, version: process.versions.node}));
    } else throw new Error('expected fixtures or run');
}
