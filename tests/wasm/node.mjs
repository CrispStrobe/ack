import {readFile, writeFile} from 'node:fs/promises';
import {resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';
import {qualify} from './contract.mjs';

const [packagePath, casesPath, outputPath] = process.argv.slice(2);
if (!packagePath || !casesPath || !outputPath) {
    throw new Error('usage: node node.mjs PACKAGE CASES_JSON OUTPUT_JSON');
}
const baseURL = pathToFileURL(resolve(packagePath) + sep).href;
const {createCompiler} = await import(new URL('ack.mjs', baseURL));
const cases = JSON.parse(await readFile(casesPath, 'utf8'));
const report = await qualify(createCompiler, cases, baseURL);
report.engine = {name: 'node', version: process.version, platform: process.platform, arch: process.arch};
await writeFile(outputPath, JSON.stringify(report, null, 2) + '\n');
