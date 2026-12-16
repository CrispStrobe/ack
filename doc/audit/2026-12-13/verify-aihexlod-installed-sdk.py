#!/usr/bin/env python3
"""Verify the actual SDK and aihexlod receipts of the immutable reviewed PR head."""
import argparse
import datetime
import gzip
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tarfile
import zipfile

REV = '0e54f40b04339e9912e977a8333eb3fac1834bc8'
TREE = '70e807052229324a9f0f7911d0b0668f367e693f'
RUN = 49119055402
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', required=True, type=Path)
parser.add_argument('--work', required=True, type=Path)
parser.add_argument('--preflight', required=True, type=Path)
a = parser.parse_args()
ROOT, WORK = a.repo.resolve(), a.work.resolve()

def sha(data): return hashlib.sha256(data).hexdigest()
def digest(path): return sha(path.read_bytes())
def load(path): return json.loads(path.read_bytes())
def source(path): return subprocess.check_output(['git', 'show', REV + ':' + path], cwd=ROOT)
def canonical_hash(value): return sha(json.dumps(value, sort_keys=True, separators=(',', ':')).encode())

def extract(stem, info):
    payload = WORK / (stem + '.zip')
    assert payload.stat().st_size == info['size_in_bytes']
    assert 'sha256:' + digest(payload) == info['digest']
    assert not info['expired'] and info['workflow_run']['id'] == RUN
    assert info['workflow_run']['head_sha'] == REV
    output = WORK / stem
    output.mkdir(exist_ok=True)
    with zipfile.ZipFile(payload) as archive:
        names = archive.namelist()
        assert len(set(names)) == len(names)
        assert all(not Path(n).is_absolute() and '..' not in Path(n).parts for n in names)
        assert archive.testzip() is None
        archive.extractall(output)
        for name in names:
            if not name.endswith('/'):
                assert archive.read(name) == (output / name).read_bytes()
    return output

metadata = load(WORK / 'github-metadata.json')
workflow = metadata['workflow']
assert workflow['id'] == RUN and workflow['head_sha'] == REV and workflow['event'] == 'push'
assert subprocess.check_output(['git', 'rev-parse', REV + '^{tree}'], cwd=ROOT, text=True).strip() == TREE
job = next(j for j in metadata['jobs'] if j['name'] == 'build-linux')
required = {'Check installed AVR flash conversion', 'Package the Linux compiler',
            'Verify the native Linux package identity offline', 'Qualify the extracted Linux package',
            'Upload package qualification diagnostics', 'Upload Linux compiler and source manifest'}
assert required <= {s['name'] for s in job['steps'] if s['conclusion'] == 'success'}
assert set(metadata['artifacts']) == {'sdk', 'package-check', 'aihexlod-ci'}
dirs = {stem: extract(stem, info) for stem, info in metadata['artifacts'].items()}
pinned = WORK / 'pinned-source'
source_paths = ['scripts/verify-native-package.py', 'scripts/linux_runtime.py',
                'scripts/test-aihexlod.py', 'util/amisc/aihexlod.c', 'h/out.h',
                'util/ack/version.h']
source_paths += ['examples/brickwright/smoke.' + x for x in ('c', 'p', 'mod', 'bas')]
source_hashes = {}
for name in source_paths:
    path = pinned / name
    path.parent.mkdir(parents=True, exist_ok=True)
    data = source(name)
    path.write_bytes(data)
    source_hashes[name] = sha(data)
manifest_path = dirs['sdk'] / ('ack-' + REV + '-linux-x86_64.manifest.json')
manifest = load(manifest_path)
assert manifest['sourceTree'] == TREE and manifest['version'] == REV
assert manifest['sourceCommitTime'] == subprocess.check_output(['git', 'show', '-s', '--format=%cI', REV], cwd=ROOT, text=True).strip()
verifier = runpy.run_path(str(pinned / 'scripts/verify-native-package.py'))
identity = verifier['verify'](manifest_path, REV, 'linux-x86_64')
archive_path = manifest_path.parent / identity['artifact']
summary_path = dirs['package-check'] / 'summary.json'
summary = load(summary_path)
assert summary['success'] and summary['stagingHidden'] and summary['stagingRestored']
assert summary['revision'] == REV and summary['sourceTree'] == TREE
assert summary['archiveSha256'] == identity['sha256']
assert summary['manifestSha256'] == digest(manifest_path)
installation = []
with tarfile.open(archive_path) as archive:
    members = archive.getmembers()
    assert len({m.name for m in members}) == len(members)
    for member in members:
        path = Path(member.name)
        assert path.parts[0] == 'ack' and '..' not in path.parts
        name = path.relative_to('ack').as_posix()
        if member.issym():
            installation.append([name, 'symlink', member.linkname])
        elif member.isfile():
            with archive.extractfile(member) as stream: data = stream.read()
            installation.append([name, member.mode & 0o777, sha(data)])
        else:
            assert member.isdir()
    sdk_parent = WORK / 'installed'
    sdk_parent.mkdir(exist_ok=True)
    archive.extractall(sdk_parent, filter='data')
