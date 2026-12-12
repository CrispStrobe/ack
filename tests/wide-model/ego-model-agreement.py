#!/usr/bin/env python3
"""Check model agreement on real ACK/EGO compact EM inputs."""

import argparse
import os
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--workdir', type=Path, required=True, help='new output directory')
    args = parser.parse_args()
    stage, work = args.staging.resolve(), args.workdir.resolve()
    tools = stage / 'lib/ack'
    ack = stage / 'bin/ack'
    desc = stage / 'share/ack/ego'
    work.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, ACKDIR=str(stage), TMPDIR=str(work))
    failures = []

    def run(*argv):
        return subprocess.run(argv, cwd=work, env=env, capture_output=True, timeout=30)

    def check(label, result, code=0, diagnostic=None):
        (work / f'{label}.stdout').write_bytes(result.stdout)
        (work / f'{label}.stderr').write_bytes(result.stderr)
        if result.returncode != code or (diagnostic is not None and diagnostic not in result.stderr):
            failures.append(label)
            print(f'FAIL {label}: expected exit {code} and {diagnostic!r}; '
                  f'got exit {result.returncode}, {result.stderr!r}')
        elif code != 0 and result.stdout:
            failures.append(label)
            print(f'FAIL {label}: optimizer emitted output on refusal')
        else:
            print(f'PASS {label}')

    def fixture(name, w, p):
        text = f'{name}.em'
        (work / text).write_text(f' mes 2,{w},{p}\n pro ${name},0\n loc 42\n ret {w}\n end 0\n')
        subprocess.run([tools / 'em_encode', text, f'{name}.k'], cwd=work, env=env, check=True)

    def ego(level, description, *inputs):
        return run(tools / 'em_ego', level, '-P', tools / 'ego', '-M', desc / description, *inputs)

    for model, w, p in (('em22', 2, 2), ('em24', 2, 4), ('em44', 4, 4)):
        fixture(model, w, p)
        check(f'match-{model}', ego('-O3', f'{model}.descr', f'{model}.k'))
    fixture('wide', 4, 8)
    mismatch = b'EM model mismatch: module 4/8, descriptor 4/4'
    for level in ('-O2', '-O3'):
        check(f'mismatch{level}', ego(level, 'em44.descr', 'wide.k'), 1, mismatch)
    check('mismatch-word-in-second-module', ego('-O3', 'em44.descr', 'em44.k', 'em24.k'),
          1, b'EM model mismatch: module 2/4, descriptor 4/4')

    source = Path(__file__).resolve().with_name('ego-preflight.c')
    flags = ('-mem44', '-Vl8.8p8.8', '-DPOINTER_BYTES=8', '-DSLOT_INDEX=1', '-O3', '-c.gk')
    check('driver-default', run(ack, *flags, source, '-o', 'wrong.gk'), 1, mismatch)

    wide_desc = desc / 'em44w.descr'
    opted_in = run(ack, *flags, f'-EGO-M{wide_desc}', '-v', '-v', source, '-o', 'wide.gk')
    check('driver-opt-in', opted_in)
    trace = next((line for line in opted_in.stdout.splitlines() if b'/em_ego ' in line), b'')
    if trace.rfind(os.fsencode(f'-M{wide_desc}')) <= trace.rfind(os.fsencode(f'-M{desc / "em44.descr"}')):
        failures.append('driver-descriptor')
        print('FAIL driver-descriptor: EGO did not receive the explicit 4/8 descriptor last')
    else:
        print('PASS driver-descriptor')
    if (work / 'wide.gk').is_file() and (work / 'wide.gk').stat().st_size:
        subprocess.run([tools / 'em_decode', 'wide.gk', 'wide-driver.em'], cwd=work, env=env, check=True)
        lines = (work / 'wide-driver.em').read_text().splitlines()
        if not {' mes 2,4,8', ' ads 8', ' loi 8'} <= set(lines):
            failures.append('driver-widths')
            print('FAIL driver-widths: expected 4/8 model, ADS 8 and LOI 8')
        else:
            print('PASS driver-widths')
    elif 'driver-opt-in' not in failures:
        failures.append('driver-widths')
        print('FAIL driver-widths: missing optimized compact output')
    return bool(failures)


if __name__ == '__main__':
    raise SystemExit(main())