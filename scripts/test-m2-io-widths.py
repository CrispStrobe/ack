#!/usr/bin/env python3
"""Exercise Modula-2 Unix/StripUnix and buffered I/O on real EM ABI models."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SOURCES = [
    'lang/m2/comp/main.c', 'lang/m2/libm2/Unix.def',
    'lang/m2/libm2/StripUnix.def', 'lang/m2/libm2/Streams.mod',
    'tests/m2-io-widths/TestIO.def', 'tests/m2-io-widths/oracle.c',
    'tests/m2-io-widths/io.mod', 'tests/m2-io-widths/aliases.mod',
    'scripts/test-m2-io-widths.py',
]
DIAGNOSTICS = (
    'Returned function result too small', 'Returned function result too large',
    'buffer resides in unallocated memory', 'Comparing undefined operand',
    'Conversion error', 'Actual memory contains mixed information',
)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command(argv, cwd, env, data=b''):
    result = {'argv': [str(p) for p in argv]}
    try:
        run = subprocess.run(argv, cwd=cwd, env=env, input=data,
                             capture_output=True, timeout=40)
        result.update(exitCode=run.returncode, timedOut=False,
                      stdoutHex=run.stdout.hex(), stderrHex=run.stderr.hex())
    except subprocess.TimeoutExpired as error:
        result.update(exitCode=None, timedOut=True,
                      stdoutHex=(error.stdout or b'').hex(),
                      stderrHex=(error.stderr or b'').hex())
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--runner', type=Path, required=True)
    parser.add_argument('--target', action='append', choices=['em22', 'em24', 'em44'])
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--skip-aliases', action='store_true',
                        help='retain an older compiler control before SYSTEM size aliases existed')
    args = parser.parse_args()
    stage, runner, out = args.staging.resolve(), args.runner.resolve(), args.output.resolve()
    if out.exists():
        parser.error('use a fresh output directory')
    if out.is_relative_to(stage):
        parser.error('output must be outside the installed compiler')
    out.mkdir(parents=True)
    tools = [runner, stage / 'bin/ack', stage / 'lib/ack/em_m2',
             stage / 'lib/ack/em_cemcom.ansi', stage / 'lib/ack/cpp.ansi',
             stage / 'lib/ack/em_opt', stage / 'lib/ack/em_ass']
    targets = args.target or ['em22', 'em24', 'em44']
    inputs = tools + [stage / 'share/ack' / target / name for target in targets
                      for name in ['libc.a', 'libmodula2.a', 'libsys.a', 'libend.a', 'modula2.m']]
    inputs += [stage / 'share/ack/include/modula2' / name
               for name in ['Unix.def', 'StripUnix.def', 'InOut.def', 'Streams.def']]
    report = {
        'schemaVersion': 1, 'status': 'failed',
        'scope': 'Direct foreign I/O ABI, real buffered input/output and independent wrong byte expectations; no language-wide conformance claim.',
        'sourceRevision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'sourceDirty': bool(subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=ROOT)),
        'sourcesSha256': {name: sha(ROOT / name) for name in SOURCES},
        'inputsSha256': {str(p): sha(p) for p in inputs},
        'skippedAliases': args.skip_aliases, 'cases': [],
    }
    env = os.environ | {'ACKDIR': str(stage)}
    receipt = out / 'qualification.json'

    def save():
        receipt.write_text(json.dumps(report, indent=2) + '\n')

    try:
        for target in targets:
            for opt in (0, 1):
                configurations = [('io', length, stripped, wrong)
                                  for length in ([4096] if target == 'em22' else [4096, 70000])
                                  for stripped in (False, True) for wrong in (False, True)]
                if not args.skip_aliases:
                    configurations.append(('aliases', 4096, False, False))
                for fixture, length, stripped, wrong in configurations:
                    name = f'{target}-O{opt}-{fixture}-{length}-strip{int(stripped)}-wrong{int(wrong)}'
                    directory = out / name
                    directory.mkdir()
                    for leaf in [fixture + '.mod', 'oracle.c', 'TestIO.def']:
                        shutil.copyfile(ROOT / 'tests/m2-io-widths' / leaf, directory / leaf)
                    data = bytes((i % 251) + 1 for i in range(length))
                    (directory / 'input.bin').write_bytes(data)
                    artifact, oracle = directory / 'program.out', directory / 'oracle.o'
                    row = {'name': name, 'target': target, 'optimization': opt,
                           'fixture': fixture, 'transferBytes': length,
                           'strippedRead': stripped, 'wrongExpectation': wrong, 'passed': False}
                    report['cases'].append(row)
                    base = [str(stage / 'bin/ack'), '-m' + target, '-O' + str(opt)]
                    row['oracleBuild'] = built = command(
                        [*base, '-DTRANSFER_BYTES=' + str(length), '-c', '-o', str(oracle),
                         str(directory / 'oracle.c')], directory, env)
                    if built['exitCode'] != 0:
                        save()
                        continue
                    count = str(length) + ('D' if length > 32767 else '')
                    row['compile'] = built = command(
                        [*base, '-DTRANSFER_BYTES=' + count,
                         '-DUSE_STRIPPED=' + str(int(stripped)),
                         '-DWRONG_EXPECTATION=' + str(int(wrong)),
                         '-o', str(artifact), str(directory / (fixture + '.mod')), str(oracle)],
                        directory, env)
                    if built['exitCode'] == 0 and artifact.is_file():
                        row['artifactSha256'] = sha(artifact)
                        row['execution'] = run = command([str(runner), str(artifact)], directory, env, b'Q\n')
                        expected = (b'M2 I/O widths: rejected wrong expectation\n' if wrong else
                                    (b'M2 buffered I/O\n' if fixture == 'io' else b'') + b'M2 I/O widths: passed\n')
                        expected_files = {} if wrong or fixture == 'aliases' else {
                            'raw.bin': data, 'buffered.bin': bytes(65 + i % 26 for i in range(3000))}
                        files_ok = True
                        row['files'] = {}
                        for leaf in ['raw.bin', 'buffered.bin']:
                            path = directory / leaf
                            content = path.read_bytes() if path.exists() else None
                            row['files'][leaf] = {'exists': path.exists(),
                                                 'sha256': sha(path) if path.exists() else None}
                            files_ok = files_ok and content == expected_files.get(leaf)
                        messages = directory / 'int.mess'
                        row['interpreterMessages'] = messages.read_text() if messages.exists() else ''
                        row['expectedStdoutHex'] = expected.hex()
                        row['passed'] = (run['exitCode'] == (91 if wrong else 0)
                                         and not run['timedOut'] and run['stdoutHex'] == expected.hex()
                                         and run['stderrHex'] == '' and files_ok
                                         and not any(message in row['interpreterMessages'] for message in DIAGNOSTICS))
                    print(name, 'passed' if row['passed'] else 'FAILED', flush=True)
                    save()
        if report['inputsSha256'] != {str(p): sha(p) for p in inputs}:
            raise RuntimeError('compiler/runtime inputs changed during qualification')
        if report['sourcesSha256'] != {name: sha(ROOT / name) for name in SOURCES}:
            raise RuntimeError('tested source changed during qualification')
        report['status'] = 'passed' if report['cases'] and all(row['passed'] for row in report['cases']) else 'failed'
    except Exception as error:
        report['error'] = str(error)
    finally:
        save()
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