installation.sort(key=lambda row: row[0])
installation_identity = {'fileCount': len(installation), 'sha256': sha(json.dumps(installation, separators=(',', ':')).encode())}
assert summary['compilerInstallation'] == installation_identity
assert installation_identity['fileCount'] == 928
sdk = sdk_parent / 'ack'
extracted = []
for path in sorted(sdk.rglob('*')):
    name = path.relative_to(sdk).as_posix()
    if path.is_symlink(): extracted.append([name, 'symlink', str(path.readlink())])
    elif path.is_file(): extracted.append([name, path.stat().st_mode & 0o777, digest(path)])
assert extracted == installation
assert load(sdk / 'SOURCE.json') == {k:v for k,v in manifest.items() if k != 'artifact'}
converter_hash = digest(sdk / 'bin/aihexlod')
assert converter_hash == manifest['linuxRuntime']['sha256']['bin/aihexlod']
assert summary['driver']['version'] == '0.1.0-rc.1'
assert summary['driver']['stdout'] == 'ack (Amsterdam Compiler Kit, CrispStrobe fork) 0.1.0-rc.1\n'
assert summary['driver']['sha256'] == digest(sdk / 'bin/ack')
logs = {p.name: load(p) for p in summary_path.parent.glob('*.json')}
for suffix, fixture in summary['sources'].items():
    assert fixture['sha256'] == source_hashes['examples/brickwright/smoke.' + suffix]
assert len(summary['checks']) == 32
executions = 0
for check in summary['checks']:
    name = check['platform'] + '-' + check['languageSuffix'] + '-' + ('O6' if check['optimization'] else 'default')
    compiled = logs[name + '-compile.json']
    assert check['success'] and check['compileReturncode'] == compiled['returncode'] == 0 and not compiled['timedOut']
    if check['stage'] == 'executed-output-checked':
        execution = logs[name + '-execute.json']
        assert check['executionReturncode'] == execution['returncode'] == 0
        assert check['actualStdout'] == execution['stdout'] == 'ACK smoke ok\n'
        assert not check['actualStderr'] and not execution['stderr'] and not execution['timedOut']
        executions += 1
    else:
        assert check['stage'] == 'linked' and check['platform'] in ('cpm', 'msdos86')
assert executions == 16
runtime = runpy.run_path(str(pinned / 'scripts/linux_runtime.py'))
inventory = runtime['inventory'](sdk)
assert inventory == manifest['linuxRuntime'] == summary['linuxRuntime']
runtime['check_release_baseline'](inventory)
assert len(inventory['tools']) == 104 and inventory['highestGlibcSymbol'] == 'GLIBC_2.34'
assert logs['linux-runtime.json']['returncode'] == 0 and not logs['linux-runtime.json']['stderr']
assert logs['linux-runtime.json']['stdout'] == 'Linux runtime check passed for 104 SDK tools\n'
version = subprocess.run([str(sdk / 'bin/ack'), '--version'], capture_output=True, text=True, timeout=30)
assert version.returncode == 0 and not version.stderr and version.stdout == summary['driver']['stdout']
output = WORK / 'aihexlod-installed-replay.json'
replay = subprocess.run([sys.executable, str(pinned / 'scripts/test-aihexlod.py'),
                         '--aihexlod', str(sdk / 'bin/aihexlod'), '--stdout-error-device', '/dev/full',
                         '--output', str(output)], capture_output=True, text=True, timeout=60)
assert replay.returncode == 0, replay.stderr
installed = load(output)
local = load(a.preflight)
hosted = load(dirs['aihexlod-ci'] / 'aihexlod-installed.json')
expected_source = {name: source_hashes[name] for name in ('scripts/test-aihexlod.py', 'util/amisc/aihexlod.c', 'h/out.h')}
for receipt in (installed, hosted, local):
    assert receipt['count'] == len(receipt['checks']) == 48
    assert receipt['source_unchanged'] and receipt['converter_unchanged']
    assert receipt['source_sha256'] == expected_source
assert installed['mode'] == hosted['mode'] == 'installed' and local['sanitized']
assert list(installed['converter_sha256'].values()) == list(hosted['converter_sha256'].values()) == [converter_hash]
assert installed['checks'] == hosted['checks'] == local['checks']
cases = installed['checks']
counts = {'passed': len(cases), 'validOutputs': sum(c['returncode'] == 0 for c in cases.values()),
          'refusalsPreservingOutput': sum(c.get('output_preserved', False) for c in cases.values()),
          'removedPartialOutput': sum(c.get('output_absent', False) for c in cases.values()),
          'stdoutWriteErrorDetected': cases['buffered-stdout-error']['returncode'] == 1}
