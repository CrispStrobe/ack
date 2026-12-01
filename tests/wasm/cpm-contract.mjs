/* Execute the public CP/M runner in Node and real browser module workers.
 * Small 8080 programs below are independently authored byte-level oracles;
 * their expected console bytes and disk records do not come from the runner.
 */
const encode = value => new TextEncoder().encode(value);
const decode = value => new TextDecoder().decode(value);
const bytes64 = bytes => btoa(Array.from(bytes, byte => String.fromCharCode(byte)).join(''));
const unbase64 = text => Uint8Array.from(atob(text), value => value.charCodeAt(0));
const same = (a, b) => a.length === b.length && a.every((value, i) => value === b[i]);
function check(condition, message) { if (!condition) throw new Error(message); }

// Node Buffer.slice() aliases its input. A subclass with the same behavior
// exercises that ownership risk in browser engines without importing Node.
class AliasingBytes extends Uint8Array {
    slice(start, end) { return this.subarray(start, end); }
}
const ownedBytes = value => typeof Buffer === 'function' ? Buffer.from(value) : new AliasingBytes(value);
const ownedType = () => typeof Buffer === 'function' ? 'Node Buffer' : 'Uint8Array subclass with aliasing slice';

class Program {
    constructor() { this.bytes = []; this.labels = new Map(); this.references = []; }
    emit(...bytes) { this.bytes.push(...bytes); return this; }
    word(opcode, value) { return this.emit(opcode, value & 255, value >> 8); }
    label(name) { this.labels.set(name, 0x100 + this.bytes.length); return this; }
    jump(opcode, label) { this.references.push([this.bytes.length + 1, label]); return this.emit(opcode, 0, 0); }
    bdos(number, address) {
        if (address !== undefined) this.word(0x11, address); // LXI D,address
        return this.emit(0x0e, number, 0xcd, 5, 0); // MVI C,number; CALL 5
    }
    printA() { return this.emit(0x5f).bdos(2); } // MOV E,A
    pad(address) {
        check(address >= 0x100 + this.bytes.length, 'fixture overlaps data');
        while (0x100 + this.bytes.length < address) this.bytes.push(0);
        return this;
    }
    finish() {
        for (const [at, label] of this.references) {
            check(this.labels.has(label), 'missing assembler label: ' + label);
            const address = this.labels.get(label);
            this.bytes[at] = address & 255; this.bytes[at + 1] = address >> 8;
        }
        return Uint8Array.from(this.bytes);
    }
}

function outputProgram(bytes) {
    const p = new Program();
    for (const byte of bytes) p.emit(0x1e, byte).bdos(2); // MVI E,byte
    return p.emit(0xc9).finish(); // RET to injected exit sentinel
}

function echoProgram(count) {
    const p = new Program();
    for (let i = 0; i < count; i++) p.bdos(1).printA();
    return p.emit(0xc9).finish();
}

function directInputResultProgram(count) {
    const p = new Program();
    for (let i = 0; i < count; i++) {
        // ACK's BDOS wrapper returns HL. Prime it independently to expose
        // a function-6 implementation which updates only A.
        p.word(0x21, 0xa55a).bdos(6, 0xff).emit(0x5d).bdos(2); // MOV E,L
    }
    return p.emit(0xc9).finish();
}

function fcb(name) {
    const [stem, extension = ''] = name.toUpperCase().split('.');
    return [0, ...encode(stem.padEnd(8, ' ') + extension.padEnd(3, ' ')), ...Array(24).fill(0)];
}

function writeFileProgram() {
    const p = new Program();
    p.bdos(22, 0x200).printA().bdos(26, 0x300);
    p.bdos(21, 0x200).printA().bdos(16, 0x200).printA().emit(0xc9);
    p.pad(0x200).emit(...fcb('result.bin')).pad(0x300);
    p.emit(...Array.from({length: 128}, (_, i) => i ^ 0xa5));
    return p.finish();
}

function readFileProgram() {
    const p = new Program();
    p.bdos(15, 0x200).printA().bdos(26, 0x300).bdos(20, 0x200).printA();
    p.word(0x21, 0x300).emit(0x06, 128).label('bytes'); // LXI H; MVI B,128
    p.emit(0x5e, 0xe5, 0xc5).bdos(2); // MOV E,M; PUSH H; PUSH B
    p.emit(0xc1, 0xe1, 0x23, 0x05).jump(0xc2, 'bytes'); // POP B,H; INX H; DCR B; JNZ
    p.bdos(20, 0x200).printA().bdos(16, 0x200).printA().emit(0xc9);
    return p.pad(0x200).emit(...fcb('input.bin')).finish();
}

