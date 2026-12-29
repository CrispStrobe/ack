// Exercise file operations in the interpreter, including refusals before
// the guest's last write. Run with node native-quotas.mjs PATH/TO/em_int.
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {link, mkdtemp, readdir, rm, stat, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join, resolve} from 'node:path';
import {createNativeEmRunner} from '../../examples/brickwright/native-em-runner.mjs';
import {image, mon, exit} from './native-image.mjs';

const windows = process.platform === 'win32';
const runner = createNativeEmRunner(process.argv[2], {fileLimits: true, expectedManifestSha256: process.argv[3]});
assert.equal(runner.sessionCapabilities.files, windows ? 'windows-quota-probe' : 'linux-quota-probe');
const limit = 5 * 1024 * 1024;
const half = 3 * 1024 * 1024;
const loc = n => [0x97, n >> 8, n & 255];
const address = n => [0x78, 0, n]; // lae
// Check errno at the top of the stack and discard the returned words.
// On a monitor error, exit with the failing call number.
function call(number, words) {
    const failure = exit(number);
    return [...loc(number), ...mon, 0xef, failure.length, ...failure, ...(words ? [0x2c + words] : [])];
}
const first = 12, second = 80;
const create = name => [...loc(0o600), ...address(name), ...call(8, 1)];
const append = name => [0, ...loc(0o2001), ...address(name), ...call(63, 1)];
const close = fd => [fd, ...call(6, 0)];
const unlink = name => [...address(name), ...call(10, 0)];
const dup = fd => [0, ...loc(fd), ...call(41, 1)];
const dup2 = (fd, target) => [...loc(target), ...loc(fd | 0x40), ...call(41, 1)];
const write = (fd, offset = 8) => [1, ...address(offset), ...loc(fd), ...call(4, 1)];
const full = Object.fromEntries(Array.from({length: 128}, (_, i) => ['in-' + i, Buffer.alloc(0)]));

// Keep the directory after termination so a post-execution quota check
// cannot pass by reporting a limit after modifying the offending file.
async function inspectRefusal(overflow, creation) {
    const cwd = await mkdtemp(join(tmpdir(), 'ack-quota-'));
    const path = name => join(cwd, name);
    const invoke = (reason, stdout) => {
        const args = [...(windows ? ['--stop-status'] : []), '--file-limits', 'program.out'];
        const result = spawnSync(resolve(process.argv[2]), args, {
            argv0: 'em_int', cwd, timeout: 10000, encoding: 'utf8',
            env: windows ? {SystemRoot: process.env.SystemRoot} : {}
        });
        assert.ifError(result.error);
        assert.equal(windows ? result.status : result.signal, windows ? 0x207d : 'SIGXCPU', result.stderr);
        assert.equal(result.stdout, stdout);
        assert.ok(result.stderr.startsWith('em_int: ' + reason + ': '), result.stderr);
    };
    try {
        await writeFile(path('program.out'), overflow);
        invoke('FILE_LIMIT', 'A');
        assert.equal((await stat(path('large.bin'))).size, 0);
        await rm(path('large.bin'));
        await writeFile(path('program.out'), creation);
        for (const name of Object.keys(full)) await writeFile(path(name), full[name]);
        invoke('FILE_LIMIT', 'A');
        assert.ok(!(await readdir(cwd)).includes('large.bin'));
        await rm(path('in-1'));
        await link(path('in-0'), path('alias'));
        invoke('FILE_PATH', '');
    } finally {
        await rm(cwd, {recursive: true, force: true});
    }
}

