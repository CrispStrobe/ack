/* Qualify clock discovery from an extracted SDK without invoking its compiler. */
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {createRequire} from 'node:module';
import {resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';

const [directory, expectation, ...extra] = process.argv.slice(2);
assert.ok(directory && ['supported', 'unsupported'].includes(expectation) && extra.length === 0,
    'Usage: node tests/wasm/clock-capabilities-browser.mjs PACKAGE supported|unsupported');
const {chromium} = createRequire(import.meta.url)('playwright');
const base = pathToFileURL(resolve(directory) + sep);
const manifest = await readFile(new URL('manifest.json', base));
const sha = data => createHash('sha256').update(data).digest('hex');
const manifestSha256 = sha(manifest);
const files = new Map();
for (const row of JSON.parse(manifest).files) {
    assert.match(row.path, /^[A-Za-z0-9][A-Za-z0-9_.-]*$/);
    assert.ok(!files.has(row.path) && row.path !== 'manifest.json', row.path);
    files.set(row.path, row);
}
const testPath = '/clock-capability-controls.mjs';
assert.ok(!files.has(testPath.slice(1)));
const helper = await readFile(new URL('.' + testPath, import.meta.url));
const assets = new Map();
async function asset(name) {
    const row = files.get(name);
    if (!assets.has(name)) {
        assets.set(name, readFile(new URL(name, base)).then(data => {
            assert.equal(data.length, row.bytes, name);
            assert.equal(sha(data), row.sha256, name);
            return data;
        }));
    }
    return assets.get(name);
}

const origin = 'http://127.0.0.1';
const browser = await chromium.launch({executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH,
    args: ['--disable-background-networking', '--disable-gpu', '--renderer-process-limit=1']});
try {
    const context = await browser.newContext({serviceWorkers: 'block'});
    const blocked = [];
    await context.route('**/*', async route => {
        const url = new URL(route.request().url());
        if (url.origin === origin) {
            if (url.pathname === '/') {
                return route.fulfill({contentType: 'text/html', body: '<!doctype html><link rel="icon" href="data:,">'});
            }
            if (url.pathname === testPath) return route.fulfill({contentType: 'text/javascript', body: helper});
            if (url.pathname === '/manifest.json') return route.fulfill({contentType: 'application/json', body: manifest});
            const name = url.pathname.slice(1);
            if (files.has(name)) {
                const contentType = name.endsWith('.mjs') ? 'text/javascript' : 'application/wasm';
                return route.fulfill({contentType, body: await asset(name)});
            }
        }
        blocked.push(url.href);
        return route.abort();
    });
    const page = await context.newPage();
    await page.goto(origin);
    const result = await page.evaluate(async ({testPath, manifestSha256, supported}) => {
        const {qualifyClockCapabilities} = await import(testPath);
        const {createEmRunner} = await import('/em.mjs');
        return qualifyClockCapabilities(createEmRunner({expectedManifestSha256: manifestSha256}), supported);
    }, {testPath, manifestSha256, supported: expectation === 'supported'});
    assert.deepEqual(blocked, []);
    assert.ok(assets.has('stage-em-int.wasm'), 'The browser must load the packaged interpreter');
    console.log(JSON.stringify({version: browser.version(), manifestSha256, result}, null, 2));
} finally {
    await browser.close();
}
