#!/usr/bin/env python3
"""Run W5 mcg witnesses as experimental native arm64 Mach-O binaries."""
import argparse
from pathlib import Path
import platform
import re
import subprocess
import sys

from run import require, run

HERE = Path(__file__).resolve().parent

# Apple's linker locates the image. Check the live symbol after ASLR, then
# make the ABI boundary explicit: x28 is initialized only for the ACK call.
ENTRY = '''.text
.globl _main
.p2align 2
_main:
{address}    lsr x9, x9, #32
    cbz x9, 1f
    stp x28, x30, [sp, #-16]!
    mov x28, sp
{pack}    bl _w5_probe
{unpack}    ldp x28, x30, [sp], #16
{result}    ret
1:
    mov w0, #92
    ret
'''

# Export small counts as process exit statuses only after checking all 64
# bits of the value returned through ACK C. Never accept a wrapped status.
WRITE_RESULT = '''    cmp x0, #7
    mov w9, #93
    csel w0, w0, w9, ls
'''


def macho_syntax(text):
    sections = {'.text': '.text', '.rom': '.section __TEXT,__const',
                '.data': '.data', '.bss': '.section __DATA,__bss'}
    data = {'1': 'byte', '2': 'short', '4': 'long', '8': 'quad'}
    text = re.sub(r'^\.sect (\S+)$', lambda m: sections[m[1]], text, flags=re.M)
    text = re.sub(r'^\.extern\b', '.globl', text, flags=re.M)
    text = re.sub(r'^([\t ]*)\.data([1248])\b', lambda m: m[1] + '.' + data[m[2]],
                  text, flags=re.M)
    text = re.sub(r'^([\t ]*)\.align\b', r'\1.balign', text, flags=re.M)
    symbol = r'([_.]\w+)'
    text, pages = re.subn(r'^(adrp x\d+, )' + symbol + '$', r'\1\2@PAGE', text, flags=re.M)
    text, offsets = re.subn(r':lo12:' + symbol, r'\1@PAGEOFF', text)
    require(pages == offsets and pages > 0, 'expected matching page relocation pairs')
    return text


