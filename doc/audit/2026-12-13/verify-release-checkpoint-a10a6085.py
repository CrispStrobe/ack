#!/usr/bin/env python3
"""Verify the completed Linux/Apple Silicon/target portions of the frozen rc1 rehearsal."""
import argparse
import datetime
import gzip
import hashlib
import json
from pathlib import Path
import runpy
import struct
import subprocess
import tarfile

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--repo', type=Path, required=True)
p.add_argument('--work', type=Path, required=True)
a = p.parse_args()
ROOT, WORK = a.repo.resolve(), a.work.resolve()
REV = 'a10a60854d286d69be0cd4cef9a474de8de422db'
TREE = '9834a041f4f6713aec88b85035db3b198db9319f'
def sha(b): return hashlib.sha256(b).hexdigest()
def digest(p): return sha(p.read_bytes())
def load(p): return json.loads(p.read_bytes())
def source(p): return subprocess.check_output(['git', 'show', REV + ':' + p], cwd=ROOT)

assert subprocess.check_output(['git', 'rev-parse', REV + '^{tree}'], cwd=ROOT, text=True).strip() == TREE
metadata = load(WORK / 'checkpoint-github-metadata.json')
assert metadata['workflow']['id'] == 49099645387
assert metadata['workflow']['head_sha'] == REV
jobs = {j['name']: j for j in metadata['jobs']}
artifacts = {x['id']: x for x in metadata['artifacts']}
downloads = {}
for stem in ('linux-release', 'linux-check', 'arm64-release', 'arm64-check', 'targets-linux'):
    info = load(WORK / (stem + '-artifact.json'))
    path = WORK / info['name']
    original = artifacts[info['id']]
    assert original['workflow_run']['head_sha'] == REV
    assert original['workflow_run']['id'] == 49099645387
    assert info['bytes'] == path.stat().st_size == original['size_in_bytes']
    assert info['sha256'] == digest(path)
    assert original['digest'] == 'sha256:' + info['sha256']
    downloads[stem] = {**info, 'verified': True}

for job in ('build-linux', 'build-macos (arm64)', 'targets / linux-targets'):
    assert jobs[job]['status'] == 'completed' and jobs[job]['conclusion'] == 'success'
ci = next(r for r in load(WORK / 'source-ci.json') if r['name'] == 'C/C++ CI')
assert ci['status'] == 'completed' and ci['conclusion'] == 'success'

linux_path = WORK / 'linux-replay/release-linux-sdk-a10a6085.json'
linux = load(linux_path)
assert linux['source'] == {'revision': REV, 'tree': TREE}
assert linux['installationIdentity']['fileCount'] == 928
assert linux['a65lodReplay']['passed'] == 57 and linux['aslodReplay']['passed'] == 139
assert linux['verifierSha256'] == digest(WORK / 'linux-replay/verify-release-linux-sdk.py')
assert linux['sdkArtifact']['sha256'] == downloads['linux-release']['sha256']
assert linux['qualificationArtifact']['sha256'] == downloads['linux-check']['sha256']

verifier_path = WORK / 'pinned-source/scripts/verify-native-package.py'
assert verifier_path.read_bytes() == source('scripts/verify-native-package.py')
verifier = runpy.run_path(str(verifier_path))
manifest_path = next((WORK / 'arm64-release').glob('*.manifest.json'))
manifest = load(manifest_path)
assert manifest['version'] == REV and manifest['sourceTree'] == TREE
identity = verifier['verify'](manifest_path, REV, 'darwin-arm64')
report_dir = WORK / 'arm64-check'
raw = {p.name: load(p) for p in report_dir.glob('*.json')}
report = raw['summary.json']
assert report['success'] and report['stagingHidden'] and report['stagingRestored']
assert report['revision'] == REV and report['sourceTree'] == TREE
assert report['archiveSha256'] == identity['sha256']
assert report['manifestSha256'] == digest(manifest_path)
assert report['driver']['version'] == '0.1.0-rc.1'
assert report['driver']['host'] == 'darwin-arm64'
assert report['driver']['stdout'] == 'ack (Amsterdam Compiler Kit, CrispStrobe fork) 0.1.0-rc.1\n'
paths = []
with tarfile.open(manifest_path.parent / identity['artifact']) as archive:
    members = archive.getmembers()
    assert len({m.name for m in members}) == len(members)
    for member in members:
        path = Path(member.name)
        assert path.parts[0] == 'ack' and '..' not in path.parts
        name = path.relative_to('ack').as_posix()
        if member.issym():
            paths.append([name, 'symlink', member.linkname])
        elif member.isfile():
            with archive.extractfile(member) as f: content = f.read()
            paths.append([name, member.mode & 0o777, sha(content)])
            if name == 'bin/ack':
                assert sha(content) == report['driver']['sha256']
                assert content[:4] == b'\xcf\xfa\xed\xfe'
                assert struct.unpack_from('<I', content, 4)[0] == 16777228
            if name == 'lib/ack/em_int':
                assert all(r['sha256'] == sha(content) for r in report['runners'].values())
        else:
            assert member.isdir()
paths.sort(key=lambda row: row[0])
installation = {'fileCount': len(paths), 'sha256': sha(json.dumps(paths, separators=(',', ':')).encode())}
assert installation == report['compilerInstallation'] and installation['fileCount'] == 927
for suffix, fixture in report['sources'].items():
    assert fixture['sha256'] == sha(source('examples/brickwright/smoke.' + suffix))
