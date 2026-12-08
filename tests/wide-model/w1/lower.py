#!/usr/bin/env python3
"""Disposable W1 subset lowerer: decoded ACK 4/8 EM -> AArch64 ELF assembly."""
import argparse
import re
import sys
from pathlib import Path

# Prototype boundary, not a general EM ABI: integer and pointer scalar calls
# only, with EM arguments in reverse order and native results in x0/w0.
CALLS = {'main': ((), 4), 'w1_message': ((), 8), 'w1_write': ((8, 4), 4)}
NAME = r'[a-zA-Z_][a-zA-Z_0-9]*'
DATA = rf'(?:{NAME}|\.[0-9]+)'


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def symbol(name):
    return '.Lem_data_' + name[1:] if name.startswith('.') else name


def lower(text, truncate=False):
    lines = iter(line.strip() for line in text.splitlines() if line.strip())
    check(next(lines, None) == 'mes 2,4,8', 'expected mes 2,4,8')
    out = ['.text']
    data = {}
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

    for line in lines:
        if m := re.fullmatch(rf'exp \$({NAME})|exa ({NAME})', line):
            check(routine is None, line)
            emit('.globl ' + (m[1] or m[2]))
        elif re.fullmatch(r"mes 4,\d+,'[^']*'", line):
            check(routine is None, line)  # source filename, no code generation
        elif m := re.fullmatch(rf'pro \$({NAME}),0', line):
            name = m[1]
            check(routine is None and name in CALLS and not CALLS[name][0], line)
            check(next(lines, None) == 'mes 9,0', 'expected a zero-argument procedure')
            routine = name
            out.extend([f'.type {name}, %function', f'{name}:'])
            emit('stp x29, x30, [sp, #-16]!', 'mov x29, sp')
        elif re.fullmatch(DATA, line):
            # ACK can interleave constant pools and text in a procedure.
            check(line not in data, f'duplicate data label {line}')
            record = next(lines, '')
            if m := re.fullmatch(r"con '((?:[ -&(-\[\]-~]|\\[0-3][0-7]{2})+)'", record):
                values = [int(item[1:], 8) if item.startswith('\\') else ord(item)
                          for item in re.findall(r'\\[0-7]{3}|.', m[1])]
                section, align, value, kind = '.rodata', 1, '.byte ' + ','.join(map(str, values)), 'bytes'
            elif m := re.fullmatch(rf'con ({NAME})([+-]\d+)?', record):
                section, align, value, kind = '.data', 8, '.quad ' + m[1] + (m[2] or ''), 'pointer'
            elif m := re.fullmatch(r'rom (-?\d+)I8', record):
                check(-(1 << 63) <= int(m[1]) < (1 << 63), 'rom outside int64')
                section, align, value, kind = '.rodata', 8, '.quad ' + m[1], 'int64'
            else:
                raise ValueError(f'unsupported data record: {line}: {record}')
            data[line] = kind
            emit(f'.pushsection {section}', f'.balign {align}')
            out.append(symbol(line) + ':')
            emit(value, '.popsection')
        else:
            if routine is None:
                raise ValueError(f'unsupported top-level record: {line}')
            if m := re.fullmatch(r'loc (\d+)', line):
                check(int(m[1]) <= 65535, 'loc is outside the spike immediate range')
                emit(f'mov w9, #{int(m[1])}')
                push(4)
            elif m := re.fullmatch(rf'lde ({DATA})', line):
                check(data.get(m[1]) == 'pointer', 'lde requires a known pointer slot')
                address(symbol(m[1]))
                # Negative control: only this native load changes. Both objects
                # retain the exact same 8-byte initializer and relocation.
                emit(f'ldr {"w" if truncate else "x"}9, [x9]')
                push(8)
            elif m := re.fullmatch(rf'lae ({DATA})', line):
                check(m[1] in data, 'lae requires a known data label')
                address(symbol(m[1]))
                push(8)
            elif line == 'loi 8':
                pop(8)
                emit('ldr x9, [x9]')
                push(8)
            elif line == 'ads 8':
                pop(8, 10)  # offset above base address
                pop(8)
                emit('add x9, x9, x10')
                push(8)
            elif m := re.fullmatch(rf'cal \$({NAME})', line):
                check(pending is None and m[1] in CALLS, 'unsupported call')
                args, pending = CALLS[m[1]]
                for i, width in enumerate(args):
                    check(i < len(stack) and stack[-1-i] == width, 'call argument width mismatch')
                    emit(f'ldr {widths[width]}{i}, [sp, #{16*i}]')
                emit(f'bl {m[1]}')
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
            elif m := re.fullmatch(r'bra \*(\d+)', line):
                # cemcom's canonical epilogue: skip the unreachable fallback
                # stack adjustment, then return. No other control flow accepted.
                width = CALLS[routine][1]
                fallback = next(lines, '')
                check(re.fullmatch(r'\d+', fallback) and fallback != m[1]
                      and [next(lines, None) for _ in range(4)] ==
                      [f'asp -{width}', m[1], f'ret {width}', 'end 0'],
                      'expected canonical cemcom return tail')
                pop(width, 0)
                check(not stack and pending is None, 'unbalanced EM stack at return')
                emit('ldp x29, x30, [sp], #16', 'ret', f'.size {routine}, .-{routine}')
                routine = None
            else:
                raise ValueError(f'unsupported instruction: {line}')
    check(routine is None, 'unterminated procedure')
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
