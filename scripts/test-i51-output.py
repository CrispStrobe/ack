#!/usr/bin/env python3
"""Compare actual native/Wasm i51 assembly, including large procedure buffers.

An optional retained backend also verifies that the output-buffer portability
repair preserves the earlier native assembly byte for byte. Every invocation
runs in a separate bounded process, and the original EM and assembly survive.
Code-window controls independently check section and procedure placement in
each host's actual output, so two identically broken backends cannot pass.
"""
import argparse
import hashlib
import re
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = [
    'tests/smallboard-runtime/c-arithmetic.c',
    'tests/smallboard-runtime/c-arrays.c',
    'tests/smallboard-runtime/pascal-arithmetic.p',
    'tests/smallboard-runtime/pascal-arrays.p',
    'tests/smallboard-runtime/modula2-arithmetic.mod',
    'tests/smallboard-runtime/modula2-arrays.mod',
    'tests/smallboard-runtime/basic-arithmetic.bas',
    'tests/smallboard-runtime/basic-branches.bas',
    'tests/fortran/integer-core.f',
    'tests/fortran/integer-arrays.f',
    'tests/wasm/i51-float-output.c',
]
MODES = {'default': {}, 'no-peephole': {'I51_PEEP': '0'}, 'legacy': {'I51_RA': '0'}}
CODE_WINDOW_FIXTURE = 'tests/wasm/i51-code-window-output.e'


def inline_thunks(lines):
    """mach/i51/be ends a file with thunks, ".Tn:" up to a RET or LJMP,
    which code repeated in it calls; a label may also stand inside
    another's body. A shared procedure tail is reached by LJMP instead and
    returns for the procedure. Put each thunk's instructions in place of
    the call or jump and drop the thunks, so the checks see the code each
    procedure runs where it runs."""
    thunk = re.compile(rb'^\.T[0-9]+:$')
    starts = [i for i, line in enumerate(lines) if thunk.match(line)]
    if not starts:
        return lines
    region = starts[0]
    while region > 0 and lines[region - 1] != b'.sect .text':
        region -= 1
    region -= 1
    bodies = {}
    tails = {}
    for i in starts:
        body = []
        tail = []
        for line in lines[i + 1:]:
            if thunk.match(line):
                continue
            if line == b'\tret':
                tail = [line]
                break
            if line.startswith(b'\tljmp '):
                body.append(b'\tlcall ' + line[len(b'\tljmp '):])
                tail = [line]
                break
            body.append(line)
        bodies[lines[i][:-1]] = body
        # Reached by a tail jump, the thunk's own exit ends the procedure.
        tails[lines[i][:-1]] = body[:-1] + tail if tail[:1] != [b'\tret'] else body + tail
    out = []
    for line in lines[:region]:
        if line.startswith(b'\tlcall .T') and line[len(b'\tlcall '):] in bodies:
            out += bodies[line[len(b'\tlcall '):]]
        elif line.startswith(b'\tljmp .T') and line[len(b'\tljmp '):] in tails:
            out += tails[line[len(b'\tljmp '):]]
        else:
            out.append(line)
    return out


