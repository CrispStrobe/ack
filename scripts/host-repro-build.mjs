import {readFile, writeFile} from 'node:fs/promises';
import {join, resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';
import {buildStages} from './host-repro-stages.mjs';

const [packageDir, plan] = process.argv.slice(2);
const baseURL = pathToFileURL(resolve(packageDir) + sep);
for (const row of JSON.parse(await readFile(plan, 'utf8'))) {
  const source = await readFile(join(row.directory, row.fixture));
  const {artifacts, failures} = await buildStages(baseURL, row, source);
  if (failures.length) {
    await writeFile(join(row.directory, 'wasm-failures.json'), JSON.stringify(failures));
    process.exitCode = 1;
  }
  await Promise.all(Object.entries(artifacts).map(([name, bytes]) =>
    writeFile(join(row.directory, name), bytes)));
}
