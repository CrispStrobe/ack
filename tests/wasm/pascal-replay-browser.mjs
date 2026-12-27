/* Compare a native child and Node and Chromium workers with the same SDK.
 * Run explicitly with an installed Playwright and a shared Chromium. */
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {createRequire} from 'node:module';
import {resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createNativeEmRunner} from '../../examples/brickwright/native-em-runner.mjs';

// Playwright serializes this function into the page. Keep all its dependencies
// explicit and run the very same checks against the two Node backends.
async function replay({base, helper, source, symbols}, nativeRunner) {
    const {createCompiler} = await import(new URL('ack.mjs', base));
    const {createEmRunner} = await import(new URL('em.mjs', base));
    const {makePascalDebugMap, openPascalDebugReplay} = await import(helper);
    const compiler = createCompiler({baseURL: new URL(base)});
    const runner = nativeRunner ?? createEmRunner({baseURL: new URL(base)});
    const models = {};
    async function rejects(pending, code) {
        try {
            await pending;
        } catch (error) {
            if (error.code === code && (code !== 'ABORTED' || error.name === 'AbortError')) return;
            throw error;
        }
        throw new Error('Expected ' + code);
    }
    try {
        for (const target of ['em22', 'em44']) {
            const file = 'parameters.p';
            const request = {target, language: 'pascal', lineNumbers: true, optimize: 0,
                ...(symbols ? {debugSymbols: true} : {}), files: {[file]: source}};
            const {artifact, debugSymbols} = await compiler.compile(request);
            const map = await makePascalDebugMap(request, artifact, {top: {file, line: 10}});
            const open = () => openPascalDebugReplay({runner, request, artifact, map, debugSymbols,
                instructionLimit: 100000});
            const first = {breakpoints: [map.spans.top]};
            const paused = await open();
            const {lineStop} = await paused.run(first);
            if (lineStop?.file !== file || lineStop.line !== 10) throw new Error('Missed Pascal breakpoint');
            const step = {after: lineStop.events, step: 'into'};
            paused.cancel();
            await rejects(paused.run(step), 'ABORTED');

            const live = await open();
            const op = new AbortController();
            const cancel = {signal: op.signal, onProgress: () => live.cancel()};
            if (symbols) {
                await rejects(live.readParameter(lineStop, 'number'), 'INVALID_DEBUG_STOP');
                const current = await live.run(first);
                await rejects(live.readParameter(current.lineStop, 'number', cancel), 'ABORTED');
            } else {
                await rejects(live.run(step, cancel), 'ABORTED');
            }
            if (op.signal.aborted) throw new Error('Session aborted the caller’s signal');
            await rejects(live.run(first), 'ABORTED');

            const fresh = await open();
            const {lineStop: recovered} = await fresh.run(first);
            if (JSON.stringify(recovered) !== JSON.stringify(lineStop)) throw new Error('Stop changed after restart');
            const parameter = symbols ? await fresh.readParameter(recovered, 'number') : null;
            if (symbols && parameter.value !== -7) throw new Error('Unexpected Pascal parameter');
            const {lineStop: next} = await fresh.run(step);
            // An if statement can emit more than one line event at the same source line.
            if (next?.file !== file || next.events !== recovered.events + 1 ||
                next.instructionsExecuted <= recovered.instructionsExecuted || next.nextPC === recovered.nextPC) {
                throw new Error('Missed step after restart ' + JSON.stringify(next));
            }
            const result = await fresh.run();
            const stdout = new TextDecoder().decode(result.stdout);
            if (stdout !== '323\n323\n' || result.exitCode !== 0 || result.stderr.length) {
                throw new Error('Unexpected Pascal result');
            }
            models[target] = {imageSha256: map.imageSha256, lineStop, parameter, next, stdout,
                cancelledDuring: ['pause', symbols ? 'readParameter' : 'step']};
        }
        return models;
    } finally {
        compiler.dispose();
        runner.dispose();
    }
}

const [directory, interpreter, mode, ...extra] = process.argv.slice(2);
assert.ok(directory && interpreter && !extra.length && (!mode || mode === '--checkout-helper'),
    'Usage: node tests/wasm/pascal-replay-browser.mjs PACKAGE EM_INT [--checkout-helper]');
const {chromium} = createRequire(import.meta.url)('playwright');
const base = pathToFileURL(resolve(directory) + sep);
const manifest = await readFile(new URL('manifest.json', base));
const {files} = JSON.parse(manifest);
const sha = data => createHash('sha256').update(data).digest('hex');
const assets = new Map([['/manifest.json', manifest]]);
for (const {path, bytes, sha256} of files) {
    const url = new URL(path, base);
    assert.ok(url.href.startsWith(base.href) && !assets.has('/' + path), path);
    const data = await readFile(url);
    assert.equal(data.length, bytes, path);
    assert.equal(sha(data), sha256, path);
    assets.set('/' + path, data);
}
const source = await readFile(new URL('pascal/parameters.p', import.meta.url), 'utf8');
const helper = mode ? new URL('../../examples/brickwright/pascal-debug-map.mjs', import.meta.url)
    : new URL('pascal-debug-map.mjs', base);
const helperPath = mode ? '/checkout-helper.mjs' : '/pascal-debug-map.mjs';
if (mode) assets.set(helperPath, await readFile(helper));
const inputs = {source, symbols: !mode, base: base.href, helper: helper.href};
const models = await replay(inputs);
assert.deepEqual(await replay(inputs, createNativeEmRunner(interpreter)), models);

const browser = await chromium.launch({executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH,
    args: ['--disable-background-networking', '--disable-gpu', '--renderer-process-limit=1']});
try {
    const context = await browser.newContext({serviceWorkers: 'block'});
    const origin = 'http://127.0.0.1';
    const blocked = [], seen = new Set();
    await context.route('**/*', route => {
        const url = new URL(route.request().url());
        if (url.href === origin + '/') {
            return route.fulfill({contentType: 'text/html', body: '<!doctype html><link rel="icon" href="data:,">'});
        }
        if (url.origin !== origin || !assets.has(url.pathname)) {
            blocked.push(url.href);
            return route.abort();
        }
        seen.add(url.pathname);
        const contentType = url.pathname.endsWith('.mjs') ? 'text/javascript' :
            url.pathname.endsWith('.wasm') ? 'application/wasm' : 'application/json';
        return route.fulfill({contentType, body: assets.get(url.pathname)});
    });
    const page = await context.newPage();
    await page.goto(origin);
    const actual = await page.evaluate(replay, {...inputs, base: origin + '/', helper: origin + helperPath});
    assert.deepEqual(actual, models);
    assert.deepEqual(blocked, []);
    for (const name of [helperPath, '/stage-em-int.wasm', '/ack.mjs']) assert.ok(seen.has(name), name);
    console.log(JSON.stringify({node: process.version, chromium: browser.version(), host: process.platform + '-' + process.arch,
        nativeRunnerSha256: sha(await readFile(interpreter)), manifestSha256: sha(manifest), verifiedFiles: files.length,
        helper: mode ? 'checkout' : 'package', helperSha256: sha(assets.get(helperPath)),
        sourceSha256: sha(source), browserAssets: seen.size, blocked, models}, null, 2));
} finally {
    await browser.close();
}
