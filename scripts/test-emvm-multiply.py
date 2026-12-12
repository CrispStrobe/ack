#!/usr/bin/env python3
"""Check EMVM's direct multiply profile against both existing choices."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
VM = runpy.run_path(str(ROOT / 'scripts/test-emvm-strength-reduction.py'))


def measure(stage, vm, work, sweep):
    descr = stage / 'share/ack/descr'
    default = (descr / 'emvm').read_bytes()
    if (default.count(b'var MACHOPT_F=-m8') != 1 or
            (descr / 'emvm-mul').read_bytes() != default.replace(b'var MACHOPT_F=-m8', b'var MACHOPT_F=-m0')):
        raise ValueError('emvm-mul must differ from emvm only in MACHOPT_F')
    profiles = {
        'default': ['-memvm'],
        'direct': ['-memvm-mul'],
        'wrapping': ['-memvm', '-EGO-M' + str(stage / 'share/ack/ego/emvm.descr')],
    }
    counter = VM['instrument'](work)
    env = dict(os.environ, ACKDIR=str(stage), UBSAN_OPTIONS='halt_on_error=1')
    image = work / 'test.out'

    def compile_case(filename, level, profile, expected_count):
        image.unlink(missing_ok=True)
        flags = profiles[profile] + (['-.c'] if filename.endswith('.e') else [])
        build = subprocess.run([stage / 'bin/ack', *flags, f'-O{level}', '-Q', filename, '-o', image],
                               env=env, cwd=work, capture_output=True, check=True, timeout=30)
        counts = re.findall(rb'^strength reductions:\s*(\d+)$', build.stderr, re.M)
        if counts != ([str(expected_count).encode()] if level >= 3 else []):
            raise ValueError(f'{flags} -O{level}: unexpected reduction count {counts}')

    # Keep a real overflow in the loop. The same image must still trap on
    # the full interpreter and produce the wrapped word on the compact VM.
    source = VM['loop'](2, 2, 'lol -2\n loc 7\n mli 2', range(4680, 4683))
    (work / 'checked.e').write_text(source, encoding='ascii')
    for level in range(5):
        compile_case('checked.e', level, 'direct', 0)
        for runner in [stage / 'lib/ack/em_int', vm]:
            r = subprocess.run([runner, image], cwd=work, env=env, capture_output=True, timeout=15)
            if runner == vm:
                if (r.returncode, r.stdout, r.stderr) != (42, b'32760\n32767\n-32762\n', b''):
                    raise ValueError(f'unexpected compact result at -O{level}: {r}')
            elif r.returncode != 1 or b'trap "Integer overflow"' not in r.stderr:
                raise ValueError(f'expected full interpreter overflow at -O{level}: {r}')

    template = (ROOT / 'tests/emvm/affine.c').read_text()
    # The comma expression stops C from moving the literal to the right.
    # With that operand order the default has no expansion to undo.
    forced = template.replace('63 * (i + argc + 3)', '((void)i, 7) * (i + 3)')
    (work / 'affine.c').write_text(forced, encoding='ascii')
    for level in (3, 4):
        compile_case('affine.c', level, 'default', 0)
        before = image.read_bytes()
        compile_case('affine.c', level, 'direct', 0)
        if image.read_bytes() != before:
            raise ValueError(f'left constant control changed at -O{level}')

    factors = (3, 7, 8, 15, 63, 64, 127) if sweep else (7, 8)
    bounds = (1, 4, 16, 50, 64) if sweep else (50,)
    rows = []
    for expr in ('i + 3', 'i + argc + 3'):
        for factor in factors:
            for bound in bounds:
                # The compact host starts with argc == 0. All products are
                # in signed range and the accumulator is unsigned.
                expected = sum(factor * (i + 3) for i in range(bound)) & 255
                text = template.replace('63 * (i + argc + 3)', f'{factor} * ({expr})')
                (work / 'affine.c').write_text(text.replace('i < 50', f'i < {bound}'), encoding='ascii')
                for level in (3, 4):
                    row = dict(index=expr, factor=factor, iterations=bound, level=level, expectedExit=expected)
                    for profile in profiles:
                        compile_case('affine.c', level, profile, int(profile == 'wrapping'))
                        (work / 'emvm.gcda').unlink(missing_ok=True)
                        for runner in (vm, counter):
                            r = subprocess.run([runner, image], env=env, cwd=work, capture_output=True, timeout=15)
                            if (r.returncode, r.stdout, r.stderr) != (expected, b'', b''):
                                raise ValueError((row, profile, r))
                        raw = image.read_bytes()
                        row[profile] = dict(dispatches=VM['dispatches'](work), bytes=len(raw),
                                            sha256=hashlib.sha256(raw).hexdigest())
                    base, direct = row['default'], row['direct']
                    if factor in (8, 64):
                        if direct != base:
                            raise ValueError(f'power-of-two control changed: {row}')
                    elif direct['dispatches'] >= base['dispatches'] or direct['bytes'] >= base['bytes']:
                        raise ValueError(f'expected fewer instructions and a smaller image: {row}')
                    rows.append(row)
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--emvm', type=Path, required=True)
    parser.add_argument('--sweep', type=Path, metavar='JSON', help='measure all seven factors and five loop bounds')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        rows = measure(args.staging.resolve(), args.emvm.resolve(), Path(tmp), args.sweep)
    if args.sweep:
        args.sweep.parent.mkdir(parents=True, exist_ok=True)
        args.sweep.write_text(json.dumps(rows, indent=2) + '\n')
    print(f'{3*len(rows)} multiply builds, {6*len(rows)} compact executions, 5 paired overflow controls, 2 operand order controls')
