import assert from 'node:assert/strict';
import {readdir, readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {createEmRunner as candidate} from './candidate.mjs';
import {createEmRunner as baseline} from './baseline.mjs';

const observations = {};
const inputs = [];
for (const engine of ['chromium', 'firefox', 'webkit']) {
    const dir = new URL('./editor/' + engine + '/', import.meta.url);
    for (const name of (await readdir(dir)).filter(name => /^em(22|44)-.+\.out$/.test(name)).sort()) {
        inputs.push(await readFile(new URL(name, dir)));
    }
}
assert.equal(inputs.length, 39);
for (const [label, create] of [['baseline', baseline], ['candidate', candidate]]) {
    const runner = create();
    const counts = {};
    for (const input of inputs) {
        const width = input[10];
        const cases = [['intact', input, 'ABORTED']];
        for (const version of [2, 4, 259]) {
            const altered = Buffer.from(input);
            altered.writeUInt16LE(version, 6);
            cases.push(['version-' + version, altered, 'UNSUPPORTED_IMAGE_VERSION']);
        }
        const unresolved = Buffer.from(input);
        unresolved.writeUInt16LE(256, 4);
        cases.push(['unresolved', unresolved, 'INVALID_REQUEST'],
            ['short-header', input.subarray(0, 16 + 8 * width - 1), 'INVALID_REQUEST']);
        for (const [name, artifact, expected] of cases) {
            await assert.rejects(runner.run({artifact}, {signal: AbortSignal.abort()}),
                {code: label === 'baseline' ? 'ABORTED' : expected});
            counts[name] = (counts[name] ?? 0) + 1;
        }
    }
    runner.dispose();
    observations[label] = counts;
}
const hashes = new Set(inputs.map(input => createHash('sha256').update(input).digest('hex')));
console.log(JSON.stringify({inputs: inputs.length, unique: hashes.size, observations}, null, 2));