function missingFileProgram() {
    return new Program().bdos(15, 0x200).printA().emit(0xc9)
        .pad(0x200).emit(...fcb('result.bin')).finish();
}

function oversizedFileProgram() {
    const p = new Program();
    p.bdos(22, 0x200).bdos(26, 0x300).bdos(34, 0x200).emit(0xc9);
    const target = fcb('large.bin');
    target[34] = 0x20; // random record 8192: its 128 bytes exceed a 1 MiB disk.
    return p.pad(0x200).emit(...target).finish();
}

function argumentsProgram() {
    return new Program().word(0x21, 0x81).label('next').emit(0x7e, 0xb7)
        .emit(0xc8, 0x5f, 0xe5).bdos(2).emit(0xe1, 0x23)
        .jump(0xc3, 'next').finish(); // MOV A,M; ORA A; RZ; MOV E,A; PUSH/POP H
}

function record(result) {
    check(Number.isInteger(result.exitCode), 'runner omitted integer exitCode');
    check(result.stdout instanceof Uint8Array && result.stderr instanceof Uint8Array,
        'runner must return raw stdout/stderr bytes');
    check(Number.isInteger(result.steps) && result.steps > 0, 'runner omitted executed instruction count');
    check(result.files && typeof result.files === 'object' && !Array.isArray(result.files),
        'runner omitted the isolated file snapshot');
    const files = {};
    for (const [name, bytes] of Object.entries(result.files)) {
        check(bytes instanceof Uint8Array, 'runner file is not bytes: ' + name);
        files[name] = bytes64(bytes);
    }
    check(!Object.hasOwn(files, 'program.com'), 'internal executable leaked into file results');
    return {exitCode: result.exitCode, steps: result.steps,
        stdoutBase64: bytes64(result.stdout), stderrBase64: bytes64(result.stderr), files};
}

async function rejection(action, expected) {
    let error;
    try { await action(); } catch (failure) { error = failure; }
    check(error, 'request should reject with ' + expected);
    const allowed = Array.isArray(expected) ? expected : [expected];
    check(allowed.includes(error.code), `expected ${allowed.join('/')}, got ${error.code}: ${error.message}`);
    return {name: error.name, code: error.code, message: error.message,
        steps: error.steps, stdoutBase64: error.stdout instanceof Uint8Array ? bytes64(error.stdout) : undefined,
        stderrBase64: error.stderr instanceof Uint8Array ? bytes64(error.stderr) : undefined};
}

