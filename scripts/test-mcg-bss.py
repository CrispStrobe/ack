#!/usr/bin/env python3
"""Check optional BSS patterns, full reserved size and required initialization."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--qemu', default='qemu-mipsel')
    parser.add_argument('--output', type=Path, default=Path('.obj/mcg-bss'))
    args = parser.parse_args()
    staging, out = args.staging.resolve(), args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    runner = Path(shutil.which(args.qemu)).resolve()
    report = {'sourceRevision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'sourceDirty': bool(subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=ROOT)),
        'sources': {p: sha(ROOT / p) for p in ['mach/proto/mcg/parse_em.c', 'mach/proto/mcg/data.c',
            'tests/mips/bss-patterns.c', 'tests/mips/bss-patterns.e', 'scripts/test-mcg-bss.py']},
        'backendSha256': sha(staging / 'lib/ack/linuxmips/mcg'),
        'compilerSha256': sha(staging / 'bin/ack'), 'runnerSha256': sha(runner),
        'scope': 'Optional initialization permits ordinary BSS; required zero remains zero; unsupported required nonzero word remains an explicit compile rejection.',
        'cases': []}
    for optimization in (0, 1):
        for mode in ('positive', 'wrong-byte', 'required-nonzero'):
            directory = out / f'{mode}-O{optimization}'
            directory.mkdir(exist_ok=True)
            for ext in ('c', 'e'):
                source = (ROOT / 'tests/mips' / ('bss-patterns.' + ext)).read_text()
                if mode == 'required-nonzero' and ext == 'e':
                    source = source.replace('bss 64,-2147483648,0', 'bss 64,-2147483648,1')
                (directory / ('main.c' if ext == 'c' else 'patterns.e')).write_text(source)
            image = directory / 'program.bin'
            command = [str(staging / 'bin/ack'), '-mlinuxmips', '-O' + str(optimization),
                '-DWRONG_EXPECTATION=' + str(int(mode == 'wrong-byte')), 'main.c', 'patterns.e', '-o', str(image)]
            compiled = subprocess.run(command, cwd=directory, env=os.environ | {'ACKDIR': str(staging)},
                                      capture_output=True, timeout=60)
            row = {'mode': mode, 'optimization': optimization, 'compileCommand': command,
                'sourceSha256': {p: sha(directory / p) for p in ('main.c', 'patterns.e')},
                'compileExitCode': compiled.returncode, 'compileStdoutHex': compiled.stdout.hex(),
                'compileStderrHex': compiled.stderr.hex(), 'passed': False}
            if mode == 'required-nonzero':
                row['passed'] = compiled.returncode != 0 and b'non-zero-initialised bss not supported' in compiled.stderr
            elif compiled.returncode == 0:
                run = subprocess.run([str(runner), str(image)], capture_output=True, timeout=30)
                expected = b'MIPS BSS patterns: passed\n' if mode == 'positive' else b'MIPS BSS patterns: failed\n'
                row.update(artifactSha256=sha(image), exitCode=run.returncode,
                    stdoutHex=run.stdout.hex(), stderrHex=run.stderr.hex(), expectedStdoutHex=expected.hex(),
                    passed=run.returncode == int(mode == 'wrong-byte') and run.stdout == expected and not run.stderr)
            report['cases'].append(row)
            print(directory.name, 'passed' if row['passed'] else 'FAILED', flush=True)
            if not row['passed']:
                print(json.dumps(row), flush=True)
    report['passed'] = all(row['passed'] for row in report['cases'])
    (out / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
