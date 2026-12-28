/* External EM admission and EM runner validation, before any worker starts. */
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {copyFile, mkdtemp, readFile, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join, sep} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createCompiler, readableEmModel} from '../../wasm/ack.mjs';
import {EM_LIMITS, EM_LOAD_IMAGE_VERSION, createEmRunner, emLoadImageModel} from '../../wasm/em.mjs';
import {snapshotFiles} from '../../wasm/em-runtime.mjs';

const fixture = await readFile(new URL('../external-em/program.e', import.meta.url));
const fixture22 = await readFile(new URL('../external-em/program22.e', import.meta.url));
const compact = Uint8Array.from([0xad, 0x00, 0x9f, 0x7a]);
const results = [];
const stopped = new AbortController();
stopped.abort();
const compiler = createCompiler();
const runner = createEmRunner();

async function control(name, action) {
    try { await action(); results.push({name, status: 'passed'}); }
    catch (error) { results.push({name, status: 'failed', message: error.message}); }
}
// Accepted input reaches ABORTED without loading a package; refused input keeps its own code.
const compile = (request, code) => assert.rejects(compiler.compile(request, {signal: stopped.signal}),
    error => error.code === code || assert.fail(`expected ${code}, got ${error.code}: ${error.message}`));
const em = (extra = {}) => ({language: 'em', model: 'em44', runtime: 'c', target: 'em44',
    files: {'program.e': fixture}, ...extra});
const image = (word, pointer, {version = 3, unresolved = 0} = {}) => {
    const bytes = new Uint8Array(16 + 8 * pointer);
    const view = new DataView(bytes.buffer);
    bytes.set([0xad, 0x0e, 1, 0, 0, 0, 0, 0, word, 0, pointer, 0]);
    view.setUint16(4, unresolved, true);
    view.setUint16(6, version, true);
    return bytes;
};
const run = (request, code) => assert.rejects(runner.run(request, {signal: stopped.signal}),
    error => error.code === code || assert.fail(`expected ${code}, got ${error.code}: ${error.message}`));

await control('header-parser', () => {
    assert.deepEqual(readableEmModel(new TextEncoder().encode('# producer\n mes 2,4,4\n')), [4, 4]);
    assert.equal(readableEmModel(new TextEncoder().encode(' exp $main\n mes 2,4,4\n')), null);
    assert.equal(readableEmModel(new Uint8Array()), null);
    assert.deepEqual(emLoadImageModel(image(4, 4)), {word: 4, pointer: 4});
    assert.equal(emLoadImageModel(new Uint8Array(32)), null);
});
await control('readable-em44', () => compile(em(), 'ABORTED'));
await control('readable-em44-linux386', () => compile(em({target: 'linux386', optimize: 1}), 'ABORTED'));
await control('readable-em22', () => compile(em({model: 'em22', target: 'em22',
    files: {'program.e': fixture22}}), 'ABORTED'));
await control('readable-em22-cpm', () => compile(em({model: 'em22', target: 'cpm',
    files: {'program.e': fixture22}}), 'ABORTED'));
await control('readable-em22-pc86', () => compile(em({model: 'em22', target: 'pc86',
    files: {'program.e': fixture22}}), 'ABORTED'));
await control('em44-refuses-pc86', () => compile(em({target: 'pc86'}), 'UNSUPPORTED_TARGET'));
await control('readable-em22-msdos86', () => compile(em({model: 'em22', target: 'msdos86',
    files: {'program.e': fixture22}}), 'ABORTED'));
await control('em44-refuses-msdos86', () => compile(em({target: 'msdos86'}), 'UNSUPPORTED_TARGET'));
await control('compact-em44', () => compile(em({files: {'program.k': compact}}), 'ABORTED'));
await control('two-modules', () => compile(em({files: {'a.e': fixture, 'b.k': compact}}), 'ABORTED'));
await control('missing-model', () => compile(em({model: undefined}), 'UNSUPPORTED_OPTION'));
await control('unqualified-model', () => compile(em({model: 'em24'}), 'UNSUPPORTED_OPTION'));
await control('missing-runtime', () => compile(em({runtime: undefined}), 'UNSUPPORTED_OPTION'));
await control('unqualified-runtime', () => compile(em({runtime: 'pascal'}), 'UNSUPPORTED_OPTION'));
await control('unqualified-target', () => compile(em({target: 'cpm'}), 'UNSUPPORTED_TARGET'));
await control('em22-refuses-linux386', () => compile(em({model: 'em22', target: 'linux386',
    files: {'program.e': fixture22}}), 'UNSUPPORTED_TARGET'));
