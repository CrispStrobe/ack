#!/usr/bin/env node
// Run the same ACK image through QEMU and cw-board's LabWired debug target.

import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {mkdtempSync, readFileSync, rmSync} from 'node:fs';
import {createRequire} from 'node:module';
import {tmpdir} from 'node:os';
import {join, resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';

const BOARDS = [
    {platform: 'microbit1', qemu: 'microbit', chip: 'nrf51822', flash: 0},
    {platform: 'stm32f1', qemu: 'stm32vldiscovery', chip: 'stm32f103', flash: 0x08000000},
    {platform: 'stm32f4', qemu: 'netduinoplus2', chip: 'stm32f407', flash: 0x08000000},
];
const EXIT = 42;
const EXPECTED = 'int 42 hex beef\nsum 3 data 42 bss 0\n';
const SOURCE = fileURLToPath(new URL('./startup.c', import.meta.url));

function run(tool, args, expectedStatus, options = {}) {
    const result = spawnSync(tool, args, {encoding: 'utf8', timeout: 60_000, ...options});
    if (result.error) {
        throw new Error(`${tool}: ${result.error.message}`);
    }
    assert.equal(result.status, expectedStatus,
        `${tool} exit (signal ${result.signal}): ${result.stdout}${result.stderr}`);
    return (result.stdout + result.stderr).replace(/\r\n/g, '\n');
}

function chipFor(board, catalog) {
    const chip = catalog[board.chip];
    assert.ok(chip, `cw-board has no ${board.chip} profile`);
    if (board.chip !== 'nrf51822') return chip;

    // The catalog's S110 profile maps the first 96 KiB as a separate region.
    // ACK owns the reset vectors and needs the complete flash at address zero.
    const flash = /flash:\n  base: 0x00018000\n  size: "160KB"/;
    const hole = /  - name: "nordic_hole"\n    base: 0x00000000\n    size: "96KB"\n/;
    assert.match(chip.chipYaml, flash, 'unexpected nRF51822 flash layout');
    assert.match(chip.chipYaml, hole, 'unexpected nRF51822 reserved-region layout');
    const chipYaml = chip.chipYaml.replace(flash, 'flash:\n  base: 0x00000000\n  size: "256KB"')
        .replace(hole, '');
    return {...chip, chipYaml};
}

async function main() {
    if (process.argv.length > 3) {
        throw new Error('usage: node tests/cortex-m/run-labwired.mjs [staging-directory]');
    }
    const {BW_BOARD, LABWIRED_WASM, ACKMATRIX_STAGING} = process.env;
    if (!BW_BOARD || !LABWIRED_WASM) {
        console.log('SKIP set BW_BOARD and LABWIRED_WASM to enable the LabWired comparison');
        return 77;
    }
    const staging = resolve(process.argv[2] || ACKMATRIX_STAGING ||
        fileURLToPath(new URL('../../.obj/staging', import.meta.url)));
    const fromBoard = name => import(pathToFileURL(join(resolve(BW_BOARD), 'src', name)).href);
    const [{binToElf}, {LABWIRED_CATALOG}, {createDebugTarget}] = await Promise.all([
        fromBoard('bin-to-elf.js'), fromBoard('labwired-catalog.js'), fromBoard('debug-target-factory.js'),
    ]);
    const wasm = createRequire(import.meta.url)(join(resolve(LABWIRED_WASM), 'labwired_wasm.js'));
    assert.equal(typeof wasm.WasmSimulator?.prototype.firmware_exit_code, 'function',
        'LabWired artifact is missing the firmware_exit_code interface');
    const work = mkdtempSync(join(tmpdir(), 'ack-cortex-m-labwired-'));
    try {
        for (const board of BOARDS) {
            const image = join(work, `${board.platform}.bin`);
            run(join(staging, 'bin', 'ack'), [`-m${board.platform}`, '-o', image, SOURCE], 0,
                {cwd: work, env: {...process.env, ACKDIR: staging}});
            const qemuOutput = run('qemu-system-arm', ['-M', board.qemu, '-display', 'none',
                '-monitor', 'none', '-serial', 'none', '-semihosting-config', 'enable=on,target=native',
                '-kernel', image], EXIT);
            assert.equal(qemuOutput, EXPECTED, `${board.platform} QEMU output`);

            const chip = chipFor(board, LABWIRED_CATALOG);
            const firmware = binToElf(readFileSync(image), {loadAddress: board.flash});
            for (const jit of [false, true]) {
                const label = `${board.platform} (${jit ? 'JIT enabled' : 'interpreter'})`;
                const {adapter, target} = await createDebugTarget('labwired', {wasm, chip, firmware});
                try {
                    const sim = adapter.sim;
                    const chunks = [];
                    const stops = [];
                    sim.set_jit_enabled(jit);
                    assert.equal(sim.firmware_exit_code(), undefined, `${label}: exit before run`);
                    adapter.onTrace((channel, bytes) => {
                        if (channel === 'semihosting') chunks.push(Buffer.from(bytes));
                    });
                    target.onHalt(event => stops.push(event));
                    target.run();
                    assert.equal(target.runFor(20_000_000n), 'halted', `${label}: guest did not exit`);
                    assert.equal(stops.length, 1, `${label}: expected exactly one halt`);
                    assert.equal(stops[0].cause, 'exited', `${label}: halt cause`);
                    assert.equal(stops[0].exitCode, EXIT, `${label}: debugger exit status`);
                    assert.equal(sim.firmware_exit_code(), EXIT, `${label}: engine exit status`);
                    assert.equal(Buffer.concat(chunks).toString('utf8'), qemuOutput, `${label}: console output`);
                    const pc = sim.get_pc();
                    assert.equal(sim.step_batch(1000), 0, `${label}: batch advanced after exit`);
                    sim.step_single();
                    assert.equal(sim.get_pc(), pc, `${label}: single-step advanced after exit`);
                    target.reset();
                    assert.equal(adapter.sim.firmware_exit_code(), undefined, `${label}: exit survived reset`);
                    console.log(`PASS ${label}: QEMU output and status ${EXIT}; halt and reset`);
                } finally {
                    adapter.sim.free();
                }
            }
        }
    } finally {
        rmSync(work, {recursive: true, force: true});
    }
    return 0;
}

try {
    process.exitCode = await main();
} catch (error) {
    console.error(`FAIL ${error.message}`);
    process.exitCode = 1;
}