def link_and_run(clang, work, name, inputs, status, stdout, argv=(), prefix=()):
    # The packed EM data puts the 8-byte slot at 4-byte alignment. Use
    # classic rebases rather than requiring chained-fixup slot alignment.
    run([*clang, '-Wl,-no_fixup_chains', 'entry.s', 'probe.o', *inputs, '-o', name], work)
    run(['/usr/bin/codesign', '--force', '--sign', '-', name], work)
    run(['/usr/bin/codesign', '--verify', '--strict', name], work)
    result = run([*prefix, './' + name, *argv], work, status)
    require(result.stdout == stdout and not result.stderr,
            f'{name}: expected stdout {stdout!r}, empty stderr; '
            f'got {result.stdout!r}, {result.stderr!r}')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--mcg', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--mixed', action='store_true', help='run the packed nested-call fixture')
    mode.add_argument('--libc-write', action='store_true', help='run the Darwin write bridge fixture')
    mode.add_argument('--pointer-difference', choices=('forward', 'reverse'))
    mode.add_argument('--indirect-call', choices=('read', 'alternate'))
    mode.add_argument('--byte-access', choices=('signed', 'unsigned'))
    mode.add_argument('--halfword-access', choices=('signed', 'unsigned'))
    mode.add_argument('--strlen', choices=('empty', 'embedded-nul'))
    mode.add_argument('--memcpy', choices=('empty', 'binary'))
    mode.add_argument('--memmove', choices=('left', 'right'))
    mode.add_argument('--memcmp', choices=('equal', 'greater', 'less'))
    mode.add_argument('--argv', action='store_true', help='pass native process arguments to ACK C')
    mode.add_argument('--startup', action='store_true', help='pass native argc, argv and envp to ACK C')
    mode.add_argument('--getenv', action='store_true', help='run ACK getenv on the native environment')
    mode.add_argument('--varargs', choices=('forward', 'reverse', 'wrong-sentinel'))
    parser.add_argument('--other-pointer', action='store_true', help='select the other packed pointer in the mixed fixture')
    offset = parser.add_mutually_exclusive_group()
    offset.add_argument('--negative-offset', action='store_true', help='step backward within the mixed fixture array')
    offset.add_argument('--dynamic-index', type=int, choices=(-1, 0, 1), help='load the mixed fixture index at runtime')
    args = parser.parse_args()
    if args.other_pointer and not args.mixed:
        parser.error('--other-pointer requires --mixed')
    if args.negative_offset and not args.other_pointer:
        parser.error('--negative-offset requires --mixed --other-pointer')
    if args.dynamic_index is not None and not args.other_pointer:
        parser.error('--dynamic-index requires --mixed --other-pointer')
    require(platform.system() == 'Darwin' and platform.machine() == 'arm64', 'requires arm64 macOS')
    staging, mcg, work = (path.resolve() for path in (args.staging, args.mcg, args.work))
    work.mkdir(parents=True)
    fixture = ('probe-getenv.c' if args.getenv else
               'probe-startup.c' if args.startup else
               'probe-varargs.c' if args.varargs else
               'probe-argv.c' if args.argv else
               'probe-memcmp.c' if args.memcmp else
               'probe-memmove.c' if args.memmove else
               'probe-memcpy.c' if args.memcpy else
               'probe-strlen.c' if args.strlen else
               'probe-byte.c' if args.byte_access else
               'probe-halfword.c' if args.halfword_access else
               'probe-indirect.c' if args.indirect_call else
               'probe-difference.c' if args.pointer_difference else
               'probe-write.c' if args.libc_write else
               'probe-mixed.c' if args.mixed else 'probe.c')
    defines = ['-DW5_OTHER_POINTER'] if args.other_pointer else []
    if args.negative_offset:
        defines.append('-DW5_NEGATIVE_OFFSET')
    if args.dynamic_index is not None:
        defines.append(f'-DW5_DYNAMIC_INDEX={args.dynamic_index}')
    if args.pointer_difference == 'reverse':
        defines.append('-DW5_REVERSE_DIFFERENCE')
    if args.indirect_call == 'alternate':
        defines.append('-DW5_OTHER_CALLEE')
    if args.byte_access == 'signed':
        defines.append('-DW5_SIGNED_BYTE')
    if args.halfword_access == 'signed':
        defines.append('-DW5_SIGNED_HALFWORD')
    model = ['-mem44', '-Vl8.8p8.8']
    if args.strlen or args.memcpy or args.memmove or args.memcmp or args.varargs or args.getenv:
        headers = HERE.parents[2] / 'lang/cem/libcc.ansi/headers'
        model = [f'-m{HERE.parent / "c-lp64.descr"}', f'-I{headers}']
        if args.strlen == 'empty':
            defines.append('-DW5_EMPTY_STRING')
        if args.memcpy == 'empty':
            defines.append('-DW5_EMPTY_COPY')
        if args.memmove == 'left':
            defines.append('-DW5_MOVE_LEFT')
        if args.memcmp == 'equal':
            defines.append('-DW5_EQUAL_PREFIX')
        if args.memcmp == 'less':
            defines.append('-DW5_REVERSE_COMPARE')
        if args.varargs == 'reverse':
            defines.append('-DW5_REVERSE_ARGS')
        if args.varargs == 'wrong-sentinel':
            defines.append('-DW5_WRONG_SENTINEL')
    run([staging / 'bin/ack', *model, *defines, '-c.k', HERE / fixture, '-o', 'probe.k'], work)
    run([mcg, '-o', 'probe.ack.s', 'probe.k'], work)
    assembly = macho_syntax((work / 'probe.ack.s').read_text())
    (work / 'probe.s').write_text(assembly)
    result_check = WRITE_RESULT if args.libc_write else ''
    if args.pointer_difference:
        # Check x0 before converting the signed result to a process status.
        compare = 'cmn' if args.pointer_difference == 'reverse' else 'cmp'
        result_check = f'    {compare} x0, #3\n    cset w0, ne\n'
    if args.byte_access:
        compare = 'cmn w0, #127' if args.byte_access == 'signed' else 'cmp w0, #129'
        result_check = f'    {compare}\n    cset w0, ne\n'
    if args.halfword_access:
        extension = '    sxth w9, w9\n' if args.halfword_access == 'signed' else ''
        result_check = f'    mov w9, #0x8102\n{extension}    cmp w0, w9\n    cset w0, ne\n'
    if args.strlen:
        length = 0 if args.strlen == 'empty' else 3
        result_check = f'    cmp x0, #{length}\n    cset w0, ne\n'
    if args.memcpy or args.memmove:
        dest = 2 if args.memmove == 'right' else 1
        result_check = ('    adrp x9, _w5_target@PAGE\n'
                        '    add x9, x9, _w5_target@PAGEOFF\n'
                        f'    add x9, x9, #{dest}\n'
                        '    cmp x0, x9\n    cset w0, ne\n')
    if args.memcmp:
        wrong_condition = {'equal': 'ne', 'greater': 'le', 'less': 'ge'}[args.memcmp]
        result_check = f'    cmp w0, #0\n    cset w0, {wrong_condition}\n'
    if args.varargs:
        expected = {'forward': 54, 'reverse': -54, 'wrong-sentinel': 95}[args.varargs]
        compare = 'cmn' if expected < 0 else 'cmp'
        result_check = f'    {compare} w0, #{abs(expected)}\n    cset w0, ne\n'
    address = '    adrp x9, _w5_target@PAGE\n    add x9, x9, _w5_target@PAGEOFF\n'
    pack = unpack = ''
    use_envp = args.startup or args.getenv
    if args.argv or use_envp:
        frame = 32 if use_envp else 16
        address = '    mov x9, x1\n'
        pack = (f'    sub sp, sp, #{frame}\n    mov x28, sp\n'
                '    str w0, [x28]\n    stur x1, [x28, #4]\n')
        unpack = f'    add sp, sp, #{frame}\n'
    if use_envp:
        address = '    lsr x9, x2, #32\n    cbz x9, 1f\n' + address
        pack += '    stur x2, [x28, #12]\n'
    (work / 'entry.s').write_text(ENTRY.format(address=address, pack=pack, unpack=unpack, result=result_check))
    clang = ['/usr/bin/clang', '-arch', 'arm64']
    run([*clang, '-c', 'probe.s', '-o', 'probe.o'], work)
    if args.getenv:
        empty_env = ['/usr/bin/env', '-i']
        link_and_run(clang, work, 'probe', [], 23, b'', prefix=empty_env)
        for env, expected in ((('XY=Z',), 23), (('XY=Z', 'X=A'), 65),
                              (('X=Z',), 90), (('X=',), 0)):
            result = run([*empty_env, *env, './probe'], work, expected)
            require(not (result.stdout or result.stderr), 'unexpected getenv probe output')
        print('PASS signed arm64 Mach-O: ACK getenv found native values, rejected prefix, distinguished empty and absent')
        return
    if args.startup:
        empty_env = ['/usr/bin/env', '-i']
        link_and_run(clang, work, 'probe', [], 23, b'', ('Probe',), empty_env)
        cases = ((('X=A',), ('Probe',), 65), (('X=Z',), ('Probe',), 90),
                 (('X=A',), ('Wrong',), 94), (('Y=A',), ('Probe',), 95))
        for env, argv, expected in cases:
            result = run([*empty_env, *env, './probe', *argv], work, expected)
            require(not (result.stdout or result.stderr), 'unexpected startup probe output')
        print('PASS signed arm64 Mach-O: native argc/argv/envp above 4 GiB, empty and populated environment, wrong-vector controls')
        return
    if args.argv:
        link_and_run(clang, work, 'probe', [], 67, b'', ('Apple',))
        for argv, expected in ((('Apple', 'Zebra'), 93), ((b'\xc3\xa9',), 197)):
            result = run(['./probe', *argv], work, expected)
            require(not (result.stdout or result.stderr), 'unexpected argv probe output')
        print('PASS signed arm64 Mach-O: native argc and argv above 4 GiB, exits 67, 93, and 197')
        return
    relocs = run(['/usr/bin/otool', '-rv', 'probe.o'], work).stdout.decode()
    (work / 'relocs.txt').write_text(relocs)
    # otool abbreviates ARM64_RELOC_UNSIGNED as UNSIGND on some SDKs.
    require(re.search(r'(?m)^.*\bUNSIGN(?:E)?D\b.*_w5_target[ \t]*$', relocs),
            'missing Mach-O pointer relocation')
    if args.varargs:
        link_and_run(clang, work, 'probe', [], 0, b'')
        print(f'PASS signed arm64 Mach-O: ACK packed varargs ({args.varargs}), exact result {expected}')
        return
    if args.memcmp:
        link_and_run(clang, work, 'probe', [], 0, b'')
        print(f'PASS signed arm64 Mach-O: ACK memcmp ({args.memcmp}); correct signed 32-bit result')
        return
    if args.memmove:
        run([*clang, '-c', HERE / 'write-darwin.S', '-o', 'write.o'], work)
        expected = {'left': b'\x11\x00\xfe\x44\x44\x55',
                    'right': b'\x11\x81\x81\x00\xfe\x55'}[args.memmove]
        link_and_run(clang, work, 'probe', ['write.o'], 0, expected)
        print(f'PASS signed arm64 Mach-O: ACK memmove ({args.memmove}); exact buffer and 64-bit destination return')
        return
    if args.memcpy:
        run([*clang, '-c', HERE / 'write-darwin.S', '-o', 'write.o'], work)
        expected = b'\x11\x81\x00\xfe\x55' if args.memcpy == 'binary' else b'\x11\x22\x33\x44\x55'
        link_and_run(clang, work, 'probe', ['write.o'], 0, expected)
        print(f'PASS signed arm64 Mach-O: ACK memcpy ({args.memcpy}); exact buffer and 64-bit destination return')
        return
    if args.strlen:
        link_and_run(clang, work, 'probe', [], 0, b'')
        print(f'PASS signed arm64 Mach-O: ACK libc strlen ({args.strlen}) returned {length} in x0')
        return
    if args.byte_access:
        run([*clang, '-c', HERE / 'write-darwin.S', '-o', 'write.o'], work)
        link_and_run(clang, work, 'probe', ['write.o'], 0, b'\x11\x81\x42\x53\x64')
        print(f'PASS signed arm64 Mach-O: {args.byte_access} byte read, exact byte store and full 32-bit result')
        return
    if args.halfword_access:
        run([*clang, '-c', HERE / 'write-darwin.S', '-o', 'write.o'], work)
        link_and_run(clang, work, 'probe', ['write.o'], 0, b'\x11\x22\x02\x81\x55\x66')
        print(f'PASS signed arm64 Mach-O: {args.halfword_access} halfword read, exact store and full 32-bit result')
        return
    if args.indirect_call:
        expected = 91 if args.indirect_call == 'alternate' else 73
        callee = '_w5_read_other' if args.indirect_call == 'alternate' else '_w5_read'
        require(len(re.findall(r'^blr x\d+$', assembly, re.M)) == 3,
                'expected three indirect calls through 64-bit registers')
        for dest in ('_w5_store', '_w5_return_pointer', callee):
            require(re.search(rf'(?m)^.*\bUNSIGN(?:E)?D\b.*{dest}[ \t]*$', relocs),
                    f'missing Mach-O function pointer relocation to {dest}')
        link_and_run(clang, work, 'probe', [], expected, b'')
        print(f'PASS signed arm64 Mach-O: indirect calls ({args.indirect_call}); exit {expected}')
        return
    if args.libc_write:
        for name, flags, count, stdout in (
                ('write', [], 7, b'ACK\x00W5\n'),
                ('write-short', ['-DW5_SHORT_WRITE'], 6, b'ACK\x00W5')):
            run([*clang, *flags, '-c', HERE / 'write-darwin.S', '-o', name + '.o'], work)
            result = link_and_run(clang, work, name, [name + '.o'], count, stdout)
            print(f'PASS signed arm64 Mach-O: {name}; return {result.returncode}, '
                  f'stdout {result.stdout!r}, empty stderr')
        return
    if args.pointer_difference:
        link_and_run(clang, work, 'probe', [], 0, b'')
        print(f'PASS signed arm64 Mach-O: {args.pointer_difference} pointer difference, full 64-bit result')
        return
    if args.dynamic_index is not None:
        expected = {-1: 19, 0: 91, 1: 57}[args.dynamic_index]
    else:
        expected = 19 if args.negative_offset else 91 if args.other_pointer else 73
    link_and_run(clang, work, 'probe', [], expected, b'')
    case = 'packed nested calls' if args.mixed else 'direct call'
    if args.dynamic_index is not None:
        case += f', runtime index {args.dynamic_index:+d}'
    print(f'PASS signed arm64 Mach-O: {case}; exit {expected}, empty output')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        sys.exit(f'FAIL: {exc}')