await control('header-model-mismatch', () => compile(em({files: {'program.e':
    new TextDecoder().decode(fixture).replace('mes 2,4,4', 'mes 2,2,2')}}), 'INVALID_REQUEST'));
await control('missing-header', () => compile(em({files: {'program.e': ' exp $main\n'}}), 'INVALID_REQUEST'));
await control('not-compact-em', () => compile(em({files: {'program.k': 'mes 2,4,4\n'}}), 'INVALID_REQUEST'));
await control('non-em-entrypoint', () => compile(em({files: {'program.c': 'int main(void){return 0;}\n'}}),
    'INVALID_REQUEST'));
await control('explicit-non-em-entrypoint', () => compile(em({files: {'program.e': fixture, 'x.c': 'int x;\n'},
    entrypoints: ['x.c']}), 'INVALID_REQUEST'));
// C modules join external EM only when named, never alone, never another language.
const mixed = {'mixed.e': fixture, 'helper.c': 'int helper(void){return 1;}\n'};
await control('mixed-em-and-c', () => compile(em({files: mixed, entrypoints: ['mixed.e', 'helper.c']}),
    'ABORTED'));
await control('mixed-c-first', () => compile(em({files: mixed, entrypoints: ['helper.c', 'mixed.e']}),
    'ABORTED'));
await control('mixed-em22-pc86', () => compile(em({model: 'em22', target: 'pc86',
    files: {'mixed.e': fixture22, 'helper.c': 'int x;\n'}, entrypoints: ['mixed.e', 'helper.c']}), 'ABORTED'));
await control('c-unnamed-stays-auxiliary', () => compile(em({files: mixed}), 'ABORTED'));
await control('mixed-refuses-pascal', () => compile(em({files: {'mixed.e': fixture, 'x.p': 'begin end.\n'},
    entrypoints: ['mixed.e', 'x.p']}), 'INVALID_REQUEST'));
await control('mixed-refuses-shared-basename', () => compile(em({files: {'mixed.e': fixture, 'mixed.c': 'int x;\n'},
    entrypoints: ['mixed.e', 'mixed.c']}), 'INVALID_REQUEST'));
await control('mixed-still-checks-em-header', () => compile(em({files: {'mixed.e': ' exp $main\n',
    'helper.c': 'int x;\n'}, entrypoints: ['mixed.e', 'helper.c']}), 'INVALID_REQUEST'));
await control('defines-refused', () => compile(em({defines: {X: 1}}), 'UNSUPPORTED_OPTION'));
await control('model-without-em-language', () => compile({files: {'main.c': 'int main(void){return 0;}\n'},
    model: 'em44', runtime: 'c', target: 'em44'}, 'UNSUPPORTED_OPTION'));
// Existing requests are unchanged: an .e file without language em stays auxiliary.
await control('c-request-keeps-em-auxiliary', () => compile({target: 'em44',
    files: {'main.c': 'int main(void){return 0;}\n', 'notes.e': ' mes 2,2,2\n'}}, 'ABORTED'));
