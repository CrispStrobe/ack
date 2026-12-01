#!/usr/bin/env python3
"""Compare actual native/Wasm i51 assembly, including large procedure buffers.

An optional retained backend also verifies that the output-buffer portability
repair preserves the earlier native assembly byte for byte. Every invocation
runs in a separate bounded process, and the original EM and assembly survive.
"""
import argparse
import hashlib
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
              'scope': 'Actual assembly-byte identity across five language inputs, binary32 constants and operation placement, both optimization levels, three backend modes, large procedure growth and malformed EM.',
              'tools': {str(p): sha(p) for p in (backend, args.module, wasm,
                         args.staging / 'bin/ack', ROOT / 'tests/wasm/i51-stage.mjs', Path(__file__))},
              'cases': []}
    if args.baseline_backend:
        report['tools'][str(args.baseline_backend)] = sha(args.baseline_backend)
    sources = [(Path(name).stem, Path(name).suffix, (ROOT / name).read_bytes(), name)
               for name in FIXTURES]
    large = ('int sink(int);\nint grow(int x) {\n' +
             ''.join('x=sink(x+%d);\n' % i for i in range(512)) +
             'return x;}\nint main(void){return grow(7);}\n').encode()
    sources.append(('large-procedure', '.c', large, 'generated:512 calls with distinct constants'))
    save = lambda: (args.output / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')
    try:
        inputs = []
        for name, suffix, data, source in sources:
            for optimization in (0, 1):
                directory = args.output / (name + '-O' + str(optimization))
                directory.mkdir(exist_ok=True)
                (directory / ('main' + suffix)).write_bytes(data)
                command = [str(args.staging / 'bin/ack'), '-mstc12', '-O' + str(optimization),
                           '-c.m', '-o', 'input.m', 'main' + suffix]
                built = subprocess.run(command, cwd=directory,
                    env=os.environ | {'ACKDIR': str(args.staging)}, capture_output=True, timeout=30)
                (directory / 'compile.stderr').write_bytes(built.stderr)
                if built.returncode:
                    raise RuntimeError(name + ': EM compilation failed: ' + built.stderr.decode(errors='replace'))
                inputs.append((directory, source, optimization, False))
        invalid = args.output / 'malformed-em'; invalid.mkdir(exist_ok=True)
        (invalid / 'input.m').write_bytes(b'not an EM module\n')
        inputs.append((invalid, 'generated:invalid magic', None, True))
        for directory, source, optimization, negative in inputs:
            for mode, environment in MODES.items():
                result_dir = directory / mode; result_dir.mkdir(exist_ok=True)
                row = {'id': directory.name, 'source': source, 'optimization': optimization,
                       'mode': mode, 'inputSha256': sha(directory / 'input.m'), 'passed': False}
                report['cases'].append(row)
                records = []
                for label, tool in [('native', backend), ('baseline', args.baseline_backend)]:
                    if tool is None:
                        continue
                    result = subprocess.run([str(tool), 'input.m'], cwd=directory,
                        env=os.environ | environment, capture_output=True, timeout=10)
                    for stream in ('stdout', 'stderr'):
                        (result_dir / (label + '.' + stream + '.bin')).write_bytes(getattr(result, stream))
                    records.append((result.returncode, result.stdout, result.stderr))
                config = {'module': str(args.module), 'wasm': str(wasm),
                          'input': str(directory / 'input.m'), 'env': environment,
                          'output': str(result_dir / 'wasm')}
                config_file = result_dir / 'input.json'; config_file.write_text(json.dumps(config))
                hosted = subprocess.run([node, str(ROOT / 'tests/wasm/i51-stage.mjs'), str(config_file)],
                                        capture_output=True, timeout=10)
                if hosted.returncode:
                    raise RuntimeError('Wasm process failed: ' + hosted.stderr.decode(errors='replace'))
                info = json.loads((result_dir / 'wasm.json').read_text())
                records.append((info['exitCode'], (result_dir / 'wasm.stdout.bin').read_bytes(),
                                (result_dir / 'wasm.stderr.bin').read_bytes()))
                expected_exit = 1 if negative else 0
                row.update(assemblyBytes=len(records[0][1]), assemblySha256=sha(result_dir / 'native.stdout.bin'),
                           wasm=info, passed=not info['aborted'] and not info['crash'] and
                           all(record == records[0] for record in records) and records[0][0] == expected_exit)
                if source.startswith('generated:512'):
                    row['passed'] = row['passed'] and row['assemblyBytes'] > 32768
                if source == 'tests/wasm/i51-float-output.c':
                    assembly = records[0][1]
                    start, end = assembly.find(b'_stage_float:\n'), assembly.find(b'_main:\n')
                    row['floatConstantsCorrect'] = all(bits in assembly for bits in
                        (b'\t.data2 52429, 15820\n', b'\t.data2 0, 16320\n'))
                    row['floatOperationsInProcedure'] = start >= 0 and end > start and all(
                        start < assembly.find(op) < end for op in
                        (b'\tlcall .mlf4\n', b'\tlcall .adf4\n'))
                    row['passed'] = (row['passed'] and row['floatConstantsCorrect']
                                     and row['floatOperationsInProcedure'])
                save()
                print(directory.name, mode, 'passed' if row['passed'] else 'FAILED', flush=True)
        report['status'] = 'passed' if all(row['passed'] for row in report['cases']) else 'failed'
    except Exception as error:
        report['error'] = str(error)
        raise
    finally:
        save()
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
