#!/usr/bin/env python3
"""Check that real 8051 interrupts preserve the suspended main EM stack.

A volatile local array makes the main positive's ISR frame use 32 bytes with
the retained backend. Its checksum and main's address-taken startup arguments
are checked independently. Controls disable the interrupt, use a smaller ISR,
and deliberately request a wrong argument value. UART bytes, including the
platform's exit byte, must match exactly. This is a fixed-frame regression,
not an assertion that arbitrary ISR frames fit the reserved stack.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
TARGETS = {'stc12': 0, 'stc15': 1, 'stc89': 2, 'stc15w': 3, 'mcs51': 2}
CASES = [
    ('interrupt', [], b'\x00'),
    ('no-interrupt', ['-DINTERRUPT=0'], b'\x00'),
    ('small-interrupt', ['-DISR_BYTES=8'], b'\x00'),
    ('wrong-argument', ['-DEXPECT_ARGC=1'], b'\x49'),
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--emu8051-run', type=Path, required=True)
    parser.add_argument('--target', choices=tuple(TARGETS), action='append')
    parser.add_argument('--output', type=Path, default=Path('.obj/i51-interrupt-stack'))
    args = parser.parse_args()
    staging, runner, output = (p.resolve() for p in
                              (args.staging, args.emu8051_run, args.output))
    output.mkdir(parents=True, exist_ok=True)
    ack = staging / 'bin/ack'
    fixture = ROOT / 'tests/i51/interrupt-stack.c'
    include = ROOT / 'mach/i51/tests'
    source = fixture.read_bytes()
    env = os.environ | {'ACKDIR': str(staging)}
    targets = args.target or list(TARGETS)
    inventory = {str(p.relative_to(staging)): sha(p)
                 for p in sorted(staging.rglob('*')) if p.is_file()}
    report = {
        'schemaVersion': 1,
        'scope': 'Fixed ISR-frame regression on CPU emulation; no physical-board claim',
        'sourceRevision': subprocess.check_output(
            ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'sourceStatus': subprocess.check_output(
            ['git', 'status', '--porcelain'], cwd=ROOT, text=True),
        'harnessSha256': sha(Path(__file__)),
        'fixtureSha256': sha(fixture),
        'partHeaderSha256': sha(include / 'part.h'),
        'runnerSha256': sha(runner),
        'stagingSha256': inventory,
        'stagingInventorySha256': hashlib.sha256(
            json.dumps(inventory, sort_keys=True, separators=(',', ':')).encode()).hexdigest(),
        'cases': [],
    }

    def save():
        (output / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')

    for target in targets:
        for optimization in (0, 1):
            for case, defines, expected in CASES:
                name = f'{target}-O{optimization}-{case}'
                directory = output / name
                directory.mkdir(exist_ok=True)
                (directory / 'main.c').write_bytes(source)
                image = directory / 'program.ihx'
                image.unlink(missing_ok=True)
                command = [str(ack), '-m' + target, '-O' + str(optimization),
                           '-I' + str(include), *defines, '-o', image.name, 'main.c']
                row = {'name': name, 'target': target, 'optimization': optimization,
                       'fixture': str(fixture.relative_to(ROOT)), 'defines': defines,
                       'compileCommand': command, 'expectedHex': expected.hex(), 'passed': False}
                report['cases'].append(row)
                try:
                    built = subprocess.run(command, cwd=directory, env=env,
                                           capture_output=True, timeout=60)
                    (directory / 'compile.stdout').write_bytes(built.stdout)
                    (directory / 'compile.stderr').write_bytes(built.stderr)
                    row.update(compileExitCode=built.returncode,
                               compileStdout=built.stdout.decode(errors='replace'),
                               compileStderr=built.stderr.decode(errors='replace'))
                    if built.returncode == 0 and image.is_file():
                        row['artifactSha256'] = sha(image)
                        command = [str(runner), '-p', str(TARGETS[target]),
                                   '-n', '10000000', str(image)]
                        run = subprocess.run(command, input=b'', capture_output=True, timeout=30)
                        (directory / 'uart.bin').write_bytes(run.stdout)
                        (directory / 'run.stderr').write_bytes(run.stderr)
                        row.update(runCommand=command, exitCode=run.returncode,
                                   stdoutHex=run.stdout.hex(), stderrHex=run.stderr.hex(),
                                   passed=run.returncode == 0 and run.stdout == expected
                                          and run.stderr == b'')
                    if case == 'interrupt':
                        # Keep the generated frame layout for the exact measured source.
                        assembly = subprocess.run(
                            [str(ack), '-m' + target, '-O' + str(optimization),
                             '-I' + str(include), '-c.s', '-o', 'program.s', 'main.c'],
                            cwd=directory, env=env, capture_output=True, timeout=60)
                        row['assemblyExitCode'] = assembly.returncode
                        if assembly.returncode != 0:
                            row['passed'] = False
                            row['assemblyStderr'] = assembly.stderr.decode(errors='replace')
                        else:
                            row['assemblySha256'] = sha(directory / 'program.s')
                except subprocess.TimeoutExpired as error:
                    row.update(passed=False, error='bounded subprocess timed out',
                               timedOutCommand=error.cmd,
                               partialStdoutHex=(error.stdout or b'').hex(),
                               partialStderrHex=(error.stderr or b'').hex())
                print(name, 'passed' if row['passed'] else 'FAILED', flush=True)
                if not row['passed']:
                    print(json.dumps(row), flush=True)
                save()
    report['passed'] = len(report['cases']) == len(targets) * 2 * len(CASES) and all(
        row['passed'] for row in report['cases'])
    save()
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
