#!/usr/bin/env python3
"""Build and exercise a two-translation-unit EM44W macOS console program."""
import argparse
from pathlib import Path
import sys

from run import require, run

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--mcg', type=Path)
    mode.add_argument('--driver', action='store_true', help='use staged ack -mosxarm64')
    parser.add_argument('--optimize', action='store_true', help='enable ACK -O in driver mode')
    args = parser.parse_args()
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=False)
    run([sys.executable, HERE / 'build-macos.py', '--staging', args.staging.resolve(),
         '--work', work / 'build',
         *(['--driver'] if args.driver else ['--mcg', args.mcg.resolve()]),
         *(['--optimize'] if args.optimize else []),
         HERE / 'console-main.c', HERE / 'console-length.c'], work)
    exe = work / 'build/program'
    symbols = run(['/usr/bin/nm', str(exe)], work).stdout.splitlines()
    for symbol in (b'_ack_main', b'_console_length', b'_strlen'):
        require(any(line.split()[1:] == [b'T', symbol] for line in symbols),
                f'missing locally defined {symbol!r}')
    cases = [(('X=A',), ('ACK console',), 0, b'ACK console'),
             (('X=A',), ('',), 0, b''), ((), ('ACK console',), 42, b''),
             (('X=A',), (), 42, b'')]
    for env, argv, status, stdout in cases:
        result = run(['/usr/bin/env', '-i', *env, exe, *argv], work, status)
        require(result.stdout == stdout and result.stderr == b'', f'unexpected output: {result}')
    result = run(['/bin/sh', '-c', 'exec /usr/bin/env -i X=A "$1" "ACK console" 1>&-',
                  'closed-stdout', exe], work, 43)
    require(not (result.stdout or result.stderr), 'unexpected output from closed-stdout control')
    print(f'PASS native multi-file ACK console, stdout and startup controls: {exe}')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError) as exc:
        sys.exit(f'FAIL: {exc}')