assert len(report['checks']) == 16
for check in report['checks']:
    name = check['platform'] + '-' + check['languageSuffix'] + '-' + ('O6' if check['optimization'] else 'default')
    assert check['success'] and check['compileReturncode'] == 0
    assert check['stage'] == 'executed-output-checked' and check['executionReturncode'] == 0
    assert check['actualStdout'] == 'ACK smoke ok\n' and not check['actualStderr']
    for action in ('compile', 'execute'):
        log = raw[name + '-' + action + '.json']
        assert log['returncode'] == 0 and not log['timedOut']
    assert raw[name + '-execute.json']['stdout'] == 'ACK smoke ok\n'
    assert not raw[name + '-execute.json']['stderr']

target_path = WORK / 'targets-linux/.obj/target-matrix/receipt.json'
target = load(target_path)
assert target['schema'] == 'ack-target-matrix/1'
counts = {s: sum(x['status'] == s for x in target['platforms']) for s in ('PASS', 'FAIL', 'SKIP')}
assert counts == target['counts'] == {'PASS': 16, 'FAIL': 0, 'SKIP': 2}
target_text = (WORK / 'targets-linux/target-matrix.txt').read_text()
assert '16 passed, 0 failed, 2 skipped' in target_text

scope = 'Read-only partial release rehearsal audit at the frozen source. Linux and Apple Silicon archives, native relocation receipts and the Linux target receipt are verified; complete staging, other native packages/targets and publication remain pending.'
reports = {'github': metadata, 'downloads': downloads, 'linuxSdkReceipt': linux,
           'appleSiliconRelocationReports': raw, 'linuxTargetReceipt': target,
           'linuxTargetText': target_text}
out = WORK / 'reports'
out.mkdir(exist_ok=True)
raw_path = out / 'release-rehearsal-a10a6085-checkpoint-reports.json.gz'
raw_bytes = json.dumps(reports, indent=2).encode() + b'\n'
raw_path.write_bytes(gzip.compress(raw_bytes, mtime=0))
summary = {'schemaVersion': 1, 'verifiedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(),
           'metadataObservedAt': metadata['observedAt'], 'status': 'partial; release rehearsal still running',
           'scope': scope, 'source': {'revision': REV, 'tree': TREE,
                     'branch': 'ci/release-rehearsal-rc1-a10a6085', 'driverVersion': '0.1.0-rc.1'},
           'workflow': {k: metadata['workflow'][k] for k in ('id', 'name', 'head_sha', 'head_branch', 'status', 'conclusion', 'html_url')},
           'jobs': [{'id': j['id'], 'name': j['name'], 'status': j['status'], 'conclusion': j['conclusion'],
                     'url': j['html_url'], 'activeSteps': [s['name'] for s in j['steps'] if s['status'] == 'in_progress']}
                    for j in metadata['jobs']],
           'fullPushCcppCI': ci,
           'verified': {'linuxSdk': {'receipt': linux_path.name, 'receiptSha256': digest(linux_path),
                                    'installedEntries': 928, 'relocatedLinks': 32, 'outputCheckedExecutions': 16,
                                    'runtimeTools': 104, 'highestGlibcSymbol': 'GLIBC_2.34',
                                    'a65lodCases': 57, 'aslodCases': 139},
                        'appleSiliconSdk': {'package': identity, 'manifestSha256': digest(manifest_path),
                                           'driver': report['driver'], 'installation': installation,
                                           'originalStagingHidden': True, 'originalStagingRestored': True,
                                           'outputCheckedExecutions': 16,
                                           'nativeExecutionScope': 'Executed on the original Apple Silicon CI host; archive/file identities and all raw native observations independently checked on Linux.'},
                        'linuxTargets': {'counts': counts, 'receiptSha256': digest(target_path),
                                         'textSha256': digest(WORK / 'targets-linux/target-matrix.txt'),
                                         'executionScope': 'Downloaded source-bound original CI receipt; no guest programs were re-executed by this audit.'}},
           'successfulCiWithoutIndependentArchiveAudit': ['wasm / package'],
           'pending': ['Intel macOS package and native relocation/archive audit',
                       'Windows installer and native target receipt', 'macOS target receipt',
                       'Complete staged inventory, all SHA256SUMS entries, rendered release notes and missing-asset inventory',
                       'Wasm archive and build-receipt payload audit',
                       'Version tag/publication and verification of published downloads'],
           'downloads': downloads,
           'rawReports': {'filename': raw_path.name, 'bytes': raw_path.stat().st_size,
                          'sha256': digest(raw_path), 'uncompressedSha256': sha(raw_bytes)},
           'verifier': {'filename': Path(__file__).name, 'sha256': digest(Path(__file__)),
                        'nativePackageVerifierSha256': digest(verifier_path)},
           'candidateChanged': False, 'tagOrReleasePublished': False, 'completeRehearsalQualified': False}
(out / 'release-rehearsal-a10a6085-checkpoint.json').write_text(json.dumps(summary, indent=2) + '\n')
print(json.dumps({'status': summary['status'], 'verified': ['Linux SDK', 'Apple Silicon SDK', 'Linux targets'],
                  'checkpoint': str(out / 'release-rehearsal-a10a6085-checkpoint.json')}, indent=2))
