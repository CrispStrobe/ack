#!/usr/bin/env python3
"""Execute Pascal nonlocal jumps and value-array copies across EM pointer widths."""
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
    parser.add_argument('--output', type=Path, default=Path('.obj/pascal-pointer-widths'))
    args = parser.parse_args()
    stage, runner, out = args.staging.resolve(), args.runner.resolve(), args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    fixtures = [('nonlocal-goto', 'nonlocal', '(total = 188)', '(total = 189)'),
                ('conformant-copy', 'conformant', '(sum = 126)', '(sum = 127)')]
    sources = ['lang/pc/comp/code.c', 'lang/pc/libpc/gto.e', 'scripts/test-pascal-pointer-widths.py']
    sources += ['tests/pascal-pointers/' + name + '.p' for name, _, _, _ in fixtures]
    report = {
        'sourceRevision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'sourceDirty': bool(subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=ROOT)),
        'sourcesSha256': {p: sha(ROOT / p) for p in sources},
        'toolsSha256': {str(p): sha(p) for p in [runner, stage / 'bin/ack', stage / 'lib/ack/em_pc',
            stage / 'lib/ack/em_opt', stage / 'lib/ack/em_ass']},
        'runtimeSha256': {}, 'cases': []}
    for target in args.target or ['em22', 'em44']:
        report['runtimeSha256'][target] = {name: sha(stage / 'share/ack' / target / name)
            for name in ['libpascal.a', 'libc.a', 'libsys.a', 'libend.a', 'pascal.m']}
        for name, label, correct, wrong in fixtures:
            original = (ROOT / 'tests/pascal-pointers' / (name + '.p')).read_text()
            assert original.count(correct) == 1
            for opt in (0, 1):
                for negative in (False, True):
                    directory = out / f'{target}-{name}-O{opt}-negative{int(negative)}'
                    directory.mkdir(exist_ok=True)
                    source = directory / 'main.p'
                    source.write_text(original.replace(correct, wrong) if negative else original)
                    binary = directory / 'program.out'
                    command = [str(stage / 'bin/ack'), '-m' + target, '-O' + str(opt),
                        '-o', str(binary), str(source)]
                    built = subprocess.run(command, cwd=directory, env=os.environ | {'ACKDIR': str(stage)},
                        capture_output=True, timeout=60)
                    row = {'target': target, 'fixture': name, 'optimization': opt,
                        'wrongExpectation': negative, 'fixtureSha256': sha(source), 'compileCommand': command,
                        'compileExitCode': built.returncode, 'compileStdoutHex': built.stdout.hex(),
                        'compileStderrHex': built.stderr.hex(), 'passed': False}
                    if built.returncode == 0:
                        ran = subprocess.run([str(runner), str(binary)], cwd=directory, capture_output=True, timeout=30)
                        expected = ('Pascal ' + label + ' pointers ' +
                            ('rejected expectation' if negative else 'passed') + '\n').encode()
                        row.update(artifactSha256=sha(binary), exitCode=ran.returncode,
                            stdoutHex=ran.stdout.hex(), stderrHex=ran.stderr.hex(),
                            passed=ran.returncode == 0 and ran.stdout == expected and not ran.stderr)
                        messages = directory / 'int.mess'
                        if messages.exists():
                            row['interpreterMessages'] = messages.read_text()
                            row['passed'] = row['passed'] and not any(text in row['interpreterMessages'] for text in
                                ['Returned function result too small', 'Comparing undefined operand',
                                 'Conversion error', 'Actual memory contains mixed information', 'Trap:'])
                    report['cases'].append(row)
                    print(directory.name, 'passed' if row['passed'] else 'FAILED', flush=True)
    report['passed'] = all(row['passed'] for row in report['cases'])
    (out / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
