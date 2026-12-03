#!/usr/bin/env python3
"""Source-derived membership and retained-byte checks for isolated MIPS matrix.

Called by full package comparison and retained replay. It does not import the
production matrix evaluator and does not run compilers or the target emulator.
"""
import base64
import importlib.util
from pathlib import Path, PurePosixPath

SPEC = importlib.util.spec_from_file_location('independent_isolated_mips_core', Path(__file__).with_name('verify-dos-artifact.py'))
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


def audit_mips(reader, repo, revision, expected, package_receipt):
    package_prefix = 'wasm-mips-only/.obj/wasm'
    prefix = package_prefix + '/targets-node'
    raw_manifest = audit.read(reader, package_prefix + '/package/manifest.json')
    audit.verify(raw_manifest, package_receipt['manifest'], 'isolated MIPS package manifest')
    manifest = audit.load_json(raw_manifest)
    audit.require(manifest['source'] == package_receipt['source'] and manifest['source']['revision'] == revision
                  and manifest['source']['dirty'] is False and manifest['source']['changedPaths'] == [], 'isolated MIPS clean compiler source')
    audit.require(manifest['capabilities']['targets'] == ['linuxmips'], 'isolated MIPS package capability scope')
    report_bytes = audit.read(reader, prefix + '/qualification.json')
    report = audit.load_json(report_bytes)
    audit.require(report['status'] == 'passed' and report['buildManifest'] == manifest
                  and report['compilerSource']['revision'] == revision and report['compilerSource']['dirty'] is False
                  and report['compilerSource']['changedPaths'] == []
                  and report['compilerSource']['sha256'] == manifest['source']['sourceTreeSha256'], 'isolated MIPS report/package source')
    audit.require(report['nativeIdentity'] == manifest['native'], 'isolated MIPS native identity')
    native_files = report['nativeToolchain']['files']
    audit.require(audit.digest(audit.canonical(native_files)) == report['nativeToolchain']['sha256'] == manifest['native']['toolchainSha256']
                  and len(native_files) == report['nativeToolchain']['fileCount'] == manifest['native']['toolchainFileCount'], 'isolated native inventory identity')
    package_files = sorted([*manifest['files'], {'path': 'manifest.json', **audit.identity(raw_manifest)}], key=lambda row: row['path'])
    audit.require(report['package'] == {'files': package_files, 'sha256': audit.digest(audit.canonical(package_files))}, 'isolated MIPS package inventory')
    harness = audit.literal_assignment(audit.source_file(repo, revision, 'scripts/test-wasm-targets.py'), 'HARNESS')
    audit.require(report['harness'] == {path: audit.digest(audit.source_file(repo, revision, path)) for path in harness}, 'isolated MIPS source-pinned harness')
    cells = [row for row in expected['cells'] if row['target'] == 'linuxmips']
    audit.require(len(cells) == 28 and report['expectedCells'] == 28 and report['requestedTargets'] == ['linuxmips']
                  and report['allAdvertisedTargets'] is True and report['requestedHosts'] == ['node']
                  and set(report['engines']) == {'node'}, 'complete isolated MIPS target/host scope')
    cases_bytes = audit.read(reader, prefix + '/cases.json')
    cases = audit.load_json(cases_bytes)
    audit.require(cases['targets'] == ['linuxmips'] and cases['cells'] == cells
                  and cases['fixtures'] == expected['fixtures'] and cases['capabilities'] == manifest['capabilities'], 'source-derived isolated MIPS case membership')
    audit.verify(cases_bytes, report['hostedCaseInput'], 'isolated MIPS hosted case file')
    projected = [dict(row, files={path: audit.digest(text.encode()) for path, text in row['files'].items()}) for row in expected['fixtures']]
    audit.require(report['fixtures'] == projected, 'isolated MIPS source-derived fixture bytes/output')
    for field, value in expected['targets']['linuxmips'].items():
        audit.require(manifest['capabilities']['targetDetails']['linuxmips'].get(field) == value, 'isolated MIPS source-derived target capability')
    fixture_map = {row['id']: row for row in expected['fixtures']}
    raw = audit.load_json(audit.read(reader, prefix + '/node-raw.json'))
    audit.require(raw['status'] == 'passed' and [audit.key(row) for row in raw['cells']] == [audit.key(row) for row in cells], 'complete actual raw Node membership')
    raw_cells = {audit.key(row): row for row in raw['cells']}
    native, observations = {}, []
    for host, rows in [('native', report['nativeCells']), ('node', report['engines']['node']['cells'])]:
        audit.require(len(rows) == len(cells)
                      and [{name: row.get(name) for name in cell} for row, cell in zip(rows, cells)] == cells, 'complete ordered isolated MIPS cells: ' + host)
        for row in rows:
            key = audit.key(row)
            path = host + '/linuxmips/' + row['id'] + '-O' + str(row['optimize']) + '/' + row['filename']
            audit.require(row['artifact']['path'] == path, 'isolated MIPS actual artifact path')
            data = audit.read(reader, prefix + '/' + path)
            audit.verify(data, row['artifact'], 'actual isolated MIPS artifact')
            audit.require(0 < len(data) <= row['maxArtifactBytes'], 'isolated MIPS artifact bound')
            if host == 'native':
                audit.require(row['compile']['status'] == 'passed' and row['compile']['exitCode'] == 0
                              and row['compile']['timedOut'] is False, 'isolated native compilation')
                native[key] = data
            else:
                audit.require(row['status'] == 'passed' and row['stages'] and all(stage['exitCode'] == 0 for stage in row['stages']), 'isolated Node compilation')
                audit.require(data == native[key] == base64.b64decode(raw_cells[key]['artifactBase64'], validate=True), 'actual isolated native/Node/raw bytes')
                audit.require(row['byteComparison']['status'] == 'passed' and row['byteComparison']['nativeSha256'] == audit.digest(data), 'isolated MIPS recorded native comparison')
            execution = row['execution']
            audit.require(audit.load_json(audit.read(reader, prefix + '/' + str(PurePosixPath(path).parent) + '/execution.json')) == execution,
                          'isolated MIPS retained execution receipt')
            output = fixture_map[row['id']]['expectedOutput']
            audit.require(execution['status'] == 'passed' and execution['exitCode'] == execution['expectedExitCode'] == 0
                          and execution['timedOut'] is False and execution['stderr'] == ''
                          and execution['stdout'] == execution['normalizedOutput'] == execution['expectedOutput'] == output,
                          'isolated MIPS source-derived execution receipt')
            observations.append({'host': host, 'cell': list(key), 'artifact': audit.identity(data)})
        summary = report['summary'][host]
        audit.require(summary['cells'] == summary['compiled'] == summary['executionsPassed'] == 28
                      and summary['executionsNotRun'] == summary['executionsFailed'] == 0
                      and summary['nativeByteMatches'] == (28 if host == 'node' else 0), 'isolated MIPS measured summary counts')
    return {'status': 'passed', 'source': revision, 'report': prefix + '/qualification.json',
            'receipt': audit.identity(report_bytes), 'sourceDerivedCellsPerHost': 28, 'nativeArtifacts': 28,
            'nodeArtifactsAndActualByteMatches': 28, 'executionReceiptsPerHost': 28, 'observations': observations,
            'scope': 'Complete source-derived isolated MIPS membership, actual compile artifacts/raw Node bytes and existing execution receipts; no new target execution.'}
