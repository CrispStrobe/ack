#!/usr/bin/env python3
"""Execute i386 EM/Pascal set-membership boundaries with an independent oracle.

Generated EM exercises dynamic/constant element values, value results, both
conditional branches, and a set spilled across a procedure call. Python set
membership provides expected results, including false outside a 32-bit set.
Deliberately wrong expectations must fail each language's observable oracle.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
INDICES = [-2147483648, -33, -32, -2, -1] + list(range(33)) + [40, 63, 64, 127, 255, 256, 2147483647]
SETS = [set(), {0}, {8}, {31}, {0, 8}, {0, 8, 31}, set(range(32))]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def em_source():
    lines = [' mes 2,4,4', ' inp $identity']
    functions = [('dynamic', ['lol 4', 'lol 0', 'inn 4', 'ret 4']),
        ('spilled', ['lol 4', 'lol 0', 'cal $identity', 'asp 4', 'lfr 4', 'inn 4', 'ret 4']),
        ('literal_set', ['loc 257', 'lol 0', 'inn 4', 'ret 4'])]
    for i, index in enumerate(INDICES):
        base = ['lol 0', 'loc ' + str(index), 'inn 4']
        functions += [(f'value_{i}', base + ['ret 4']),
            (f'zeq_{i}', base + ['zeq *1', 'loc 1', 'ret 4', '1', 'loc 0', 'ret 4']),
            (f'zne_{i}', base + ['zne *1', 'loc 0', 'ret 4', '1', 'loc 1', 'ret 4'])]
    for name, body in functions:
        lines += [' exp $' + name, ' pro $' + name + ',0']
        lines += [' ' + line if not line.isdigit() else line for line in body]
        lines += [' end 0']
    return '\n'.join(lines) + '\n'


def c_source(negative):
    lines = ['#include <stdio.h>', 'int dynamic(int, unsigned);',
        'int spilled(int, unsigned);', 'int literal_set(int);',
        'int identity(int x) { return x; }',
        'static int checks, failures;',
        'static void check(int actual, int expected) { ++checks; if (actual != expected) ++failures; }']
    for i in range(len(INDICES)):
        lines += [f'int {path}_{i}(unsigned);' for path in ('value', 'zeq', 'zne')]
    lines += ['int main(void) {']
    for row, members in enumerate(SETS):
        bits = sum(1 << x for x in members)
        for i, index in enumerate(INDICES):
            expect = int(index in members)
            if negative and row == 6 and i == 0:
                expect ^= 1
            argument = '(-2147483647-1)' if index == -2147483648 else str(index)
            lines += [f'check({path}({argument},0x{bits:08x}U),{expect});' for path in ('dynamic', 'spilled')]
            lines += [f'check({path}_{i}(0x{bits:08x}U),{expect});' for path in ('value', 'zeq', 'zne')]
    for index in INDICES:
        argument = '(-2147483647-1)' if index == -2147483648 else str(index)
        lines += [f'check(literal_set({argument}),{int(index in {0, 8})});']
    lines += ['printf("i386 EM INN: %d checks, %d failures\\n", checks, failures);',
        'return failures != 0;', '}']
    return '\n'.join(lines) + '\n'


def pascal_source(negative):
    lines = ['program membership(output);', 'type bits = set of 0..31;',
        'var s: bits; checks, failures: integer;',
        'procedure check(x: integer; expected, literalexpected: boolean);', 'begin',
        '  checks := checks + 2;',
        '  if (x in s) <> expected then failures := failures + 1;',
        '  if (x in [0,8]) <> literalexpected then failures := failures + 1', 'end;',
        'begin', '  checks := 0; failures := 0;']
    for row, members in enumerate(SETS):
        literal = ','.join(str(x) for x in sorted(members))
        lines += ['  s := [' + literal + '];']
        for i, index in enumerate(INDICES[1:]):
            expect = index in members
            if negative and row == 6 and i == 0:
                expect = not expect
            argument = '(-2147483647-1)' if index == -2147483648 else str(index)
            lines += [f'  check({argument}, {str(expect).lower()}, {str(index in {0, 8}).lower()});']
    lines += ["  writeln('i386 Pascal INN: ',checks:1,' checks, ',failures:1,' failures')", 'end.']
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--qemu', default='qemu-i386')
    parser.add_argument('--output', type=Path, default=Path('.obj/i386-inn'))
    args = parser.parse_args()
    staging, output = args.staging.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    tracked = ['mach/i386/ncg/table', 'scripts/test-i386-inn.py']
    report = {'sourceRevision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'sourceDirty': bool(subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=ROOT)),
        'scope': 'Linux i386 CPU emulation; EM INN and Pascal 32-bit set membership',
        'oracle': 'Python set membership, including signed out-of-range values; wrong expected result controls',
        'qemuVersion': subprocess.check_output([args.qemu, '--version'], text=True).splitlines()[0],
        'sources': {p: sha(ROOT / p) for p in tracked},
        'stages': {p: sha(staging / p) for p in ['bin/ack', 'lib/ack/linux386/ncg', 'lib/ack/em_pc',
            'lib/ack/em_opt', 'share/ack/linux386/libpascal.a', 'share/ack/linux386/libem.a']},
        'indices': INDICES, 'setMembers': [sorted(s) for s in SETS], 'cases': []}
    for optimization in (0, 1):
        for language in ('em', 'pascal'):
            for negative in (False, True):
                directory = output / f'{language}-O{optimization}-negative{int(negative)}'
                directory.mkdir(exist_ok=True)
                if language == 'em':
                    files = {'main.c': c_source(negative), 'membership.e': em_source()}
                    checks, failures, expected_exit = len(INDICES) * (len(SETS) * 5 + 1), 5 if negative else 0, int(negative)
                else:
                    files = {'main.p': pascal_source(negative)}
                    checks, failures, expected_exit = (len(INDICES) - 1) * len(SETS) * 2, int(negative), 0
                for name, contents in files.items():
                    (directory / name).write_text(contents)
                command = [str(staging / 'bin/ack'), '-mlinux386', '-O' + str(optimization),
                    '-o', 'program.exe'] + list(files)
                if language == 'pascal':
                    command.insert(3, '--i31')
                compiled = subprocess.run(command, cwd=directory,
                    env=os.environ | {'ACKDIR': str(staging)}, capture_output=True, timeout=60)
                row = {'language': language, 'optimization': optimization, 'negativeControl': negative,
                    'sourceSha256': {name: sha(directory / name) for name in files},
                    'compileCommand': command, 'compileExitCode': compiled.returncode,
                    'compileLog': (compiled.stdout + compiled.stderr).decode(errors='replace'), 'passed': False}
                if compiled.returncode == 0:
                    image = directory / 'program.exe'
                    row['artifactSha256'] = sha(image)
                    run = subprocess.run([args.qemu, str(image)], capture_output=True, timeout=30)
                    expected = f'i386 {"EM" if language == "em" else "Pascal"} INN: {checks} checks, {failures} failures\n'.encode()
                    row.update(exitCode=run.returncode, stdoutHex=run.stdout.hex(), stderrHex=run.stderr.hex(),
                        expectedStdoutHex=expected.hex(), expectedExitCode=expected_exit,
                        passed=run.returncode == expected_exit and run.stdout == expected and not run.stderr)
                report['cases'].append(row)
                (output / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')
                print(directory.name, 'passed' if row['passed'] else 'FAILED', flush=True)
                if not row['passed']:
                    print(json.dumps(row), flush=True)
    report['passed'] = all(row['passed'] for row in report['cases'])
    (output / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')
    return 0 if report['passed'] else 1

if __name__ == '__main__':
    raise SystemExit(main())
