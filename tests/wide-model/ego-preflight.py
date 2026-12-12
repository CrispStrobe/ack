#!/usr/bin/env python3
"""Compare peephole-only and EGO output on bounded EM44W witnesses."""

import argparse
import os
from pathlib import Path
import re
import shlex
import subprocess

SOURCE = Path(__file__).resolve().with_suffix('.c')


def require(condition, detail):
    if not condition:
        raise SystemExit(f'FAIL: {detail}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', required=True, type=Path)
    parser.add_argument('--workdir', required=True, type=Path, help='new output directory')
    parser.add_argument('--model-agreement', action='store_true',
                        help='exercise the staged 4/8 descriptor through ACK instead of reproducing W2')
    parser.add_argument('--wide-dynamic-exec', action='store_true',
                        help='require dynamic 4/8 execution on the interpreter with CII and MLI support')
    opts = parser.parse_args()
    stage = opts.staging.resolve()
    work = opts.workdir.resolve()
    ack = stage / 'bin/ack'
    tools = stage / 'lib/ack'
    ego = tools / 'em_ego'
    shipped = stage / 'share/ack/ego/em44.descr'
    helpers = tools / 'ego'
    phases = 'ic cf cs sr cj bo sp ud lv ra ca'.split()
    for path in (ack, shipped, *(tools / name for name in
                 ('em_ego', 'em_encode', 'em_decode', 'em_ass', 'em_int')),
                 *(helpers / phase for phase in phases)):
        if not path.is_file():
            print(f'SKIP missing {path}')
            return 77
    work.mkdir(parents=True, exist_ok=False)
    if opts.model_agreement:
        matched = shipped.with_name('em44w.descr')
        require(matched.is_file(), f'missing staged descriptor {matched}')
    else:
        stock = shipped.read_text(encoding='ascii')
        wide, replacements = re.subn(r'(?m)^pointer_size = 4;$', 'pointer_size = 8;', stock)
        require(replacements == 1 and 'word_size = 4;' in stock, 'expected shipped 4/4 descriptor')
        matched = work / 'em44w-probe.descr'
        matched.write_text(wide, encoding='ascii')

    cases = ((4, 'fixed', 1, 50), (4, 'dynamic', 1, 45),
             (8, 'fixed', 1, 50), (8, 'fixed', 0, 27),
             (8, 'dynamic', 1, 45 if opts.wide_dynamic_exec else 1))
    if opts.wide_dynamic_exec:
        cases += ((8, 'dynamic', 0, 22),)
    for p, mode, index, status in cases:
        label = f'4-{p}-{mode}-{index}'
        cell = work / label
        cell.mkdir()
        env = dict(os.environ, ACKDIR=str(stage), TMPDIR=str(cell))

        def run(name, *cmd, expect=0, stdout=b'', diagnostic=b''):
            with (cell / 'commands.log').open('a', encoding='utf-8') as log:
                log.write(shlex.join(map(str, cmd)) + '\n')
            result = subprocess.run(cmd, cwd=cell, env=env, capture_output=True, timeout=30)
            (cell / f'{name}.stderr').write_bytes(result.stderr)
            (cell / f'{name}.stdout').write_bytes(result.stdout)
            require(result.returncode == expect and (stdout is None or result.stdout == stdout)
                    and (diagnostic in result.stderr if diagnostic else not result.stderr),
                    f'{label}/{name}: exit {result.returncode}, stderr {result.stderr!r}; see {cell}')
            return result.stdout

        flags = ['-mem44', f'-DPOINTER_BYTES={p}', f'-DSLOT_INDEX={index}']
        if p == 8:
            flags.append('-Vl8.8p8.8')
        if mode == 'dynamic':
            flags.append('-DDYNAMIC_INDEX')
        run('compile', ack, *flags, '-O', '-c.m', SOURCE, '-o', 'input.m')
        if p == 8 and opts.model_agreement:
            run('ego', ack, *flags, '-O3', f'-EGO-M{matched}', '-c.gk', SOURCE, '-o', 'ego.k')
        else:
            descr = matched if p == 8 else shipped
            (cell / 'ego.k').write_bytes(run('ego', ego, '-O3', '-P', helpers, '-M', descr,
                                              'input.m', stdout=None))
        wrapper = ' loc 1\n mon\n' if p == 4 else ' ret 4\n'
        (cell / 'wrapper.em').write_text(
            f' mes 2,4,{p}\n exp $_m_a_i_n\n pro $_m_a_i_n,0\n cal $entry\n lfr 4\n'
            + wrapper + ' end 0\n', encoding='ascii')
        run('encode', tools / 'em_encode', 'wrapper.em', 'wrapper.k')
        ass_mode = ('--wide',) if p == 8 else ()
        int_mode = ('--wide-shared',) if p == 8 else ()
        for name, compact in (('input', 'input.m'), ('ego', 'ego.k')):
            run(f'{name}-decode', tools / 'em_decode', compact, f'{name}.em')
            em = (cell / f'{name}.em').read_text(encoding='ascii')
            offset = 4 + p
            packet = p + 8
            lines = {line.strip() for line in em.splitlines()}
            for line in (f'mes 2,4,{p}', f'mes 9,{packet}', f'asp {packet}',
                         f'{"ldl" if p == 8 else "lol"} 4', f'lol {offset}', f'loi {p}'):
                require(line in lines, f'{label}/{name}: missing {line!r}')
            require('slots\n con first\n con second\n' in em,
                    f'{label}/{name}: expected two pointer initializers in slots')
            if p == 8 and (mode == 'dynamic' or index == 1):
                require(' ads 8\n' in em, f'{label}/{name}: missing wide ADS')
            wide_dynamic = p == 8 and mode == 'dynamic'
            red = wide_dynamic and not opts.wide_dynamic_exec
            if wide_dynamic:
                require(re.search(r'^ cii\s*\n[^\n]*\n mli 8$', em, re.M),
                        f'{label}/{name}: expected CII before MLI 8')
            run(f'{name}-link', tools / 'em_ass', *ass_mode, '-o', f'{name}.out', 'wrapper.k', compact)
            diag = b'EM44W shared: unsupported opcode (EM mnemonic 25)' if red else b''
            run(f'{name}-execute', tools / 'em_int', *int_mode, f'{name}.out',
                expect=status, diagnostic=diag)
        print(f'PASS {label}: baseline and EGO assembled; exit {status}'
              + (' (both refused at CII)' if red else ' (empty stdout/stderr)'))

        if not opts.model_agreement and p == 8 and mode == 'fixed' and index == 1:
            # Compare the very same compact input under a mismatched description.
            wrong = run('ego-mismatched', ego, '-O3', '-P', helpers, '-M', shipped,
                        'input.m', stdout=None)
            (cell / 'ego-mismatched.k').write_bytes(wrong)
            require(wrong == (cell / 'ego.k').read_bytes(), 'mismatched output differs from matched')
            # Reproduce the mismatch on the normal ACK driver path, not just by
            # handing the wrong descriptor explicitly to the EGO executable.
            trace = run('driver', ack, *flags, '-O3', '-v', '-v', '-c.gk', SOURCE,
                        '-o', 'driver.gk', stdout=None)
            require(any(b'/em_ego ' in line and f'-M{shipped}'.encode() in line
                        for line in trace.splitlines()), 'stock driver did not trace shipped EGO description')
            run('driver-decode', tools / 'em_decode', 'driver.gk', 'driver.em')
            require((cell / 'driver.em').read_text(encoding='ascii').startswith(' mes 2,4,8\n'),
                    'expected stock driver to emit 4/8 using the shipped 4/4 descriptor')
            print('GAP driver: 4/8 module paired with shipped 4/4 descriptor; no refusal; '
                  'direct EGO output byte-identical with matched and mismatched descriptions')

    mode = 'W3 model-agreement witnesses' if opts.model_agreement else 'W2 baseline reproduced'
    print(f'{mode}; artifacts: {work}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
