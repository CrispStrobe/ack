#!/usr/bin/env python3
"""Check MCG local SSA promotion against a byte-level Python memory oracle.

Every EM fixture has a register-message candidate and an otherwise identical
memory-only procedure.  Large aggregates, partial stores, branch joins and
loops must preserve every byte; ordinary full-width scalar candidates must
continue working.  Deliberately changed expected bytes exercise the oracle.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SEEDS = [0, 1, 0x7fffffff, 0x80000000, 0xdeadbeef, 0xffffffff]
KINDS = [('word', 4), ('pair', 8), ('byte', 4), ('half', 4),
         ('split-pair', 8), ('aggregate12', 12), ('aggregate16', 16), ('aggregate32', 32)]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def oracle(kind, size, seed, branch):
    memory = bytearray().join(((seed + i * 0x10203) & 0xffffffff).to_bytes(4, 'little')
                              for i in range(size // 4))
    for iteration in range(3):
        if kind in ('byte', 'half'):
            length = 1 if kind == 'byte' else 2
            offset = 0 if branch else 4 - length
            value = (0xa5 if kind == 'byte' else 0xa5b6) if branch else (0x5a if kind == 'byte' else 0x5a6b)
            memory[offset:offset+length] = value.to_bytes(length, 'little')
        elif kind == 'pair':
            # Full-width writes replace both words, so this remains a valid
            # scalar register candidate even though its representation is raw.
            low = (seed + (7 if branch else 11)) & 0xffffffff
            high = (seed + (13 if branch else 17)) & 0xffffffff
            memory[:] = low.to_bytes(4, 'little') + high.to_bytes(4, 'little')
        else:
            offset = 0 if branch else size - 4
            value = (int.from_bytes(memory[offset:offset+4], 'little') + (7 if branch else 11)) & 0xffffffff
            memory[offset:offset+4] = value.to_bytes(4, 'little')
    return [int.from_bytes(memory[i:i+4], 'little') for i in range(0, size, 4)]


def em_source(kind, size):
    lines = [' mes 2,4,4']
    for name, hint in [('candidate', True), ('memory_reference', False)]:
        start, counter = -size, -size-4
        lines += [' exp $' + name, f' pro ${name},{size+4}']
        if hint:
            lines += [f' mes 3,{start},{size},0,20']
        lines += [f' mes 3,{counter},4,1,20', ' mes 3']
        if kind == 'pair':
            lines += [' lol 8', ' loc 66051', ' adu 4', ' lol 8', f' sdl {start}']
        else:
            for i in range(size // 4):
                lines += [' lol 8', f' loc {i*0x10203}', ' adu 4', f' stl {start+i*4}']
        lines += [' loc 3', f' stl {counter}', '1', f' lol {counter}', ' zeq *4',
                  ' lol 4', ' zeq *2']
        for branch in (1, 0):
            if branch == 0:
                lines += ['2']
            if kind in ('byte', 'half'):
                length = 1 if kind == 'byte' else 2
                offset = 0 if branch else 4 - length
                value = (0xa5 if kind == 'byte' else 0xa5b6) if branch else (0x5a if kind == 'byte' else 0x5a6b)
                lines += [f' loc {value}', f' lal {start+offset}', f' sti {length}']
            elif kind == 'pair':
                lines += [' lol 8', f' loc {13 if branch else 17}', ' adu 4',
                          ' lol 8', f' loc {7 if branch else 11}', ' adu 4', f' sdl {start}']
            else:
                offset = 0 if branch else size - 4
                lines += [f' lol {start+offset}', f' loc {7 if branch else 11}',
                          ' adu 4', f' stl {start+offset}']
            if branch:
                lines += [' bra *3']
        lines += ['3', f' del {counter}', ' bra *1', '4', f' lal {start}',
                  f' loi {size}', ' lol 0', f' sti {size}', ' ret 0', f' end {size+4}']
    return '\n'.join(lines) + '\n'


def cases_header(kind, size, negative):
    lines = [f'#define WORDS {size//4}', 'static struct test_case cases[] = {']
    for index, (seed, branch) in enumerate((s, b) for s in SEEDS for b in (0, 1)):
        expected = oracle(kind, size, seed, branch)
        if negative and index == 0:
            expected[0] ^= 1
        lines += ['{0x%08xU,%d,{' % (seed, branch) +
                  ','.join('0x%08xU' % x for x in expected) + '}},']
    return '\n'.join(lines + ['};']) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--qemu', default='qemu-mipsel')
    parser.add_argument('--output', type=Path, default=Path('.obj/mcg-locals'))
    args = parser.parse_args()
    staging, out = args.staging.resolve(), args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    env = os.environ | {'ACKDIR': str(staging)}
    runner = Path(shutil.which(args.qemu)).resolve()
    report = {'sourceRevision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'sourceDirty': bool(subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=ROOT)),
        'sources': {p: sha(ROOT / p) for p in ['mach/proto/mcg/pass_ssa.c',
            'tests/mips/ssa-locals.c', 'scripts/test-mcg-locals.py']},
        'stageSha256': {str(p.relative_to(staging)): sha(p) for p in sorted(staging.rglob('*')) if p.is_file()},
        'runnerSha256': sha(runner), 'oracle': 'Python little-endian bytearray updates; 12 seeds/branch combinations per fixture',
        'cases': []}
    save = lambda: (out / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')
    for kind, size in KINDS:
        for optimization in (0, 1):
            for negative in (False, True):
                directory = out / f'{kind}-O{optimization}-negative{int(negative)}'
                directory.mkdir(exist_ok=True)
                (directory / 'main.c').write_bytes((ROOT / 'tests/mips/ssa-locals.c').read_bytes())
                (directory / 'locals.e').write_text(em_source(kind, size))
                (directory / 'ssa-cases.h').write_text(cases_header(kind, size, negative))
                image = directory / 'program.bin'
                command = [str(staging / 'bin/ack'), '-mlinuxmips', '-O' + str(optimization),
                           'main.c', 'locals.e', '-o', str(image)]
                compiled = subprocess.run(command, cwd=directory, env=env, capture_output=True, timeout=60)
                row = {'kind': kind, 'size': size, 'optimization': optimization, 'negativeControl': negative,
                    'sourceSha256': {p: sha(directory / p) for p in ['main.c', 'locals.e', 'ssa-cases.h']},
                    'compileCommand': command, 'compileExitCode': compiled.returncode,
                    'compileStdoutHex': compiled.stdout.hex(), 'compileStderrHex': compiled.stderr.hex(), 'passed': False}
                if compiled.returncode == 0:
                    run = subprocess.run([str(runner), str(image)], capture_output=True, timeout=30)
                    expected = b'MIPS local promotion: failed\n' if negative else b'MIPS local promotion: passed\n'
                    row.update(artifactSha256=sha(image), exitCode=run.returncode,
                        stdoutHex=run.stdout.hex(), stderrHex=run.stderr.hex(), expectedStdoutHex=expected.hex(),
                        passed=run.returncode == int(negative) and run.stdout == expected and not run.stderr)
                report['cases'].append(row)
                save()
                print(directory.name, 'passed' if row['passed'] else 'FAILED', flush=True)
                if not row['passed']:
                    print(json.dumps(row), flush=True)
    report['passed'] = all(row['passed'] for row in report['cases'])
    save()
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
