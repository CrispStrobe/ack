#!/usr/bin/env python3
"""Check EM size_t/ssize_t read/write widths, EOF, zero counts and errno."""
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
    parser.add_argument('--staging', required=True, type=Path)
    parser.add_argument('--runner', required=True, type=Path)
    parser.add_argument('--target', choices=['em22', 'em24', 'em44'], action='append')
    parser.add_argument('--output', type=Path, default=Path('.obj/em-io-widths'))
    args = parser.parse_args()
    stage, runner, out = args.staging.resolve(), args.runner.resolve(), args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    report = {'sourceRevision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'sourceDirty': bool(subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=ROOT)),
        'sourcesSha256': {path: sha(ROOT / path) for path in ['plat/em/libsys/read.e', 'plat/em/libsys/write.e',
            'tests/int/io-widths.c', 'scripts/test-em-io-widths.py']},
        'toolsSha256': {str(p): sha(p) for p in [runner, stage / 'bin/ack', stage / 'lib/ack/em_cemcom.ansi',
            stage / 'lib/ack/em_opt', stage / 'lib/ack/em_ass']}, 'runtimeSha256': {}, 'cases': []}
    for target in args.target or ['em22', 'em44']:
        report['runtimeSha256'][target] = {name: sha(stage / 'share/ack' / target / name)
            for name in ['libc.a', 'libsys.a', 'libend.a', 'c-ansi.m']}
        length = 4096 if target == 'em22' else 70000
        data = bytes((i * 29 + 7) & 255 for i in range(length))
        for opt in (0, 1):
            for wrong in (False, True):
                directory = out / f'{target}-O{opt}-negative{int(wrong)}'
                directory.mkdir(exist_ok=True)
                (directory / 'input.bin').write_bytes(data)
                (directory / 'output.bin').unlink(missing_ok=True)
                source = directory / 'main.c'
                source.write_bytes((ROOT / 'tests/int/io-widths.c').read_bytes())
                binary = directory / 'program.out'
                command = [str(stage / 'bin/ack'), '-m' + target, '-O' + str(opt),
                    '-DWRONG_EXPECTATION=' + str(int(wrong)), '-o', str(binary), str(source)]
                built = subprocess.run(command, cwd=directory, env=os.environ | {'ACKDIR': str(stage)}, capture_output=True, timeout=60)
                row = {'target': target, 'optimization': opt, 'wrongExpectation': wrong,
                    'transferBytes': length, 'inputSha256': sha(directory / 'input.bin'), 'compileCommand': command,
                    'compileExitCode': built.returncode, 'compileStdoutHex': built.stdout.hex(),
                    'compileStderrHex': built.stderr.hex(), 'passed': False}
                if built.returncode == 0:
                    ran = subprocess.run([str(runner), str(binary)], cwd=directory, capture_output=True, timeout=30)
                    expected = b'EM IO widths: rejected wrong expectation\n' if wrong else b'EM IO widths: passed\n'
                    output = directory / 'output.bin'
                    content_ok = not output.exists() if wrong else output.exists() and output.read_bytes() == data
                    row.update(artifactSha256=sha(binary), exitCode=ran.returncode, stdoutHex=ran.stdout.hex(),
                        stderrHex=ran.stderr.hex(), outputFileMatches=content_ok,
                        passed=ran.returncode == int(wrong) and ran.stdout == expected and not ran.stderr and content_ok)
                    if output.exists():
                        row.update(outputBytes=output.stat().st_size, outputSha256=sha(output))
                    messages = directory / 'int.mess'
                    if messages.exists():
                        row['interpreterMessages'] = messages.read_text()
                        row['passed'] = row['passed'] and not any(text in row['interpreterMessages'] for text in
                            ['Returned function result too small', 'Comparing undefined operand',
                             'Conversion error', 'Actual memory contains mixed information'])
                report['cases'].append(row)
                print(directory.name, 'passed' if row['passed'] else 'FAILED', flush=True)
    report['passed'] = all(row['passed'] for row in report['cases'])
    (out / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
