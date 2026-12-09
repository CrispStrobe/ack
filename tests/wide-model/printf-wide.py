#!/usr/bin/env python3
"""Run the ACK-origin integer printf closure with the W1 AArch64 lowerer."""
import argparse
import hashlib
import importlib.util
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys

HERE = Path(__file__).resolve().parent
LIBC = HERE.parents[1] / 'lang/cem/libcc.ansi'
EXPECTED = b'-17|17375808098319191535|51\n23|0x812345672468ace0|-72\n'
UNITS = ['core/printf/printf', 'core/printf/doprnt', 'core/printf/vfputc',
         'sys/stdio/flushbuf', 'sys/stdio/stdout']
W1_LOWER_SHA256 = '495396c6279b76ffb52bf1210a5b21c1d70231edeb8d3a6b25bd8b302173f214'


def require(ok, detail):
    if not ok:
        raise RuntimeError(detail)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--cemcom', type=Path, help='use this cemcom in a private stage overlay')
    parser.add_argument('--w1', type=Path, required=True, help='W1 tests/wide-model/w1 directory')
    parser.add_argument('--work', type=Path, required=True, help='new artifact directory')
    parser.add_argument('--model', choices=('lp64', 'lp64-full', 'llp64'), required=True)
    parser.add_argument('--formatter', type=Path, help='alternate doprnt.c for baseline replay')
    parser.add_argument('--cc', default='clang --target=aarch64-linux-gnu -fuse-ld=lld')
    parser.add_argument('--ld', help='direct ELF linker command, e.g. zig ld.lld')
    parser.add_argument('--readelf', default='llvm-readelf')
    parser.add_argument('--qemu', default='qemu-aarch64')
    parser.add_argument('--link-only', action='store_true')
    args = parser.parse_args()
    work, stage, w1 = (p.resolve() for p in (args.work, args.staging, args.w1))
    work.mkdir(parents=True)
    if args.cemcom:
        base, stage = stage, work / 'stage'
        (stage / 'lib/ack').mkdir(parents=True)
        for name in ('bin', 'share'):
            (stage / name).symlink_to(base / name, target_is_directory=True)
        for tool in (base / 'lib/ack').iterdir():
            target = args.cemcom.resolve() if tool.name == 'em_cemcom.ansi' else tool
            (stage / 'lib/ack' / tool.name).symlink_to(target)
    env = dict(os.environ, ACKDIR=str(stage), TMPDIR=str(work), LC_ALL='C')
    env.pop('ACKFE', None)
    full = args.model != 'lp64'
    llp64 = args.model == 'llp64'

    def run(label, *command):
        print('+', shlex.join(map(str, command)), flush=True)
        proc = subprocess.run(command, cwd=work, env=env, capture_output=True, timeout=180)
        (work / f'{label}.stdout').write_bytes(proc.stdout)
        (work / f'{label}.stderr').write_bytes(proc.stderr)
        require(proc.returncode == 0, f'{label}: exit {proc.returncode}\n'
                f'stdout={proc.stdout!r}\nstderr={proc.stderr!r}')
        return proc

    def teach_lowerer():
        source = w1 / 'lower.py'
        require(hashlib.sha256(source.read_bytes()).hexdigest() == W1_LOWER_SHA256,
                'expected the W1 lower.py from 1a6511483 or e723dbb72')
        local_lowerer = work / 'lower.py'
        run('lowerer-patch', 'patch', '-s', '-i', HERE / 'printf-wide-lower.patch',
            '-o', local_lowerer, source)
        spec = importlib.util.spec_from_file_location('w1_lower', local_lowerer)
        lowerer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(lowerer)
        # Unlike the W1 driver override, the W4 descriptors align CPP with C:
        # write has a 64-bit size_t argument and a 64-bit ssize_t result.
        lowerer.CALLS['write'] = ((4, 8, 8), 8)
        if full:
            lowerer.CALLS.update({
                'gnum': ((8, 8, 8), 8), 'o_prefix': ((4, 8, 4), 8),
                'o_upper': ((8, 8), 0), 'o_print': ((8, 4, 8, 4, 4, 4), 8),
                '_i_compute': ((4 if llp64 else 8, 4, 8, 4), 8),
                '_ll_compute': ((8, 4, 8, 4), 8),
            })
        return lowerer

    desc = HERE / ('c-llp64.descr' if llp64 else 'c-lp64.descr')
    flags = ['-DACKCONF_WANT_STDIO_FLOAT=0', '-DACKCONF_WANT_STDIO_BUFFERING=0']
    if args.model == 'lp64-full':
        flags += ['-D_EM_LLSIZE=8', '-Vq8.8']
    cc = shlex.split(args.cc)
    tools = stage / 'lib/ack'
    units = [HERE / 'printf-wide.c', *(LIBC / (unit + '.c') for unit in UNITS)]
    if full:
        units.append(LIBC / 'core/printf/icompute.c')
    for source in units:
        name = source.stem
        if name == 'doprnt' and args.formatter:
            source = args.formatter.resolve()
        run(name + '-compile', stage / 'bin/ack', f'-m{desc}', '-c.k',
            f'-I{LIBC / "headers"}', f'-I{LIBC / "core/printf"}',
            *flags, source, '-o', name + '.k')
        text = run(name + '-decode', tools / 'em_decode', name + '.k').stdout.decode()
        require(text.splitlines()[0].strip() == 'mes 2,4,8', f'{name}: expected 4/8 EM')
        (work / f'{name}.em').write_text(text)
    calls = (work / 'printf-wide.em').read_text()
    require(len(re.findall(r'cal \$printf\s+asp 24\b', calls)) == 2,
            'both calls must pass exactly 24 bytes of packed EM arguments')
    print(f'PASS ACK {args.model} emission (compile-only control)', flush=True)

    lowerer = teach_lowerer()
    objects = []
    for source in units:
        name = source.stem
        try:
            assembly = lowerer.lower((work / f'{name}.em').read_text())
        except ValueError as exc:
            raise RuntimeError(f'{name}: W1 lowering refused: {exc}') from exc
        (work / f'{name}.s').write_text(assembly)
        run(name + '-assemble', *cc, '-c', name + '.s', '-o', name + '.o')
        objects.append(name + '.o')
    for source in (w1 / 'start.s', HERE / 'printf-wide-write.s'):
        name = source.stem + '.o'
        run(name + '-assemble', *cc, '-c', source, '-o', name)
        objects.append(name)
    elf = 'printf-wide.elf'
    link = ([*shlex.split(args.ld), '-static', '--image-base=0x100000000'] if args.ld else
            [*cc, '-nostdlib', '-static', '-no-pie', '-Wl,--image-base=0x100000000'])
    run('link', *link, *objects, '-o', elf)
    symbols = run('symbols', args.readelf, '-Ws', elf).stdout.decode()
    for name in ('printf', '_vfprintf', '_vfprintf_putc', '__stdout', '__flushbuf'):
        match = re.search(rf'^\s*\d+:\s+([0-9a-f]+)\s+.*\s{re.escape(name)}$', symbols, re.M)
        require(match and int(match[1], 16) >= 1 << 32, f'{name} not above 4 GiB')
    print(f'PASS ACK-origin {args.model} AArch64 closure linked without host libc', flush=True)
    if args.link_only:
        return
    proc = run('guest', *shlex.split(args.qemu), './' + elf)
    require(proc.stdout == EXPECTED and not proc.stderr,
            f'wrong formatted stdout/stderr: {proc.stdout!r} / {proc.stderr!r}')
    print(f'PASS ACK-origin {args.model} AArch64 guest: {proc.stdout!r}, exit=0, stderr empty')


if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        sys.exit(f'FAIL: {exc}')
