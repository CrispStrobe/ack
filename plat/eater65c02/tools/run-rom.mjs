#!/usr/bin/env node
// Run an ACK eater65c02 ROM on bw-board's composable 6502 machine.
//
// The ROM is the raw 32 KiB image a65lod produces. It is loaded at
// $8000 and started from the reset vector, like the G-Pascal board does.
// Console bytes arrive through the machine's own bit-banged VIA serial
// decoder (GPASCAL preset: PA1, 4800 8N1); the program signals the end by
// sending EOT (0x04), which our libsys __exit does.
//
// Usage: node run-rom.mjs <rom> [--bw-board <dir>] [--max-ms <n>] [--quiet] [--metrics | --reset-check]
//
// bw-board defaults to $BW_BOARD or ../../bw-board-master relative to the
// repository root.

import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { resolve, dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const repo = resolve(here, '../../..');

function parseArgs(argv) {
    const out = { rom: null, bwBoard: process.env.BW_BOARD || join(repo, '..', 'bw-board-master'), maxMs: 20000, quiet: false };
    for (let i = 0; i < argv.length; i++) {
        if (argv[i] === '--bw-board') out.bwBoard = resolve(argv[++i]);
        else if (argv[i] === '--max-ms') out.maxMs = Number(argv[++i]);
        else if (argv[i] === '--reset-check') out.resetCheck = true;
        else if (argv[i] === '--metrics') out.metrics = true;
        else if (argv[i] === '--quiet') out.quiet = true;
        else if (argv[i].startsWith('-')) throw new Error(`unknown option ${argv[i]}`);
        else out.rom = argv[i];
    }
    if (!out.rom) throw new Error('usage: run-rom.mjs <rom> [--bw-board <dir>] [--max-ms <n>] [--quiet] [--metrics | --reset-check]');
    if (!Number.isFinite(out.maxMs) || out.maxMs <= 0) throw new Error('invalid --max-ms');
    return out;
}

const opts = parseArgs(process.argv.slice(2));
const rom = readFileSync(opts.rom);
if (rom.length > 0x8000) throw new Error(`ROM is ${rom.length} bytes; the window is 32 KiB`);

if ((opts.metrics || opts.resetCheck) && rom.length !== 0x8000) throw new Error('expected a full 32 KiB ROM');

const { M6502Machine, GPASCAL } = await import(
    pathToFileURL(join(opts.bwBoard, 'src/m6502-machine.js'))
);

const bytes = [];
let done = false;
const m = new M6502Machine(GPASCAL, {
    onSerial(byte) {
        bytes.push(byte);
        if (byte === 0x04) done = true;
    },
});

m.loadRom(rom, 0x8000);
m.cpu.pc = m.mem[0xfffc] | (m.mem[0xfffd] << 8);

function measure() {
    // Count distinct RAM addresses even when startup writes zeros to BSS.
    const writes = new Set();
    const write = m.cpu.write;
    m.cpu.write = (address, value) => {
        if (address < 0x4000) writes.add(address);
        else if (address < 0x7ff0 || address >= 0x8000) {
            throw new Error(`unmapped write at $${address.toString(16)}`);
        }
        write(address, value);
    };
    const limit = opts.maxMs * GPASCAL.clockHz / 1000;
    const start = m.cycles;
    while (!done && m.cycles - start < limit) {
        if (!m.step()) break;
    }

    m.cpu.write = write;

    // libsys/head.s places HP at $69 and grows the heap monotonically.
    // The hardware stack grows down from $01ff. The EM stack starts at
    // $3ff0 and grows down into the space above the final heap break.
    const heapEnd = m.mem[0x69] | (m.mem[0x6a] << 8);
    let hardwareLow = 0x200;
    let softwareLow = 0x3ff0;
    for (const address of writes) {
        if (address >= 0x100 && address < hardwareLow) hardwareLow = address;
        if (address >= heapEnd && address < softwareLow) softwareLow = address;
    }
    return {
        eot: done, cycles: m.cycles - start, ramBytes: writes.size, heapEnd,
        hardwareStackBytes: 0x200 - hardwareLow,
        softwareStackBytes: 0x3ff0 - softwareLow,
    };
}

if (opts.resetCheck) {
    // Exercise the same ROM twice without reloading RAM or the VIA.
    m.mem.fill(0xa5, 0, 0x4000);
    const runs = [];
    for (let i = 0; i < 2; i++) {
        bytes.length = 0;
        done = false;
        m.reset();
        const result = measure();
        result.serialHex = Buffer.from(bytes).toString('hex');
        result.ramSha256 = createHash('sha256').update(m.mem.subarray(0, 0x4000)).digest('hex');
        runs.push(result);
        if (!done) break;
    }
    process.stdout.write(JSON.stringify(runs) + '\n');
} else if (opts.metrics) {
    process.stderr.write(JSON.stringify(measure()) + '\n');
} else {
    for (let t = 0; !done && t < opts.maxMs; t += 5) m.advanceToMs(Math.min(t + 5, opts.maxMs));
}

if (!opts.resetCheck) {
    const payload = Buffer.from(bytes.filter(b => b !== 0x04));
    process.stdout.write(opts.metrics ? payload : payload.toString('latin1'));
}

if (!opts.resetCheck && !opts.metrics && (!opts.quiet || !done)) {
    const cycles = m.cycles;
    process.stderr.write(
        `rom ${rom.length} bytes, reset $${(m.mem[0xfffc] | (m.mem[0xfffd] << 8)).toString(16)}, ` +
        `${cycles} cycles, ${(cycles / GPASCAL.clockHz * 1000).toFixed(1)} ms, ` +
        `${bytes.length} serial bytes${done ? '' : ' (no EOT: timed out)'}\n`
    );
}

process.exitCode = done ? 0 : 1;
