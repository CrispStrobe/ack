import {readFile, writeFile} from 'node:fs/promises';
import {resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';
import {qualifyTargets} from './target-contract.mjs';

const [packagePath, casesPath, outputPath] = process.argv.slice(2);
if (!packagePath || !casesPath || !outputPath) {
    throw new Error('usage: node target-node.mjs PACKAGE CASES_JSON OUTPUT_JSON');
}
const baseURL = pathToFileURL(resolve(packagePath) + sep).href;
const {createCompiler, getCompilerCapabilities} = await import(new URL('ack.mjs', baseURL));
const input = JSON.parse(await readFile(casesPath, 'utf8'));
const engine = {name: 'node', version: process.version, platform: process.platform, arch: process.arch};
const save = async report => writeFile(outputPath, JSON.stringify({...report, engine}, null, 2) + '\n');
const report = await qualifyTargets(createCompiler, getCompilerCapabilities, input, baseURL,
    async (progress, cell) => {
        if (progress.cells.length % 8 === 0 || cell.status !== 'passed') await save(progress);
        process.stdout.write([cell.target, cell.language, cell.id, 'O' + cell.optimize].join('/') +
            ': ' + cell.status + '\n');
    });
await save(report);
if (report.status !== 'passed') process.exitCode = 1;
