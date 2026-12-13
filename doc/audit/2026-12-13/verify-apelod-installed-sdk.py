#!/usr/bin/env python3
"""Verify the actual SDK and apelod receipts of the immutable reviewed PR head."""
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

REV = '720a039eedeb062d4ffa9d570bc9e973cda91be8'
TREE = 'aaa144e84518bcb991c2d6fdb934cbe548d176fe'
RUN = 49139956660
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
        expected_files = {n for n in names if not n.endswith('/')}
        extracted_files = {p.relative_to(output).as_posix() for p in output.rglob('*') if p.is_file()}
        assert extracted_files == expected_files, 'unexpected stale extracted files: ' + stem
    return output

metadata = load(WORK / 'github-metadata.json')
workflow = metadata['workflow']
assert workflow['id'] == RUN and workflow['head_sha'] == REV and workflow['event'] == 'push'
assert subprocess.check_output(['git', 'rev-parse', REV + '^{tree}'], cwd=ROOT, text=True).strip() == TREE
job = next(j for j in metadata['jobs'] if j['name'] == 'build-linux')
assert job['run_id'] == RUN
if 'head_sha' in job: assert job['head_sha'] == REV
required = {'Check installed PE32 conversion and predecessor controls', 'Package the Linux compiler',
            'Verify the native Linux package identity offline', 'Qualify the extracted Linux package',
            'Upload package qualification diagnostics', 'Upload Linux compiler and source manifest'}
assert required <= {s['name'] for s in job['steps'] if s['conclusion'] == 'success'}
assert set(metadata['artifacts']) == {'sdk', 'package-check', 'apelod-ci'}
dirs = {stem: extract(stem, info) for stem, info in metadata['artifacts'].items()}
pinned = WORK / 'pinned-source'
source_paths = ['scripts/verify-native-package.py', 'scripts/linux_runtime.py',
                'scripts/test-apelod.py', 'util/amisc/apelod.c', 'h/out.h',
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
converter_hash = digest(sdk / 'bin/apelod')
assert converter_hash == manifest['linuxRuntime']['sha256']['bin/apelod']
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
output = WORK / 'apelod-installed-replay.json'
replay = subprocess.run([sys.executable, str(pinned / 'scripts/test-apelod.py'),
                         '--apelod', str(sdk / 'bin/apelod'), '--stdout-error-device', '/dev/full',
                         '--output', str(output)], capture_output=True, text=True, timeout=60)
assert replay.returncode == 0, replay.stderr
installed = load(output)
preflight = load(a.preflight)
local = preflight['report']
assert preflight['source_commit'] == REV and preflight['source_tree'] == TREE
hosted = load(dirs['apelod-ci'] / 'apelod-installed.json')
expected_source = {name: source_hashes[name] for name in ('scripts/test-apelod.py', 'util/amisc/apelod.c', 'h/out.h')}
for receipt in (installed, hosted, local):
    assert receipt['count'] == len(receipt['checks']) == 74
    assert receipt['source_unchanged'] and receipt['converter_unchanged']
    assert receipt['source_sha256'] == expected_source
assert installed['mode'] == hosted['mode'] == 'installed' and local['sanitized']
assert list(installed['converter_sha256'].values()) == list(hosted['converter_sha256'].values()) == [converter_hash]
assert installed['checks'] == hosted['checks'] == local['checks']
cases = installed['checks']
counts = {'passed': len(cases), 'validOutputs': sum(c['returncode'] == 0 for c in cases.values()),
          'refusalsPreservingNamedOutput': sum(c.get('output_preserved', False) for n, c in cases.items() if n != 'buffered-stdout-error'),
          'removedPartialOutput': sum(c.get('output_absent', False) for c in cases.values()),
          'stdoutWriteErrorDetected': cases['buffered-stdout-error']['returncode'] == 1}
assert counts['passed'] == 74 and counts['stdoutWriteErrorDetected']
assert counts == {'passed': 74, 'validOutputs': 26, 'refusalsPreservingNamedOutput': 47,
                  'removedPartialOutput': 0, 'stdoutWriteErrorDetected': True}
sanitized_path = dirs['apelod-ci'] / 'apelod-sanitized.json'
sanitized = load(sanitized_path)
assert sanitized['sanitized'] and sanitized['status'] == 'passed'
assert sanitized['source_sha256'] == expected_source
assert sanitized['source_unchanged'] and sanitized['converter_unchanged']
assert sanitized['count'] == 74 and sanitized['checks'] == cases
assert sanitized['predecessor_count'] == 6 and sanitized['predecessor_checks'] == local['predecessor_checks']
assert sanitized['predecessor_count'] == len(sanitized['predecessor_checks'])
baseline_source = subprocess.check_output(['git', 'show', preflight['baseline_commit'] + ':util/amisc/apelod.c'], cwd=ROOT)
assert sha(baseline_source) == preflight['baseline_source_sha256']
baseline_hash_line = (dirs['apelod-ci'] / 'apelod-before.sha256').read_text().split()
assert baseline_hash_line == [sha(baseline_source), '.obj/apelod-before.c']
ci_logs = {name: (dirs['apelod-ci'] / name).read_text() for name in (
    'apelod-before-build.log', 'apelod-installed.log', 'apelod-sanitized.log')}
assert 'warn_unused_result' in ci_logs['apelod-before-build.log']
assert 'error:' not in ci_logs['apelod-before-build.log']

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
       'installedApelod': installed, 'hostedApelod': hosted, 'localUbsan': local,
       'hostedSanitized': sanitized, 'historicalSourceSha256': sha(baseline_source), 'ciLogs': ci_logs,
       'localVersionProcess': {'returncode': version.returncode, 'stdout': version.stdout, 'stderr': version.stderr},
       'localReplayProcess': {'returncode': replay.returncode, 'stdout': replay.stdout, 'stderr': replay.stderr}}
