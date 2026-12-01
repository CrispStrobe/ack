#!/usr/bin/env node
/* I51-PLAN M5.4: compile C, Pascal, Modula-2 and BASIC fixtures for every
 * i51 platform and z80bench with the Wasm package and with the native ACK it
 * was built from; the Intel HEX files (raw .bin for z80bench) must be
 * byte-identical (sha256).
 *
 *   node tests/wasm/i51-hash.mjs [--package .obj/wasm-i51/package]
 *        [--staging .obj/wasm-i51/native/staging] [--json out.json]
 *
 * A fixture the native compiler rejects (e.g. code larger than the part)
 * must be rejected by the Wasm build as well; that is counted separately.
 */
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdtempSync, readFileSync, writeFileSync, rmSync, existsSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve, basename, dirname } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const opt = (name, fallback) => {
  const i = process.argv.indexOf(name);
  return i > 0 ? process.argv[i + 1] : fallback;
};
const pkg = resolve(opt('--package', join(root, '.obj/wasm-i51/package')));
const staging = resolve(opt('--staging', join(root, '.obj/wasm-i51/native/staging')));
const jsonOut = opt('--json');

const fixtures = [
  ['c', 'mach/i51/examples/blink.c', { DELAY: '100' }],
  ['c', 'mach/i51/examples/hello.c', {}],
  ['c', 'tests/wasm/integers.c', {}],
  ['pascal', 'tests/wasm/pascal/hello.p', {}],
  ['pascal', 'tests/wasm/pascal/integers.p', {}],
  ['modula2', 'tests/wasm/modula2/hello.mod', {}],
  ['modula2', 'tests/wasm/modula2/integers.mod', {}],
  ['basic', 'tests/wasm/basic/hello.bas', {}],
  ['basic', 'tests/wasm/basic/integers.bas', {}],
];
const { createCompiler } = await import(pathToFileURL(join(pkg, 'ack-i51.mjs')).href);
const ack = await createCompiler({ baseURL: pathToFileURL(pkg + '/') });
const sha = data => createHash('sha256').update(data).digest('hex');

const rows = [];
let identical = 0, bothRejected = 0, mismatched = 0;
let nativeMs = 0, wasmMs = 0;
for (const platform of ack.platforms) {
  for (const [language, path, defines] of fixtures) {
    const filename = basename(path);
    const source = readFileSync(join(root, path), 'utf8');
    const work = mkdtempSync(join(tmpdir(), 'ack-i51-'));
    writeFileSync(join(work, filename), source);
    const output = filename.replace(/\.[^.]*$/, '') + (platform === 'z80bench' ? '.bin' : '.ihx');
    const args = ['-m' + platform, '-O',
      ...Object.entries(defines).map(([k, v]) => `-D${k}=${v}`), '-o', output, filename];
    let native = null;
    const t0 = performance.now();
    try {
      execFileSync(join(staging, 'bin/ack'), args, {
        cwd: work, env: { ...process.env, ACKDIR: staging }, stdio: 'pipe' });
      native = readFileSync(join(work, output));
    } catch { native = null; }
    nativeMs += performance.now() - t0;
    rmSync(work, { recursive: true, force: true });

    const result = await ack.compile({ language, source, platform, defines, filename });
    wasmMs += result.elapsedMs;
    const wasm = result.success ? Buffer.from(result.base64, 'base64') : null;
    let status;
    if (native && wasm && sha(native) === sha(wasm)) { status = 'identical'; identical++; }
    else if (!native && !wasm) { status = 'both-rejected'; bothRejected++; }
    else { status = 'MISMATCH'; mismatched++; }
    rows.push({ platform, language, fixture: path, status,
      nativeSha256: native && sha(native), wasmSha256: wasm && sha(wasm),
      wasmMs: Math.round(result.elapsedMs),
      ...(status === 'MISMATCH' ? { log: result.log } : {}) });
    console.log(`${status.padEnd(13)} ${platform.padEnd(8)} ${path}` +
      (wasm ? ` ${sha(wasm).slice(0, 16)}` : '') + ` ${Math.round(result.elapsedMs)} ms`);
    if (status === 'MISMATCH') console.log(result.log);
  }
}
const summary = { identical, bothRejected, mismatched, total: rows.length,
  nativeMs: Math.round(nativeMs), wasmMs: Math.round(wasmMs) };
console.log(JSON.stringify(summary));
if (jsonOut) writeFileSync(jsonOut, JSON.stringify({ summary, rows }, null, 2) + '\n');
process.exitCode = mismatched || !identical ? 1 : 0;
