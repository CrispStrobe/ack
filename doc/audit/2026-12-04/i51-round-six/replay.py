#!/usr/bin/env python3
"""Run the i51 setjmp, loop, idata, and startup regressions on five emulated parts."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--source', required=True, type=Path)
parser.add_argument('--staging', required=True, type=Path)
parser.add_argument('--emulator', required=True, type=Path)
parser.add_argument('--report', required=True, type=Path)
args = parser.parse_args()
source = args.source.resolve()
sdk = args.staging.resolve()
ack = sdk / 'bin/ack'
emulator = args.emulator.resolve()
testlib = source / 'tests/plat/lib'
testdir = source / 'mach/i51/tests'
expected = b'@@FINISHED\n\0'
boards = {'stc12': 0, 'stc15': 1, 'stc89': 2, 'stc15w': 3, 'mcs51': 2}
fixtures = ('setjmpvolatile', 'setjmplocal', 'loopentry', 'idata4', 'reset')
profiles = {'default': [], 'O1': ['-O'], 'O2': ['-O2'], 'O3': ['-O3']}
build_env = dict(os.environ, ACKDIR=str(sdk))

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def git(*argv):
    return subprocess.check_output(['git', *argv], cwd=source, text=True).strip()

def run(command, cwd):
    return subprocess.run(command, cwd=cwd, env=build_env, stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=150)

report = {'commit': git('rev-parse', 'HEAD'), 'tree': git('rev-parse', 'HEAD^{tree}'),
          'trackedChanges': git('status', '--porcelain', '--untracked-files=no'),
          'driverSha256': digest(ack), 'emulatorSha256': digest(emulator),
          'emulatorPinFromWorkflow': 'df59238dbd557083b1270a1f8d615099431b722a',
          'harnessSha256': digest(Path(__file__)), 'expectedStdoutHex': expected.hex(),
          'cycleLimit': 2000000000, 'optimizationFlags': profiles, 'partIds': boards,
          'fixturesSha256': {f: digest(testdir/(f+'.c')) for f in fixtures},
          'supportSourceSha256': digest(testlib/'test.c'), 'boards': {}, 'cases': []}
if report['trackedChanges']:
    raise SystemExit('The source tree has tracked changes.')
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    for target, part in boards.items():
        folder = tmp / target
        folder.mkdir()
        support = folder / 'test.o'
        driver = [ack, '-m'+target]
        build = run(driver + ['-O', '-c', '-o', support, testlib/'test.c'], folder)
        if build.returncode:
            raise SystemExit(f'{target}: support build failed: {build.stderr!r}')
        report['boards'][target] = {'backendSha256': digest(sdk/'lib/ack'/target/'be'),
                                    'supportObjectSha256': digest(support)}
        for profile, flags in profiles.items():
            for fixture in fixtures:
                cell = folder / profile / fixture
                cell.mkdir(parents=True)
                image = cell / 'firmware.ihx'
                cc = run(driver + flags + ['-I'+str(testlib), '-.c', '-o', image,
                                           testdir/(fixture+'.c'), support], cell)
                row = {'target': target, 'profile': profile, 'fixture': fixture,
                       'compileStatus': cc.returncode, 'compileStdoutHex': cc.stdout.hex(),
                       'compileStderrHex': cc.stderr.hex(), 'passed': False}
                if cc.returncode == 0:
                    observed = run([emulator, '-p', str(part), '-n',
                                    str(report['cycleLimit']), image], cell)
                    row.update(imageSha256=digest(image), exitCode=observed.returncode,
                               stdoutHex=observed.stdout.hex(), stderrHex=observed.stderr.hex(),
                               passed=(observed.returncode == 0 and observed.stdout == expected
                                       and observed.stderr == b''))
                report['cases'].append(row)
report['passed'] = sum(r['passed'] for r in report['cases'])
report['total'] = len(report['cases'])
payload = json.dumps(report, indent=2).encode('utf-8') + b'\n'
args.report.write_bytes(gzip.compress(payload, mtime=0))
print(f"{report['passed']}/{report['total']}, {args.report}, SHA-256 {digest(args.report)}")
raise SystemExit(0 if report['passed'] == report['total'] == 100 else 1)
