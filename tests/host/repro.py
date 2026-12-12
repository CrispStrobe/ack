#!/usr/bin/env python3
"""Prove that intermediate drift fails even when the executable is unchanged."""
import argparse
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
test = runpy.run_path(str(Path(sys.path[0]) / 'test-host-repro.py'))
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('root', type=Path)
parser.add_argument('--package', type=Path, help='also exercise the packaged runner and provenance checks')
args = parser.parse_args()
source = args.root / 'cpm-O1/native-1'
names = ['mul.' + s for s in test['stages']('cpm', 1)] + ['program.com']


def comparison(copy):
    row = dict(comparisons=[], firstDifference={})
    errors = test['compare_row'](row, [source, copy], names)
    if len(errors) != 1:
        raise AssertionError(errors)
    return row['firstDifference'][copy.name], {c['name']: c for c in row['comparisons']}


with tempfile.TemporaryDirectory() as tmp:
    changed = Path(tmp) / 'changed'
    shutil.copytree(source, changed)
    original = (changed / 'mul.o').read_bytes()
    modified = bytearray(original)
    modified[17] ^= 1
    (changed / 'mul.o').write_bytes(modified)
    first, checks = comparison(changed)
    obj = checks['mul.o']
    assert first == 'mul.o' and obj['firstDifference']['offset'] == 17
    assert obj['leftSha256'] == hashlib.sha256(original).hexdigest()
    assert obj['rightSha256'] == hashlib.sha256(modified).hexdigest()
    assert checks['program.com']['equal']
    em = changed / 'mul.k'
    em.write_bytes(em.read_bytes()[:-1])
    first, checks = comparison(changed)
    assert first == 'mul.k' and checks['mul.k']['firstDifference']['offset'] == em.stat().st_size
    em.unlink()
    first, checks = comparison(changed)
    assert first == 'mul.k' and checks['mul.k']['error'] == 'comparison artifact missing'
    assert checks['mul.k']['leftSha256'] == hashlib.sha256((source / 'mul.k').read_bytes()).hexdigest()

    partial = Path(tmp) / 'native-1'
    partial.mkdir()
    row = dict(files=names)
    program = ("import pathlib, sys; pathlib.Path('mul.k').write_bytes(b'EM'); "
               "sys.stderr.buffer.write(b'stop'); sys.exit(7)")
    try:
        test['run_native']([sys.executable, '-c', program], partial, os.environ, row)
    except subprocess.CalledProcessError:
        failure = row['nativeFailure']
        assert failure['exitCode'] == 7 and failure['stderrHex'] == b'stop'.hex()
        assert failure['firstMissing'] == 'mul.m'
        assert failure['files'] == {'mul.k': dict(bytes=2, sha256=hashlib.sha256(b'EM').hexdigest())}
    else:
        raise AssertionError('accepted a partial native build')

    # Replaying a saved reference must recheck the bytes and results.
    # A stale "passed" flag alone used to qualify even an empty summary.
    root = args.root
    original_report = test['read'](root / 'summary.json')
    test['verify_reference'](root, original_report, original_report)
    assert test['host_id']('Windows', 'AMD64') == 'windows-x86_64'
    assert test['host_id']('Darwin', 'arm64') == 'darwin-arm64'

    def reject_reference(folder, receipt, label):
        try:
            test['verify_reference'](folder, receipt, original_report)
        except ValueError:
            return
        raise AssertionError(f'accepted {label} in saved Linux reference')

    for fault in ('empty', 'duplicate', 'arch', 'error', 'hash', 'runtime', 'missing', 'untested'):
        stale = deepcopy(original_report)
        first_row = stale['cells'][0]
        if fault == 'empty':
            stale['cells'].clear()
        elif fault == 'duplicate':
            stale['cells'][-1] = first_row
        elif fault == 'arch':
            stale['arch'] = 'arm64'
        elif fault == 'error':
            stale['errors'].append('failed run')
        elif fault == 'hash':
            first_row['comparisons'][0]['leftSha256'] = '0' * 64
        elif fault == 'runtime':
            first_row['executions']['native-1']['exitCode'] = 0
        elif fault == 'missing':
            first_row['comparisons'].pop()
        else:
            first_row['untested'] = ['node-2']
        reject_reference(root, stale, fault)
    drift = Path(tmp) / 'drift'
    shutil.copytree(root, drift)
    obj = drift / 'cpm-O1/native-1/mul.o'
    obj.write_bytes(modified)
    reject_reference(drift, original_report, 'changed reference object')
    # Consistent drift on all hosts must still disagree with the record.
    for artifact in (drift / 'cpm-O1').glob('*/mul.o'):
        artifact.write_bytes(modified)
    reject_reference(drift, original_report, 'all objects changed together')

    if args.package:
        # The old batch runner discarded both valid results on the first
        # rejected image. Keep all three outcomes in their original order.
        valid = root / 'em44-O0/native-1/program.out'
        invalid = Path(tmp) / 'invalid.out'
        invalid.write_bytes(b'bad')
        inputs = Path(tmp) / 'images.json'
        test['write'](inputs, [dict(target='em44', path=str(p.resolve()))
                               for p in [valid, invalid, valid]])
        results = json.loads(subprocess.check_output(
            ['node', test['HERE'] / 'host-repro-run.mjs', args.package, inputs], timeout=30))
        assert len(results) == 3 and results[0] == results[2] == test['EXPECTED']['em44']
        assert results[1].get('runnerError') and 'exitCode' not in results[1]
        manifest = test['read'](args.package / 'manifest.json')
        try:
            test['provenance'](partial, manifest)
        except ValueError as error:
            assert 'Linux staging differs' in str(error)
        else:
            raise AssertionError('accepted staging unrelated to the package build')

    # Exercise the same JS collector as the browser suite, including a
    # diagnostic on otherwise identical bytes. No compiled SDK is needed.
    package = Path(tmp) / 'package'
    package.mkdir()
    (package / 'ack.mjs').write_text("""
        import {runCompilation} from './runtime.mjs';
        export function createCompiler() {
          return {compile: request => runCompilation(null, request), dispose() {}};
        }
    """)
    (package / 'runtime.mjs').write_text("""
        export function runCompilation(base, {entrypoints, files}) {
          const stop = ['-c.k', '-c.m', 'mul.c'].indexOf(entrypoints[0]);
          const mode = files['mul.c'][0];
          const stages = ['cpp.ansi', 'em_cemcom.ansi', 'em_opt', 'em_ass']
            .slice(0, stop + 2).map(program => ({program, exitCode: 0}));
          if (mode === stop) {
            stages.at(-1).exitCode = 7;
            throw Object.assign(new Error('failed'), {exitCode: 7, stages});
          }
          return {artifact: Uint8Array.of(stop), exitCode: 0, stages,
            diagnostics: mode === 3 && stop === 1 ? 'unexpected warning' : ''};
        }
    """)
    plan = []
    for mode in range(4):
        directory = Path(tmp) / f'node-{mode}'
        directory.mkdir()
        (directory / 'mul.c').write_bytes(bytes([mode]))
        plan.append(dict(target='em44', optimize=1, output='program.out',
                         directory=str(directory), stops=['k', 'm']))
    test['write'](package / 'plan.json', plan)
    run = subprocess.run(['node', test['HERE'] / 'host-repro-build.mjs', package, package / 'plan.json'])
    assert run.returncode == 1
    files = ['mul.k', 'mul.m', 'program.out']
    for index, name in enumerate(files):
        (partial / name).write_bytes(bytes([index]))
    for item, missing in zip(plan, [*files, None]):
        directory = Path(item['directory'])
        row = dict(comparisons=[], firstDifference={})
        errors = test['compare_row'](row, [partial, directory, Path(tmp) / 'firefox-1'], files, {'node', 'firefox'})
        assert row['untested'] == ['firefox-1'] and 'firefox-1' not in row['firstDifference']
        assert errors and row['firstDifference'][directory.name] == missing
        failure, = row['wasmFailures'][directory.name]
        assert failure['file'] == (missing or 'mul.m')
        assert failure['exitCode'] == (7 if missing else 0)
        assert failure['stages'][-1]['exitCode'] == failure['exitCode']
        assert [c['name'] for c in row['comparisons'] if c['equal']] == [f for f in files if f != missing]
print('Rejected 10 stale references, detected intermediate drift, retained partial builds and rejected a Wasm warning')
