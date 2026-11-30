#!/usr/bin/env python3
"""Check EM console lseek refusal, result width and monitor stack consumption."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--runner', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=Path('.obj/emvm-console'))
    args = parser.parse_args()
    staging, runner, output = args.staging.resolve(), args.runner.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    fixture = ROOT / 'tests/wasm/emvm-console-seek.c'
    rows = []
    for target in ('em22', 'emvm'):
        for optimize in (0, 1):
            path = output / (target + '-O' + str(optimize))
            path.mkdir(exist_ok=True)
            (path / 'main.c').write_bytes(fixture.read_bytes())
            command = [str(staging / 'bin/ack'), '-m' + target, '-O' + str(optimize),
                       '-o', 'program.out', 'main.c']
            compiled = subprocess.run(command, cwd=path, env=os.environ | {'ACKDIR': str(staging)},
                                      capture_output=True, timeout=60)
            row = dict(target=target, optimize=optimize, compileCommand=command,
                       compileExit=compiled.returncode,
                       compileLog=(compiled.stdout + compiled.stderr).decode(errors='replace'), passed=False)
            if compiled.returncode == 0:
                image = path / 'program.out'
                executed = subprocess.run([str(runner), str(image)], capture_output=True, timeout=15)
                expected = b'EM console seek limits: 75 checks passed\n'
                row.update(artifactSha256=sha(image), exitCode=executed.returncode,
                           stdout=executed.stdout.decode(errors='replace'),
                           stderr=executed.stderr.decode(errors='replace'),
                           passed=executed.returncode == 0 and executed.stdout == expected)
            rows.append(row)
    report = dict(schemaVersion=1, status='passed' if all(row['passed'] for row in rows) else 'failed',
                  fixtureSha256=sha(fixture), runnerSha256=sha(runner),
                  runnerSourceSha256=sha(ROOT / 'util/emvm/emvm.c'),
                  compilerSha256=sha(staging / 'bin/ack'), cases=rows)
    (output / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')
    print('EM console seek controls:', report['status'], str(output / 'qualification.json'))
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