raw_bytes = json.dumps(raw, indent=2).encode() + b'\n'
raw_path = WORK / 'apelod-installed-sdk-reports.json.gz'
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
         'apelod': {**counts, 'installedSha256': converter_hash, 'hostedEqualsInstalledEqualsLocalUbsan': True,
                      'canonicalCasesSha256': canonical_hash(cases),
                      'hostedFatalUbsanCases': sanitized['count'], 'predecessorChecks': sanitized['predecessor_count'],
                      'predecessorChecksMatchLocal': True,
                      'hostedInstalled': {'count': hosted['count'], 'report': 'apelod-ci/apelod-installed.json',
                                          'sha256': digest(dirs['apelod-ci'] / 'apelod-installed.json'),
                                          'retainedReportKey': 'hostedApelod'},
                      'freshInstalled': {'count': installed['count'], 'report': output.name,
                                         'sha256': digest(output), 'retainedReportKey': 'installedApelod'},
                      'localUbsan': {'count': local['count'], 'sha256': digest(a.preflight),
                                     'retainedReportKey': 'localUbsan'}},
         'retainedReports': {'filename': raw_path.name, 'bytes': raw_path.stat().st_size, 'sha256': digest(raw_path), 'uncompressedSha256': sha(raw_bytes)},
         'verifierSha256': digest(Path(__file__)),
         'scope': 'Actual downloaded full-CI Linux SDK, source-bound original CI relocation/runtime receipts, and fresh local installed-converter replay without rebuilding. Five-host components and frozen 31da8062 release packages remain separate. No new foreign-host or hardware execution is claimed.'}
(WORK / 'apelod-installed-sdk.json').write_text(json.dumps(audit, indent=2) + '\n')
print(json.dumps({'status': audit['status'], 'source': REV, 'installedEntries': installation_identity['fileCount'],
                  'converterCases': counts, 'report': str(WORK / 'apelod-installed-sdk.json')}, indent=2))
