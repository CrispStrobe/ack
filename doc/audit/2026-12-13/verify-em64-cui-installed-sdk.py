#!/usr/bin/env python3
"""Verify the actual SDK and CUI receipts of the immutable reviewed PR head."""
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

REV = 'cac7ad18f6b1cb816b8e531e287c58339168e862'
TREE = 'dab5bf9163e23246453c7ca1dd099812a7f1a867'
RUN = 49148665672
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', required=True, type=Path)
parser.add_argument('--work', required=True, type=Path)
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
required = {'Check exact64 EM constants and comparisons', 'Preserve exact64 EM evidence', 'Package the Linux compiler',
            'Verify the native Linux package identity offline', 'Qualify the extracted Linux package',
            'Upload package qualification diagnostics', 'Upload Linux compiler and source manifest'}
assert required <= {s['name'] for s in job['steps'] if s['conclusion'] == 'success'}
assert set(metadata['artifacts']) == {'sdk', 'package-check', 'em64-ci'}
dirs = {stem: extract(stem, info) for stem, info in metadata['artifacts'].items()}
pinned = WORK / 'pinned-source'
source_paths = ['scripts/verify-native-package.py', 'scripts/linux_runtime.py',
                'tests/wide-integers/em64-cui.py', 'tests/wide-integers/em64-values.py',
                'tests/wide-integers/em64_signed_peepholes.py', 'scripts/brickwright_provenance.py',
                'util/int/do_conv.c', 'util/opt/patterns',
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
interpreter_hash = digest(sdk / 'lib/ack/em_int')
assert interpreter_hash == manifest['linuxRuntime']['sha256']['lib/ack/em_int']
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
# The replay harness and all imported helpers must be the exact reviewed
# bytes. The local sparse checkout has a different inventory hash from CI:
# retain its own report, and bind actual source bytes and git tree explicitly.
for name in ('tests/wide-integers/em64-cui.py', 'tests/wide-integers/em64-values.py',
             'tests/wide-integers/em64_signed_peepholes.py', 'scripts/brickwright_provenance.py'):
    assert digest(ROOT / name) == source_hashes[name], 'local harness differs: ' + name
output = WORK / 'installed-replay'
report_path = output / 'qualification.json'
if report_path.exists():
    replay_process = load(WORK / 'replay-process.json')
else:
    replay = subprocess.run([sys.executable, str(ROOT / 'tests/wide-integers/em64-cui.py'),
                             '--staging', str(sdk), '--output', str(output)],
                            capture_output=True, text=True, timeout=120)
    replay_process = {'returncode': replay.returncode, 'stdout': replay.stdout, 'stderr': replay.stderr}
    (WORK / 'replay-process.json').write_text(json.dumps(replay_process, indent=2) + '\n')
assert replay_process['returncode'] == 0, replay_process
installed = load(report_path)
hosted_path = dirs['em64-ci'] / 'em64-cui/qualification.json'
hosted = load(hosted_path)
assert hosted['sourceCheckout']['repository'] == 'https://github.com/CrispStrobe/ack'
assert hosted['sourceCheckout']['revision'] == REV
assert installed['sourceCheckout']['revision'] == REV
assert hosted['sourceCheckout']['dirty'] is False
assert hosted['sourceCheckout']['changedPaths'] == []
for receipt in (installed, hosted):
    assert receipt['status'] == 'passed'
    assert receipt['sourceAtEnd'] == receipt['sourceCheckout']
    assert len(receipt['checks']) == len(receipt['fixtures']) == 804
    assert len(receipt['runtimeCases']) == 792
    assert len({c['name'] for c in receipt['checks']}) == 804
    assert all(c['pass'] for c in receipt['checks'])
    assert all(not c['name'].endswith('-baseline') for c in receipt['checks'])
    for path, digest_value in receipt['tools'].items():
        name = Path(path).name
        assert name in ('em_int', 'em_opt', 'em_opt2', 'em_encode', 'em_ass')
        assert digest(sdk / 'lib/ack' / name) == digest_value
assert installed['fixtures'] == hosted['fixtures'], 'source/compact/image dictionaries differ'
assert installed['oracles'] == hosted['oracles']
assert installed['runtimeCases'] == hosted['runtimeCases']
# Absolute executable/image paths in diagnostic strings differ by host.
# Retain both strings, compare status/output and the observed FRA warning.
def outcomes(receipt):
    return {row['name']: {k: row[k] for k in ('pass', 'status', 'stdoutHex', 'expectedFraWarning')}
            | {'fraWarningObserved': 'Returned function result may be garbled' in row['messages']}
            for row in receipt['checks']}
assert outcomes(installed) == outcomes(hosted)
for receipt, root in ((installed, output), (hosted, hosted_path.parent)):
    for fixture in receipt['fixtures']:
        for field in ('source', 'compact', 'image'):
            path = root / fixture[field]
            assert path.resolve().is_relative_to(root.resolve())
            assert digest(path) == fixture[field + 'Sha256']
counts = {'checks':804, 'candidateImages':804, 'replayCases':792, 'fraChecks':12,
          'oracleRows':sum(map(len, installed['oracles'].values()))}
assert counts['oracleRows'] == 1347
model_cases = {model:sum(c['model'] == model for c in installed['runtimeCases'])
               for model in ('em22', 'em24', 'em44')}
assert model_cases == {'em22':275, 'em24':275, 'em44':242}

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
       'installedCui': installed, 'hostedCui': hosted,
       'localVersionProcess': {'returncode': version.returncode, 'stdout': version.stdout, 'stderr': version.stderr},
       'localReplayProcess': replay_process}
raw_bytes = json.dumps(raw, indent=2).encode() + b'\n'
raw_path = WORK / 'em64-cui-installed-sdk-reports.json.gz'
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
         'cui': {**counts, 'modelReplayCases':model_cases, 'installedInterpreterSha256': interpreter_hash,
                 'allHostedSourceCompactAndImageHashesMatchFreshInstalled': True,
                 'hostedOraclesAndExpectedRuntimeResultsMatchFreshInstalled': True,
                 'allFiveHostedToolsMatchActualInstalledSdk': True,
                 'sourceInventoryPolicy': 'Sparse local source and full hosted source hashes are retained separately; reviewed Git tree and exact harness/import bytes bind the replay.',
                 'localSource':installed['sourceCheckout'], 'hostedSource':hosted['sourceCheckout'],
                 'canonicalFixturesSha256': canonical_hash(installed['fixtures']),
                 'canonicalOraclesSha256': canonical_hash(installed['oracles']),
                 'hostedReport': {'path':'em64-ci/em64-cui/qualification.json', 'sha256':digest(hosted_path)},
                 'freshInstalledReport': {'path':'installed-replay/qualification.json', 'sha256':digest(report_path)}},
         'retainedReports': {'filename': raw_path.name, 'bytes': raw_path.stat().st_size, 'sha256': digest(raw_path), 'uncompressedSha256': sha(raw_bytes)},
         'verifierSha256': digest(Path(__file__)),
         'scope': 'Actual downloaded full-CI Linux SDK, source-bound original CI relocation/runtime receipts, and fresh local installed CUI replay without rebuilding. Native long32/long64 and pinned public Node/browser gates remain separate. No new foreign-host or hardware execution is claimed.'}
(WORK / 'em64-cui-installed-sdk.json').write_text(json.dumps(audit, indent=2) + '\n')
print(json.dumps({'status': audit['status'], 'source': REV, 'installedEntries': installation_identity['fileCount'],
                  'cui': counts, 'report': str(WORK / 'em64-cui-installed-sdk.json')}, indent=2))
