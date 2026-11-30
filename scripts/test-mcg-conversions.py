#!/usr/bin/env python3
"""Check MCG conversion classes, float arithmetic and returns with qemu-mipsel.

Python's IEEE pack/unpack and integer conversion provide independent expected
bits. The target fixture and conversion functions compile separately. Cases
cover signed zero, normal/subnormal boundaries, rounding ties, both signs,
integer boundaries and deliberately false expected output.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import random
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def words(value, size):
    data = struct.pack('<f' if size == 4 else '<d', value)
    return list(struct.unpack('<I' if size == 4 else '<II', data))

def vectors():
    bits = [0, 0x80000000, 1, 0x80000001, 0x007fffff, 0x807fffff,
        0x00800000, 0x80800000, 0x3f7fffff, 0xbf7fffff, 0x3f800000,
        0xbf800000, 0x3fc00000, 0xbfc00000, 0x4effffff, 0xceffffff,
        0x4f000000, 0xcf000000, 0x4f7fffff, 0xcf7fffff, 0x7f7fffff, 0xff7fffff]
    rng = random.Random(20261130)
    bits += [rng.getrandbits(32) for _ in range(128)]
    floats = [(b, struct.unpack('<f', b.to_bytes(4, 'little'))[0]) for b in bits]
    floats = [(b, v) for b, v in floats if math.isfinite(v)]
    result = {'promotions': ('promotion', [[b] + words(v, 8) for b, v in floats])}
    doubles = [0.0, -0.0, 1.5, -1.5, 1 + 2**-24, 1 + 3*2**-24,
        -(1 + 2**-24), -(1 + 3*2**-24), 2**-150, -2**-150,
        3*2**-150, -3*2**-150, 2**-126, -2**-126]
    doubles += [v * 0.75 for _, v in floats]
    result['narrowings'] = ('narrowing', [words(v, 8) + words(v, 4) for v in doubles])
    signed = [0, 1, -1, 3, -3, 16777215, 16777217, -16777217, 2147483647, -2147483648]
    unsigned = [0, 1, 3, 16777215, 16777217, 2147483647, 2147483648, 4294967295]
    result['signed_integers'] = ('integer', [[v & 0xffffffff] + words(v, 4) + words(v, 8) for v in signed])
    result['unsigned_integers'] = ('integer', [[v] + words(v, 4) + words(v, 8) for v in unsigned])
    reverse = [0.0, -0.0, 0.75, -0.75, 1.75, -1.75, 1234.75, -1234.75,
        2147483520.0, -2147483648.0, 2147483647.75, -2147483648.75,
        2147483648.0, 4294967040.0, 4294967295.75]
    for size, name in [(4, 'float'), (8, 'double')]:
        encoded = [(words(v, size), struct.unpack('<f' if size == 4 else '<d', struct.pack('<f' if size == 4 else '<d', v))[0]) for v in reverse]
        for signedness, minimum, maximum in [('signed', -2**31, 2**31), ('unsigned', 0, 2**32)]:
            rows = [(w + [0] if size == 4 else w) + [int(v) & 0xffffffff]
                for w, v in encoded if minimum <= int(v) < maximum]
            result[name + '_to_' + signedness] = ('reverse', rows)
    pairs = [(1.5, 2.25), (-7.5, 2.5), (7.5, -2.5), (-1.5, -2.25),
        (0.25, 0.125), (65536.0, 0.5), (2**-120, 0.5), (2**100, 2**-10)]
    result['float_arithmetic'] = ('arithmetic', [words(a, 4) + words(b, 4)
        + words(a+b, 4) + words(a-b, 4) + words(a*b, 4) + words(a/b, 4)
        for a, b in pairs])
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--qemu', default='qemu-mipsel')
    parser.add_argument('--output', type=Path, default=Path('.obj/mcg-conversions'))
    args = parser.parse_args()
    staging, output = args.staging.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    inputs = vectors()
    report = {'sourceRevision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'oracle': 'Python IEEE struct pack/unpack and int; target outputs compared as raw words',
        'vectorCounts': {name: len(rows) for name, (_, rows) in inputs.items()},
        'qemuVersion': subprocess.check_output([args.qemu, '--version'], text=True).splitlines()[0],
        'sources': {p: sha(ROOT / p) for p in ['mach/proto/mcg/treebuilder.c',
            'mach/mips/mcg/table',
            'tests/mips/conversions.c', 'tests/mips/conversion-functions.c', 'scripts/test-mcg-conversions.py']},
        'compilerSha256': sha(staging / 'lib/ack/linuxmips/mcg'), 'cases': []}
    for optimization in (0, 1):
        for negative in (False, True):
            directory = output / f'O{optimization}-negative{int(negative)}'
            directory.mkdir(exist_ok=True)
            for name in ['conversions.c', 'conversion-functions.c']:
                (directory / name).write_bytes((ROOT / 'tests/mips' / name).read_bytes())
            lines = []
            for name, (ctype, rows) in inputs.items():
                lines.append('static struct %s %s[] = {' % (ctype, name))
                for index, row in enumerate(rows):
                    row = list(row)
                    if negative and name == 'promotions' and index == 0:
                        row[-1] ^= 1
                    lines.append('{' + ','.join('0x%08xU' % v for v in row) + '},')
                lines.append('};')
            (directory / 'cases.h').write_text('\n'.join(lines) + '\n')
            command = [str(staging / 'bin/ack'), '-mlinuxmips', '-O' + str(optimization),
                '-o', 'program.exe', 'conversions.c', 'conversion-functions.c']
            compiled = subprocess.run(command, cwd=directory,
                env=os.environ | {'ACKDIR': str(staging)}, capture_output=True, timeout=60)
            row = {'optimization': optimization, 'negativeControl': negative,
                'oracleHeaderSha256': sha(directory / 'cases.h'), 'compileCommand': command,
                'compileExitCode': compiled.returncode,
                'compileLog': (compiled.stdout + compiled.stderr).decode(errors='replace'), 'passed': False}
            if compiled.returncode == 0:
                image = directory / 'program.exe'
                row['artifactSha256'] = sha(image)
                run = subprocess.run([args.qemu, str(image)], capture_output=True, timeout=30)
                expected = b'' if negative else b'MIPS conversions: passed\n'
                row.update(exitCode=run.returncode, stdoutHex=run.stdout.hex(), stderrHex=run.stderr.hex(),
                    expectedStdoutHex=expected.hex(),
                    passed=run.returncode == (1 if negative else 0) and run.stdout == expected and not run.stderr)
            report['cases'].append(row)
            print(directory.name, 'passed' if row['passed'] else 'FAILED', flush=True)
            if not row['passed']:
                print(json.dumps(row), flush=True)
    report['passed'] = all(row['passed'] for row in report['cases'])
    (output / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')
    return 0 if report['passed'] else 1

if __name__ == '__main__':
    raise SystemExit(main())
