#!/usr/bin/env python3
"""Qualify VC4 runtime helpers against EM semantics using their linked bytes.

This bounded scalar instruction model is a focused regression oracle, not a
Raspberry Pi emulator or physical-device qualification. It rejects every
instruction outside its explicitly implemented subset. All helpers execute
from an ACK-linked image at a nonzero load address, testing PIC pointer use.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
MASK = 0xffffffff


def signed(value, bits=32):
    value &= (1 << bits) - 1
    return value - (1 << bits) if value & (1 << (bits - 1)) else value


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def read_image(path):
    data = path.read_bytes()
    magic, stamp, flags, nsect, nrelo, nname, nemit, nchar = struct.unpack_from('<6H2I', data)
    check(magic == 0x202 and not flags & 4 and nrelo == 0, 'unlinked ACK image')
    sections = [struct.unpack_from('<5I', data, 20 + i * 20) for i in range(nsect)]
    image = bytearray(max(base + size for base, size, _, _, _ in sections))
    for base, size, offset, length, alignment in sections:
        image[base:base + length] = data[offset:offset + length]
    symbols = {}
    start = 20 + nsect * 20 + nemit
    for i in range(nname):
        offset, kind, desc, value = struct.unpack_from('<IHHI', data, start + i * 12)
        if offset:
            name = data[offset:data.index(b'\0', offset)].decode()
            if kind & 0x7f >= 2:
                symbols[name] = value
    return image, symbols


class Machine:
    """Scalar VC4 subset, decoding the actual little-endian instruction words."""
    BASE = 0x10000
    STACK = 0x70000
    STOP = 0xfffffff0

    def __init__(self, image, symbols):
        self.memory = bytearray(0x80000)
        self.memory[self.BASE:self.BASE + len(image)] = image
        self.symbols = {name: self.BASE + value for name, value in symbols.items()}
        self.r = [0x81000000 + i for i in range(32)]
        self.r[15] = self.BASE
        self.r[25] = self.STACK
        self.r[26] = self.STOP
        self.compare = (0, 0)
        self.steps = 0
        self.exit_status = None

    def read(self, address, size=4):
        check(0 <= address <= len(self.memory) - size, f'read outside model: {address:#x}')
        return int.from_bytes(self.memory[address:address + size], 'little')

    def write(self, address, value, size=4):
        check(0 <= address <= len(self.memory) - size, f'write outside model: {address:#x}')
        self.memory[address:address + size] = (value & ((1 << (size * 8)) - 1)).to_bytes(size, 'little')

    def stack(self, words):
        for i, value in enumerate(words):
            self.write(self.r[25] + i * 4, value)

    def condition(self, cc, pair=None):
        a, b = self.compare if pair is None else pair
        a, b = a & MASK, b & MASK
        choices = {0: a == b, 1: a != b, 2: a < b, 3: a >= b,
                   8: a > b, 9: a <= b, 10: signed(a) >= signed(b),
                   11: signed(a) < signed(b), 12: signed(a) > signed(b),
                   13: signed(a) <= signed(b), 14: True, 15: False}
        check(cc in choices, f'unsupported condition {cc}')
        return choices[cc]

    def alu(self, op, dest, a, b):
        a, b = a & MASK, b & MASK
        if op == 10:
            self.compare = (a, b)
            return
        if op == 1:
            self.compare = ((a + b) & MASK, 0)
            return
        operations = {
            0: lambda: b, 2: lambda: a + b, 3: lambda: a & ~b,
            4: lambda: a * b, 5: lambda: a ^ b, 6: lambda: a - b,
            7: lambda: a & b, 8: lambda: ~b,
            9: lambda: (a >> (b & 31)) | (a << ((-b) & 31)),
            11: lambda: b - a,
            13: lambda: a | b, 16: lambda: a | (1 << (b & 31)),
            18: lambda: a & ~(1 << (b & 31)),
            19: lambda: a + (b << 1), 21: lambda: a + (b << 2),
            22: lambda: a + (b << 3), 23: lambda: a + (b << 4),
            24: lambda: signed(a, b), 25: lambda: -b,
            26: lambda: a >> (b & 31), 28: lambda: a << (b & 31),
            30: lambda: signed(a) >> (b & 31),
        }
        check(op in operations, f'unsupported ALU {op}')
        self.r[dest] = operations[op]() & MASK

    def memory_op(self, op, dest, address):
        size = (4, 4, 2, 2, 1, 1, 2, 2)[op]
        if op & 1:
            self.write(address, self.r[dest], size)
        else:
            value = self.read(address, size)
            self.r[dest] = signed(value, 16) & MASK if op == 6 else value
        return size

    def run(self, symbol, limit=20000):
        self.r[31] = self.symbols[symbol]
        while self.r[31] != self.STOP:
            if self.r[31] == self.symbols['__exit']:
                self.exit_status = self.r[0]
                return
            check(self.steps < limit, 'instruction budget exceeded')
            self.steps += 1
            pc = self.r[31]
            h = self.read(pc, 2)
            h2 = self.read(pc + 2, 2)
            nextpc = pc + 2
            if h & 0xffc0 == 0x0040:
                if h & 0x20:
                    self.r[26] = nextpc
                nextpc = self.r[h & 31]
            elif h & 0xfe00 == 0x0200:
                push, extra = bool(h & 0x80), bool(h & 0x100)
                base, count = (0, 6, 16, 24)[h >> 5 & 3], (h & 15) + 1
                registers = [] if base == 24 and count == 16 else list(range(base, base + count))
                if extra:
                    registers.append(26 if push else 31)
                if push:
                    self.r[25] -= len(registers) * 4
                    for i, reg in enumerate(registers):
                        self.write(self.r[25] + i * 4, self.r[reg])
                else:
                    for i, reg in enumerate(registers):
                        value = self.read(self.r[25] + i * 4)
                        if reg == 31:
                            nextpc = value
                        else:
                            self.r[reg] = value
                    self.r[25] += len(registers) * 4
            elif h & 0xfc00 == 0x0400:
                self.memory_op(h >> 9 & 1, h & 15, self.r[25] + signed(h >> 4 & 31, 5) * 4)
            elif h & 0xf800 == 0x0800:
                self.memory_op(h >> 8 & 7, h & 15, self.r[h >> 4 & 15])
            elif h & 0xf000 == 0x1000 and not h & 0x0800:
                self.r[h & 31] = self.r[25] + signed(h >> 5 & 63, 6) * 4
            elif h & 0xf800 == 0x1800:
                if self.condition(h >> 7 & 15):
                    nextpc = pc + signed(h & 127, 7) * 2
            elif h & 0xe000 == 0x2000:
                self.memory_op(h >> 12 & 1, h & 15, self.r[h >> 4 & 15] + (h >> 8 & 15) * 4)
            elif h & 0xe000 == 0x4000:
                self.alu(h >> 8 & 31, h & 15, self.r[h & 15], self.r[h >> 4 & 15])
            elif h & 0xe000 == 0x6000:
                self.alu(h >> 8 & 30, h & 15, self.r[h & 15], h >> 4 & 31)
            elif h & 0xf000 == 0x8000:
                form, dest = h2 >> 14, h & 15
                increment = signed(h >> 4 & 15, 4) if form & 1 else self.r[h >> 4 & 15]
                self.r[dest] = (self.r[dest] + increment) & MASK
                rhs = signed(h2 >> 8 & 63, 6) if form & 2 else self.r[h2 >> 10 & 15]
                bits = 8 if form & 2 else 10
                nextpc = pc + 4
                if self.condition(h >> 8 & 15, (self.r[dest], rhs)):
                    nextpc = pc + signed(h2 & ((1 << bits) - 1), bits) * 2
            elif h & 0xf000 == 0x9000:
                offset = (h & 127) << 16 | h2
                nextpc = pc + 4
                if h & 0x80:
                    offset |= (h >> 8 & 15) << 23
                    self.r[26] = nextpc
                    nextpc = pc + signed(offset, 27) * 2
                elif self.condition(h >> 8 & 15):
                    nextpc = pc + signed(offset, 23) * 2
            elif h & 0xfc00 == 0xa800:
                base = (24, 25, 31, 0)[h >> 8 & 3]
                displacement = signed(h2, 16)
                if base == 31:
                    displacement *= (4, 4, 2, 2, 1, 1, 2, 2)[h >> 5 & 7]
                self.memory_op(h >> 5 & 7, h & 31, self.r[base] + displacement)
                nextpc = pc + 4
            elif h & 0xfe00 == 0xa200:
                displacement = signed((h >> 8 & 1) << 11 | h2 & 0x7ff, 12)
                self.memory_op(h >> 5 & 7, h & 31, self.r[h2 >> 11] + displacement)
                nextpc = pc + 4
            elif h & 0xff00 == 0xa000:
                if self.condition(h2 >> 7 & 15):
                    offset = h2 & 31 if h2 & 64 else self.r[h2 & 31]
                    self.memory_op(h >> 5 & 7, h & 31, self.r[h2 >> 11] + offset)
                nextpc = pc + 4
            elif h & 0xff00 == 0xa500:
                if self.condition(h2 >> 7 & 15):
                    base = h2 >> 11
                    self.r[base] += self.memory_op(h >> 5 & 7, h & 31, self.r[base])
                nextpc = pc + 4
            elif h & 0xfc00 == 0xc000:
                if self.condition(h2 >> 7 & 15):
                    value = h2 & 31 if h2 & 64 else self.r[h2 & 31]
                    self.alu(h >> 5 & 31, h & 31, self.r[h2 >> 11], value)
                nextpc = pc + 4
            elif h & 0xffe0 == 0xe500:
                self.r[h & 31] = (pc + signed(self.read(pc + 2))) & MASK
                nextpc = pc + 6
            elif h & 0xfe00 == 0xe600:
                operand = self.read(pc + 2)
                self.memory_op(h >> 5 & 7, h & 31, self.r[operand >> 27] + signed(operand, 27))
                nextpc = pc + 6
            elif h & 0xfc00 in (0xe800, 0xec00):
                if h & 0xfc00 == 0xec00:
                    self.alu(2, h & 31, self.r[h >> 5 & 31], self.read(pc + 2))
                else:
                    self.alu(h >> 5 & 31, h & 31, self.r[h & 31], self.read(pc + 2))
                nextpc = pc + 6
            else:
                raise AssertionError(f'unsupported instruction {h:04x} at {pc:08x}')
            if self.r[31] != pc:
                nextpc = self.r[31]
            self.r[31] = nextpc


def execute(command):
    result = subprocess.run([str(x) for x in command], cwd=ROOT, capture_output=True, text=True, timeout=60)
    check(result.returncode == 0, ' '.join(map(str, command)) + '\n' + result.stdout + result.stderr)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, default=Path('.obj/staging'))
    parser.add_argument('--output', type=Path, default=Path('.obj/vc4-runtime'))
    parser.add_argument('--baseline-staging', type=Path,
                        help='optionally preserve the eight pre-repair link failures')
    args = parser.parse_args()
    staging, out = args.staging.resolve(), args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    ack = staging / 'bin/ack'
    harness = out / 'harness.s'
    harness.write_text('''.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text
.define __exit, test_handler
__exit: b lr
test_handler:
    push fp, lr
    mov fp, sp
    ld r0, 8(fp)
    st r0, observed_trap
    ld r0, .trppc
    st r0, observed_handler
    mov sp, fp
    pop fp, pc
.sect .data
.define .ignmask, .trppc, observed_trap, observed_handler
.ignmask: .data4 0
.trppc: .data4 0
observed_trap: .data4 -1
observed_handler: .data4 -1
''')
    execute([ack, '-mrpi', '-c', '-o', out / 'harness.o', harness])
    helpers = ['.trap', '.set', '.inn', '.and', '.ior', '.xor', '.com', '.cms',
               '.aar4stack', '.lar4stack', '.sar4stack', '.los', '.sts', '.bls',
               '.dus', '.dup', '.exg', '.zer', '.rck4']
    command = [staging / 'lib/ack/em_led', '-a0:2', '-a1:4', '-a2:4', '-a3:4']
    for name in helpers:
        command.extend(['-u', name])
    execute(command + ['-o', out / 'helpers.out', out / 'harness.o', staging / 'share/ack/rpi/libem.a'])
    image, symbols = read_image(out / 'helpers.out')
    checks = []

    def passed(name, m):
        checks.append({'name': name, 'instructions': m.steps})

    for size in (4, 8, 12, 32):
        for bit in (0, 7, 8, size * 8 - 1):
            m = Machine(image, symbols)
            m.stack([size, bit])
            m.run('.set')
            expected = (1 << bit).to_bytes(size, 'little')
            check(m.r[25] == m.STACK + 8 - size, 'SET stack effect')
            check(m.memory[m.r[25]:m.r[25] + size] == expected, 'SET result')
            passed(f'set-{size}-{bit}', m)
        for bit in (0, 3, 7, 8, size * 8 - 1, size * 8, -1):
            m = Machine(image, symbols)
            m.stack([size, bit])
            data = bytes((0xa5 ^ i) for i in range(size))
            m.memory[m.STACK + 8:m.STACK + 8 + size] = data
            m.run('.inn')
            expected = 0 if not 0 <= bit < size * 8 else (data[bit // 8] >> (bit % 8)) & 1
            check(m.r[25] == m.STACK + size + 4, 'INN stack effect')
            check(m.read(m.r[25]) == expected, 'INN boolean')
            passed(f'inn-{size}-{bit}', m)
        a = bytes((0x96 ^ i) for i in range(size))
        b = bytes((0x53 + i) for i in range(size))
        for helper, operation in [('.and', lambda x, y: x & y), ('.ior', lambda x, y: x | y),
                                  ('.xor', lambda x, y: x ^ y)]:
            m = Machine(image, symbols)
            m.stack([size])
            m.memory[m.STACK + 4:m.STACK + 4 + size * 2] = b + a
            m.run(helper)
            check(m.r[25] == m.STACK + size + 4, helper + ' stack effect')
            check(m.memory[m.r[25]:m.r[25] + size] == bytes(map(operation, a, b)), helper + ' result')
            passed(helper[1:] + '-' + str(size), m)
        for rhs in (a, b):
            m = Machine(image, symbols)
            m.stack([size])
            m.memory[m.STACK + 4:m.STACK + 4 + size * 2] = rhs + a
            m.run('.cms')
            check(m.r[25] == m.STACK + size * 2, 'CMS stack effect')
            check((m.read(m.r[25]) == 0) == (a == rhs), 'CMS equality')
            passed(f'cms-{size}-{a == rhs}', m)
        m = Machine(image, symbols)
        m.stack([size])
        m.memory[m.STACK + 4:m.STACK + 4 + size] = a
        m.run('.com')
        check(m.r[25] == m.STACK + 4, 'COM stack effect')
        check(m.memory[m.r[25]:m.r[25] + size] == bytes(x ^ 255 for x in a), 'COM result')
        passed('com-' + str(size), m)

        for helper in ('.dus', '.dup', '.exg', '.zer'):
            m = Machine(image, symbols)
            m.stack([size])
            m.memory[m.STACK + 4:m.STACK + 4 + size * 2] = a + b
            m.run(helper)
            if helper in ('.dus', '.dup'):
                check(m.r[25] == m.STACK + 4 - size, 'DUS stack effect')
                expected = a + a
            elif helper == '.exg':
                check(m.r[25] == m.STACK + 4, 'EXG stack effect')
                expected = b + a
            else:
                check(m.r[25] == m.STACK + 4 - size, 'ZER stack effect')
                expected = bytes(size)
            check(m.memory[m.r[25]:m.r[25] + len(expected)] == expected, helper + ' bytes')
            passed(helper[1:] + '-' + str(size), m)

    # PR #77's entry point must share the restored helper's empty-block
    # behavior as well as handling Pascal's larger sets without stack damage.
    for size in (0, 64, 256):
        for helper in ('.dus', '.dup'):
            m = Machine(image, symbols)
            data = bytes((i * 13 + 19) & 255 for i in range(size))
            m.stack([size])
            m.memory[m.STACK + 4:m.STACK + 4 + size] = data
            m.run(helper)
            check(m.r[25] == m.STACK + 4 - size, helper + ' empty/large stack effect')
            check(m.memory[m.r[25]:m.r[25] + size * 2] == data * 2,
                  helper + ' empty/large copied bytes')
            passed(helper[1:] + '-boundary-' + str(size), m)

    for size in (1, 2, 4, 8, 12, 20):
        for index in (-3, 0, 4):
            for helper in ('.aar4stack', '.lar4stack', '.sar4stack'):
                m = Machine(image, symbols)
                descriptor, array = 0x2000, 0x3000
                for i, word in enumerate((-3, 7, size)):
                    m.write(m.BASE + descriptor + i * 4, word)
                element = array + (index + 3) * size
                expected = bytes((13 * i + 37) & 255 for i in range(size))
                m.stack([descriptor, index, array])
                m.memory[m.BASE + element:m.BASE + element + size] = (
                    bytes([0xcc]) * size if helper == '.sar4stack' else expected)
                m.memory[m.STACK + 12:m.STACK + 12 + size] = expected
                m.run(helper)
                padded = (size + 3) & ~3
                if helper == '.aar4stack':
                    check(m.r[0] == element and m.r[25] == m.STACK + 12, 'AAR address/stack')
                elif helper == '.lar4stack':
                    check(m.r[25] == m.STACK + 12 - padded, 'LAR stack effect')
                    check(m.memory[m.r[25]:m.r[25] + padded] == expected + bytes(padded - size), 'LAR bytes')
                else:
                    check(m.r[25] == m.STACK + 12 + padded, 'SAR stack effect')
                    check(m.memory[m.BASE + element:m.BASE + element + size] == expected, 'SAR bytes')
                passed(f'{helper[1:]}-{size}-{index}', m)
        for helper in ('.los', '.sts'):
            m = Machine(image, symbols)
            address, expected = 0x4000, bytes(range(1, size + 1))
            m.stack([size, address])
            m.memory[m.BASE + address:m.BASE + address + size] = (
                bytes([0xcc]) * size if helper == '.sts' else expected)
            m.memory[m.STACK + 8:m.STACK + 8 + size] = expected
            m.run(helper)
            padded = (size + 3) & ~3
            if helper == '.los':
                check(m.r[25] == m.STACK + 8 - padded, 'LOS stack effect')
                check(m.memory[m.r[25]:m.r[25] + padded] == expected + bytes(padded - size), 'LOS bytes')
            else:
                check(m.r[25] == m.STACK + 8 + padded, 'STS stack effect')
                check(m.memory[m.BASE + address:m.BASE + address + size] == expected, 'STS bytes')
            passed(f'{helper[1:]}-{size}', m)

    for source, dest, size in [(0x4000, 0x5000, 19), (0x4000, 0x4003, 19),
                               (0x4003, 0x4000, 19), (0x4000, 0x4000, 19), (0x4000, 0x5000, 0)]:
        m = Machine(image, symbols)
        data = bytes(range(64))
        m.memory[m.BASE + 0x4000:m.BASE + 0x4040] = data
        expected = bytes(m.memory[m.BASE + source:m.BASE + source + size])
        m.stack([size, dest, source])
        m.run('.bls')
        check(m.r[25] == m.STACK + 12, 'BLS stack effect')
        check(m.memory[m.BASE + dest:m.BASE + dest + size] == expected, 'BLS overlap')
        passed(f'bls-{source:x}-{dest:x}-{size}', m)

    for trap in (0, 2, 15, 16, 73, 252):
        for handler in (False, True):
            for masked in (False, True):
                m = Machine(image, symbols)
                m.stack([trap])
                m.write(m.symbols['.ignmask'], 0xffff if masked else 0)
                m.write(m.symbols['.trppc'], symbols['test_handler'] if handler else 0)
                registers = list(m.r[:15])
                m.run('.trap')
                ignored = masked and trap < 16
                if ignored or handler:
                    check(m.exit_status is None and m.r[25] == m.STACK + 4, 'TRP return stack')
                    check(m.r[:15] == registers, 'TRP preserved registers')
                    expected = -1 & MASK if ignored else trap
                    check(m.read(m.symbols['observed_trap']) == expected, 'TRP dispatch/mask')
                    if not ignored:
                        check(m.read(m.symbols['observed_handler']) == 0, 'TRP must reset handler')
                else:
                    check(m.exit_status == trap, 'unhandled TRP exit status')
                passed(f'trap-{trap}-{handler}-{masked}', m)

    for helper, trap in (('.set', 2), ('.aar4stack', 0)):
        for index in (-1, 32):
            m = Machine(image, symbols)
            m.write(m.symbols['.trppc'], symbols['test_handler'])
            if helper == '.set':
                m.stack([4, index])
            else:
                for i, value in enumerate((0, 5, 4)):
                    m.write(m.BASE + 0x2000 + 4 * i, value)
                m.stack([0x2000, index, 0x3000])
            m.run(helper)
            check(m.read(m.symbols['observed_trap']) == trap, 'bounds trap dispatch')
            passed(f'bounds-{helper}-{index}', m)

    for lower, upper in ((-100, 100), (-100, -10), (-2147483648, 2147483647)):
        for value in (lower - 1, lower, upper, upper + 1):
            if not -2147483648 <= value <= 2147483647:
                continue
            for masked in (False, True):
                m = Machine(image, symbols)
                m.stack([0x2000, value])
                m.write(m.BASE + 0x2000, lower)
                m.write(m.BASE + 0x2004, upper)
                m.write(m.symbols['.trppc'], symbols['test_handler'])
                m.write(m.symbols['.ignmask'], 2 if masked else 0)
                m.run('.rck4')
                trapped = not masked and not lower <= value <= upper
                check(m.read(m.symbols['observed_trap']) == (1 if trapped else MASK), 'RCK trap')
                check(m.r[25] == m.STACK + 4 and m.read(m.r[25]) == value & MASK, 'RCK preserved operand')
                passed(f'rck-{lower}-{upper}-{value}-{masked}', m)

    # Exercise the frontend-independent EM -> native path, including stack
    # effects that cannot be checked by calling a helper directly.
    abi_cases = [('sig', 0), ('lim', 1289), ('cai', 42), ('frame', 0),
                 ('load12', 33), ('array', 9), ('trap', 73), ('sp', 99),
                 ('dynlar', 9), ('dynsar', 123456), ('dynlar12', 33),
                 ('dynsar12', 333), ('set', 1), ('load12ind', 33),
                 ('set8', 1), ('cms8', 0), ('dup8', 11), ('zer32', 0),
                 ('lxl2', 0x3000), ('lxa2', 0x3008), ('rotate', 0x78123456),
                 ('ldf8', 11), ('sdf8', 222)]
    for opt in (0, 1):
        obj, linked = out / f'abi-O{opt}.o', out / f'abi-O{opt}.out'
        execute([ack, '-mrpi', f'-O{opt}', '-c', '-o', obj, ROOT / 'tests/vc4/runtime-abi.e'])
        execute([staging / 'lib/ack/em_led', '-a0:2', '-a1:4', '-a2:4', '-a3:4',
                 '-o', linked, obj, out / 'harness.o', staging / 'share/ack/rpi/libem.a'])
        abi_image, abi_symbols = read_image(linked)
        for name, expected in abi_cases:
            m = Machine(abi_image, abi_symbols)
            m.r[24] = 0x62000
            if name.startswith('dyn'):
                m.stack([0x2000])
                descriptor = (0, 0, 12) if name.endswith('12') else (-2, 5, 4)
                for i, value in enumerate(descriptor):
                    m.write(m.BASE + 0x2000 + i * 4, value)
            if name == 'load12ind':
                m.stack([0x3000])
                for i, value in enumerate((11, 22, 33)):
                    m.write(m.BASE + 0x3000 + i * 4, value)
            if name in ('lxl2', 'lxa2'):
                m.stack([0x2000])
                m.write(m.BASE + 0x2008, 0x3000)
            m.run('_probe_' + name)
            check(m.r[0] == expected, f'EM {name}: result {m.r[0]}, expected {expected}')
            check(m.r[25] == m.STACK and m.r[24] == 0x62000, 'EM frame/stack restoration: ' + name)
            passed(f'EM-{name}-O{opt}', m)

    # Existing ACK fixtures supply independent assertions for larger language
    # constructs. Interpose only fail/finished, retaining the actual emitted
    # instructions and language startup. Hardware boot/UART is not executed.
    harness_text = '''.sect .text; .sect .rom; .sect .data; .sect .bss
.sect .text
.define _fail, _finished
_fail:
    ld r0, (sp)
    st r0, failed
    b lr
_finished:
    mov r0, #1
    st r0, finished
    mov r0, #0
    b __exit
.sect .data
.define failed, finished
failed: .data4 0
finished: .data4 0
'''
    for kind in ('core', 'language'):
        path = out / (kind + '-harness.s')
        text = harness_text
        if kind == 'core':
            text += '''.sect .text
.define __exit
__exit: b lr
.sect .data
.define .ignmask, .trppc
.ignmask: .data4 0
.trppc: .data4 0
'''
        path.write_text(text)
        execute([ack, '-mrpi', '-c', '-o', out / (kind + '-harness.o'), path])
    upstream = [f'tests/plat/core/{name},e,.e' for name in
                ('aar', 'lar', 'sar', 'dup', 'exg', 'and', 'ior', 'xor',
                 'andv', 'iorv', 'xorv', 'rck', 'rotate')]
    upstream += ['tests/plat/core/pascalsets,p,.p', 'tests/plat/m2/NestProc,mod,.mod',
                 'tests/plat/m2/Set100,mod,.mod', 'tests/plat/bugs/bug-22-inn,mod,.mod']
    for source in upstream:
        name, language, _ = Path(source).name.split(',')
        for opt in (0, 1):
            obj, linked = out / f'upstream-{name}-O{opt}.o', out / f'upstream-{name}-O{opt}.out'
            if language == 'e':
                execute([ack, '-mrpi', f'-O{opt}', '-c', '-o', obj, ROOT / source])
                execute([staging / 'lib/ack/em_led', '-a0:2', '-a1:4', '-a2:4', '-a3:4',
                         '-o', linked, obj, out / 'core-harness.o', staging / 'share/ack/rpi/libem.a'])
            else:
                execute([ack, '-mrpi', f'-O{opt}', '-c.out', '-I' + str(ROOT / 'tests/plat/lib'),
                         '-o', linked, ROOT / source, out / 'language-harness.o'])
            upstream_image, upstream_symbols = read_image(linked)
            m = Machine(upstream_image, upstream_symbols)
            m.r[24] = 0x62000
            m.stack([0, 0, 0])
            m.run('__m_a_i_n', limit=1000000)
            check(m.exit_status == 0 and m.read(m.symbols['finished']) == 1,
                  'upstream fixture did not finish: ' + source)
            check(m.read(m.symbols['failed']) == 0,
                  'upstream assertion failed: ' + source + ':' + str(m.read(m.symbols['failed'])))
            passed(f'upstream-{name}-O{opt}', m)

    links = []
    for language, suffix in (('pascal', 'p'), ('modula2', 'mod')):
        for fixture in ('hello', 'integers'):
            for opt in (0, 1):
                target = out / f'{language}-{fixture}-O{opt}.bin'
                result = execute([ack, '-mrpi', f'-O{opt}', '-o', target,
                                  ROOT / f'tests/wasm/{language}/{fixture}.{suffix}'])
                links.append({'language': language, 'fixture': fixture, 'optimization': opt,
                              'bytes': target.stat().st_size,
                              'sha256': hashlib.sha256(target.read_bytes()).hexdigest()})
    # Keep the existing complete core/bugs/M2 compile-link inventory as a
    # separate result: it is broader than the focused execution subset above.
    definition = (ROOT / 'tests/plat/build.py').read_text()
    sets = ast.literal_eval(re.search(r'^allsets = (\{.*?^\})', definition, re.M | re.S).group(1))
    testlib = out / 'plat-test.o'
    execute([ack, '-mrpi', '-O', '-c', '-o', testlib, ROOT / 'tests/plat/lib/test.c'])
    plat_links, plat_sources = [], []
    for group in ('core', 'bugs', 'm2'):
        for entry in sets[group]:
            path, language, *flags = entry.split(',')
            source = ROOT / entry if (ROOT / entry).exists() else ROOT / path
            target = out / f'plat-{group}-{Path(path).name}.bin'
            execute([ack, '-mrpi', '-O', *flags[:-1], '-I' + str(ROOT / 'tests/plat/lib'),
                     '-.' + language, '-o', target, source, testlib])
            plat_sources.append(source.relative_to(ROOT).as_posix())
            plat_links.append({'fixture': group + '/' + Path(path).name, 'language': language,
                               'flags': ['-O', *flags[:-1]], 'bytes': target.stat().st_size,
                               'sha256': hashlib.sha256(target.read_bytes()).hexdigest()})
    baseline = []
    if args.baseline_staging:
        baseline_ack = args.baseline_staging.resolve() / 'bin/ack'
        for language, suffix in (('pascal', 'p'), ('modula2', 'mod')):
            for fixture in ('hello', 'integers'):
                for opt in (0, 1):
                    target = out / f'baseline-{language}-{fixture}-O{opt}.bin'
                    target.unlink(missing_ok=True)
                    command = [str(baseline_ack), '-mrpi', f'-O{opt}', '-o', str(target),
                               str(ROOT / f'tests/wasm/{language}/{fixture}.{suffix}')]
                    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=60)
                    check(result.returncode != 0 and '.trap' in result.stderr,
                          'baseline must reproduce its missing runtime helper')
                    baseline.append({'language': language, 'fixture': fixture, 'optimization': opt,
                                     'returncode': result.returncode, 'stderr': result.stderr,
                                     'stdout': result.stdout})
    sources = ['mach/vc4/ncg/table', 'scripts/test-vc4-runtime.py', 'tests/vc4/runtime-abi.e',
               'tests/plat/build.py', 'tests/plat/lib/test.c', 'tests/plat/lib/test.h',
               'tests/plat/lib/Test.def'] + upstream + plat_sources
    sources += [f'tests/wasm/{language}/{fixture}.{suffix}'
                for language, suffix in (('pascal', 'p'), ('modula2', 'mod'))
                for fixture in ('hello', 'integers')]
    sources += [p.relative_to(ROOT).as_posix() for p in (ROOT / 'mach/vc4/libem').glob('*.s')]
    native_files = [staging / path for path in ('bin/ack', 'lib/ack/em_pc', 'lib/ack/em_m2',
                    'lib/ack/em_opt', 'lib/ack/em_led', 'lib/ack/cpp.ansi',
                    'lib/ack/rpi/ncg', 'lib/ack/rpi/as')]
    native_files += sorted((staging / 'share/ack/rpi').glob('*.a'))
    native_files += sorted((staging / 'share/ack/rpi').glob('*.o'))
    report = {'schemaVersion': 1, 'scope': 'linked VC4 scalar helper instruction model and native links; no hardware claim',
              'revision': execute(['git', 'rev-parse', 'HEAD']).stdout.strip(),
              'sourceHashes': {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in sorted(sources)},
              'stagedHashes': {p.relative_to(staging).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                               for p in native_files},
              'compilerSha256': hashlib.sha256(ack.read_bytes()).hexdigest(),
              'runtimeSha256': hashlib.sha256((staging / 'share/ack/rpi/libem.a').read_bytes()).hexdigest(),
              'helperImageSha256': hashlib.sha256((out / 'helpers.out').read_bytes()).hexdigest(),
              'checks': checks, 'links': links, 'platLinks': plat_links,
              'baselineLinkFailures': baseline, 'passed': True}
    (out / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'passed': True, 'instructionChecks': len(checks),
                      'nativeLinks': len(links), 'platLinks': len(plat_links)}))


if __name__ == '__main__':
    main()
