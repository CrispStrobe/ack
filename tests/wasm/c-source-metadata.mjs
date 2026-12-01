/* Replay retained native C frontend cases through the actual packaged Wasm stage. */
import {createHash} from 'node:crypto';
import {mkdir, readFile, writeFile} from 'node:fs/promises';
import {dirname, posix, resolve, sep} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {isMainThread, parentPort, Worker, workerData} from 'node:worker_threads';

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const TIMEOUT = 15000, DIAGNOSTIC_LIMIT = 65536;
function check(condition, message) { if (!condition) throw new Error(message); }
function relativePath(path) {
    check(typeof path === 'string' && path.length > 0 && !/[:\\\0]/.test(path)
        && !path.split('/').some(part => ['', '.', '..'].includes(part)), 'Invalid retained relative path: ' + path);
    return path;
}

async function stage() {
    const {cell, input, moduleURL, wasmBytes} = workerData;
    const stdout = [], stderr = [];
    let captured = 0, aborted = false, exitCode = null, crash = null, output = null;
    const capture = destination => byte => {
        if (byte == null) return;
        check(++captured <= DIAGNOSTIC_LIMIT, 'C frontend diagnostic limit exceeded');
        destination.push(byte);
    };
    const captureText = destination => text => {
        for (const byte of new TextEncoder().encode(String(text) + '\n')) capture(destination)(byte);
    };
    const started = performance.now();
    try {
        const {default: factory} = await import(moduleURL);
        const module = await factory({
            noInitialRun: true, thisProgram: 'em_cemcom.ansi', wasmBinary: wasmBytes,
            stdin: () => null, stdout: capture(stdout), stderr: capture(stderr),
            print: captureText(stdout), printErr: captureText(stderr),
            onAbort() { aborted = true; },
            preRun: [instance => {
                instance.FS.mkdir('/work'); instance.FS.chdir('/work');
                instance.FS.mkdirTree(posix.dirname(cell.input.path));
                instance.FS.mkdirTree(posix.dirname(cell.output.path));
                instance.FS.writeFile(cell.input.path, input);
            }],
        });
        try { exitCode = module.callMain(cell.arguments); }
        catch (error) {
            if (error?.name === 'ExitStatus' && Number.isInteger(error.status)) exitCode = error.status;
            else throw error;
        }
        if (module.FS.analyzePath(cell.output.path).exists) output = module.FS.readFile(cell.output.path);
    } catch (error) { crash = {name: error.name || 'Error', message: error.message || String(error)}; }
    parentPort.postMessage({exitCode, aborted, crash, output, elapsedMs: performance.now() - started,
        stdout: new TextDecoder().decode(Uint8Array.from(stdout)),
        stderr: new TextDecoder().decode(Uint8Array.from(stderr))});
}

async function boundedStage(data) {
    return await new Promise(resolveResult => {
        const worker = new Worker(new URL(import.meta.url), {workerData: data, execArgv: [], stdout: true, stderr: true});
        let settled = false, workerStdout = '', workerStderr = '';
        const finish = async result => {
            if (settled) return;
            settled = true; clearTimeout(timer);
            await worker.terminate();
            resolveResult({...result, workerStdout, workerStderr});
        };
        const timer = setTimeout(() => void finish({timedOut: true, exitCode: null}), TIMEOUT);
        worker.stdout.on('data', bytes => { workerStdout = (workerStdout + bytes.toString()).slice(-DIAGNOSTIC_LIMIT); });
        worker.stderr.on('data', bytes => { workerStderr = (workerStderr + bytes.toString()).slice(-DIAGNOSTIC_LIMIT); });
        worker.on('message', result => void finish({timedOut: false, ...result}));
        worker.on('error', error => void finish({timedOut: false, exitCode: null,
            crash: {name: error.name, message: error.message}}));
        worker.on('exit', code => {
            if (!settled) void finish({timedOut: false, exitCode: null,
                crash: {name: 'WorkerExit', message: `Worker exited without a stage result (${code})`}});
        });
    });
}

