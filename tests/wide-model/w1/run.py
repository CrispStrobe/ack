#!/usr/bin/env python3
"""Check ACK's 4/8 EM boundary; optionally lower, link and run the W1 subset."""
import argparse
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HELLO = 'hello EM44W\n'


def run(cmd, work, env, expected=0):
    print('+', shlex.join(map(str, cmd)), flush=True)
    proc = subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True,
                          timeout=180)
    print(f'  exit={proc.returncode} stdout={proc.stdout!r} stderr={proc.stderr!r}',
          flush=True)
    require(proc.returncode == expected, f'expected exit {expected}')
    return proc


def require(condition, error):
    if not condition:
        raise RuntimeError(error)


def frontend(work, staging, env):
    def ack(*args, expected=0):
        return run([staging / 'bin/ack', '-mem44', '-c.k', *args], work, env, expected)

    for width, options in [(4, []), (8, ['-Vl8.8p8.8'])]:
        for unit in ('hello', 'message'):
            stem = f'{unit}.{width}'
            ack(*options, f'-DW1_POINTER_BYTES={width}', HERE / f'{unit}.c',
                '-o', f'{stem}.k')
            em = run([staging / 'lib/ack/em_decode', f'{stem}.k'], work, env).stdout
            (work / f'{stem}.em').write_text(em)
            lines = [line.strip() for line in em.splitlines()]
            expected = [f'mes 2,4,{width}']
            if unit == 'hello':
                expected += ['cal $w1_message', f'lfr {width}', f'asp {width+4}']
            else:
                expected += ['con w1_bytes+1', f'ads {width}', f'ret {width}']
            require(all(line in lines for line in expected), f'{stem} missing {expected}')
    wrong = ack('-DW1_POINTER_BYTES=8', HERE / 'message.c', '-o', 'wrong.k', expected=1)
    require('line 2: array size is negative' in wrong.stderr,
            'wrong C width failed for an unrelated reason')
    refusal = run([staging / 'lib/ack/em_ass', '-o', 'wide.out', 'hello.8.k',
                   'message.8.k'], work, env, expected=1)
    require('Illegal pointer size' in refusal.stderr, 'unexpected em_ass failure')
    print('PASS C→compact EM 4/4 and 4/8; legacy em_ass refused 4/8')

    ack('-Vl8.8p8.8', HERE / 'varargs.c', '-o', 'varargs.8.k')
    em = run([staging / 'lib/ack/em_decode', 'varargs.8.k'], work, env).stdout
    (work / 'varargs.8.em').write_text(em)
    require(em.splitlines()[0].strip() == 'mes 2,4,8' and
            re.search(r'pro \$w1_mixed,\d+\s+mes 9,8\b', em) and
            re.search(r'cal \$w1_mixed\s+asp 24\b', em),
            'expected 8 formal bytes and 24 bytes at the mixed call site')
    # This fixture emits exactly two 8I8 constants, both for va_arg(char *):
    # advance the cursor by 8 and subtract 8 to load from its old address.
    wrong, count = re.subn(r'(?m)^([ \t]*rom )8I8$', r'\g<1>4I8', em)
    require(count == 2, 'expected two pointer-stride constants')
    (work / 'varargs-wrong-stride.em').write_text(wrong)


