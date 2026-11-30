#!/usr/bin/env node
// Run an i51 blink image against a simulated circuit (CrispStrobe/bw-board
// on CrispStrobe/emu8051-stc): VCC -> 1 kOhm -> LED -> P1.0. The pin sinks
// the LED current when it drives low, so the LED must alternate between
// lit and dark as blink.c toggles P1.0. Checks the electrical result, not
// just the port latch.
//
//   node i51-circuit.mjs --bw-board <checkout> --emu8051 <emu8051-stc>/build/emu8051.js
//                        --hex blink.ihx [--part stc12c5a60s2] [--ms 400]
//
// Build the image with a short delay so several toggles fit, e.g.
//   ack -mstc12 -O -DDELAY=1000 -o blink.ihx mach/i51/examples/blink.c
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const args = Object.fromEntries(process.argv.slice(2).reduce((acc, a, i, all) => {
  if (a.startsWith('--')) acc.push([a.slice(2), all[i + 1]]);
  return acc;
}, []));
for (const key of ['bw-board', 'emu8051', 'hex']) {
  if (!args[key]) { console.error(`missing --${key}`); process.exit(64); }
}
const part = args.part ?? 'stc12c5a60s2';
const totalMs = Number(args.ms ?? 400);

const bw = path.resolve(args['bw-board']);
const { BoardImpl } = await import(pathToFileURL(path.join(bw, 'src/board.js')));
const { createEmu8051Adapter } = await import(pathToFileURL(path.join(bw, 'src/emu8051-adapter.js')));
const require = createRequire(import.meta.url);
const createEmu8051 = require(path.resolve(args.emu8051));
const wasm = await createEmu8051();

const board = new BoardImpl(5.0);
board.setNetlist([
  { id: 'VCC', kind: 'vcc', params: {}, terminals: ['vcc'] },
  { id: 'GND', kind: 'gnd', params: {}, terminals: ['gnd'] },
  { id: 'R1', kind: 'resistor', params: { ohms: 1000 }, terminals: ['a', 'b'] },
  { id: 'LED1', kind: 'led', params: { vForward: 2.0 }, terminals: ['anode', 'cathode'] },
  { id: 'MCU', kind: 'mcu', params: {}, terminals: ['P1.0'] },
], [
  { id: 'net_vcc', terminals: [{ part: 'VCC', terminal: 'vcc' }, { part: 'R1', terminal: 'a' }] },
  { id: 'net_mid', terminals: [{ part: 'R1', terminal: 'b' }, { part: 'LED1', terminal: 'anode' }] },
  { id: 'net_pin', terminals: [{ part: 'LED1', terminal: 'cathode' }, { part: 'MCU', terminal: 'P1.0' }] },
  { id: 'net_gnd', terminals: [{ part: 'GND', terminal: 'gnd' }] },
]);
const adapter = createEmu8051Adapter(wasm, { fosc: 11059200, vcc: 5.0, ports: [1], part });
adapter.attachBoard(board);
adapter.loadHex(readFileSync(args.hex, 'utf8'));

// Sample the instantaneous LED brightness (normalised to 20 mA) every ms.
const samples = [];
for (let t = 1; t <= totalMs; t++) {
  adapter.runNs(1_000_000);
  samples.push(board.ledBrightnessNow('LED1'));
}
adapter.destroy?.();

const ON = 0.05, OFF = 0.01;
const states = samples.map((b) => (b > ON ? 1 : b < OFF ? 0 : -1));
let transitions = 0, last = null;
for (const s of states) {
  if (s < 0) continue;
  if (last !== null && s !== last) transitions++;
  last = s;
}
const lit = samples.filter((b) => b > ON);
const peak = Math.max(...samples);
console.log(`${part}: ${totalMs} ms, LED lit in ${lit.length} samples, ` +
  `${transitions} on/off transitions, peak brightness ${peak.toFixed(3)} ` +
  `(${(peak * 20).toFixed(2)} mA)`);
if (transitions < 4 || lit.length === 0 || lit.length === samples.length) {
  console.log('FAIL: the LED did not alternate between lit and dark');
  process.exit(1);
}
console.log('PASS: the LED blinks');