export async function qualifyCpm(createCpmRunner, cases, baseURL) {
    const report = {schemaVersion: 1, status: 'running', cells: [], controls: []};
    const runner = createCpmRunner({baseURL, timeoutMs: 15000});
    const ret = Uint8Array.of(0xc9);
    const loop = Uint8Array.of(0xc3, 0x00, 0x01); // JMP 0100
    const marker = Uint8Array.of(0, 0x7f, 0x80, 0xff, 0x0a, 0x0d);
    const markerProgram = outputProgram(marker);

    async function runControl(name, request, expected, expectedFiles = {}, exitCode = 0) {
        const input = {artifactBase64: bytes64(request.artifact),
            stdinBase64: bytes64(typeof request.stdin === 'string' ? encode(request.stdin) : request.stdin ?? []),
            args: request.args ?? [], files: Object.fromEntries(Object.entries(request.files ?? {})
                .map(([key, value]) => [key, bytes64(value)]))};
        const result = await runner.run(request);
        const entry = {name, status: 'failed', input, expectedExitCode: exitCode,
            expectedStdoutBase64: bytes64(expected), expectedFiles: Object.fromEntries(
                Object.entries(expectedFiles).map(([key, value]) => [key, bytes64(value)])), result: record(result)};
        report.controls.push(entry);
        check(result.exitCode === exitCode, name + ': wrong exit status');
        check(same(result.stdout, expected), name + ': wrong raw console output');
        check(result.stderr.length === 0, name + ': unexpected diagnostic output');
        check(JSON.stringify(Object.keys(result.files).sort()) === JSON.stringify(Object.keys(expectedFiles).sort()),
            name + ': wrong file inventory');
        for (const [path, bytes] of Object.entries(expectedFiles)) {
            check(same(result.files[path], bytes), name + ': wrong file bytes: ' + path);
        }
        entry.status = 'passed';
        return result;
    }

    async function rejected(name, action, code) {
        const error = await rejection(action, code);
        report.controls.push({name, status: 'passed', expectedCode: code, error});
        return error;
    }

    async function recovery(name) { await runControl(name, {artifact: markerProgram}, marker); }

    try {
        check(Array.isArray(cases) && cases.length > 0, 'native cases are required');
        for (const fixture of cases) {
            const artifact = unbase64(fixture.artifactBase64);
            const result = await runner.run({artifact});
            const entry = {id: fixture.id, language: fixture.language, optimize: fixture.optimize,
                status: 'failed', ...record(result)};
            report.cells.push(entry);
            check(result.exitCode === 0, fixture.id + ': guest exited unsuccessfully');
            check(same(result.stdout, unbase64(fixture.stdoutBase64)), fixture.id + ': native raw stdout differs');
            check(result.stderr.length === 0, fixture.id + ': unexpected stderr');
            check(decode(result.stdout).replace(/\r\n/g, '\n') === fixture.expectedOutput,
                fixture.id + ': independently expected text differs');
            check(Object.keys(result.files).length === 0, fixture.id + ': unexpected guest files');
            entry.status = 'passed';
        }

        await runControl('raw-binary-console', {artifact: markerProgram}, marker);
        await runControl('binary-input-and-lf-contract', {
            artifact: echoProgram(5), stdin: Uint8Array.of(0, 0x80, 0xff, 10, 65),
        }, Uint8Array.of(0, 0x80, 0xff, 13, 65));
        await runControl('direct-input-hl-result-and-empty-poll', {
            artifact: directInputResultProgram(4), stdin: Uint8Array.of(0, 0xff, 81),
        }, Uint8Array.of(0, 0xff, 81, 0));
        await runControl('string-console-input', {artifact: echoProgram(2), stdin: 'Q\n'}, Uint8Array.of(81, 13));
        await runControl('stdin-isolated-eof', {artifact: echoProgram(1)}, Uint8Array.of(0));
        await runControl('warmboot-nonzero-exit', {
            artifact: new Program().word(0x11, 0x2500).bdos(108).word(0xc3, 0).finish(),
        }, new Uint8Array(), {}, 37);
        await runControl('warmboot-exit-isolated', {artifact: new Program().word(0xc3, 0).finish()}, new Uint8Array());
        await runControl('command-tail-uppercase', {artifact: argumentsProgram(), args: ['alpha', 'beta']}, encode('ALPHA BETA'));
        await runControl('command-tail-dash-arguments', {artifact: argumentsProgram(), args: ['-h', '--flag']}, encode('-H --FLAG'));
        await runControl('memory-write', {artifact: Uint8Array.of(0x21, 0, 0x50, 0x36, 0xa5, 0xc9)}, new Uint8Array());
        await runControl('memory-isolated', {artifact: new Program().word(0x3a, 0x5000).printA().emit(0xc9).finish()}, Uint8Array.of(0));

        const disk = Uint8Array.from({length: 128}, (_, i) => i ^ 0xa5);
        await runControl('create-write-close-file', {artifact: writeFileProgram()}, Uint8Array.of(0, 0, 0), {'result.bin': disk});
        await runControl('guest-files-isolated', {artifact: missingFileProgram()}, Uint8Array.of(0xff));
        await runControl('read-eof-close-file', {artifact: readFileProgram(), files: {'INPUT.BIN': disk}},
            Uint8Array.from([0, 0, ...disk, 1, 0]), {'input.bin': disk});

        const suppliedProgram = markerProgram.slice(), suppliedInput = Uint8Array.of(1, 2, 3), suppliedFile = disk.slice();
        const ownedRun = runner.run({artifact: suppliedProgram, stdin: suppliedInput, files: {'OWNED.BIN': suppliedFile}});
        suppliedProgram.fill(0); suppliedInput.fill(0); suppliedFile.fill(0);
        const owned = await ownedRun;
        check(same(owned.stdout, marker) && same(owned.files['owned.bin'], disk), 'caller mutation changed snapshotted inputs');
        check(suppliedProgram.length === markerProgram.length && suppliedInput.length === 3 && suppliedFile.length === 128,
            'runner detached caller input buffers');
        report.controls.push({name: 'copied-input-ownership', status: 'passed', result: record(owned)});

        const aliasedArtifact = ownedBytes(markerProgram);
        const artifactRun = runner.run({artifact: aliasedArtifact});
        aliasedArtifact.fill(0xc9);
        const artifactResult = await artifactRun;
        check(same(artifactResult.stdout, marker), 'aliased artifact bytes changed after run()');
        report.controls.push({name: 'aliasing-artifact-ownership', inputType: ownedType(),
            status: 'passed', result: record(artifactResult)});
        const aliasedInput = ownedBytes([0xa5]);
        const stdinRun = runner.run({artifact: echoProgram(1), stdin: aliasedInput});
        aliasedInput.fill(0);
        const stdinResult = await stdinRun;
        check(same(stdinResult.stdout, Uint8Array.of(0xa5)), 'aliased stdin bytes changed after run()');
        report.controls.push({name: 'aliasing-stdin-ownership', inputType: ownedType(),
            status: 'passed', result: record(stdinResult)});
        const aliasedFile = ownedBytes([0x12, 0x34]);
        const fileRun = runner.run({artifact: ret, files: {'OWNED.BIN': aliasedFile}});
        aliasedFile.fill(0);
        const fileResult = await fileRun;
        check(same(fileResult.files['owned.bin'], Uint8Array.of(0x12, 0x34)), 'aliased file bytes changed after run()');
        report.controls.push({name: 'aliasing-file-ownership', inputType: ownedType(),
            status: 'passed', result: record(fileResult)});

        const occupied = runner.run({artifact: markerProgram});
        await rejected('busy-client', () => runner.run({artifact: ret}), 'BUSY');
        check(same((await occupied).stdout, marker), 'busy rejection damaged active run');

        const limited = await rejected('instruction-limit', () => runner.run({artifact: loop, maxSteps: 1000}), 'STEP_LIMIT');
        check(limited.steps === 1000, 'instruction limit lacks exact bounded instruction count');
        await recovery('recovery-after-instruction-limit');
        const foreverOutput = new Program().emit(0x1e, 65).bdos(2).word(0xc3, 0x100).finish();
        const outputLimited = await rejected('output-limit', () => runner.run({artifact: foreverOutput, maxOutputBytes: 32}), 'OUTPUT_LIMIT');
        if (outputLimited.stdoutBase64 !== undefined) {
            check(unbase64(outputLimited.stdoutBase64).length <= 32, 'output exceeded requested bound');
        }
        await recovery('recovery-after-output-limit');
        await rejected('generated-file-limit', () => runner.run({artifact: oversizedFileProgram()}), 'FILE_LIMIT');
        await recovery('recovery-after-file-limit');

        const unsupported = await runner.run({artifact: new Program().bdos(127).emit(0xc9).finish()});
        check(unsupported.exitCode !== 0 && decode(unsupported.stderr).includes('unimplemented bdos entry 127'),
            'unsupported BDOS operation was silently accepted');
        report.controls.push({name: 'unsupported-bdos-explicit', status: 'passed', result: record(unsupported)});

        const unterminated = await rejected('bdos-string-output-limit', () => runner.run({
            artifact: new Program().bdos(9, 0x8000).emit(0xc9).finish(), maxOutputBytes: 32,
        }), 'OUTPUT_LIMIT');
        check(unbase64(unterminated.stdoutBase64).length === 32 && unterminated.steps < 1000,
            'unterminated BDOS output did not stop at the requested byte limit');
        // These malformed pointers must never reach host memory. They are not
        // replayed in the older, unguarded native runner.
        for (const [name, artifact] of [
            ['bdos-fcb-crosses-ram', new Program().bdos(15, 0xffff).emit(0xc9).finish()],
            ['bdos-line-header-crosses-ram', new Program().bdos(10, 0xffff).emit(0xc9).finish()],
            ['bdos-line-data-crosses-ram', new Program().word(0x21, 0xfffc).emit(0x36, 16)
                .bdos(10, 0xfffc).emit(0xc9).finish()],
            ['bdos-search-dma-crosses-ram', new Program().bdos(26, 0xffff).bdos(18).emit(0xc9).finish()],
        ]) {
            const bounded = await runner.run({artifact});
            check(bounded.exitCode === 1 && decode(bounded.stderr).includes('64 KiB RAM'),
                name + ': invalid guest buffer was not diagnosed');
            report.controls.push({name, status: 'passed', guestArtifactBase64: bytes64(artifact), result: record(bounded)});
        }

        const preAborted = new AbortController(); preAborted.abort();
        await rejected('pre-aborted', () => runner.run({artifact: ret}, {signal: preAborted.signal}), 'ABORTED');
        const abort = new AbortController(); let actualStart = false;
        const began = performance.now();
        await rejected('cancel-active-worker', () => runner.run({artifact: loop, maxSteps: 500000000}, {
            signal: abort.signal,
            onProgress(event) { if (event.event === 'start' && event.stage === 'cpmemu') { actualStart = true; abort.abort(); } },
        }), 'ABORTED');
        check(actualStart && performance.now() - began < 10000, 'active cancellation was not promptly observed');
        await recovery('recovery-after-cancellation');
        await rejected('worker-timeout', () => runner.run({artifact: loop, maxSteps: 500000000}, {timeoutMs: 1}), 'TIMEOUT');
        await recovery('recovery-after-timeout');

        const invalid = ['INVALID_REQUEST', 'INPUT_LIMIT', 'UNSUPPORTED_OPTION'];
        for (const [name, request] of [
            ['missing-request', null], ['missing-artifact', {}], ['wrong-artifact-type', {artifact: 'RET'}],
            ['empty-artifact', {artifact: new Uint8Array()}], ['oversized-artifact', {artifact: new Uint8Array(0xfdfd)}],
            ['unknown-request-field', {artifact: ret, nativePath: '/etc/passwd'}],
            ['invalid-stdin', {artifact: ret, stdin: 7}], ['oversized-stdin', {artifact: ret, stdin: new Uint8Array(1048577)}],
            ['nul-argument', {artifact: ret, args: ['a\0b']}], ['overlong-command-tail', {artifact: ret, args: ['x'.repeat(126)]}],
            ['zero-instructions', {artifact: ret, maxSteps: 0}], ['fractional-instructions', {artifact: ret, maxSteps: 1.5}],
            ['infinite-instructions', {artifact: ret, maxSteps: Infinity}], ['oversized-instructions', {artifact: ret, maxSteps: 500000001}],
            ['zero-output-limit', {artifact: ret, maxOutputBytes: 0}], ['oversized-output-limit', {artifact: ret, maxOutputBytes: 4194305}],
            ['file-traversal', {artifact: ret, files: {'../escape': disk}}],
            ['file-subdirectory', {artifact: ret, files: {'nested/a.bin': disk}}],
            ['file-case-collision', {artifact: ret, files: {'A.BIN': disk, 'a.bin': disk}}],
            ['reserved-program-file', {artifact: ret, files: {'PROGRAM.COM': disk}}],
            ['long-file-basename', {artifact: ret, files: {'123456789.bin': disk}}],
            ['oversized-files', {artifact: ret, files: {'BIG.BIN': new Uint8Array(1048577)}}],
        ]) await rejected(name, () => runner.run(request), invalid);
        await rejected('invalid-signal', () => runner.run({artifact: ret}, {signal: {}}), invalid);
        await rejected('invalid-timeout', () => runner.run({artifact: ret}, {timeoutMs: 0}), invalid);
        await recovery('recovery-after-invalid-requests');

        const disposable = createCpmRunner({baseURL});
        let disposedAtStart = false;
        await rejected('dispose-active-worker', () => disposable.run({artifact: loop, maxSteps: 500000000}, {
            onProgress(event) { if (event.event === 'start') { disposedAtStart = true; disposable.dispose(); } },
        }), 'ABORTED');
        check(disposedAtStart, 'dispose did not occur after worker start');
        await rejected('disposed-client', () => disposable.run({artifact: ret}), 'DISPOSED');
        await recovery('independent-client-after-dispose');
        report.status = 'passed';
    } catch (error) {
        report.status = 'failed'; report.error = {name: error.name, message: error.message, code: error.code};
    } finally { runner.dispose(); }
    return report;
}
