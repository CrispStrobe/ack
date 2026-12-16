#!/usr/bin/env python3
"""Build and exercise a two-translation-unit EM44W macOS console program."""
import argparse
from contextlib import ExitStack
from pathlib import Path
import stat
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

    ll = work / 'long-long-probe'
    run([*ack, HERE / 'console-long-long.c', '-o', ll], work)
    run(['/usr/bin/codesign', '--verify', '--strict', ll], work)
    symbols = run(['/usr/bin/nm', '-P', ll], work).stdout.splitlines()
    for symbol in (b'__ll_compute', b'_strtoll', b'_strtoull'):
        require(any(line.split()[:2] == [symbol, b'T'] for line in symbols),
                f'missing ACK long long symbol {symbol!r}')
    result = run([ll], work)
    require(not (result.stdout or result.stderr), 'unexpected long long probe output')
    print('PASS ACK long long: LP64 types, packed varargs, scan counts, limits and overflow')

    floating = work / 'float-probe'
    link = run([*ack, HERE / 'console-float.c', '-o', floating], work)
    require(b'pointer not aligned' not in link.stderr, 'unused switch descriptor reached the linker')
    run(['/usr/bin/codesign', '--verify', '--strict', floating], work)
    symbols = run(['/usr/bin/nm', '-P', floating], work).stdout.splitlines()
    for symbol in (b'__f_print_decimal', b'_strtod', b'__doscan', b'_snprintf'):
        require(any(line.split()[:2] == [symbol, b'T'] for line in symbols),
                f'missing ACK ABI symbol {symbol!r}')
    result = run([floating], work)
    require(not (result.stdout or result.stderr), 'unexpected float probe output')
    result = subprocess.run([floating, 'stream'], cwd=work, input=b'2.75!',
                            capture_output=True, timeout=20)
    require((result.returncode, result.stdout, result.stderr) == (0, b'+2.75', b'2.8e+00'),
            f'unexpected float stream behavior: {result}')
    print('PASS ACK floating point: arithmetic, casts, calls, decimal stdio and strtod range')

    bounded = work / 'snprintf-probe'
    run([*ack, HERE / 'console-snprintf.c', '-o', bounded], work)
    run(['/usr/bin/codesign', '--verify', '--strict', bounded], work)
    symbols = run(['/usr/bin/nm', '-P', str(bounded)], work).stdout.splitlines()
    for symbol in (b'_snprintf', b'_vsnprintf'):
        require(any(line.split()[:2] == [symbol, b'T'] for line in symbols),
                f'missing ACK buffer formatter symbol {symbol!r}')
    result = run([bounded], work)
    require(not (result.stdout or result.stderr), 'unexpected buffer formatter output')
    print('PASS ACK snprintf/vsnprintf: zero size, truncation, guard bytes and embedded NUL')


def check_console_input(stage, opt, work):
    exe = work / 'input-probe'
    run(['/usr/bin/env', f'ACKDIR={stage}', stage / 'bin/ack', '-mosxarm64',
         *opt, HERE / 'console-input.c', '-o', exe], work)
    run(['/usr/bin/codesign', '--verify', '--strict', exe], work)
    symbols = run(['/usr/bin/nm', '-P', str(exe)], work).stdout.splitlines()
    for symbol in (b'_fgetc', b'_getchar', b'_feof', b'___fillbuf', b'_ack_darwin_read'):
        require(any(line.split()[:2] == [symbol, b'T'] for line in symbols),
                f'missing ACK input symbol {symbol!r}')
    imports = run(['/usr/bin/nm', '-u', str(exe)], work).stdout.splitlines()
    require(b'_read' in imports, 'input binary did not link the Darwin read bridge')
    data = b'\x80\0\xff'
    result = subprocess.run([exe], cwd=work, input=data, capture_output=True, timeout=20)
    require(result.returncode == 0 and not (result.stdout or result.stderr), f'pipe input: {result}')
    path = work / 'input.bin'
    path.write_bytes(data)
    with path.open('rb') as stdin:
        result = subprocess.run([exe], cwd=work, stdin=stdin, capture_output=True, timeout=20)
    require(result.returncode == 0 and not (result.stdout or result.stderr), f'file input: {result}')
    result = run(['/bin/sh', '-c', 'exec "$1" closed 0<&-', 'closed-stdin', exe], work)
    require(not (result.stdout or result.stderr), 'unexpected closed-stdin output')
    print('PASS ACK stdin: pipe, file, unsigned bytes, EOF and closed-descriptor error')


