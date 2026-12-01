/* Execute Occam on native/Wasm full EM or compact hosts with real I/O. */
import {createHash} from 'node:crypto';
import {mkdir, open, readFile, rm, stat, writeFile} from 'node:fs/promises';
import {dirname, resolve, sep} from 'node:path';
import {spawnSync} from 'node:child_process';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {isMainThread, parentPort, Worker, workerData} from 'node:worker_threads';

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const check = (condition, message) => { if (!condition) throw new Error(message); };
const TIMEOUT = 15000, LIMIT = 1024 * 1024;
const ROOT = fileURLToPath(new URL('../../', import.meta.url));
const ENV = {EM_INT_CONTROL: 'yes'};

async function stage() {
    const {fixture, moduleURL, wasm} = workerData;
    const stdout = [], stderr = [], input = Buffer.from(fixture.stdin ?? '');
    let position = 0, captured = 0, exitCode = null, aborted = false, crash = null, module;
    const capture = destination => byte => {
        if (byte == null) return;
        check(++captured <= LIMIT, 'interpreter output limit exceeded');
        destination.push(byte);
    };
    const text = destination => value => {
        for (const byte of Buffer.from(String(value) + '\n')) capture(destination)(byte);
    };
    try {
        const {default: factory} = await import(moduleURL);
        module = await factory({noInitialRun: true, thisProgram: 'em_int', wasmBinary: wasm,
            stdin: () => position < input.length ? input[position++] : null,
            stdout: capture(stdout), stderr: capture(stderr),
            print: text(stdout), printErr: text(stderr), onAbort() { aborted = true; },
            preRun: [instance => {
                for (const key of ['USER', 'LOGNAME', 'PATH', 'PWD', 'HOME', 'LANG', '_'])
                    instance.ENV[key] = undefined;
                Object.assign(instance.ENV, ENV);
                instance.FS.mkdir('/work'); instance.FS.chdir('/work');
                instance.FS.writeFile('program.out', fixture.image);
            }],
        });
        try { exitCode = module.callMain(['program.out', ...(fixture.args ?? [])]); }
        catch (error) {
            if (error?.name === 'ExitStatus' && Number.isInteger(error.status)) exitCode = error.status;
            else throw error;
        }
    } catch (error) { crash = {name: error.name, message: error.message}; }
    const files = {}, modes = {};
    for (const name of ['int.mess', ...Object.keys(fixture.outputFiles ?? {})]) {
        try { files[name] = module.FS.readFile(name); } catch { /* Missing output is checked by the parent. */ }
    }
    for (const name of Object.keys(fixture.outputModes ?? {})) {
        try { modes[name] = module.FS.stat(name).mode & 0o777; } catch { /* Checked below. */ }
    }
    parentPort.postMessage({exitCode, aborted, crash, files, modes,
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
        check(['--package', '--native-int', '--ackdir', '--platform', '--output'].includes(key)
            && value && !Object.hasOwn(args, key), 'expected --package DIR --native-int FILE '
            + '--ackdir DIR --platform em22|em24|em44|emvm --output DIR');
        args[key] = key === '--platform' ? value : resolve(value);
    }
    check(Object.keys(args).length === 5 && ['em22', 'em24', 'em44', 'emvm'].includes(args['--platform']),
        'all arguments and a qualified EM model are required');
    const compact = args['--platform'] === 'emvm';
    const output = args['--output'], packagePath = args['--package'], ackdir = args['--ackdir'];
    check(output !== packagePath && !output.startsWith(packagePath + sep), 'output must be outside the package');
    await mkdir(output, {recursive: true});
    const report = {schemaVersion: 1, status: 'failed', platform: args['--platform'],
        scope: 'Actual Occam execution on native/Wasm ' + (compact ? 'compact hosts with real I/O: ' : 'full checked interpreters: ')
            + 'integer widths, byte-store stack balance, nested PAR/ALT, array channels, finite binary input, '
            + 'named files and wrong-oracle rejection. Native PTY/blocked-pipe tests are a separate gate.',
        node: process.version, timeoutMs: TIMEOUT, outputLimitBytes: LIMIT, commands: [], cases: [], inputs: {}};
    const snapshot = async path => {
        const bytes = await readFile(path); report.inputs[path] = hash(bytes); return bytes;
    };
    const compile = async (id, source, flags = [], opt = 0) => {
        const directory = resolve(output, 'build', id); await mkdir(directory, {recursive: true});
        const sourcePath = resolve(ROOT, source); await snapshot(sourcePath);
        const command = [resolve(ackdir, 'bin/ack'), '-m' + args['--platform'], '-O' + opt,
            ...flags, sourcePath, '-o', 'program.out'];
        const result = spawnSync(command[0], command.slice(1), {cwd: directory,
            env: {...process.env, ACKDIR: ackdir}, timeout: 60000, killSignal: 'SIGKILL', maxBuffer: LIMIT});
        report.commands.push({id, argv: command, cwd: directory, exit: result.status, signal: result.signal,
            stdout: result.stdout?.toString(), stderr: result.stderr?.toString(), error: result.error?.message});
        check(!result.error && !result.signal && result.status === 0, 'compile failed: ' + id);
        return await snapshot(resolve(directory, 'program.out'));
    };
    try {
        const stageName = compact ? 'stage-emvm-host' : 'stage-em-int';
        const modulePath = resolve(packagePath, stageName + '.mjs');
        await snapshot(modulePath); const wasm = await snapshot(resolve(packagePath, stageName + '.wasm'));
        await snapshot(args['--native-int']); await snapshot(fileURLToPath(import.meta.url));
        for (const name of ['bin/ack', 'lib/ack/cpp.ansi', 'lib/ack/em_occam',
            'lib/ack/em_opt', 'lib/ack/em_encode', 'lib/ack/em_ass', 'share/ack/descr/' + args['--platform'],
            'share/ack/descr/fe', 'share/ack/include/occam/dec.ocm', 'share/ack/include/occam/printd.ocm',
            'share/ack/include/occam/prints.ocm',
            ...['c-ansi.m', 'liboccam.a', 'libc.a', 'libsys.a', 'libend.a'].map(
                name => 'share/ack/' + args['--platform'] + '/' + name)]) await snapshot(resolve(ackdir, name));
        const allowed = [5, 43, 64, 71, 72, 93, 94];
        const fixtures = [
            ['hello', 'tests/occam/hello.ocm', '', 'ACK\n'],
            ['byte-width', 'tests/occam/byte-width.ocm', '', 'BYTE\n'],
            ['integers', 'tests/occam/integers.ocm', '', '65536\n-70000\n2147483647\n-2147483648\n'],
            ['channels', 'tests/occam/channels.ocm', '', '100000\nABCD\n'],
            ['arrays', 'tests/occam/arrays.ocm', '', 'separate strings\nadjacent strings\nabcd\nc\n'],
            ['files', 'tests/occam/files.ocm', '', 'A\n'],
            ['copy', 'lang/occam/test/copy.ocm', Uint8Array.from([65, 0, 255, 10]), Uint8Array.from([65, 0, 255, 10])],
            ['use-prnt', 'lang/occam/test/use_prnt.ocm', '',
                'philosopher 2048 eats ice\nphil.                65536 also\n10 times 10 makes 100\n'],
            ['matmul', 'lang/occam/test/matmul.ocm', '2 1 2 3 4 5 6 7 8\n',
                'n?\nA?\nx?\nk?\ny[0]=   24\ny[1]=   47\n'],
            ['xxtoy', 'lang/occam/test/xxtoy.ocm', 'a'.repeat(32) + 'X\n', 'fX\n'],
        ];
        const cases = [];
        for (const opt of [0, 1]) for (const [name, source, stdin, stdout] of fixtures) {
            const id = name + '-O' + opt;
            cases.push({id, image: await compile(id, source, [], opt), stdin, stdout, warnings: allowed,
                outputFiles: name === 'files' ? {'occam-roundtrip.bin': '00ff410a'} : {}});
        }
        const wrongSource = resolve(output, 'byte-width-wrong.ocm');
        const byteSource = await snapshot(resolve(ROOT, 'tests/occam/byte-width.ocm'));
        check(byteSource.toString().includes('bytes[byte 0]<>31'), 'missing independent byte-width oracle');
        await writeFile(wrongSource, byteSource.toString().replace('bytes[byte 0]<>31', 'bytes[byte 0]<>32'));
        cases.push({id: 'byte-width-wrong-oracle', image: await compile('byte-width-wrong-oracle', wrongSource),
            exit: 91, warnings: [5]});
        if (compact) {
            const legacy = resolve(ROOT, 'tests/int/legacy-open.e'); await snapshot(legacy);
            for (const opt of [0, 1]) {
                cases.push({id: 'clock-O' + opt,
                    image: await compile('clock-O' + opt, 'tests/occam/clock.ocm', [], opt),
                    stdout: 'CLOCK\n', warnings: []});
                cases.push({id: 'monitor-O' + opt,
                    image: await compile('monitor-O' + opt, 'tests/int/monitor.c', [legacy], opt),
                    stdout: 'monitor flags, errors and pipe: ok\n', warnings: [],
                    outputFiles: {'monitor.bin': '4342', 'exclusive.bin': '6775617264'},
                    outputModes: {'monitor.bin': 0o600, 'exclusive.bin': 0o640}});
                cases.push({id: 'host-boundaries-O' + opt,
                    image: await compile('host-boundaries-O' + opt, 'tests/emvm/host-io.c', [], opt),
                    stdout: 'compact host boundaries: ok\n', warnings: []});
            }
            cases.push({id: 'monitor-wrong-oracle',
                image: await compile('monitor-wrong-oracle', 'tests/int/monitor.c', [legacy, '-DWRONG_EXPECTATION=1']),
                exit: 71, warnings: [], outputFiles: {'monitor.bin': '4342'}});
            cases.push({id: 'boundary-wrong-oracle',
                image: await compile('boundary-wrong-oracle', 'tests/emvm/host-io.c', ['-DWRONG_EXPECTATION=1']),
                exit: 95, warnings: []});
            cases.push({id: 'floating-instruction-rejection',
                image: await compile('floating-instruction-rejection', 'tests/emvm/unsupported-float.c'),
                exit: 2, diagnostic: 'emvm: trap 18', warnings: []});
            const wrongModel = Buffer.from(cases[0].image);
            wrongModel.writeUInt16LE(4, 10);
            cases.push({id: 'pointer-width-rejection', image: wrongModel,
                exit: 2, diagnostic: 'emvm: failure 512', warnings: []});
        }
        for (const fixture of cases) {
            const directory = resolve(output, 'run', fixture.id); await mkdir(directory, {recursive: true});
            for (const name of ['int.mess', ...Object.keys(fixture.outputFiles ?? {})])
                await rm(resolve(directory, name), {force: true});
            await writeFile(resolve(directory, 'program.out'), fixture.image);
            const command = ['program.out', ...(fixture.args ?? [])];
            // Both hosts receive an already available finite byte stream. A pipe
            // filled by spawnSync can initially be empty, adding nondeterministic
            // scheduler polls to the native interpreter's instruction log. Real
            // held-open pipe readiness has its own installed-runtime controls.
            await writeFile(resolve(directory, 'stdin.bin'), Buffer.from(fixture.stdin ?? ''));
            const nativeInput = await open(resolve(directory, 'stdin.bin'), 'r');
            let native;
            try {
                native = spawnSync(args['--native-int'], command, {argv0: 'em_int', cwd: directory, env: ENV,
                    stdio: [nativeInput.fd, 'pipe', 'pipe'], timeout: TIMEOUT,
                    killSignal: 'SIGKILL', maxBuffer: LIMIT});
            } finally { await nativeInput.close(); }
            const hosted = await boundedStage({fixture, wasm, moduleURL: pathToFileURL(modulePath).href});
            const nout = native.stdout ?? Buffer.alloc(0), wout = Buffer.from(hosted.stdout ?? []);
            const nerr = native.stderr?.toString() ?? '', werr = Buffer.from(hosted.stderr ?? []).toString();
            const nlog = compact ? '' : (await readFile(resolve(directory, 'int.mess'))).toString();
            const wlog = Buffer.from(hosted.files?.['int.mess'] ?? []).toString();
            await writeFile(resolve(directory, 'native.stdout'), nout); await writeFile(resolve(directory, 'wasm.stdout'), wout);
            await writeFile(resolve(directory, 'native.stderr'), nerr); await writeFile(resolve(directory, 'wasm.stderr'), werr);
            await writeFile(resolve(directory, 'wasm.mess'), wlog);
            const files = {};
            for (const [name, hex] of Object.entries(fixture.outputFiles ?? {})) {
                const nativeBytes = await readFile(resolve(directory, name));
                const wasmBytes = Buffer.from(hosted.files?.[name] ?? []);
                const mode = fixture.outputModes?.[name];
                const nativeMode = (await stat(resolve(directory, name))).mode & 0o777;
                const wasmMode = hosted.modes?.[name];
                files[name] = {passed: nativeBytes.toString('hex') === hex && wasmBytes.toString('hex') === hex
                        && (mode === undefined || (nativeMode === mode && wasmMode === mode)),
                    nativeSha256: hash(nativeBytes), wasmSha256: hash(wasmBytes),
                    expectedMode: mode, nativeMode, wasmMode};
            }
            const warnings = text => [...text.matchAll(/^\(Warning (\d+),/gm)].map(match => Number(match[1]));
            const healthy = !native.error && !native.signal && !hosted.timedOut && !hosted.outputLimited
                && !hosted.aborted && !hosted.crash && !hosted.workerOutput;
            const diagnosticOK = fixture.diagnostic
                ? nerr.includes(fixture.diagnostic) && werr.includes(fixture.diagnostic)
                : nerr === '' && werr === '' && warnings(nlog + wlog).every(number => fixture.warnings.includes(number));
            const passed = healthy && native.status === (fixture.exit ?? 0) && hosted.exitCode === (fixture.exit ?? 0)
                && nout.equals(Buffer.from(fixture.stdout ?? '')) && wout.equals(nout) && diagnosticOK
                && nlog === wlog && (!compact || nerr === werr) && Object.values(files).every(file => file.passed);
            report.cases.push({id: fixture.id, passed, expectedExit: fixture.exit ?? 0,
                expectedStdoutHex: Buffer.from(fixture.stdout ?? '').toString('hex'), expectedDiagnostic: fixture.diagnostic,
                imageBytes: fixture.image.length, imageSha256: hash(fixture.image), args: command,
                nativeExit: native.status, nativeSignal: native.signal, nativeError: native.error?.message,
                wasmExit: hosted.exitCode, wasmCrash: hosted.crash, wasmAborted: hosted.aborted,
                wasmTimedOut: hosted.timedOut, wasmOutputLimited: hosted.outputLimited,
                nativeStderr: nerr, wasmStderr: werr, workerOutput: hosted.workerOutput,
                nativeStdoutSha256: hash(nout), wasmStdoutSha256: hash(wout),
                nativeLogSha256: hash(nlog), wasmLogSha256: hash(wlog), identicalLog: nlog === wlog,
                allowedWarnings: fixture.warnings, nativeWarnings: warnings(nlog), wasmWarnings: warnings(wlog), files});
        }
        for (const [path, expected] of Object.entries(report.inputs)) check(hash(await readFile(path)) === expected,
            'qualification input changed during execution: ' + path);
        report.status = report.cases.every(row => row.passed) ? 'passed' : 'failed';
    } catch (error) { report.error = {name: error.name, message: error.message}; }
    await writeFile(resolve(output, 'qualification.json'), JSON.stringify(report, null, 2) + '\n');
    check(report.status === 'passed', 'Occam runtime host controls failed: ' + resolve(output, 'qualification.json'));
    console.log('Occam runtime ' + args['--platform'] + ': ' + report.cases.length + ' native/Wasm controls passed');
}

if (isMainThread) await main();
else await stage();
