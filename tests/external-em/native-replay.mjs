/* Compare one packaged Pascal helper on the worker and native POSIX backends. */
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createNativeEmRunner} from '../../examples/brickwright/native-em-runner.mjs';
import {qualifyFileStorage} from '../wasm/standalone-em-runner.mjs';
import {qualifyPascalClock} from '../wasm/pascal-debug-clock.mjs';

const [packageDir, interpreter] = process.argv.slice(2);
assert.ok(packageDir && interpreter, 'Supply a Wasm SDK directory and a native em_int executable');
const baseURL = pathToFileURL(resolve(packageDir) + sep);
const {createCompiler} = await import(new URL('ack.mjs', baseURL));
const {createEmRunner} = await import(new URL('em.mjs', baseURL));
const {makePascalDebugMap, openPascalDebugReplay} = await import(new URL('pascal-debug-map.mjs', baseURL));
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const report = {
    host: process.platform + '-' + process.arch, node: process.version,
    manifestSha256: sha(await readFile(new URL('manifest.json', baseURL))),
    nativeRunnerSha256: sha(await readFile(interpreter)), models: {}
};

async function inspect(runner, inputs) {
    const open = () => openPascalDebugReplay({runner, ...inputs});
    const replay = await open();
    const first = {breakpoints: [replay.spans.top]};
    const {lineStop} = await replay.run(first);
    assert.equal(lineStop.line, 10);
    // A native breakpoint diagnostic is not guest output.
    const quiet = await runner.run({artifact: inputs.artifact, lineStop: first, maxOutputBytes: 1});
    assert.deepEqual(quiet.lineStop, lineStop);
    assert.equal(quiet.stderr.length, 0);
    const number = await replay.readParameter(lineStop, 'number');
    assert.equal(number.value, -7);
    replay.cancel();
    await assert.rejects(replay.readParameter(lineStop, 'number'), {code: 'ABORTED'});
    await assert.rejects(replay.run({after: lineStop.events, step: 'into'}), {code: 'ABORTED'});

    const fresh = await open();
    await assert.rejects(fresh.readParameter(lineStop, 'number'), {code: 'INVALID_DEBUG_STOP'});
    assert.deepEqual((await fresh.run(first)).lineStop, lineStop);
    const nested = await fresh.run({after: lineStop.events, breakpoints: [fresh.spans.inner]});
    const inner = await fresh.readParameter(nested.lineStop, 'number');
    assert.equal(inner.value, -9);
    const returned = await fresh.run({after: nested.lineStop.events, step: 'out', frame: nested.lineStop.frame});
    assert.ok(returned.lineStop);
    const limit = lineStop.instructionsExecuted;
    const run = instructionLimit => runner.run({artifact: inputs.artifact, lineStop: first, instructionLimit});
    assert.deepEqual((await run(limit)).lineStop, lineStop);
    let nextPC;
    await assert.rejects(run(limit - 1), error => {
        assert.equal(error.code, 'INSTRUCTION_LIMIT');
        assert.equal(error.instructionsExecuted, limit - 1);
        assert.ok(Number.isInteger(error.nextPC));
        nextPC = error.nextPC;
        return true;
    });
    const result = await fresh.run();
    assert.equal(result.exitCode, 0);
    assert.equal(result.stderr.length, 0);
    const stdout = new TextDecoder().decode(result.stdout);
    assert.equal(stdout, '323\n323\n');
    return {lineStop, number, inner, stepOut: returned.lineStop, shortBudgetPC: nextPC, stdout};
}