def code_window_checks(assembly, mode, backend_arguments):
    """Independent oracles for the known EM fixture, applied to emitted bytes.

    These verify data values/relocations and the instructions' owning section
    and procedure. Byte equality alone cannot detect an emitter that bypasses
    the procedure buffer in both native and Wasm builds.
    """
    original_lines = assembly.splitlines()
    lines = inline_thunks(original_lines)
    names = ('plain_address', 'rom_address', 'rom_address_minus', 'rom_word',
             'rom_byte', 'indirect_word', 'constant_byte', 'rom_store',
             'rom_pointer', 'window_end')
    labels = [b'_stage_' + name.encode() + b':' for name in names]
    positions = [lines.index(label) if lines.count(label) == 1 else -1 for label in labels]
    checks = {'procedureBoundaries': all(p >= 0 for p in positions)
              and positions == sorted(positions)}
    bodies = {}
    for i, name in enumerate(names):
        end = positions[i + 1] if i + 1 < len(names) else len(lines)
        bodies[name] = lines[positions[i] + 1:end] if positions[i] >= 0 and end > positions[i] else []

    sections = []
    section = None
    for line in lines:
        if line.startswith(b'.sect '):
            section = line[6:]
        sections.append(section)
    # Check emitted sections before thunk expansion discards their definitions
    # and moves instructions into the caller. Otherwise a thunk in ROM/BSS,
    # including one never called by this fixture, can disappear from the check.
    section = None
    checks['instructionsInText'] = True
    for line in original_lines:
        if line.startswith(b'.sect '):
            section = line[6:]
        elif line.startswith(b'\t') and not line.lstrip().startswith(b'.'):
            checks['instructionsInText'] &= section == b'.text'

    def data(label, values, section):
        if lines.count(label) != 1:
            return False
        at = lines.index(label)
        return sections[at] == section and lines[at + 1:at + 1 + len(values)] == values

    checks['namedDataInXdata'] = data(b'_stage_ram:',
        [b'\t.data2 17767', b'\t.data2 30874'], b'.data')
    checks['numericDataInRom'] = data(b'.D101:',
        [b'\t.data2 4660', b'\t.data2 22136'], b'.rom')
    checks['biasedPointerInRom'] = data(b'.D102:', [b'\t.data2 .D101+32768+0'], b'.rom')

    def once(name, *instructions):
        return all(bodies[name].count(instruction) == 1 for instruction in instructions)

    legacy = mode == 'legacy'
    checks['ordinarySymbolInProcedure'] = once('plain_address',
        b'\tmov dptr,#_stage_ram' + (b'+0' if legacy else b''))
    checks['biasedSymbolInProcedure'] = once('rom_address', b'\tmov dptr,#.D101+32768+2')
    checks['negativeOffsetInProcedure'] = once('rom_address_minus',
        b'\tmov dptr,#.D101+32768' + (b'+-2' if legacy else b'-2'))
    if legacy:
        checks['wordReadInProcedure'] = once('rom_word',
            b'\tmov dptr,#.D101+32768+0', b'\tlcall .ldp16', b'\tlcall .push16')
        checks['byteReadInProcedure'] = once('rom_byte',
            b'\tmov dptr,#.D101+32768+0', b'\tlcall .loin')
        checks['indirectReadInProcedure'] = once('indirect_word', b'\tlcall .loi2')
        checks['constantReadInProcedure'] = once('constant_byte',
            b'\tmov dptr,#32768', b'\tlcall .loin')
        checks['storeInProcedure'] = once('rom_store',
            b'\tmov dptr,#.D101+32768+0', b'\tlcall .stin')
        checks['pointerReadInProcedure'] = once('rom_pointer',
            b'\tmov dptr,#.D102+32768+0', b'\tlcall .ldp16', b'\tlcall .push16')
    else:
        checks['wordReadInProcedure'] = once('rom_word', b'\tmov dptr,#.D101+0')
        checks['byteReadInProcedure'] = once('rom_byte', b'\tmov dptr,#.D101')
        checks['indirectReadInProcedure'] = once('indirect_word',
            b'\tlcall .cwchk' if '-l' in backend_arguments else b'\tlcall .cwin')
        checks['constantReadInProcedure'] = once('constant_byte', b'\tmov dptr,#0')
        checks['storeInProcedure'] = once('rom_store',
            b'\tmov dptr,#.D101+32768', b'\tlcall .dptrwin')
        checks['pointerReadInProcedure'] = once('rom_pointer', b'\tmov dptr,#.D102+0')
    movc = b'\tmovc a,@a+dptr'
    expected_reads = {'rom_word': 2, 'rom_byte': 1, 'constant_byte': 1, 'rom_pointer': 2}
    checks['codeReadsStayInTheirProcedures'] = (
        lines.count(movc) == (0 if legacy else 6)
        and all(bodies[name].count(movc) == (0 if legacy else count)
                for name, count in expected_reads.items()))
    return checks


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--backend', type=Path)
    parser.add_argument('--baseline-backend', type=Path)
    parser.add_argument('--package', type=Path)
    parser.add_argument('--module', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument('--code-window-only', action='store_true',
                           help='run the 12 code-window controls')
    selection.add_argument('--skip-code-window', action='store_true',
                           help='run the original 75 controls, e.g. against a pre-window baseline')
    args = parser.parse_args()
    if bool(args.package) == bool(args.module):
        parser.error('supply exactly one of --package or --module')
    for key in vars(args):
        value = getattr(args, key)
        if isinstance(value, Path):
            setattr(args, key, value.resolve())
    if args.package:
        manifest = json.loads((args.package / 'manifest.json').read_text())
        stage = manifest['stages']['/ack/lib/ack/stc12/be']
        args.module, wasm = args.package / stage['module'], args.package / stage['wasm']
    else:
        wasm = args.module.with_suffix('.wasm')
    backend = args.backend or args.staging / 'lib/ack/stc12/be'
    node = shutil.which('node')
    if not node:
        parser.error('Node is unavailable')
    args.output.mkdir(parents=True, exist_ok=True)
    report = {'schemaVersion': 1, 'status': 'failed',
              'scope': 'Actual assembly-byte identity across five language inputs, binary32 constants and operation placement, both optimization levels, three backend modes, large procedure growth and malformed EM. Code-window controls check user/library flags and independent data/operation placement per host.',
              'selection': 'code-window-only' if args.code_window_only else
                           'original-only' if args.skip_code_window else 'all',
              'tools': {str(p): sha(p) for p in (backend, args.module, wasm,
                         args.staging / 'bin/ack', ROOT / 'tests/wasm/i51-stage.mjs', Path(__file__))},
              'cases': []}
    if args.baseline_backend:
        report['tools'][str(args.baseline_backend)] = sha(args.baseline_backend)
    sources = [(Path(name).stem, Path(name).suffix, (ROOT / name).read_bytes(), name)
               for name in FIXTURES]
    # More than 32 KB of assembly even with be's call thunks (which leave
    # each call 2 lines).
    large = ('int sink(int);\nint grow(int x) {\n' +
             ''.join('x=sink(x+%d);\n' % i for i in range(1024)) +
             'return x;}\nint main(void){return grow(7);}\n').encode()
    sources.append(('large-procedure', '.c', large, 'generated:1024 calls with distinct constants'))
    sources = [(name, suffix, data, source, 'stc12', [])
               for name, suffix, data, source in sources] if not args.code_window_only else []
    if not args.skip_code_window:
        for name, flags in [('code-window', ['-c']), ('code-window-library', ['-c', '-l'])]:
            sources.append((name, '.e', (ROOT / CODE_WINDOW_FIXTURE).read_bytes(),
                            CODE_WINDOW_FIXTURE, 'stc89', flags))
    save = lambda: (args.output / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')
    try:
        inputs = []
        for name, suffix, data, source, target, backend_arguments in sources:
            for optimization in (0, 1):
                directory = args.output / (name + '-O' + str(optimization))
                directory.mkdir(exist_ok=True)
                (directory / ('main' + suffix)).write_bytes(data)
                command = [str(args.staging / 'bin/ack'), '-m' + target, '-O' + str(optimization),
                           '-c.m', '-o', 'input.m', 'main' + suffix]
                built = subprocess.run(command, cwd=directory,
                    env=os.environ | {'ACKDIR': str(args.staging)}, capture_output=True, timeout=30)
                (directory / 'compile.stderr').write_bytes(built.stderr)
                if built.returncode:
                    raise RuntimeError(name + ': EM compilation failed: ' + built.stderr.decode(errors='replace'))
                inputs.append((directory, source, optimization, False, backend_arguments))
        if not args.code_window_only:
            invalid = args.output / 'malformed-em'; invalid.mkdir(exist_ok=True)
            (invalid / 'input.m').write_bytes(b'not an EM module\n')
            inputs.append((invalid, 'generated:invalid magic', None, True, []))
        for directory, source, optimization, negative, backend_arguments in inputs:
            for mode, overrides in MODES.items():
                environment = {'I51_RA': '1', 'I51_PEEP': '1'} | overrides
                result_dir = directory / mode; result_dir.mkdir(exist_ok=True)
                row = {'id': directory.name, 'source': source, 'optimization': optimization,
                       'mode': mode, 'backendArguments': backend_arguments,
                       'inputSha256': sha(directory / 'input.m'), 'passed': False}
                report['cases'].append(row)
                records = []
                record_labels = []
                for label, tool in [('native', backend), ('baseline', args.baseline_backend)]:
                    if tool is None:
                        continue
                    result = subprocess.run([str(tool), *backend_arguments, 'input.m'], cwd=directory,
                        env=os.environ | environment, capture_output=True, timeout=10)
                    for stream in ('stdout', 'stderr'):
                        (result_dir / (label + '.' + stream + '.bin')).write_bytes(getattr(result, stream))
                    records.append((result.returncode, result.stdout, result.stderr))
                    record_labels.append(label)
                config = {'module': str(args.module), 'wasm': str(wasm),
                          'input': str(directory / 'input.m'), 'env': environment,
                          'backendArguments': backend_arguments,
                          'output': str(result_dir / 'wasm')}
                config_file = result_dir / 'input.json'; config_file.write_text(json.dumps(config))
                hosted = subprocess.run([node, str(ROOT / 'tests/wasm/i51-stage.mjs'), str(config_file)],
                                        capture_output=True, timeout=10)
                if hosted.returncode:
                    raise RuntimeError('Wasm process failed: ' + hosted.stderr.decode(errors='replace'))
                info = json.loads((result_dir / 'wasm.json').read_text())
                records.append((info['exitCode'], (result_dir / 'wasm.stdout.bin').read_bytes(),
                                (result_dir / 'wasm.stderr.bin').read_bytes()))
                record_labels.append('wasm')
                expected_exit = 1 if negative else 0
                row.update(assemblyBytes=len(records[0][1]), assemblySha256=sha(result_dir / 'native.stdout.bin'),
                           wasm=info, passed=not info['aborted'] and not info['crash'] and
                           all(record == records[0] for record in records) and records[0][0] == expected_exit)
                if source.startswith('generated:1024'):
                    row['passed'] = row['passed'] and row['assemblyBytes'] > 32768
                if source == 'tests/wasm/i51-float-output.c':
                    assembly = records[0][1]
                    start, end = assembly.find(b'_stage_float:\n'), assembly.find(b'_main:\n')
                    row['floatConstantsCorrect'] = all(bits in assembly for bits in
                        (b'\t.data2 52429, 15820\n', b'\t.data2 0, 16320\n'))
                    # the stack form (.mlf4) or a register form (.mlf4r, .mlf4s)
                    row['floatOperationsInProcedure'] = start >= 0 and end > start and all(
                        re.search(op, assembly[start:end]) for op in
                        (rb'\tlcall \.mlf4[rs]?\n', rb'\tlcall \.adf4[rs]?\n'))
                    row['passed'] = (row['passed'] and row['floatConstantsCorrect']
                                     and row['floatOperationsInProcedure'])
                if source == CODE_WINDOW_FIXTURE:
                    row['codeWindowChecks'] = {label: code_window_checks(record[1], mode, backend_arguments)
                                              for label, record in zip(record_labels, records)}
                    row['passed'] = row['passed'] and all(
                        all(checks.values()) for checks in row['codeWindowChecks'].values())
                save()
                print(directory.name, mode, 'passed' if row['passed'] else 'FAILED', flush=True)
        report['summary'] = {'cases': len(report['cases']),
                             'passed': sum(row['passed'] for row in report['cases']),
                             'codeWindowCases': sum(row['source'] == CODE_WINDOW_FIXTURE
                                                    for row in report['cases'])}
        report['status'] = 'passed' if all(row['passed'] for row in report['cases']) else 'failed'
    except Exception as error:
        report['error'] = str(error)
        raise
    finally:
        save()
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
