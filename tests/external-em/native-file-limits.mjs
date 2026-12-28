/* Linux only. Exercise negotiation before any guest files or callbacks exist. */
import assert from 'node:assert/strict';
import {mkdtemp, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {createNativeEmRunner} from '../../examples/brickwright/native-em-runner.mjs';

assert.equal(process.platform, 'linux');
const directory = await mkdtemp(join(tmpdir(), 'ack-quota-test-'));
const executable = join(directory, 'em_int');
const runner = createNativeEmRunner(executable, {fileLimits: true});
assert.equal(runner.sessionCapabilities.files, 'linux-quota-probe');
// Only the header is read by the adapter. The test executable never runs EM.
const artifact = new Uint8Array(48);
artifact.set([0xad, 14, 0, 0, 0, 0, 3, 0, 4, 0, 4, 0]);
const input = {artifact, files: {'data.bin': Uint8Array.of(255)}, stdin: 'guest input\n'};
const started = [];
const options = {onProgress: event => started.push(event), onStdout: () => assert.fail('Unexpected stdout')};
const support = "echo 'ack-em-file-limits 1 128 5242880'";
const diagnostic = 'em_int: bad option: --file-limits\n';

async function interpreter(probe) {
    await writeFile(executable, `#!/bin/sh
if [ "$#" = 1 ] && [ "$1" = --file-limits ]; then
    [ ! -e program.out ] && [ ! -e data.bin ] || exit 2
    if read -r line; then exit 2; fi
    ${probe}
    exit 0
fi
[ "$1" = --file-limits ] && [ "$2" = program.out ] && [ -f data.bin ] || exit 3
printf 'em_int: bad option: --file-limits\\n' >&2
exit 1
`, {mode: 0o700});
}

try {
    await assert.rejects(runner.run(input, options), {code: 'ENOENT'});
    await interpreter(support);
    const result = await runner.run(input, options);
    assert.equal(result.exitCode, 1);
    assert.equal(result.stderr.toString(), diagnostic);
    assert.deepEqual([...result.files['data.bin']], [255]);
    assert.deepEqual(started.splice(0), [{event: 'start', stage: 'em_int'}]);

    for (const response of [
        "echo 'ack-em-file-limits 2 128 5242880'",
        "echo 'ack-em-file-limits 1 129 5242880'",
        "echo 'ack-em-file-limits 1 128 5242881'",
        "echo 'em_int: bad option: --file-limits' >&2; exit 1",
        "printf '%1024s' x",
    ]) {
        await interpreter(response);
        await assert.rejects(runner.run(input, options), {code: 'UNSUPPORTED_OPTION'});
    }
    await interpreter('exec sleep 30');
    await assert.rejects(runner.run(input, {...options, timeoutMs: 200}), {code: 'TIMEOUT'});
    const controller = new AbortController();
    const pending = runner.run(input, {...options, signal: controller.signal});
    await assert.rejects(runner.run(input), {code: 'BUSY'});
    const timer = setTimeout(() => controller.abort(), 100);
    try {
        await assert.rejects(pending, {code: 'ABORTED'});
    } finally {
        clearTimeout(timer);
    }
    assert.deepEqual(started, []);
    await interpreter(support);
    assert.equal((await runner.run(input, options)).exitCode, 1);
    // Optionally check a real interpreter from before Linux quotas landed.
    if (process.argv[2]) {
        const old = createNativeEmRunner(process.argv[2], {fileLimits: true});
        try {
            started.length = 0;
            await assert.rejects(old.run(input, options), {code: 'UNSUPPORTED_OPTION'});
            assert.deepEqual(started, []);
        } finally {
            old.dispose();
        }
    }
    console.log('PASS file-limit negotiation, guest diagnostics, deadline, abort and recovery');
} finally {
    runner.dispose();
    await rm(directory, {force: true, recursive: true});
}
