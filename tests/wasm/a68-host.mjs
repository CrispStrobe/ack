/* Run the real EM Algol 68 compiler through both direct interpreter entries. */
import {createHash} from 'node:crypto';
import {mkdir, readFile, rm, writeFile} from 'node:fs/promises';
import {resolve, sep} from 'node:path';
import {spawnSync} from 'node:child_process';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {isMainThread, parentPort, Worker, workerData} from 'node:worker_threads';

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const check = (condition, message) => { if (!condition) throw new Error(message); };
const TIMEOUT = 15000, LIMIT = 1024 * 1024;
const CLI = ['input.8', 'output.k', 'listing.lst', 'init.image', '/dev/null'];
const OUTPUTS = ['output.k', 'listing.lst', 'int.mess'];

async function stage() {
    const {fixture, moduleURL, wasm, compilerImage, initialization, model} = workerData;
    const stdout = [], stderr = [];
    let captured = 0, exitCode = null, aborted = false, crash = null, module;
    const capture = destination => byte => {
        if (byte == null) return;
        check(++captured <= LIMIT, 'Algol frontend output limit exceeded');
        destination.push(byte);
    };
    const text = destination => value => {
        for (const byte of Buffer.from(String(value) + '\n')) capture(destination)(byte);
    };
    try {
        const {default: factory} = await import(moduleURL);
        module = await factory({noInitialRun: true, thisProgram: 'em_a68s' + model, wasmBinary: wasm,
            stdin: () => null, stdout: capture(stdout), stderr: capture(stderr),
            print: text(stdout), printErr: text(stderr), onAbort() { aborted = true; },
            preRun: [instance => {
                for (const key of ['USER', 'LOGNAME', 'PATH', 'PWD', 'HOME', 'LANG', '_'])
                    instance.ENV[key] = undefined;
                instance.ENV.ACKDIR = '/ack';
                instance.FS.mkdirTree('/ack/lib/ack');
                if (!fixture.missingImage) instance.FS.writeFile('/ack/lib/ack/em_a68s' + model + '.out', compilerImage);
                instance.FS.mkdir('/work'); instance.FS.chdir('/work');
                instance.FS.writeFile('input.8', fixture.source);
                if (!fixture.missingInit) instance.FS.writeFile('init.image', initialization);
            }],
        });
        try { exitCode = module.callMain(CLI); }
        catch (error) {
            if (error?.name === 'ExitStatus' && Number.isInteger(error.status)) exitCode = error.status;
            else throw error;
        }
    } catch (error) { crash = {name: error.name, message: error.message}; }
    const files = {};
    for (const name of OUTPUTS) {
        try {
            const bytes = module.FS.readFile(name);
            check(bytes.length <= LIMIT, 'Algol frontend file limit exceeded'); files[name] = bytes;
        } catch (error) { if (!error.errno) { crash = {name: error.name, message: error.message}; } }
    }
    parentPort.postMessage({exitCode, aborted, crash, files,
        stdout: Uint8Array.from(stdout), stderr: Uint8Array.from(stderr)});
}

async function boundedStage(data) {
    return await new Promise(resolveResult => {
        const worker = new Worker(new URL(import.meta.url), {workerData: data, execArgv: [],
            stdout: true, stderr: true,
            resourceLimits: {maxOldGenerationSizeMb: 128, maxYoungGenerationSizeMb: 32, stackSizeMb: 8}});
        let settled = false, uncaptured = 0, workerOutput = '';
        const finish = async result => {
            if (settled) return;
            settled = true; clearTimeout(timer); await worker.terminate();
            resolveResult({...result, workerOutput});
        };
        const timer = setTimeout(() => void finish({timedOut: true}), TIMEOUT);
        const capture = bytes => {
            uncaptured += bytes.length;
            if (uncaptured > LIMIT) void finish({outputLimited: true});
            else workerOutput += bytes.toString();
        };
        worker.stdout.on('data', capture); worker.stderr.on('data', capture);
        worker.on('message', value => void finish({timedOut: false, ...value}));
        worker.on('error', error => void finish({crash: {name: error.name, message: error.message}}));
        worker.on('exit', code => {
            if (!settled) void finish({crash: {name: 'WorkerExit', message: String(code)}});
        });
    });
}