async function main() {
    const args = {};
    for (let i = 2; i < process.argv.length; i += 2) {
        const key = process.argv[i], value = process.argv[i + 1];
        check(['--package', '--native-report', '--output'].includes(key) && value && !Object.hasOwn(args, key),
            'usage: node tests/wasm/c-source-metadata.mjs --package DIR --native-report FILE --output DIR');
        args[key] = resolve(value);
    }
    check(Object.keys(args).length === 3, '--package, --native-report and --output are required');
    const packagePath = args['--package'], nativePath = args['--native-report'];
    const nativeDirectory = dirname(nativePath), outputPath = args['--output'];
    for (const inputDirectory of [packagePath, nativeDirectory])
        check(outputPath !== inputDirectory && !outputPath.startsWith(inputDirectory + sep),
            'Output must be outside the package and retained native evidence');
    await mkdir(outputPath, {recursive: true});
    const report = {schemaVersion: 1, status: 'failed',
        scope: 'Packaged ANSI C frontend compact bytes versus retained native cases, including exact source/debug metadata; '
            + 'no target execution, browser execution or whole-package reproducibility claim',
        engine: {name: 'node', version: process.version, platform: process.platform, arch: process.arch},
        timeoutMs: TIMEOUT, diagnosticLimitBytes: DIAGNOSTIC_LIMIT, cases: []};
    const inputs = new Map();
    const snapshot = async path => {
        const bytes = await readFile(path); inputs.set(path, hash(bytes)); return bytes;
    };
    const retained = async artifact => {
        relativePath(artifact?.path);
        check(Number.isSafeInteger(artifact.bytes) && artifact.bytes > 0 && /^[a-f0-9]{64}$/.test(artifact.sha256),
            'Invalid retained artifact identity: ' + artifact.path);
        const bytes = await snapshot(resolve(nativeDirectory, artifact.path));
        check(bytes.byteLength === artifact.bytes && hash(bytes) === artifact.sha256,
            'Retained native artifact differs from its receipt: ' + artifact.path);
        return bytes;
    };
    try {
        const nativeBytes = await snapshot(nativePath), native = JSON.parse(nativeBytes);
        report.nativeReport = {path: nativePath, sha256: hash(nativeBytes)};
        check(native.schemaVersion === 1 && native.status === 'passed' && native.passed === true
            && Array.isArray(native.cells), 'Native source-metadata qualification has not passed');
        const cells = native.cells.filter(cell => cell.compiler === 'candidate');
        check(cells.length > 0 && new Set(cells.map(cell => cell.id)).size === cells.length,
            'Native receipt has no candidate cases or duplicate candidate identifiers');
        check(native.summary?.candidate?.cells === cells.length && native.summary.candidate.passed === cells.length
            && native.summary.candidate.failed === 0, 'Native candidate summary does not cover every retained case');
        report.nativeSource = native.sourceCheckout;
        const nativeCompiler = native.compilers?.candidate;
        check(typeof nativeCompiler === 'string' && /^[a-f0-9]{64}$/.test(native.tools?.[nativeCompiler]),
            'Native receipt does not identify its candidate compiler');
        report.nativeCompiler = {path: nativeCompiler, sha256: native.tools[nativeCompiler]};
        const manifestBytes = await snapshot(resolve(packagePath, 'manifest.json'));
        const manifest = JSON.parse(manifestBytes);
        check(manifest.schemaVersion === 1 && manifest.source && Array.isArray(manifest.files), 'Invalid package manifest');
        report.manifestSha256 = hash(manifestBytes); report.compilerSource = manifest.source;
        check(/^[a-f0-9]{64}$/.test(native.sourceCheckout?.sha256)
            && /^[a-f0-9]{64}$/.test(manifest.source.sourceTreeSha256)
            && /^[a-f0-9]{40}$/.test(native.sourceCheckout.revision)
            && /^[a-f0-9]{40}$/.test(manifest.source.revision), 'Missing source revision/tree identities');
        report.sourceMatchesPackage = native.sourceCheckout.sha256 === manifest.source.sourceTreeSha256
            && native.sourceCheckout.revision === manifest.source.revision
            && native.sourceCheckout.dirty === manifest.source.dirty;
        const stageFiles = manifest.stages?.['/ack/lib/ack/em_cemcom.ansi'];
        check(stageFiles?.module === 'stage-cem.mjs' && stageFiles?.wasm === 'stage-cem.wasm',
            'Manifest does not identify the expected packaged C frontend');
        report.assets = [];
        const assets = new Map();
        for (const name of [stageFiles.module, stageFiles.wasm]) {
            const entries = manifest.files.filter(entry => entry.path === name);
            check(entries.length === 1, 'Missing/duplicate manifest asset: ' + name);
            const bytes = await snapshot(resolve(packagePath, name));
            const actual = {path: name, bytes: bytes.byteLength, sha256: hash(bytes)};
            check(entries[0].bytes === actual.bytes && entries[0].sha256 === actual.sha256,
                'Package asset differs from its manifest: ' + name);
            report.assets.push(actual); assets.set(name, bytes);
        }
        report.harnessSha256 = hash(await snapshot(fileURLToPath(import.meta.url)));
        for (const cell of cells) {
            relativePath(cell.id);
            check(cell.passed === true && cell.compileExitCode === 0 && Array.isArray(cell.arguments)
                && cell.arguments.length >= 2 && cell.arguments.every(arg => typeof arg === 'string' && !arg.includes('\0'))
                && cell.arguments.at(-2) === cell.input?.path && cell.arguments.at(-1) === cell.output?.path,
            'Native case is not a successful replayable frontend invocation: ' + cell.id);
            const input = await retained(cell.input), expected = await retained(cell.output);
            const result = await boundedStage({cell, input, moduleURL: pathToFileURL(resolve(packagePath, stageFiles.module)).href,
                wasmBytes: assets.get(stageFiles.wasm)});
            const {output, ...execution} = result;
            const actual = output == null ? null : Buffer.from(output);
            const equal = actual !== null && actual.equals(expected);
            const passed = !result.timedOut && !result.aborted && !result.crash && result.exitCode === 0 && equal;
            const row = {id: cell.id, status: passed ? 'passed' : 'failed', command: ['em_cemcom.ansi', ...cell.arguments],
                cwd: '/work', input: cell.input, nativeOutput: cell.output, expectedSource: cell.expectedSource,
                nativeActualSource: cell.actualSource, byteIdentical: equal, execution};
            if (actual !== null) {
                const path = 'cells/' + cell.id + '.k';
                await mkdir(dirname(resolve(outputPath, path)), {recursive: true});
                await writeFile(resolve(outputPath, path), actual);
                row.output = {path, bytes: actual.byteLength, sha256: hash(actual)};
                if (!equal) {
                    let offset = 0;
                    while (offset < Math.min(actual.length, expected.length) && actual[offset] === expected[offset]) ++offset;
                    row.firstDifference = {offset, nativeByte: expected[offset] ?? null, wasmByte: actual[offset] ?? null};
                }
            }
            report.cases.push(row);
        }
        for (const [path, expected] of inputs) check(hash(await readFile(path)) === expected,
            'Qualification input changed during execution: ' + path);
        check(report.cases.every(cell => cell.status === 'passed'), 'A packaged C frontend case failed; inspect qualification.json');
        check(report.sourceMatchesPackage, 'Native receipt checkout and package source identities differ');
        report.status = 'passed';
    } catch (error) { report.error = {name: error.name, message: error.message}; }
    report.summary = {cases: report.cases.length, passed: report.cases.filter(cell => cell.status === 'passed').length,
        failed: report.cases.filter(cell => cell.status !== 'passed').length};
    await writeFile(resolve(outputPath, 'qualification.json'), JSON.stringify(report, null, 2) + '\n');
    console.log(`C source metadata Wasm/native: ${report.status} (${report.summary.passed}/${report.summary.cases})`);
    if (report.status !== 'passed') process.exitCode = 1;
}

if (isMainThread) await main();
else await stage();
