/* Verify wasm/package.json exports and that every .d.ts file declares all
 * runtime exports of its corresponding .mjs module. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const wasmDir = path.join(root, 'wasm');
const pkgPath = path.join(wasmDir, 'package.json');

const pkg = JSON.parse(fs.readFileSync(pkgPath, 'utf8'));
assert.equal(pkg.type, 'module', 'wasm/package.json must set type: module');
assert.equal(typeof pkg.name, 'string', 'wasm/package.json must set name');
assert.equal(typeof pkg.exports, 'object', 'wasm/package.json must declare exports');

const checkedModules = new Set();

for (const [subpath, target] of Object.entries(pkg.exports)) {
  if (typeof target === 'string') {
    const resolved = path.join(wasmDir, target);
    assert.ok(fs.existsSync(resolved), `missing export target for ${subpath}: ${target}`);
    continue;
  }
  assert.equal(typeof target.import, 'string', `${subpath} export must specify import`);
  assert.equal(typeof target.types, 'string', `${subpath} export must specify types`);
  const modPath = path.join(wasmDir, target.import);
  const dtsPath = path.join(wasmDir, target.types);
  assert.ok(fs.existsSync(modPath), `missing module for ${subpath}: ${target.import}`);
  assert.ok(fs.existsSync(dtsPath), `missing declarations for ${subpath}: ${target.types}`);

  if (checkedModules.has(modPath)) continue;
  checkedModules.add(modPath);

  const mod = await import(pathToFileURL(modPath).href);
  const dts = fs.readFileSync(dtsPath, 'utf8');

  // Basic structural check: balanced braces in .d.ts
  const opens = (dts.match(/\{/g) || []).length;
  const closes = (dts.match(/\}/g) || []).length;
  assert.equal(opens, closes, `unbalanced braces in ${target.types}`);

  const runtimeExports = Object.keys(mod).sort();
  assert.ok(runtimeExports.length > 0, `${target.import} has no runtime exports`);
  for (const symbol of runtimeExports) {
    const declRe = new RegExp(
      `export\\s+(?:declare\\s+)?(?:const|let|var|function|class|type|interface|enum)\\s+${symbol}\\b`,
    );
    assert.ok(
      declRe.test(dts),
      `${target.types} is missing an export declaration for '${symbol}' from ${target.import}`,
    );
  }
}

for (const rel of pkg.files ?? []) {
  assert.ok(fs.existsSync(path.join(wasmDir, rel)), `wasm/package.json files entry missing: ${rel}`);
}

// If TypeScript compiler is available in the environment, run a real typecheck too.
try {
  execFileSync('tsc', ['--version'], { stdio: 'ignore' });
  const dtsFiles = [...checkedModules].map(m => m.replace(/\.mjs$/, '.d.ts'));
  execFileSync('tsc', ['--noEmit', '--strict', '--target', 'ES2022', '--module', 'NodeNext',
    '--moduleResolution', 'NodeNext', ...dtsFiles], { cwd: wasmDir, stdio: 'inherit' });
} catch (error) {
  if (error?.code !== 'ENOENT') throw error;
}

console.log(`wasm types contract ok (${checkedModules.size} modules checked)`);
