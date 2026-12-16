#!/usr/bin/env python3
"""Audit the original full-push SDK and replay CIU using its installed tools."""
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

ROOT = Path('/tmp/ack-604bb2ca1be0')
WORK = Path('/tmp/ack-604bb2ca1be0-evidence/installed')
REV = '4954b6e9e75c926e0171bda1f62464191952b622'
TREE = '633ebf88ef589fd9399ad318b33b05b7d7647320'
RUN = 49155928194
SOURCE_HASH = '877d39997f76ad667dcf5bdad6358daffd2cbe336bbcc5deefcd9e15b9c3fb4d'
sha = lambda b: hashlib.sha256(b).hexdigest()
digest = lambda p: sha(p.read_bytes())
load = lambda p: json.loads(p.read_bytes())
canonical = lambda x: sha(json.dumps(x, sort_keys=True, separators=(',', ':')).encode())
source = lambda name: subprocess.check_output(['git', 'show', REV + ':' + name], cwd=ROOT)

def extract(stem, info):
    payload = WORK / (stem + '.zip')
    output = WORK / stem
    receipt_path = WORK / (stem + '-extraction.json')
    if not payload.exists() and receipt_path.exists():
        prior = load(receipt_path)
        assert prior['artifact'] == info
        for name, expected in prior['extraction']['extractedFiles'].items():
            assert digest(output / name) == expected
        return output, prior['extraction']
    assert payload.stat().st_size == info['size_in_bytes']
    assert 'sha256:' + digest(payload) == info['digest']
    assert not info['expired'] and info['workflow_run']['id'] == RUN
    assert info['workflow_run']['head_sha'] == REV
    output.mkdir(exist_ok=True)
    extracted, omitted = {}, []
    with zipfile.ZipFile(payload) as archive:
        names = archive.namelist()
        assert len(set(names)) == len(names)
        assert all(not Path(n).is_absolute() and '..' not in Path(n).parts for n in names)
        for name in names:
            if name.endswith('/'):
                continue
            if Path(name).name == 'int.core':
                omitted.append(name)
                continue
            if stem == 'em64-ci' and not name.startswith('em64-ciu/'):
                continue
            data = archive.read(name)
            path = output / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            assert path.read_bytes() == data
            extracted[name] = sha(data)
        assert set(extracted) == {p.relative_to(output).as_posix()
                                  for p in output.rglob('*') if p.is_file()}
    receipt = {'extractedFiles': extracted, 'coreOmissions': omitted,
               'selection': 'CIU subtree only' if stem == 'em64-ci' else 'all safe files'}
    receipt_path.write_text(json.dumps({'artifact':info, 'extraction':receipt}, indent=2) + '\n')
    # Keep only safe extracted receipts if the original ZIP includes native
    # process memory dumps. Original API size/digest remain auditable.
    if omitted:
        payload.unlink()
    return output, receipt

metadata = load(WORK / 'github-metadata.json')
workflow = metadata['workflow']
assert workflow['id'] == RUN and workflow['head_sha'] == REV and workflow['event'] == 'push'
assert workflow['status'] == 'completed' and workflow['conclusion'] == 'success'
assert subprocess.check_output(['git', 'rev-parse', REV + '^{tree}'], cwd=ROOT,
                               text=True).strip() == TREE
job = next(j for j in metadata['jobs'] if j['name'] == 'build-linux')
assert job['run_id'] == RUN and job['status'] == 'completed' and job['conclusion'] == 'success'
assert all(s['status'] == 'completed' and s['conclusion'] == 'success' for s in job['steps'])
required = {'Check exact64 EM constants and comparisons', 'Preserve exact64 EM evidence',
            'Package the Linux compiler', 'Verify the native Linux package identity offline',
            'Qualify the extracted Linux package', 'Upload package qualification diagnostics',
            'Upload Linux compiler and source manifest'}
assert required <= {s['name'] for s in job['steps']}
assert set(metadata['artifacts']) == {'sdk', 'package-check', 'em64-ci'}
directories, extraction = {}, {}
for stem, info in metadata['artifacts'].items():
    directories[stem], extraction[stem] = extract(stem, info)

