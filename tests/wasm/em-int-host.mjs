/* Exercise the full checked EM interpreter on actual native and Wasm hosts. */
import {createHash} from 'node:crypto';
import {mkdir, readFile, rm, stat, writeFile} from 'node:fs/promises';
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

/* Change one actual load-image initializer without asking the compiler to
 * accept malformed syntax; the interpreter itself must accept/reject it. */
function floatingInitializer(image, spelling) {
    const word = image.readUInt16LE(8), pointer = image.readUInt16LE(10);
    const integer = offset => pointer === 2 ? image.readUInt16LE(offset) : image.readUInt32LE(offset);
    const descriptors = integer(16 + pointer);
    let offset = 16 + 8 * pointer + integer(16), found;
    for (let i = 0; i < descriptors; i++) {
        const type = image[offset++];
        if (type === 0) { offset += pointer; continue; }
        const count = image[offset++];
        if (type === 8) {
            const end = image.indexOf(0, offset);
            check(end >= offset, 'unterminated original floating initializer');
            if (image.subarray(offset, end).toString() === '1.25') {
                check(!found && count === 8, 'expected exactly one binary64 control initializer');
                found = {start: offset, end};
            }
            offset = end + 1;
        } else if (type === 1) { /* Uninitialized words carry no payload. */ }
        else if (type === 2 || type === 6 || type === 7) offset += count;
        else if (type === 3) offset += count * word;
        else if (type === 4 || type === 5) offset += count * pointer;
        else throw new Error('bad original initializer descriptor: ' + type);
    }
    check(found, 'control image lacks its 1.25 initializer');
    return Buffer.concat([image.subarray(0, found.start), Buffer.from(spelling), image.subarray(found.end)]);
}

