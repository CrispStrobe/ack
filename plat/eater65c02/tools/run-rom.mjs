#!/usr/bin/env node
// Run an ACK eater65c02 ROM on bw-board's composable 6502 machine.
//
// The ROM is the raw 32 KiB image a65lod produces. It is loaded at
// $8000 and started from the reset vector, like the G-Pascal board does.
// Console bytes arrive through the machine's own bit-banged VIA serial
// decoder (GPASCAL preset: PA1, 4800 8N1); the program signals the end by
// sending EOT (0x04), which our libsys __exit does.
//
// Usage: node run-rom.mjs <rom> [--bw-board <dir>] [--max-ms <n>] [--quiet]
//
// bw-board defaults to $BW_BOARD or ../../bw-board-master relative to the
// repository root.

import { readFileSync } from 'node:fs';
import { resolve, dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const repo = resolve(here, '../../..');

function parseArgs(argv) {
    const out = { rom: null, bwBoard: process.env.BW_BOARD || join(repo, '..', 'bw-board-master'), maxMs: 20000, quiet: false };
    for (let i = 0; i < argv.length; i++) {
        if (argv[i] === '--bw-board') out.bwBoard = resolve(argv[++i]);
        else if (argv[i] === '--max-ms') out.maxMs = Number(argv[++i]);
        else if (argv[i] === '--quiet') out.quiet = true;
        else if (argv[i].startsWith('-')) throw new Error(`unknown option ${argv[i]}`);
        else out.rom = argv[i];
    }
    if (!out.rom) throw new Error('usage: run-rom.mjs <rom> [--bw-board <dir>] [--max-ms <n>] [--quiet]');
    return out;
}

const opts = parseArgs(process.argv.slice(2));
const rom = readFileSync(opts.rom);
if (rom.length > 0x8000) throw new Error(`ROM is ${rom.length} bytes; the window is 32 KiB`);

const { M6502Machine, GPASCAL } = await import(
    new URL(`file://${join(opts.bwBoard, 'src/m6502-machine.js')}`)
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

let t = 0;
const step = 5; // ms of machine time per poll
while (!done && t < opts.maxMs) {
    t += step;
    m.advanceToMs(t);
}

const text = Buffer.from(bytes.filter((b) => b !== 0x04)).toString('latin1');
process.stdout.write(text);

if (!opts.quiet || !done) {
    const cycles = m.cycles;
    process.stderr.write(
        `rom ${rom.length} bytes, reset $${(m.mem[0xfffc] | (m.mem[0xfffd] << 8)).toString(16)}, ` +
        `${cycles} cycles, ${(cycles / GPASCAL.clockHz * 1000).toFixed(1)} ms, ` +
        `${bytes.length} serial bytes${done ? '' : ' (no EOT: timed out)'}\n`
    );
}

process.exit(done ? 0 : 1);
