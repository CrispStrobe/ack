#!/usr/bin/env python3
"""Replay the comparator controls; self-comparison is not build repeatability.

Use the independently audited original package (source 7dffb798) and the ACK
checkout containing compare-packages.py. This reproduces the already executed
self, wrong-source and rehashed archive-member-order controls without builds.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', required=True, type=Path)
parser.add_argument('--package', required=True, type=Path)
parser.add_argument('--output', required=True, type=Path)
args = parser.parse_args()
repo, original, output = (p.resolve() for p in (args.repo, args.package, args.output))
output.mkdir(parents=True, exist_ok=True)
revision = '7dffb7982ff64109c60263814eb150064f5acef4'
wrong_revision = '4824d11ee55cde078fabeabac2f33cccf014ff18'
helper = repo / 'doc/audit/2026-12-02/runtime-archive-order/compare-packages.py'
base = [sys.executable, '-B', str(helper), '--repo', str(repo),
        '--left', str(original), '--left-revision', revision]


def run(right, expected_revision, name):
    report = output / name
    result = subprocess.run(base + ['--right', str(right), '--right-revision', expected_revision,
                                    '--output', str(report)], capture_output=True, text=True, timeout=30)
    return result.returncode, json.loads(report.read_text())


code, data = run(original, revision, 'self-comparison.json')
assert code == 0 and data['status'] == 'passed', data
assert data['comparisonMode'] == 'same-package-control', data
code, data = run(original, wrong_revision, 'mislabelled-source.json')
assert code == 1 and data['status'] == 'failed', data
assert any('clean source identity' in error for error in data['errors']), data

with tempfile.TemporaryDirectory(prefix='package-order-control-', dir=output.parent) as tmp:
    changed = Path(tmp) / 'package'
    shutil.copytree(original, changed)
    manifest = json.loads((changed / 'manifest.json').read_text())
    fsfile = changed / manifest['filesystem']
    filesystem = json.loads(fsfile.read_text())
    entry = next(item for item in filesystem['files']
                 if 'linux386' in item['path'] and item['path'].endswith('/libsys.a'))
    contents = base64.b64decode(entry['data'])
    segments, offset = [], 2
    while offset < len(contents):
        start = offset
        header = contents[offset:offset + 26]
        size = (int.from_bytes(header[22:24], 'little') << 16) | int.from_bytes(header[24:26], 'little')
        offset += 26 + size
        if size % 2 and offset < len(contents):
            offset += 1
        segments.append(contents[start:offset])
    assert len(segments) > 2 and offset == len(contents)
    mutated = contents[:2] + segments[1] + segments[0] + b''.join(segments[2:])
    assert mutated != contents
    entry['data'] = base64.b64encode(mutated).decode()
    fsfile.write_text(json.dumps(filesystem, sort_keys=True, indent=2) + '\n')
    for item in manifest['filesystemInventory']:
        if item['path'] == entry['path']:
            item['bytes'], item['sha256'] = len(mutated), hashlib.sha256(mutated).hexdigest()
    for item in manifest['files']:
        if item['path'] == manifest['filesystem']:
            encoded = fsfile.read_bytes()
            item['bytes'], item['sha256'] = len(encoded), hashlib.sha256(encoded).hexdigest()
    (changed / 'manifest.json').write_text(json.dumps(manifest, sort_keys=True, indent=2) + '\n')
    code, data = run(changed, revision, 'rehashed-archive-order.json')
    assert code == 1 and data['status'] == 'failed', data
    assert any(item['path'] == entry['path'] for item in data['decodedFilesystem']['differentBytes']), data
    assert 'payloads membership or bytes differ' in data['errors'], data
    assert data['left']['revision'] == data['right']['revision'] == revision
    print(json.dumps({'selfComparisonControlPassed': True, 'mislabelledSourceRejected': True,
                      'rehashedArchiveOrderRejected': True, 'archive': entry['path'],
                      'differentDecodedPayloads': len(data['decodedFilesystem']['differentBytes']),
                      'independentBuildRepeatabilityClaimed': False}, indent=2))