def native(args, work, env):
    def lower(unit, output, *flags, expected=0):
        return run([sys.executable, HERE / 'lower.py', *flags, f'{unit}.em', output],
                   work, env, expected)

    lower('hello.8', 'hello.s')
    lower('message.8', 'message.s')
    lower('message.8', 'truncated.s', '--truncate')
    good_asm = (work / 'message.s').read_text()
    bad_asm = (work / 'truncated.s').read_text()
    require(good_asm.count('ldr x9, [x9]') == 2 and
            good_asm.replace('ldr x9, [x9]', 'ldr w9, [x9]', 1) == bad_asm,
            'negative control must narrow only the pointer-slot load')
    require('expected mes 2,4,8' in lower('message.4', 'rejected.s', expected=1).stderr,
            'lowerer must reject narrow input explicitly')
    (work / 'wrong-op.em').write_text((work / 'message.8.em').read_text()
                                      .replace('ads 8', 'ads 4'))
    require('unsupported instruction' in lower('wrong-op', 'rejected.s', expected=1).stderr,
            'lowerer must reject instructions outside the subset')
    cc = shlex.split(args.cc)
    for name, source in [('hello', 'hello.s'), ('message', 'message.s'),
                         ('truncated', 'truncated.s')]:
        run([*cc, '-c', source, '-o', f'{name}.o'], work, env)
    for name in ('message', 'truncated'):
        reloc = run([args.readelf, '-Wr', f'{name}.o'], work, env).stdout
        require(re.search(r'R_AARCH64_ABS64\s+[0-9a-f]+\s+w1_bytes\s+\+\s+1\b',
                          reloc) is not None,
                f'{name} lacks ELF ABS64 relocation with symbol and addend')
        run([args.ar, 'rcs', f'lib{name}.a', f'{name}.o'], work, env)
        run([*cc, '-nostdlib', '-static', '-no-pie', '-Wl,--image-base=0x100000000',
             'start.o', 'hello.o', f'lib{name}.a', '-o', f'{name}.elf'], work, env)
        symbols = run([args.readelf, '-Ws', f'{name}.elf'], work, env).stdout
        addresses = {}
        for symbol in ('w1_bytes', 'w1_slot'):
            match = re.search(rf'^\s*\d+:\s+([0-9a-f]+)\s+.*\s{symbol}$', symbols, re.M)
            if match is None:
                raise RuntimeError(f'{symbol} missing from linked image')
            addresses[symbol] = int(match[1], 16)
            require(addresses[symbol] >= 1 << 32, f'{symbol} not above 4 GiB')
        data = run([args.readelf, '-x', '.data', f'{name}.elf'], work, env).stdout
        slot = re.search(rf'^\s*0x{addresses["w1_slot"]:x}\s+(\w{{8}})\s+(\w{{8}})',
                         data, re.M)
        require(slot is not None and
                bytes.fromhex(slot[1] + slot[2]) == (addresses['w1_bytes'] + 1).to_bytes(8, 'little'),
                f'{name}: linked pointer slot does not contain the full symbol plus addend')
    print('PASS ELF64 link: archive extraction and full-width relocated slot (not execution)')
    if args.link_only:
        return
    qemu = shlex.split(args.qemu)
    good = run([*qemu, './message.elf'], work, env, expected=len(HELLO))
    require(good.stdout == HELLO and not good.stderr, 'wrong native output')
    bad = run([*qemu, './truncated.elf'], work, env, expected=242)  # Linux -EFAULT & 255
    require(not bad.stdout and not bad.stderr, 'truncated pointer unexpectedly produced output')
    print('PASS qemu-aarch64: high pointer used; low-32-bit-only load rejected')


def varargs_native(args, work, env):
    cc = shlex.split(args.cc)
    for unit in ('varargs.8', 'varargs-wrong-stride'):
        run([sys.executable, HERE / 'lower.py', f'{unit}.em', f'{unit}.s'], work, env)
    asm = (work / 'varargs.8.s').read_text()
    load = 'ldr x2, [sp, #32]'  # varied pointer is third AAPCS64 GP argument
    require(asm.count(load) == 1, 'missing unique varied-pointer register load')
    (work / 'varargs-truncated.s').write_text(asm.replace(load, 'ldr w2, [sp, #32]'))

    cases = [('varargs.8', 0), ('varargs-wrong-stride', 1), ('varargs-truncated', 1)]
    for unit, expected in cases:
        run([*cc, '-c', f'{unit}.s', '-o', f'{unit}.o'], work, env)
        run([*cc, '-nostdlib', '-static', '-no-pie', '-Wl,--image-base=0x100000000',
             'start.o', f'{unit}.o', '-o', f'{unit}.elf'], work, env)
        symbols = run([args.readelf, '-Ws', f'{unit}.elf'], work, env).stdout
        match = re.search(r'^\s*\d+:\s+([0-9a-f]+)\s+.*\sw1_vararg_bytes$', symbols, re.M)
        require(match is not None and int(match[1], 16) >= 1 << 32,
                'varargs pointer target not above 4 GiB')
        if not args.link_only:
            proc = run([*shlex.split(args.qemu), f'./{unit}.elf'], work, env, expected)
            require(not proc.stdout and not proc.stderr, 'unexpected varargs output')
    if not args.link_only:
        print('PASS qemu-aarch64: mixed varargs; wrong cursor stride and truncation detected')


