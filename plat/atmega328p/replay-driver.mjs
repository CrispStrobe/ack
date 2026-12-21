import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import path from 'node:path';

// Focused replay for the experimental ATmega328P ACK driver artifact:
// run an Intel HEX image on avr8js, require the exact UART line and that the
// boot exit loop stored the expected return word at SRAM 0x100.
const [image, avr8jsTree, expectedLine = 'AVR', expectedExit = '0'] = process.argv.slice(2);
assert.ok(image && avr8jsTree, 'Usage: node replay-driver.mjs IMAGE.hex AVR8JS_INSTALLATION [UART_LINE EXIT_CODE]');
const {CPU, avrInstruction, AVRUSART, usart0Config} =
    createRequire(path.resolve(avr8jsTree, 'package.json'))('avr8js');

const flash = new Uint16Array(0x4000);
let flashBytes = 0;
for (const line of readFileSync(image, 'utf8').trim().split(/\r?\n/)) {
    assert.ok(line.startsWith(':'), `not an Intel HEX record: ${line}`);
    const record = Buffer.from(line.slice(1), 'hex');
    assert.equal(record.reduce((sum, byte) => sum + byte, 0) & 255, 0, 'HEX checksum');
    if (record[3] === 4) assert.equal(record.readUInt16BE(4), 0, 'extended address');
    if (record[3] !== 0) continue;
    const count = record[0];
    const start = record.readUInt16BE(1);
    assert.equal(start, flashBytes, 'HEX records must be contiguous from 0');
    flashBytes = Math.max(flashBytes, start + count);
    assert.ok(start + count <= flash.byteLength, 'image exceeds 32 KiB flash');
    for (let cursor = 0; cursor < count; cursor++) {
        const address = start + cursor;
        flash[address >> 1] |= record[cursor + 4] << ((address & 1) * 8);
    }
}

const cpu = new CPU(flash);
const uart = new AVRUSART(cpu, usart0Config, 16_000_000);
const SELF_JUMP = 0xcfff; // rjmp .-2: the boot exit loop
cpu.SP = 0x0200;          // deliberately wrong until boot.s sets RAMEND
cpu.data[1] = 0x7f;       // boot.s must clear the ABI zero register
cpu.data[0x0100] = 0xff;  // sentinel; boot.s stores main's return word here
cpu.data[0x0101] = 0xff;
let output = '';
uart.onByteTransmit = byte => { output += String.fromCharCode(byte); };

let executed = 0;
let stopped = false;
let lowestSP;
for (; executed < 500_000; executed++) {
    const pc = cpu.pc;
    const opcode = cpu.progMem[pc];
    avrInstruction(cpu);
    cpu.tick();
    if (cpu.SP === 0x08ff || lowestSP !== undefined) lowestSP = Math.min(lowestSP ?? cpu.SP, cpu.SP);
    if (opcode === SELF_JUMP && cpu.pc === pc) {
        executed++;
        stopped = true;
        break;
    }
}

assert.ok(stopped, `no exit after ${executed} instructions`);
assert.equal(output, `${expectedLine}\n`);
assert.equal(cpu.data[1], 0, 'r1 must stay zero');
const exitCode = cpu.data[0x0100] | (cpu.data[0x0101] << 8);
assert.equal(exitCode, Number(expectedExit));
console.log(`ATmega328P driver probe: UART ${JSON.stringify(output)}, exit ${exitCode}, ` +
    `${flashBytes} bytes flash, ${0x08ff - lowestSP} bytes peak stack, ${executed} instructions`);
