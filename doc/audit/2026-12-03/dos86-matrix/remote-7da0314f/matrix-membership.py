#!/usr/bin/env python3
"""Bind retained matrix cells, fixture bytes and output literals to pinned Git.

This supplements verify_artifact.py. It neither recompiles programs nor proves
the semantics of every fixture. The catalog and original harness are read from
the expected revision, never from a later working tree or the artifact alone.
"""
import argparse
import collections
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load_json(data):
    def unique(pairs):
        value = {}
        for key, entry in pairs:
            require(key not in value, 'duplicate JSON key: ' + key)
            value[key] = entry
        return value
    return json.loads(data, object_pairs_hook=unique)


def snapshot(repo, revision, root):
    raw = subprocess.check_output(['git', '-C', str(repo), 'ls-tree', '-r', '-z', revision], timeout=30)
    scripts = {'scripts/brickwright_provenance.py', 'scripts/build-wasm.py',
               'scripts/test-wasm.py', 'scripts/test-wasm-targets.py', 'scripts/dos_execution.py'}
    prefixes = ('tests/wasm/', 'tests/smallboard-runtime/', 'tests/fortran/',
                'tests/occam/', 'tests/occam-i51/', 'tests/a68-bootstrap/')
    selected = []
    for row in raw.split(b'\0'):
        if not row:
            continue
        metadata, raw_path = row.split(b'\t', 1)
        mode, kind, oid = metadata.decode().split()
        path = raw_path.decode()
        if (path in scripts or path == 'wasm/targets.json' or path.startswith(prefixes)
                or re.fullmatch(r'plat/[^/]+/build.py', path)):
            require(kind == 'blob' and mode in ('100644', '100755'), 'unexpected source input type')
            require(not path.startswith('/') and '..' not in path.split('/'), 'unsafe source path')
            selected.append((path, oid))
    process = subprocess.Popen(['git', '-C', str(repo), 'cat-file', '--batch'],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    records = {}
    try:
        for path, oid in selected:
            process.stdin.write((oid + '\n').encode()); process.stdin.flush()
            header = process.stdout.readline().split()
            require(header[:2] == [oid.encode(), b'blob'], 'Git object identity')
            data = process.stdout.read(int(header[2]))
            require(process.stdout.read(1) == b'\n', 'Git object framing')
            target = root / path; target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            records[path] = {'gitBlob': oid, 'bytes': len(data), 'sha256': digest(data)}
    finally:
        process.stdin.close(); process.wait(timeout=30)
    return records, scripts


def source_expectations(repo, revision):
    with tempfile.TemporaryDirectory(prefix='ack-pinned-matrix-') as name:
        root = Path(name)
        records, scripts = snapshot(repo, revision, root)
        observed = set(scripts)
        original_read = Path.read_text
        def read_text(path, *args, **kwargs):
            relative = path.resolve().relative_to(root).as_posix()
            observed.add(relative)
            return original_read(path, *args, **kwargs)
        previous = Path.cwd()
        sys.path.insert(0, str(root / 'scripts'))
        try:
            os.chdir(root)
            Path.read_text = read_text
            def module(name, filename):
                spec = importlib.util.spec_from_file_location(name, root / 'scripts' / filename)
                value = importlib.util.module_from_spec(spec); spec.loader.exec_module(value)
                return value
            builder = module('pinned_builder', 'build-wasm.py')
            harness = module('pinned_matrix', 'test-wasm-targets.py')
            targets, maintained = builder.load_targets(root / 'wasm/targets.json', ['all'])
            fixtures = harness.fixtures()
        finally:
            Path.read_text = original_read
            os.chdir(previous)
            sys.path.pop(0)
        require(len({x['id'] for x in fixtures}) == len(fixtures), 'duplicate pinned fixture ID')
        cells = []
        pairs = []
        for target, detail in targets.items():
            for language in detail['languages']:
                profile = detail.get('languageProfiles', {}).get(language, 'console')
                selected = [x for x in fixtures if x['language'] == language and x['profile'] == profile]
                require(len(selected) == 2, 'expected exactly two maintained profile fixtures')
                pairs.append({'target': target, 'language': language, 'profile': profile,
                              'fixtures': [x['id'] for x in selected], 'optimization': detail['optimization']})
                for fixture in selected:
                    for optimize in detail['optimization']:
                        cells.append({'target': target, 'language': language, 'profile': profile,
                                      'id': fixture['id'], 'optimize': optimize,
                                      'filename': 'program' + detail['extension'],
                                      'maxArtifactBytes': detail['maxArtifactBytes']})
        require(set(targets) == maintained, 'maintained platform/catalog coverage')
        return {'targets': targets, 'fixtures': fixtures, 'cells': cells, 'pairs': pairs,
                'inputs': {p: records[p] for p in sorted(observed)},
                'maintainedPlatformInputs': {p: records[p] for p in sorted(records)
                                            if re.fullmatch(r'plat/[^/]+/build.py', p)}}


def verify_reports(artifact, revision, expected):
    fixture_map = {x['id']: x for x in expected['fixtures']}
    expected_fixture_records = [dict(x, files={name: digest(text.encode()) for name, text in x['files'].items()})
                                for x in expected['fixtures']]
    reports = []
    with zipfile.ZipFile(artifact) as z:
        paths = [('wasm/targets/' + host, list(expected['targets']))
                 for host in ('chromium', 'firefox', 'webkit')]
        paths.append(('wasm-mips-only/.obj/wasm/targets-node', ['linuxmips']))
        for prefix, targets in paths:
            cases_raw = z.read(prefix + '/cases.json')
            cases = load_json(cases_raw)
            report = load_json(z.read(prefix + '/qualification.json'))
            cells = [x for x in expected['cells'] if x['target'] in targets]
            require(report['compilerSource']['revision'] == revision, 'report source revision')
            require(report['status'] == 'passed', 'report status')
            require(cases['targets'] == targets and cases['cells'] == cells, 'complete ordered matrix cells')
            require(cases['fixtures'] == expected['fixtures'], 'source-derived fixture bytes and expected outputs')
            require(report['fixtures'] == expected_fixture_records, 'source-derived fixture hashes and output literals')
            require(report['expectedCells'] == len(cells), 'report expected cell count')
            require(report['requestedTargets'] == targets and report['allAdvertisedTargets'] is True,
                    'complete advertised target selection')
            require(report['hostedCaseInput']['sha256'] == digest(cases_raw)
                    and report['hostedCaseInput']['bytes'] == len(cases_raw), 'case-file receipt')
            caps = cases['capabilities']
            require(caps == report['buildManifest']['capabilities'], 'manifest/cases capabilities')
            require(caps['targets'] == targets and set(caps['targetDetails']) == set(targets), 'target catalog membership')
            for target in targets:
                for field, value in expected['targets'][target].items():
                    require(caps['targetDetails'][target].get(field) == value, 'pinned target capability: ' + target + '/' + field)
            groups = {'native': report['nativeCells']}
            groups.update({name: engine['cells'] for name, engine in report['engines'].items()})
            required_hosts = {'native', 'node', 'chromium'} if prefix.endswith('/chromium') else (
                {'native', 'firefox'} if prefix.endswith('/firefox') else
                {'native', 'webkit'} if prefix.endswith('/webkit') else {'native', 'node'})
            require(set(groups) == required_hosts, 'required host groups')
            actual_groups = {}
            for host, rows in groups.items():
                require(len(rows) == len(cells), 'actual cell count')
                statuses = collections.Counter()
                for row, cell in zip(rows, cells):
                    require({key: row.get(key) for key in cell} == cell, 'actual complete matrix membership')
                    execution = row['execution']
                    statuses[execution['status']] += 1
                    require(execution['status'] in ('passed', 'not-run'), 'execution result')
                    if execution['status'] == 'passed':
                        output = fixture_map[cell['id']]['expectedOutput']
                        if cell['target'] in ('mcs51', 'stc12', 'stc15', 'stc89', 'stc15w'):
                            output += '\0'
                        require(execution['expectedOutput'] == output and execution['normalizedOutput'] == output,
                                'source-derived execution output')
                        require(not execution['timedOut'] and execution['stderr'] == '', 'execution timeout/diagnostics')
                        if cell['target'] != 'pc86':
                            require(execution['exitCode'] == execution['expectedExitCode'] == 0, 'guest exit expectation')
                summary = report['summary'][host]
                require(summary['cells'] == summary['compiled'] == len(cells), 'successful compilation count')
                require(summary['executionsPassed'] == statuses['passed']
                        and summary['executionsNotRun'] == statuses['not-run']
                        and summary['executionsFailed'] == 0, 'execution summary counts')
                if host != 'native':
                    require(summary['nativeByteMatches'] == len(cells), 'comparison summary count')
                actual_groups[host] = dict(summary)
            reports.append({'path': prefix + '/qualification.json', 'cells': len(cells),
                            'sourceDerivedFixtureCount': len(expected['fixtures']), 'groups': actual_groups})
    return reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--artifact', type=Path)
    parser.add_argument('--artifact-sha256')
    parser.add_argument('--artifact-bytes', type=int)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    require(re.fullmatch(r'[0-9a-f]{40}', args.revision), 'full expected revision required')
    supplied = [x is not None for x in (args.artifact, args.artifact_sha256, args.artifact_bytes)]
    require(all(supplied) or not any(supplied), 'supply complete artifact identity or source-only mode')
    summary = {'schemaVersion': 1, 'source': args.revision, 'status': 'failed',
               'mode': 'retained-matrix-source-comparison' if args.artifact else 'source-expectation-inventory',
               'errors': [], 'limits': ['No new compiler, emulator or browser executions.',
               'Checks fixture bytes and expected output literals against pinned source; not independent language conformance.',
               'Run/artifact provenance and retained executable byte comparisons belong to the separate full audit.']}
    try:
        expected = source_expectations(args.repo.resolve(), args.revision)
        summary.update(maintainedTargets=len(expected['targets']), languageTargetPairs=len(expected['pairs']),
                       profileFixtures=len(expected['fixtures']), cellsPerFullMatrix=len(expected['cells']),
                       pairMembership=expected['pairs'], sourceInputs=expected['inputs'],
                       maintainedPlatformInputs=expected['maintainedPlatformInputs'])
        if args.artifact:
            data = args.artifact.read_bytes()
            require(len(data) == args.artifact_bytes and digest(data) == args.artifact_sha256, 'external artifact identity')
            summary['artifact'] = {'bytes': len(data), 'sha256': digest(data)}
            summary['reports'] = verify_reports(args.artifact, args.revision, expected)
        summary['status'] = 'passed'
    except Exception as error:
        summary['errors'].append(str(error))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps({key: summary.get(key) for key in ('status', 'mode', 'errors', 'maintainedTargets',
                     'languageTargetPairs', 'profileFixtures', 'cellsPerFullMatrix')}, indent=2))
    return 0 if summary['status'] == 'passed' else 1


if __name__ == '__main__':
    sys.exit(main())
