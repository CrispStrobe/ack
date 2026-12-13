#!/usr/bin/env python3
"""Check the real ARM, AVR and Thumb assemblers and repeated partial links."""
import argparse
from pathlib import Path
import struct
import subprocess
import tempfile


def assemble(work, assembler, name, source, refusal=None):
    (work / 'input.s').write_text('.sect .text\n' + source + '\n', encoding='ascii')
    result = subprocess.run([assembler, '-o', name, 'input.s'], cwd=work,
                            capture_output=True, timeout=10)
    if refusal is not None:
        if not result.returncode or refusal not in result.stderr:
            raise ValueError(f'{assembler} accepted {source!r} or failed unexpectedly: {result}')
    elif result.returncode or result.stdout or result.stderr:
        raise ValueError(f'{source!r}: {result}')


def link(work, linker, name, *inputs):
    subprocess.run([linker, '-o', name, *inputs], cwd=work, check=True, timeout=10)
    return (work / name).read_bytes()


def check(work, obj):
    staging = obj / 'staging/lib/ack'
    arm = staging / 'linuxarm/as'
    avr = obj / 'mach/avr/+as/as'
    thumb = obj / 'mach/thumb/+as/as'
    linker = staging / 'em_led'
    for assembler, instruction, limit, step, bias, diagnostic in (
            (arm, 'BAL .L', 1 << 25, 4, 8, b'out of range'),
            (thumb, 'bl', 1 << 24, 2, 4, b'out of range'),
            (avr, 'rjmp', 4096, 2, 0, b'does not fit'),
            (avr, 'brne', 128, 2, 0, b'does not fit')):
        for offset in (-limit - step, -limit, limit - step, limit):
            assemble(work, assembler, 'edge.o', f'.extern _f\n{instruction} _f{offset + bias:+d}',
                     None if -limit <= offset < limit else diagnostic)
    assemble(work, arm, 'odd.o', 'BNE 10', b'unaligned')
    assemble(work, thumb, 'odd.o', '.space 1\nbl 8', b'out of range')
    assemble(work, avr, 'odd.o', '.extern _f\nrjmp _f+1', b'does not fit')

    # A 16-byte prefix moves the call to byte 20. The callee follows
    # 24 bytes after the call instruction ends. Use the same address for
    # an absolute symbol and a symbol defined by a section label.
    for assembler, insn, expected in (
            (arm, 'BAL .L', ('040000eb', '050000eb', '060000eb')),
            (thumb, 'bl', ('00f00af8', '00f00cf8', '00f00ef8')),
            (avr, 'brne', ('51f4', '61f4', '71f4')),
            (avr, 'rjmp', ('0ac0', '0cc0', '0ec0'))):
        base = 0x4000 if assembler == avr else 0x08000000
        origin = f'-b0:{base:#x}'
        assemble(work, assembler, 'prefix.o', '.space 12\n.data4 0')
        for addend, encoding in zip((-4, 0, 4), expected):
            assemble(work, assembler, 'call.o', f'.extern _f\n.space 4\n{insn} _f{addend:+d}')
            code = bytes.fromhex(encoding)
            for definition in (f'_f = {base + 20 + len(code) + 24}', '.space 24\n_f:\n.data4 0'):
                assemble(work, assembler, 'func.o', '.define _f\n' + definition)
                objects = ['prefix.o', 'call.o', 'func.o']
                direct = link(work, linker, 'direct', '-s', origin, *objects)
                start, = struct.unpack_from('<I', direct, 28)
                if direct[start + 20:start + 20 + len(code)] != code:
                    raise ValueError(f'{insn} {addend:+d} expected {encoding} in {direct.hex()}')
                # Resolve the name either before or after two partial links.
                for split in (2, 3):
                    link(work, linker, 'first.o', '-r', *objects[:split])
                    link(work, linker, 'second.o', '-r', 'first.o')
                    final = link(work, linker, 'final', '-s', origin, 'second.o', *objects[split:])
                    if final != direct:
                        raise ValueError(f'{insn} {addend:+d}, {definition}, split {split} differs')
    print('19 assembler boundary checks and 48 repeated partial links passed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--obj', type=Path, default=Path('.obj'))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp), args.obj.resolve())
