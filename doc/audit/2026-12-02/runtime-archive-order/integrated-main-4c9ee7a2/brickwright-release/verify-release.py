#!/usr/bin/env python3
"""Audit the four-file Brickwright release artifact and its public identity.

Run metadata and expected revision are supplied independently of the package.
All downloads/extracted bytes belong in scratch; the output records retained
bytes, successful CI steps, and public API identity as distinct evidence.
"""
import argparse
import importlib.util
import io
import json
from pathlib import Path
import re
import stat
import sys
import zipfile

HELPERS = next(p for p in Path(__file__).resolve().parents if (p / 'compare-packages.py').exists())
sys.path.insert(0, str(HELPERS))
import verify_artifact as audit
spec = importlib.util.spec_from_file_location('compare_packages', HELPERS / 'compare-packages.py')
comparison = importlib.util.module_from_spec(spec)
spec.loader.exec_module(comparison)
require = audit.check
record = audit.record
read_json = comparison.read_json
EXPECTED = {'ack-wasm.zip', 'manifest.json', 'build-receipt.json', 'SHA256SUMS'}
CHECKSUMMED = EXPECTED - {'SHA256SUMS'}
REPOSITORY = 'CrispStrobe/ack'
REPOSITORY_URL = 'https://github.com/' + REPOSITORY
WORKFLOW = '.github/workflows/brickwright-wasm-release.yml'
SOURCE_EXCLUDES = ['.obj', '.ninja_log', 'compile_commands.json', 'bdos.img']


def load_metadata(root):
    return {name: read_json((root / (name + '.json')).read_bytes()) for name in (
        'artifact-list', 'workflow-run', 'workflow-jobs', 'release-metadata', 'tag-ref')}


def validate_metadata(metadata, revision, allow_control=False):
    require(re.fullmatch(r'[0-9a-f]{40}', revision) is not None, 'expected source revision')
    run = metadata['workflow-run']
    fixture = metadata.get('controlFixture') is True
    require(not fixture or allow_control, 'synthetic fixture forbidden in real artifact audit')
    require(not allow_control or fixture, 'control mode requires explicit synthetic fixture metadata')
    require(type(run['id']) is int and (run['id'] == 0 if fixture else run['id'] > 0), 'workflow run ID')
    require(run['head_sha'] == revision, 'workflow expected source revision')
    require(run['repository']['full_name'] == REPOSITORY, 'workflow repository')
    require(run['path'] == WORKFLOW and run['head_branch'] == 'main', 'workflow path and branch')
    require(run['event'] in ('push', 'workflow_dispatch'), 'workflow event')
    require(run['status'] == 'completed' and run['conclusion'] == 'success', 'workflow completion')
    artifacts = metadata['artifact-list']['artifacts']
    require(metadata['artifact-list']['total_count'] == len(artifacts) == 1, 'release artifact list completeness')
    artifact = artifacts[0]
    require(artifact['name'] == 'brickwright-ack-wasm' and artifact['expired'] is False, 'artifact name/expiry')
    require(type(artifact['id']) is int and (artifact['id'] == 0 if fixture else artifact['id'] > 0), 'artifact ID')
    require(artifact['workflow_run']['id'] == run['id'] and artifact['workflow_run']['head_sha'] == revision,
            'artifact workflow source identity')
    require(type(artifact['size_in_bytes']) is int and artifact['size_in_bytes'] > 0, 'artifact byte count')
    require(re.fullmatch(r'sha256:[0-9a-f]{64}', artifact['digest']) is not None, 'artifact API digest')
    jobs = metadata['workflow-jobs']['jobs']
    require(metadata['workflow-jobs']['total_count'] == len(jobs) == 2, 'release jobs completeness')
    require({j['name'] for j in jobs} == {'package', 'publish'}, 'release job names')
    job_summaries = []
    for job in jobs:
        require(job['run_id'] == run['id'] and job['head_sha'] == revision, 'job run/source identity')
        require(job['status'] == 'completed' and job['conclusion'] == 'success', 'release job completion')
        steps = job['steps']
        require(steps and all(s['status'] == 'completed' and s['conclusion'] == 'success' for s in steps),
                'all actual release steps passed')
        if job['name'] == 'package':
            require(any(s['name'] == 'Build and verify the archive' for s in steps), 'package smoke step')
        if job['name'] == 'publish':
            require(any(s['name'] == 'Publish the source-addressed release' for s in steps), 'publication step')
        job_summaries.append({'name': job['name'], 'id': job['id'], 'passedActualSteps': len(steps)})
    return artifact, {'id': run['id'], 'event': run['event'], 'headSha': revision,
                      'path': run['path'], 'jobs': job_summaries, 'controlFixture': fixture}


