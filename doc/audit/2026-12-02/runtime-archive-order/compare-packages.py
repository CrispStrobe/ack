#!/usr/bin/env python3
"""Compare two independently audited extracted ACK WASM packages.

Expected revisions must come from the separate artifact audits. This helper
checks retained bytes and Git source identities; it neither builds compilers
nor establishes independent build provenance, cross-host or ZIP identity.
Only manifest provenance is exempt from byte equality. All other package files
and all decoded filesystem payloads, including complete archives, must match.
"""
import argparse
import base64
import json
from pathlib import Path
import re
import subprocess
import sys

import verify_artifact as audit
from verify_artifact import check as require, record, verify


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'duplicate JSON key: ' + key)
        result[key] = value
    return result


def read_json(data):
    return json.loads(data, object_pairs_hook=unique_object)


def digest_json(value):
    return record(json.dumps(value, sort_keys=True, separators=(',', ':')).encode())['sha256']


def indexed(entries, label):
    result = {}
    for entry in entries:
        path = entry['path']
        require(isinstance(path, str) and path not in result, label + ': duplicate or invalid path')
        result[path] = entry
    return result


def git_leaves(repo, revision):
    raw = subprocess.check_output(['git', '-C', str(repo), 'ls-tree', '-r', '-z', revision], timeout=30)
    leaves = {}
    for item in raw.split(b'\0'):
        if not item:
            continue
        metadata, raw_path = item.split(b'\t', 1)
        mode, kind, oid = metadata.decode().split()
        require(kind == 'blob' and mode in ('100644', '100755', '120000'), 'unsupported Git leaf')
        leaves[raw_path.decode()] = {'mode': mode, 'objectType': kind, 'oid': oid}
    tree = subprocess.check_output(['git', '-C', str(repo), 'rev-parse', revision + '^{tree}'], timeout=30).decode().strip()
    return tree, leaves


def load_package(root, revision, repo):
    manifest_path = root / 'manifest.json'
    require(not manifest_path.is_symlink(), 'manifest must not be a symlink')
    manifest_bytes = manifest_path.read_bytes()
    manifest = read_json(manifest_bytes)
    require(manifest['schemaVersion'] == 1, 'unsupported manifest schema')
    source = manifest['source']
    require(source['revision'] == revision and source['dirty'] is False and source['changedPaths'] == [],
            'manifest clean source identity: ' + str(root))
    files = indexed(manifest['files'], 'package files')
    for path in files:
        require(path not in ('', '.', '..', 'manifest.json') and '/' not in path and '\\' not in path,
                'package asset must be a flat filename')
    actual = {p.name for p in root.iterdir()}
    require(actual == set(files) | {'manifest.json'}, 'extracted package membership: ' + str(root))
    contents = {}
    for path, expected in files.items():
        file = root / path
        require(file.is_file() and not file.is_symlink(), 'package asset must be a regular file: ' + path)
        contents[path] = file.read_bytes()
        verify(contents[path], expected, 'package ' + path)
    filesystem = read_json(contents[manifest['filesystem']])
    require(filesystem['schemaVersion'] == 1, 'unsupported filesystem schema')
    encoded = indexed(filesystem['files'], 'filesystem files')
    inventory = indexed(manifest['filesystemInventory'], 'filesystem inventory')
    require(set(encoded) == set(inventory) and len(encoded) == manifest['filesystemFileCount'], 'filesystem membership')
    payloads = {}
    for path, entry in encoded.items():
        payloads[path] = base64.b64decode(entry['data'], validate=True)
        verify(payloads[path], inventory[path], 'decoded ' + path)
    tree, leaves = git_leaves(repo, revision)
    audit.REPO = repo
    source_record, _ = audit.source_inventory(manifest['sourceExcludedPaths'], revision)
    require(source_record == {'files': source['sourceFileCount'], 'sha256': source['sourceTreeSha256']},
            'manifest source inventory disagrees with pinned Git revision')
    details = {'directory': str(root), 'revision': revision, 'gitTree': tree, 'manifest': record(manifest_bytes),
               'source': source, 'verifiedSourceInventory': source_record,
               'packageEntries': len(files) + 1, 'decodedPayloads': len(payloads),
               'decodedArchives': sum(path.endswith('.a') for path in payloads)}
    return {'manifest': manifest, 'manifestBytes': manifest_bytes, 'files': contents, 'payloads': payloads,
            'inventory': inventory, 'leaves': leaves, 'details': details}


def documentation(path):
    return path.startswith('doc/') or path in ('PLAN.md', 'README.md')


def differences(left, right):
    return [{'path': path, 'left': left.get(path), 'right': right.get(path)}
            for path in sorted(set(left) | set(right)) if left.get(path) != right.get(path)]


