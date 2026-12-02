#!/usr/bin/env python3
"""Supplement a completed full artifact audit with strict nested membership.

This consumes, and binds, the existing independent Git-source/byte audit. It
does not replace that audit or independently establish workflow provenance.
"""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import re
import stat
import sys
import zipfile


def require(value, message):
    if not value:
        raise ValueError(message)


def record(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def unique(pairs):
    value = {}
    for key, entry in pairs:
        require(key not in value, 'duplicate JSON key: ' + key)
        value[key] = entry
    return value


def parse(data):
    return json.loads(data, object_pairs_hook=unique)


def indexed(rows, label):
    paths = [row['path'] for row in rows]
    require(len(paths) == len(set(paths)), label + ': duplicate inventory path')
    return {row['path']: row for row in rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact', type=Path, required=True)
    parser.add_argument('--artifact-sha256', required=True)
    parser.add_argument('--artifact-bytes', type=int, required=True)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--summary', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = {'schemaVersion': 1, 'status': 'failed', 'source': args.revision, 'errors': [],
              'limits': ['Depends on the separately completed full verifier for Git-source reconstruction and matrix/EM-regeneration checks.',
                         'Full and isolated MIPS packages were built within one Linux CI job; no cross-host or whole-package reproducibility claim.']}
    try:
        require(re.fullmatch(r'[0-9a-f]{40}', args.revision), 'full expected revision')
        require(re.fullmatch(r'[0-9a-f]{64}', args.artifact_sha256) and args.artifact_bytes > 0, 'external artifact identity')
        data = args.artifact.read_bytes()
        identity = {'bytes': args.artifact_bytes, 'sha256': args.artifact_sha256}
        require(record(data) == identity, 'download/API identity')
        summary_data = args.summary.read_bytes()
        summary = parse(summary_data)
        require(summary['status'] == 'passed' and summary['source'] == args.revision, 'full verifier source/status')
        require({key: summary['artifact'][key] for key in identity} == identity, 'full verifier artifact identity')
        require(summary['sourceInventory']['files'] > 0, 'nonempty independently reconstructed source inventory')
        report.update(artifact=summary['artifact'], fullVerifierSummary=record(summary_data))
        packages = {}
        excluded = None
        with zipfile.ZipFile(io.BytesIO(data)) as outer:
            for label, prefix in [('full', 'wasm'), ('mips', 'wasm-mips-only/.obj/wasm')]:
                raw = outer.read(prefix + '/ack-wasm.zip')
                require(record(raw) == summary['packages'][label]['archive'], label + ' audited inner ZIP identity')
                with zipfile.ZipFile(io.BytesIO(raw)) as nested:
                    entries = nested.infolist()
                    names = [entry.filename for entry in entries]
                    require(len(names) == len(set(names)), label + ' duplicate nested ZIP path')
                    require(all(not entry.is_dir() and entry.filename not in ('', '.', '..')
                                and '/' not in entry.filename and '\\' not in entry.filename
                                and stat.S_IFMT(entry.external_attr >> 16) == stat.S_IFREG
                                for entry in entries), label + ' flat regular files')
                    manifest_data = nested.read('manifest.json')
                    require(record(manifest_data) == summary['packages'][label]['manifest'], label + ' audited manifest identity')
                    manifest = parse(manifest_data)
                    source = manifest['source']
                    require(source['revision'] == args.revision and source['dirty'] is False
                            and source['changedPaths'] == [], label + ' clean source identity')
                    if excluded is None:
                        excluded = manifest['sourceExcludedPaths']
                    require(manifest['sourceExcludedPaths'] == excluded, label + ' same source exclusions')
                    require({'files': source['sourceFileCount'], 'sha256': source['sourceTreeSha256']}
                            == summary['sourceInventory'], label + ' independently reconstructed pinned Git inventory')
                    files = indexed(manifest['files'], label + ' package files')
                    require('manifest.json' not in files and set(names) == set(files) | {'manifest.json'}, label + ' exact package membership')
                    contents = {path: nested.read(path) for path in files}
                    for path, content in contents.items():
                        require(record(content) == {key: files[path][key] for key in ('bytes', 'sha256')}, label + ' file bytes: ' + path)
                    filesystem = parse(contents[manifest['filesystem']])
                    encoded = indexed(filesystem['files'], label + ' filesystem files')
                    inventory = indexed(manifest['filesystemInventory'], label + ' filesystem inventory')
                    require(set(encoded) == set(inventory) and len(encoded) == manifest['filesystemFileCount'], label + ' exact payload membership')
                    payloads = {path: base64.b64decode(entry['data'], validate=True) for path, entry in encoded.items()}
                    for path, content in payloads.items():
                        require(record(content) == {key: inventory[path][key] for key in ('bytes', 'sha256')}, label + ' payload bytes: ' + path)
                    packages[label] = {'contents': contents, 'payloads': payloads,
                                       'wasm': {path: contents[path] for path in contents if path.endswith('.wasm')},
                                       'archives': {path: payloads[path] for path in payloads if path.endswith('.a')}}
                    report.setdefault('packages', []).append({'package': label, 'prefix': prefix,
                        'entries': len(names), 'manifestFiles': len(files), 'payloads': len(payloads),
                        'archives': len(packages[label]['archives']), 'wasmModules': len(packages[label]['wasm']),
                        'uniqueFlatRegularFilesAndExactInventories': 'passed'})
        subset = {}
        for field in ('payloads', 'wasm', 'archives'):
            full, mips = packages['full'][field], packages['mips'][field]
            require(len(mips) > 0 and set(mips) <= set(full), 'complete nonempty MIPS subset: ' + field)
            require(all(full[path] == contents for path, contents in mips.items()), 'full/MIPS byte equality: ' + field)
            subset[field] = len(mips)
        previous = summary['independentFullAndMipsBuilds']
        require(previous['differentPayloads'] == [] and previous['differentWasmModules'] == [], 'full verifier difference lists')
        require(previous['commonPayloads'] == subset['payloads'] and previous['commonArchives'] == subset['archives']
                and previous['commonWasmModules'] == subset['wasm'], 'full verifier complete subset counts')
        report.update(status='passed', bothSourceInventoriesMatchPinnedGit=summary['sourceInventory'],
                      sourceExcludedPaths=excluded, fullAndIsolatedMipsBytes={'status': 'passed',
                      'completeMipsSubsetCounts': subset, 'differentPayloads': [], 'differentWasmModules': [],
                      'differentArchives': []})
    except Exception as error:
        report['errors'].append(str(error))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report.get(key) for key in ('status', 'source', 'errors', 'fullAndIsolatedMipsBytes')}, indent=2))
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    sys.exit(main())
