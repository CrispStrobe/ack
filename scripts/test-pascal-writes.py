#!/usr/bin/env python3
"""Exercise Pascal string/Boolean output and the compact eight-byte buffers.

The longer formatting regression uses STC12's larger RAM. The unchanged hello
fixture crosses two eight-byte buffer boundaries on STC89 and STC15W. UART
output must match exactly, including the final platform exit-status byte.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--emu8051-run', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=Path('.obj/pascal-writes'))
    args = parser.parse_args()
    staging = args.staging.resolve()
    runner = args.emu8051_run.resolve()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    cases = [
        (target, part, 'tests/wasm/pascal/hello.p', b'ACK wasm Pascal/CPM\n\0')
        for target, part in [('stc89', 2), ('stc15w', 3), ('stc12', 0)]
    ]
    cases.append(('stc12', 0, 'tests/smallboard-runtime/pascal-writes.p',
        b'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789abcdefghijklmno\n'
        b'  ababc  q\n truefalsetru  false\n\0'))
    report = {
        'sourceRevision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'scope': 'Exact console output under CPU emulation; no physical-board claim',
        'runnerSha256': sha(runner.read_bytes()),
        'compilerSha256': sha((staging / 'bin/ack').read_bytes()),
        'harnessSha256': sha(Path(__file__).read_bytes()),
        'cases': [],
    }
    for target, part, fixture, expected in cases:
        for optimization in (0, 1):
            name = f'{target}-{Path(fixture).stem}-O{optimization}'
            directory = output / name
            directory.mkdir(exist_ok=True)
            source = (ROOT / fixture).read_bytes()
            (directory / 'main.p').write_bytes(source)
            command = [str(staging / 'bin/ack'), '-m' + target, '-O' + str(optimization),
                       '-o', 'program.ihx', 'main.p']
            compiled = subprocess.run(command, cwd=directory,
                env=os.environ | {'ACKDIR': str(staging)}, capture_output=True, timeout=60)
            row = {'target': target, 'fixture': fixture, 'optimization': optimization,
                   'sourceSha256': sha(source), 'compileCommand': command,
                   'compileExitCode': compiled.returncode,
                   'compileLog': (compiled.stdout + compiled.stderr).decode(errors='replace'),
                   'passed': False}
            if compiled.returncode == 0:
                image = directory / 'program.ihx'
                row['artifactSha256'] = sha(image.read_bytes())
                command = [str(runner), '-p', str(part), '-n', '100000000', str(image)]
                run = subprocess.run(command, input=b'', capture_output=True, timeout=30)
                row.update(runCommand=command, exitCode=run.returncode,
                    stdoutHex=run.stdout.hex(), expectedHex=expected.hex(),
                    runStderr=run.stderr.decode(errors='replace'),
                    passed=run.returncode == 0 and run.stdout == expected)
            report['cases'].append(row)
            print(name, 'passed' if row['passed'] else 'FAILED', flush=True)
            if not row['passed']:
                print(json.dumps(row), flush=True)
    report['passed'] = all(row['passed'] for row in report['cases'])
    (output / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')
    return 0 if report['passed'] else 1

if __name__ == '__main__':
    raise SystemExit(main())