async function main() {
    const args = {};
    for (let i = 2; i < process.argv.length; i += 2) {
        const key = process.argv[i], value = process.argv[i + 1];
        check(['--package', '--native-int', '--ackdir', '--platform', '--output'].includes(key)
            && value && !Object.hasOwn(args, key), 'expected --package DIR --native-int FILE '
            + '--ackdir DIR --platform em22|em24|em44 --output DIR');
        args[key] = key === '--platform' ? value : resolve(value);
    }
    check(Object.keys(args).length === 5 && ['em22', 'em24', 'em44'].includes(args['--platform']),
        'all arguments and a qualified EM model are required');
    const output = args['--output'], packagePath = args['--package'], ackdir = args['--ackdir'];
    check(output !== packagePath && !output.startsWith(packagePath + sep), 'output must be outside the package');
    await mkdir(output, {recursive: true});
    const report = {schemaVersion: 1, status: 'failed', platform: args['--platform'],
        scope: 'Actual native/Wasm full EM interpreter: argv/environment, binary files and seeking, '
            + 'compiled and injected decimal/IEEE binary64 initialization, array descriptor bounds, historical C/Pascal programs, '
            + 'and bounded malformed-load rejection. No hardware/platform promotion is implied.',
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
        const modulePath = resolve(packagePath, 'stage-em-int.mjs');
        await snapshot(modulePath); const wasm = await snapshot(resolve(packagePath, 'stage-em-int.wasm'));
        await snapshot(args['--native-int']); await snapshot(fileURLToPath(import.meta.url));
        for (const name of ['bin/ack', 'lib/ack/cpp.ansi', 'lib/ack/em_cemcom.ansi', 'lib/ack/em_pc',
            'lib/ack/em_opt', 'lib/ack/em_encode', 'lib/ack/em_ass', 'share/ack/descr/' + args['--platform'],
            ...['c-ansi.m', 'pascal.m', 'libc.a', 'libpascal.a', 'libsys.a', 'libend.a'].map(
                name => 'share/ack/' + args['--platform'] + '/' + name)]) await snapshot(resolve(ackdir, name));
        const cases = [];
        for (const opt of [0, 1]) {
            cases.push({id: 'compiled-ieee-initializers-O' + opt,
                image: await compile('compiled-ieee-initializers-O' + opt,
                    'tests/wasm/em22/float-initializers.c', [], opt),
                stdout: 'EM22 float initializers and arithmetic OK\n', warnings: [5, 42, 63]});
            cases.push({id: 'files-argv-float-O' + opt, image: await compile('host-O' + opt, 'tests/int/host.c', [], opt),
                args: ['marker', 'host.bin'], stdout: 'argv=marker\nfile=4 bytes\ndouble=3.375\n'
                    + 'signed=-2147483648\nunsigned=4294967295\n', outputFiles: {'host.bin': '4100420a'}, warnings: [5, 11]});
            for (const lower of [1, -3, 0]) {
                const prefix = 'array-lower-' + lower + '-O' + opt;
                const flags = ['-.c', '-DLOWER=' + lower];
                cases.push({id: prefix, image: await compile(prefix, 'tests/int/arrays.e', flags, opt), warnings: [5]});
                for (const operation of [1, 2, 3]) for (const [side, index] of [['below', lower - 1], ['above', lower + 3]]) {
                    const id = prefix + '-op' + operation + '-' + side;
                    cases.push({id, image: await compile(id, 'tests/int/arrays.e', [...flags,
                        '-DINDEX=' + index, '-DARRAY_OP=' + operation], opt), exit: 1, diagnostic: 'Array bound error'});
                }
            }
        }
        const legacyOpen = resolve(ROOT, 'tests/int/legacy-open.e'); await snapshot(legacyOpen);
        for (const opt of [0, 1]) {
            cases.push({id: 'monitor-O' + opt, image: await compile('monitor-O' + opt,
                'tests/int/monitor.c', [legacyOpen, '-DCHECK_READ_DESTINATION=1'], opt),
                stdout: 'monitor flags, errors and pipe: ok\n',
                outputFiles: {'monitor.bin': '4342', 'exclusive.bin': '6775617264'},
                // The raw address can produce a pointer-type warning and its shadow-type detail.
                outputModes: {'monitor.bin': 0o600, 'exclusive.bin': 0o640}, warnings: [5, 23, 47, 62]});
        }
        cases.push({id: 'monitor-wrong-oracle', image: await compile('monitor-wrong-oracle',
            'tests/int/monitor.c', [legacyOpen, '-DWRONG_EXPECTATION=1']), exit: 71, warnings: [5]});
        const wrong = await compile('array-wrong-oracle', 'tests/int/arrays.e', ['-.c', '-DWRONG_EXPECTATION=1']);
        cases.push({id: 'array-wrong-oracle', image: wrong, exit: 71, warnings: [5]});
        if (args['--platform'] === 'em44') {
            cases.push({id: 'array-unsigned-range', image: await compile('array-unsigned-range', 'tests/int/arrays.e',
                ['-.c', '-DLOWER=-2147483648', '-DINDEX=-2147483647', '-DRANGE=4294967295', '-DARRAY_OP=3',
                    '-DEXPECT_OFFSET=1']), warnings: [5]});
            for (const [lower, index] of [[2147483647, -2147483648], [-2147483648, 2147483647]]) {
                const id = 'array-subtraction-' + lower;
                cases.push({id, image: await compile(id, 'tests/int/arrays.e', ['-.c', '-DLOWER=' + lower,
                    '-DINDEX=' + index, '-DARRAY_OP=3', '-DEXPECT_OFFSET=0']), exit: 1, diagnostic: 'Array bound error'});
            }
        }
        const literal = await compile('literal', 'tests/int/literal.c');
        for (const [id, spelling, bits] of [
            ['exact-quarter', '1.25', '000000000000f43f'], ['decimal-rounding', '3.375', '0000000000000b40'],
            ['maximum-finite', '1.7976931348623157e308', 'ffffffffffffef7f'],
            ['minimum-normal', '2.2250738585072014e-308', '0000000000001000'],
            ['minimum-subnormal', '5e-324', '0100000000000000'], ['negative-zero', '-0.0', '0000000000000080'],
            ['positive-infinity', 'inf', '000000000000f07f'], ['negative-infinity', '-inf', '000000000000f0ff'],
            ['positive-nan', 'nan', '000000000000f87f'], ['negative-nan', '-nan', '000000000000f8ff'],
            ['large-exponent', '1e1000000000', '000000000000f07f'],
        ]) cases.push({id: 'literal-' + id, image: floatingInitializer(literal, spelling),
            stdout: bits + '\n', warnings: [5, 42, 63]});
        for (const [id, spelling] of [['empty', ''], ['missing-exponent', '1e'], ['extra-point', '1.2.3'],
            ['infinity-suffix', 'infjunk'], ['nan-payload', 'nan(0)'], ['hexadecimal', '0x1p0']])
            cases.push({id: 'literal-invalid-' + id, image: floatingInitializer(literal, spelling),
                exit: 1, diagnostic: 'Float garbled in loadfile'});
        for (const [id, mutate, diagnostic] of [
            ['bad-magic', bytes => { bytes.writeUInt16LE(0, 0); return bytes; }, 'Bad magic number'],
            ['bad-word-size', bytes => { bytes.writeUInt16LE(8, 8); return bytes; }, 'Bad wordsize'],
            ['truncated-header', bytes => bytes.subarray(0, 9), 'EOF reached during initialization'],
            ['truncated-data', bytes => bytes.subarray(0, bytes.length - 16), 'EOF reached during initialization'],
        ]) cases.push({id, image: mutate(Buffer.from(literal)), exit: 1, diagnostic});
        cases.push({id: 'historical-args-environment', image: await compile('historical-args', 'util/int/test/args.c'),
            args: ['one', 'two'], stdout: '# of args: 3\n\n$0=program.out\n$1=one\n$2=two\n\nEM_INT_CONTROL=yes\n', warnings: [5, 11]});
        cases.push({id: 'historical-pascal-closures', image: await compile('historical-awa', 'util/int/test/awa.p'),
            stdin: '2 4 6 -1\n', stdout: args['--platform'] === 'em44'
                ? '#elems:          3\nelems:          2          4          6\n'
                : '#elems:     3\nelems:     2     4     6\n', warnings: [5]});
        for (const fixture of cases) {
            const directory = resolve(output, 'run', fixture.id); await mkdir(directory, {recursive: true});
            for (const name of ['int.mess', ...Object.keys(fixture.outputFiles ?? {})])
                await rm(resolve(directory, name), {force: true});
            await writeFile(resolve(directory, 'program.out'), fixture.image);
            const command = ['program.out', ...(fixture.args ?? [])];
            const native = spawnSync(args['--native-int'], command, {argv0: 'em_int', cwd: directory, env: ENV,
                input: fixture.stdin ?? '', timeout: TIMEOUT, killSignal: 'SIGKILL', maxBuffer: LIMIT});
            const hosted = await boundedStage({fixture, wasm, moduleURL: pathToFileURL(modulePath).href});
            const nout = native.stdout ?? Buffer.alloc(0), wout = Buffer.from(hosted.stdout ?? []);
            const nerr = native.stderr?.toString() ?? '', werr = Buffer.from(hosted.stderr ?? []).toString();
            const nlog = (await readFile(resolve(directory, 'int.mess'))).toString();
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
                && nout.toString() === (fixture.stdout ?? '') && wout.equals(nout) && diagnosticOK
                && nlog === wlog && Object.values(files).every(file => file.passed);
            report.cases.push({id: fixture.id, passed, expectedExit: fixture.exit ?? 0,
                expectedStdout: fixture.stdout ?? '', expectedDiagnostic: fixture.diagnostic,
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
    check(report.status === 'passed', 'EM interpreter controls failed: ' + resolve(output, 'qualification.json'));
    console.log('Full EM interpreter ' + args['--platform'] + ': ' + report.cases.length + ' native/Wasm controls passed');
}

if (isMainThread) await main();
else await stage();