def flat_zip(data, label):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        require(names and len(names) == len(set(names)), label + ': unique members')
        for info in archive.infolist():
            name = info.filename
            require(name not in ('', '.', '..') and '/' not in name and '\\' not in name
                    and '\x00' not in name and ':' not in name, label + ': flat safe names')
            mode = info.external_attr >> 16
            require(not info.is_dir() and not info.flag_bits & 1 and
                    stat.S_IFMT(mode) in (0, stat.S_IFREG), label + ': unencrypted regular files')
        require(archive.testzip() is None, label + ': CRCs')
        return {name: archive.read(name) for name in names}


def check_checksums(files):
    lines = files['SHA256SUMS'].decode('ascii').splitlines()
    require(len(lines) == 3, 'exactly three checksum records')
    declared = {}
    for line in lines:
        match = re.fullmatch(r'([0-9a-f]{64})  ([^/\\\s]+)', line)
        require(match is not None, 'strict checksum syntax')
        digest, name = match.groups()
        require(name in CHECKSUMMED and name not in declared, 'unique expected checksum names')
        require(audit.sha(files[name]) == digest, 'checksum mismatch: ' + name)
        declared[name] = digest
    require(set(declared) == CHECKSUMMED, 'complete checksum membership')


def verify_public(metadata, revision, files):
    release, tag = metadata['release-metadata'], metadata['tag-ref']
    expected_tag = 'brickwright-wasm-' + revision
    require(release['tag_name'] == expected_tag and release['target_commitish'] == revision,
            'public release source')
    require(release['draft'] is False and release['prerelease'] is True, 'public release state')
    require(tag['ref'] == 'refs/tags/' + expected_tag, 'public tag ref')
    # Both audited releases use lightweight tags. Refuse an uninspected annotation.
    require(tag['object']['type'] == 'commit' and tag['object']['sha'] == revision, 'public tag target')
    assets = release['assets']
    require(len(assets) == 4 and len({a['id'] for a in assets}) == 4
            and {a['name'] for a in assets} == EXPECTED, 'public asset uniqueness/membership')
    records = []
    for asset in assets:
        name, data = asset['name'], files[asset['name']]
        actual = record(data)
        require(asset['state'] == 'uploaded', 'public asset uploaded state')
        require(asset['browser_download_url'] == REPOSITORY_URL + '/releases/download/' + expected_tag + '/' + name,
                'public asset canonical URL')
        require(asset['size'] == actual['bytes'] and asset['digest'] == 'sha256:' + actual['sha256'],
                'public asset API bytes/digest: ' + name)
        records.append({'name': name, 'assetId': asset['id'], 'url': asset['browser_download_url'], **actual})
    return {'releaseId': release['id'], 'tag': expected_tag, 'tagTarget': revision, 'assets': records,
            'method': 'GitHub public API digests and sizes compared to downloaded workflow artifact bytes',
            'separatePublicDownload': False}


