/* Exercise the actual offline worker's install/status/fetch handlers. Native
 * Fetch/Response/WebCrypto run with an isolated, in-memory Cache API double;
 * browser persistence/lifecycle qualification remains a separate gate.
 * An optional worker source path permits replay against an earlier revision.
 */
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {webcrypto, createHash} from 'node:crypto';
import vm from 'node:vm';

const workerSource = await readFile(process.argv[2] ??
    new URL('../../wasm/offline-worker.js', import.meta.url), 'utf8');
const baseURL = 'https://ack-offline.test/compiler/';
const runnerFiles = ['cpm.mjs', 'cpm-worker.mjs', 'cpm-runtime.mjs', 'cpmemu.mjs', 'cpmemu.wasm'];
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const encode = value => new TextEncoder().encode(value);
let passed = 0;
const failures = [];

function fixture() {
    const names = ['index.html', 'editor.mjs', 'offline.mjs', 'offline-worker.js',
        'ack.mjs', 'worker.mjs', 'runtime.mjs', 'filesystem.json',
        'ack-driver.mjs', 'ack-driver.wasm', 'stage-cem.mjs', 'stage-cem.wasm', ...runnerFiles];
    const assets = new Map(names.map(name => [name,
        encode(name === 'offline-worker.js' ? workerSource : 'fixture asset: ' + name)]));
    const manifest = {
        schemaVersion: 1,
        driver: {module: 'ack-driver.mjs', wasm: 'ack-driver.wasm'},
        stages: {'/ack/lib/ack/em_cemcom.ansi': {module: 'stage-cem.mjs', wasm: 'stage-cem.wasm'}},
        filesystem: 'filesystem.json',
        runner: {module: 'cpmemu.mjs', wasm: 'cpmemu.wasm', target: 'cpm', cpu: '8080', apiVersion: 1},
        capabilities: {targets: ['cpm'], targetDetails: {cpm: {runner: 'cpm'}}},
        files: [...assets].map(([path, bytes]) => ({path, bytes: bytes.length, sha256: digest(bytes)})),
    };
    return {assets, manifest};
}

function omit(fixture, name) {
    fixture.manifest.files = fixture.manifest.files.filter(file => file.path !== name);
    fixture.assets.delete(name);
}

function compilerOnly(fixture) {
    delete fixture.manifest.runner;
    fixture.manifest.capabilities.targetDetails.cpm.runner = null;
    for (const name of runnerFiles) omit(fixture, name);
}

function host(fixture) {
    const bytes = encode(JSON.stringify(fixture.manifest));
    const version = digest(bytes);
    const callbacks = new Map();
    const buckets = new Map();
    const network = [];
    const writes = [];
    const caches = {
        async has(name) { return buckets.has(name); },
        async keys() { return [...buckets.keys()]; },
        async delete(name) { return buckets.delete(name); },
        async open(name) {
            if (!buckets.has(name)) buckets.set(name, new Map());
            const entries = buckets.get(name);
            return {
                async match(url) { return entries.get(String(url))?.clone(); },
                async put(url, response) {
                    writes.push(String(url));
                    entries.set(String(url), response.clone());
                },
            };
        },
    };
    const context = vm.createContext({URL, Headers, Response, Request,
        TextEncoder, TextDecoder, AbortController, setTimeout, clearTimeout,
        crypto: webcrypto, caches,
        self: {location: {href: baseURL + 'offline-worker.js?version=' + version},
            clients: {async matchAll() { return []; }},
            addEventListener(type, handler) { callbacks.set(type, handler); }},
        async fetch(url) {
            url = new URL(url);
            assert.equal(url.origin, new URL(baseURL).origin);
            network.push(url.href);
            const name = url.pathname.slice(new URL(baseURL).pathname.length);
            const body = name === 'manifest.json' ? bytes : fixture.assets.get(name);
            return new Response(body ?? 'Missing test asset', {status: body ? 200 : 404,
                headers: {'Content-Type': name.endsWith('.wasm') ? 'application/wasm' : 'text/javascript'}});
        },
    });
    vm.runInContext(workerSource, context, {filename: 'offline-worker.js'});
    return {
        network, writes, buckets, version,
        async install() {
            let operation;
            callbacks.get('install')({waitUntil(value) { operation = value; }});
            await operation;
        },
        async status() {
            let operation, reply;
            callbacks.get('message')({data: {type: 'ack-offline-status', version},
                ports: [{postMessage(value) { reply = value; }}],
                waitUntil(value) { operation = value; }});
            await operation;
            return reply;
        },
        async asset(name) {
            let response;
            callbacks.get('fetch')({request: new Request(new URL(name, baseURL)),
                respondWith(value) { response = value; }});
            return await response;
        },
    };
}

async function control(name, action) {
    try { await action(); passed++; }
    catch (error) { failures.push({name, message: error.message}); }
}

async function installed(fixture) {
    const worker = host(fixture);
    await worker.install();
    const count = worker.network.length;
    const status = await worker.status();
    assert.equal(status.ok, true);
    assert.equal(status.state, 'ready');
    assert.equal(status.manifestSha256, worker.version);
    assert.equal(status.files, fixture.manifest.files.length + 1);
    assert.equal(worker.network.length, count, 'status must inspect cache without network');
    return worker;
}

await control('complete CP/M package caches every runner dependency', async () => {
    const packageFixture = fixture();
    const worker = await installed(packageFixture);
    const count = worker.network.length;
    for (const name of runnerFiles) {
        const response = await worker.asset(name);
        assert.equal(response.status, 200);
        assert.deepEqual(new Uint8Array(await response.arrayBuffer()), packageFixture.assets.get(name));
    }
    assert.equal(worker.network.length, count, 'offline runner reads must not use the network');
});

