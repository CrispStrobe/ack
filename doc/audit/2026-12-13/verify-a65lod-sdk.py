#!/usr/bin/env python3
"""Verify and exercise the installed a65lod from PR #350's Linux SDK."""
import argparse
import datetime
import gzip
import hashlib
import json
from pathlib import Path
import platform
import re
import runpy
import subprocess
import sys
import tarfile
from unittest.mock import patch
import zipfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', required=True, type=Path, help='ACK checkout containing the immutable Git source revision')
parser.add_argument('--work', required=True, type=Path, help='Directory containing artifact.zip and github-metadata.json')
parser.add_argument('--revision', required=True, help='Expected full source commit SHA')
parser.add_argument('--run-id', required=True, type=int, help='Expected producing GitHub Actions run ID')
parser.add_argument('--output', required=True, type=Path, help='Destination receipt; raw reports use the same basename')
parser.add_argument('--expected-cases', type=int, default=57)
parser.add_argument('--expected-valid', type=int, default=18)
parser.add_argument('--expected-refusals', type=int, default=39)
args = parser.parse_args()
REPO = args.repo.resolve()
WORK = args.work.resolve()
REV = args.revision
OUTPUT = args.output.resolve()
if re.fullmatch('[0-9a-f]{40}', REV) is None:
    parser.error('--revision must be a full Git commit SHA')
if args.expected_valid + args.expected_refusals != args.expected_cases:
    parser.error('expected valid and refusal counts must sum to expected cases')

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
    assert artifact['workflow_run']['id'] == args.run_id
    job = next(j for j in metadata['jobs'] if j['name'] == 'build-linux')
    # Package upload can precede completion of unrelated CI steps. Preserve the
    # observed workflow state without treating an installed-tool pass as a full gate.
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
    manifest_paths = list(packages.rglob('*.manifest.json'))
    assert len(manifest_paths) == 1
    manifest_path = manifest_paths[0]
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
    assert len(results) == args.expected_cases and len(calls) == args.expected_cases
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
    assert (positive, negative) == (args.expected_valid, args.expected_refusals)
    assert digest(tool) == tool_hash and digest(harness_path) == source_hashes['scripts/test-host-images.py']
    default_hex = next(c for c in calls if c['case'] == 'default-hex')
    assert bytes.fromhex(default_hex['smallOutputHex']) == b':01800000EA95\n:00000001FF\n'
    raw = json.dumps({'github': metadata, 'manifest': manifest, 'calls': calls}, indent=2).encode() + b'\n'
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    raw_path = OUTPUT.with_name(OUTPUT.stem + '-reports.json.gz')
    raw_path.write_bytes(gzip.compress(raw, mtime=0))
    report = {'schemaVersion': 1, 'verifiedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'status': 'passed',
              'scope': f'All {args.expected_cases} source-pinned a65lod cases replayed against the actual installed Linux SDK converter. No compiler or converter was rebuilt locally.',
              'source': {'revision': REV, 'tree': tree, 'files': source_hashes},
              'workflow': metadata['workflow'],
              'fullPushGateSnapshot': {'jobId': job['id'], 'status': job['status'], 'conclusion': job['conclusion'],
                                       'passedSteps': sum(s['conclusion'] == 'success' for s in job.get('steps', [])),
                                       'scope': 'Observed when the SDK artifact was fetched; full CI acceptance is separate from this installed-tool replay.'},
              'download': {'artifactId': artifact['id'], 'name': artifact['name'],
                           'bytes': zip_path.stat().st_size, 'sha256': digest(zip_path), 'verified': True},
              'package': {**identity, 'manifestSha256': digest(manifest_path), 'embeddedSourceMatchesManifest': True},
              'installedConverter': {'path': 'bin/a65lod', 'sha256': tool_hash,
                                     'matchesManifestRuntimeInventory': True},
              'replay': {'host': platform.platform(), 'harnessEntry': 'exercise6500', 'passed': args.expected_cases,
                         'validImages': positive, 'rejectionsPreservingExistingOutput': negative,
                         'defaultBaseHex': bytes.fromhex(default_hex['smallOutputHex']).decode(),
                         'cases': results},
              'retainedReports': {'filename': raw_path.name, 'bytes': raw_path.stat().st_size,
                                  'sha256': digest(raw_path), 'uncompressedSha256': sha(raw)},
              'replayVerifierSha256': digest(Path(__file__)),
              'invocation': [sys.executable, str(Path(__file__).resolve()), '--repo', str(REPO), '--work', str(WORK),
                             '--revision', REV, '--run-id', str(args.run_id), '--output', str(OUTPUT),
                             '--expected-cases', str(args.expected_cases), '--expected-valid', str(args.expected_valid),
                             '--expected-refusals', str(args.expected_refusals)],
              'limits': ['This is the actual Linux SDK from the named PR head, not a versioned SDK release.',
                         'Other compiler hosts and the unchanged image writers retain their separate five-host gate.',
                         'This replay does not assert that the full push workflow finished; its fetched job state is preserved separately.',
                         'A later integrated revision requires its own package and release qualification.']}
    output = OUTPUT
    output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'status': 'passed', 'checks': args.expected_cases, 'validImages': positive,
                      'rejectionsPreservingExistingOutput': negative, 'sourceTree': tree,
                      'packageSha256': identity['sha256'], 'toolSha256': tool_hash,
                      'report': str(output), 'rawReports': str(raw_path)}, indent=2))

if __name__ == '__main__':
    main()
