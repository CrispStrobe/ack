/* Node entry for the strict compatibility API gate. Native oracles are made by
 * scripts/test-wasm-i51.py using the same canonical package and native build. */
import {readFile, writeFile} from 'node:fs/promises';
import {resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';
import {qualifyI51} from './i51-contract.mjs';

const [packagePath, casesPath, outputPath, manifestOrigin] = process.argv.slice(2);
if (!packagePath || !casesPath || !outputPath || !manifestOrigin || process.argv.length !== 6) {
    throw new Error('Use scripts/test-wasm-i51.py; internal usage: node i51-hash.mjs PACKAGE CASES_JSON OUTPUT_JSON HOLD_ORIGIN');
}
const baseURL = pathToFileURL(resolve(packagePath) + sep).href;
const {createCompiler, compile: compileOnce} = await import(new URL('ack-i51.mjs', baseURL));
const input = JSON.parse(await readFile(casesPath, 'utf8'));
const engine = {name: 'node', version: process.version, platform: process.platform, arch: process.arch};
const save = report => writeFile(outputPath, JSON.stringify({...report, engine}, null, 2) + '\n');
const report = await qualifyI51(createCompiler, compileOnce, input, baseURL, manifestOrigin, async (progress, item) => {
    if ((progress.cells.length + progress.controls.length) % 8 === 0 || item.status !== 'passed') await save(progress);
    process.stdout.write(item.id + ': ' + item.status + '\n');
});
await save(report);
if (report.status !== 'passed') process.exitCode = 1;
