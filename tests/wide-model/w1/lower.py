#!/usr/bin/env python3
"""Disposable W1 subset lowerer: decoded ACK 4/8 EM -> AArch64 ELF assembly."""
import argparse
from collections import deque
from itertools import islice
import re
import sys
from pathlib import Path

# Prototype boundary, not a general EM ABI: integer and pointer scalar calls
# only, with EM arguments in reverse order and native results in x0/w0.
# The probe's known GP-register shape is not a general variadic ABI.
CALLS = {'main': ((), 4), 'w1_message': ((), 8), 'w1_write': ((8, 4), 4),
         'w1_mixed': ((8, 4, 8, 4), 4), 'printf': ((8, 4, 8, 4), 4),
         '_vfprintf': ((8, 8), 4), '_vfprintf_putc': ((4,), 4),
         '__flushbuf': ((4, 8), 4), 'write': ((4, 8, 4), 4),
         '_i_compute': ((8, 4, 8, 4), 8), 'gnum': ((8,), 8),
         'put_n': ((4, 4), 4), 'put_s': ((8, 4), 4)}
VARIADIC = {'w1_mixed': 8, 'printf': 8}  # named parameter bytes, not total bytes
FORMATTER = {'_vfprintf', 'gnum', 'put_n', 'put_s'}
NAME = r'[a-zA-Z_][a-zA-Z_0-9]*'
DATA = rf'(?:{NAME}|\.[0-9]+)'
CON_NUMBER = re.compile(r'con (-?\d+)(U8)?')
# Constant-size compiler conversion sequences; smaller values occupy a word.
CONVERSIONS = {('cii', 1, 4): 'sxtb w9, w9', ('cii', 4, 1): 'sxtb w9, w9',
               ('cii', 2, 4): 'sxth w9, w9', ('cii', 8, 4): 'mov w9, w9',
               ('cii', 4, 8): 'sxtw x9, w9', ('cui', 8, 4): 'mov w9, w9',
               ('cuu', 8, 4): 'mov w9, w9', ('cuu', 4, 8): 'uxtw x9, w9',
               ('ciu', 8, 8): None, ('ciu', 4, 4): None,
               ('cui', 4, 4): None, ('cui', 8, 8): None}


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def symbol(name):
    return '.Lem_data_' + name[1:] if name.startswith('.') else name


