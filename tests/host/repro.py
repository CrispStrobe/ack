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
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
test = runpy.run_path(str(Path(sys.path[0]) / 'test-host-repro.py'))
from host_repro_browser import run_repeats
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('root', type=Path)
parser.add_argument('--package', type=Path, help='also exercise the packaged runner and provenance checks')
parser.add_argument('--require-ci-reference', action='store_true')
args = parser.parse_args()
if args.require_ci_reference and not args.package:
    parser.error('--require-ci-reference needs --package')
# The Windows jobs reached the compiler build but failed to parse
# the brace-based tree suffix before comparing the first file.
lookup = test['source_tree']
commit = subprocess.check_output(['git', 'cat-file', 'commit', 'HEAD'], cwd=test['ROOT'])
expected_tree = commit.splitlines()[0].removeprefix(b'tree ').decode('ascii')
with patch.object(subprocess, 'check_output', wraps=subprocess.check_output) as invoke:
    assert lookup('HEAD') == expected_tree
    assert not any('{' in arg or '}' in arg for arg in invoke.call_args.args[0])
for output in ('', 'not-a-tree', expected_tree + '\n' + expected_tree):
    with patch.object(subprocess, 'check_output', return_value=output):
        try:
            lookup('HEAD')
        except ValueError:
            continue
        raise AssertionError('accepted an ambiguous or malformed tree ID')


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
    language = original_report.get('language', 'c')
    test['verify_reference'](root, original_report, original_report)
    assert test['host_id']('Windows', 'AMD64') == 'windows-x86_64'
    assert test['host_id']('Darwin', 'arm64') == 'darwin-arm64'

    def reject_reference(folder, receipt, label, **kwargs):
        try:
            test['verify_reference'](folder, receipt, original_report, **kwargs)
        except ValueError:
            return
        raise AssertionError(f'accepted {label} in saved Linux reference')

    if original_report.get('nativeEgo'):
        partial_ego = deepcopy(original_report)
        partial_ego['cells'] = [c for c in partial_ego['cells'] if c['optimize'] < 2]
        reject_reference(root, partial_ego, 'missing EGO cells')
        partial_ego['nativeEgo'] = False
        reject_reference(root, partial_ego, 'downgraded optimizer coverage')
        fabricated = deepcopy(original_report)
        fourth = next(c for c in fabricated['cells'] if c['optimize'] == 4)
        fourth['executions']['node-1'] = fourth['executions']['native-1']
        reject_reference(root, fabricated, 'invented Wasm compile at -O4')
        print('Rejected missing, downgraded and fabricated EGO coverage')

    wrong_language = deepcopy(original_report)
    wrong_language['language'] = 'c' if language != 'c' else 'pascal'
    reject_reference(root, wrong_language, 'wrong language')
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
            first_row['executions']['native-1']['exitCode'] ^= 1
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

    if original_report.get('nativeEgo'):
        shutil.copytree(root / 'cpm-O4', Path(tmp) / 'ego')
        for name in ('mul.gk', 'mul.g'):
            peer = Path(tmp) / 'ego/native-2' / name
            saved = peer.read_bytes()
            peer.write_bytes(saved[:-1])
            row = dict(comparisons=[], firstDifference={})
            files = ['mul.' + s for s in test['stages']('cpm', 4)] + ['program.com']
            errors = test['compare_row'](row, [peer.parent.with_name('native-1'), peer.parent], files)
            assert len(errors) == 1 and row['firstDifference']['native-2'] == name
            assert row['comparisons'][-1]['equal']
            peer.write_bytes(saved)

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
        assert len(results) == 3 and results[0] == results[2] == test['expected'](language, 'em44')
        assert results[1].get('runnerError') and 'exitCode' not in results[1]
        manifest = test['read'](args.package / 'manifest.json')
        if args.require_ci_reference:
            test['verify_reference'](root, original_report, original_report, ci_manifest=manifest)
            # Leave the genuine value last, so the usual JSON decoder would
            # silently hide the conflicting status or nested runtime record.
            serialized = json.dumps(original_report)
            duplicate = Path(tmp) / 'duplicate.json'
            for key, value in [('status', '"failed"'), ('share/ack/cpm/boot.o', '{}')]:
                field = json.dumps(key) + ':'
                assert field in serialized
                duplicate.write_text(serialized.replace(field, field + value + ',' + field, 1))
                try:
                    test['read'](duplicate)
                except ValueError as error:
                    assert key in str(error)
                else:
                    raise AssertionError(f'accepted duplicate JSON key {key}')

            for key, value in [('schemaVersion', True), ('errors', None), ('unsupported', False)]:
                reject_reference(root, original_report | {key: value}, key, ci_manifest=manifest)
            damaged = deepcopy(original_report)
            damaged['source']['wasm']['dirty'] = 0
            reject_reference(root, damaged, 'numeric dirty flag', ci_manifest=manifest)
            damaged = deepcopy(original_report)
            cpm = next(c for c in damaged['cells'] if c['target'] == 'cpm')
            cpm['executions']['native-1']['exitCode'] = False
            reject_reference(root, damaged, 'boolean exit code', ci_manifest=manifest)
            for key, convert in [('equal', int), ('leftBytes', float)]:
                damaged = deepcopy(original_report)
                record = damaged['cells'][0]['comparisons'][0]
                record[key] = convert(record[key])
                reject_reference(root, damaged, key, ci_manifest=manifest)
            print('Rejected two duplicate keys and seven mistyped fields')
            # Prune all matching entries, leaving a valid local two-browser
            # report. Only a consumer that requires all three can spot it.
            reduced = deepcopy(original_report)
            del reduced['browsers']['firefox']
            for cell in reduced['cells']:
                if cell['optimize'] >= 2:
                    continue
                for host in ('firefox-1', 'firefox-2'):
                    del cell['firstDifference'][host]
                    del cell['executions'][host]
                cell['comparisons'] = [c for c in cell['comparisons']
                                       if not c['right'].startswith('firefox-')]
            test['verify_reference'](root, reduced, original_report)
            reject_reference(root, reduced, 'pruned browser', ci_manifest=manifest)
            for fault in ('toolchain', 'revision', 'ack', 'inventory', 'digest', 'missing-files', 'changed-files'):
                damaged = deepcopy(original_report)
                native = damaged['source']['native']
                if fault == 'toolchain':
                    native['toolchainSha256'] = '0' * 64
                elif fault == 'revision':
                    native['revision'] = '0' * 40
                elif fault == 'ack':
                    damaged['tools']['bin/ack'] = '0' * 64
                elif fault == 'inventory':
                    del damaged['tools']['lib/ack/em_opt']
                elif fault == 'missing-files':
                    del native['toolchainFiles']
                else:
                    damaged['tools']['lib/ack/em_opt'] = '0' * 64
                    if fault == 'changed-files':
                        # Even a consistent change in both lists must differ
                        # from the package's hash of the original inventory.
                        for entry in native['toolchainFiles']:
                            if entry['path'] == 'lib/ack/em_opt':
                                entry['sha256'] = '0' * 64
                reject_reference(root, damaged, fault, ci_manifest=manifest)
            # These receipts keep every compiled byte and tool digest intact.
            # The raw archive hash can legitimately differ from the shared one.
            archive = 'share/ack/em44/libc.a'
            start = 'share/ack/cpm/boot.o'
            for fault in ('absent', 'missing', 'extra', 'sharedSha256', 'nativeSha256',
                          'nativeCanonicalSha256', 'nativeMatchesShared', 'numeric-match'):
                damaged = deepcopy(original_report)
                runtime = damaged['runtime']
                if fault == 'absent':
                    del damaged['runtime']
                elif fault == 'missing':
                    del runtime[start]
                elif fault == 'extra':
                    runtime['share/ack/em44/extra.a'] = runtime[archive]
                elif fault == 'numeric-match':
                    runtime[archive]['nativeMatchesShared'] = 1
                else:
                    runtime[archive][fault] = False if fault == 'nativeMatchesShared' else '0' * 64
                reject_reference(root, damaged, 'runtime ' + fault, ci_manifest=manifest)
            # Tampering with both summaries cannot hide a disagreement
            # with the Linux staging inventory.
            altered = deepcopy(manifest)
            entry = next(e for e in altered['filesystemInventory'] if e['path'] == '/ack/' + archive)
            damaged = deepcopy(original_report)
            entry['nativeSha256'] = damaged['runtime'][archive]['nativeSha256'] = '0' * 64
            reject_reference(root, damaged, 'substituted raw archive', ci_manifest=altered)
            # Headers and descriptors are outside the 18 runtime rows.
            # The full staging list must still identify their original bytes.
            altered = deepcopy(manifest)
            header = next(e for e in altered['filesystemInventory']
                          if e['path'] == '/ack/share/ack/include/ansi/stdio.h')
            header['nativeSha256'] = header['sha256'] = '0' * 64
            reject_reference(root, original_report, 'substituted header', ci_manifest=altered)
            # Windows and macOS consume Linux target inputs even if their own
            # SDK lacks those files. Only their shared bytes must agree.
            consumer = deepcopy(original_report)
            consumer['runtime'] = {k: dict(sharedSha256=v['sharedSha256'])
                                   for k, v in consumer['runtime'].items()}
            test['verify_reference'](root, original_report, consumer, ci_manifest=manifest)
            print('Rejected eight compiler, nine runtime and one header inventory mutations')
        try:
            test['provenance'](partial, manifest, language)
        except ValueError as error:
            assert 'Linux staging differs' in str(error)
        else:
            raise AssertionError('accepted staging unrelated to the package build')

    # Keep the two successful builds around a browser crash, and report
    # the failed repeat exactly once without accepting the whole run.
    seen = []

    def launch(row):
        seen.append(row['directory'])
        if len(seen) == 2:
            raise RuntimeError('test crash')
        return '1.2'

    paths = ['em44-O0/firefox-1', 'em44-O0/firefox-2', 'em44-O1/firefox-1']
    try:
        run_repeats([dict(directory=p) for p in paths], launch)
    except RuntimeError as error:
        assert str(error) == 'em44-O0/firefox-2: test crash'
        assert seen == paths
    else:
        raise AssertionError('ignored a crashed browser')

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
          const name = entrypoints.at(-1);
          const stop = ['-c.k', '-c.m', name].indexOf(entrypoints[0]);
          const mode = files[name][0];
          // Deliberately impersonate the other frontend with identical bytes.
          const prefix = name === 'mul.p' ? ['em_m2'] : name === 'mul.mod' ? ['em_pc']
            : ['cpp.ansi', 'em_cemcom.ansi'];
          const stages = [...prefix, 'em_opt', 'em_ass']
            .slice(0, stop + prefix.length).map(program => ({program, exitCode: 0}));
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
        plan.append(dict(language='c', fixture='mul.c', target='em44', optimize=1, output='program.out',
                         directory=str(directory), stops=['k', 'm']))
    for lang in ('pascal', 'modula2'):
        directory = Path(tmp) / lang
        directory.mkdir()
        name = test['FIXTURES'][lang]
        (directory / name).write_bytes(bytes([4]))
        plan.append(dict(plan[0], language=lang, fixture=name, directory=str(directory)))
    test['write'](package / 'plan.json', plan)
    run = subprocess.run(['node', test['HERE'] / 'host-repro-build.mjs', package, package / 'plan.json'])
    assert run.returncode == 1
    files = ['mul.k', 'mul.m', 'program.out']
    for index, name in enumerate(files):
        (partial / name).write_bytes(bytes([index]))
    for item in plan[4:]:
        directory = Path(item['directory'])
        row = dict(comparisons=[], firstDifference={})
        errors = test['compare_row'](row, [partial, directory], files)
        assert len(errors) == 3 and all(c['equal'] for c in row['comparisons'])
        assert all('Expected ' in error and 'got ' in error for error in errors)
    for item, missing in zip(plan[:4], [*files, None]):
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
print('Rejected 11 stale or mismatched references, detected intermediate drift, retained partial builds and rejected a Wasm warning')