source_paths = ['scripts/verify-native-package.py', 'scripts/linux_runtime.py',
                'tests/wide-integers/em64-ciu.py', 'tests/wide-integers/em64-values.py',
                'tests/wide-integers/em64_signed_peepholes.py', 'scripts/brickwright_provenance.py',
                'util/int/do_conv.c', 'util/opt/patterns', 'util/ack/version.h']
source_paths += ['examples/brickwright/smoke.' + x for x in ('c', 'p', 'mod', 'bas')]
pinned = WORK / 'pinned-source'
hashes = {}
for name in source_paths:
    p = pinned / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(source(name))
    hashes[name] = digest(p)
    assert digest(ROOT / name) == hashes[name], 'working source differs from reviewed source: ' + name

manifest_path = directories['sdk'] / ('ack-' + REV + '-linux-x86_64.manifest.json')
manifest = load(manifest_path)
assert manifest['sourceTree'] == TREE and manifest['version'] == REV
assert manifest['sourceCommitTime'] == subprocess.check_output(
    ['git', 'show', '-s', '--format=%cI', REV], cwd=ROOT, text=True).strip()
verifier = runpy.run_path(str(pinned / 'scripts/verify-native-package.py'))
identity = verifier['verify'](manifest_path, REV, 'linux-x86_64')
archive_path = manifest_path.parent / identity['artifact']
summary_path = directories['package-check'] / 'summary.json'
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
            with archive.extractfile(member) as stream:
                installation.append([name, member.mode & 0o777, sha(stream.read())])
        else:
            assert member.isdir()
    sdk_parent = WORK / 'installed'
    sdk_parent.mkdir(exist_ok=True)
    archive.extractall(sdk_parent, filter='data')
installation.sort(key=lambda row: row[0])
installation_identity = {'fileCount': len(installation),
                         'sha256': sha(json.dumps(installation, separators=(',', ':')).encode())}
assert summary['compilerInstallation'] == installation_identity
sdk = sdk_parent / 'ack'
extracted = []
for p in sorted(sdk.rglob('*')):
    name = p.relative_to(sdk).as_posix()
    if p.is_symlink():
        extracted.append([name, 'symlink', str(p.readlink())])
    elif p.is_file():
        extracted.append([name, p.stat().st_mode & 0o777, digest(p)])
assert extracted == installation
assert load(sdk / 'SOURCE.json') == {k:v for k,v in manifest.items() if k != 'artifact'}
assert digest(sdk / 'lib/ack/em_int') == manifest['linuxRuntime']['sha256']['lib/ack/em_int']
assert summary['driver']['version'] == '0.1.0-rc.1'
assert summary['driver']['sha256'] == digest(sdk / 'bin/ack')
logs = {p.name: load(p) for p in summary_path.parent.glob('*.json')}
for suffix, fixture in summary['sources'].items():
    assert fixture['sha256'] == hashes['examples/brickwright/smoke.' + suffix]
executions = 0
for check in summary['checks']:
    name = check['platform'] + '-' + check['languageSuffix'] + '-' + (
        'O6' if check['optimization'] else 'default')
    compiled = logs[name + '-compile.json']
    assert check['success'] and check['compileReturncode'] == compiled['returncode'] == 0
    assert not compiled['timedOut']
    if check['stage'] == 'executed-output-checked':
        execution = logs[name + '-execute.json']
        assert check['executionReturncode'] == execution['returncode'] == 0
        assert check['actualStdout'] == execution['stdout'] == 'ACK smoke ok\n'
        assert not check['actualStderr'] and not execution['stderr'] and not execution['timedOut']
        executions += 1
    else:
        assert check['stage'] == 'linked' and check['platform'] in ('cpm', 'msdos86')
