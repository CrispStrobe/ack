import {readFile, writeFile} from 'node:fs/promises';
import {resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';
import {qualifyCpm} from './cpm-contract.mjs';

const [packagePath, casesPath, outputPath] = process.argv.slice(2);
if (!packagePath || !casesPath || !outputPath) {
    throw new Error('usage: node cpm-node.mjs PACKAGE CASES_JSON OUTPUT_JSON');
}
let report = {schemaVersion: 1, status: 'failed', cells: [], controls: []};
try {
    const baseURL = pathToFileURL(resolve(packagePath) + sep).href;
    const {createCpmRunner} = await import(new URL('cpm.mjs', baseURL));
    report = await qualifyCpm(createCpmRunner, JSON.parse(await readFile(casesPath, 'utf8')), baseURL);
} catch (error) { report.error = {name: error.name, message: error.message, code: error.code}; }
report.engine = {name: 'node', version: process.version, platform: process.platform, arch: process.arch};
await writeFile(outputPath, JSON.stringify(report, null, 2) + '\n');
if (report.status !== 'passed') process.exitCode = 1;
