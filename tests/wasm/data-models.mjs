/* Exercise public metadata discovery without loading compiler executables. */
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {copyFile, mkdtemp, readFile, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join, sep} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {compilerCapabilities, verifyDataModelFiles} from '../../wasm/runtime.mjs';

const root = new URL('../../', import.meta.url);
const models = JSON.parse(execFileSync(process.env.PYTHON || 'python3',
  [fileURLToPath(new URL('scripts/generate-target-data-models.py', root)), '--json'], {encoding: 'utf8'})).targets;
const catalog = JSON.parse(await readFile(new URL('wasm/targets.json', root), 'utf8'));
const stage = '/ack/lib/ack/em_cemcom.ansi';
function fixture(selected = Object.keys(models)) {
  const inventory = new Map();
  const details = {};
  for (const target of selected) {
    const dataModel = structuredClone(models[target]);
    for (const [field, path] of [['descriptor', '/ack/share/ack/descr/' + target],
      ['frontend', '/ack/share/ack/descr/fe']]) {
      inventory.set(path, {path, sha256: dataModel[field].sha256, nativeSha256: dataModel[field].sha256});
    }
    details[target] = {label: target, languages: ['c'], extension: '.out',
      optimization: [0, 1], maxArtifactBytes: 65536, runner: null, stages: [stage], dataModel};
  }
  return {schemaVersion: 1, driver: {module: 'absent-driver.mjs', wasm: 'absent-driver.wasm'},
    stages: {[stage]: {module: 'absent-stage.mjs', wasm: 'absent-stage.wasm'}},
    filesystemInventory: [...inventory.values()],
    capabilities: {languages: ['c'], targets: selected, optimization: [0, 1],
      defaultTarget: selected[0], dataModelSchemaVersion: 1, targetDetails: details}};
}
function externalFixture(externalModels = {
  em22: {word: 2, pointer: 2, targets: ['em22', 'cpm', 'pc86', 'msdos86']},
  em44: {word: 4, pointer: 4, targets: ['em44', 'linux386']},
}) {
  const targets = Object.values(externalModels).flatMap(model => model.targets);
  const manifest = fixture(targets);
  const encode = '/ack/lib/ack/em_encode';
  manifest.stages[encode] = {module: 'absent-encode.mjs', wasm: 'absent-encode.wasm'};
  for (const target of targets) manifest.capabilities.targetDetails[target].stages.push(encode);
  manifest.capabilities.externalEm = {models: structuredClone(externalModels), runtimes: ['c'], targets};
  return manifest;
}
let controls = 0;
function check(test) { test(); controls++; }
check(() => {
  assert.deepEqual(Object.keys(models).sort(), Object.keys(catalog.targets).sort());
  assert.equal(models.linux68000.architecture, 'm68k4');
  assert.equal(models.z80native.architecture, 'z80');
  assert.equal(models.eater65c02.architecture, 'mos6500');
  const caps = compilerCapabilities(fixture());
  assert.equal(caps.dataModelSchemaVersion, 1);
  for (const [target, model] of Object.entries(models)) assert.deepEqual(caps.targetDetails[target].dataModel, model);
});
check(() => {
  const manifest = fixture(['em24', 'linux386']);
  const before = structuredClone(manifest);
  const model = compilerCapabilities(manifest).targetDetails.linux386.dataModel;
  model.em.wordBytes = 2;
  model.c.longLong.bytes = 4;
  model.c.pointer.alignmentBytes = 1;
  model.descriptor.sha256 = 'f'.repeat(64);
  model.frontend.path = 'wrong';
  assert.deepEqual(manifest, before);
});
check(() => {
  const manifest = fixture(['em44']);
  delete manifest.capabilities.dataModelSchemaVersion;
  delete manifest.capabilities.targetDetails.em44.dataModel;
  delete manifest.filesystemInventory;
  const caps = compilerCapabilities(manifest);
  assert.equal(caps.dataModelSchemaVersion, undefined);
  assert.equal(caps.targetDetails.em44.dataModel, undefined);
});
const modelOf = value => value.capabilities.targetDetails.linux386.dataModel;
for (const mutate of [
  value => { value.capabilities.dataModelSchemaVersion = 2; },
  value => { value.capabilities.dataModelSchemaVersion = true; },
  value => { delete value.capabilities.dataModelSchemaVersion; },
  value => { delete value.capabilities.targetDetails.em24.dataModel; },
  value => { delete value.capabilities.targetDetails.linux386.dataModel; },
  value => { value.capabilities.targetDetails.linux386.dataModel = null; },
  value => { modelOf(value).schemaVersion = 2; },
  value => { modelOf(value).profile = 'ack-em24-default'; },
  value => { modelOf(value).architecture = 'aarch64'; },
  value => { modelOf(value).qualified = true; },
  value => { modelOf(value).em.wordBytes = 8; },
  value => { modelOf(value).em.pointerBytes = 2; },
  value => { modelOf(value).em.wordBytes = true; },
  value => { modelOf(value).c.int.bytes = 2; },
  value => { modelOf(value).c.pointer.bytes = 2; },
  value => { modelOf(value).c.long.bytes = 8; },
  value => { modelOf(value).c.double.bytes = 4.5; },
  value => { modelOf(value).c.double.alignmentBytes = 16; },
  value => { modelOf(value).c.float.alignmentBytes = 3; },
  value => { modelOf(value).c.short.alignmentBytes = 0; },
  value => { modelOf(value).c.longLong.bytes = true; },
  value => { modelOf(value).c.longDouble = {bytes: 4, alignmentBytes: 4}; },
  value => { modelOf(value).descriptor.path = 'plat/em24/descr'; },
  value => { modelOf(value).descriptor.sha256 = 'A'.repeat(64); },
  value => { modelOf(value).frontend.sha256 = '0'.repeat(64); },
  value => { delete value.filesystemInventory; },
  value => { value.filesystemInventory.pop(); },
  value => { value.filesystemInventory.push(structuredClone(value.filesystemInventory[0])); },
  value => { value.filesystemInventory[0].nativeSha256 = '0'.repeat(64); },
  value => { value.capabilities.targetDetails.em24.dataModel.em.pointerBytes = 2; },
]) check(() => {
  const manifest = fixture(['em24', 'linux386']);
  mutate(manifest);
  assert.throws(() => compilerCapabilities(manifest), error => error.code === 'INVALID_PACKAGE');
});
for (const externalModels of [
  undefined,
  {em22: {word: 2, pointer: 2, targets: ['em22']}},
  {em22: {word: 2, pointer: 2, targets: ['cpm']}},
  {em22: {word: 2, pointer: 2, targets: ['pc86']}},
  {em22: {word: 2, pointer: 2, targets: ['msdos86']}},
  {em44: {word: 4, pointer: 4, targets: ['em44', 'linux386']}},
  {em22: {word: 2, pointer: 2, targets: ['cpm']},
    em44: {word: 4, pointer: 4, targets: ['linux386']}},
]) check(() => {
  const manifest = externalFixture(externalModels);
  assert.deepEqual(compilerCapabilities(manifest).externalEm, manifest.capabilities.externalEm);
});
check(() => {
  const manifest = externalFixture();
  const before = structuredClone(manifest);
  const caps = compilerCapabilities(manifest);
  caps.externalEm.models.em22.targets.pop();
  caps.externalEm.models.em44.word = 2;
  caps.externalEm.targets.pop();
  caps.targetDetails.cpm.dataModel.em.pointerBytes = 4;
  assert.deepEqual(manifest, before);
  assert.deepEqual(compilerCapabilities(manifest).externalEm, before.capabilities.externalEm);
});
for (const hasDataModels of [true, false]) check(() => {
  const manifest = externalFixture({em44: {word: 4, pointer: 4, targets: ['em44', 'linux386']}});
  const expected = structuredClone(manifest.capabilities.externalEm);
  delete manifest.capabilities.externalEm.models.em44.targets;
  if (!hasDataModels) {
    delete manifest.capabilities.dataModelSchemaVersion;
    delete manifest.filesystemInventory;
    for (const detail of Object.values(manifest.capabilities.targetDetails)) delete detail.dataModel;
  }
  const caps = compilerCapabilities(manifest);
  assert.deepEqual(caps.externalEm, expected);
  assert.equal(caps.dataModelSchemaVersion, hasDataModels ? 1 : undefined);
});
// Keep each altered layout valid in isolation, so the external-model check
// must reject it. CP/M's 2/4 case isolates the pointer comparison; Linux's
// 2/4 case isolates the word comparison. Neither is an EM22/EM44 ABI.
for (const [target, wordBytes, pointerBytes] of [
  ['cpm', 2, 4], ['cpm', 4, 4], ['linux386', 2, 4], ['linux386', 2, 2],
  ['pc86', 2, 4], ['pc86', 4, 4],
  ['msdos86', 2, 4], ['msdos86', 4, 4],
]) check(() => {
  const manifest = externalFixture();
  const model = manifest.capabilities.targetDetails[target].dataModel;
  model.em = {wordBytes, pointerBytes};
  model.c.int = {bytes: wordBytes, alignmentBytes: wordBytes};
  model.c.pointer = {bytes: pointerBytes, alignmentBytes: pointerBytes};
  const declarationOnly = structuredClone(manifest);
  delete declarationOnly.capabilities.externalEm;
  compilerCapabilities(declarationOnly);
  assert.throws(() => compilerCapabilities(manifest), error => error.code === 'INVALID_PACKAGE' &&
    /External EM capability conflicts/.test(error.message));
});
for (const target of ['pc86', 'msdos86']) {
  check(() => {
    const manifest = externalFixture({em22: {word: 2, pointer: 2, targets: [target]}});
    manifest.capabilities.targetDetails[target].stages = [stage];
    assert.throws(() => compilerCapabilities(manifest), error => error.code === 'INVALID_PACKAGE' &&
      /Invalid external EM model: em22/.test(error.message));
  });
  check(() => {
    const manifest = externalFixture({em44: {word: 4, pointer: 4, targets: [target]}});
    assert.throws(() => compilerCapabilities(manifest), error => error.code === 'INVALID_PACKAGE' &&
      /Invalid external EM model: em44/.test(error.message));
  });
}