assert len(summary['checks']) == 32 and executions == 16
runtime = runpy.run_path(str(pinned / 'scripts/linux_runtime.py'))
inventory = runtime['inventory'](sdk)
assert inventory == manifest['linuxRuntime'] == summary['linuxRuntime']
runtime['check_release_baseline'](inventory)
assert len(inventory['tools']) == 104 and inventory['highestGlibcSymbol'] == 'GLIBC_2.34'
assert logs['linux-runtime.json']['returncode'] == 0 and not logs['linux-runtime.json']['stderr']
assert logs['linux-runtime.json']['stdout'] == 'Linux runtime check passed for 104 SDK tools\n'
version = subprocess.run([sdk / 'bin/ack', '--version'], capture_output=True, text=True, timeout=30)
assert version.returncode == 0 and not version.stderr and version.stdout == summary['driver']['stdout']

def replay(script, output, arguments):
    process_file = WORK / (output + '-process.json')
    report_file = WORK / output / 'qualification.json'
    if not report_file.exists():
        proc = subprocess.run([sys.executable, str(script), *map(str, arguments),
                               '--output', str(WORK / output)], cwd=ROOT,
                              capture_output=True, text=True, timeout=240)
        process_file.write_text(json.dumps({'returncode':proc.returncode,
                                            'stdout':proc.stdout, 'stderr':proc.stderr}, indent=2) + '\n')
    proc = load(process_file)
    assert proc['returncode'] == 0, proc
    return load(report_file), proc

installed, replay_process = replay(ROOT / 'tests/wide-integers/em64-ciu.py',
                                   'installed-replay', ['--staging', sdk])
hosted_path = directories['em64-ci'] / 'em64-ciu/qualification.json'
hosted = load(hosted_path)
assert hosted['sourceCheckout']['repository'] == 'https://github.com/CrispStrobe/ack'
assert hosted['sourceCheckout']['revision'] == REV and not hosted['sourceCheckout']['dirty']
assert hosted['sourceCheckout']['changedPaths'] == []
assert hosted['sourceCheckout']['sha256'] == SOURCE_HASH
for receipt in (installed, hosted):
    assert receipt['status'] == 'passed' and receipt['sourceAtEnd'] == receipt['sourceCheckout']
    assert receipt['sourceCheckout']['revision'] == REV
    assert len(receipt['checks']) == len(receipt['fixtures']) == 693
    assert len(receipt['runtimeCases']) == 681 and len({c['name'] for c in receipt['checks']}) == 693
    assert all(c['pass'] and not c['name'].endswith('-baseline') for c in receipt['checks'])
    for tool, tool_hash in receipt['tools'].items():
        name = Path(tool).name
        assert name in ('em_int', 'em_opt', 'em_opt2', 'em_encode', 'em_ass')
        assert digest(sdk / 'lib/ack' / name) == tool_hash
assert installed['fixtures'] == hosted['fixtures']
assert installed['oracles'] == hosted['oracles']
assert installed['runtimeCases'] == hosted['runtimeCases']
def outcomes(receipt):
    return {row['name']: {k:row[k] for k in ('pass','status','stdoutHex','expectedFraWarning')}
            | {'fraWarningObserved': 'Returned function result may be garbled' in row['messages']}
            for row in receipt['checks']}
assert outcomes(installed) == outcomes(hosted)
for receipt, root in ((installed, WORK / 'installed-replay'), (hosted, hosted_path.parent)):
    for fixture in receipt['fixtures']:
        for field in ('source', 'compact', 'image'):
            p = root / fixture[field]
            assert p.resolve().is_relative_to(root.resolve())
            assert digest(p) == fixture[field + 'Sha256']
frontend, frontend_process = replay(WORK.parent / 'check_frontend.py', 'frontend-replay',
                                    ['--sdk', sdk, '--interpreter', sdk / 'lib/ack/em_int'])
assert frontend['status'] == 'passed' and len(frontend['checks']) == 12
assert all(c['pass'] for c in frontend['checks'])
assert frontend['sdkSource'] == load(sdk / 'SOURCE.json')
assert not list(WORK.rglob('int.core'))
raw = {'github': metadata, 'manifest':manifest, 'originalRelocation':logs,
       'installedCiu':installed, 'hostedCiu':hosted, 'frontend':frontend,
       'installedReplayProcess':replay_process, 'frontendReplayProcess':frontend_process,
       'extraction':extraction}
