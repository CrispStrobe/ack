/* Compare the same images and profile changes on two trusted extracted packages.
 * All mutations happen on disposable copies, including those between runs. */
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {cp, mkdtemp, readFile, rm, symlink, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join, resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {parseArgs} from 'node:util';
import {createNativeEmRunner} from '../../examples/brickwright/native-em-runner.mjs';

const {positionals: [native, wasm, ...extra], values} = parseArgs({
    allowPositionals: true,
    options: {'file-limits': {type: 'boolean', default: false}, revision: {type: 'string'}}
});
const {'file-limits': fileLimits, revision} = values;
assert.ok(native && wasm && !extra.length,
    'Usage: node tests/external-em/runner-profile.mjs NATIVE_DIR WASM_DIR [--file-limits] [--revision FULL_SHA]');
if (revision !== undefined) assert.match(revision, /^[0-9a-f]{40}$/, 'Expected a full lowercase Git revision');
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
// Linked exit(7) images from exit_image() in scripts/package-native-em-runner.py.
const images = {
    em22: Buffer.from('ad0e0100000003000200020000000000040002000100000000000800000000000701fe590301000000030000000000', 'hex'),
    em44: Buffer.from('ad0e01000000030004000400000000000400000002000000010000000000000000000000080000000000000000000000' +
        '0701fe5903010000000000010000000000000000000000', 'hex')
};

async function checkPairRevision(root, expected) {
    const [nativeManifest, nativeSource, wasmManifest] = await Promise.all(
        ['native/RUNNER.json', 'native/SOURCE.json', 'wasm/manifest.json'].map(async name =>
            JSON.parse(await readFile(join(root, name)))));
    assert.equal(nativeManifest.revision, expected, 'Native runner revision differs from the requested revision');
    assert.equal(nativeSource.revision, expected, 'Native source record differs from the requested revision');
    assert.equal(wasmManifest.source?.revision, expected, 'Wasm runner revision differs from the requested revision');
    assert.match(nativeManifest.sourceTree, /^[0-9a-f]{40}$/, 'Expected a full native source tree ID');
    assert.equal(nativeSource.sourceTree, nativeManifest.sourceTree, 'Native source tree records disagree');
    assert.equal(nativeManifest.repository, 'https://github.com/CrispStrobe/ack', 'Unexpected native source repository');
    assert.equal(nativeSource.repository, nativeManifest.repository, 'Native source repositories disagree');
    assert.equal(wasmManifest.source.repository, nativeManifest.repository, 'Wasm source repository differs from native');
    assert.equal(wasmManifest.source.dirty, false, 'Wasm runner requires a clean source revision');
    assert.deepEqual(wasmManifest.source.changedPaths, [], 'Wasm runner source contains local changes');
}

async function qualify(directory, isNative) {
    const path = join(directory, isNative ? 'RUNNER.json' : 'manifest.json');
    const original = await readFile(path);
    const manifest = JSON.parse(original);
    const expected = sha(original);
    const asset = join(directory, isNative ? 'bin/em_int' : 'stage-em-int.wasm');
    const binary = await readFile(asset);
    const create = isNative ? options => createNativeEmRunner(asset, options) :
        (await import(pathToFileURL(join(directory, 'em.mjs')))).createEmRunner;
    const open = pin => create({expectedManifestSha256: pin, ...(isNative && fileLimits ? {fileLimits: true} : {})});
    const refused = [];
    const clockProbeRefused = [];
    async function refuse(runner, code, name) {
        const starts = [];
        await assert.rejects(runner.run({artifact: images.em44}, {
            onProgress: event => { if (event.event === 'start') starts.push(event); }
        }), {code});
        assert.deepEqual(starts, []);
        // Exercise the same package admission when discovering capabilities.
        // Earlier packages can still run the original profile checks.
        if (typeof runner.probeClock === 'function' && ['changedManifest', 'profileVersion'].includes(name)) {
            await assert.rejects(runner.probeClock('em44', {
                onProgress: event => { if (event.event === 'start') starts.push(event); }
            }), {code});
            assert.deepEqual(starts, []);
            clockProbeRefused.push(name);
        }
        refused.push(name);
    }
    const runner = open(expected);
    const models = {};
    try {
        for (const [model, artifact] of Object.entries(images)) {
            const result = await runner.run({artifact});
            assert.equal(result.manifestSha256, expected);
            assert.equal(result.model, model);
            assert.equal(isNative ? result.runner.executableSha256 : result.runner.wasmSha256, sha(binary));
            assert.equal(result.exitCode, 7);
            assert.equal(result.stdout.length + result.stderr.length, 0);
            await assert.rejects(runner.run({artifact, instructionLimit: 1}),
                {code: 'INSTRUCTION_LIMIT', instructionsExecuted: 1, nextPC: 1});
            const bad = Buffer.from(artifact);
            bad[6] = 4;
            await assert.rejects(runner.run({artifact: bad}), {code: 'UNSUPPORTED_IMAGE_VERSION'});
            models[model] = {imageSha256: sha(artifact), exitCode: result.exitCode, budgetPC: 1};
        }
        if (fileLimits) {
            const files = {'input.bin': Uint8Array.of(0, 255, 65)};
            const result = await runner.run({artifact: images.em22, files});
            assert.equal(result.exitCode, 7);
            assert.deepEqual(Object.keys(result.files), ['input.bin']);
            assert.deepEqual([...result.files['input.bin']], [...files['input.bin']]);
        }
        assert.throws(() => open('F'.repeat(64)), {code: 'INVALID_REQUEST'});
        await writeFile(path, Buffer.concat([original, Buffer.from('\n')]));
        await refuse(runner, 'PACKAGE_MISMATCH', 'changedManifest');
        const changes = {
            runtimeVersion: 2, apiVersion: 2, profileVersion: 2, imageVersion: 4, models: ['em22']
        };
        if (isNative) Object.assign(changes, {entrypoint: '../em_int', core: 'emvm', instructionBudgetOption: '-x'});
        for (const [name, value] of Object.entries(changes)) {
            const changed = {...manifest, runner: {...manifest.runner, [name]: value}};
            await rejectProfile(name, changed);
        }
        if (isNative) await rejectProfile('host', {...manifest, host: 'unsupported'});
        async function rejectProfile(name, changed) {
            const bytes = JSON.stringify(changed);
            await writeFile(path, bytes);
            const probe = open(sha(bytes));
            try { await refuse(probe, 'UNSUPPORTED_RUNNER_PROFILE', name); }
            finally { probe.dispose(); }
        }
        await writeFile(path, original);
        const changed = Buffer.from(binary);
        changed[changed.length - 1] ^= 1;
        await writeFile(asset, changed);
        await refuse(runner, 'PACKAGE_ERROR', 'changedInterpreter');
        if (isNative) {
            await rm(asset);
            await symlink(resolve(native, 'bin/em_int'), asset);
            await refuse(runner, 'PACKAGE_ERROR', 'linkedInterpreter');
            await rm(asset);
        }
        await writeFile(asset, binary, {mode: 0o755});
        assert.equal((await runner.run({artifact: images.em44})).exitCode, 7);
        return {manifestSha256: expected, interpreterSha256: sha(binary), models, refused, clockProbeRefused, recovered: true};
    } finally {
        runner.dispose();
    }
}

const root = await mkdtemp(join(tmpdir(), 'ack profile '));
try {
    for (const [name, source] of Object.entries({native, wasm})) {
        await cp(source, join(root, name), {recursive: true, dereference: true});
    }
    if (revision !== undefined) await checkPairRevision(root, revision);
    const results = {
        host: process.platform + '-' + process.arch, node: process.version, fileLimits,
        ...(revision === undefined ? {} : {sourceRevision: revision}),
        native: await qualify(join(root, 'native'), true),
        wasm: await qualify(join(root, 'wasm'), false)
    };
    assert.deepEqual(results.native.models, results.wasm.models);
    console.log(JSON.stringify(results, null, 2));
} finally {
    await rm(root, {recursive: true, force: true});
}