def audit_release(artifact_path, metadata, revision, repo, scratch, allow_control=False):
    expected, workflow = validate_metadata(metadata, revision, allow_control)
    outer = artifact_path.read_bytes()
    audit.verify(outer, {'bytes': expected['size_in_bytes'], 'sha256': expected['digest'][7:]}, 'outer artifact')
    files = flat_zip(outer, 'outer ZIP')
    require(set(files) == EXPECTED, 'outer ZIP exact four-file membership')
    check_checksums(files)
    manifest = read_json(files['manifest.json'])
    receipt = read_json(files['build-receipt.json'])
    require(receipt['schemaVersion'] == 1, 'build receipt schema')
    require(receipt['source'] == manifest['source'], 'receipt/manifest source equality')
    require(manifest['source']['revision'] == revision and manifest['source']['dirty'] is False
            and manifest['source']['changedPaths'] == [], 'manifest expected clean source')
    require(manifest['source']['repository'] == REPOSITORY_URL, 'manifest repository')
    require(manifest['sourceExcludedPaths'] == SOURCE_EXCLUDES, 'declared source inventory exclusions')
    require(receipt['manifestSha256'] == audit.sha(files['manifest.json']), 'receipt manifest digest')
    audit.verify(files['ack-wasm.zip'], receipt['archive'], 'receipt inner ZIP')
    inner = flat_zip(files['ack-wasm.zip'], 'inner ZIP')
    require(inner['manifest.json'] == files['manifest.json'], 'inner/external manifest equality')
    declared = comparison.indexed(manifest['files'], 'manifest package files')
    require(set(inner) == set(declared) | {'manifest.json'}, 'inner ZIP manifest membership')
    scratch.mkdir(parents=True, exist_ok=True)
    package = scratch / 'package'
    require(not package.exists(), 'package extraction destination already exists')
    package.mkdir()
    for name, data in inner.items():
        (package / name).write_bytes(data)
    loaded = comparison.load_package(package, revision, repo)
    archives = []
    for path, data in sorted(loaded['payloads'].items()):
        if path.endswith('.a'):
            members = audit.archive_members(data, canonical=True)
            archives.append({'path': path, **record(data), 'members': [
                {'nameHex': name.hex(), **record(payload)} for name, payload in members]})
    public = verify_public(metadata, revision, files)
    summary = {
        'schemaVersion': 1, 'status': 'passed', 'controlFixture': workflow['controlFixture'],
        'source': revision, 'artifact': {'id': expected['id'], 'name': expected['name'], **record(outer)},
        'workflow': workflow, 'package': loaded['details'],
        'innerZip': record(files['ack-wasm.zip']), 'wrapperFiles': {p: record(d) for p, d in files.items()},
        'wasmModules': sum(p.endswith('.wasm') for p in loaded['files']),
        'archiveCount': len(archives), 'archiveMembers': sum(len(a['members']) for a in archives),
        'publicIdentity': public,
        'checks': ['independent artifact/run/source identity', 'outer and inner ZIP CRCs and safe unique membership',
                   'strict complete SHA256SUMS', 'receipt source/archive/manifest identity',
                   'all declared package assets and decoded filesystem payloads',
                   'complete pinned Git source inventory', 'canonical ACK archive metadata, bounds and padding',
                   'actual package/publish steps succeeded', 'public API asset digests/sizes and tag target'],
        'helpers': {str(p.relative_to(repo)): record(p.read_bytes()) for p in (
            Path(__file__).resolve(), HELPERS / 'compare-packages.py', HELPERS / 'verify_artifact.py')},
        'limits': ['No new compilation or execution was performed by this retained-byte audit.',
                   'Release smoke execution is established by CI job/step metadata, not reconstructed from the four-file artifact.',
                   'No broad matrix or EM-regeneration receipts are present in this smaller artifact.',
                   'Public release bytes were not downloaded a second time; public API identity was checked.',
                   'No physical-hardware, mobile/webview, cross-host or ZIP-reproducibility claim.']}
    for name in ('manifest.json', 'build-receipt.json', 'SHA256SUMS'):
        (scratch / name).write_bytes(files[name])
    return summary, archives


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--artifact', required=True, type=Path)
    parser.add_argument('--metadata', required=True, type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--scratch', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    summary, archives = audit_release(args.artifact, load_metadata(args.metadata), args.revision,
                                      args.repo.resolve(), args.scratch.resolve())
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / 'release-audit.json').write_text(json.dumps(summary, indent=2) + '\n')
    (args.output / 'archive-members.json').write_text(json.dumps(archives, indent=2) + '\n')
    print(json.dumps({k: summary[k] for k in ('status', 'source', 'artifact', 'archiveCount', 'archiveMembers')}, indent=2))


if __name__ == '__main__':
    main()