raw_bytes = json.dumps(raw, indent=2).encode() + b'\n'
raw_path = WORK / 'em64-ciu-installed-sdk-reports.json.gz'
raw_path.write_bytes(gzip.compress(raw_bytes, mtime=0))
audit = {
    'schemaVersion':1, 'verifiedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'status':'passed', 'source':{'revision':REV, 'tree':TREE,
                               'canonicalInventorySha256':SOURCE_HASH, 'sourceSha256':hashes},
    'workflow':{k:workflow[k] for k in ('id','name','head_sha','head_branch','status','conclusion','event','html_url')},
    'fullPushGate':{'jobId':job['id'], 'totalSteps':len(job['steps']),
                    'successfulSteps':sum(s['conclusion']=='success' for s in job['steps'])},
    'artifactDownloads':{k:{'id':x['id'], 'name':x['name'], 'bytes':x['size_in_bytes'],
                              'sha256':x['digest'].removeprefix('sha256:')}
                         for k,x in metadata['artifacts'].items()},
    'originalArtifactDigestsAndExtractedBytesVerified':True,
    'package':{**identity, 'manifestSha256':digest(manifest_path),
               'installationIdentity':installation_identity, 'actualInventoryMatches':True,
               'embeddedSourceMatches':True},
    'runtime':{'actualInventoryMatchesManifest':True, 'releaseBaselinePassed':True,
               'toolCount':len(inventory['tools']), 'highestGlibcSymbol':inventory['highestGlibcSymbol'],
               'originalHostedLoaderCheckPassed':True},
    'relocation':{'linkedPrograms':32, 'outputCheckedExecutions':16,
                  'stagingHidden':True, 'stagingRestored':True},
    'ciu':{'checks':693, 'images':693, 'runtimeCases':681, 'fraChecks':12,
           'oracleRows':sum(map(len,installed['oracles'].values())),
           'modelRuntimeCases':{model:sum(c['model']==model for c in installed['runtimeCases'])
                                for model in ('em22','em24','em44')},
           'allHostedSourceCompactAndImageHashesMatchFreshInstalled':True,
           'hostedOraclesAndExpectedRuntimeResultsMatchFreshInstalled':True,
           'allFiveHostedToolsMatchActualInstalledSdk':True,
           'localSource':installed['sourceCheckout'], 'hostedSource':hosted['sourceCheckout'],
           'canonicalFixturesSha256':canonical(installed['fixtures']),
           'canonicalOraclesSha256':canonical(installed['oracles']),
           'hostedReportSha256':digest(hosted_path),
           'freshInstalledReportSha256':digest(WORK / 'installed-replay/qualification.json')},
    'frontend':{'checks':12, 'models':['em22','em24','em44'], 'optimization':['O0','O1'],
                'positiveAndIncorrectExpectationControls':True,
                'reportSha256':digest(WORK / 'frontend-replay/qualification.json')},
    'retainedReports':{'filename':raw_path.name, 'bytes':raw_path.stat().st_size,
                       'sha256':digest(raw_path), 'uncompressedSha256':sha(raw_bytes)},
    'verifierSha256':digest(Path(__file__)),
    'scope':('Original downloaded full-push Linux SDK and source-bound original '
              'relocation/runtime receipts, plus fresh installed CIU and 12 C frontend '
              'controls without rebuilding. Native long32/long64 and pinned public '
              'Node/browser gates are separate. No foreign-host or hardware execution '
              'and no SDK version-tag publication is established here.'),
}
(WORK / 'em64-ciu-installed-sdk.json').write_text(json.dumps(audit, indent=2) + '\n')
print(json.dumps({'status':audit['status'], 'source':REV,
                  'installedEntries':installation_identity['fileCount'],
                  'ciuChecks':693, 'frontendChecks':12,
                  'report':str(WORK / 'em64-ciu-installed-sdk.json')}, indent=2))
