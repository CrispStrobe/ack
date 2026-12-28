/* Exercise clock discovery without a guest, then run one known load image. */
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createNativeEmRunner} from '../../examples/brickwright/native-em-runner.mjs';

const [sdk, withoutExport, native, old, legacy] = process.argv.slice(2);
assert.ok(sdk && withoutExport && native && old && legacy,
    'Supply a Wasm SDK, a copy without the clock export, a current interpreter, a pre-clock interpreter and a pre-query interpreter');
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
// Linked exit(7) fixture used by the standalone packager.
const artifact = Buffer.from('ad0e0100000003000200020000000000040002000100000000000800000000000701fe590301000000030000000000', 'hex');

async function controls(runner, supported) {
    const started = [];
    const opts = {onProgress: event => { if (event.event === 'start') started.push(event); }};
    const pending = runner.probeClock('em22', opts);
    await assert.rejects(runner.probeClock('em44'), {code: 'BUSY'});
    assert.equal(await pending, supported);
    assert.equal(await runner.probeClock('em44', opts), supported);
    await assert.rejects(runner.probeClock('em24'), {code: 'INVALID_REQUEST'});
    await assert.rejects(runner.probeClock('em22', {signal: AbortSignal.abort()}), {code: 'ABORTED'});
    assert.deepEqual(started, []);
    if (supported) {
        assert.equal((await runner.run({artifact, clockMs: 2147483647999}, opts)).exitCode, 7);
        assert.equal(started.length, 1);
        started.length = 0;
    } else {
        await assert.rejects(runner.run({artifact, clockMs: 0}, opts), {code: 'UNSUPPORTED_OPTION'});
    }
    assert.deepEqual(started, []);
    assert.equal((await runner.run({artifact})).exitCode, 7);
    runner.dispose();
    await assert.rejects(runner.probeClock('em22'), {code: 'DISPOSED'});
    return {em22: supported, em44: supported, recovered: true};
}

const results = {};
for (const [name, dir, supported] of [['wasm', sdk, true], ['withoutWasmExport', withoutExport, false]]) {
    const baseURL = pathToFileURL(resolve(dir) + sep);
    const {createEmRunner} = await import(new URL('em.mjs', baseURL));
    const manifestSha256 = sha(await readFile(new URL('manifest.json', baseURL)));
    const wrong = createEmRunner({expectedManifestSha256: '0'.repeat(64)});
    try { await assert.rejects(wrong.probeClock('em22'), {code: 'PACKAGE_MISMATCH'}); }
    finally { wrong.dispose(); }
    results[name] = {manifestSha256, ...await controls(createEmRunner({expectedManifestSha256: manifestSha256}), supported)};
}
for (const [name, executable, supported] of [['native', native, true], ['beforeClock', old, false],
    ['beforeQuery', legacy, true]]) {
    results[name] = {executableSha256: sha(await readFile(executable)),
        ...await controls(createNativeEmRunner(executable), supported)};
}
console.log(JSON.stringify(results, null, 2));
