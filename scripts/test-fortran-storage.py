#!/usr/bin/env python3
"""Check Fortran FORMAT growth, allocation failure and all 100 unit IDs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
TARGETS = {'linux386': 'qemu-i386', 'linux68k': 'qemu-m68k',
           'linuxmips': 'qemu-mipsel', 'linuxppc': 'qemu-ppc'}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(command, directory, env):
    result = subprocess.run([str(x) for x in command], cwd=directory,
                            env=env, capture_output=True, timeout=60)
    return {'command': [str(x) for x in command], 'exitCode': result.returncode,
            'stdoutHex': result.stdout.hex(), 'stderrHex': result.stderr.hex()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=Path('.obj/fortran-storage'))
    args = parser.parse_args()
    staging, out = args.staging.resolve(), args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    env = os.environ | {'ACKDIR': str(staging)}
    sources = ['lang/fortran/lib/libI77/' + name for name in
        ['fmt.c', 'fmt.h', 'units.c', 'fio.h', 'inquire.c', 'close.c', 'dfe.c']]
    sources += ['tests/fortran/' + name for name in
        ['storage-host.c', 'format-growth.f', 'unit-pages.f']]
    sources += ['scripts/test-fortran-storage.py']
    report = {'sourceRevision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'sources': {p: sha(ROOT / p) for p in sources},
        'scope': 'Host ASan/UBSan allocation controls and Linux CPU emulation; no physical hardware claim',
        'host': [], 'targets': [],
        'runtimeSha256': {t: sha(staging / 'share/ack' / t / 'libfortran.a') for t in TARGETS}}
    save = lambda: (out / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')
    host = out / 'host'
    host.mkdir(exist_ok=True)
    flags = ['-std=c89', '-w', '-fno-strict-aliasing', '-fsanitize=address,undefined',
        '-fno-sanitize-recover=all', '-DF77_NO_STAT', '-DSkip_f2c_Undefs', '-Derrno=f77_errno',
        '-I' + str(ROOT / 'lang/fortran/comp'), '-I' + str(ROOT / 'lang/fortran/lib/libI77')]
    objects = []
    for name in ['fmt', 'units']:
        obj = host / (name + '.o')
        command = ['cc', *flags, '-Dmalloc=test_malloc', '-Dfree=test_free', '-c',
            ROOT / 'lang/fortran/lib/libI77' / (name + '.c'), '-o', obj]
        result = run(command, host, env)
        if result['exitCode']:
            raise RuntimeError(json.dumps(result))
        objects.append(obj)
    for negative in (False, True):
        image = host / ('negative' if negative else 'positive')
        compiled = run(['cc', *flags, '-DWRONG_EXPECTATION=' + str(int(negative)),
            ROOT / 'tests/fortran/storage-host.c', *objects, '-o', image], host, env)
        # LeakSanitizer cannot inspect processes under this executor's ptrace;
        # address/undefined checks remain active, and the caches stay reachable.
        executed = run([image], host, env | {'ASAN_OPTIONS': 'detect_leaks=0'})
        expected = b'Fortran storage: failed\n' if negative else b'Fortran storage: 1023 checks passed\n'
        expected_error = b'' if negative else b'format too complicated:\n'
        row = {'negativeControl': negative, 'compile': compiled, 'run': executed,
            'passed': compiled['exitCode'] == 0 and executed['exitCode'] == int(negative)
            and bytes.fromhex(executed['stdoutHex']) == expected
            and bytes.fromhex(executed['stderrHex']) == expected_error}
        report['host'].append(row)
        save()
        print('host', negative, 'passed' if row['passed'] else 'FAILED', flush=True)
    for target, emulator in TARGETS.items():
        for fixture in ['format-growth', 'unit-pages']:
            for optimization in (0, 1):
                for negative in (False, True):
                    directory = out / f'{target}-{fixture}-O{optimization}-negative{int(negative)}'
                    directory.mkdir(exist_ok=True)
                    if (directory / 'unit99.dat').exists():
                        raise RuntimeError('test directory contains an old unit99.dat')
                    source = (ROOT / 'tests/fortran' / (fixture + '.f')).read_text()
                    if negative:
                        old, new = ('J.NE.37', 'J.NE.38') if fixture == 'format-growth' else ('NUMBER.NE.I)', 'NUMBER.NE.I+1)')
                        if source.count(old) != 1:
                            raise ValueError('negative-control replacement is not unique')
                        source = source.replace(old, new)
                    (directory / 'main.f').write_text(source)
                    image = directory / 'program.bin'
                    compiled = run([staging / 'bin/ack', '-m' + target, '-O' + str(optimization),
                        '-w', 'main.f', '-o', image], directory, env)
                    row = {'target': target, 'fixture': fixture, 'optimization': optimization,
                        'negativeControl': negative, 'sourceSha256': sha(directory / 'main.f'),
                        'compile': compiled, 'passed': False}
                    if compiled['exitCode'] == 0:
                        executed = run([emulator, image], directory, env)
                        expected = b'' if negative else ('Fortran ' + fixture.replace('-', ' ') + ' passed\n').encode()
                        expected_error = b'STOP 1 statement executed\n' if negative else b''
                        row.update(run=executed, artifactSha256=sha(image),
                            expectedStdoutHex=expected.hex(), expectedStderrHex=expected_error.hex(),
                            passed=executed['exitCode'] == 0 and bytes.fromhex(executed['stdoutHex']) == expected
                            and bytes.fromhex(executed['stderrHex']) == expected_error)
                        row['remainingFiles'] = sorted(p.name for p in directory.iterdir()
                            if p.name not in ['main.f', 'main.o', 'program.bin'])
                        row['passed'] &= not row['remainingFiles']
                    report['targets'].append(row)
                    save()
                    print(directory.name, 'passed' if row['passed'] else 'FAILED', flush=True)
                    if not row['passed']:
                        print(json.dumps(row), flush=True)
    report['passed'] = all(r['passed'] for group in ['host', 'targets'] for r in report[group])
    save()
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
