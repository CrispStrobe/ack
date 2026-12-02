#!/usr/bin/env python3
"""Verify already uploaded package bytes while the publish job is pending.

This focused continuation reuses the controlled release/package primitives.
It deliberately does not call the full release audit or claim public identity.
"""
import argparse
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('release_audit', HERE / 'verify-release.py')
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)
require = release.require


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--artifact', required=True, type=Path)
    parser.add_argument('--metadata', required=True, type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--run-id', required=True, type=int)
    parser.add_argument('--scratch', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    metadata = release.read_json((args.metadata / 'artifact-list.json').read_bytes())
    require(metadata['total_count'] == len(metadata['artifacts']) == 1, 'one complete artifact record')
    expected = metadata['artifacts'][0]
    require(expected['id'] > 0 and expected['name'] == 'brickwright-ack-wasm' and expected['expired'] is False,
            'artifact ID/name/expiry')
    require(expected['workflow_run']['id'] == args.run_id > 0
            and expected['workflow_run']['head_sha'] == args.revision, 'artifact expected run/source')
    jobs = release.read_json((args.metadata / 'package-complete-jobs.json').read_bytes())['jobs']
    package_jobs = [j for j in jobs if j['name'] == 'package']
    require(len(package_jobs) == 1, 'exactly one package job')
    job = package_jobs[0]
    require(job['run_id'] == args.run_id and job['head_sha'] == args.revision
            and job['status'] == 'completed' and job['conclusion'] == 'success', 'package job source/success')
    require(job['steps'] and all(s['status'] == 'completed' and s['conclusion'] == 'success' for s in job['steps']),
            'all actual package steps passed')
    require(any(s['name'] == 'Build and verify the archive' for s in job['steps']), 'package smoke step')
    outer = args.artifact.read_bytes()
    require(expected['digest'] == 'sha256:' + release.audit.sha(outer)
            and expected['size_in_bytes'] == len(outer), 'independent API outer digest/size')
    files = release.flat_zip(outer, 'outer ZIP')
    require(set(files) == release.EXPECTED, 'exact four-file membership')
    release.check_checksums(files)
    manifest = release.read_json(files['manifest.json'])
    receipt = release.read_json(files['build-receipt.json'])
    require(receipt['schemaVersion'] == 1 and receipt['source'] == manifest['source'], 'receipt/source identity')
    require(manifest['source']['repository'] == release.REPOSITORY_URL
            and manifest['sourceExcludedPaths'] == release.SOURCE_EXCLUDES, 'source repository/exclusions')
    require(receipt['manifestSha256'] == release.audit.sha(files['manifest.json']), 'receipt manifest digest')
    release.audit.verify(files['ack-wasm.zip'], receipt['archive'], 'receipt inner ZIP')
    inner = release.flat_zip(files['ack-wasm.zip'], 'inner ZIP')
    require(inner['manifest.json'] == files['manifest.json'], 'inner/external manifest equality')
    require(set(inner) == set(release.comparison.indexed(manifest['files'], 'package files')) | {'manifest.json'},
            'inner ZIP manifest membership')
    package = args.scratch / 'package'
    require(not package.exists(), 'fresh extraction destination')
    package.mkdir(parents=True)
    for name, data in inner.items():
        (package / name).write_bytes(data)
    loaded = release.comparison.load_package(package.resolve(), args.revision, args.repo.resolve())
    archives = [release.audit.archive_members(data, canonical=True)
                for name, data in loaded['payloads'].items() if name.endswith('.a')]
    summary = {'schemaVersion': 1, 'status': 'passed', 'scope': 'package bytes and successful package job only',
               'publication': 'pending at capture', 'releaseAuditComplete': False,
               'source': args.revision, 'workflowRun': args.run_id,
               'artifact': {'id': expected['id'], **release.record(outer)},
               'innerZip': release.record(files['ack-wasm.zip']), 'package': loaded['details'],
               'canonicalArchives': len(archives), 'canonicalArchiveMembers': sum(map(len, archives)),
               'packageJob': {'id': job['id'], 'passedActualSteps': len(job['steps'])},
               'verifier': release.record(Path(__file__).read_bytes()),
               'limits': ['No public release/tag/asset identity is claimed.',
                          'No new compilation or execution was performed by this byte audit.',
                          'No physical-hardware, mobile/webview, cross-host or ZIP-reproducibility claim.']}
    args.output.write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