def check_block_io(stage, opt, work):
    exe = work / 'block-io-probe'
    run(['/usr/bin/env', f'ACKDIR={stage}', stage / 'bin/ack', '-mosxarm64',
         *opt, HERE / 'console-block-io.c', '-o', exe], work)
    run(['/usr/bin/codesign', '--verify', '--strict', exe], work)
    symbols = run(['/usr/bin/nm', '-P', str(exe)], work).stdout.splitlines()
    for symbol in (b'_fgets', b'_fread', b'_fwrite'):
        require(any(line.split()[:2] == [symbol, b'T'] for line in symbols),
                f'missing ACK stream symbol {symbol!r}')
    for cmd, data, status, stdout in (
            ([exe, 'lines'], b'abc\nz', 0, b''),
            ([exe], b'\x80\0\xff', 0, b'\x80\0'),
            (['/bin/sh', '-c', 'exec "$1" 1>&-', 'closed-stdout', exe],
             b'\x80\0\xff', 39, b'')):
        result = subprocess.run(cmd, cwd=work, input=data, capture_output=True, timeout=20)
        require(result.returncode == status and result.stdout == stdout and not result.stderr,
                f'unexpected block or line I/O: {result}')
    print('PASS ACK fgets/fread/fwrite: bounded lines, short elements, binary output and write failure')


def check_named_files(stage, opt, work):
    exe = work / 'file-probe'
    build = run(['/usr/bin/env', f'ACKDIR={stage}', stage / 'bin/ack', '-mosxarm64',
                 *opt, HERE / 'console-file.c', '-o', exe], work)
    require(b'alignment (4)' not in build.stderr, 'misaligned file stream table')
    run(['/usr/bin/codesign', '--verify', '--strict', exe], work)
    symbols = run(['/usr/bin/nm', '-P', str(exe)], work).stdout.splitlines()
    for symbol in (b'_fopen', b'_fclose', b'_fflush', b'_ack_darwin_open'):
        require(any(line.split()[:2] == [symbol, b'T'] for line in symbols),
                f'missing ACK file symbol {symbol!r}')
    path = work / 'named file.bin'
    missing = work / 'missing.bin'
    with ExitStack() as stack:
        # Keep low fd numbers busy so a stream table indexed by fd fails.
        fds = tuple(stack.enter_context(open('/dev/null', 'rb')).fileno() for _ in range(24))
        result = subprocess.run([exe, path, missing], cwd=work, pass_fds=fds,
                                umask=0o027, capture_output=True, timeout=20)
        require(result.returncode == 0 and not (result.stdout or result.stderr), f'file I/O: {result}')
    require(path.read_bytes() == b'\x80\0\xff' and not missing.exists(), 'wrong file contents or side effect')
    require(stat.S_IMODE(path.stat().st_mode) == 0o640, 'wrong permissions on created file')
    path.write_bytes(b'old contents must be truncated')
    result = run([exe, path, missing], work)
    require(not (result.stdout or result.stderr) and path.read_bytes() == b'\x80\0\xff',
            'write mode failed to truncate or append mode overwrote data')
    print('PASS ACK fopen/fclose: create, truncate, append, reopen, permissions and high descriptors')


def check_stream_positions(stage, opt, work):
    exe = work / 'seek-probe'
    run(['/usr/bin/env', f'ACKDIR={stage}', stage / 'bin/ack', '-mosxarm64',
         *opt, HERE / 'console-seek.c', '-o', exe], work)
    run(['/usr/bin/codesign', '--verify', '--strict', exe], work)
    symbols = run(['/usr/bin/nm', '-P', str(exe)], work).stdout.splitlines()
    for symbol in (b'_fseek', b'_ftell', b'_fgetpos', b'_fsetpos', b'_rewind', b'_ack_darwin_lseek'):
        require(any(line.split()[:2] == [symbol, b'T'] for line in symbols),
                f'missing ACK positioning symbol {symbol!r}')
    path = work / 'seek file.bin'
    path.write_bytes(b'ABCD')
    result = subprocess.run([exe, path], cwd=work, input=b'', capture_output=True, timeout=20)
    require(result.returncode == 0 and not (result.stdout or result.stderr), f'file positioning: {result}')
    require(path.read_bytes() == b'AxCD!', 'update or append changed unexpected bytes')
    print('PASS ACK seek: all origins, >4 GiB offsets, EOF/error, pipe refusal and update streams')


