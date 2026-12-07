// Run an Intel HEX image of AVR code on the ATmega328P core model in avr8js.
//
// This is the execution oracle for the mach/avr mcg skeleton (TASK-AVR.md M2):
// GNU avr-as assembles what ACK's mcg emits, and this runner executes it.
//
// Conventions of mach/avr/tests/stub.s:
//   - the stub calls main, stores r24:r25 (the avr-gcc return pair) at SRAM
//     0x0100/0x0101, then spins on `rjmp .-2`;
//   - the runner stops on the self-jump and prints the word at 0x0100;
//   - bytes written to UDR0 (0xC6) while USART0 transmitter enable (UCSR0B
//     bit 3) is set are printed as the UART stream.
//
// avr8js is not vendored: install it under .obj/avrjs with
//   npm install avr8js@0.21.1 --prefix .obj/avrjs
// Usage: AVR8JS_DIR=.obj/avrjs node avr-run.mjs <image.hex> [max-instructions]

import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';

const avr8jsDir = process.env.AVR8JS_DIR;
if (!avr8jsDir) {
  console.error('set AVR8JS_DIR to the directory containing node_modules/avr8js');
  process.exit(2);
}
const { CPU, avrInstruction } = createRequire(`${avr8jsDir}/`)('avr8js');

const SELF_JUMP = 0xcfff; // rjmp .-2 (encoded ff cf, little-endian)

function parseIntelHex(text) {
  const mem = new Uint8Array(0x10000);
  let size = 0;
  for (const rawLine of text.split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line.startsWith(':')) continue;
    const bytes = Buffer.from(line.slice(1), 'hex');
    const count = bytes[0];
    const addr = (bytes[1] << 8) | bytes[2];
    const type = bytes[3];
    if (type !== 0x00) continue; // only data records; AVR ELF data is at 0x800000+
    for (let i = 0; i < count; i++) mem[addr + i] = bytes[4 + i];
    size = Math.max(size, addr + count);
  }
  return { mem, size };
}

const file = process.argv[2];
const maxInstructions = Number(process.argv[3] ?? 1000000);
if (!file) {
  console.error('usage: node avr-run.mjs <image.hex> [max-instructions]');
  process.exit(2);
}

const { mem, size } = parseIntelHex(readFileSync(file, 'utf8'));

// avr8js executes 16-bit program words (cpu.progMem[pc] is an instruction).
const words = Math.ceil(size / 2);
const progMem = new Uint16Array(words);
for (let i = 0; i < size; i++) progMem[i >> 1] |= mem[i] << ((i & 1) * 8);

const cpu = new CPU(progMem);
// ATmega328P: SRAM ends at 0x8FF. avr8js's default SP is the top of its own
// (larger) array, so set it to the real part's RAMEND.
cpu.SP = 0x8ff;

let executed = 0;
let stopped = false;
let uart = '';
let lastUdr = 0;

for (; executed < maxInstructions; executed++) {
  const pc = cpu.pc;
  const opcode = cpu.progMem[pc];
  avrInstruction(cpu);

  const udr = cpu.data[0xc6];
  if (udr !== lastUdr) {
    lastUdr = udr;
    if (cpu.data[0xc1] & 0x08) uart += String.fromCharCode(udr); // TXEN0
  }

  if (opcode === SELF_JUMP && cpu.pc === pc) {
    executed++;
    stopped = true;
    break;
  }
}

if (uart) process.stdout.write(`uart=${JSON.stringify(uart)}\n`);
if (!stopped) {
  console.error(`no exit: still running after ${maxInstructions} instructions`);
  process.exit(1);
}
const value = cpu.data[0x100] | (cpu.data[0x101] << 8);
console.log(`instructions=${executed} exit=${value}`);
