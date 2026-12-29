/* Compare the real native and wasm32 f2c frontends, including failed inputs. */
import {createHash} from 'node:crypto';
import {mkdir, readFile, writeFile} from 'node:fs/promises';
import {dirname, resolve, sep} from 'node:path';
import {spawnSync} from 'node:child_process';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {isMainThread, parentPort, Worker, workerData} from 'node:worker_threads';

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const check = (condition, message) => { if (!condition) throw new Error(message); };

async function stage() {
    const {fixture, moduleURL, wasmBytes} = workerData;
    const input = new TextEncoder().encode(fixture.source);
    const stdout = [], stderr = [];
    let position = 0, captured = 0, aborted = false, exitCode = null, crash = null;
    const capture = destination => byte => {
        if (byte == null) return;
        check(++captured <= 1024 * 1024, 'frontend output limit exceeded');
        destination.push(byte);
    };
    const text = destination => value => {
        for (const byte of new TextEncoder().encode(String(value) + '\n')) capture(destination)(byte);
    };
    try {
        const {default: factory} = await import(moduleURL);
        const module = await factory({noInitialRun: true, wasmBinary: wasmBytes,
            stdin: () => position < input.length ? input[position++] : null,
            stdout: capture(stdout), stderr: capture(stderr),
            print: text(stdout), printErr: text(stderr), onAbort() { aborted = true; },
            preRun: [instance => {
                instance.FS.mkdir('/work'); instance.FS.chdir('/work');
                for (const [path, content] of Object.entries(fixture.files ?? {})) {
                    instance.FS.mkdirTree(dirname('/work/' + path));
                    instance.FS.writeFile(path, new TextEncoder().encode(content));
                }
            }],
        });
        try { exitCode = module.callMain(['-A', ...(fixture.flags ?? [])]); }
        catch (error) {
            if (error?.name === 'ExitStatus') exitCode = error.status;
            else throw error;
        }
    } catch (error) { crash = {name: error.name, message: error.message}; }
    parentPort.postMessage({exitCode, aborted, crash,
        stdout: Uint8Array.from(stdout), stderr: new TextDecoder().decode(Uint8Array.from(stderr))});
}

async function boundedStage(data) {
    return await new Promise(resolveResult => {
        const worker = new Worker(new URL(import.meta.url), {workerData: data, execArgv: []});
        let settled = false;
        const finish = async result => {
            if (settled) return;
            settled = true; clearTimeout(timer); await worker.terminate(); resolveResult(result);
        };
        const timer = setTimeout(() => void finish({timedOut: true}), 15000);
        worker.on('message', value => void finish({timedOut: false, ...value}));
        worker.on('error', error => void finish({timedOut: false, crash: {name: error.name, message: error.message}}));
        worker.on('exit', code => {
            if (!settled) void finish({timedOut: false, crash: {name: 'WorkerExit', message: String(code)}});
        });
    });
}

