#!/usr/bin/env python3
"""Verify and exercise the installed a65lod from PR #350's Linux SDK."""
import datetime
import gzip
import hashlib
import json
from pathlib import Path
import platform
import re
import runpy
import subprocess
import tarfile
from unittest.mock import patch
import zipfile

REPO = Path('/workspace/scratch/f3ea8d2247f0/ack')
WORK = Path(__file__).resolve().parent
REV = 'f9dd14aefc30d648dfbe2afb8724a32e5199aec6'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def digest(path):
    return sha(path.read_bytes())

def source(path):
    return subprocess.check_output(['git', 'show', REV + ':' + path], cwd=REPO)

def main():
    metadata = json.loads((WORK / 'github-metadata.json').read_bytes())
    artifact = metadata['artifact']
    assert artifact['workflow_run']['head_sha'] == REV
    assert artifact['workflow_run']['id'] == 49085700810
    job = next(j for j in metadata['jobs'] if j['name'] == 'build-linux')
    assert job['status'] == 'completed' and job['conclusion'] == 'success'
    assert len(job['steps']) == 119 and all(s['conclusion'] == 'success' for s in job['steps'])
    zip_path = WORK / 'artifact.zip'
    assert zip_path.stat().st_size == artifact['size_in_bytes']
    assert 'sha256:' + digest(zip_path) == artifact['digest']
    packages = WORK / 'packages'
    packages.mkdir(exist_ok=True)
    with zipfile.ZipFile(zip_path) as archive:
        assert len(set(archive.namelist())) == len(archive.namelist())
        assert all(not Path(n).is_absolute() and '..' not in Path(n).parts for n in archive.namelist())
        archive.extractall(packages)
    pinned = WORK / 'pinned-source'
    inputs = ['scripts/verify-native-package.py', 'scripts/test-host-images.py',
              'util/amisc/a65lod.c', 'util/ack/version.h']
    source_hashes = {}
    for name in inputs:
        path = pinned / name
        path.parent.mkdir(parents=True, exist_ok=True)
        data = source(name)
        path.write_bytes(data)
        source_hashes[name] = sha(data)
    verifier = runpy.run_path(str(pinned / 'scripts/verify-native-package.py'))
    manifest_path = next(packages.rglob('*.manifest.json'))
    manifest = json.loads(manifest_path.read_bytes())
    tree = subprocess.check_output(['git', 'rev-parse', REV + '^{tree}'], cwd=REPO, text=True).strip()
    assert manifest['sourceTree'] == tree and manifest['version'] == REV
    identity = verifier['verify'](manifest_path, REV, 'linux-x86_64')
    sdk_parent = WORK / 'sdk'
    sdk_parent.mkdir(exist_ok=True)
    with tarfile.open(manifest_path.parent / identity['artifact']) as archive:
        archive.extractall(sdk_parent, filter='data')
    sdk = sdk_parent / 'ack'
    tool = sdk / 'bin/a65lod'
    tool_hash = digest(tool)
    assert tool_hash == manifest['linuxRuntime']['sha256']['bin/a65lod']
    assert json.loads((sdk / 'SOURCE.json').read_bytes()) == {k:v for k,v in manifest.items() if k != 'artifact'}
    harness_path = pinned / 'scripts/test-host-images.py'
    harness = runpy.run_path(str(harness_path))
    cases = WORK / 'cases'
    cases.mkdir(exist_ok=True)
    calls = []
    original_run = subprocess.run

    def captured_run(command, **kwargs):
        assert command[0] == str(tool)
        cwd = Path(kwargs['cwd'])
        fixture = (cwd / '6500.out').read_bytes()
        before = (cwd / 'image6500').read_bytes()
        result = original_run(command, **kwargs)
        output = (cwd / 'image6500').read_bytes()
        calls.append({'arguments': command[1:], 'fixtureSha256': sha(fixture),
                      'returncode': result.returncode, 'stdout': result.stdout,
                      'stderr': result.stderr, 'outputSha256': sha(output),
                      'outputBytes': len(output), 'destinationPreserved': output == before,
                      'smallOutputHex': output.hex() if len(output) <= 256 else None})
        return result

    with patch('subprocess.run', captured_run):
        results = harness['exercise6500'](cases, [str(tool)])
    assert len(results) == 45 and len(calls) == 45
    positive = negative = 0
    for (name, expected), call in zip(results.items(), calls):
        call['case'] = name
        call['expected'] = expected
        if re.fullmatch('[0-9a-f]{64}', expected):
            positive += 1
            assert call['returncode'] == 0 and call['outputSha256'] == expected
        else:
            negative += 1
            assert call['returncode'] == 1 and call['destinationPreserved']
    assert (positive, negative) == (16, 29)
    assert digest(tool) == tool_hash and digest(harness_path) == source_hashes['scripts/test-host-images.py']
    default_hex = next(c for c in calls if c['case'] == 'default-hex')
    assert bytes.fromhex(default_hex['smallOutputHex']) == b':01800000EA95\n:00000001FF\n'
    raw = json.dumps({'github': metadata, 'manifest': manifest, 'calls': calls}, indent=2).encode() + b'\n'
    raw_path = WORK.parent / 'a65lod-installed-sdk-f9dd14ae-reports.json.gz'
    raw_path.write_bytes(gzip.compress(raw, mtime=0))
    report = {'schemaVersion': 1, 'verifiedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'status': 'passed',
              'scope': 'All 45 source-pinned a65lod cases replayed against the actual installed Linux SDK converter. No compiler or converter was rebuilt locally.',
              'source': {'revision': REV, 'tree': tree, 'files': source_hashes},
              'workflow': metadata['workflow'],
              'fullPushGate': {'jobId': job['id'], 'conclusion': 'success', 'passedSteps': 119},
              'download': {'artifactId': artifact['id'], 'name': artifact['name'],
                           'bytes': zip_path.stat().st_size, 'sha256': digest(zip_path), 'verified': True},
              'package': {**identity, 'manifestSha256': digest(manifest_path), 'embeddedSourceMatchesManifest': True},
              'installedConverter': {'path': 'bin/a65lod', 'sha256': tool_hash,
                                     'matchesManifestRuntimeInventory': True},
              'replay': {'host': platform.platform(), 'harnessEntry': 'exercise6500', 'passed': 45,
                         'validImages': positive, 'rejectionsPreservingExistingOutput': negative,
                         'defaultBaseHex': bytes.fromhex(default_hex['smallOutputHex']).decode(),
                         'cases': results},
              'retainedReports': {'filename': raw_path.name, 'bytes': raw_path.stat().st_size,
                                  'sha256': digest(raw_path), 'uncompressedSha256': sha(raw)},
              'replayVerifierSha256': digest(Path(__file__)),
              'limits': ['This is the actual Linux SDK from the named PR head, not a versioned SDK release.',
                         'Other compiler hosts and the unchanged image writers retain their separate five-host gate.',
                         'A later integrated revision requires its own package and release qualification.']}
    output = WORK.parent / 'a65lod-installed-sdk-f9dd14ae.json'
    output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'status': 'passed', 'checks': 45, 'validImages': positive,
                      'rejectionsPreservingExistingOutput': negative, 'sourceTree': tree,
                      'packageSha256': identity['sha256'], 'toolSha256': tool_hash,
                      'report': str(output), 'rawReports': str(raw_path)}, indent=2))

if __name__ == '__main__':
    main()
