// Worker for scripts/qualify-pascal-stc12.py. Inputs are independently linked SDK programs.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {join} from 'node:path';
import {json} from 'node:stream/consumers';
import {pathToFileURL} from 'node:url';

const [pkg, build] = process.argv.slice(2);
const {runs, budget} = await json(process.stdin);
const {createCompiler, getCompilerCapabilities} = await import(pathToFileURL(join(pkg, 'ack.mjs')));
const profile = (await getCompilerCapabilities()).targetDetails.stc12;
assert.ok(profile.languages.includes('pascal'));
assert.equal(profile.pascalCProviderVersion, undefined);
assert.equal(profile.runner, null);

async function loadRunner(directory) {
    const wasmBinary = await readFile(join(directory, 'emu8051.wasm'));
    const {default: init} = await import(pathToFileURL(join(directory, 'emu8051.js')));
    return init({wasmBinary});
}

await assert.rejects(loadRunner('missing-runner'), {code: 'ENOENT'});
const cpu = await loadRunner(build);
const loadHex = cpu.cwrap('emu_load_hex', 'number', ['string', 'number']);
const uart = [];
const callback = cpu.addFunction(byte => uart.push(byte), 'vii');

function replay(run, hex) {
    const symbols = run.memory.symbols;
    cpu._emu_init(1);
    cpu._emu_set_part(0);
    assert.equal(cpu._emu_get_flash_size(), 61440);
    assert.equal(cpu._emu_get_xram_size(), symbols['.isrtop']);
    uart.length = 0;
    cpu._emu_set_serial_callback(callback);
    assert.equal(loadHex(hex, hex.length), 0);
    let peak = 0;
    for (let cycles = 0; cycles < budget; cycles++) {
        const pc = cpu._emu_get_pc();
        // The native runner stops at SJMP $. Require the linked startup's actual exit loop.
        if (cpu._emu_get_code(pc) === 0x80 && cpu._emu_get_code(pc + 1) === 0xfe) {
            assert.equal(pc, symbols['.halt'], run.name);
            assert.equal(cycles, run.cycles, run.name);
            assert.equal(Buffer.from(uart).toString('hex'), run.uartHex, run.name);
            assert.equal(uart.at(-1), run.guestStatus);
            const used = peak + 1 - symbols.endibss;
            assert.ok(used > 0 && used < run.memory.hardwareStackBytes);
            run.memory.observedHardwareStackBytes = used;
            return;
        }
        peak = Math.max(peak, cpu._emu_get_sfr(0x81)); // 8051 SP
        cpu._emu_tick();
    }
    assert.fail(run.name + ' exhausted the Wasm emulator cycle budget');
}

const compiler = createCompiler({timeoutMs: 90000});
const base = {language: 'pascal', target: 'stc12', entrypoints: ['main.p'], output: 'program.ihx'};
try {
    // EM word and pointer sizes match EM22, but this target has no mixed C89 adapter.
    const mixed = {...base, optimize: 1,
        files: {'main.p': 'program p; begin end.', 'provider/crc16.c': 'int f(void) { return 0; }'},
        pascalProvider: {schemaVersion: 1, id: 'crisplib.crc16.c89', model: 'em22',
            sources: ['provider/crc16.c']}};
    await assert.rejects(async () => compiler.compile(mixed),
        error => error.code === 'INVALID_REQUEST' && /matching EM22 or EM44/.test(error.message));
    for (const run of runs) {
        const files = {};
        for (const name of ['main.p', 'crc16-type.p.inc', 'crc16.p.inc']) {
            files[name] = await readFile(join(run.name, name), 'utf8');
        }
        const result = await compiler.compile({...base, files, optimize: run.optimize,
            defines: {CRISP_PASCAL_ONLY: null}});
        const stages = result.stages.map(stage => stage.program);
        for (const name of ['em_pc', 'stc12/be', 'stc12/as']) {
            assert.ok(stages.includes('/ack/lib/ack/' + name));
        }
        assert.ok(stages.includes('/ack/bin/aslod') && !stages.includes('/ack/lib/ack/em_cemcom.ansi'));
        const link = result.stages.find(stage => stage.program.endsWith('/em_led'));
        assert.ok(link.args.includes('/ack/share/ack/stc12/pascal.o'));
        assert.ok(link.args.includes('/ack/share/ack/stc12/libpascal.a'));
        assert.ok(!link.args.includes('/ack/share/ack/stc12/c-ansi.o'));
        const image = Buffer.from(result.artifact);
        assert.deepEqual(image, await readFile(join(run.name, base.output)), run.name);
        replay(run, image.toString('ascii'));
    }
    console.log(JSON.stringify({runs, refusals: {mixedProvider: 'INVALID_REQUEST',
        missingWasmRunner: 'ENOENT', nativeOneCycleExit: 2}}));
} finally {
    compiler.dispose();
}