await control('runner-accepts-em44-image', () => run({artifact: image(4, 4)}, 'ABORTED'));
await control('runner-refuses-non-em', () => run({artifact: new Uint8Array(64).fill(0x7f)}, 'INVALID_REQUEST'));
await control('runner-accepts-em22-image', () => run({artifact: image(2, 2)}, 'ABORTED'));
await control('runner-checks-image-version', async () => {
    assert.equal(EM_LOAD_IMAGE_VERSION, 3);
    for (const width of [2, 4]) {
        for (const version of [2, 4, 0x0103]) {
            await run({artifact: image(width, width, {version})}, 'UNSUPPORTED_IMAGE_VERSION');
        }
    }
});
await control('runner-refuses-unresolved-image', async () => {
    for (const width of [2, 4]) {
        await run({artifact: image(width, width, {unresolved: 0x0100})}, 'INVALID_REQUEST');
    }
});
await control('runner-checks-complete-header', async () => {
    for (const width of [2, 4]) {
        const header = image(width, width);
        for (const length of [15, 16, header.length - 1]) {
            await run({artifact: header.subarray(0, length)}, 'INVALID_REQUEST');
        }
    }
});
await control('runner-reads-supplied-view', async () => {
    const surrounding = Buffer.concat([Buffer.from([0xff]), image(4, 4), Buffer.from([0xff])]);
    await run({artifact: surrounding.subarray(1, -1)}, 'ABORTED');
});
await control('runner-refuses-em24', () => run({artifact: image(2, 4)}, 'UNSUPPORTED_OPTION'));
await control('runner-refuses-reserved-file', () => run({artifact: image(4, 4),
    files: {'int.mess': new Uint8Array(1)}}, 'INVALID_REQUEST'));
await control('runner-refuses-path-file', () => run({artifact: image(4, 4),
    files: {'../x': new Uint8Array(1)}}, 'INVALID_REQUEST'));
await control('runner-refuses-step-option', () => run({artifact: image(4, 4), maxSteps: 10},
    'UNSUPPORTED_OPTION'));
await control('runner-accepts-instruction-limit', async () => {
    await run({artifact: image(4, 4), instructionLimit: 1}, 'ABORTED');
    await run({artifact: image(4, 4), instructionLimit: EM_LIMITS.maximumInstructions}, 'ABORTED');
});
for (const [label, value] of [['zero', 0], ['negative', -5], ['fraction', 2.5], ['string', '1000'],
    ['nan', NaN], ['infinite', Infinity], ['null', null], ['over-maximum', EM_LIMITS.maximumInstructions + 1], ['unsafe', 2 ** 53]]) {
    await control(`runner-refuses-instruction-limit-${label}`, () =>
        run({artifact: image(4, 4), instructionLimit: value}, 'INVALID_REQUEST'));
}
await control('runner-accepts-absent-instruction-limit', () =>
    run({artifact: image(4, 4), instructionLimit: undefined}, 'ABORTED'));
await control('runner-validates-fixed-clock', async () => {
    const artifact = image(4, 4);
    for (const clockMs of [0, EM_LIMITS.maximumClockMs]) {
        await run({artifact, clockMs}, 'ABORTED');
    }
    for (const clockMs of [null, '0', -1, 0.1, NaN, Infinity, EM_LIMITS.maximumClockMs + 1]) {
        await run({artifact, clockMs}, 'INVALID_REQUEST');
    }
});
await control('runner-refuses-oversized-stdin', () => run({artifact: image(4, 4),
    stdin: new Uint8Array(1024 * 1024 + 1)}, 'INPUT_LIMIT'));
