#!/usr/bin/env python3
"""Build an isolated CP/M Occam runtime and retain real CPU execution results.

This probe records failures as failures. It does not change the public target
catalog or substitute a successful link for runtime behavior.
"""
import argparse
import gzip
import json
import os
from pathlib import Path
import shutil
import subprocess

from brickwright_provenance import BUILD_PRODUCTS, sha256, source_metadata, staged_inventory

ROOT = Path(__file__).resolve().parents[1]
COMMON = ('builtin.c', 'chan_strct.c', 'channel.c', 'co.c', 'now.c', 'ocrt.c',
          'par.c', 'parco.c', 'misc.e', 'par_misc.e', 'adapters/cpm.c')
EXPECTED = {
    'hello': b'ACK\n',
    'integers': b'65536\n-70000\n2147483647\n-2147483648\n',
    'arrays': b'separate strings\nadjacent strings\nabcd\nc\n',
    'byte-width': b'BYTE\n',
    'channels': b'100000\nABCD\n',
    'alt-input': b'ready\n',
    'bounds': b'array bound error',
    'deadlock': b'DEADLOCK\nabort!\n',
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--emulator', type=Path, required=True)
    parser.add_argument('--frontend', type=Path, help='explicit, separately inventoried component frontend')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    original, output = args.staging.resolve(), args.output.resolve()
    if output.exists():
        parser.error('use a fresh output directory')
    if output.is_relative_to(original):
        parser.error('output must be outside the installed compiler')
    output.mkdir(parents=True)
    stage = output / 'staging'
    source = source_metadata(ROOT, excluded_paths=BUILD_PRODUCTS)
    original_inventory = staged_inventory(original)
    shutil.copytree(original, stage)
    if staged_inventory(stage) != original_inventory:
        raise RuntimeError('copied staging differs from its input')
    inputs = {str(args.emulator.resolve()): sha256(args.emulator.resolve())}
    if args.frontend:
        inputs[str(args.frontend.resolve())] = sha256(args.frontend.resolve())
        shutil.copyfile(args.frontend.resolve(), stage / 'lib/ack/em_occam')
    report = {'schemaVersion': 1, 'status': 'failed', 'source': source,
              'scope': 'Isolated CP/M runtime build and exact CPU-emulator controls; no catalog or hardware claim.',
              'inputStaging': original_inventory, 'componentInputs': inputs,
              'builds': [], 'cells': []}
    env = os.environ | {'ACKDIR': str(stage)}
    receipt = output / 'qualification.json'

    def save():
        receipt.write_text(json.dumps(report, indent=2) + '\n')

    def command(argv, cwd, data=b''):
        row = {'argv': [str(v) for v in argv]}
        try:
            run = subprocess.run(argv, cwd=cwd, env=env, input=data, capture_output=True, timeout=30)
            row.update(exitCode=run.returncode, timedOut=False,
                       stdoutHex=run.stdout.hex(), stderrHex=run.stderr.hex())
        except subprocess.TimeoutExpired as error:
            row.update(exitCode=None, timedOut=True,
                       stdoutHex=(error.stdout or b'').hex(), stderrHex=(error.stderr or b'').hex())
        return row

    try:
        objects = []
        for name in COMMON:
            src = ROOT / 'lang/occam/lib' / name
            obj = output / (src.stem + '.o')
            run = command([stage / 'bin/ack', '-mcpm', '-O0', '-c',
                           '-I' + str(ROOT / 'h'), '-I' + str(ROOT / 'lang/occam/lib'),
                           '-I' + str(ROOT / 'plat/cpm/libsys'), '-o', obj, src], output)
            report['builds'].append({'source': str(src.relative_to(ROOT)), 'command': run})
            save()
            if run['exitCode'] != 0 or not obj.is_file():
                raise RuntimeError('runtime compilation failed: ' + name)
            objects.append(obj)
        archive = stage / 'share/ack/cpm/liboccam.a'
        archive.unlink(missing_ok=True)
        report['archive'] = command([stage / 'bin/aal', 'qc', archive, *objects], output)
        if report['archive']['exitCode'] != 0:
            raise RuntimeError('runtime archive failed')
        for name, expected in EXPECTED.items():
            for opt in (0, 1):
                directory = output / (name + '-O' + str(opt))
                directory.mkdir()
                artifact = directory / 'program.com'
                source_file = ROOT / 'tests/occam' / (name + '.ocm')
                row = {'fixture': name, 'optimization': opt, 'passed': False,
                       'sourceSha256': sha256(source_file)}
                report['cells'].append(row)
                row['compile'] = compiled = command([stage / 'bin/ack', '-mcpm', '-O' + str(opt),
                                                     '-o', artifact, source_file], directory)
                if compiled['exitCode'] == 0 and artifact.is_file():
                    row['artifact'] = {'bytes': artifact.stat().st_size, 'sha256': sha256(artifact)}
                    row['execution'] = run = command([args.emulator.resolve(), artifact], directory)
                    stdout = bytes.fromhex(run['stdoutHex']).replace(b'\r\n', b'\n')
                    row['expectedStdoutHex'] = expected.hex()
                    row['stdoutMatch'] = ('diagnostic-substring' if name == 'bounds' else 'exact')
                    row['passed'] = (run['exitCode'] == 0 and not run['timedOut'] and run['stderrHex'] == ''
                                     and (expected in stdout if name == 'bounds' else stdout == expected))
                print(name, opt, 'passed' if row['passed'] else 'FAILED', flush=True)
                save()
        if staged_inventory(original) != original_inventory:
            raise RuntimeError('original staging changed during qualification')
        if inputs != {name: sha256(Path(name)) for name in inputs}:
            raise RuntimeError('component input changed during qualification')
        if source_metadata(ROOT, excluded_paths=BUILD_PRODUCTS) != source:
            raise RuntimeError('source changed during qualification')
        report['status'] = 'passed' if all(row['passed'] for row in report['cells']) else 'failed'
    except Exception as error:
        report['error'] = str(error)
    finally:
        report['outputStaging'] = staged_inventory(stage)
        save()
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
