/* Compare actual native and wasm32 Occam frontends, including failed inputs. */
import {createHash} from 'node:crypto';
import {mkdir, readFile, writeFile} from 'node:fs/promises';
import {dirname, resolve, sep} from 'node:path';
import {spawnSync} from 'node:child_process';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {isMainThread, parentPort, Worker, workerData} from 'node:worker_threads';

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const check = (condition, message) => { if (!condition) throw new Error(message); };
const CLI = ['-Vw4p4l4', 'input.ocm'];
const TIMEOUT_MS = 15000;
const OUTPUT_LIMIT = 1024 * 1024;
const commandFor = (fixture, host) => [...(fixture[host + 'Flags'] ?? []),
    fixture.model ?? CLI[0], fixture.sourceName ?? CLI[1]];

async function stage() {
    const {fixture, moduleURL, wasmBytes} = workerData;
    const input = new TextEncoder().encode(fixture.wasmSource ?? fixture.source);
    const stdout = [], stderr = [];
    let position = 0, captured = 0, aborted = false, exitCode = null, crash = null;
    const capture = destination => byte => {
        if (byte == null) return;
        check(++captured <= OUTPUT_LIMIT, 'Occam frontend output limit exceeded');
        destination.push(byte);
    };
    const text = destination => value => {
        for (const byte of new TextEncoder().encode(String(value) + '\n')) capture(destination)(byte);
    };
    try {
        const {default: factory} = await import(moduleURL);
        const module = await factory({noInitialRun: true, thisProgram: 'em_occam', wasmBinary: wasmBytes,
            stdin: () => position < input.length ? input[position++] : null,
            stdout: capture(stdout), stderr: capture(stderr),
            print: text(stdout), printErr: text(stderr), onAbort() { aborted = true; },
            preRun: [instance => {
                instance.FS.mkdir('/work'); instance.FS.chdir('/work');
                instance.FS.writeFile('input.ocm', input);
            }],
        });
        try { exitCode = module.callMain(commandFor(fixture, 'wasm')); }
        catch (error) {
            if (error?.name === 'ExitStatus' && Number.isInteger(error.status)) exitCode = error.status;
            else throw error;
        }
    } catch (error) { crash = {name: error.name, message: error.message}; }
    parentPort.postMessage({exitCode, aborted, crash,
        stdout: Uint8Array.from(stdout), stderr: new TextDecoder().decode(Uint8Array.from(stderr))});
}

async function boundedStage(data) {
    return await new Promise(resolveResult => {
        const worker = new Worker(new URL(import.meta.url), {workerData: data, execArgv: [],
            stdout: true, stderr: true,
            resourceLimits: {maxOldGenerationSizeMb: 128, maxYoungGenerationSizeMb: 32, stackSizeMb: 8}});
        let settled = false, uncaptured = 0, workerStdout = '', workerStderr = '';
        const finish = async result => {
            if (settled) return;
            settled = true; clearTimeout(timer); await worker.terminate();
            resolveResult({...result, workerStdout, workerStderr});
        };
        const timer = setTimeout(() => void finish({timedOut: true}), TIMEOUT_MS);
        const capture = (bytes, isError) => {
            uncaptured += bytes.length;
            if (uncaptured > OUTPUT_LIMIT) void finish({outputLimited: true});
            else if (isError) workerStderr += bytes.toString();
            else workerStdout += bytes.toString();
        };
        worker.stdout.on('data', bytes => capture(bytes, false));
        worker.stderr.on('data', bytes => capture(bytes, true));
        worker.on('message', value => void finish({timedOut: false, ...value}));
        worker.on('error', error => void finish({timedOut: false, crash: {name: error.name, message: error.message}}));
        worker.on('exit', code => {
            if (!settled) void finish({timedOut: false,
                crash: {name: 'WorkerExit', message: `Worker exited without a stage result (${code})`}});
        });
    });
}