async function main() {
    const args = {};
    for (let i = 2; i < process.argv.length; i += 2) {
        check(['--package', '--native-f2c', '--output'].includes(process.argv[i]) && process.argv[i + 1],
            'usage: fortran-host.mjs --package DIR --native-f2c FILE --output DIR');
        args[process.argv[i]] = resolve(process.argv[i + 1]);
    }
    check(Object.keys(args).length === 3, 'all three arguments are required');
    const packagePath = args['--package'], output = args['--output'];
    check(output !== packagePath && !output.startsWith(packagePath + sep), 'output must be outside the package');
    await mkdir(output, {recursive: true});
    const wasm = await readFile(resolve(packagePath, 'stage-f2c.wasm'));
    const modulePath = resolve(packagePath, 'stage-f2c.mjs');
    const fixtures = new URL('./fortran/', import.meta.url);
    const source = name => readFile(new URL(name, fixtures), 'utf8');
    const cases = [
        {id: 'hello', source: await source('hello.f')},
        {id: 'arrays-include-call', source: await source('integers.f'), files: {'values.inc': await source('values.inc')}},
        {id: 'separate-function', source: await source('square.f')},
        {id: 'include-search', source: "      PROGRAM P\n      INCLUDE 'values.inc'\n      WRITE(*,*) N\n      END\n",
            flags: ['-Jfirst', '-Jsecond'], files: {'first/values.inc': '      INTEGER N\n      PARAMETER (N=42)\n',
                'second/values.inc': '      THIS MUST NOT BE READ\n'}},
        {id: 'host-width-constants', source: '      PROGRAM W\n      INTEGER I,J\n      DOUBLE PRECISION D\n'
            + '      DATA I /2147483647/, J /-2147483647/\n      DATA D /1.2345678901234567D0/\n'
            + '      WRITE(*,*) I,J,D\n      END\n'},
        {id: 'bit-constants', source: await source('../../fortran/bit-constants.f')},
        {id: 'bit-overflow', rejected: true,
            source: "      PROGRAM BAD\n      I=Z'100000000'\n      END\n"},
        {id: 'decimal-constants', source: await source('../../fortran/decimal-constants.f')},
        {id: 'decimal-overflow', rejected: true,
            source: "      PROGRAM BAD\n      I=18446744073709551617\n      END\n"},
        {id: 'zero-label', rejected: true, source: "      PROGRAM BAD\n      GOTO 0\n      END\n"},
        {id: 'wrapped-label', rejected: true,
            source: "      PROGRAM BAD\n      GOTO 4294967297\n    1 CONTINUE\n      END\n"},
        {id: 'invalid-syntax', rejected: true, source: '      PROGRAM BAD\n      X = @\n      END\n'},
        {id: 'missing-include', rejected: true,
            source: "      PROGRAM BAD\n      INCLUDE 'missing.inc'\n      END\n"},
    ];
    const report = {schemaVersion: 1, status: 'failed', scope: 'Native/wasm32 frontend C-output and diagnostic controls; '
        + 'complete target programs are checked separately by the language-target matrix.',
        nativeFrontendSha256: hash(await readFile(args['--native-f2c'])),
        moduleSha256: hash(await readFile(modulePath)), wasmSha256: hash(wasm),
        harnessSha256: hash(await readFile(fileURLToPath(import.meta.url))), node: process.version, cases: []};
    try {
        for (const fixture of cases) {
            const directory = resolve(output, fixture.id);
            await mkdir(directory, {recursive: true});
            await writeFile(resolve(directory, 'input.f'), fixture.source);
            for (const [name, content] of Object.entries(fixture.files ?? {})) {
                const path = resolve(directory, name);
                await mkdir(dirname(path), {recursive: true}); await writeFile(path, content);
            }
            const native = spawnSync(args['--native-f2c'], ['-A', ...(fixture.flags ?? [])], {
                cwd: directory, input: fixture.source, timeout: 15000, killSignal: 'SIGKILL', maxBuffer: 1024 * 1024});
            const hosted = await boundedStage({fixture, wasmBytes: wasm, moduleURL: pathToFileURL(modulePath).href});
            const nativeOutput = native.stdout ?? Buffer.alloc(0), hostedOutput = Buffer.from(hosted.stdout ?? []);
            await writeFile(resolve(directory, 'native.c'), nativeOutput);
            await writeFile(resolve(directory, 'wasm.c'), hostedOutput);
            const healthy = !native.error && !native.signal && Number.isInteger(native.status)
                && !hosted.timedOut && !hosted.aborted && !hosted.crash && Number.isInteger(hosted.exitCode);
            const same = nativeOutput.equals(hostedOutput);
            const passed = healthy && (fixture.rejected
                ? native.status !== 0 && hosted.exitCode !== 0
                : native.status === 0 && hosted.exitCode === 0 && nativeOutput.length > 0 && same);
            report.cases.push({id: fixture.id, passed, rejected: !!fixture.rejected,
                sourceSha256: hash(fixture.source), nativeExit: native.status, nativeSignal: native.signal,
                nativeError: native.error?.message, nativeStderr: native.stderr?.toString(),
                wasmExit: hosted.exitCode, wasmCrash: hosted.crash, wasmAborted: hosted.aborted,
                wasmTimedOut: hosted.timedOut, wasmStderr: hosted.stderr,
                nativeSha256: hash(nativeOutput), wasmSha256: hash(hostedOutput), identicalC: same});
        }
        report.status = report.cases.every(row => row.passed) ? 'passed' : 'failed';
    } finally { await writeFile(resolve(output, 'qualification.json'), JSON.stringify(report, null, 2) + '\n'); }
    check(report.status === 'passed', 'Fortran frontend controls failed: ' + resolve(output, 'qualification.json'));
    console.log('Fortran native/wasm frontend: ' + report.cases.length + ' controls passed');
}

if (isMainThread) await main();
else await stage();
