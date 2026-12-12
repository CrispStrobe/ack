import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import path from 'node:path';

const [image, avr8jsTree, expected, endBssHex] = process.argv.slice(2);
assert.ok(image && avr8jsTree, 'Usage: node replay-startup.mjs IMAGE.hex AVR8JS_INSTALLATION [UART_LINE END_BSS_HEX]');
const {CPU, avrInstruction, AVRUSART, usart0Config, AVRIOPort, portBConfig, AVRTimer, timer1Config} =
    createRequire(path.resolve(avr8jsTree, 'package.json'))('avr8js');
const flash = new Uint16Array(0x4000);
let flashBytes = 0;
for (const line of readFileSync(image, 'utf8').trim().split(/\r?\n/)) {
    const record = Buffer.from(line.slice(1), 'hex');
    assert.equal(record.reduce((sum, byte) => sum + byte, 0) & 255, 0);
    if (record[3] === 4) assert.equal(record.readUInt16BE(4), 0);
    if (record[3] !== 0) continue;
    const start = record.readUInt16BE(1);
    flashBytes = Math.max(flashBytes, start + record[0]);
    assert.ok(start + record[0] <= flash.byteLength);
    for (let cursor = 0; cursor < record[0]; cursor++) {
        const address = start + cursor;
        flash[address >> 1] |= record[cursor + 4] << ((address & 1) * 8);
    }
}
const cpu = new CPU(flash);
const port = new AVRIOPort(cpu, portBConfig);
new AVRTimer(cpu, timer1Config);
const edges = [];
port.addListener((value, previous) => {
    if ((value ^ previous) & 2) edges.push(cpu.cycles);
});
const uart = new AVRUSART(cpu, usart0Config, 16_000_000);
cpu.SP = 0x0200;
cpu.data[1] = 0x7f;
cpu.data[0x0100] = 0xff;
cpu.data[0x0101] = 0xff;
let output = '';
uart.onByteTransmit = byte => { output += String.fromCharCode(byte); };
let lowestSP;
const expectedOutput = expected === undefined ? 'A' : `${expected}\n`;
for (let instruction = 0; instruction < 500_000 && !output.endsWith(expectedOutput.at(-1)); instruction++) {
    avrInstruction(cpu);
    cpu.tick();
    if (cpu.SP === 0x08ff || lowestSP !== undefined) lowestSP = Math.min(lowestSP ?? cpu.SP, cpu.SP);
}

assert.equal(output, expectedOutput);
assert.equal(cpu.data[1], 0);
if (expected !== undefined) {
    const endBss = Number.parseInt(endBssHex, 16);
    assert.ok(endBss >= 0x100 && lowestSP >= endBss);
    console.log(`ATmega328P: UART ${JSON.stringify(output)}, ${flashBytes} bytes flash, ` +
        `${endBss - 0x100} bytes static SRAM, ${0x08ff - lowestSP} bytes peak stack`);
    process.exit(0);
}
assert.deepEqual([...cpu.data.subarray(0x0100, 0x0102)], [0x41, 0]);
assert.ok(cpu.SP >= 0x08f8 && cpu.SP <= 0x08ff);
assert.equal(edges.length, 2);
const pulse = edges[1] - edges[0];
assert.ok(Math.abs(pulse - 160_000) < 128, `D9 pulse lasted ${pulse} CPU cycles`);
console.log(`ATmega328P: startup, UART0 and D9 pulse (${(pulse / 16_000).toFixed(4)} ms) passed`);