assert counts == {'passed': 48, 'validOutputs': 34, 'refusalsPreservingOutput': 10, 'removedPartialOutput': 3, 'stdoutWriteErrorDetected': True}
gate = {'workflowStatus': workflow['status'], 'workflowConclusion': workflow['conclusion'],
        'jobId': job['id'], 'jobStatus': job['status'], 'jobConclusion': job['conclusion'],
        'totalSteps': len(job['steps']), 'successfulStepCount': sum(s['conclusion'] == 'success' for s in job['steps']),
        'steps': job['steps']}
if workflow['status'] == 'completed':
    assert workflow['conclusion'] == 'success', 'completed full push failed: ' + str(workflow['conclusion'])
if job['status'] == 'completed':
    assert job['conclusion'] == 'success', 'completed Linux job failed: ' + str(job['conclusion'])
full_success = workflow['status'] == job['status'] == 'completed' and workflow['conclusion'] == job['conclusion'] == 'success'
if full_success: assert all(s['status'] == 'completed' and s['conclusion'] == 'success' for s in job['steps'])
raw = {'github': metadata, 'manifest': manifest, 'relocation': logs,
       'installedAihexlod': installed, 'hostedAihexlod': hosted, 'localUbsan': local,
       'localVersionProcess': {'returncode': version.returncode, 'stdout': version.stdout, 'stderr': version.stderr},
       'localReplayProcess': {'returncode': replay.returncode, 'stdout': replay.stdout, 'stderr': replay.stderr}}
raw_bytes = json.dumps(raw, indent=2).encode() + b'\n'
raw_path = WORK / 'aihexlod-installed-sdk-reports.json.gz'
raw_path.write_bytes(gzip.compress(raw_bytes, mtime=0))
audit = {'schemaVersion': 1, 'verifiedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(),
         'status': 'passed' if full_success else 'artifact-checks-passed; full-push-gate-pending',
         'source': {'revision': REV, 'tree': TREE, 'sourceSha256': source_hashes},
         'workflow': {k: workflow[k] for k in ('id', 'name', 'head_sha', 'head_branch', 'status', 'conclusion', 'event', 'html_url')},
         'fullPushGate': gate,
         'artifactDownloads': {k: {'id': x['id'], 'name': x['name'], 'bytes': x['size_in_bytes'], 'sha256': x['digest'].removeprefix('sha256:')} for k,x in metadata['artifacts'].items()},
         'allGitHubArtifactDigestsAndExtractedBytesVerified': True,
         'package': {**identity, 'manifestSha256': digest(manifest_path), 'embeddedSourceMatches': True,
                     'installationIdentity': installation_identity, 'extractedInventoryMatches': True},
         'driver': summary['driver'],
         'runtime': {'actualInventoryMatchesManifest': True, 'releaseBaselinePassed': True, 'toolCount': len(inventory['tools']),
                     'highestGlibcSymbol': inventory['highestGlibcSymbol'], 'libraries': {k:len(v) for k,v in inventory['libraries'].items()},
                     'originalHostedLoaderCheckPassed': True},
         'relocation': {'linkedPrograms': 32, 'outputCheckedExecutions': 16, 'stagingHidden': True, 'stagingRestored': True},
         'aihexlod': {**counts, 'installedSha256': converter_hash, 'hostedEqualsInstalledEqualsLocalUbsan': True,
                      'canonicalCasesSha256': canonical_hash(cases),
                      'hostedInstalled': {'count': hosted['count'], 'report': 'aihexlod-ci/aihexlod-installed.json',
                                          'sha256': digest(dirs['aihexlod-ci'] / 'aihexlod-installed.json'),
                                          'retainedReportKey': 'hostedAihexlod'},
                      'freshInstalled': {'count': installed['count'], 'report': output.name,
                                         'sha256': digest(output), 'retainedReportKey': 'installedAihexlod'},
                      'localUbsan': {'count': local['count'], 'sha256': digest(a.preflight),
                                     'retainedReportKey': 'localUbsan'}},
         'retainedReports': {'filename': raw_path.name, 'bytes': raw_path.stat().st_size, 'sha256': digest(raw_path), 'uncompressedSha256': sha(raw_bytes)},
         'verifierSha256': digest(Path(__file__)),
         'scope': 'Actual downloaded full-CI Linux SDK, source-bound original CI relocation/runtime receipts, and fresh local installed-converter replay without rebuilding. Five-host components and frozen a10a6085 release packages remain separate. No new foreign-host or hardware execution is claimed.'}
(WORK / 'aihexlod-installed-sdk.json').write_text(json.dumps(audit, indent=2) + '\n')
print(json.dumps({'status': audit['status'], 'source': REV, 'installedEntries': installation_identity['fileCount'],
                  'converterCases': counts, 'report': str(WORK / 'aihexlod-installed-sdk.json')}, indent=2))