def check_pushback(stage, opt, work):
    exe = work / 'pushback-probe'
    run(['/usr/bin/env', f'ACKDIR={stage}', stage / 'bin/ack', '-mosxarm64',
         *opt, HERE / 'console-ungetc.c', '-o', exe], work)
    run(['/usr/bin/codesign', '--verify', '--strict', exe], work)
    symbols = run(['/usr/bin/nm', '-P', str(exe)], work).stdout.splitlines()
    require(any(line.split()[:2] == [b'_ungetc', b'T'] for line in symbols),
            'missing ACK ungetc definition')
    path = work / 'pushback.bin'
    path.write_bytes(b'AB')
    result = run([exe, path], work)
    require(not (result.stdout or result.stderr) and path.read_bytes() == b'AB',
            'pushback changed file contents or produced output')
    print('PASS ACK ungetc: first read, byte conversion, EOF, seek and one-byte limit')


def check_formatted_input(stage, opt, work):
    ack = ['/usr/bin/env', f'ACKDIR={stage}', stage / 'bin/ack', '-mosxarm64', *opt]
    switches = work / 'switch-probe'
    link = run([*ack, HERE / 'console-switch.c', '-o', switches], work)
    require(b'pointer not aligned' not in link.stderr, 'switch descriptor reached the linker')
    result = run([switches], work)
    require(not (result.stdout or result.stderr), 'unexpected switch output')
    scanner = work / 'scanf-probe'
    run([*ack, HERE / 'console-scanf.c', '-o', scanner], work)
    run(['/usr/bin/codesign', '--verify', '--strict', scanner], work)
    symbols = run(['/usr/bin/nm', '-P', str(scanner)], work).stdout.splitlines()
    for symbol in (b'_scanf', b'_sscanf', b'_fscanf', b'_vfscanf', b'__doscan', b'_strtoul'):
        require(any(line.split()[:2] == [symbol, b'T'] for line in symbols),
                f'missing ACK scanner symbol {symbol!r}')
    path = work / 'scanf input.txt'
    path.write_bytes(b'73 f123456789abcdef radar!')
    result = subprocess.run([scanner, path], cwd=work, input=b'123x', capture_output=True, timeout=20)
    require(result.returncode == 0 and not (result.stdout or result.stderr), f'formatted input: {result}')
    print('PASS ACK switch/scanf: dense and sparse cases, string and stream scans, width, EOF and overflow')


def check_environment(stage, opt, work):
    exe = work / 'environment-probe'
    run(['/usr/bin/env', f'ACKDIR={stage}', stage / 'bin/ack', '-mosxarm64',
         *opt, HERE / 'console-env.c', '-o', exe], work)
    symbols = run(['/usr/bin/nm', '-P', str(exe)], work).stdout.splitlines()
    for symbol in (b'_getenv', b'__findenv', b'_strncmp'):
        require(any(line.split()[:2] == [symbol, b'T'] for line in symbols),
                f'missing ACK environment symbol {symbol!r}')
    imports = run(['/usr/bin/nm', '-u', str(exe)], work).stdout.splitlines()
    require(not ({b'_environ', b'_getenv', b'_NSGetEnviron'} & set(imports)),
            'environment resolved to host libc')
    cases = [((), '-'), (('XY=Z',), '-'), (('XY=Z', 'X=A'), 'A'),
             (('X=Z',), 'Z'), (('X=',), '')]
    for env, value in cases:
        result = run(['/usr/bin/env', '-i', *env, exe, value], work)
        require(not (result.stdout or result.stderr), 'unexpected environment output')
    print('PASS ACK getenv: startup environment, prefix match control, missing and empty values')


def check_exit(stage, opt, work):
    ack = ['/usr/bin/env', f'ACKDIR={stage}', stage / 'bin/ack', '-mosxarm64', *opt]
    for name, flags, cases in (
            ('exit-probe', [], [([], 23), (['explicit'], 37)]),
            ('return-probe', ['-DACK_TEST_RETURN_ONLY'], [([], 23)])):
        exe = work / name
        run([*ack, *flags, HERE / 'console-exit.c', '-o', exe], work)
        run(['/usr/bin/codesign', '--verify', '--strict', exe], work)
        symbols = run(['/usr/bin/nm', '-P', str(exe)], work).stdout.splitlines()
        for symbol in (b'_exit', b'_atexit', b'_ack_darwin_exit'):
            require(any(line.split()[:2] == [symbol, b'T'] for line in symbols),
                    f'missing ACK exit symbol {symbol!r}')
        for args, status in cases:
            result = run([exe, *args], work, status)
            require(result.stdout == b'BCA' and not result.stderr, f'wrong exit callback order: {result}')
    print('PASS ACK exit/atexit: explicit exit, return from main and callbacks registered during exit')


