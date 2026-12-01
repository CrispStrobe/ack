#!/usr/bin/env python3
"""Check real 8080 range/trap semantics with independent signed-range oracles.

Each target runs on the existing CPU emulator. Positive and deliberately wrong
expectation controls cover constant and variable RCK widths, signed extrema,
the preserved operand/evaluation stack/frame, resumable nested helpers, one-shot
handlers, ignore masks, direct TRP, and the platform's ERANGE wrapper.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
RANGES = [(-32768, -32768), (-32768, -32767), (-32768, 32767),
          (-30000, -20000), (-256, 256), (-2, 2), (0, 0), (0, 32767),
          (20000, 30000), (32766, 32767), (32767, 32767)]
VALUES = [-32768, -32767, -30001, -30000, -20000, -19999, -257, -256,
          -3, -2, -1, 0, 1, 2, 3, 255, 256, 257, 19999, 20000,
          30000, 30001, 32766, 32767]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def instructions(lines):
    return [line if line.isdigit() else ' ' + line for line in lines]


def fixture(kind, wrong):
    lines = [' mes 2,2,2', 'seen', ' con 0', 'trapno', ' con 1',
             'small', ' rom -2,2']
    for i, (low, high) in enumerate(RANGES):
        lines += [f'range{i}', f' rom {low},{high}']
    lines += [' pro $width,0', ' loc 2', ' ret 2', ' end 0']
    # Calling an ordinary EM procedure and a nested RCK from the handler must
    # not overwrite the suspended range check's return address or frame.
    lines += [' pro $scratch,0'] + instructions([
        'loc 123', 'loc 13', 'mli 2', 'loc 1599', 'bne *1',
        'loc 0', 'lae small', 'rck 2', 'loc 0', 'bne *1', 'ret 0',
        '1', 'cal $fail', 'ret 0', 'end 0'])
    lines += [' pro $handler,0'] + instructions([
        'lol 0', 'loe trapno', 'bne *1',
        'lpi $handler', 'sig', 'loc 0', 'cmp', 'zne *1',
        'ine seen', 'cal $scratch', 'rtt',
        '1', 'cal $fail', 'rtt', 'end 0'])
    lines += [' pro $check,2'] + instructions([
        'loc 23130', 'stl -2', 'loc 4660', 'lol 0', 'lol 2',
        *(['cal $width', 'lfr 2', 'rck'] if kind == 'dynamic' else ['rck 2']),
        'lol 0', 'bne *1', 'loc 4660', 'bne *1',
        'lol -2', 'loc 23130', 'bne *1',
        'loe seen', 'lol 4', 'bne *1', 'ret 0',
        '1', 'cal $fail', 'ret 0', 'end 2'])
    body = ['loc 0', 'ste seen', 'loc 0', 'sim',
            'lpi $handler', 'sig', 'asp 2']
    caught, checks = 0, 0
    if kind in ('ranges', 'dynamic'):
        for i, (low, high) in enumerate(RANGES):
            for value in VALUES:
                caught += int(not low <= value <= high)
                expected = caught + int(wrong and checks == 0)
                body += [f'loc {expected}', f'lae range{i}', f'loc {value}',
                         'cal $check', 'asp 6']
                checks += 1
        body += ['loc 2', 'sim']
        for value in (-32768, 32767):
            body += [f'loc {caught}', 'lae small', f'loc {value}',
                     'cal $check', 'asp 6']
            checks += 1
    else:
        controls = [(0, 0), (1, 0), (2, 0), (15, 0), (16, 0),
                    (20, 65535), (63, 65535), (0, 1), (1, 2),
                    (2, 4), (15, 32768)] if kind == 'traps' else [(1, 0), (1, 2)]
        for trap, mask in controls:
            caught += int(trap >= 16 or not (mask & (1 << trap)))
            body += [f'loc {trap}', 'ste trapno', f'loc {mask}', 'sim',
                     'loc 4660']
            body += [f'loc {trap}', 'trp'] if kind == 'traps' else ['cal $invoke_erange']
            body += ['loc 4660', 'bne *1', 'loe seen',
                     f'loc {caught + int(wrong and checks == 0)}', 'bne *1']
            checks += 1
    body += ['loc 0', 'sim', 'loe seen', 'ret 2', '1', 'cal $fail', 'loc 0', 'ret 2']
    lines += [' exp $test', ' pro $test,0'] + instructions(body) + [' end 0']
    return '\n'.join(lines) + '\n', caught, checks


def command(argv, env, cwd, timeout):
    result = {'argv': [str(x) for x in argv], 'timeoutSeconds': timeout}
    try:
        run = subprocess.run(argv, env=env, cwd=cwd, capture_output=True, timeout=timeout)
        result.update(exitCode=run.returncode, timedOut=False,
                      stdoutHex=run.stdout.hex(), stderrHex=run.stderr.hex())
    except subprocess.TimeoutExpired as error:
        result.update(exitCode=None, timedOut=True,
                      stdoutHex=(error.stdout or b'').hex(), stderrHex=(error.stderr or b'').hex())
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', required=True, type=Path)
    parser.add_argument('--emu', required=True, type=Path)
    parser.add_argument('--z80-emu', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--without-dynamic', action='store_true', help='record the old unsupported-width boundary')
    args = parser.parse_args()
    stage, output = args.staging.resolve(), args.output.resolve()
    if output.exists():
        parser.error('use a fresh output directory')
    output.mkdir(parents=True)
    runners = {'cpm': args.emu.resolve()}
    if args.z80_emu:
        runners['z80bench'] = args.z80_emu.resolve()
    sources = ['mach/i80/ncg/table', 'mach/i80/libem/rck.s',
               'plat/cpm/libsys/_trap.s', 'plat/z80bench/libsys/_trap.s',
               'scripts/test-i80-ranges.py']
    inputs = [ROOT / s for s in sources] + list(runners.values())
    inputs += [stage / name for name in ['bin/ack', 'lib/ack/em_opt', 'lib/ack/em_cemcom.ansi']]
    for target in runners:
        inputs += [stage / f'lib/ack/{target}/{name}' for name in ['ncg', 'as']]
        inputs += [stage / f'share/ack/{target}/{name}' for name in ['libem.a', 'libsys.a', 'libc.a']]
    hashes = {str(p): sha(p) for p in inputs}
    report = {'schemaVersion': 1, 'status': 'failed',
              'sourceRevision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
              'sourceDirty': bool(subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT)),
              'scope': '8080 CPU execution of word-size range checks and platform traps; no physical hardware claim',
              'oracle': 'Python signed inclusive-range comparison and mask-bit membership; exact output including wrong expectations',
              'inputSha256': hashes, 'cells': []}
    receipt = output / 'qualification.json'
    env = os.environ | {'ACKDIR': str(stage)}
    try:
        for target, runner in runners.items():
            for opt in (0, 1):
                kinds = ['ranges', 'traps', 'wrapper']
                if not args.without_dynamic:
                    kinds += ['dynamic']
                for kind in kinds:
                    for wrong in (False, True):
                        directory = output / f'{target}-{kind}-O{opt}-wrong{int(wrong)}'
                        directory.mkdir()
                        source, caught, checks = fixture(kind, wrong)
                        (directory / 'test.e').write_text(source)
                        (directory / 'main.c').write_text(
                            '#include <stdio.h>\n#include <stdlib.h>\nint test(void);\n'
                            'void fail(void) { puts("i80 check FAILED"); exit(0); }\n'
                            'int main(void) { int n = test(); printf("i80 traps %d\\n", n); return 0; }\n')
                        (directory / 'wrapper.s').write_text(
                            '.sect .text\n.define _invoke_erange\n_invoke_erange:\n\tjmp erange\n')
                        artifact = directory / ('program.com' if target == 'cpm' else 'program.bin')
                        row = {'target': target, 'optimization': opt, 'kind': kind,
                               'negativeControl': wrong, 'checks': checks, 'expectedTrapCount': caught,
                               'sources': {p.name: sha(p) for p in directory.iterdir()}, 'passed': False}
                        report['cells'].append(row)
                        row['compile'] = compiled = command([stage / 'bin/ack', '-m' + target, '-O' + str(opt),
                            '-.c', '-o', artifact, directory / 'main.c', directory / 'test.e', directory / 'wrapper.s'], env, directory, 30)
                        if compiled['exitCode'] == 0 and not compiled['timedOut'] and artifact.is_file():
                            row['artifactSha256'] = sha(artifact)
                            row['artifactBytes'] = artifact.stat().st_size
                            row['run'] = run = command([runner, artifact], env, directory, 5)
                            expected = b'i80 check FAILED\n' if wrong else f'i80 traps {caught}\n'.encode()
                            row['expectedStdoutHex'] = expected.hex()
                            row['passed'] = (run['exitCode'] == 0 and not run['timedOut'] and
                                not run['stderrHex'] and bytes.fromhex(run['stdoutHex']).replace(b'\r\n', b'\n') == expected)
                        receipt.write_text(json.dumps(report, indent=2) + '\n')
                        print(target, kind, opt, wrong, 'PASS' if row['passed'] else 'FAIL', flush=True)
        if hashes != {str(p): sha(p) for p in inputs}:
            raise RuntimeError('range-check source/compiler/runner input changed during qualification')
        report['status'] = 'passed' if all(c['passed'] for c in report['cells']) else 'failed'
    except Exception as error:
        report['error'] = str(error)
    finally:
        receipt.write_text(json.dumps(report, indent=2) + '\n')
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
