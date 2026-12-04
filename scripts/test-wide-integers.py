#!/usr/bin/env python3
"""Audit exact 64-bit C values on existing 32-bit ACK targets (W64-1).

This does not claim a 64-bit target ABI.  Python arbitrary-precision integers
supply expected values; target programs report object bytes, not target-side
comparisons against potentially miscompiled constants.  All eight inherited
long-long fixtures are also run, preserving their historical assertion oracle.
Every selected cell must compile and execute with exact stdout, empty stderr
and status zero.  Failures/timeouts are retained while other cells continue.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import stat
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / 'tests/wide-integers'
RUNNERS = {'linux386': 'qemu-i386', 'linux68k': 'qemu-m68k'}
MASK = (1 << 64) - 1
MINIMUM = -(1 << 63)
MAXIMUM = (1 << 63) - 1
LEGACY = ('lladdsub', 'llbitset', 'llcmp', 'llconvert', 'lldivrem',
          'llmul', 'llshift', 'llswitch')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def literal(value, signed=False):
    if value == MINIMUM:
        return '(-9223372036854775807LL - 1LL)'
    return str(value) + ('LL' if signed else 'ULL')


class Program:
    def __init__(self):
        self.globals = []
        self.body = []
        self.expected = []

    def emit(self, label, expression, value, signed=False, address=False):
        observer = 'observe' if address else 'emit_s' if signed else 'emit_u'
        self.body.append('    %s("%s", %s);' % (observer, label, expression))
        self.expected.append('%s=%016x\n' % (label, value & MASK))

    def result(self):
        source = ['#include "observe.h"', *self.globals, 'int main(void)', '{',
                  '    if (sizeof(U64) != 8 || sizeof(S64) != 8 ||',
                  '        sizeof(unsigned long) != 4) return 80;',
                  *self.body, '    return 0;', '}', '']
        return '\n'.join(source), ''.join(self.expected).encode()


def programs():
    result = {}
    p = Program()
    p.emit('control', '17ULL', 17)
    result['oracle-control'] = (*p.result(), False)

    p = Program()
    edges = [0, 1, (1 << 31) - 1, 1 << 31, (1 << 32) - 1, 1 << 32,
             (1 << 53) - 1, 1 << 53, (1 << 53) + 1, (1 << 53) + 2,
             MAXIMUM, 1 << 63, (1 << 63) + 1, MASK]
    for index, value in enumerate(edges):
        for spelling, text in [('decimal', literal(value)),
                               ('hex', '0x%xULL' % value),
                               ('octal', '0%oULL' % value)]:
            name = '%s_%d' % (spelling, index)
            p.globals.append('static U64 %s = %s;' % (name, text))
            p.emit('static.' + name, '&' + name, value, address=True)
            p.emit('literal.' + name, text, value)
    signed_edges = [MINIMUM, MINIMUM + 1, -(1 << 53) - 1, -1, 0, 1,
                    (1 << 53) + 1, MAXIMUM]
    for index, value in enumerate(signed_edges):
        name = 'signed_%d' % index
        p.globals.append('static S64 %s = %s;' % (name, literal(value, True)))
        p.emit('static.' + name, '&' + name, value, address=True)
        p.emit('literal.' + name, literal(value, True), value, signed=True)
    for index, (left, right) in enumerate([(1 << 53, 1), (MAXIMUM, 1), (MASK, 1),
                                          (MASK, MASK), (0x123456789abcdef0, 17)]):
        p.globals.extend(['static volatile U64 left%d = %s;' % (index, literal(left)),
                          'static volatile U64 right%d = %s;' % (index, literal(right))])
        for operation, symbol, value in [('add', '+', left + right),
                                          ('subtract', '-', left - right),
                                          ('multiply', '*', left * right)]:
            name = '%s_%d' % (operation, index)
            expression = '(%s %s %s)' % (literal(left), symbol, literal(right))
            p.globals.append('static U64 folded_%s = %s;' % (name, expression))
            p.emit('folded.static.' + name, '&folded_' + name, value, address=True)
            p.emit('folded.expression.' + name, expression, value)
            p.emit('runtime.' + name, '(left%d %s right%d)' % (index, symbol, index), value)
    result['literals-arithmetic'] = (*p.result(), False)

    p = Program()
    p.globals.append('static volatile unsigned int count;')
    for index, value in enumerate([0xfedcba9876543210, (1 << 53) + 1,
                                   (1 << 63) + 1, MASK]):
        p.globals.append('static volatile U64 input%d = %s;' % (index, literal(value)))
        for shift in (0, 1, 31, 32, 33, 63):
            p.body.append('    count = %d;' % shift)
            for operation, symbol, expected in [('left', '<<', value << shift),
                                                 ('right', '>>', value >> shift)]:
                for kind, count in [('constant', str(shift)), ('variable', 'count')]:
                    p.emit('%s.%s.%d.%d' % (operation, kind, index, shift),
                           '(input%d %s %s)' % (index, symbol, count), expected)
    result['shifts'] = (*p.result(), False)

    p = Program()
    p.globals += ['static volatile U64 numerator, denominator;',
                  'static volatile S64 signed_numerator, signed_denominator;']
    divisors = [(1 << 63) - 1, 1 << 63, (1 << 63) + 1, 0xfedcba9876543210, MASK]
    for dindex, divisor in enumerate(divisors):
        numerators = sorted({0, 1, divisor - 1, divisor, min(divisor + 1, MASK), MASK})
        for nindex, numerator in enumerate(numerators):
            p.body += ['    numerator = %s;' % literal(numerator),
                       '    denominator = %s;' % literal(divisor)]
            for operation, symbol, value in [('quotient', '/', numerator // divisor),
                                               ('remainder', '%', numerator % divisor)]:
                p.emit('unsigned.%s.%d.%d' % (operation, dindex, nindex),
                       '(numerator %s denominator)' % symbol, value)
                p.emit('unsigned.folded.%s.%d.%d' % (operation, dindex, nindex),
                       '(%s %s %s)' % (literal(numerator), symbol, literal(divisor)), value)
    for dindex, divisor in enumerate([MINIMUM, MINIMUM + 1, -1, 1, MAXIMUM]):
        for nindex, numerator in enumerate([MINIMUM, MINIMUM + 1, -1, 0, 1, MAXIMUM]):
            if numerator == MINIMUM and divisor == -1:
                continue  # The only overflowing signed quotient is excluded.
            quotient = abs(numerator) // abs(divisor)
            if (numerator < 0) != (divisor < 0):
                quotient = -quotient
            remainder = numerator - quotient * divisor
            p.body += ['    signed_numerator = %s;' % literal(numerator, True),
                       '    signed_denominator = %s;' % literal(divisor, True)]
            for operation, symbol, value in [('quotient', '/', quotient),
                                               ('remainder', '%', remainder)]:
                p.emit('signed.%s.%d.%d' % (operation, dindex, nindex),
                       '(signed_numerator %s signed_denominator)' % symbol, value, signed=True)
                p.emit('signed.folded.%s.%d.%d' % (operation, dindex, nindex),
                       '(%s %s %s)' % (literal(numerator, True), symbol, literal(divisor, True)),
                       value, signed=True)
    result['division'] = (*p.result(), False)

    p = Program()
    narrow = [('signed char', '-127', -127), ('short', '-32767', -32767),
              ('int', '(-2147483647 - 1)', -(1 << 31)),
              ('long', '(-2147483647L - 1L)', -(1 << 31)),
              ('unsigned char', '255', 255), ('unsigned short', '65535U', 65535),
              ('unsigned int', '4294967295U', (1 << 32) - 1),
              ('unsigned long', '4294967295UL', (1 << 32) - 1)]
    for index, (ctype, text, value) in enumerate(narrow):
        p.globals.append('static volatile %s narrow%d = %s;' % (ctype, index, text))
        p.emit('convert.unsigned.%d' % index, '(U64)narrow%d' % index, value)
        p.emit('convert.signed.%d' % index, '(S64)narrow%d' % index, value, signed=True)
    for index, value in enumerate([0, (1 << 53) + 1, 0xfedcba9876543210, MASK]):
        p.globals.append('static volatile U64 wide%d = %s;' % (index, literal(value)))
        for ctype, bits in [('unsigned char', 8), ('unsigned short', 16), ('unsigned long', 32)]:
            p.emit('narrow.%d.%d' % (index, bits), '(U64)(%s)wide%d' % (ctype, index),
                   value & ((1 << bits) - 1))
        second, tag = (1 << 53) + 1, 0x1357
        mixed = (((value ^ 0xfedcba9876543210) + second) & MASK) ^ tag
        p.body.append('    { U64 live = wide%d; U64 returned;' % index)
        p.body.append('      returned = wide_mix(live, %dU, %s);' % (tag, literal(second)))
        p.emit('call.result.%d' % index, 'returned', mixed)
        p.emit('call.live.%d' % index, 'live', value)
        p.emit('call.after.%d' % index, '(live ^ returned)', value ^ mixed)
        p.body.append('    }')
    for index, value in enumerate([MINIMUM, MINIMUM + 1, -1, MAXIMUM]):
        p.emit('call.signed.%d' % index, 'wide_signed(%s)' % literal(value, True), value, signed=True)
    p.body.append('    wide_live_pointers();')
    p.expected.extend('call.pointer%d=%016x\n' % (index, value)
                      for index, value in enumerate([0, 19, 0, 19]))
    result['conversions-calls'] = (*p.result(), True)

    p = Program()
    p.globals += ['#include <stdio.h>', 'static U64 parsed_u, parsed_x;', 'static S64 parsed_s;',
                  'static int consumed = -1;']
    text = '%d %d %x!' % (MASK, MINIMUM, (1 << 53) + 1)
    p.body += ['    printf("%s %s %s\\n", %s, %s, 0x20000000000001ULL);'
               % ('%llu', '%lld', '%llx', literal(MASK), literal(MINIMUM, True))]
    p.expected.append(('%d %d %x\n' % (MASK, MINIMUM, (1 << 53) + 1)))
    p.body.append('    emit_u("scanf.assignments", (U64)sscanf("%s",' % text)
    p.body.append('        "%llu %lld %llx%n", &parsed_u, &parsed_s, &parsed_x, &consumed));')
    p.expected.append('scanf.assignments=0000000000000003\n')
    p.emit('scanf.unsigned', 'parsed_u', MASK)
    p.emit('scanf.signed', 'parsed_s', MINIMUM, signed=True)
    p.emit('scanf.hex', 'parsed_x', (1 << 53) + 1)
    p.emit('scanf.count', '(U64)consumed', len(text) - 1)
    # Flush the stdio prefix before using the observer's unbuffered write calls.
    p.body.insert(1, '    fflush(stdout);')
    result['formatted-io'] = (*p.result(), False)
    return result


def run(command, directory, env, timeout, stem):
    command = [str(x) for x in command]
    started = time.monotonic()
    record = {'command': command, 'cwd': str(directory), 'timeoutSeconds': timeout,
              'returnCode': None, 'timedOut': False}
    stdout_path = directory / (stem + '.stdout')
    stderr_path = directory / (stem + '.stderr')
    # File-backed capture lets us notice a signaled leader even when a surviving
    # descendant still holds its output descriptors. Match the process-group
    # cleanup policy in test-em-library-rebuild.py before hashing any evidence.
    with stdout_path.open('wb') as stdout, stderr_path.open('wb') as stderr:
        try:
            child = subprocess.Popen(command, cwd=directory, env=env, stdout=stdout,
                                     stderr=stderr, start_new_session=True)

            def signal_group(number):
                try:
                    os.killpg(child.pid, number)
                except ProcessLookupError:
                    pass  # The entire group may already have exited.

            try:
                record['returnCode'] = child.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                record['timedOut'] = True
                signal_group(signal.SIGTERM)
                try:
                    record['returnCode'] = child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
            finally:
                if record['timedOut'] or (record['returnCode'] is not None
                                          and record['returnCode'] < 0):
                    signal_group(signal.SIGKILL)
                    record['returnCode'] = child.wait()
        except OSError as error:
            stderr.write(str(error).encode())
            record['launchError'] = str(error)
    record['durationSeconds'] = round(time.monotonic() - started, 6)
    for name, path in [('stdout', stdout_path), ('stderr', stderr_path)]:
        data = path.read_bytes()
        record[name + 'Path'] = str(path)
        record[name + 'Sha256'] = sha(path)
        record[name + 'Hex'] = data.hex()
    return record


def identity(root):
    def git(*args):
        return subprocess.check_output(['git', '-C', str(root), *args])
    status = git('status', '--porcelain=v1', '-z').decode().split('\0')
    return {'root': str(root), 'revision': git('rev-parse', 'HEAD').decode().strip(),
            'tree': git('rev-parse', 'HEAD^{tree}').decode().strip(),
            'dirty': any(status), 'status': [x for x in status if x],
            'trackedDiffSha256': hashlib.sha256(git('diff', 'HEAD', '--binary')).hexdigest()}


def inventory(root):
    result = {}
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            result[str(path.relative_to(root))] = {'symlink': os.readlink(path)}
        elif path.is_file():
            result[str(path.relative_to(root))] = {'sha256': sha(path),
                'bytes': path.stat().st_size, 'mode': oct(stat.S_IMODE(path.stat().st_mode))}
    return result


def matches(observation, expected):
    return (observation['returnCode'] == 0 and not observation['timedOut']
            and observation['stdoutHex'] == expected.hex() and observation['stderrHex'] == '')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--compiler-source', type=Path, default=ROOT,
                        help='source checkout used to build staging (identity is recorded, not inferred)')
    parser.add_argument('--target', choices=list(RUNNERS), action='append')
    parser.add_argument('--optimization', choices=[0, 1, 6], type=int, action='append')
    parser.add_argument('--output', type=Path, required=True, help='fresh evidence directory')
    parser.add_argument('--timeout', type=float, default=60)
    generated = programs()
    names = [*generated, *['legacy-' + x for x in LEGACY]]
    parser.add_argument('--fixture', choices=names, action='append',
                        help='explicitly narrow the audit; the default requires every fixture')
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error('--timeout must be positive')
    targets = list(dict.fromkeys(args.target or ['linux386']))
    levels = list(dict.fromkeys(args.optimization or [0, 1, 6]))
    selected = list(dict.fromkeys(args.fixture or names))
    output = args.output.resolve()
    if output.exists() and any(output.iterdir()):
        parser.error('--output must be a fresh or empty directory to preserve previous evidence')
    output.mkdir(parents=True, exist_ok=True)
    staging = args.staging.resolve()
    env = os.environ | {'ACKDIR': str(staging)}
    report = {'schemaVersion': 1, 'scope': 'W64-1 C values on existing 32-bit targets',
              'oracle': 'Python arbitrary-precision integers; unsigned modulo 2^64; signed division truncates toward zero',
              'source': identity(ROOT), 'compilerSource': identity(args.compiler_source.resolve()),
              'staging': str(staging), 'stagingInventory': inventory(staging),
              'harnessSources': {str(p.relative_to(ROOT)): sha(p) for p in
                  [Path(__file__), FIXTURES / 'observe.h', FIXTURES / 'call-helpers.c',
                   ROOT / 'tests/plat/lib/test.c', ROOT / 'tests/plat/lib/test.h',
                   *[ROOT / ('tests/plat/long-long/%s,e,.c' % x) for x in LEGACY]]},
              'targets': targets, 'optimizations': levels, 'fixtures': selected,
              'requiredCells': len(targets) * len(levels) * len(selected),
              'cases': [], 'passed': False}
    def save():
        temporary = output / 'qualification.json.tmp'
        temporary.write_text(json.dumps(report, indent=2) + '\n')
        temporary.replace(output / 'qualification.json')
    save()
    for target in targets:
        runner_name = RUNNERS[target]
        runner = shutil.which(runner_name)
        for level in levels:
            for name in selected:
                directory = output / ('%s-O%d-%s' % (target, level, name))
                directory.mkdir()
                image = directory / 'program.bin'
                flags = ['-m' + target, '-O' + str(level)]
                commands = []
                if name.startswith('legacy-'):
                    source = ROOT / ('tests/plat/long-long/%s,e,.c' % name[7:])
                    for path in [source, ROOT / 'tests/plat/lib/test.c', ROOT / 'tests/plat/lib/test.h']:
                        shutil.copyfile(path, directory / path.name)
                    commands = [[staging / 'bin/ack', *flags, '-I.', '-c', '-o', 'fixture.o', source.name],
                                [staging / 'bin/ack', *flags, '-I.', '-c', '-o', 'test.o', 'test.c'],
                                [staging / 'bin/ack', *flags, '-.e', '-o', image, 'fixture.o', 'test.o']]
                    expected = b'@@FINISHED\n'
                else:
                    source, expected, helpers = generated[name]
                    (directory / 'fixture.c').write_text(source)
                    shutil.copyfile(FIXTURES / 'observe.h', directory / 'observe.h')
                    extra = []
                    if helpers:
                        shutil.copyfile(FIXTURES / 'call-helpers.c', directory / 'call-helpers.c')
                        extra.append('call-helpers.c')
                    endian = ['-DWIDE_BIG_ENDIAN'] if target == 'linux68k' else []
                    commands = [[staging / 'bin/ack', *flags, *endian, '-I.', '-o', image,
                                 'fixture.c', *extra]]
                (directory / 'expected.stdout').write_bytes(expected)
                row = {'target': target, 'optimization': level, 'fixture': name,
                       'sources': {p.name: sha(p) for p in directory.iterdir() if p.is_file()},
                       'expectedStdoutHex': expected.hex(), 'compile': [], 'passed': False}
                for index, command in enumerate(commands):
                    result = run(command, directory, env, args.timeout, 'compile%d' % index)
                    row['compile'].append(result)
                    if result['returnCode'] != 0 or result['timedOut']:
                        row['failureStage'] = 'compile'
                        break
                else:
                    if not image.is_file():
                        row['failureStage'] = 'missing-artifact'
                    else:
                        row['artifactSha256'] = sha(image)
                        row['runner'] = {'path': runner or runner_name,
                                         'sha256': sha(Path(runner)) if runner else None}
                        observed = run([runner or runner_name, image], directory, env,
                                       args.timeout, 'execute')
                        row['run'] = observed
                        row['passed'] = matches(observed, expected)
                        if not row['passed']:
                            row['failureStage'] = 'execute'
                        if name == 'oracle-control':
                            wrong = expected.replace(b'0000000000000011', b'0000000000000012')
                            row['oracleNegativeControl'] = {
                                'wrongExpectedStdoutHex': wrong.hex(),
                                'acceptedCorrectOutput': matches(observed, expected),
                                'rejectedWrongExpectedOutput': not matches(observed, wrong)}
                            row['passed'] &= all(row['oracleNegativeControl'][x] for x in
                                ['acceptedCorrectOutput', 'rejectedWrongExpectedOutput'])
                report['cases'].append(row)
                save()
                print(directory.name + ': ' + ('passed' if row['passed'] else 'FAILED'), flush=True)
    report['passedCells'] = sum(row['passed'] for row in report['cases'])
    report['failedCells'] = len(report['cases']) - report['passedCells']
    report['passed'] = (len(report['cases']) == report['requiredCells']
                        and report['failedCells'] == 0)
    save()
    print('%d/%d cells passed; %s' % (report['passedCells'], report['requiredCells'],
                                      output / 'qualification.json'))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