const payload = {schemaVersion: 1, files: []};
for (const [source, path] of [['plat/linux386/descr', '/ack/share/ack/descr/linux386'],
  ['lib/descr/fe', '/ack/share/ack/descr/fe']]) {
  payload.files.push({path, data: (await readFile(new URL(source, root))).toString('base64')});
}
await verifyDataModelFiles(payload, models.linux386); controls++;
for (const mutate of [
  value => { value.schemaVersion = true; },
  value => { value.files.pop(); },
  value => { value.files.push(structuredClone(value.files[0])); },
  value => { value.files.push({...value.files[0], path: '/ack/share/ack/descr/./linux386'}); },
  value => { value.files.push({...value.files[0], path: '/ack/share/ack/descr//linux386'}); },
  value => { value.files.push({...value.files[0], path: '/ack/share/ack/descr/x/../linux386'}); },
  value => { value.files[0].data = '%%%invalid%%%'; },
  value => { value.files[0].data = Buffer.from('substituted descriptor').toString('base64'); },
]) {
  const changed = structuredClone(payload);
  mutate(changed);
  await assert.rejects(verifyDataModelFiles(changed, models.linux386), error => error.code === 'INVALID_PACKAGE');
  controls++;
}
for (const path of ['/ack/share/ack/descr/./linux386', '/ack/share/ack/descr//linux386',
  '/ack/share/ack/descr/x/../linux386', '/ack/share\\ack/descr/linux386', '/ack/share/ack/descr/linux386\0']) {
  check(() => {
    const manifest = fixture();
    manifest.filesystemInventory.push({path, sha256: 'a'.repeat(64), nativeSha256: 'a'.repeat(64)});
    assert.throws(() => compilerCapabilities(manifest), error => error.code === 'INVALID_PACKAGE');
  });
}