def printf_frontend(work, staging, env):
    libc = HERE.parents[2] / 'lang/cem/libcc.ansi'
    sources = [HERE / f'{unit}.c' for unit in ('printf-call', 'printf-fields', 'icompute-call')]
    sources += [libc / f'{unit}.c' for unit in (
        'core/printf/printf', 'core/printf/doprnt', 'core/printf/icompute',
        'core/printf/vfputc', 'sys/stdio/flushbuf', 'sys/stdio/stdout')]
    for source in sources:
        stem = source.stem
        run([staging / 'bin/ack', '-mem44', '-c.k', '-Vl8.8p8.8',
             '-DACKCONF_WANT_STDIO_FLOAT=0', '-DACKCONF_WANT_STDIO_BUFFERING=0',
             source, '-o', f'{stem}.k'], work, env)
        em = run([staging / 'lib/ack/em_decode', f'{stem}.k'], work, env).stdout
        require(em.splitlines()[0].strip() == 'mes 2,4,8', f'{stem} is not wide EM')
        (work / f'{stem}.em').write_text(em)
    require(re.search(r'cal \$printf\s+asp 24\b', (work / 'printf-call.em').read_text()),
            'expected 24 bytes at the printf call site')
    require(re.search(r'cal \$_vfprintf\s+asp 16\s+lfr 4\b',
                      (work / 'printf.em').read_text()),
            'expected the ACK wrapper to forward two pointers and return an int')


def printf_high_symbols(args, work, env, name, *extra):
    symbols = run([args.readelf, '-Ws', f'{name}.elf'], work, env).stdout
    for sym in ('w1_printf_format', 'w1_printf_bytes', '__stdout', '_vfprintf_putc',
                '_doprnt_put', '_vfprintf_stream', *extra):
        match = re.search(rf'^\s*\d+:\s+([0-9a-f]+)\s+.*\s{sym}$', symbols, re.M)
        require(match and int(match[1], 16) >= 1 << 32, f'{sym} not above 4 GiB')


def icompute_native(args, work, env):
    cc = shlex.split(args.cc)
    em = (work / 'icompute.em').read_text()
    edge = ' lol 20\n loc 1\n cmi 4\n zgt *3\n'  # nrdigits > 1
    require(em.count(edge) == 1, 'expected unique precision recursion edge')
    (work / 'icompute-bad-precision.em').write_text(em.replace(edge, edge.replace('loc 1', 'loc 3')))
    for unit in ('icompute', 'icompute-call', 'icompute-bad-precision'):
        run([sys.executable, HERE / 'lower.py', f'{unit}.em', f'{unit}.s'], work, env)
        run([*cc, '-c', f'{unit}.s', '-o', f'{unit}.o'], work, env)
    for unit, expected, output in (
        ('icompute', 22, '137f123456789abcdef000'), ('icompute-bad-precision', 91, ''),
    ):
        run([*cc, '-nostdlib', '-static', '-no-pie', '-Wl,--image-base=0x100000000',
             'start.o', 'icompute-call.o', f'{unit}.o', '-o', f'{unit}.elf'], work, env)
        symbols = run([args.readelf, '-Ws', f'{unit}.elf'], work, env).stdout
        for sym in ('w1_digits', '_i_compute'):
            match = re.search(rf'^\s*\d+:\s+([0-9a-f]+)\s+.*\s{sym}$', symbols, re.M)
            require(match and int(match[1], 16) >= 1 << 32, f'{sym} not above 4 GiB')
        if not args.link_only:
            proc = run([*shlex.split(args.qemu), f'./{unit}.elf'], work, env, expected)
            require(proc.stdout == output and not proc.stderr, 'wrong _i_compute output')
    if not args.link_only:
        print('PASS qemu-aarch64: actual ACK _i_compute dependency (not the W1 gate)')


