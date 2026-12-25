#!/usr/bin/env node
// serial.mjs image.uf2 node_modules: run an image from its vector table on
// rp2040js and print what the start-up made of the serial port. A program that
// only looks at the characters does not see a wrong clock or a pin in reset.
import { readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { createRequire } from 'node:module';

const [image, modules] = process.argv.slice(2);
const { RP2040 } = createRequire(join(resolve(modules), 'serial.js'))('rp2040js');
const FLASH = 0x10000000;
const chip = new RP2040();
const uf2 = readFileSync(image);
for (let at = 0; at < uf2.length; at += 512) {
  const address = uf2.readUInt32LE(at + 12);
  const size = uf2.readUInt32LE(at + 16);
  if (address >= FLASH && address < FLASH + chip.flash.length)
    chip.flash.set(uf2.subarray(at + 32, at + 32 + size), address - FLASH);
}

// The simulator starts without resets, so note which ones are released.
let released = 0;
const write = chip.writeUint32.bind(chip);
chip.writeUint32 = (address, value) => {
  if (address >>> 0 === 0x4000f000) released |= value;
  write(address, value);
};
let done = false;
chip.uart[0].onByte = (byte) => { done ||= byte === 4; };
chip.core.VTOR = FLASH + 0x100;
chip.core.SP = chip.readUint32(FLASH + 0x100);
chip.core.PC = chip.readUint32(FLASH + 0x104) & ~1;
for (let n = 0; n < 5e6 && !done; n++) chip.core.executeInstruction();
console.log(JSON.stringify({ done, baud: chip.uart[0].baudRate, released: released >>> 0 }));
