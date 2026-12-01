#!/usr/bin/env node
/* I51-PLAN M5.4 browser check: serve the i51 Wasm package, open its demo
 * page in headless Chromium (DevTools protocol, no extra npm packages),
 * compile fixtures through the page's Web Worker and compare the image
 * sha256 with the native ACK build.
 *
 *   node tests/wasm/i51-browser.mjs [--chromium chromium] [--package ...]
 *        [--staging ...]
 */
import { spawn, execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { createServer } from 'node:http';
import { mkdtempSync, readFileSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve, dirname, basename, extname } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const opt = (name, fallback) => {
  const i = process.argv.indexOf(name);
  return i > 0 ? process.argv[i + 1] : fallback;
};
const pkg = resolve(opt('--package', join(root, '.obj/wasm-i51/package')));
const staging = resolve(opt('--staging', join(root, '.obj/wasm-i51/native/staging')));
const chromium = opt('--chromium', 'chromium');
const sha = data => createHash('sha256').update(data).digest('hex');
const fixtures = [
  ['stc12', 'c', 'mach/i51/examples/blink.c', { DELAY: '100' }],
  ['stc89', 'c', 'mach/i51/examples/blink.c', {}],
  ['stc15', 'pascal', 'tests/wasm/pascal/integers.p', {}],
  ['mcs51', 'modula2', 'tests/wasm/modula2/integers.mod', {}],
  // BASIC's runtime needs about 3 KB of data: only the 32 KB mcs51 has it.
  ['mcs51', 'basic', 'tests/wasm/basic/integers.bas', {}],
  ['z80bench', 'c', 'tests/wasm/integers.c', {}],
];

const types = { '.html': 'text/html', '.mjs': 'text/javascript', '.json': 'application/json',
  '.wasm': 'application/wasm', '.c': 'text/plain' };
const server = createServer((req, res) => {
  const name = basename(new URL(req.url, 'http://x').pathname) || 'index.html';
  try {
    const body = readFileSync(join(pkg, name));
    res.writeHead(200, { 'content-type': types[extname(name)] ?? 'application/octet-stream' });
    res.end(body);
  } catch { res.writeHead(404); res.end(); }
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const port = server.address().port;
const profile = mkdtempSync(join(tmpdir(), 'ack-i51-chrome-'));
const debugPort = 9300 + Math.floor(Math.random() * 500);
const chrome = spawn(chromium, ['--headless=new', '--no-sandbox', '--disable-gpu',
  `--remote-debugging-port=${debugPort}`, `--user-data-dir=${profile}`, 'about:blank'],
  { stdio: 'ignore' });
let failures = 0;
try {
  // A cold CI runner can take well over 10 s to bring Chrome's debugger
  // up, and the page target appears after the endpoint answers.
  let page;
  for (let i = 0; i < 300 && !page; i++) {
    await new Promise(r => setTimeout(r, 200));
    try {
      const targets = await (await fetch(`http://127.0.0.1:${debugPort}/json`)).json();
      page = Array.isArray(targets) ? targets.find(t => t.type === 'page') : undefined;
    } catch {}
  }
  if (!page) throw new Error(`no page target from ${chromium} on port ${debugPort} after 60 s`);
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
  let id = 0;
  const waiting = new Map();
  ws.onmessage = e => {
    const m = JSON.parse(e.data);
    waiting.get(m.id)?.(m);
    waiting.delete(m.id);
  };
  const send = (method, params = {}) => new Promise(r => {
    waiting.set(++id, r);
    ws.send(JSON.stringify({ id, method, params }));
  });
  const evaluate = async expression => (await send('Runtime.evaluate',
    { expression, awaitPromise: true, returnByValue: true })).result?.result?.value;
  await send('Page.navigate', { url: `http://127.0.0.1:${port}/index.html` });
  for (let i = 0; i < 100 && !(await evaluate('typeof window.ackCompile === "function"')); i++) {
    await new Promise(r => setTimeout(r, 100));
  }
  console.log(await evaluate('navigator.userAgent'));
  for (const [platform, language, path, defines] of fixtures) {
    const filename = basename(path);
    const source = readFileSync(join(root, path), 'utf8');
    const result = await evaluate(`ackCompile(${JSON.stringify({ platform, language, source, defines, filename })})`);
    const work = mkdtempSync(join(tmpdir(), 'ack-i51-'));
    writeFileSync(join(work, filename), source);
    const output = result.filename;
    execFileSync(join(staging, 'bin/ack'), ['-m' + platform, '-O',
      ...Object.entries(defines).map(([k, v]) => `-D${k}=${v}`), '-o', output, filename],
      { cwd: work, env: { ...process.env, ACKDIR: staging }, stdio: 'pipe' });
    const native = sha(readFileSync(join(work, output)));
    rmSync(work, { recursive: true, force: true });
    const browser = result.success ? sha(Buffer.from(result.base64, 'base64')) : null;
    const ok = browser === native;
    if (!ok) failures++;
    console.log(`${ok ? 'identical' : 'MISMATCH '} ${platform.padEnd(8)} ${path} ${browser ?? result.log}`);
  }
  ws.close();
} finally {
  chrome.kill();
  server.close();
  await new Promise(r => setTimeout(r, 300));
  rmSync(profile, { recursive: true, force: true });
}
console.log(failures ? `${failures} mismatches` : `all ${fixtures.length} browser images identical to native`);
process.exit(failures ? 1 : 0);
