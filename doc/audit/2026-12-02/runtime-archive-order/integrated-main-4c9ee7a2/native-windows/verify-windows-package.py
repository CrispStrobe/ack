#!/usr/bin/env python3
"""Audit a GitHub Windows package against independently supplied source identity."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import subprocess
import zipfile


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--artifact', type=Path, required=True)
    parser.add_argument('--metadata', type=Path, required=True,
                        help='Exact artifact object independently fetched from GitHub API')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--expected-head', required=True)
    parser.add_argument('--expected-checkout', required=True)
    parser.add_argument('--expected-tree', required=True)
    parser.add_argument('--equivalent-revision', action='append', default=[])
    parser.add_argument('--run-id', type=int, required=True)
    parser.add_argument('--job-id', type=int, required=True)
    parser.add_argument('--artifact-name', required=True)
    args = parser.parse_args()
    revisions = {args.expected_head, args.expected_checkout, *args.equivalent_revision}
    require(all(re.fullmatch(r'[0-9a-f]{40}', r) for r in revisions | {args.expected_tree}),
            'expected revisions and tree must be complete Git SHA-1 object IDs')
    require(args.run_id > 0 and args.job_id > 0, 'positive independently selected run/job IDs')
    meta = json.loads(args.metadata.read_text())
    require(meta['workflow_run']['id'] == args.run_id and
            meta['workflow_run']['head_sha'] == args.expected_head,
            'artifact run/source identity')
    require(meta['name'] == args.artifact_name, 'artifact name/checkout identity')
    require(not meta['expired'], 'artifact is not expired')
    data = args.artifact.read_bytes()
    require(len(data) == meta['size_in_bytes'], 'outer ZIP size')
    require('sha256:' + digest(data) == meta['digest'], 'outer ZIP API digest')
    actual_trees = {}
    for revision in sorted(revisions):
        tree = subprocess.check_output(['git', '-C', str(args.repo), 'rev-parse', revision + '^{tree}'],
                                       text=True, timeout=30).strip()
        require(tree == args.expected_tree, 'all supplied revisions have the expected complete Git tree')
        actual_trees[revision] = tree
    stem = 'ack-' + args.expected_checkout + '-windows-x86_64'
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        require(archive.testzip() is None, 'outer ZIP CRCs')
        names = archive.namelist()
        expected_names = {stem + '.manifest.json', stem + '.sha256', stem + '-setup.exe'}
        require(len(names) == len(set(names)) == 3 and set(names) == expected_names,
                'exact artifact membership')
        manifest_bytes = archive.read(stem + '.manifest.json')
        manifest = json.loads(manifest_bytes)
        require(manifest['schemaVersion'] == 1 and
                manifest['repository'] == 'https://github.com/CrispStrobe/ack',
                'manifest schema/repository')
        require(manifest['revision'] == args.expected_checkout and
                manifest['sourceTree'] == args.expected_tree, 'manifest exact source identity')
        require(manifest['sourceUrl'] == 'https://github.com/CrispStrobe/ack/tree/' + args.expected_checkout,
                'manifest exact source URL')
        require(manifest['host'] == 'windows-x86_64' and manifest['version'] == args.expected_checkout,
                'manifest host/version')
        expected_time = subprocess.check_output(['git', '-C', str(args.repo), 'show', '-s', '--format=%cI',
                                                args.expected_checkout], text=True, timeout=30).strip()
        require(manifest['sourceCommitTime'] == expected_time, 'manifest source commit time')
        checksums = archive.read(stem + '.sha256')
        checked = set()
        for line in checksums.decode().splitlines():
            expected_hash, name = line.split('  ', 1)
            require(name in expected_names and name not in checked, 'checksum membership')
            require(digest(archive.read(name)) == expected_hash, 'checksum value: ' + name)
            checked.add(name)
        require(checked == {stem + '.manifest.json', stem + '-setup.exe'}, 'complete checksum file')
        installer = archive.read(stem + '-setup.exe')
        require(manifest['artifact'] == {'filename': stem + '-setup.exe', 'bytes': len(installer),
                                         'sha256': digest(installer)}, 'installer manifest size and digest')
        require(len(installer) >= 64 and installer[:2] == b'MZ', 'installer DOS header')
        pe_offset = struct.unpack_from('<I', installer, 0x3c)[0]
        require(pe_offset + 6 <= len(installer) and installer[pe_offset:pe_offset + 4] == b'PE\0\0',
                'installer PE header')
        machine = struct.unpack_from('<H', installer, pe_offset + 4)[0]
        require(machine == 0x8664, 'installer PE machine must match windows-x86_64 host')
    result = {'status': 'passed', 'headRevision': args.expected_head,
              'actualCheckout': args.expected_checkout, 'gitTrees': actual_trees,
              'run': args.run_id, 'windowsJob': args.job_id,
              'outerArtifact': {'id': meta['id'], 'name': meta['name'], 'bytes': len(data),
                                'sha256': digest(data), 'zipEntries': 3, 'crcs': 'passed'},
              'manifestSha256': digest(manifest_bytes), 'installer': manifest['artifact'],
              'installerPeMachine': hex(machine),
              'scope': 'Independent downloaded-byte and exact-source audit. The installer was built by CI, not installed or executed by this audit; installed Windows behavior remains unqualified here.'}
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / 'windows-package-audit.json').write_text(json.dumps(result, indent=2) + '\n')
    (args.output / 'windows-manifest.json').write_bytes(manifest_bytes)
    (args.output / 'windows-checksums.sha256').write_bytes(checksums)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
