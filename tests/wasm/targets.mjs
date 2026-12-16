/* Target declarations and early rejection use the real public API/worker. */
import assert from 'node:assert/strict';
import {mkdtemp, copyFile, readFile, writeFile, rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join, sep} from 'node:path';
import {pathToFileURL} from 'node:url';
import vm from 'node:vm';
import {compilerCapabilities, decodeBase64} from '../../wasm/runtime.mjs';

let controls = 0;
function control(action) { action(); controls++; }
const nativeBase64 = Object.getOwnPropertyDescriptor(Uint8Array, 'fromBase64');
function checkFilesystemBytes() {
    const expected = Uint8Array.from({length: 256}, (_value, index) => index);
    const encoded = Buffer.from(expected).toString('base64');
    assert.deepEqual(decodeBase64(encoded), expected);
    assert.deepEqual(decodeBase64(encoded.slice(0, -2) + ' \n'), expected);
    assert.deepEqual(decodeBase64(''), new Uint8Array(0));
    assert.throws(() => decodeBase64('invalid%base64'));
}
control(checkFilesystemBytes);
control(() => {
    Object.defineProperty(Uint8Array, 'fromBase64', {value: undefined, configurable: true});
    try {
        checkFilesystemBytes();
    } finally {
        if (nativeBase64) Object.defineProperty(Uint8Array, 'fromBase64', nativeBase64);
        else delete Uint8Array.fromBase64;
    }
});
const source = {files: {'main.c': 'int main(void) { return 0; }\n'}};
const stage = '/ack/lib/ack/em_cemcom.ansi';
const manifest = {
    schemaVersion: 1,
    driver: {module: 'missing-driver.mjs', wasm: 'missing-driver.wasm'},
    stages: {[stage]: {module: 'missing-stage.mjs', wasm: 'missing-stage.wasm'}},
    runner: {target: 'cpm'},
    capabilities: {
        languages: ['c', 'pascal', 'modula2', 'basic'], targets: ['cpm', 'linux386'],
        optimization: [0, 1], defaultTarget: 'cpm',
        targetDetails: {
            cpm: {label: 'CP/M', languages: ['c', 'pascal', 'modula2', 'basic'],
                extension: '.com', optimization: [0, 1], maxArtifactBytes: 65536,
                stages: [stage], runner: 'cpm'},
            linux386: {label: 'Linux i386', languages: ['c'], extension: '.elf',
                optimization: [0], maxArtifactBytes: 16777216, stages: [stage], runner: null,
                note: 'Integer fixture coverage.', languageProfiles: {c: 'integer'}},
        },
    },
};

