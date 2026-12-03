#!/usr/bin/env python3
"""Compare a fully audited new package with the delivered DOS86 package bytes.

The predecessor ZIP is authenticated against inventories and audit receipts in
the selected Git source. If no explicit predecessor ZIP is supplied, its exact
bytes are recovered from the committed multipart retained archive. Provenance
manifests remain distinct; actual assets and normalized payloads are compared.
"""
import argparse
import base64
import gzip
import importlib.util
import io
import json
from pathlib import Path
import re
import tarfile
import zipfile

PREVIOUS_SOURCE = '7da0314f44e7902cfb914c183a2befd2158b3475'
PREVIOUS_ROOT = 'doc/audit/2026-12-03/dos86-matrix/remote-7da0314f'
HARNESS_CHANGES = {'.github/workflows/wasm.yml', 'scripts/dos_execution.py', 'scripts/test-wasm-targets.py',
                   'tests/wasm/dos-dpmi-probe.s', 'tests/wasm/dos-execution.py', 'tests/wasm/dos386-control.s'}
SPEC = importlib.util.spec_from_file_location('independent_delivered_package_bytes', Path(__file__).with_name('verify-dos-artifact.py'))
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


def previous_package(repo, revision, supplied=None):
    def source(name):
        return audit.source_file(repo, revision, PREVIOUS_ROOT + '/' + name)
    retention = audit.load_json(source('retention.json'))
    inventory = {row['path']: row for row in audit.load_json(gzip.decompress(source('retained-files.json.gz')))['files']}
    previous_audit = audit.load_json(source('package-audit/summary.json'))
    execution_audit = audit.load_json(source('summary.json'))
    audit.require(retention['status'] == previous_audit['status'] == execution_audit['status'] == 'passed', 'authenticated prior audits passed')
    audit.require(retention['source'] == previous_audit['source'] == execution_audit['source'] == PREVIOUS_SOURCE, 'prior audit source agreement')
    audit.require(previous_audit['artifact'] == execution_audit['artifact']
                  and previous_audit['workflowRun'] == execution_audit['workflowRun'], 'prior artifact/run agreement')
    if supplied:
        data = supplied.read_bytes()
        origin = {'input': str(supplied.resolve()), 'authentication': 'Exact ZIP bytes checked against pinned prior inventory and package audit.'}
    else:
        parts = audit.load_json(source('archive-parts.json'))
        audit.require({key: parts['archive'][key] for key in ('bytes', 'sha256')} == retention['archive'], 'prior archive identity agreement')
        chunks = []
        for row in parts['parts']:
            audit.safe_path(row['path'])
            chunk = source(row['path'])
            audit.verify(chunk, row, 'actual Git-pinned prior archive part')
            chunks.append(chunk)
        raw_archive = b''.join(chunks)
        audit.verify(raw_archive, retention['archive'], 'actual reassembled prior archive')
        found = []
        with tarfile.open(fileobj=io.BytesIO(raw_archive), mode='r|xz') as archive:
            for member in archive:
                if member.name == 'wasm/ack-wasm.zip':
                    audit.require(member.isfile() and member.size == inventory[member.name]['bytes'], 'prior retained ZIP member')
                    with archive.extractfile(member) as stream:
                        found.append(stream.read())
        audit.require(len(found) == 1, 'unique prior full package in retained archive')
        data = found[0]
        origin = {'gitSource': revision, 'retainedArchive': retention['archive'], 'parts': len(parts['parts']),
                  'authentication': 'Every prior archive part and complete reassembled bytes verified from pinned Git.'}
    audit.verify(data, inventory['wasm/ack-wasm.zip'], 'actual prior full package inventory identity')
    audit.verify(data, previous_audit['packages']['full']['archive'], 'actual prior full package audit identity')
    return data, previous_audit, {'source': PREVIOUS_SOURCE, 'origin': origin,
           'archive': audit.identity(data), 'workflowRun': previous_audit['workflowRun'], 'outerArtifact': previous_audit['artifact']}


