// avr-run.mjs AVR8JS_DIR PROGRAM.hex: run a random program on avr8js and print
// the bytes it wrote to 0xBD, in hexadecimal, until it writes to 0xBA.
import fs from 'node:fs';
import {createRequire} from 'node:module';
import path from 'node:path';

const [directory, file] = process.argv.slice(2);
const {CPU, avrInstruction} = createRequire(path.resolve(directory, 'x.js'))('avr8js');
const flash = new Uint8Array(0x8000).fill(255);
let base = 0;
for (const line of fs.readFileSync(file, 'utf8').split(/\r?\n/)) {
    if (line[0] !== ':') continue;
    const record = Buffer.from(line.slice(1), 'hex');
    const address = base + record.readUInt16BE(1);
    if (record[3] === 2) base = record.readUInt16BE(4) * 16;
    if (record[3] !== 0) continue;
    if (address + record[0] > flash.length) {
        console.log('too large');
        process.exit(3);
    }
    flash.set(record.subarray(4, 4 + record[0]), address);
}
const cpu = new CPU(new Uint16Array(flash.buffer));
const output = [];
let done = false, lowest = 0xffff;
cpu.writeHooks[0xBD] = value => { output.push(value); return true; };
cpu.writeHooks[0xBA] = () => { done = true; return true; };
for (let n = 0; n < 40000000 && !done; n++) {
    avrInstruction(cpu);
    if (cpu.SP < lowest) lowest = cpu.SP;
}
// Statics end below 0x380 in these programs: a lower stack has overwritten some.
if (!done || lowest < 0x380) {
    console.log(done ? 'stack overflow' : 'timeout');
    process.exit(done ? 3 : 1);
}
for (let i = 0; i < output.length; i += 4)
    console.log(Buffer.from(output.slice(i, i + 4)).reverse().toString('hex'));