async function controls(runner, artifact) {
    const run = (args, options) => runner.run({artifact, args}, options);
    const bad = artifact.slice();
    bad[6] = 4;
    await assert.rejects(runner.run({artifact: bad}), {code: 'UNSUPPORTED_IMAGE_VERSION'});
    await assert.rejects(runner.run({artifact, files: {a: new Uint8Array()}}), {code: 'UNSUPPORTED_OPTION'});
    await assert.rejects(runner.run({artifact, maxOutputBytes: 5}), {code: 'OUTPUT_LIMIT'});
    const message = new Error('stop output');
    await assert.rejects(run(['spin'], {onStdout: () => { throw message; }}), error => error === message);
    const controller = new AbortController();
    const pending = run(['spin'], {signal: controller.signal, onStdout: () => controller.abort()});
    await assert.rejects(run([]), {code: 'BUSY'});
    await assert.rejects(pending, {name: 'AbortError', code: 'ABORTED'});
    await assert.rejects(run(['spin'], {timeoutMs: 200}), {code: 'TIMEOUT'});
    for (const [stdin, status] of [[Uint8Array.of(255), 0], [new Uint8Array(), 4]]) {
        const result = await runner.run({artifact, args: ['read-byte'], stdin});
        assert.equal(result.exitCode, status);
        assert.deepEqual([...result.stdout], [...Buffer.from('ready\n'), ...stdin]);
    }
    await assert.rejects(run(['spin'], {onStdout: () => runner.dispose()}), {code: 'ABORTED'});
    await assert.rejects(run([]), {code: 'DISPOSED'});
}

report.clock = await qualifyPascalClock(baseURL, undefined, () => createNativeEmRunner(interpreter));
assert.deepEqual(report.clock, await qualifyPascalClock(baseURL));
const compiler = createCompiler({baseURL});
const wasm = createEmRunner({baseURL});
const native = createNativeEmRunner(interpreter);
try {
    const file = 'parameters.p';
    const source = await readFile(new URL('../wasm/pascal/parameters.p', import.meta.url), 'utf8');
    for (const target of ['em22', 'em44']) {
        const request = {target, language: 'pascal', lineNumbers: true, optimize: 0,
            debugSymbols: true, files: {[file]: source}};
        const {artifact, debugSymbols} = await compiler.compile(request);
        const map = await makePascalDebugMap(request, artifact, {top: {file, line: 10}, inner: {file, line: 6}});
        const inputs = {request, artifact, map, debugSymbols, instructionLimit: 100000};
        const observed = await inspect(native, inputs);
        assert.deepEqual(observed, await inspect(wasm, inputs));
        report.models[target] = {imageSha256: sha(artifact), ...observed};
    }
    const sourceC = await readFile(new URL('../wasm/em44-stdout.c', import.meta.url));
    const {artifact} = await compiler.compile({language: 'c', target: 'em44', optimize: 0, files: {'stream.c': sourceC}});
    await controls(native, artifact);
    assert.equal(native.sessionCapabilities.version, 1);
    assert.equal(native.sessionCapabilities.files, 'disabled');
    assert.equal(native.sessionCapabilities.stdin, 'buffered-eof');

    const boundedRunner = () => createNativeEmRunner(interpreter, {fileLimits: true});
    if (process.platform === 'linux' || process.platform === 'win32') {
        const bounded = boundedRunner();
        try {
            const input = Uint8Array.of(0, 255, 65);
            const first = bounded.run({artifact, files: {'binary.dat': input}});
            input.fill(0);
            const result = await first;
            assert.deepEqual([...result.files['binary.dat']], [0, 255, 65]);
            assert.deepEqual(Object.keys((await bounded.run({artifact})).files), []);
            await assert.rejects(bounded.run({artifact, files: {'int.core': input}}), {code: 'FILE_PATH'});
            report.fileStorage = await qualifyFileStorage(bounded, artifact);
            assert.deepEqual(report.fileStorage, await qualifyFileStorage(wasm, artifact));
        } finally {
            bounded.dispose();
        }
    } else {
        assert.throws(boundedRunner, {code: 'UNSUPPORTED_OPTION'});
    }
    report.console = {imageSha256: sha(artifact), inputExit: 0, eofExit: 4, cancellation: 'ABORTED', deadline: 'TIMEOUT'};
    console.log(JSON.stringify(report, null, 2));
} finally {
    compiler.dispose();
    wasm.dispose();
    native.dispose();
}
