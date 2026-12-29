// Verify the extracted package and exercise changes only on a temporary copy.
import assert from 'node:assert/strict';
import cp from 'node:child_process';
import {createHash} from 'node:crypto';
import {cp as copy, mkdtemp, readFile, rm, writeFile} from 'node:fs/promises';
import {syncBuiltinESMExports} from 'node:module';
import {tmpdir} from 'node:os';
import {dirname, join, resolve} from 'node:path';
import {createNativeEmRunner} from '../../examples/brickwright/native-em-runner.mjs';
import {image, exit} from './native-image.mjs';

const [root, expected] = process.argv.slice(2);
assert.match(expected, /^[0-9a-f]{64}$/);
const windows = process.platform === 'win32';
const entry = windows ? 'bin/em_int.exe' : 'bin/em_int';
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const artifact = image(4, exit(7));

async function pins(directory) {
    const path = name => join(directory, name);
    const original = await readFile(path('RUNNER.json'));
    assert.equal(sha(original), expected);
    const manifest = JSON.parse(original);
    const binary = manifest.files[entry].sha256;
    const open = pin => createNativeEmRunner(path(entry), {expectedManifestSha256: pin});
    const rejected = async (pin, code) => {
        const runner = open(pin);
        const starts = [];
        try {
            await assert.rejects(runner.run({artifact}, {onProgress: event => starts.push(event)}), {code});
            await assert.rejects(runner.probeClock('em44'), {code});
            assert.equal(starts.length, 0);
        } finally {
            runner.dispose();
        }
    };
    const files = windows ? Object.keys(manifest.files) : [entry];
    for (const name of files) {
        assert.ok([entry, 'SOURCE.json', 'share/doc/ack/Copyright', 'share/doc/ack/SOURCE.txt'].includes(name));
        const data = await readFile(path(name));
        const changed = Buffer.from(data);
        changed[changed.length - 1] ^= 1;
        await writeFile(path(name), changed);
        await rejected(expected, 'PACKAGE_ERROR');
        await writeFile(path(name), data);
    }
    const changed = Buffer.from(JSON.stringify({...manifest, host: 'different-host'}));
    await writeFile(path('RUNNER.json'), changed);
    await rejected(expected, 'PACKAGE_MISMATCH');
    await rejected(sha(changed), 'UNSUPPORTED_RUNNER_PROFILE');
    if (windows) {
        delete manifest.runner.stopStatusOption;
        const old = Buffer.from(JSON.stringify(manifest));
        await writeFile(path('RUNNER.json'), old);
        await rejected(sha(old), 'UNSUPPORTED_RUNNER_PROFILE');
    }
    await writeFile(path('RUNNER.json'), original);
    const runner = open(expected);
    try {
        const result = await runner.run({artifact});
        assert.equal(result.exitCode, 7);
        assert.equal(result.manifestSha256, expected);
        assert.equal(result.runner.executableSha256, binary);
    } finally {
        runner.dispose();
    }
    console.log('Package pin, profile refusal, changed files and recovery passed');
}

// After the checked interpreter exits, let a helper inherit both pipes.
// POSIX exercises a proxy that already exited. On Windows keep the proxy
// alive until cancellation and detach the holder from its process group.
// Only the holder writes to stdout. It expires even if the pipes stay open.
const proxy = `
    const {spawnSync, spawn} = require('node:child_process');
    const result = spawnSync(process.argv[1], process.argv.slice(2), {stdio: 'inherit', argv0: 'em_int'});
    if (result.status !== ${windows ? 0x1007 : 7}) process.exit(1);
    const holder = spawn(process.execPath, ['-e',
        "process.stdout.on('error', () => process.exit(0));" +
        "setInterval(() => process.stdout.write('held'), 100); setTimeout(() => process.exit(0), 8000);"
    ], {cwd: process.env.HOLDER_DIR, stdio: ['ignore', 'inherit', 'inherit'],
        detached: process.platform === 'win32'});
    if (process.platform !== 'win32') holder.unref();
`;

async function inheritedPipes() {
    const spawn = cp.spawn;
    const runner = createNativeEmRunner(join(root, entry), {expectedManifestSha256: expected});
    try {
        for (const code of ['ABORTED', 'TIMEOUT']) {
            let privateDir, exited = false, observed = false, output = '';
            const controller = new AbortController();
            cp.spawn = (executable, args, options) => {
                privateDir = dirname(executable);
                assert.notEqual(privateDir, dirname(resolve(root, entry)));
                const child = spawn(process.execPath, ['-e', proxy, executable, ...args], {
                    ...options, argv0: process.execPath, env: {...options.env, HOLDER_DIR: tmpdir()}
                });
                child.once('exit', status => { exited = status === 0; });
                return child;
            };
            syncBuiltinESMExports();
            const start = Date.now();
            await assert.rejects(runner.run({artifact}, {
                timeoutMs: 2000, signal: controller.signal,
                onStdout(bytes) {
                    if (!windows && !exited) return;
                    output += Buffer.from(bytes).toString();
                    if (!output.includes('held')) return;
                    observed = true;
                    if (code === 'ABORTED') controller.abort();
                }
            }), {code});
            assert.ok(observed && Date.now() - start < 6000, 'waited for the holder or missed its output');
            await assert.rejects(readFile(privateDir), {code: 'ENOENT'});
            cp.spawn = spawn;
            syncBuiltinESMExports();
            assert.equal((await runner.run({artifact})).exitCode, 7);
        }
    } finally {
        cp.spawn = spawn;
        syncBuiltinESMExports();
        runner.dispose();
    }
    console.log('Inherited pipes, abort, timeout, work directory cleanup and restart passed');
}

const work = await mkdtemp(join(tmpdir(), 'ACK pin check '));
try {
    const directory = join(work, 'copy');
    await copy(root, directory, {recursive: true});
    await pins(directory);
    await inheritedPipes();
} finally {
    await rm(work, {recursive: true, force: true});
}
