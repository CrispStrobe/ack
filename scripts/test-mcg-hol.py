#!/usr/bin/env python3
"""Execute independent HOL scope, full allocation and initializer controls."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--platform', choices=['linuxmips', 'linux386'], default='linuxmips')
    parser.add_argument('--qemu')
    parser.add_argument('--output', type=Path, default=Path('.obj/mcg-hol'))
    args = parser.parse_args()
    staging, out = args.staging.resolve(), args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    runner = Path(shutil.which(args.qemu or ('qemu-mipsel' if args.platform == 'linuxmips' else 'qemu-i386'))).resolve()
    patterns = [bytes(4), bytes([173]), struct.pack('<H', 0x1234), struct.pack('<I', 0x80000000),
        struct.pack('<Q', 0x12345678), struct.pack('<f', 1.5), struct.pack('<d', 1.5)]
    oracle = 'static const unsigned char initial_bytes[7][64] = {\n' + ',\n'.join(
        '{' + ','.join(str(byte) for byte in pattern * (64 // len(pattern))) + '}'
        for pattern in patterns) + '\n};\n'
    report = {'sourceRevision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'sourceDirty': bool(subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=ROOT)),
        'sources': {p: sha(ROOT / p) for p in ['mach/proto/mcg/parse_em.c', 'mach/proto/mcg/treebuilder.c', 'mach/proto/mcg/data.c',
            'tests/mips/hol-patterns.c', 'tests/mips/hol-patterns.e', 'scripts/test-mcg-hol.py']},
        'platform': args.platform, 'backendSha256': sha(staging / ('lib/ack/' + args.platform) / ('mcg' if args.platform == 'linuxmips' else 'ncg')),
        'compilerSha256': sha(staging / 'bin/ack'), 'runnerSha256': sha(runner),
        'scope': 'Anonymous CON/ROM/BSS fragments and section transitions; twelve separate HOL allocations; inherited and implicit scope; byte/half/word/wide/float/double/data/procedure/instruction-label initialization; all numeric global load/store/address/increment/decrement/zero operations. Python literal/IEEE bytes provide the numeric initializer oracle.',
        'cases': []}
    modes = [('positive', 0), ('wrong-pattern', 1), ('wrong-scope', 2), ('wrong-fragment', 3)]
    if args.platform == 'linuxmips':
        modes.append(('invalid-size', 0))
    for optimization in (0, 1):
        for mode, negative in modes:
            directory = out / f'{mode}-O{optimization}'
            directory.mkdir(exist_ok=True)
            for ext in ('c', 'e'):
                source = (ROOT / 'tests/mips' / ('hol-patterns.' + ext)).read_text()
                if mode == 'invalid-size' and ext == 'e':
                    source = source.replace('hol 64,1.5F8,1', 'hol 12,1.5F8,1')
                (directory / ('main.c' if ext == 'c' else 'patterns.e')).write_text(source)
            (directory / 'hol-cases.h').write_text(oracle)
            image = directory / 'program.bin'
            command = [str(staging / 'bin/ack'), '-m' + args.platform, '-O' + str(optimization),
                '-DWRONG_EXPECTATION=' + str(negative), 'main.c', 'patterns.e', '-o', str(image)]
            compiled = subprocess.run(command, cwd=directory, env=os.environ | {'ACKDIR': str(staging)},
                                      capture_output=True, timeout=60)
            row = {'mode': mode, 'optimization': optimization, 'compileCommand': command,
                'sourceSha256': {p: sha(directory / p) for p in ('main.c', 'patterns.e', 'hol-cases.h')},
                'compileExitCode': compiled.returncode, 'compileStdoutHex': compiled.stdout.hex(),
                'compileStderrHex': compiled.stderr.hex(), 'passed': False}
            if mode == 'invalid-size':
                row['passed'] = compiled.returncode != 0 and b'BSS/HOL size is not a multiple' in compiled.stderr
            elif compiled.returncode == 0:
                run = subprocess.run([str(runner), str(image)], capture_output=True, timeout=30)
                expected = b'MIPS HOL scopes and patterns: ' + (b'failed\n' if negative else b'passed\n')
                row.update(artifactSha256=sha(image), artifactBytes=image.stat().st_size, exitCode=run.returncode,
                    stdoutHex=run.stdout.hex(), stderrHex=run.stderr.hex(), expectedStdoutHex=expected.hex(),
                    passed=run.returncode == int(bool(negative)) and run.stdout == expected and not run.stderr)
            report['cases'].append(row)
            print(directory.name, 'passed' if row['passed'] else 'FAILED', flush=True)
            if not row['passed']:
                print(json.dumps(row), flush=True)
    report['passed'] = all(row['passed'] for row in report['cases'])
    (out / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