def rehash_package(data, expected_source, package_receipt):
    audit.verify(data, package_receipt['archive'], 'audited package ZIP')
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        audit.require(len(names) == len(set(names)) and archive.testzip() is None, 'unique package members and correct CRC')
        raw_manifest = audit.read(archive, 'manifest.json')
        audit.verify(raw_manifest, package_receipt['manifest'], 'audited package manifest')
        manifest = audit.load_json(raw_manifest)
        audit.require(manifest['source'] == package_receipt['source'] and manifest['source']['revision'] == expected_source
                      and manifest['source']['dirty'] is False and manifest['source']['changedPaths'] == [], 'distinct clean package source')
        audit.require(len(manifest['files']) == len({row['path'] for row in manifest['files']}), 'unique manifest assets')
        audit.require(set(names) == {'manifest.json', *(row['path'] for row in manifest['files'])}, 'complete actual package membership')
        assets = {name: audit.read(archive, name) for name in names if name != 'manifest.json'}
        expected_assets = {row['path']: {key: row[key] for key in ('bytes', 'sha256')} for row in manifest['files']}
        audit.require({name: audit.identity(raw) for name, raw in assets.items()} == expected_assets, 'actual asset bytes match manifest')
        payload_rows = audit.load_json(assets[manifest['filesystem']])['files']
        audit.require(len(payload_rows) == len({row['path'] for row in payload_rows}) == manifest['filesystemFileCount'], 'unique complete decoded payloads')
        payloads = {row['path']: base64.b64decode(row['data'], validate=True) for row in payload_rows}
        expected_payloads = {row['path']: {key: row[key] for key in ('bytes', 'sha256')} for row in manifest['filesystemInventory']}
        audit.require(len(expected_payloads) == len(manifest['filesystemInventory'])
                      and {name: audit.identity(raw) for name, raw in payloads.items()} == expected_payloads, 'actual decoded runtime payloads match manifest')
        audit.require(len(assets) == 145 and len(payloads) == 551 and sum(name.endswith('.a') for name in payloads) == 218, 'complete full-package scope')
    return manifest, raw_manifest, assets, payloads


