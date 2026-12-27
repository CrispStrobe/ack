// Exercise Brickwright's local Code compiler and ROM handoff under Node.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile, writeFile} from 'node:fs/promises';
import {resolve, join} from 'node:path';
import {pathToFileURL} from 'node:url';

const [checkout, output] = process.argv.slice(2);
const load = path => import(pathToFileURL(resolve(checkout, path)));
const lib = 'overlay/scratch-gui/src/lib';
const {ackRouteFor, compileAck, ackMachineConfig} = await load(lib + '/bw-lang/ack.js');
const {runMachineConfig} = await load(lib + '/bw-machines/run-machine.js');
assert.ok(!process.env.BW_ACK_WASM_PACKAGE, 'use the installed Code package');
const {ackWasmBundle, ackWasmManifest, loadAckCompiler} = await load('test/helpers/ack-wasm-package.mjs');
const manifest = await readFile(new URL('manifest.json', ackWasmBundle));
const report = {
    ackRevision: ackWasmManifest.source.revision,
    manifestSha256: createHash('sha256').update(manifest).digest('hex'),
    images: {},
};
const options = {loadCompiler: loadAckCompiler, fetcher: () => assert.fail('remote compiler requested')};
assert.equal(ackRouteFor('ack-basic', 'eater6502', 'eater65c02'), null);
for (const [language, extension] of [['c', 'c'], ['pascal', 'p']]) {
    const route = ackRouteFor(language, 'eater6502', 'eater65c02');
    assert.equal(route.platform, 'eater65c02');
    for (const number of [42, 48]) {
        const name = language + number;
        const source = await readFile(join(output, name + '.' + extension), 'utf8');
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
}
process.stdout.write(JSON.stringify(report) + '\n');
