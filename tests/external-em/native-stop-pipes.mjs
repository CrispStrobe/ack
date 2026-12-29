import assert from 'node:assert/strict';
import childProcess from 'node:child_process';
import {EventEmitter} from 'node:events';
import {syncBuiltinESMExports} from 'node:module';
import {PassThrough} from 'node:stream';
import {createNativeEmRunner} from '../../examples/brickwright/native-em-runner.mjs';

const realSpawn = childProcess.spawn;
const artifact = Buffer.from(
    'ad0e0100000003000200020000000000040002000100000000000800000000000701fe590301000000030000000000',
    'hex');
let stopped;

childProcess.spawn = (_executable, _args, options) => {
    const child = new EventEmitter();
    child.stdin = options.stdio?.[0] === 'ignore' ? null : new PassThrough();
    child.stdout = new PassThrough();
    child.stderr = new PassThrough();
    const close = (code, signal) => {
        child.stdin?.destroy();
        child.stdout.destroy();
        child.stderr.destroy();
        child.emit('exit', code, signal);
        child.emit('close', code, signal);
    };
    const notify = stopped;
    child.kill = signal => {
        // Model the process and pipe events independently.
        notify({child, signal, reap: () => close(null, signal)});
        return true;
    };
    queueMicrotask(() => {
        child.emit('spawn');
        if (!notify) close(process.platform === 'win32' ? 0x1007 : 7, null);
    });
    return child;
};
syncBuiltinESMExports();

const runner = createNativeEmRunner('unused-test-interpreter');
async function checkStop(start, code, hasStdin) {
    const kill = Promise.withResolvers();
    stopped = kill.resolve;
    const result = start();
    const {child, signal, reap} = await Promise.race([
        kill.promise, result.then(() => assert.fail('Run finished before reaping'))
    ]);
    try {
        assert.equal(signal, 'SIGKILL');
        assert.equal(Boolean(child.stdin), hasStdin);
        if (hasStdin) assert.equal(child.stdin.destroyed, true, 'stdin stayed open');
        assert.equal(child.stdout.destroyed, true, 'stdout stayed open');
        assert.equal(child.stderr.destroyed, true, 'stderr stayed open');
        await assert.rejects(runner.probeClock('em22'), {code: 'BUSY'});
    } finally {
        stopped = undefined;
        reap();
        await assert.rejects(result, {code});
    }
    assert.equal((await runner.run({artifact})).exitCode, 7);
}

try {
    const controller = new AbortController();
    await checkStop(() => runner.run({artifact}, {
        signal: controller.signal, onProgress: () => controller.abort()
    }), 'ABORTED', true);
    await checkStop(() => runner.probeClock('em22', {timeoutMs: 100}), 'TIMEOUT', false);
    console.log('Native run abort and probe deadline closed pipes, reaped and recovered.');
} finally {
    runner.dispose();
    childProcess.spawn = realSpawn;
    syncBuiltinESMExports();
}