control(() => {
    const caps = compilerCapabilities(manifest);
    assert.deepEqual(caps.targets, ['cpm', 'linux386']);
    assert.equal(caps.targetDetails.linux386.extension, '.elf');
    assert.equal(caps.targetDetails.linux386.runner, null);
    assert.equal(caps.targetDetails.linux386.note, 'Integer fixture coverage.');
    assert.equal(caps.targetDetails.linux386.languageProfiles.c, 'integer');
    caps.targetDetails.linux386.languageProfiles.c = 'console';
    assert.equal(manifest.capabilities.targetDetails.linux386.languageProfiles.c, 'integer');
    caps.targetDetails.cpm.languages.length = 0;
    caps.targetDetails.cpm.stages.length = 0;
    assert.equal(manifest.capabilities.targetDetails.cpm.languages.length, 4);
    assert.equal(manifest.capabilities.targetDetails.cpm.stages.length, 1);
});
control(() => {
    const legacy = structuredClone(manifest);
    legacy.capabilities.targets = ['cpm'];
    delete legacy.capabilities.targetDetails;
    const caps = compilerCapabilities(legacy);
    assert.equal(caps.targetDetails.cpm.extension, '.com');
    assert.equal(caps.targetDetails.cpm.maxArtifactBytes, 65536);
});
control(() => {
    const compact = structuredClone(manifest);
    compact.capabilities.targetDetails.cpm.languageProfiles = {pascal: 'compact-console'};
    const caps = compilerCapabilities(compact);
    assert.equal(caps.targetDetails.cpm.languageProfiles.pascal, 'compact-console');
    caps.targetDetails.cpm.languageProfiles.pascal = 'console';
    assert.equal(compact.capabilities.targetDetails.cpm.languageProfiles.pascal, 'compact-console');
});
control(() => {
    const restored = structuredClone(manifest);
    restored.capabilities.languages.push('fortran');
    restored.capabilities.targetDetails.linux386.languages.push('fortran');
    const caps = compilerCapabilities(restored);
    assert(caps.languages.includes('fortran'));
    assert(caps.targetDetails.linux386.languages.includes('fortran'));
    assert(!caps.targetDetails.cpm.languages.includes('fortran'));
});
control(() => {
    const withProvider = structuredClone(manifest);
    const detail = withProvider.capabilities.targetDetails.cpm;
    for (const path of ['/ack/bin/aslod', ...['cpp.ansi', 'em_pc', 'em_opt', 'cpm/ncg', 'cpm/as', 'em_led']
            .map(name => '/ack/lib/ack/' + name)]) {
        withProvider.stages[path] = {module: 'stage.mjs', wasm: 'stage.wasm'};
        detail.stages.push(path);
    }
    detail.pascalCProviderVersion = 1;
    assert.throws(() => compilerCapabilities(withProvider), {code: 'INVALID_PACKAGE'});
    const caps = withProvider.capabilities;
    caps.targets = ['cpm'];
    delete caps.targetDetails.linux386;
    caps.dataModelSchemaVersion = 1;
    const sha256 = 'a'.repeat(64);
    withProvider.filesystemInventory = ['/ack/share/ack/descr/cpm', '/ack/share/ack/descr/fe'].map(path =>
        ({path, sha256, nativeSha256: sha256}));
    const layout = bytes => ({bytes, alignmentBytes: 2});
    const dataModel = detail.dataModel = {schemaVersion: 1, profile: 'ack-cpm-default',
        architecture: 'i80', em: {wordBytes: 2, pointerBytes: 2},
        c: {short: layout(2), int: layout(2), long: layout(4), longLong: null, pointer: layout(2),
            float: layout(4), double: layout(8), longDouble: layout(8)},
        descriptor: {path: 'plat/cpm/descr', sha256}, frontend: {path: 'lib/descr/fe', sha256}};
    assert.equal(compilerCapabilities(withProvider).targetDetails.cpm.pascalCProviderVersion, 1);
    const wrongPointer = {...dataModel, em: {wordBytes: 2, pointerBytes: 4},
        c: {...dataModel.c, pointer: layout(4)}};
    const wrongWord = {...wrongPointer, em: {wordBytes: 4, pointerBytes: 4},
        c: {...wrongPointer.c, int: layout(4)}};
    for (const change of [{runner: null}, {extension: '.out'}, {optimization: [0]}, {languages: ['c']},
        {stages: detail.stages.filter(path => !path.endsWith('/cpm/ncg'))},
        {dataModel: wrongPointer}, {dataModel: wrongWord}, {dataModel: {...dataModel, architecture: 'z80'}}]) {
        withProvider.capabilities.targetDetails.cpm = {...detail, ...change};
        assert.throws(() => compilerCapabilities(withProvider), {code: 'INVALID_PACKAGE'});
    }
});
control(() => {
    const withEm = structuredClone(manifest);
    const caps = withEm.capabilities;
    const stages = ['em_int', 'em_pc', 'em_opt', 'em_ass'].map(name => '/ack/lib/ack/' + name);
    for (const path of stages) withEm.stages[path] = {module: 'stage.mjs', wasm: 'stage.wasm'};
    caps.targets.push('em44');
    const detail = caps.targetDetails.em44 = {...caps.targetDetails.cpm, runner: 'em', extension: '.out', stages};
    assert.equal(compilerCapabilities(withEm).targetDetails.em44.pascalConsoleProfile, undefined);
    detail.pascalConsoleProfile = 'classical-console-v1';
    assert.equal(compilerCapabilities(withEm).targetDetails.em44.pascalConsoleProfile, 'classical-console-v1');
    assert.equal(compilerCapabilities(withEm).targetDetails.em44.pascalCProviderVersion, undefined);
    detail.pascalCProviderVersion = 1;
    assert.throws(() => compilerCapabilities(withEm), {code: 'INVALID_PACKAGE'});
    stages.push(stage);
    assert.throws(() => compilerCapabilities(withEm), {code: 'INVALID_PACKAGE'});
    const cpp = '/ack/lib/ack/cpp.ansi';
    withEm.stages[cpp] = {module: 'cpp.mjs', wasm: 'cpp.wasm'};
    stages.push(cpp);
    assert.equal(compilerCapabilities(withEm).targetDetails.em44.pascalCProviderVersion, 1);
    detail.pascalCProviderVersion = 2;
    assert.throws(() => compilerCapabilities(withEm), {code: 'INVALID_PACKAGE'});
    delete detail.pascalCProviderVersion;
    caps.targets.push('em22');
    const em22 = caps.targetDetails.em22 = {...detail};
    assert.throws(() => compilerCapabilities(withEm), {code: 'INVALID_PACKAGE'});
    delete em22.pascalConsoleProfile;
    assert.equal(compilerCapabilities(withEm).targetDetails.em22.pascalCProviderVersion, undefined);
    em22.pascalCProviderVersion = 1;
    assert.equal(compilerCapabilities(withEm).targetDetails.em22.pascalCProviderVersion, 1);
    for (const change of [{runner: null}, {extension: '.k'}, {optimization: [0]}, {languages: ['pascal']},
        {stages: stages.filter(path => !path.endsWith('em_pc'))}, {pascalCProviderVersion: 2}]) {
        caps.targetDetails.em22 = {...em22, ...change};
        assert.throws(() => compilerCapabilities(withEm), {code: 'INVALID_PACKAGE'});
    }
    caps.targets.pop();
    delete caps.targetDetails.em22;
    for (const change of [{runner: null}, {extension: '.k'}, {optimization: [0]}, {languages: ['c']},
        {stages: stages.filter(path => !path.endsWith('em_pc'))},
        {stages: stages.filter(path => !path.endsWith('em_opt'))},
        {stages: stages.filter(path => !path.endsWith('em_ass'))}, {pascalConsoleProfile: 'unknown'}]) {
        caps.targetDetails.em44 = {...detail, ...change};
        assert.throws(() => compilerCapabilities(withEm), {code: 'INVALID_PACKAGE'});
    }
});
control(() => {
    const minix = structuredClone(manifest);
    const caps = minix.capabilities;
    const profile = 'm68000-soft-float-v1';
    const stages = ['/ack/lib/ack/em_a68s24', '/ack/lib/ack/em_led', '/ack/lib/ack/minix68k/cv'];
    for (const path of stages) minix.stages[path] = {module: 'stage.mjs', wasm: 'stage.wasm'};
    caps.targets.push('minix68k');
    caps.languages.push('algol68');
    const detail = caps.targetDetails.minix68k = {label: 'MINIX68K', languages: ['algol68'],
        extension: '.out', optimization: [0, 1], maxArtifactBytes: 65536, runner: null, stages};
    assert.equal(compilerCapabilities(minix).targetDetails.minix68k.algolRuntimeProfile, undefined);
    detail.algolRuntimeProfile = profile;
    assert.throws(() => compilerCapabilities(minix), {code: 'INVALID_PACKAGE'});
    minix.filesystemInventory = [{path: '/ack/share/ack/minix68k/libem-softfloat.a',
        bytes: 42, sha256: 'a'.repeat(64)}];
    assert.equal(compilerCapabilities(minix).targetDetails.minix68k.algolRuntimeProfile, profile);
    for (const change of [{algolRuntimeProfile: 'unknown'}, {languages: ['c']}, {stages: stages.slice(1)}]) {
        caps.targetDetails.minix68k = {...detail, ...change};
        assert.throws(() => compilerCapabilities(minix), {code: 'INVALID_PACKAGE'});
    }
    caps.targetDetails.minix68k = detail;
    caps.targetDetails.linux386.algolRuntimeProfile = profile;
    assert.throws(() => compilerCapabilities(minix), {code: 'INVALID_PACKAGE'});
});
for (const language of ['pascal', 'modula2', 'basic', 'fortran', 'occam']) {
    control(() => {
        const restored = structuredClone(manifest);
        if (!restored.capabilities.languages.includes(language)) restored.capabilities.languages.push(language);
        restored.capabilities.targetDetails.linux386.languages.push(language);
        restored.capabilities.targetDetails.linux386.languageProfiles[language] = 'integer';
        const caps = compilerCapabilities(restored);
        assert.equal(caps.targetDetails.linux386.languageProfiles[language], 'integer');
    });
}
control(() => {
    const restored = structuredClone(manifest);
    restored.capabilities.languages.push('occam');
    restored.capabilities.targetDetails.linux386.languages.push('occam');
    assert(compilerCapabilities(restored).targetDetails.linux386.languages.includes('occam'));
});
for (const target of ['em22', 'em44']) {
    control(() => {
        const declared = structuredClone(manifest);
        const interpreter = '/ack/lib/ack/em_int';
        declared.stages[interpreter] = {module: 'interpreter.mjs', wasm: 'interpreter.wasm'};
        declared.capabilities.targets.push(target);
        declared.capabilities.targetDetails[target] = {
            ...declared.capabilities.targetDetails.linux386, runner: 'em', stages: [stage, interpreter],
        };
        assert.equal(compilerCapabilities(declared).targetDetails[target].runner, 'em');
        declared.capabilities.targetDetails[target].stages.pop();
        assert.throws(() => compilerCapabilities(declared), {code: 'INVALID_PACKAGE'});
        declared.capabilities.targetDetails[target].runner = null;
        assert.equal(compilerCapabilities(declared).targetDetails[target].runner, null);
    });
}
for (const mutate of [
    value => { delete value.capabilities.targetDetails; },
    value => { delete value.capabilities.targetDetails.linux386; },
    value => { value.capabilities.targetDetails.linux386.languages = ['fortran']; },
    value => { value.capabilities.targetDetails.linux386.stages = ['/ack/not-bundled']; },
    value => { value.capabilities.targetDetails.linux386.stages = [stage, stage]; },
    value => { value.capabilities.targetDetails.linux386.maxArtifactBytes = 16777217; },
    value => { value.capabilities.targetDetails.linux386.extension = '/../outside'; },
    value => { value.capabilities.targetDetails.linux386.runner = 'cpm'; },
    value => { value.capabilities.targetDetails.linux386.runner = 'em'; },
    value => { value.capabilities.defaultTarget = 'missing'; },
    value => { value.capabilities.targetDetails.linux386.note = {}; },
    value => { value.capabilities.targetDetails.linux386.languageProfiles = {c: 'unbounded'}; },
    value => { value.capabilities.targetDetails.linux386.languageProfiles = {c: 'compact-console'}; },
    value => { value.capabilities.targetDetails.linux386.languageProfiles = {pascal: 'console'}; },
    value => { value.capabilities.targets.push('../escape'); },
    value => { value.capabilities.targets.push('cpm'); },
]) {
    control(() => {
        const changed = structuredClone(manifest);
        mutate(changed);
        assert.throws(() => compilerCapabilities(changed), error => error.code === 'INVALID_PACKAGE');
    });
}