def differences(previous, new):
    return {path: {'previous': None if path not in previous else audit.identity(previous[path]),
                   'new': None if path not in new else audit.identity(new[path])}
            for path in sorted(set(previous) | set(new)) if previous.get(path) != new.get(path)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--artifact', required=True, type=Path)
    parser.add_argument('--new-audit', required=True, type=Path, help='completed verify-dos-artifact.py full-mode output directory')
    parser.add_argument('--previous-package', type=Path, help='optional retained prior ZIP; still authenticated against pinned Git inventories')
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    audit.require(re.fullmatch(r'[0-9a-f]{40}', args.revision), 'full expected new revision')
    args.repo, args.output = args.repo.resolve(), args.output.resolve()
    audit.require(not args.output.exists(), 'fresh package-comparison output required')
    args.output.mkdir(parents=True)
    result = {'status': 'failed', 'source': args.revision, 'previousSource': PREVIOUS_SOURCE,
              'verifier': audit.identity(Path(__file__).read_bytes()), 'errors': []}
    try:
        new_audit_raw = (args.new_audit / 'summary.json').read_bytes()
        new_audit = audit.load_json(new_audit_raw)
        package_audit_raw = (args.new_audit / 'package-audit/summary.json').read_bytes()
        package_audit = audit.load_json(package_audit_raw)
        audit.require(new_audit['status'] == package_audit['status'] == 'passed'
                      and new_audit['source'] == package_audit['source'] == args.revision
                      and new_audit['mode'] == 'full-artifact', 'completed independent full-source audits')
        audit.require(new_audit['packageAudit'] == package_audit and new_audit['artifact'] == package_audit['artifact']
                      and new_audit['workflowRun'] == package_audit['workflowRun'], 'new execution/package artifact agreement')
        result['newIndependentAudits'] = {'execution': audit.identity(new_audit_raw), 'package': audit.identity(package_audit_raw),
                                         'artifact': new_audit['artifact'], 'workflowRun': new_audit['workflowRun']}
        raw_artifact = args.artifact.read_bytes()
        audit.verify(raw_artifact, new_audit['artifact'], 'actual newly audited outer artifact')
        with zipfile.ZipFile(io.BytesIO(raw_artifact)) as archive:
            audit.require(archive.namelist().count('wasm/ack-wasm.zip') == 1, 'unique new full compiler ZIP')
            new_data = audit.read(archive, 'wasm/ack-wasm.zip')
            mips = audit.module(Path(__file__).with_name('audit-isolated-mips.py'), 'independent_full_mips_membership')
            expected = audit.source_expectations(args.repo, args.revision, audit.DEFAULT_BASELINE)
            result['isolatedMipsMembership'] = mips.audit_mips(archive, args.repo, args.revision, expected, package_audit['packages']['mips'])
        prior_data, prior_audit, result['previousPackage'] = previous_package(args.repo, args.revision, args.previous_package)
        old, old_manifest, old_assets, old_payloads = rehash_package(prior_data, PREVIOUS_SOURCE, prior_audit['packages']['full'])
        new, new_manifest, new_assets, new_payloads = rehash_package(new_data, args.revision, package_audit['packages']['full'])
        (args.output / 'previous-manifest.json').write_bytes(old_manifest)
        (args.output / 'new-manifest.json').write_bytes(new_manifest)
        result['manifests'] = {'previous': {'path': 'previous-manifest.json', **audit.identity(old_manifest), 'source': old['source']},
                               'new': {'path': 'new-manifest.json', **audit.identity(new_manifest), 'source': new['source']},
                               'identicalBytes': old_manifest == new_manifest}
        result['newPackage'] = audit.identity(new_data)
        result['packageBytesIdentical'] = prior_data == new_data
        asset_changes, payload_changes = differences(old_assets, new_assets), differences(old_payloads, new_payloads)
        result['assets'] = {'previousCount': len(old_assets), 'newCount': len(new_assets),
                            'identicalCount': sum(old_assets.get(path) == raw for path, raw in new_assets.items()), 'differences': asset_changes}
        archives = {name for name in new_payloads if name.endswith('.a')}
        result['payloads'] = {'previousCount': len(old_payloads), 'newCount': len(new_payloads),
                              'identicalCount': sum(old_payloads.get(path) == raw for path, raw in new_payloads.items()),
                              'archives': len(archives), 'identicalArchives': len(archives - set(payload_changes)), 'differences': payload_changes}
        functional_keys = (set(old) | set(new)) - {'source', 'native', 'filesystemInventory'}
        result['functionalManifestDifferences'] = [key for key in sorted(functional_keys) if old.get(key) != new.get(key)]
        old_native = {row['path']: row['nativeSha256'] for row in old['filesystemInventory']}
        new_native = {row['path']: row['nativeSha256'] for row in new['filesystemInventory']}
        result['nativePayloadProvenanceDifferences'] = [{'path': path, 'previous': old_native.get(path), 'new': new_native.get(path)}
              for path in sorted(set(old_native) | set(new_native)) if old_native.get(path) != new_native.get(path)]
        result['nativeProvenance'] = {'previous': old['native'], 'new': new['native']}
        changed_paths = audit.git(args.repo, 'diff', '--name-only', PREVIOUS_SOURCE, args.revision).decode().splitlines()
        other_paths = [path for path in changed_paths if not path.startswith('doc/') and path not in ('PLAN.md', 'README.md')]
        result['sourceChanges'] = {'documentationPaths': len(changed_paths) - len(other_paths), 'harnessPaths': other_paths,
                                   'unexpectedPaths': sorted(set(other_paths) - HARNESS_CHANGES)}
        audit.require(set(other_paths) == HARNESS_CHANGES, 'new source changes stay within reviewed DOS qualification scope')
        audit.require(not asset_changes and not payload_changes and not result['functionalManifestDifferences'], 'actual package contents remain identical beyond provenance')
        result['status'] = 'passed'
        result['limits'] = ['Actual predecessor and new compiler ZIP assets and decoded payloads were rehashed and byte-compared.',
                            'Separate source manifests and native build provenance retain their distinct identities.',
                            'Raw native archive hashes are recorded provenance; normalized payload bytes are compared directly.',
                            'This comparison does not imply a new native-host qualification or whole-package reproducibility across environments.']
    except Exception as error:
        result['errors'].append(str(error))
    (args.output / 'comparison.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({key: result.get(key) for key in ('status', 'source', 'previousSource', 'assets', 'payloads', 'errors')}, indent=2))
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
