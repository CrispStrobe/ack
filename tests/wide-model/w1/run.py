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
                         ('truncated', 'truncated.s'), ('start', HERE / 'start.s')]:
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
        if args.native or args.link_only:
            native(args, work, env)
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f'FAIL: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
