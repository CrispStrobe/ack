import {readFile, writeFile} from 'node:fs/promises';
import {join, resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';
import {buildStages} from './host-repro-stages.mjs';

const [packageDir, plan] = process.argv.slice(2);
const baseURL = pathToFileURL(resolve(packageDir) + sep);
for (const row of JSON.parse(await readFile(plan, 'utf8'))) {
  const source = await readFile(join(row.directory, 'mul.c'));
  const artifacts = await buildStages(baseURL, row, source);
  await Promise.all(Object.entries(artifacts).map(([name, bytes]) =>
    writeFile(join(row.directory, name), bytes)));
}