const packagePath = await mkdtemp(join(tmpdir(), 'ack-target-api-'));
try {
    for (const name of ['ack.mjs', 'runtime.mjs', 'worker.mjs']) {
        await copyFile(new URL('../../wasm/' + name, import.meta.url), join(packagePath, name));
    }
    await writeFile(join(packagePath, 'manifest.json'), JSON.stringify(manifest));
    const baseURL = pathToFileURL(packagePath + sep);
    const {createCompiler, getCompilerCapabilities} = await import(new URL('ack.mjs', baseURL));
    // No executable assets exist: discovery and rejected combinations must not
    // instantiate or even try to import a compiler stage.
    const caps = await getCompilerCapabilities({baseURL});
    control(() => assert.deepEqual(caps.targets, ['cpm', 'linux386']));
    const compiler = createCompiler({baseURL});
    try {
        for (const [request, code, target] of [
            [{...source, target: 'missing'}, 'UNSUPPORTED_TARGET', 'missing'],
            [{files: {'main.p': 'program main; begin end.\n'}, target: 'linux386'}, 'UNSUPPORTED_LANGUAGE', 'linux386'],
            [{files: {'main.f': '      END\n'}, target: 'linux386'}, 'UNSUPPORTED_LANGUAGE', 'linux386'],
            [{files: {'main.f': '      END\n'}, language: 'fortran'}, 'UNSUPPORTED_LANGUAGE', 'cpm'],
            [{files: {'main.ocm': 'SKIP\n'}, language: 'occam'}, 'UNSUPPORTED_LANGUAGE', 'cpm'],
            [{...source, target: 'linux386', optimize: 1}, 'UNSUPPORTED_OPTION', 'linux386'],
            [{...source, target: 'linux386', output: 'program.com'}, 'INVALID_REQUEST', 'linux386'],
            [{...source, output: 'program.elf'}, 'INVALID_REQUEST', 'cpm'],
            [{...source, files: {...source.files, 'program.com/input.h': ''}}, 'INVALID_REQUEST', 'cpm'],
            [{...source, target: 'linux386', files: {...source.files, 'program.elf/input.h': ''}}, 'INVALID_REQUEST', 'linux386'],
        ]) {
            await assert.rejects(compiler.compile(request), error => {
                assert.equal(error.code, code);
                assert.equal(error.target, target);
                assert.equal(error.artifact, undefined);
                assert.deepEqual(error.stages, []);
                return true;
            });
            controls++;
        }
        for (const target of ['', '../cpm', '-mcpm', 'x/y', 0, {}]) {
            await assert.rejects(compiler.compile({...source, target}), error => error.code === 'UNSUPPORTED_OPTION');
            controls++;
        }
        const controller = new AbortController();
        controller.abort();
        await assert.rejects(compiler.compile({...source, target: 'linux386'}, {signal: controller.signal}),
            error => error.code === 'ABORTED');
        controls++;
    } finally { compiler.dispose(); }
} finally { await rm(packagePath, {recursive: true, force: true}); }