async function main() {
    const args = {};
    for (let i = 2; i < process.argv.length; i += 2) {
        const key = process.argv[i], value = process.argv[i + 1];
        check(['--package', '--native-a68', '--image', '--init', '--fixtures', '--output', '--model'].includes(key)
            && value && !Object.hasOwn(args, key), 'expected --package DIR --native-a68 FILE '
            + '--image FILE --init FILE --fixtures DIR --output DIR');
        args[key] = key === '--model' ? value : resolve(value);
    }
    const model = args['--model'] ?? '44';
    check(['24', '44'].includes(model), '--model must be 24 or 44');
    check(['--package', '--native-a68', '--image', '--init', '--fixtures', '--output'].every(key => args[key]),
        'all six path arguments are required');
    const program = 'em_a68s' + model;
    const output = args['--output'], packagePath = args['--package'];
    check(output !== packagePath && !output.startsWith(packagePath + sep), 'output must be outside the package');
    await mkdir(output, {recursive: true});
    const report = {schemaVersion: 1, status: 'failed', model, scope: 'Real Algol 68 EM' + model + ' compiler, direct native/Wasm '
        + 'interpreter entries, exact compact-EM/listing parity, and normal error rejection. Target runtime '
        + 'qualification is separate. All interpreter checking remains enabled.',
        node: process.version, command: [program, ...CLI], timeoutMs: TIMEOUT,
        outputLimitBytes: LIMIT, inputs: {}, cases: []};
    const snapshot = async path => {
        const bytes = await readFile(path); report.inputs[path] = hash(bytes); return bytes;
    };
    try {
        const modulePath = resolve(packagePath, 'stage-a68s' + model + '.mjs');
        await snapshot(modulePath); const wasm = await snapshot(resolve(packagePath, 'stage-a68s' + model + '.wasm'));
        await snapshot(args['--native-a68']); await snapshot(fileURLToPath(import.meta.url));
        const compilerImage = await snapshot(args['--image']), initialization = await snapshot(args['--init']);
        const fixtures = {};
        for (const name of ['runtime.8', 'syntax-error.8', 'type-error.8'])
            fixtures[name] = await snapshot(resolve(args['--fixtures'], name));
        const hello = Buffer.from('.PR POINT .PR\n.BEGIN PRINT(("ACK Algol 68", NEWLINE)) .END\n');
        const cases = [
            {id: 'hello', source: hello, expectedLiteral: 'ACK Algol 68'},
            {id: 'arrays-closures-integers-reals', source: fixtures['runtime.8'], floatingLexemes: true,
                expectedLiteral: 'Algol 68 runtime: 18 checks, '},
            {id: 'syntax-error', source: fixtures['syntax-error.8'], exit: 1, diagnostic: 'MISSING UNIT'},
            {id: 'type-error', source: fixtures['type-error.8'], exit: 1, diagnostic: 'ILLEGAL MODE'},
            {id: 'missing-initialization-image', source: hello, exit: 1, missingInit: true,
                diagnostic: "cannot read Algol 68 initialization image 'init.image'"},
            {id: 'missing-compiler-image', source: hello, exit: 1, missingImage: true,
                diagnostic: 'Cannot open loadfile'},
        ];
        for (const fixture of cases) {
            const directory = resolve(output, fixture.id), nativeRoot = resolve(directory, 'native-root');
            await mkdir(resolve(nativeRoot, 'lib/ack'), {recursive: true});
            for (const name of [...OUTPUTS, 'init.image', 'native-root/lib/ack/' + program + '.out'])
                await rm(resolve(directory, name), {force: true});
            if (!fixture.missingImage) await writeFile(resolve(nativeRoot, 'lib/ack/' + program + '.out'), compilerImage);
            await writeFile(resolve(directory, 'input.8'), fixture.source);
            if (!fixture.missingInit) await writeFile(resolve(directory, 'init.image'), initialization);
            const native = spawnSync(args['--native-a68'], CLI, {argv0: program, cwd: directory,
                env: {ACKDIR: nativeRoot}, timeout: TIMEOUT, killSignal: 'SIGKILL', maxBuffer: LIMIT});
            const hosted = await boundedStage({fixture, wasm, compilerImage, initialization, model,
                moduleURL: pathToFileURL(modulePath).href});
            const nout = native.stdout ?? Buffer.alloc(0), wout = Buffer.from(hosted.stdout ?? []);
            const nerr = native.stderr?.toString() ?? '', werr = Buffer.from(hosted.stderr ?? []).toString();
            await writeFile(resolve(directory, 'native.stdout'), nout); await writeFile(resolve(directory, 'wasm.stdout'), wout);
            await writeFile(resolve(directory, 'native.stderr'), nerr); await writeFile(resolve(directory, 'wasm.stderr'), werr);
            const files = {}, contents = {};
            const canonical = text => text.replaceAll(nativeRoot + '/', '/ack/');
            for (const name of OUTPUTS) {
                let a = null; try { a = await readFile(resolve(directory, name)); } catch (error) {
                    if (error.code !== 'ENOENT') throw error;
                }
                const b = hosted.files?.[name] ? Buffer.from(hosted.files[name]) : null;
                if (b) await writeFile(resolve(directory, 'wasm-' + name), b);
                const same = a === null || b === null ? a === b : (name === 'int.mess' && fixture.missingImage
                    ? canonical(a.toString()) === b.toString() : a.equals(b));
                files[name] = {identical: same, nativeBytes: a?.length ?? null, wasmBytes: b?.length ?? null,
                    nativeSha256: a ? hash(a) : null, wasmSha256: b ? hash(b) : null};
                contents[name] = [a, b];
            }
            const warnings = text => [...text.matchAll(/^\(Warning (\d+),/gm)].map(match => Number(match[1]));
            const log = (contents['int.mess'][0]?.toString() ?? '') + (contents['int.mess'][1]?.toString() ?? '');
            /* The historical lexeme hash intentionally reads the integer view
             * of a variant record containing real literals (INTEGERS[I]). */
            const warningNumbers = warnings(log), allowedWarnings = [5, 43, 47, 62, 64,
                ...(fixture.floatingLexemes ? [63] : [])];
            const healthy = !native.error && !native.signal && !hosted.timedOut && !hosted.outputLimited
                && !hosted.aborted && !hosted.crash && !hosted.workerOutput;
            const diagnosticOK = fixture.diagnostic
                ? (nout.toString() + nerr).includes(fixture.diagnostic)
                    && (wout.toString() + werr).includes(fixture.diagnostic)
                : nout.length === 0 && nerr === '' && wout.length === 0 && werr === '';
            const frontendOK = fixture.exit ? true : contents['output.k'][0]?.length > 2
                && contents['output.k'][0].readUInt16LE(0) === 0x00ad
                && contents['output.k'][0].includes(Buffer.from(fixture.expectedLiteral))
                && !/ERROR/.test(contents['listing.lst'][0]?.toString() ?? 'ERROR');
            const errorListingOK = fixture.id === 'syntax-error' || fixture.id === 'type-error'
                ? contents['listing.lst'][0]?.toString().includes(fixture.diagnostic) : true;
            const passed = healthy && native.status === (fixture.exit ?? 0) && hosted.exitCode === (fixture.exit ?? 0)
                && nout.equals(wout) && canonical(nerr) === werr && diagnosticOK && frontendOK && errorListingOK
                && Object.values(files).every(file => file.identical)
                && warningNumbers.every(number => allowedWarnings.includes(number));
            report.cases.push({id: fixture.id, passed, sourceSha256: hash(fixture.source),
                expectedExit: fixture.exit ?? 0, expectedDiagnostic: fixture.diagnostic,
                nativeExit: native.status, nativeSignal: native.signal, nativeError: native.error?.message,
                wasmExit: hosted.exitCode, wasmCrash: hosted.crash, wasmAborted: hosted.aborted,
                wasmTimedOut: hosted.timedOut, wasmOutputLimited: hosted.outputLimited,
                nativeStderr: nerr, wasmStderr: werr, workerOutput: hosted.workerOutput,
                nativeStdoutSha256: hash(nout), wasmStdoutSha256: hash(wout), warningNumbers,
                allowedWarnings, files});
        }
        for (const [path, expected] of Object.entries(report.inputs)) check(hash(await readFile(path)) === expected,
            'qualification input changed during execution: ' + path);
        report.status = report.cases.every(row => row.passed) ? 'passed' : 'failed';
    } catch (error) { report.error = {name: error.name, message: error.message}; }
    await writeFile(resolve(output, 'qualification.json'), JSON.stringify(report, null, 2) + '\n');
    check(report.status === 'passed', 'Algol frontend controls failed: ' + resolve(output, 'qualification.json'));
    console.log('Algol 68 native/Wasm image frontend: ' + report.cases.length + ' controls passed');
}

if (isMainThread) await main();
else await stage();
