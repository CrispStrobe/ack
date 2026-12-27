// Exercise Brickwright's local Code compiler and ROM handoff under Node.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile, writeFile} from 'node:fs/promises';
import {resolve, join} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {parseArgs} from 'node:util';

const {values, positionals: [checkout, output]} = parseArgs({
    options: {package: {type: 'string'}, revision: {type: 'string'}, chromium: {type: 'string'}},
    allowPositionals: true,
});
assert.equal(Boolean(values.package), Boolean(values.revision), 'supply --package and --revision together');
assert.ok(!process.env.BW_ACK_WASM_PACKAGE && !process.env.BW_ACK_WASM_REVISION,
    'unset BW_ACK_WASM_PACKAGE and BW_ACK_WASM_REVISION and use explicit package options');
if (values.package) {
    process.env.BW_ACK_WASM_PACKAGE = resolve(values.package);
    process.env.BW_ACK_WASM_REVISION = values.revision;
}
const load = path => import(pathToFileURL(resolve(checkout, path)));
const lib = 'overlay/scratch-gui/src/lib';
const {ackRouteFor, compileAck, ackMachineConfig} = await load(lib + '/bw-lang/ack.js');
const {runMachineConfig} = await load(lib + '/bw-machines/run-machine.js');
const {ackWasmBundle, ackWasmManifest, loadAckCompiler} = await load('test/helpers/ack-wasm-package.mjs');
const manifest = await readFile(new URL('manifest.json', ackWasmBundle));
const report = {
    ackRevision: ackWasmManifest.source.revision,
    manifestSha256: createHash('sha256').update(manifest).digest('hex'),
    candidate: Boolean(values.package),
    images: {},
};
if (ackWasmManifest.testOnlyRuntimeOverride) {
    report.testOnlyRuntimeOverride = ackWasmManifest.testOnlyRuntimeOverride;
}
const options = {loadCompiler: loadAckCompiler, fetcher: () => assert.fail('remote compiler requested')};
assert.equal(ackRouteFor('ack-basic', 'eater6502', 'eater65c02'), null);
const cases = [];
for (const [language, extension] of [['c', 'c'], ['pascal', 'p']]) {
    for (const number of [42, 48]) {
        const name = language + number;
        const source = await readFile(join(output, name + '.' + extension), 'utf8');
        cases.push({name, language, source});
    }
}
if (values.chromium) {
    const source = await readFile(new URL('./cleanup.c', import.meta.url), 'utf8');
    cases.push({name: 'cleanup', language: 'c', source});
}
for (const {language, name, source} of cases) {
    const route = ackRouteFor(language, 'eater6502', 'eater65c02');
    assert.equal(route.platform, 'eater65c02');
    const rom = await compileAck(source, route, options);
    assert.equal(rom.length, 32768);
    assert.ok(rom[0x7ffd] >= 0x80);
    const {detail} = await runMachineConfig(ackMachineConfig(route), {
        fetcher: () => ({bytes: rom}), dispatch: () => {},
    });
    assert.equal(detail.kind, 'eater6502');
    assert.equal(detail.slotId, 'rom');
    assert.equal(detail.machinePreset, 'ack-eater65c02');
    assert.deepEqual(Buffer.from(detail.bytes), Buffer.from(rom));
    await writeFile(join(output, 'code-' + name + '.rom'), detail.bytes);
    report.images[name] = createHash('sha256').update(rom).digest('hex');
}
if (values.chromium) {
    const {checkChromium} = await import('./code-chromium.mjs');
    report.chromium = await checkChromium(checkout, fileURLToPath(ackWasmBundle),
        values.chromium, cases, report.manifestSha256);
}
process.stdout.write(JSON.stringify(report) + '\n');