def printf_native(args, work, env):
    cc = shlex.split(args.cc)

    def lower(unit):
        run([sys.executable, HERE / 'lower.py', f'{unit}.em', f'{unit}.s'], work, env)

    for unit in ('printf', 'printf-call', 'stdout'):
        lower(unit)
    wrapper = (work / 'printf.em').read_text()
    require(wrapper.count('adp 8\n') == 1, 'missing unique va_start adjustment')
    (work / 'printf-bad-start.em').write_text(wrapper.replace('adp 8\n', 'adp 12\n'))
    lower('printf-bad-start')
    caller = (work / 'printf-call.s').read_text()
    load = 'ldr x2, [sp, #32]'
    require(caller.count(load) == 1, 'missing unique printf varied-pointer load')
    (work / 'printf-bad-pointer.s').write_text(caller.replace(load, 'ldr w2, [sp, #32]'))
    for unit in ('printf', 'printf-bad-start', 'printf-call', 'printf-bad-pointer', 'stdout'):
        run([*cc, '-c', f'{unit}.s', '-o', f'{unit}.o'], work, env)
    run([*cc, '-c', HERE / 'printf-sink.S', '-o', 'printf-diagnostic.o'], work, env)

    cases = [('printf-forward', 'printf-call', 'printf', 37),
             ('printf-wrong-start', 'printf-call', 'printf-bad-start', 72),
             ('printf-truncated', 'printf-bad-pointer', 'printf', 73)]
    for name, caller, wrapper, expected in cases:
        run([*cc, '-nostdlib', '-static', '-no-pie', '-Wl,--image-base=0x100000000',
             'start.o', f'{caller}.o', f'{wrapper}.o', 'stdout.o',
             'printf-diagnostic.o', '-o', f'{name}.elf'], work, env)
        printf_high_symbols(args, work, env, name)
        if not args.link_only:
            proc = run([*shlex.split(args.qemu), f'./{name}.elf'], work, env, expected)
            require(not proc.stdout and not proc.stderr, 'forwarding diagnostic must not print')
    if not args.link_only:
        print('PASS qemu-aarch64: ACK printf forwarding DIAGNOSTIC ONLY (not the W1 gate)')


def printf_stream_native(args, work, env):
    cc = shlex.split(args.cc)
    stdout = (work / 'stdout.em').read_text()
    require(stdout.count('con 1\n') == 1, 'expected a unique stdout fd initializer')
    (work / 'stdout-bad-fd.em').write_text(stdout.replace('con 1\n', 'con 65535\n'))
    for unit in ('vfputc', 'flushbuf', 'stdout-bad-fd'):
        run([sys.executable, HERE / 'lower.py', f'{unit}.em', f'{unit}.s'], work, env)
        run([*cc, '-c', f'{unit}.s', '-o', f'{unit}.o'], work, env)
    flush = (work / 'flushbuf.em').read_text()
    require(flush.count(' bra *6\n') == 1, 'missing unique flushbuf forward edge')
    for name, replacement, error in (
        ('bad-join', ' loc 0\n bra *3\n', 'branch stack mismatch'),
        ('back-edge', ' bra *7\n', 'backward branch not supported'),
    ):
        (work / f'{name}.em').write_text(flush.replace(' bra *6\n', replacement))
        proc = run([sys.executable, HERE / 'lower.py', f'{name}.em', f'{name}.s'],
                   work, env, expected=1)
        require(error in proc.stderr, f'{name}: wrong refusal')
    run([*cc, '-c', HERE / 'write.s', '-o', 'write.o'], work, env)
    run([*cc, '-DW1_REAL_STREAM', '-c', HERE / 'printf-sink.S',
         '-o', 'printf-stream-diagnostic.o'], work, env)

    for name, data, expected, output in (
        ('printf-stream', 'stdout', 37, 'w'),
        ('printf-stream-bad-fd', 'stdout-bad-fd', 77, ''),
    ):
        run([*cc, '-nostdlib', '-static', '-no-pie', '-Wl,--image-base=0x100000000',
             'start.o', 'printf-call.o', 'printf.o', f'{data}.o', 'vfputc.o',
             'flushbuf.o', 'write.o', 'printf-stream-diagnostic.o', '-o', f'{name}.elf'], work, env)
        printf_high_symbols(args, work, env, name)
        if not args.link_only:
            proc = run([*shlex.split(args.qemu), f'./{name}.elf'], work, env, expected)
            require(proc.stdout == output and not proc.stderr, 'wrong stream diagnostic output')
    if not args.link_only:
        print('PASS qemu-aarch64: actual ACK unbuffered output via DIAGNOSTIC (not the W1 gate)')


