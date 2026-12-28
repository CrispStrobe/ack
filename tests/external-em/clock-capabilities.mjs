/* Exercise clock discovery without a guest, then run one known load image. */
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createNativeEmRunner} from '../../examples/brickwright/native-em-runner.mjs';
import {qualifyClockCapabilities} from '../wasm/clock-capability-controls.mjs';

const [sdk, withoutExport, native, old, legacy] = process.argv.slice(2);
assert.ok(sdk && withoutExport && native && old && legacy,
    'Supply a Wasm SDK, a copy without the clock export, a current interpreter, a pre-clock interpreter and a pre-query interpreter');
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const results = {};
for (const [name, dir, supported] of [['wasm', sdk, true], ['withoutWasmExport', withoutExport, false]]) {
    const baseURL = pathToFileURL(resolve(dir) + sep);
    const {createEmRunner} = await import(new URL('em.mjs', baseURL));
    const manifestSha256 = sha(await readFile(new URL('manifest.json', baseURL)));
    const wrong = createEmRunner({expectedManifestSha256: '0'.repeat(64)});
    try { await assert.rejects(wrong.probeClock('em22'), {code: 'PACKAGE_MISMATCH'}); }
    finally { wrong.dispose(); }
    results[name] = {manifestSha256, ...await qualifyClockCapabilities(createEmRunner({expectedManifestSha256: manifestSha256}), supported)};
}
for (const [name, executable, supported] of [['native', native, true], ['beforeClock', old, false],
    ['beforeQuery', legacy, true]]) {
    results[name] = {executableSha256: sha(await readFile(executable)),
        ...await qualifyClockCapabilities(createNativeEmRunner(executable), supported)};
}
console.log(JSON.stringify(results, null, 2));