for (const missing of runnerFiles) {
    await control('reject omitted runner asset ' + missing, async () => {
        const packageFixture = fixture();
        omit(packageFixture, missing);
        const worker = host(packageFixture);
        await assert.rejects(worker.install(), /required.*asset/i);
        assert.equal(worker.writes.length, 0, 'incomplete declaration must fail before cache writes');
        assert.equal(worker.buckets.size, 0, 'incomplete declaration must not create a cache');
    });
}

for (const [label, change] of [
    ['missing runner declaration', manifest => { delete manifest.runner; }],
    ['null runner declaration', manifest => { manifest.runner = null; }],
    ['array runner declaration', manifest => { manifest.runner = []; }],
    ['different runner target', manifest => { manifest.runner.target = 'z80'; }],
    ['different runner CPU', manifest => { manifest.runner.cpu = 'z80'; }],
    ['unknown runner API', manifest => { manifest.runner.apiVersion = 2; }],
    ['missing runner API', manifest => { delete manifest.runner.apiVersion; }],
    ['unknown advertised runner', manifest => { manifest.capabilities.targetDetails.cpm.runner = 'unknown'; }],
]) {
    await control('reject ' + label, async () => {
        const packageFixture = fixture();
        change(packageFixture.manifest);
        const worker = host(packageFixture);
        await assert.rejects(worker.install(), /runner/i);
        assert.equal(worker.writes.length, 0);
    });
}

await control('compiler-only package remains valid', async () => {
    const packageFixture = fixture();
    compilerOnly(packageFixture);
    await installed(packageFixture);
});
await control('legacy compiler-only package remains valid', async () => {
    const packageFixture = fixture();
    compilerOnly(packageFixture);
    delete packageFixture.manifest.capabilities.targetDetails;
    await installed(packageFixture);
});
await control('selected target may retain a separate CP/M runner', async () => {
    const packageFixture = fixture();
    packageFixture.manifest.capabilities = {
        targets: ['linuxmips'], targetDetails: {linuxmips: {runner: null}},
    };
    await installed(packageFixture);
});
await control('selected compiler-only target needs no runner assets', async () => {
    const packageFixture = fixture();
    compilerOnly(packageFixture);
    packageFixture.manifest.capabilities = {
        targets: ['linuxmips'], targetDetails: {linuxmips: {runner: null}},
    };
    await installed(packageFixture);
});
const fullEmFiles = ['em.mjs', 'em-worker.mjs', 'em-runtime.mjs', 'stage-em-int.mjs', 'stage-em-int.wasm'];
function fullEmPackage() {
    const pkg = fixture();
    pkg.manifest.capabilities.targets.push('em44');
    pkg.manifest.capabilities.targetDetails.em44 = {runner: 'em'};
    pkg.manifest.stages['/ack/lib/ack/em_int'] = {module: 'stage-em-int.mjs', wasm: 'stage-em-int.wasm'};
    for (const path of fullEmFiles) {
        const bytes = encode('fixture asset: ' + path);
        pkg.assets.set(path, bytes);
        pkg.manifest.files.push({path, bytes: bytes.length, sha256: digest(bytes)});
    }
    return pkg;
}
function emOnlyPackage() {
    const pkg = fullEmPackage();
    delete pkg.manifest.runner;
    pkg.manifest.capabilities.targets = ['em44'];
    delete pkg.manifest.capabilities.targetDetails.cpm;
    for (const name of ['cpm-worker.mjs', 'cpmemu.mjs', 'cpmemu.wasm']) omit(pkg, name);
    return pkg;
}
await control('the EM runner can be installed without the CP/M emulator', async () => {
    await installed(emOnlyPackage());
});
for (const name of ['cpm.mjs', 'cpm-runtime.mjs']) {
    await control('EM runner requires the shared module ' + name, async () => {
        const pkg = emOnlyPackage();
        omit(pkg, name);
        await assert.rejects(host(pkg).install(), /required.*asset/i);
    });
}
await control('full EM and CP/M assets coexist offline', async () => {
    await installed(fullEmPackage());
});
for (const name of fullEmFiles) {
    await control('full EM package missing ' + name, async () => {
        const pkg = fullEmPackage();
        omit(pkg, name);
        await assert.rejects(host(pkg).install(), /required.*asset/i);
    });
}
await control('full EM package missing interpreter declaration', async () => {
    const pkg = fullEmPackage();
    delete pkg.manifest.stages['/ack/lib/ack/em_int'];
    await assert.rejects(host(pkg).install(), /interpreter stage/i);
});
await control('missing compiler asset remains rejected', async () => {
    const packageFixture = fixture();
    omit(packageFixture, 'ack-driver.wasm');
    await assert.rejects(host(packageFixture).install(), /required.*asset/i);
});
await control('listed but unavailable runner asset cannot complete installation', async () => {
    const packageFixture = fixture();
    packageFixture.assets.delete('cpmemu.wasm');
    const worker = host(packageFixture);
    await assert.rejects(worker.install(), /Cannot read offline asset/);
    assert.equal(worker.buckets.size, 0, 'failed first installation must discard its partial cache');
    assert(!worker.writes.includes(baseURL + 'manifest.json'), 'failed installation must not write completion record');
});

console.log(JSON.stringify({passed, failed: failures.length, failures}, null, 2));
if (failures.length) process.exitCode = 1;
