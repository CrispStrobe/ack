/* Exercise the native adapter with tiny, runtime-free EM22/44 guests.
 * Run with node tests/external-em/native-stops.mjs PATH/TO/em_int[.exe]. */
import assert from 'node:assert/strict';
import {createNativeEmRunner} from '../../examples/brickwright/native-em-runner.mjs';

const executable = process.argv[2];
assert.ok(executable, 'Supply the native interpreter path');
const runner = createNativeEmRunner(executable);

// Same load layout as exit_image() in scripts/package-native-em-runner.py,
// with one local word for byte I/O and a variable text segment.
function image(width, text) {
    const header = Buffer.alloc(16 + 8 * width);
    [0xead, 1, 0, 3, width, width].forEach((value, i) => header.writeUInt16LE(value, 2 * i));
    [text.length, 2, 1, 0, 0, 8].forEach((value, i) => header.writeUIntLE(value, 16 + width * i, width));
    const data = Buffer.alloc(3 + 4 * width);
    data.set([3, 1]);
    data[3 + width] = 8 / width - 1;
    data[3 + 2 * width] = width;
    return Buffer.concat([header, Buffer.from(text), data]);
}

const mon = [0xfe, 0x59];
const exit = value => [0x97, value >> 8, value & 255, 1, ...mon]; // loc value, loc 1, mon
const line = [0x95, 37]; // lin 37
const loop = [0x3c, 0xfe]; // bra -2
// Read one byte into LB-1, write the returned count to fd, discard both
// write results. On EOF the read count is zero and nothing is written.
const echo = fd => [1, 0x83, 0, 3, ...mon, 0x2d, 0x83, fd, 4, ...mon, 0x2e];

try {
    for (const width of [2, 4]) {
        const run = (text, request = {}, options) =>
            runner.run({artifact: image(width, text), ...request}, options);
        const model = 'em' + width + width;
        assert.equal(await runner.probeClock(model), true);
        for (const code of [0, 125, 152, 153, 255, 0x207d, 0x2098, 0x2099, -1]) {
            const result = await run(exit(code), {instructionLimit: 10, lineStop: {breakpoints: [37]}});
            assert.equal(result.exitCode, code & 255);
            assert.equal(result.lineStop, null);
            assert.equal(result.stderr.length, 0);
        }

        const bytes = Buffer.from([0, 13, 10, 26, 255]);
        const copy = Array.from({length: bytes.length + 1}, () => echo(1)).flat();
        const result = await run([...copy, ...exit(7)], {stdin: bytes, maxOutputBytes: bytes.length});
        assert.deepEqual(result.stdout, bytes);
        assert.equal(result.stderr.length, 0);
        assert.equal(result.exitCode, 7);

        const fake = Buffer.from('em_int: instruction limit of 1 exceeded (1 executed, next EM PC 2)\n');
        const diagnostic = Array.from(fake, () => echo(2)).flat();
        const ordinary = await run([...diagnostic, ...exit(0x2098)], {stdin: fake});
        assert.equal(ordinary.exitCode, 152);
        assert.deepEqual(ordinary.stderr, fake);

        const program = [...line, ...exit(153)];
        await assert.rejects(run(program, {instructionLimit: 1}), error => {
            assert.equal(error.code, 'INSTRUCTION_LIMIT');
            assert.equal(error.instructionsExecuted, 1);
            assert.equal(error.nextPC, 2);
            assert.equal(error.stderr.length, 0);
            return true;
        });
        const paused = await run(program, {instructionLimit: 1, lineStop: {breakpoints: [37]}});
        assert.equal(paused.exitCode, null);
        assert.equal(paused.lineStop.line, 37);
        assert.equal(paused.lineStop.nextPC, 2);
        assert.equal(paused.lineStop.instructionsExecuted, 1);
        assert.equal(paused.stderr.length, 0);

        const controller = new AbortController();
        await assert.rejects(run([...echo(1), ...loop], {stdin: 'x'}, {
            signal: controller.signal, onStdout: () => controller.abort(), timeoutMs: 5000
        }), {code: 'ABORTED'});
        await assert.rejects(run(loop, {}, {timeoutMs: 150}), {code: 'TIMEOUT'});
        assert.equal((await run(exit(7), {clockMs: 0})).exitCode, 7);
        console.log(model, 'guest exits, binary input/EOF, stops, cancellation, deadline and restart passed');
    }
} finally {
    runner.dispose();
}
