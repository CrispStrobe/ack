#!/usr/bin/env python3
"""Check Pascal signed DIV helpers and positive-divisor MOD at integer boundaries.

Python arbitrary-precision arithmetic supplies the oracle, without signed
host division or target casts.  Direct helper controls observe both a trap
and its resumed result.  EM runs explicitly enable conversion/overflow traps.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
RUNNERS = {'linux386': 'qemu-i386', 'linux68k': 'qemu-m68k',
           'linuxmips': 'qemu-mipsel', 'linuxppc': 'qemu-ppc'}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def vectors(bits):
    minimum, maximum = -(1 << (bits - 1)), (1 << (bits - 1)) - 1
    edges = [minimum, minimum + 1, minimum + 2, -404, -8, -7, -2, -1,
             0, 1, 2, 7, 8, 404, maximum - 1, maximum]
    pairs = [(i, j) for i in edges for j in edges]
    rng = random.Random(20261130 + bits)
    pairs += [(rng.randint(minimum, maximum), rng.randint(minimum, maximum))
              for _ in range(64)]
    result = []
    for dividend, divisor in pairs:
        trap = 0
        if divisor == 0:
            quotient, trap = 0, 6
        elif dividend == minimum and divisor == -1:
            quotient, trap = minimum, 3
        else:
            quotient = abs(dividend) // abs(divisor)
            if (dividend < 0) != (divisor < 0):
                quotient = -quotient
        remainder = dividend % divisor if divisor > 0 else 0
        result.append((dividend, divisor, quotient, remainder, trap))
    return result


def signed_literal(number, bits, suffix):
    if number == -(1 << (bits - 1)):
        return '(-%d%s-1%s)' % ((1 << (bits - 1)) - 1, suffix, suffix)
    return str(number) + suffix


def header(negative):
    lines = []
    for name, sizes in [('int', (16, 32)), ('long', (32, 64))]:
        suffix = 'L' if name == 'long' else ''
        for size_index, bits in enumerate(sizes):
            lines += [('#if' if size_index == 0 else '#elif') + ' ' + name.upper()
                      + '_MAX == ' + str((1 << (bits - 1)) - 1) + suffix]
            lines += ['static struct %s_case %s_cases[] = {' % (name, name)]
            mask = (1 << bits) - 1
            for index, (dividend, divisor, quotient, remainder, trap) in enumerate(vectors(bits)):
                if negative and name == 'int' and index == 0:
                    quotient += 1
                row = ['0x%xU%s' % (dividend & mask, suffix),
                       '0x%xU%s' % (divisor & mask, suffix)]
                row += [signed_literal(n, bits, suffix) for n in
                        (dividend, divisor, quotient, remainder)]
                row += [str(trap)]
                lines += ['    {' + ', '.join(row) + '},']
            lines += ['};']
        lines += ['#else', '#error unsupported ' + name + ' width', '#endif']
    return '\n'.join(lines) + '\n'


def run(command, directory, env):
    command = [str(x) for x in command]
    result = subprocess.run(command, cwd=directory, env=env, capture_output=True, timeout=60)
    return {'command': command, 'exitCode': result.returncode,
            'stdoutHex': result.stdout.hex(), 'stderrHex': result.stderr.hex()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path)
    parser.add_argument('--target', action='append', choices=[*RUNNERS, 'em22', 'em24', 'em44'])
    parser.add_argument('--em-interpreter', type=Path)
    parser.add_argument('--runtime-source', type=Path, default=ROOT / 'lang/pc/libpc/mdi.c',
                        help='override only for preserved before/after controls')
    parser.add_argument('--output', type=Path, default=Path('.obj/pascal-division'))
    args = parser.parse_args()
    targets = args.target or ([] if not args.staging else ['em22', *RUNNERS])
    if targets and not args.staging:
        parser.error('--target requires --staging')
    if any(t.startswith('em') for t in targets) and not args.em_interpreter:
        parser.error('EM targets require --em-interpreter (the full checked interpreter)')
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    staging = args.staging.resolve() if args.staging else None
    env = os.environ | ({'ACKDIR': str(staging)} if staging else {})
    sources = [ROOT / 'tests/pascal-division/helpers.c',
               ROOT / 'tests/pascal-division/checked.e', ROOT / 'tests/pascal-division/division.p',
               Path(__file__), args.runtime_source.resolve()]
    report = {'sourceRevision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'sourceDirty': bool(subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=ROOT)),
        'sources': {str(p): sha(p) for p in sources},
        'oracle': 'Python abs, arbitrary-precision // and positive-divisor %; fixed signed boundaries plus seeded pairs',
        'vectorsPerWidth': {str(bits): len(vectors(bits)) for bits in (16, 32, 64)},
        'stageSha256': ({str(p.relative_to(staging)): sha(p) for p in sorted(staging.rglob('*'))
                         if p.is_file()} if staging else {}),
        'cases': []}
    save = lambda: (output / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')
    for target in ['host', *targets]:
        runner = (args.em_interpreter.resolve() if target.startswith('em') else
                  Path(shutil.which(RUNNERS[target])).resolve() if target != 'host' else None)
        for optimization in (0, 1):
            for negative in (False, True):
                directory = output / f'{target}-O{optimization}-negative{int(negative)}'
                directory.mkdir(exist_ok=True)
                for name in ['helpers.c', 'checked.e']:
                    (directory / name).write_bytes((ROOT / 'tests/pascal-division' / name).read_bytes())
                (directory / 'runtime.c').write_bytes(args.runtime_source.read_bytes())
                (directory / 'vectors.h').write_text(header(negative))
                image = directory / 'program.bin'
                includes = ['-I' + str(ROOT / 'lang/pc/include'), '-I' + str(ROOT / 'h')]
                if target == 'host':
                    command = ['cc', '-std=c89', '-O' + str(optimization), '-w', '-DHOST_TEST',
                        '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                        *includes, 'helpers.c', 'runtime.c', '-o', image]
                else:
                    command = [staging / 'bin/ack', '-m' + target, '-O' + str(optimization),
                        *includes, 'helpers.c', 'runtime.c', 'checked.e', '-o', image]
                    if target.startswith('em'):
                        command.insert(3, '-+t')
                compiled = run(command, directory, env)
                row = {'target': target, 'fixture': 'helpers', 'optimization': optimization, 'negativeControl': negative,
                    'vectorsSha256': sha(directory / 'vectors.h'), 'compile': compiled, 'passed': False}
                if compiled['exitCode'] == 0:
                    if target.startswith('em'):
                        row['emHeaderFlags'] = int.from_bytes(image.read_bytes()[2:4], 'little')
                    executed = run(([runner] if runner else []) + [image], directory,
                                   env | {'ASAN_OPTIONS': 'detect_leaks=0'})
                    expected = b'Pascal division helpers: failed\n' if negative else b'Pascal division helpers: passed\n'
                    row.update(artifactSha256=sha(image), run=executed, expectedStdoutHex=expected.hex(),
                        runnerSha256=sha(runner) if runner else None,
                        passed=executed['exitCode'] == int(negative)
                        and executed['stdoutHex'] == expected.hex() and executed['stderrHex'] == '')
                    log = directory / 'int.mess'
                    if log.exists():
                        row['interpreterMessages'] = log.read_text()
                    if target.startswith('em'):
                        row['passed'] &= bool(row['emHeaderFlags'] & 1)
                report['cases'].append(row)
                save()
                print(directory.name, 'passed' if row['passed'] else 'FAILED', flush=True)
                if not row['passed']:
                    print(json.dumps(row), flush=True)
        if target != 'host':
            for optimization in (0, 1):
                for negative in (False, True):
                    directory = output / f'{target}-pascal-O{optimization}-negative{int(negative)}'
                    directory.mkdir(exist_ok=True)
                    source = (ROOT / 'tests/pascal-division/division.p').read_text()
                    if negative:
                        if source.count('= -202') != 1:
                            raise ValueError('negative-control replacement is not unique')
                        source = source.replace('= -202', '= -201')
                    (directory / 'main.p').write_text(source)
                    (directory / 'runtime.c').write_bytes(args.runtime_source.read_bytes())
                    image = directory / 'program.bin'
                    command = [staging / 'bin/ack', '-m' + target, '-O' + str(optimization),
                        '--d', *includes, 'main.p', 'runtime.c', '-o', image]
                    if target.startswith('em'):
                        command.insert(3, '-+t')
                    compiled = run(command, directory, env)
                    row = {'target': target, 'fixture': 'pascal', 'optimization': optimization,
                        'negativeControl': negative, 'sourceSha256': sha(directory / 'main.p'),
                        'compile': compiled, 'passed': False}
                    if compiled['exitCode'] == 0:
                        executed = run([runner, image], directory, env)
                        expected = b'' if negative else b'Pascal division: passed\n'
                        # MIPS has no FIL lowering and Pascal's startup keeps
                        # argv[0] as its diagnostic filename on that backend.
                        filename = str(image) if target == 'linuxmips' else 'main.p'
                        diagnostic = (filename + ', 5: assertion failed\n').encode() if negative else b''
                        row.update(artifactSha256=sha(image), run=executed,
                            expectedStdoutHex=expected.hex(), expectedStderrHex=diagnostic.hex(),
                            runnerSha256=sha(runner),
                            passed=executed['exitCode'] == (69 if negative else 0)
                            and executed['stdoutHex'] == expected.hex()
                            and executed['stderrHex'] == diagnostic.hex())
                        log = directory / 'int.mess'
                        if log.exists():
                            row['interpreterMessages'] = log.read_text()
                        if target.startswith('em'):
                            row['emHeaderFlags'] = int.from_bytes(image.read_bytes()[2:4], 'little')
                            row['passed'] &= bool(row['emHeaderFlags'] & 1)
                    report['cases'].append(row)
                    save()
                    print(directory.name, 'passed' if row['passed'] else 'FAILED', flush=True)
                    if not row['passed']:
                        print(json.dumps(row), flush=True)
    report['passed'] = all(row['passed'] for row in report['cases'])
    save()
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
