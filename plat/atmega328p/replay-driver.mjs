import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import path from 'node:path';

// Focused replay for the experimental ATmega328P ACK driver artifact.
// It checks the Intel HEX length, per-record checksums and final EOF record,
// stops only at the intended boot terminal PC, reads main's r24:r25 return
// word directly (boot never writes SRAM), lets the last UART byte settle and
// compares the exact UART output.
const [image, avr8jsTree, terminalArg, expectedLine = 'AVR', expectedExit = '42'] =
    process.argv.slice(2);
assert.ok(image && avr8jsTree && terminalArg,
    'Usage: node replay-driver.mjs IMAGE.hex AVR8JS_INSTALLATION TERMINAL_BYTE_ADDR [UART_LINE EXIT_CODE]');
const terminalByte = Number.parseInt(terminalArg, 0);
assert.ok(Number.isInteger(terminalByte) && terminalByte >= 0 && (terminalByte & 1) === 0,
    `terminal address must be an even byte address: ${terminalArg}`);
const terminalPC = terminalByte >> 1;
const {CPU, avrInstruction, AVRUSART, usart0Config} =
    createRequire(path.resolve(avr8jsTree, 'package.json'))('avr8js');

const FLASH_BYTES = 0x8000; // ATmega328P: 32 KiB flash
const flash = new Uint16Array(FLASH_BYTES / 2);
let flashBytes = 0;
let dataChecksum = 0;
let seenEof = false;
let dataRecords = 0;
const lines = readFileSync(image, 'utf8').trim().split(/\r?\n/);
assert.ok(lines.length > 0, 'empty Intel HEX file');
for (let lineNo = 0; lineNo < lines.length; lineNo++) {
    assert.ok(!seenEof, `record after EOF at line ${lineNo + 1}`);
    const line = lines[lineNo];
    assert.ok(line.startsWith(':'), `not an Intel HEX record: ${line}`);
    const record = Buffer.from(line.slice(1), 'hex');
    assert.ok(record.length >= 5, 'short HEX record');
    assert.equal(record[0] + 5, record.length, 'record length');
    assert.equal(record.reduce((sum, byte) => sum + byte, 0) & 255, 0,
        `HEX checksum at line ${lineNo + 1}`);
    const count = record[0];
    const address = record.readUInt16BE(1);
    const type = record[3];
    if (type === 0) {
        assert.ok(address + count <= FLASH_BYTES, 'flash bound');
        assert.equal(address, flashBytes, 'HEX records must be contiguous from 0');
        for (let cursor = 0; cursor < count; cursor++) {
            const byte = record[4 + cursor];
            const at = address + cursor;
            flash[at >> 1] |= byte << ((at & 1) * 8);
            dataChecksum = (dataChecksum + byte) >>> 0;
        }
        flashBytes += count;
        dataRecords++;
    } else if (type === 1) {
        assert.equal(count, 0, 'EOF record length');
        assert.equal(address, 0, 'EOF record address');
        assert.equal(record.length, 5, 'EOF record shape');
        assert.equal(lineNo, lines.length - 1, 'final EOF record');
        seenEof = true;
    } else if (type === 4) {
        assert.equal(count, 2, 'extended linear address length');
        assert.equal(address, 0, 'extended linear address record address');
        assert.equal(record.readUInt16BE(4), 0, 'extended address must be zero');
    } else {
        assert.fail(`unsupported Intel HEX record type ${type}`);
    }
}
assert.ok(seenEof, 'missing final EOF record');
assert.ok(dataRecords > 0 && flashBytes > 0, 'no data records');
assert.ok(terminalByte < flashBytes, 'terminal PC outside flash image');

const cpu = new CPU(flash);
const uart = new AVRUSART(cpu, usart0Config, 16_000_000);
const SELF_JUMP = 0xcfff; // rjmp .-2
cpu.SP = 0x0200;          // deliberately wrong until boot.s sets RAMEND
cpu.data[1] = 0x7f;       // boot.s must clear the ABI zero register
let output = '';
uart.onByteTransmit = byte => { output += String.fromCharCode(byte); };
const expectedOutput = `${expectedLine}\n`;

let executed = 0;
let reachedTerminal = false;
let terminalInstructions = 0;
let lowestSP;
const BUDGET = 500_000;
for (; executed < BUDGET; executed++) {
    const pc = cpu.pc;
    const opcode = cpu.progMem[pc];
    avrInstruction(cpu);
    cpu.tick();
    if (cpu.SP === 0x08ff || lowestSP !== undefined)
        lowestSP = Math.min(lowestSP ?? cpu.SP, cpu.SP);
    if (!reachedTerminal && pc === terminalPC && cpu.pc === terminalPC && opcode === SELF_JUMP) {
        reachedTerminal = true;
        terminalInstructions = executed + 1;
    }
    if (reachedTerminal && output.length >= expectedOutput.length)
        break;
}

assert.ok(reachedTerminal, `did not reach terminal PC 0x${terminalByte.toString(16)} within ${BUDGET} instructions`);
assert.equal(output, expectedOutput, 'UART output mismatch');
assert.equal(cpu.data[1], 0, 'r1 must stay zero');
const exitCode = cpu.data[24] | (cpu.data[25] << 8);
assert.equal(exitCode, Number(expectedExit), 'main return word mismatch');
console.log(`ATmega328P driver probe: UART ${JSON.stringify(output)}, exit ${exitCode}, ` +
    `${flashBytes} bytes flash, checksum 0x${dataChecksum.toString(16).padStart(8, '0')}, ` +
    `EOF ok, ${0x08ff - lowestSP} bytes peak stack, ` +
    `${terminalInstructions} instructions to terminal (${executed} run)`);