// HTTP origins lack crypto.subtle. Exercise the same integrity gate against
// Node's independent SHA-256 oracle, including padding boundaries and binary
// values, while actually removing both forms of the optional browser API.
const cryptoProperty = Object.getOwnPropertyDescriptor(globalThis, 'crypto');
try {
  for (const crypto of [undefined, {}]) {
    Object.defineProperty(globalThis, 'crypto', {configurable: true, value: crypto});
    await verifyDataModelFiles(payload, models.linux386); controls++;
    for (const length of [0, 1, 3, 55, 56, 63, 64, 65, 119, 120, 127, 128, 129, 1024, 65537]) {
      const bytes = Uint8Array.from({length}, (_, i) => (i * 197 + length * 37) & 255);
      const digest = createHash('sha256').update(bytes).digest('hex');
      const model = structuredClone(models.linux386);
      model.descriptor.sha256 = digest;
      const filesystem = structuredClone(payload);
      filesystem.files[0].data = Buffer.from(bytes).toString('base64');
      await verifyDataModelFiles(filesystem, model); controls++;
      model.descriptor.sha256 = (digest[0] === '0' ? '1' : '0') + digest.slice(1);
      await assert.rejects(verifyDataModelFiles(filesystem, model), error => error.code === 'INVALID_PACKAGE');
      controls++;
    }
  }
} finally {
  if (cryptoProperty) Object.defineProperty(globalThis, 'crypto', cryptoProperty);
  else delete globalThis.crypto;
}

const temporary = await mkdtemp(join(tmpdir(), 'ack-data-model-api-'));
try {
  for (const name of ['ack.mjs', 'runtime.mjs']) await copyFile(new URL('wasm/' + name, root), join(temporary, name));
  await writeFile(join(temporary, 'manifest.json'), JSON.stringify(fixture()));
  const baseURL = pathToFileURL(temporary + sep);
  const {getCompilerCapabilities} = await import(new URL('ack.mjs', baseURL));
  const caps = await getCompilerCapabilities({baseURL});
  check(() => assert.deepEqual(caps.targetDetails.em24.dataModel.em, {wordBytes: 2, pointerBytes: 4}));
  check(() => assert.deepEqual(caps.targetDetails.msdos386.dataModel.c.pointer, {bytes: 4, alignmentBytes: 2}));
  check(() => assert.equal(caps.targetDetails.rpi.dataModel.c.double.bytes, 4));
} finally { await rm(temporary, {recursive: true, force: true}); }
console.log(`Declared data model API: ${controls} controls passed across ${Object.keys(models).length} targets`);