def compare(left, right, summary):
    source_delta = differences(left['leaves'], right['leaves'])
    implementation_delta = [entry for entry in source_delta if not documentation(entry['path'])]
    implementation = {path: value for path, value in left['leaves'].items() if not documentation(path)}
    summary['sourceComparison'] = {
        'excludedFromImplementationComparison': ['doc/**', 'PLAN.md', 'README.md'],
        'fullGitTreesIdentical': left['details']['gitTree'] == right['details']['gitTree'],
        'implementationEntries': len(implementation), 'implementationInventorySha256': digest_json(implementation),
        'implementationDifferences': implementation_delta,
        'documentationChanges': [entry for entry in source_delta if documentation(entry['path'])]}
    if implementation_delta:
        summary['errors'].append('implementation Git leaves differ')
    if left['manifest']['source']['repository'] != right['manifest']['source']['repository']:
        summary['errors'].append('source repositories differ')
    for name in ('files', 'payloads'):
        a, b = left[name], right[name]
        missing_left, missing_right = sorted(set(b) - set(a)), sorted(set(a) - set(b))
        changed = [{'path': p, 'left': record(a[p]), 'right': record(b[p])}
                   for p in sorted(set(a) & set(b)) if a[p] != b[p]]
        summary['packageFiles' if name == 'files' else 'decodedFilesystem'] = {
            'leftCount': len(a), 'rightCount': len(b), 'identicalCount': len(set(a) & set(b)) - len(changed),
            'onlyInLeft': missing_right, 'onlyInRight': missing_left, 'differentBytes': changed}
        if missing_left or missing_right or changed:
            summary['errors'].append(name + ' membership or bytes differ')
    archive_paths = sorted(p for p in set(left['payloads']) | set(right['payloads']) if p.endswith('.a'))
    summary['decodedFilesystem']['archiveCount'] = len(archive_paths)
    summary['decodedFilesystem']['identicalArchiveCount'] = sum(
        p in left['payloads'] and p in right['payloads'] and left['payloads'][p] == right['payloads'][p]
        for p in archive_paths)
    # Native staging fingerprints and pre-normalization archive hashes are
    # provenance, not delivered runtime bytes. Require all functional metadata.
    omitted = {'source', 'native', 'files', 'filesystemInventory'}
    semantic = [{k: v for k, v in package['manifest'].items() if k not in omitted} for package in (left, right)]
    semantic_delta = differences(*semantic)
    normalized_inventory = [{p: {k: v for k, v in entry.items() if k != 'nativeSha256'}
                             for p, entry in package['inventory'].items()} for package in (left, right)]
    inventory_delta = differences(*normalized_inventory)
    native_hash_delta = differences(
        {p: e.get('nativeSha256') for p, e in left['inventory'].items()},
        {p: e.get('nativeSha256') for p, e in right['inventory'].items()})
    if semantic_delta or inventory_delta:
        summary['errors'].append('functional manifest metadata differs')
    if any(not entry['path'].endswith('.a') for entry in native_hash_delta):
        summary['errors'].append('unexplained native hash difference outside archive metadata')
    summary['manifestComparison'] = {
        'bytesIdentical': left['manifestBytes'] == right['manifestBytes'],
        'functionalDifferences': semantic_delta, 'payloadInventoryDifferences': inventory_delta,
        'sourceProvenance': {'left': left['manifest']['source'], 'right': right['manifest']['source']},
        'nativeProvenance': {'left': left['manifest']['native'], 'right': right['manifest']['native']},
        'nativeArchiveHashDifferences': native_hash_delta,
        'exceptionExplanation': 'Only manifest.json is excluded from package byte equality. Source revisions and complete source inventories may differ for the recorded documentation changes. Native staging fingerprints and pre-normalization archive hashes are recorded separately; this comparison does not claim their byte identity. Functional package metadata and delivered normalized archive bytes must agree.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path, help='ACK checkout containing both pinned Git revisions')
    parser.add_argument('--left', required=True, type=Path, help='First independently audited extracted package')
    parser.add_argument('--right', required=True, type=Path, help='Second independently audited extracted package')
    parser.add_argument('--left-revision', required=True, help='Expected first source commit from its artifact audit')
    parser.add_argument('--right-revision', required=True, help='Expected second source commit from its artifact audit')
    parser.add_argument('--output', required=True, type=Path, help='JSON comparison report outside both package directories')
    args = parser.parse_args()
    for revision in (args.left_revision, args.right_revision):
        if not re.fullmatch(r'[0-9a-f]{40}', revision):
            parser.error('expected revisions must be full lowercase 40-character commit SHAs')
    repo, left_path, right_path, output = (p.resolve() for p in (args.repo, args.left, args.right, args.output))
    if any(output == p or p in output.parents for p in (left_path, right_path)):
        parser.error('--output must be outside both package directories')
    summary = {'schemaVersion': 1, 'status': 'failed', 'errors': [],
               'comparisonMode': 'same-package-control' if left_path == right_path else 'two-package-comparison',
               'expectedRevisions': {'left': args.left_revision, 'right': args.right_revision},
               'limits': ['Retained extracted package comparison; no new compiler builds or executions.',
                          'Independent CI artifact/build provenance is established by the separate audits, not this helper.',
                          'Self-comparison is a checker control and does not establish build repeatability.',
                          'No cross-host, native-toolchain, complete-source-tree or ZIP byte-identity claim.']}
    try:
        left = load_package(left_path, args.left_revision, repo)
        summary['left'] = left['details']
        right = load_package(right_path, args.right_revision, repo)
        summary['right'] = right['details']
        compare(left, right, summary)
        if not summary['errors']:
            summary['status'] = 'passed'
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as error:
        summary['errors'].append(str(error))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps({'status': summary['status'], 'errors': summary['errors'], 'report': str(output)}, indent=2))
    return 0 if summary['status'] == 'passed' else 1


if __name__ == '__main__':
    sys.exit(main())