await control('runner-advertises-session-transport-before-startup', () => {
    assert.deepEqual(runner.sessionCapabilities, {
        version: 1, deadline: 'wall-clock', stdin: 'buffered-eof', stdout: 'stream-and-buffer',
        stderr: 'buffered', files: 'bounded', clock: 'interpreter-dependent'
    });
    assert.ok(Object.isFrozen(runner.sessionCapabilities));
});
await control('runner-refuses-invalid-manifest-pin', () => {
    for (const digest of [null, 1, 'f'.repeat(63), 'F'.repeat(64)]) {
        assert.throws(() => createEmRunner({expectedManifestSha256: digest}), {code: 'INVALID_REQUEST'});
    }
});
await control('runner-checks-manifest-and-profile-before-loading-assets', async () => {
    const directory = await mkdtemp(join(tmpdir(), 'ack-runner-profile-'));
    const baseURL = pathToFileURL(directory + sep);
    const stage = {module: 'missing.mjs', wasm: 'missing.wasm'};
    const runner = {runtimeVersion: 1, apiVersion: 1, profileVersion: 1, imageVersion: EM_LOAD_IMAGE_VERSION,
        models: ['em22', 'em44']};
    const manifest = {schemaVersion: 1, stages: {'/ack/lib/ack/em_int': stage}, files: []};
    const standalone = {...manifest, kind: 'ack-full-em-runner-wasm', runner,
        parentManifestSha256: '1'.repeat(64), parentArchiveSha256: '2'.repeat(64)};
    const refuse = async (data, error, expectedManifestSha256) => {
        const content = JSON.stringify(data);
        await writeFile(join(directory, 'manifest.json'), content);
        const correct = createHash('sha256').update(content).digest('hex');
        const candidate = createEmRunner({baseURL, expectedManifestSha256: expectedManifestSha256 ?? correct});
        try { await assert.rejects(candidate.run({artifact: image(4, 4)}), error); }
        finally { candidate.dispose(); }
    };
    try {
        await Promise.all(['em-worker.mjs', 'em-runtime.mjs', 'em.mjs', 'cpm-runtime.mjs', 'cpm.mjs'].map(file =>
            copyFile(new URL('../../wasm/' + file, import.meta.url), join(directory, file))));
        const missingAsset = {code: 'PACKAGE_ERROR', message: /Runner asset is missing valid integrity metadata/};
        await refuse(standalone, {code: 'PACKAGE_MISMATCH'}, '0'.repeat(64));
        await refuse(standalone, missingAsset);
        await refuse(manifest, missingAsset);
        for (const kind of [undefined, 'unrecognized-runner']) {
            await refuse({...standalone, kind}, {code: 'UNSUPPORTED_RUNNER_PROFILE'});
        }
        for (const change of [{runtimeVersion: 2}, {apiVersion: 2}, {profileVersion: 2}, {imageVersion: 2},
            {models: ['em22']}]) {
            await refuse({...standalone, runner: {...runner, ...change}}, {code: 'UNSUPPORTED_RUNNER_PROFILE'});
        }
    } finally { await rm(directory, {recursive: true, force: true}); }
});
await control('runner-validates-complete-file-inventory-before-copying', () => {
    const reads = [];
    const limit = EM_LIMITS.fileBytes + EM_LIMITS.maximumOutputBytes;
    const files = (entries, nonRegular) => ({
        readdir: () => ['.', '..', 'program.out', ...Object.keys(entries)],
        lstat: path => ({mode: path === nonRegular ? 2 : 1, size: entries[path.slice('/work/'.length)]}),
        isFile: mode => mode === 1,
        readFile: path => { reads.push(path); return Uint8Array.of(42); }
    });
    assert.throws(() => snapshotFiles(files({'a': 1, 'z': limit})), {code: 'FILE_LIMIT'});
    assert.throws(() => snapshotFiles(files({'a': 1, 'z': NaN})), {code: 'FILE_LIMIT'});
    assert.throws(() => snapshotFiles(files({'invalid name': 1})), {code: 'FILE_PATH'});
    assert.throws(() => snapshotFiles(files({'a': 1, 'z': 1}, '/work/z')), {code: 'FILE_PATH'});
    const many = Object.fromEntries(Array.from({length: EM_LIMITS.files + 1}, (_, i) => ['f' + i, 0]));
    assert.throws(() => snapshotFiles(files(many)), {code: 'FILE_LIMIT'});
    assert.deepEqual(reads, []);
    assert.deepEqual(Object.keys(snapshotFiles(files({'a': 1, 'int.mess': 1}))), ['a', 'int.mess']);
    assert.deepEqual(reads, ['/work/a', '/work/int.mess']);
});
compiler.dispose();
runner.dispose();
const failed = results.filter(result => result.status !== 'passed');
const report = {schemaVersion: 1, status: failed.length ? 'failed' : 'passed', results};
if (process.argv[2]) await writeFile(process.argv[2], JSON.stringify(report, null, 1) + '\n');
for (const result of results) console.log(result.status === 'passed' ? 'PASS' : 'FAIL', result.name, result.message ?? '');
console.log(`external-em requests: ${results.length - failed.length}/${results.length} passed`);
process.exitCode = failed.length ? 1 : 0;