async function check(width) {
    // EM22 uses a double word (ldc) for the signed 32-bit seek offset.
    const seek = (fd, offset) => [0, 0xff, width === 2 ? 0 : 10,
        offset >>> 24, offset >>> 16, offset >>> 8, offset, ...loc(fd), ...call(19, 4 / width)];
    const program = (ops, name = 'large.bin') => {
        const data = Buffer.alloc(96);
        data.set([65, 66, 67, 68], 8);
        data.write(name, first);
        data.write('small.bin', second);
        const text = [...write(1), ...ops.flat(), ...write(1, 9), ...exit(0x207d)];
        return image(width, text, data);
    };
    const run = (ops, files = {}, name, options) => runner.run({artifact: program(ops, name), files}, options);
    if (width === 4) {
        await inspectRefusal(program([create(first), seek(3, limit), write(3)]), program([create(first)]));
    }
    const accepted = async (...args) => {
        const result = await run(...args);
        assert.equal(result.exitCode, 125, result.stderr.toString());
        assert.equal(result.stdout.toString(), 'AB');
        assert.equal(result.stderr.length, 0);
        return result.files;
    };
    const stopped = async (code, ops, files, name) => {
        const output = [];
        await assert.rejects(run(ops, files, name, {onStdout: bytes => output.push(...bytes)}), error => {
            assert.equal(error.code, code, error.message);
            assert.equal(error.stderr.length, 0);
            return true;
        });
        assert.deepEqual(output, [65]);
    };

    await stopped('FILE_LIMIT', [create(first)], full);
    await stopped('FILE_LIMIT', [create(first), seek(3, limit), write(3)]);
    await stopped('FILE_LIMIT', [create(first), seek(3, limit - 1), write(3)], {'in.bin': Buffer.from([1])});
    const filled = [create(first), seek(3, limit - 1), write(3), close(3)];
    await stopped('FILE_LIMIT', [...filled, append(first), dup2(3, 5), seek(5, 0), write(5)]);
    const alias = [create(first), seek(3, half - 1), write(3), dup2(3, 5), close(3), unlink(first)];
    const grow = [create(second), seek(3, half - 1), write(3, 10)];
    await stopped('FILE_LIMIT', [...alias, ...grow]);
    await stopped('FILE_LIMIT', [create(first), seek(3, half - 1), write(3), dup(3),
        close(3), unlink(first), ...grow]);
    const released = await accepted([...alias, close(5), ...grow]);
    assert.deepEqual(Object.keys(released), ['small.bin']);
    assert.equal(released['small.bin'].length, half);
    assert.equal(released['small.bin'].at(-1), 67);
    const replaced = await accepted([...alias, dup2(1, 5), ...grow]);
    assert.equal(replaced['small.bin'].length, half);
    const truncated = await accepted([...filled, create(first), close(3), ...grow]);
    assert.equal(truncated['large.bin'].length, 0);
    const exact = await accepted([create(first), seek(3, limit - 1), write(3), seek(3, 0), write(3, 9)]);
    assert.equal(exact['large.bin'].length, limit);
    assert.equal(exact['large.bin'][0], 66);
    assert.equal(exact['large.bin'].at(-1), 65);

    const appended = await accepted([append(first), seek(3, 0), write(3, 9)], {'large.bin': Buffer.from('A')});
    assert.equal(appended['large.bin'].toString(), 'AB');
    const bad = ['program.out', 'int.mess', 'int.core', '../x'];
    if (windows) bad.push('Program.OUT', 'Int.Core', 'NUL.bin', 'con', 'CoM1.dat', 'tail.');
    for (const name of bad) await stopped('FILE_PATH', [create(first)], {}, name);
    if (windows) {
        for (const names of [['Data', 'DATA'], ['nul.dat'], ['PROGRAM.out'], ['tail.']]) {
            const files = Object.fromEntries(names.map(name => [name, Buffer.alloc(0)]));
            let started = false;
            await assert.rejects(run([], files, undefined, {onProgress: () => { started = true; }}), {code: 'FILE_PATH'});
            assert.equal(started, false);
        }
    }
    const binary = Buffer.from([0, 13, 10, 26, 255]);
    assert.deepEqual((await accepted([], {'ok.bin': binary}))['ok.bin'], binary);
    assert.deepEqual(Object.keys(await accepted([])), []);
    console.log('em' + width + width, 'file count, extents, aliases, paths, quota stops and recovery passed');
}

try {
    for (const width of [2, 4]) await check(width);
} finally {
    runner.dispose();
}