def check_heap(stage, opt, work):
    exe = work / 'heap-probe'
    run(['/usr/bin/env', f'ACKDIR={stage}', stage / 'bin/ack', '-mosxarm64',
         *opt, HERE / 'console-heap.c', '-o', exe], work)
    run(['/usr/bin/codesign', '--verify', '--strict', exe], work)
    symbols = [line.split()[:2] for line in run(['/usr/bin/nm', '-P', str(exe)], work).stdout.splitlines()]
    for name in (b'_malloc', b'_calloc', b'_realloc', b'_free'):
        require([b'_ack_darwin' + name, b'T'] in symbols and [name, b'U'] in symbols,
                f'missing heap bridge or Darwin import for {name!r}')
    result = run([exe], work)
    require(not (result.stdout or result.stderr), 'unexpected heap probe output')
    print('PASS ACK heap: indirect malloc, calloc zeroing, realloc preservation and failure, free(NULL)')


def check_buffering(stage, opt, work):
    exe = work / 'buffer-probe'
    run(['/usr/bin/env', f'ACKDIR={stage}', stage / 'bin/ack', '-mosxarm64',
         *opt, HERE / 'console-buffered.c', '-o', exe], work)
    run(['/usr/bin/codesign', '--verify', '--strict', exe], work)
    path = work / 'buffered.bin'
    result = run([exe, path], work, 23)
    require(result.stdout == b'done!' and not result.stderr, f'wrong exit flush: {result}')
    data = path.read_bytes()
    require(data == b'aXcL\n', f'buffered update/append wrote the wrong bytes: {data!r}')
    result = run(['/bin/sh', '-c', 'exec "$1" unused closed 1>&-', 'closed-stdout', exe], work, 24)
    require(not (result.stdout or result.stderr), 'unexpected buffered write error output')
    print('PASS ACK buffering: full and line buffering, flush errors, update streams and exit cleanup')


def check_sort_search(stage, opt, work):
    exe = work / 'sort-probe'
    run(['/usr/bin/env', f'ACKDIR={stage}', stage / 'bin/ack', '-mosxarm64',
         *opt, HERE / 'console-sort.c', '-o', exe], work)
    run(['/usr/bin/codesign', '--verify', '--strict', exe], work)
    symbols = [line.split()[:2] for line in run(['/usr/bin/nm', '-P', str(exe)], work).stdout.splitlines()]
    for symbol in (b'_qsort', b'_bsearch'):
        require([symbol, b'T'] in symbols, f'missing ACK definition for {symbol!r}')
    result = run([exe], work)
    require(not (result.stdout or result.stderr), 'unexpected sort/search output')
    print('PASS ACK qsort/bsearch: nested comparators, duplicates, exact match pointer, miss and empty input')


def check_casefold(stage, opt, work):
    exe = work / 'casefold-probe'
    run(['/usr/bin/env', f'ACKDIR={stage}', stage / 'bin/ack', '-mosxarm64',
         *opt, HERE / 'console-casefold.c', '-o', exe], work)
    run(['/usr/bin/codesign', '--verify', '--strict', exe], work)
    symbols = [line.split()[:2] for line in run(['/usr/bin/nm', '-P', str(exe)], work).stdout.splitlines()]
    for symbol in (b'_strcasecmp', b'_strncasecmp', b'_tolower'):
        require([symbol, b'T'] in symbols, f'missing ACK definition for {symbol!r}')
    result = run([exe], work)
    require(not (result.stdout or result.stderr), 'unexpected string comparison output')
    print('PASS ACK strcasecmp/strncasecmp: case folds, high bytes, prefixes, and length limits')


