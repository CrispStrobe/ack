#!/usr/bin/env python3
"""Experimental ACK C-to-Mach-O build with the host Apple tools."""
import argparse
from pathlib import Path
import platform
import subprocess
import sys

from darwin import DARWIN, macho_syntax
from run import require, run

HERE = Path(__file__).resolve().parent
HEADERS = HERE.parents[2] / 'lang/cem/libcc.ansi/headers'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--mcg', type=Path)
    mode.add_argument('--driver', action='store_true',
                      help='compile with the staged ack -mosxarm64 target instead of direct mcg')
    parser.add_argument('--optimize', action='store_true', help='enable ACK -O in driver mode')
    parser.add_argument('--work', type=Path, required=True, help='new directory for objects and program')
    parser.add_argument('sources', type=Path, nargs='+', help='C inputs defining exactly one main in total')
    args = parser.parse_args()
    require(platform.system() == 'Darwin' and platform.machine() == 'arm64', 'requires Apple Silicon macOS')
    require(not args.optimize or args.driver, '--optimize requires --driver')
    stage, work = args.staging.resolve(), args.work.resolve()
    sources = [p.resolve() for p in args.sources]
    require(all(p.suffix == '.c' and p.is_file() for p in sources), 'expected existing .c inputs')
    work.mkdir(parents=True, exist_ok=False)
    clang = ['/usr/bin/clang', '-arch', 'arm64']
    objects = []
    for index, source in enumerate(sources):
        stem = f'unit-{index}'
        compact, asm, obj = (stem + ext for ext in ('.k', '.s', '.o'))
        raw = stem + '.ack.s'
        if args.driver:
            run(['/usr/bin/env', f'ACKDIR={stage}', stage / 'bin/ack', '-mosxarm64',
                 *(['-O'] if args.optimize else []), '-c.s', source, '-o', raw], work)
        else:
            run([stage / 'bin/ack', f'-m{HERE.parent / "c-lp64.descr"}', f'-I{HEADERS}',
                 '-Dmain=ack_main', '-c.k', source, '-o', compact], work)
            run([args.mcg.resolve(), '-o', raw, compact], work)
        (work / asm).write_text(macho_syntax((work / raw).read_text(), require_page_pairs=False))
        run([*clang, '-c', asm, '-o', obj], work)
        objects.append(obj)
    run([*clang, '-Wl,-no_fixup_chains', DARWIN / 'start-darwin.S', DARWIN / 'write-darwin.S',
         *objects, '-o', 'program'], work)
    run(['/usr/bin/codesign', '--force', '--sign', '-', 'program'], work)
    run(['/usr/bin/codesign', '--verify', '--strict', 'program'], work)
    print(work / 'program')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        sys.exit(f'FAIL: {exc}')