def lower(text, truncate=False):
    lines = deque(line for line in text.splitlines() if line.strip())

    def next_line():
        return lines.popleft().strip() if lines else ''

    check(next_line() == 'mes 2,4,8', 'expected mes 2,4,8')
    out = ['.text']
    data = {}
    external_data = set()
    external_procedures = set()
    internal_data = set()
    internal_procedures = set()
    defined_procedures = set()
    word_slots = set()
    stack = []
    routine = None
    pending = None
    widths = {4: 'w', 8: 'x'}

    def emit(*instructions):
        out.extend('\t' + insn for insn in instructions)

    def push(width, reg=9):
        emit(f'str {widths[width]}{reg}, [sp, #-16]!')
        stack.append(width)

    def pop(width, reg=9):
        check(stack and stack[-1] == width, f'expected {width} bytes on the EM stack')
        stack.pop()
        emit(f'ldr {widths[width]}{reg}, [sp], #16')

    def address(name):
        emit(f'adrp x9, {name}', f'add x9, x9, :lo12:{name}')

    def frame_offset(offset, width):
        check(width == 1 or offset % 4 == 0, 'misaligned EM frame offset')
        if offset < 0:
            check(-local_bytes <= offset <= -width, 'access outside EM locals')
            return offset
        check(offset + width <= named_bytes,
              'direct access outside named EM arguments')
        return arg_base + offset

    def branch_target(label):
        state = tuple(stack)
        if label in labels:
            check(routine in FORMATTER, 'backward branch not supported')
            check(labels[label] == state, 'branch stack mismatch')
        else:
            check(targets.setdefault(label, state) == state, 'branch stack mismatch')
        return f'.L{routine}_{label}'

    def marshal(args):
        for i, width in enumerate(args):
            check(i < len(stack) and stack[-1-i] == width, 'call argument width mismatch')
            emit(f'ldr {widths[width]}{i}, [sp, #{16*i}]')

    while lines:
        raw = lines.popleft()
        line = raw.strip()
        if m := re.fullmatch(rf'exp \$({NAME})|exa ({NAME})', line):
            check(routine is None, line)
            (external_procedures if m[1] else external_data).add(m[1] or m[2])
            emit('.globl ' + (m[1] or m[2]))
        elif m := re.fullmatch(rf'inp \$({NAME})|ina ({DATA})', line):
            if m[1]:
                check(routine is None and m[1] in FORMATTER, 'unsupported internal procedure')
                internal_procedures.add(m[1])
                emit('.local ' + m[1])
            else:
                internal_data.add(m[2])
                if not m[2].startswith('.'):
                    emit('.local ' + m[2])
        elif re.fullmatch(r"mes 4,\d+,'[^']*'", line):
            check(routine is None, line)  # source filename, no code generation
        elif m := re.fullmatch(rf'pro \$({NAME}),(\d+)', line):
            name, local_bytes = m[1], int(m[2])
            check(routine is None and name in CALLS, line)
            check(name not in defined_procedures, 'duplicate procedure')
            defined_procedures.add(name)
            check(local_bytes % 4 == 0 and local_bytes <= 256, 'unsupported locals frame')
            args = CALLS[name][0]
            named_bytes = VARIADIC.get(name, sum(args))
            check(next_line() == f'mes 9,{named_bytes}', 'unexpected named argument size')
            routine = name
            labels, targets = {}, {}
            reachable = True
            out.extend([f'.type {name}, %function', f'{name}:'])
            emit('stp x29, x30, [sp, #-16]!', 'mov x29, sp')
            frame_bytes = ((local_bytes + 15) & ~15) + ((sum(args) + 15) & ~15)
            arg_base = -frame_bytes
            if frame_bytes:
                emit(f'sub sp, sp, #{frame_bytes}')
            if args:
                check(arg_base >= -256, 'argument shadow outside unscaled store range')
                # AAPCS64 register i carries arg i, but ACK va_list walks
                # contiguous word-rounded bytes. Pad the frame end, not slots.
                offset = arg_base
                for i, width in enumerate(args):
                    emit(f'stur {widths[width]}{i}, [x29, #{offset}]')
                    offset += width
        elif re.fullmatch(r'mes 3,-?\d+,(4|8),\d+,\d+', line):
            check(routine is not None, 'register hint outside procedure')
        elif raw == line and re.fullmatch(DATA, line):
            # ACK can interleave constant pools and text in a procedure.
            check(line not in data, f'duplicate data label {line}')
            record = next_line()
            if m := re.fullmatch(r"(?:con|rom) '((?:[ -&(-\[\]-~]|\\[0-3][0-7]{2})+)'", record):
                values = [int(item[1:], 8) if item.startswith('\\') else ord(item)
                          for item in re.findall(r'\\[0-7]{3}|.', m[1])]
                section, align, values, kind = '.rodata', 1, ['.byte ' + ','.join(map(str, values))], 'bytes'
            elif m := re.fullmatch(rf'con ({NAME})([+-]\d+)?', record):
                section, align, values, kind = '.data', 8, ['.quad ' + m[1] + (m[2] or '')], 'pointer'
            elif m := re.fullmatch(r'rom (-?\d+)I8', record):
                check(-(1 << 63) <= int(m[1]) < (1 << 63), 'rom outside int64')
                section, align, values, kind = '.rodata', 8, ['.quad ' + m[1]], 'int64'
            elif m := CON_NUMBER.fullmatch(record):
                # Consecutive records initialize one writable object. Do not
                # pad between EM records (the FILE fields are already laid out).
                section, align, values, kind = '.data', 4, [], 'numbers'
                while m:
                    value = int(m[1])
                    if m[2]:
                        check(0 <= value < 1 << 64, 'con outside uint64')
                        align = 8
                        values.append(f'.quad {value}')
                    else:
                        check(-(1 << 31) <= value < 1 << 31, 'con outside int32')
                        values.append(f'.long {value}')
                    m = CON_NUMBER.fullmatch(lines[0].strip()) if lines else None
                    if m:
                        lines.popleft()
            elif m := re.fullmatch(r'bss (\d+),0,1', record):
                size = int(m[1])
                check(0 < size <= 256 and size % 4 == 0, 'unsupported zero storage size')
                section, align, values, kind = '.bss', 8, [f'.zero {size}'], f'zero{size}'
            else:
                raise ValueError(f'unsupported data record: {line}: {record}')
            data[line] = kind
            emit(f'.pushsection {section}', f'.balign {align}')
            out.append(symbol(line) + ':')
            emit(*values, '.popsection')
        else:
            if routine is None:
                raise ValueError(f'unsupported top-level record: {line}')
            # A result may be ignored (putc's __flushbuf call); only the
            # immediate lfr, optionally after asp, can read the return register.
            if not line.startswith(('asp ', 'lfr ')):
                pending = None
            if re.fullmatch(r'\d+', line):
                check(line not in labels, 'duplicate instruction label')
                incoming = targets.pop(line, None)
                check(reachable or incoming is not None, 'unreachable instruction label')
                if reachable and incoming is not None:
                    check(tuple(stack) == incoming, 'fallthrough stack mismatch')
                if not reachable:
                    stack[:] = incoming
                reachable = True
                labels[line] = tuple(stack)
                out.append(f'.L{routine}_{line}:')
                continue
            if not reachable and routine in FORMATTER and re.fullmatch(r'bra \*\d+', line):
                # cemcom can emit an unlabeled jump over an else arm even
                # after a continue. With no label it has no predecessors.
                continue
            check(reachable, f'unreachable instruction: {line}')
            if (m := re.fullmatch(r'loc (1|2|4|8)', line)) and len(lines) >= 2 \
                    and (n := re.fullmatch(r'loc (1|2|4|8)', lines[0].strip())) \
                    and (op := lines[1].strip()) in ('cii', 'ciu', 'cui', 'cuu'):
                old, new = int(m[1]), int(n[1])
                key = op, old, new
                check(key in CONVERSIONS, f'unsupported conversion: {op} {old}->{new}')
                check(stack and stack[-1] == max(old, 4), 'conversion operand width mismatch')
                lines.popleft()
                lines.popleft()
                if (instruction := CONVERSIONS[key]) is not None:
                    pop(max(old, 4))
                    emit(instruction)
                    push(max(new, 4))
            elif m := re.fullmatch(r'loc (-?\d+)', line):
                value = int(m[1])
                check(-(1 << 31) <= value < 1 << 31, 'loc outside int32')
                if -65536 <= value <= 65535:
                    emit(f'mov w9, #{value}')
                else:
                    emit(f'movz w9, #{value & 65535}', f'movk w9, #{(value >> 16) & 65535}, lsl #16')
                push(4)
            elif m := re.fullmatch(rf'lde ({DATA})', line):
                check(data.get(m[1]) in ('pointer', 'zero8') or m[1] in external_data,
                      'lde requires a known double-word slot')
                address(symbol(m[1]))
                # Negative control: only this native load changes. Both objects
                # retain the exact same 8-byte initializer and relocation.
                emit(f'ldr {"w" if truncate and data.get(m[1]) == "pointer" else "x"}9, [x9]')
                push(8)
            elif m := re.fullmatch(rf'lae ({DATA})([+-]\d+)?', line):
                check(m[1] in data or m[1] in external_data or m[1] in internal_data,
                      'lae requires a known data label')
                address(symbol(m[1]) + (m[2] or ''))
                push(8)
            elif m := re.fullmatch(rf'(loe|ste) ({DATA})', line):
                check(m[2] in internal_data, 'word load/store requires declared internal data')
                word_slots.add(m[2])
                address(symbol(m[2]))
                if m[1] == 'loe':
                    emit('ldr w9, [x9]')
                    push(4)
                else:
                    pop(4, 10)
                    emit('str w10, [x9]')
            elif m := re.fullmatch(rf'lpi \$({NAME})', line):
                check(m[1] in external_procedures, 'lpi requires a declared procedure')
                address(m[1])
                push(8)
            elif m := re.fullmatch(rf'sde ({NAME})', line):
                check(m[1] in external_data, 'sde requires a declared global')
                pop(8, 10)
                address(m[1])
                emit('str x10, [x9]')
            elif m := re.fullmatch(r'(lal|lol|ldl|stl|sdl) (-?\d+)', line):
                op = m[1]
                width = 4 if op in ('lol', 'stl') else 8
                offset = frame_offset(int(m[2]), 1 if op == 'lal' else width)
                if op == 'lal':
                    emit(f'sub x9, x29, #{-offset}')
                    push(8)
                elif op in ('lol', 'ldl'):
                    emit(f'ldur {widths[width]}9, [x29, #{offset}]')
                    push(width)
                else:
                    pop(width)
                    emit(f'stur {widths[width]}9, [x29, #{offset}]')
            elif m := re.fullmatch(r'loi (1|4|8)', line):
                width = int(m[1])
                pop(8)
                if width == 1:
                    emit('ldrb w9, [x9]')
                else:
                    emit(f'ldr {widths[width]}9, [x9]')
                push(max(width, 4))
            elif m := re.fullmatch(r'sti (1|2|4)', line):
                pop(8, 10)
                pop(4)
                insn = {'1': 'strb', '2': 'strh', '4': 'str'}[m[1]]
                emit(f'{insn} w9, [x10]')
            elif m := re.fullmatch(r'adp (\d+)', line):
                check(int(m[1]) <= 4095, 'adp is outside the spike immediate range')
                pop(8)
                emit(f'add x9, x9, #{m[1]}')
                push(8)
            elif m := re.fullmatch(r'ngi (4|8)', line):
                width = int(m[1])
                reg = widths[width]
                pop(width)
                emit(f'neg {reg}9, {reg}9')
                push(width)
            elif m := re.fullmatch(r'(ads 8|adu 8|adi 4|sbi 4|sbs 8|mli [48])', line):
                op, size = m[1].split()
                width = int(size)
                reg = widths[width]
                pop(width, 10)
                pop(width)
                insn = {'sbs': 'sub', 'sbi': 'sub', 'mli': 'mul'}.get(op, 'add')
                emit(f'{insn} {reg}9, {reg}9, {reg}10')
                push(width)
            elif m := re.fullmatch(r'dup (4|8)', line):
                width = int(m[1])
                check(stack and stack[-1] == width, 'dup operand width mismatch')
                emit(f'ldr {widths[width]}9, [sp]')
                push(width)
            elif line in ('dvu 8', 'rmu 8', 'dvi 8'):
                pop(8, 10)
                pop(8)
                # AArch64 division otherwise silently returns zero for divisor 0.
                # This prototype has no EM trap handlers: fail instead of continuing.
                emit('cbnz x10, 0f', 'brk #0', '0:')
                if line == 'rmu 8':
                    emit('udiv x11, x9, x10', 'msub x9, x11, x10, x9')
                else:
                    emit(f'{"sdiv" if line == "dvi 8" else "udiv"} x9, x9, x10')
                push(8)
            elif line in ('and 4', 'ior 4'):
                pop(4, 10)
                pop(4)
                emit(f'{"and" if line == "and 4" else "orr"} w9, w9, w10')
                push(4)
            elif line in ('cmi 4', 'cmi 8', 'cmu 8', 'cmp'):
                width = 4 if line == 'cmi 4' else 8
                reg = widths[width]
                gt, lt = ('gt', 'lt') if line.startswith('cmi ') else ('hi', 'lo')
                pop(width, 10)
                pop(width)
                emit(f'cmp {reg}9, {reg}10', f'cset w9, {gt}', f'cset w10, {lt}', 'sub w9, w9, w10')
                push(4)
            elif line == 'tne':
                pop(4)
                emit('cmp w9, #0', 'cset w9, ne')
                push(4)
            elif m := re.fullmatch(rf'cal \$({NAME})', line):
                check(m[1] in CALLS, 'unsupported call')
                check(m[1] in external_procedures or m[1] in internal_procedures, 'undeclared callee')
                args, pending = CALLS[m[1]]
                marshal(args)
                emit(f'bl {m[1]}')
            elif line == 'cai':
                check(routine in FORMATTER, 'unsupported indirect call')
                # The only indirect CALLS shape in doprnt is int (*put)(int).
                pop(8, 16)
                args, pending = CALLS['_vfprintf_putc']
                marshal(args)
                emit('blr x16')
            elif m := re.fullmatch(r'asp (\d+)', line):
                size = int(m[1])
                while size > 0 and stack:
                    size -= stack.pop()
                    emit('add sp, sp, #16')
                check(size == 0, 'asp must discard whole values')
            elif m := re.fullmatch(r'lfr (4|8)', line):
                check(int(m[1]) == pending, 'lfr result width mismatch')
                push(pending, 0)
                pending = None
            elif m := re.fullmatch(r'(bra|zeq|zne|zlt|zgt|zge|zle) \*(\d+)', line):
                op, dest = m.groups()
                if op == 'bra':
                    emit(f'b {branch_target(dest)}')
                    reachable = False
                    # cemcom inserts an unreachable default-return stack
                    # adjustment immediately before the real return label.
                    tail = [line.strip() for line in islice(lines, 5)]
                    width = CALLS[routine][1]
                    if (len(tail) == 5 and re.fullmatch(r'\d+', tail[0])
                            and tail[0] not in labels and tail[0] not in targets
                            and tail[1:] == [f'asp -{width}', dest, f'ret {width}', f'end {local_bytes}']):
                        labels[tail[0]] = None  # no branch may target the skipped block
                        lines.popleft()
                        lines.popleft()
                else:
                    pop(4)
                    emit('cmp w9, #0', f'b.{op[1:]} {branch_target(dest)}')
            elif m := re.fullmatch(r'ret (4|8)', line):
                width = CALLS[routine][1]
                check(int(m[1]) == width and next_line() == f'end {local_bytes}',
                      'return width mismatch or ret outside end of procedure')
                check(not targets, 'missing branch target')
                pop(width, 0)
                check(not stack, 'unbalanced EM stack at return')
                if frame_bytes:
                    emit(f'add sp, sp, #{frame_bytes}')
                emit('ldp x29, x30, [sp], #16', 'ret', f'.size {routine}, .-{routine}')
                routine = None
            else:
                raise ValueError(f'unsupported instruction: {line}')
    check(routine is None, 'unterminated procedure')
    check(internal_data <= data.keys(), 'undefined internal data')
    check(internal_procedures <= defined_procedures, 'undefined internal procedure')
    check(all(data[key] == 'zero4' for key in word_slots), 'word load/store requires a zero4 slot')
    emit('.section .note.GNU-stack,"",%progbits')
    return '\n'.join(out) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--truncate', action='store_true', help='negative control for lde')
    args = parser.parse_args()
    try:
        args.output.write_text(lower(args.input.read_text(), args.truncate))
    except (OSError, ValueError) as exc:
        print(f'{args.input}: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