def printf_formatter_native(args, work, env):
    cc = shlex.split(args.cc)
    for unit in ('doprnt', 'printf-fields'):
        run([sys.executable, HERE / 'lower.py', f'{unit}.em', f'{unit}.s'], work, env)
        run([*cc, '-c', f'{unit}.s', '-o', f'{unit}.o'], work, env)

    em = (work / 'doprnt.em').read_text()
    edge = '7\n bra *4\n3\n'  # put_n/put_s loop back-edge
    require(edge in em, 'missing output loop back-edge')
    (work / 'doprnt-bad-loop.em').write_text(em.replace(edge, '7\n loc 0\n bra *4\n3\n', 1))
    rejected = run([sys.executable, HERE / 'lower.py', 'doprnt-bad-loop.em',
                    'doprnt-bad-loop.s'], work, env, expected=1)
    require('branch stack mismatch' in rejected.stderr, 'invalid formatter loop was not diagnosed')

    # Archive only the separately lowered ACK runtime modules; write.o is
    # the handwritten Linux syscall bridge, not part of this runtime slice.
    for library, stdout in (('libw1stdio.a', 'stdout'), ('libw1stdio-bad-fd.a', 'stdout-bad-fd')):
        run([args.ar, 'rcs', library, 'printf.o', 'doprnt.o', f'{stdout}.o',
             'vfputc.o', 'flushbuf.o'], work, env)
    for name, caller, library, extra, expected, output in (
        ('printf-real', 'printf-call', 'libw1stdio.a', [], 12, '137 wide 42\n'),
        ('printf-real-fields', 'printf-fields', 'libw1stdio.a', ['libmessage.a'],
         12, 'hello EM44W\n-0137 wi -1\n'),
        ('printf-real-bad-fd', 'printf-call', 'libw1stdio-bad-fd.a', [], 255, ''),
    ):
        # No diagnostic sink or host libc in this closure.
        run([*cc, '-nostdlib', '-static', '-no-pie', '-Wl,--image-base=0x100000000',
             'start.o', f'{caller}.o', library, *extra, 'write.o', '-o', f'{name}.elf'], work, env)
        hello_symbols = ('w1_bytes', 'w1_slot') if extra else ()
        printf_high_symbols(args, work, env, name, '_vfprintf', *hello_symbols)
        if not args.link_only:
            proc = run([*shlex.split(args.qemu), f'./{name}.elf'], work, env, expected)
            require(proc.stdout == output and not proc.stderr, 'wrong real ACK printf output')
    if not args.link_only:
        print('PASS qemu-aarch64: real ACK printf with exact formatted output (W1 printf gate)')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True, help='new artifact directory')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--native', action='store_true')
    mode.add_argument('--link-only', action='store_true')
    parser.add_argument('--cc', default='clang --target=aarch64-linux-gnu -fuse-ld=lld')
    parser.add_argument('--ar', default='llvm-ar')
    parser.add_argument('--readelf', default='llvm-readelf')
    parser.add_argument('--qemu', default='qemu-aarch64')
    args = parser.parse_args()
    staging = args.staging.resolve()
    work = args.work.resolve()
    try:
        work.mkdir(parents=True)
        env = dict(os.environ, ACKDIR=str(staging), TMPDIR=str(work), LC_ALL='C')
        frontend(work, staging, env)
        printf_frontend(work, staging, env)
        if args.native or args.link_only:
            # Assemble once for the independent probe ELFs.
            run([*shlex.split(args.cc), '-c', HERE / 'start.s', '-o', 'start.o'], work, env)
            icompute_native(args, work, env)
            printf_native(args, work, env)
            printf_stream_native(args, work, env)
            varargs_native(args, work, env)
            native(args, work, env)
            printf_formatter_native(args, work, env)
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f'FAIL: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