def check_strings(stage, opt, work):
    ack = ['/usr/bin/env', f'ACKDIR={stage}', stage / 'bin/ack', '-mosxarm64', *opt]
    exe = work / 'strings-probe'
    run([*ack, HERE / 'console-strings.c', '-o', exe], work)
    run(['/usr/bin/codesign', '--verify', '--strict', exe], work)
    symbols = [line.split()[:2] for line in run(['/usr/bin/nm', '-P', str(exe)], work).stdout.splitlines()]
    for symbol in (b'_memchr', b'_memset', b'_strcat', b'_strchr', b'_strcmp', b'_strcpy',
                   b'_strcspn', b'_strdup', b'_strncat', b'_strncpy', b'_strpbrk',
                   b'_strrchr', b'_strspn', b'_strstr', b'_strtok'):
        require([symbol, b'T'] in symbols, f'missing ACK definition for {symbol!r}')
    width = work / 'strdup-width-probe'
    run([*ack, HERE / 'console-strdup-width.c', '-o', width], work)
    for binary in (exe, width):
        result = run([binary], work)
        require(not (result.stdout or result.stderr), f'unexpected string output: {result}')
    print('PASS ACK string/memory routines: guards, high bytes, tokenization, and wide strdup size')


def check_locale(stage, opt, work):
    exe = work / 'locale-probe'
    run(['/usr/bin/env', f'ACKDIR={stage}', stage / 'bin/ack', '-mosxarm64',
         *opt, HERE / 'console-locale.c', '-o', exe], work)
    run(['/usr/bin/codesign', '--verify', '--strict', exe], work)
    symbols = [line.split()[:2] for line in run(['/usr/bin/nm', '-P', str(exe)], work).stdout.splitlines()]
    for symbol in (b'_setlocale', b'_localeconv', b'_strcoll', b'_strxfrm', b'_strerror', b'_perror'):
        require([symbol, b'T'] in symbols, f'missing ACK definition for {symbol!r}')
    result = run([exe], work)
    require(not result.stdout and result.stderr == b'probe: Invalid argument\n',
            f'unexpected ACK error output: {result}')
    print('PASS ACK C locale and error messages: collation, transform bounds, localeconv and perror')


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
        imports = run(['/usr/bin/nm', '-u', str(exe)], work).stdout.splitlines()
        require(b'_read' not in imports, 'output-only binary pulled in the read bridge')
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
        check_console_input(stage, opt, work)
        check_block_io(stage, opt, work)
        check_named_files(stage, opt, work)
        check_stream_positions(stage, opt, work)
        check_pushback(stage, opt, work)
        check_formatted_input(stage, opt, work)
        check_environment(stage, opt, work)
        check_exit(stage, opt, work)
        check_heap(stage, opt, work)
        check_buffering(stage, opt, work)
        check_sort_search(stage, opt, work)
        check_casefold(stage, opt, work)
        check_strings(stage, opt, work)
        check_locale(stage, opt, work)
        for name, prototype, call, diagnostic in (
                ('setenv', 'int setenv(const char *, const char *, int);',
                 'setenv("X", argv[0], 1)', b'no ACK ABI bridge for: _setenv'),
                ('read', 'long read(int, void *, unsigned long);', 'read(0, argv[0], 1)',
                 b'native read does not use the ACK ABI'),
                ('open', 'int open(const char *, int, ...);', 'open(argv[0], 0)',
                 b'no ACK ABI bridge for: _open'),
                ('lseek', 'long lseek(int, long, int);', 'lseek(0, 0L, 0)',
                 b'no ACK ABI bridge for: _lseek'),
                ('malloc', 'void *malloc(unsigned long);', 'malloc(1) != 0',
                 b'no ACK ABI bridge for: _malloc'),
                ('strtod_l', 'double strtod_l(const char *, char **, void *);',
                 'strtod_l(argv[0], 0, 0) != 0.0', b'no ACK ABI bridge for: _strtod_l'),
                ('ack_darwin_strtod', 'double ack_darwin_strtod(const char *, char **, int *);',
                 'ack_darwin_strtod(argv[0], 0, 0) != 0.0',
                 b'no ACK ABI bridge for: _ack_darwin_strtod'),
                ('write', 'long write(int, const void *, unsigned long);',
                 'write(1, argv[0], 1)', b'use w5_darwin_write, not native write')):
            source = work / f'refuse-{name}.c'
            source.write_text(f'{prototype}\nint main(int argc, char **argv) {{ return {call}; }}\n')
            output = work / f'refuse-{name}'
            result = subprocess.run(['/usr/bin/env', f'ACKDIR={stage}', stage / 'bin/ack',
                                     '-mosxarm64', *opt, source, '-o', output], cwd=work,
                                    capture_output=True, timeout=120)
            require(result.returncode != 0 and diagnostic in result.stderr and not output.exists(),
                    f'expected refusal for {name}: {result}')
        print('PASS ACK ABI refusals: native syscalls, heap, locale and private float adapter')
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
