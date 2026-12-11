#!/usr/bin/env python3
"""Build and exercise a two-translation-unit EM44W macOS console program."""
import argparse
from pathlib import Path
import subprocess
import sys

from run import require, run

HERE = Path(__file__).resolve().parent


def check_formatted_output(stage, opt, work):
    ack = ['/usr/bin/env', f'ACKDIR={stage}', stage / 'bin/ack', '-mosxarm64', *opt]
    formatted = work / 'printf-probe'
    run([*ack, HERE / 'console-printf.c', '-o', formatted], work)
    run(['/usr/bin/codesign', '--verify', '--strict', formatted], work)
    symbols = run(['/usr/bin/nm', '-P', str(formatted)], work).stdout.splitlines()
    for symbol in (b'_printf', b'_fprintf', b'_vfprintf', b'__vfprintf', b'__vfprintf_putc'):
        require(any(line.split()[:2] == [symbol, b'T'] for line in symbols),
                f'missing ACK formatter symbol {symbol!r}')
    result = run([formatted, 'abcdef'], work)
    require(result.stdout == b'-17|abc   |a5|%\n' and result.stderr == b'err:-4294967297\n',
            f'unexpected formatted output: {result}')
    result = run(['/bin/sh', '-c', 'exec "$1" abcdef 1>&-', 'closed-stdout', formatted], work, 21)
    require(not (result.stdout or result.stderr), 'unexpected closed-stdout formatter output')

    wide = work / 'printf-wide'
    run([*ack, HERE.parent / 'printf-wide.c', '-o', wide], work)
    result = run([wide], work)
    require(result.stdout == b'-17|17375808098319191535|51\n23|0x812345672468ace0|-72\n'
            and not result.stderr, f'unexpected wide formatted output: {result}')
    print('PASS ACK printf/fprintf: exact output, counts, wide arguments and stream failure')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--mcg', type=Path)
    mode.add_argument('--driver', action='store_true', help='use staged ack -mosxarm64')
    mode.add_argument('--installed', action='store_true', help='link directly with staged ack -mosxarm64')
    parser.add_argument('--optimize', action='store_true', help='enable ACK -O in driver mode')
    args = parser.parse_args()
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=False)
    sources = [HERE / 'console-main.c', HERE / 'console-length.c']
    stage = args.staging.resolve()
    opt = ['-O'] if args.optimize else []
    if args.installed:
        exe = work / 'native program'
        run(['/usr/bin/env', f'ACKDIR={stage}', stage / 'bin/ack', '-mosxarm64',
             *opt, *sources, '-o', exe], work)
        run(['/usr/bin/codesign', '--verify', '--strict', exe], work)
        libc = work / 'libc-probe'
        run(['/usr/bin/env', f'ACKDIR={stage}', stage / 'bin/ack', '-mosxarm64',
             *opt, HERE / 'console-libc.c', '-o', libc], work)
        run(['/usr/bin/codesign', '--verify', '--strict', libc], work)
        symbols = run(['/usr/bin/nm', '-P', str(libc)], work).stdout.splitlines()
        for symbol in (b'_strlen', b'_memcpy', b'_memmove', b'_memcmp'):
            require(any(line.split()[:2] == [symbol, b'T'] for line in symbols),
                    f'missing ACK libc definition {symbol!r}')
        for argv, status in ((['abc'], 0), (['ab'], 20), ([], 20)):
            result = run([libc, *argv], work, status)
            require(not (result.stdout or result.stderr), 'unexpected output from libc probe')
        puts = work / 'puts-probe'
        run(['/usr/bin/env', f'ACKDIR={stage}', stage / 'bin/ack', '-mosxarm64',
             *opt, HERE / 'console-puts.c', '-o', puts], work)
        run(['/usr/bin/codesign', '--verify', '--strict', puts], work)
        symbols = run(['/usr/bin/nm', '-P', str(puts)], work).stdout.splitlines()
        for symbol in (b'_puts', b'___flushbuf'):
            require(any(line.split()[:2] == [symbol, b'T'] for line in symbols),
                    f'missing private-ABI {symbol!r} in puts probe')
        for argv, status, stdout in ((['ACK console'], 0, b'ACK console\n'),
                                     ([''], 0, b'\n'), ([], 20, b'')):
            result = run([puts, *argv], work, status)
            require(result.stdout == stdout and not result.stderr, f'unexpected puts output: {result}')
        for text in ('ACK console', ''):
            result = run(['/bin/sh', '-c', 'exec "$1" "$2" 1>&-', 'closed-stdout', puts, text], work, 21)
            require(not (result.stdout or result.stderr), 'unexpected closed-stdout puts output')
        stream = work / 'stream-probe'
        run(['/usr/bin/env', f'ACKDIR={stage}', stage / 'bin/ack', '-mosxarm64',
             *opt, HERE / 'console-stream.c', '-o', stream], work)
        run(['/usr/bin/codesign', '--verify', '--strict', stream], work)
        symbols = run(['/usr/bin/nm', '-P', str(stream)], work).stdout.splitlines()
        for symbol in (b'_fputs', b'_fputc', b'_ferror', b'_clearerr', b'___flushbuf'):
            require(any(line.split()[:2] == [symbol, b'T'] for line in symbols),
                    f'missing private-ABI {symbol!r} in stream probe')
        for symbol in (b'___stdout', b'___stderr'):
            require(any(line.split()[:2] == [symbol, b'D'] for line in symbols),
                    f'missing ACK stream object {symbol!r}')
        result = run([stream], work)
        require(result.stdout == b'out:\x80\0\n' and result.stderr == b'err:\n',
                f'unexpected stream output: {result}')
        result = run(['/bin/sh', '-c', 'exec "$1" closed 1>&-', 'closed-stdout', stream], work)
        require(result.stdout == b'' and result.stderr == b'stderr still works\n',
                f'unexpected closed-stream error behavior: {result}')
        check_formatted_output(stage, opt, work)
        for name, prototype, call, diagnostic in (
                ('getchar', 'int getchar(void);', 'getchar()', b'no ACK ABI bridge for: _getchar'),
                ('write', 'long write(int, const void *, unsigned long);',
                 'write(1, argv[0], 1)', b'use w5_darwin_write, not native write')):
            source = work / f'refuse-{name}.c'
            source.write_text(f'{prototype}\nint main(int argc, char **argv) {{ return {call}; }}\n')
            output = work / f'refuse-{name}'
            result = subprocess.run(['/usr/bin/env', f'ACKDIR={stage}', stage / 'bin/ack',
                                     '-mosxarm64', source, '-o', output], cwd=work,
                                    capture_output=True, timeout=120)
            require(result.returncode != 0 and diagnostic in result.stderr and not output.exists(),
                    f'expected refusal for {name}: {result}')
    else:
        run([sys.executable, HERE / 'build-macos.py', '--staging', stage,
             '--work', work / 'build',
             *(['--driver'] if args.driver else ['--mcg', args.mcg.resolve()]),
             *(['--optimize'] if opt else []), *sources], work)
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
