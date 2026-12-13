// Execute every saved image with the same packaged runners. Keep stream bytes
// intact (including CP/M CRLF) and report guest exits independently of Node's.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {isAbsolute, resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';

const [packageDir, input] = process.argv.slice(2);
assert(packageDir && input, 'usage: node host-repro-run.mjs PACKAGE IMAGES.json');
const baseURL = pathToFileURL(resolve(packageDir) + sep);
const [{createEmRunner}, {createCpmRunner}, json] = await Promise.all([
  import(new URL('em.mjs', baseURL)),
  import(new URL('cpm.mjs', baseURL)),
  readFile(input, 'utf8'),
]);
const images = JSON.parse(json);
assert(Array.isArray(images) && images.length, 'expected a nonempty array of images');
const runners = {em44: createEmRunner({baseURL}), cpm: createCpmRunner({baseURL})};
const results = [];
try {
  for (const {target, path} of images) {
    assert(Object.hasOwn(runners, target) && isAbsolute(path), 'expected em44 or cpm and absolute image path');
    try {
      const result = await runners[target].run({artifact: await readFile(path)});
      assert.equal(result.target, target, path);
      assert(Number.isInteger(result.exitCode), `missing exit status for ${path}`);
      results.push({
        exitCode: result.exitCode,
        stdoutHex: Buffer.from(result.stdout).toString('hex'),
        stderrHex: Buffer.from(result.stderr).toString('hex'),
      });
    } catch (error) {
      // Python checks every result against the exact guest contract. A
      // rejected image must fail its row without losing all other results.
      results.push({runnerError: error.message, code: error.code ?? null});
    }
  }
} finally {
  for (const runner of Object.values(runners)) runner.dispose();
}
console.log(JSON.stringify(results));