async function main() {
    const args = {};
    for (let i = 2; i < process.argv.length; i += 2) {
        check(['--package', '--native-occam', '--output'].includes(process.argv[i])
            && process.argv[i + 1] && !Object.hasOwn(args, process.argv[i]),
            'usage: occam-host.mjs --package DIR --native-occam FILE --output DIR');
        args[process.argv[i]] = resolve(process.argv[i + 1]);
    }
    check(Object.keys(args).length === 3, 'all three arguments are required');
    const packagePath = args['--package'], output = args['--output'];
    check(output !== packagePath && !output.startsWith(packagePath + sep), 'output must be outside the package');
    await mkdir(output, {recursive: true});
    const wasmPath = resolve(packagePath, 'stage-occam.wasm');
    const modulePath = resolve(packagePath, 'stage-occam.mjs');
    const source = name => readFile(new URL(name, import.meta.url), 'utf8');
    const inputs = new Map();
    const snapshot = async path => {
        const bytes = await readFile(path); inputs.set(path, hash(bytes)); return bytes;
    };
    const nativeRoot = dirname(dirname(dirname(args['--native-occam'])));
    const cppPath = resolve(nativeRoot, 'lib/ack/cpp.ansi');
    const includePath = resolve(nativeRoot, 'share/ack/include/occam/dec.ocm');
    const canonicalSource = await source('../occam/channels.ocm');
    const cppDirectory = resolve(output, 'canonical-preprocessing');
    await mkdir(cppDirectory, {recursive: true});
    await writeFile(resolve(cppDirectory, 'input.ocm'), canonicalSource);
    const cppCommand = ['-I' + dirname(includePath), 'input.ocm'];
    const cppSha256 = hash(await snapshot(cppPath));
    const includeSha256 = hash(await snapshot(includePath));
    const cpp = spawnSync(cppPath, cppCommand, {cwd: cppDirectory, timeout: TIMEOUT_MS,
        killSignal: 'SIGKILL', maxBuffer: OUTPUT_LIMIT});
    check(!cpp.error && !cpp.signal && cpp.status === 0 && cpp.stderr?.length === 0,
        'Canonical Occam preprocessing failed: ' + (cpp.error?.message ?? cpp.stderr?.toString()));
    const preprocessed = cpp.stdout.toString();
    check(preprocessed.includes('"' + includePath + '"'), 'Canonical CPP output omitted installed dec.ocm');
    // The full driver uses host installation paths and /ack in Wasm. Change
    // only CPP line-marker paths, preserving every token and user filename.
    const wasmPreprocessed = preprocessed.replace(/^(#\s+\d+\s+")([^"\n]+)("[^\n]*)$/gm,
        (_, before, path, after) => before + (path.startsWith(nativeRoot + '/')
            ? '/ack/' + path.slice(nativeRoot.length + 1) : path) + after);
    check(wasmPreprocessed !== preprocessed && wasmPreprocessed.includes('"/ack/share/ack/include/occam/dec.ocm"'),
        'Canonical Wasm CPP path derivation did not apply');
    const preprocessor = {command: [cppPath, ...cppCommand], sourceSha256: hash(canonicalSource),
        binarySha256: cppSha256, includeSha256,
        nativeOutputSha256: hash(preprocessed), wasmOutputSha256: hash(wasmPreprocessed)};
    const cases = [
        {id: 'hello', source: await source('../occam/hello.ocm')},
        {id: 'byte-width-em22', model: '-Vw2p2l4', source: await source('../occam/byte-width.ocm')},
        {id: 'arrays-em22', model: '-Vw2p2l4', source: await source('../occam/arrays.ocm')},
        {id: 'signed-width-boundaries-em22', model: '-Vw2p2l4', source: await source('./occam/frontend-integers.ocm')},
        {id: 'nested-par-alt-channels-em22', model: '-Vw2p2l4', source: await source('./occam/frontend-channels.ocm')},

        {id: 'signed-width-boundaries', source: await source('./occam/frontend-integers.ocm')},
        {id: 'arrays-and-strings', source: await source('../occam/arrays.ocm')},
        {id: 'nested-par-alt-channels', source: await source('./occam/frontend-channels.ocm')},
        ...[false, true].map(trailing => ({id: 'canonical-preprocessed-channels' + (trailing ? '-trailing-prefix' : ''),
            source: preprocessed, wasmSource: wasmPreprocessed,
            nativeFlags: ['-R' + nativeRoot + (trailing ? '/' : '')],
            wasmFlags: ['-R/ack' + (trailing ? '/' : '')],
            emittedNames: ['share/ack/include/occam/dec.ocm', 'input.ocm'],
            excludedNames: [nativeRoot + '/', '/ack/share/ack/']})),
        {id: 'installation-prefix-boundary', source: 'output ! \'B\'\n', sourceName: '/ackother/user.ocm',
            nativeFlags: ['-R/ack'], wasmFlags: ['-R/ack'], emittedNames: ['/ackother/user.ocm']},
        {id: 'relative-user-source-path', source: 'output ! \'U\'\n', sourceName: 'nested/source.ocm',
            nativeFlags: ['-R/ack'], wasmFlags: ['-R/ack'], emittedNames: ['nested/source.ocm']},
        {id: 'leading-zero-boundaries', source: 'var minimum, maximum:\nseq\n'
            + '    minimum:=-0002147483648\n    maximum:=0002147483647\n'
            + '    output ! minimum; maximum; #00000000ffffffff\n'},
        {id: 'invalid-syntax', diagnostic: 'syntax error', source: 'output ! (\n'},
        {id: 'decimal-positive-out-of-range', diagnostic: 'decimal integer literal out of 32-bit range',
            source: 'output ! 2147483648\n'},
        {id: 'decimal-negative-out-of-range', diagnostic: 'decimal integer literal out of 32-bit range',
            source: 'output ! (-2147483649)\n'},
        {id: 'decimal-too-wide', diagnostic: 'decimal integer literal out of 32-bit range',
            source: 'output ! 18446744073709551616\n'},
        {id: 'hexadecimal-out-of-range', diagnostic: 'hexadecimal integer literal out of 32-bit range',
            source: 'output ! #100000000\n'},
        {id: 'hexadecimal-too-wide', diagnostic: 'hexadecimal integer literal out of 32-bit range',
            source: 'output ! #ffffffffffffffff\n'},
    ];
    const report = {schemaVersion: 1, status: 'failed', scope: 'Native/wasm32 Occam frontend compact-EM byte '
        + 'equality and normal diagnostic rejection; target execution is qualified separately.',
        node: process.version, command: ['em_occam', ...CLI], timeoutMs: TIMEOUT_MS,
        outputLimitBytes: OUTPUT_LIMIT, preprocessor, cases: []};
    try {
        const wasm = await snapshot(wasmPath), module = await snapshot(modulePath);
        report.nativeFrontendSha256 = hash(await snapshot(args['--native-occam']));
        report.moduleSha256 = hash(module); report.wasmSha256 = hash(wasm);
        report.harnessSha256 = hash(await snapshot(fileURLToPath(import.meta.url)));
        try {
            const bytes = await snapshot(resolve(packagePath, 'manifest.json'));
            const manifest = JSON.parse(bytes);
            const entry = manifest.stages?.['/ack/lib/ack/em_occam'];
            check(entry?.module === 'stage-occam.mjs' && entry?.wasm === 'stage-occam.wasm',
                'Manifest does not identify the expected Occam stage');
            for (const [path, content] of [['stage-occam.mjs', module], ['stage-occam.wasm', wasm]]) {
                const matches = manifest.files.filter(file => file.path === path);
                check(matches.length === 1 && matches[0].bytes === content.length
                    && matches[0].sha256 === hash(content), 'Package asset differs from manifest: ' + path);
            }
            report.manifestSha256 = hash(bytes); report.compilerSource = manifest.source;
        } catch (error) {
            if (error.code !== 'ENOENT') throw error;
            report.standaloneStage = true;
        }
        for (const fixture of cases) {
            const directory = resolve(output, fixture.id);
            await mkdir(directory, {recursive: true});
            await writeFile(resolve(directory, 'input.ocm'), fixture.source);
            if (fixture.wasmSource) await writeFile(resolve(directory, 'wasm-input.ocm'), fixture.wasmSource);
            const nativeCommand = commandFor(fixture, 'native');
            const native = spawnSync(args['--native-occam'], nativeCommand, {cwd: directory, input: fixture.source,
                timeout: TIMEOUT_MS, killSignal: 'SIGKILL', maxBuffer: OUTPUT_LIMIT});
            const hosted = await boundedStage({fixture, wasmBytes: wasm, moduleURL: pathToFileURL(modulePath).href});
            const nativeOutput = native.stdout ?? Buffer.alloc(0), hostedOutput = Buffer.from(hosted.stdout ?? []);
            await writeFile(resolve(directory, 'native.k'), nativeOutput);
            await writeFile(resolve(directory, 'wasm.k'), hostedOutput);
            const nativeDiagnostics = native.stderr?.toString() ?? '';
            const wasmDiagnostics = (hosted.stderr ?? '') + (hosted.workerStdout ?? '') + (hosted.workerStderr ?? '');
            const healthy = !native.error && !native.signal && Number.isInteger(native.status)
                && !hosted.timedOut && !hosted.outputLimited && !hosted.aborted && !hosted.crash
                && Number.isInteger(hosted.exitCode)
                && !/out of memory|aborted|unreachable|runtimeerror|internal error/i.test(wasmDiagnostics);
            const same = nativeOutput.equals(hostedOutput);
            const namesPreserved = (fixture.emittedNames ?? []).every(name => nativeOutput.includes(Buffer.from(name)))
                && (fixture.excludedNames ?? []).every(name => !nativeOutput.includes(Buffer.from(name)));
            const passed = healthy && (fixture.diagnostic
                ? native.status > 0 && native.status < 128 && hosted.exitCode > 0 && hosted.exitCode < 128
                    && nativeDiagnostics.includes(fixture.diagnostic) && wasmDiagnostics.includes(fixture.diagnostic)
                : native.status === 0 && hosted.exitCode === 0 && nativeOutput.length > 0 && same && namesPreserved
                    && nativeDiagnostics === '' && wasmDiagnostics === '');
            report.cases.push({id: fixture.id, passed, rejected: !!fixture.diagnostic,
                source: fixture.source, sourceSha256: hash(fixture.source), expectedDiagnostic: fixture.diagnostic,
                wasmSourceSha256: hash(fixture.wasmSource ?? fixture.source),
                nativeCommand, wasmCommand: commandFor(fixture, 'wasm'), namesPreserved,
                nativeExit: native.status, nativeSignal: native.signal, nativeError: native.error?.message,
                nativeStderr: nativeDiagnostics, wasmExit: hosted.exitCode, wasmCrash: hosted.crash,
                wasmAborted: hosted.aborted, wasmTimedOut: hosted.timedOut, wasmOutputLimited: hosted.outputLimited,
                wasmStderr: wasmDiagnostics, nativeBytes: nativeOutput.length, wasmBytes: hostedOutput.length,
                nativeSha256: hash(nativeOutput), wasmSha256: hash(hostedOutput), identicalCompactEM: same});
        }
        for (const [path, expected] of inputs) check(hash(await readFile(path)) === expected,
            'Qualification input changed during execution: ' + path);
        report.status = report.cases.every(row => row.passed) ? 'passed' : 'failed';
    } catch (error) { report.error = {name: error.name, message: error.message}; }
    await writeFile(resolve(output, 'qualification.json'), JSON.stringify(report, null, 2) + '\n');
    check(report.status === 'passed', 'Occam frontend controls failed: ' + resolve(output, 'qualification.json'));
    console.log('Occam native/wasm frontend: ' + report.cases.length + ' controls passed');
}

if (isMainThread) await main();
else await stage();