// A multi-target package legitimately exceeds the former 128-file ceiling.
// Keep the replacement cap and all required-asset/size validation enforceable.
const workerSource = await readFile(new URL('../../wasm/offline-worker.js', import.meta.url), 'utf8');
const context = vm.createContext({URL, TextDecoder,
    self: {location: {href: 'https://example.test/ack/offline-worker.js?version=' + '0'.repeat(64)},
        addEventListener() {}},
});
vm.runInContext(workerSource + '\nthis.testManifest = parseManifest;', context);
const packageNames = ['index.html', 'editor.mjs', 'offline.mjs', 'offline-worker.js',
    'ack.mjs', 'worker.mjs', 'runtime.mjs', 'filesystem.json',
    'driver.mjs', 'driver.wasm', 'stage.mjs', 'stage.wasm'];
function offlineManifest(count) {
    const names = [...packageNames];
    while (names.length < count) names.push('extra-' + names.length + '.wasm');
    return {schemaVersion: 1, filesystem: 'filesystem.json',
        driver: {module: 'driver.mjs', wasm: 'driver.wasm'},
        stages: {[stage]: {module: 'stage.mjs', wasm: 'stage.wasm'}},
        files: names.map(path => ({path, bytes: 1, sha256: '0'.repeat(64)}))};
}
function parseOffline(value) {
    return context.testManifest(new TextEncoder().encode(JSON.stringify(value)));
}
control(() => assert.equal(parseOffline(offlineManifest(200)).manifest.files.length, 200));
control(() => assert.equal(parseOffline(offlineManifest(512)).manifest.files.length, 512));
control(() => assert.throws(() => parseOffline(offlineManifest(513)), /Unsupported offline compiler manifest/));
control(() => {
    const value = offlineManifest(200);
    value.files.pop();
    value.files[0].bytes = 128 * 1024 * 1024;
    assert.throws(() => parseOffline(value), /exceeds 128 MiB/);
});
control(() => {
    const value = offlineManifest(200);
    value.files = value.files.filter(file => file.path !== 'stage.wasm');
    assert.throws(() => parseOffline(value), /omits a required compiler asset/);
});
console.log('Wasm target API: ' + controls + ' controls passed');
