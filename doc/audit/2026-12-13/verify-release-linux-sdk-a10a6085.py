import argparse
import datetime
import gzip
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import tarfile
import zipfile

parser = argparse.ArgumentParser(description='Verify the frozen a10a6085 Linux SDK and converter receipts.')
parser.add_argument('--repo', required=True, type=Path)
parser.add_argument('--work', required=True, type=Path)
args = parser.parse_args()
REPO = args.repo.resolve()
WORK = args.work.resolve()
REV = 'a10a60854d286d69be0cd4cef9a474de8de422db'
TREE = '9834a041f4f6713aec88b85035db3b198db9319f'
def sha(b): return hashlib.sha256(b).hexdigest()
def digest(p): return sha(p.read_bytes())
def source(p): return subprocess.check_output(['git', 'show', REV + ':' + p], cwd=REPO)

metadata = json.loads((WORK / 'github-metadata-current.json').read_bytes())
assert metadata['workflow']['id'] == 49099645387
assert metadata['workflow']['head'] == REV
ci_job = next(j for j in metadata['jobs'] if j['name'] == 'build-linux')
assert ci_job['conclusion'] == 'success'
assert all(s['status'] == 'completed' and s['conclusion'] == 'success' for s in ci_job['steps'])
assert digest(WORK / 'package-check.zip') == '4c20ac68d40515af691bf8590a6a1ed6667bb3a22fad80eed017e2a7d54c0d4f'
with zipfile.ZipFile(WORK / 'package-check.zip') as archive:
    raw = {n: json.loads(archive.read(n)) for n in archive.namelist() if n.endswith('.json')}
report = raw['summary.json']
assert report['success'] and report['stagingHidden'] and report['stagingRestored']
assert report['revision'] == REV and report['sourceTree'] == TREE
manifest_path = next((WORK / 'packages').rglob('*.manifest.json'))
manifest = json.loads(manifest_path.read_bytes())
assert report['manifestSha256'] == digest(manifest_path)
assert report['archiveSha256'] == manifest['artifact']['sha256']
assert report['driver']['version'] == '0.1.0-rc.1'
assert report['driver']['host'] == 'linux-x86_64'
assert report['driver']['stdout'] == 'ack (Amsterdam Compiler Kit, CrispStrobe fork) 0.1.0-rc.1\n'
paths = []
archive_path = manifest_path.parent / manifest['artifact']['filename']
with tarfile.open(archive_path) as archive:
    members = archive.getmembers()
    assert len({m.name for m in members}) == len(members)
    for member in members:
        path = Path(member.name)
        assert path.parts[0] == 'ack' and '..' not in path.parts
        name = path.relative_to('ack').as_posix()
        if member.issym():
            paths.append([name, 'symlink', member.linkname])
        elif member.isfile():
            with archive.extractfile(member) as stream: payload = stream.read()
            paths.append([name, member.mode & 0o777, sha(payload)])
            if name == 'bin/ack': assert sha(payload) == report['driver']['sha256']
        else: assert member.isdir()
paths.sort(key=lambda row: row[0])
identity = {'fileCount': len(paths), 'sha256': sha(json.dumps(paths, separators=(',', ':')).encode())}
assert report['compilerInstallation'] == identity
for suffix, fixture in report['sources'].items():
    assert fixture['sha256'] == sha(source('examples/brickwright/smoke.' + suffix))
assert len(report['checks']) == 32
executions = 0
for check in report['checks']:
    name = check['platform'] + '-' + check['languageSuffix'] + '-' + ('O6' if check['optimization'] else 'default')
    assert check['success'] and check['compileReturncode'] == 0
    compiled = raw[name + '-compile.json']
    assert compiled['returncode'] == 0 and not compiled['timedOut']
    if check['stage'] == 'executed-output-checked':
        executed = raw[name + '-execute.json']
        assert check['executionReturncode'] == 0 and check['actualStdout'] == 'ACK smoke ok\n' and not check['actualStderr']
        assert executed['returncode'] == 0 and executed['stdout'] == 'ACK smoke ok\n' and not executed['stderr'] and not executed['timedOut']
        executions += 1
    else:
        assert check['stage'] == 'linked' and check['platform'] in ('cpm', 'msdos86')
assert executions == 16
assert raw['linux-runtime.json']['returncode'] == 0
assert raw['linux-runtime.json']['stdout'] == 'Linux runtime check passed for 104 SDK tools\n'
pinned = WORK / 'pinned-source/scripts/linux_runtime.py'
pinned.write_bytes(source('scripts/linux_runtime.py'))
runtime = runpy.run_path(str(pinned))
inventory = runtime['inventory'](WORK / 'sdk/ack')
assert inventory == manifest['linuxRuntime'] == report['linuxRuntime']
runtime['check_release_baseline'](inventory)
assert inventory['highestGlibcSymbol'] == 'GLIBC_2.34'
assert len(inventory['libraries']['libconfig.so.9']) == 10
aslod_path = WORK / 'aslod-release-sdk-a10a6085.json'
aslod = json.loads(aslod_path.read_bytes())
assert aslod['mode'] == 'installed' and aslod['count'] == 139
assert aslod['source_unchanged'] and aslod['converter_unchanged']
assert aslod['converter_sha256']['aslod'] == manifest['linuxRuntime']['sha256']['bin/aslod']
assert aslod['converter_sha256']['aslod'] == digest(WORK / 'sdk/ack/bin/aslod')
for name, expected in aslod['source_sha256'].items():
    assert expected == sha(source(name))
assert len(aslod['checks']) == 139
assert sum(c['returncode'] == 0 for c in aslod['checks'].values()) == 51
assert sum(c['returncode'] == 1 for c in aslod['checks'].values()) == 88
assert sum(c.get('output_preserved', False) for c in aslod['checks'].values()) == 87
assert sum(c.get('output_absent', False) for c in aslod['checks'].values()) == 1
raw['aslod-installed-replay.json'] = aslod
raw['github-metadata.json'] = metadata
out = {'schemaVersion': 1, 'verifiedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(),
       'status': 'passed; full release rehearsal still pending',
       'source': {'revision': REV, 'tree': TREE}, 'workflow': metadata['workflow'],
       'workflowMetadataObservedAt': metadata['metadataObservedAt'],
       'workflowStateScope': metadata['workflowStateScope'],
       'workflowEndpointSnapshot': metadata['workflowEndpointSnapshot'],
       'releaseLinuxSuccessfulSteps': sum(s['conclusion'] == 'success' for s in ci_job['steps']),
       'sdkArtifact': {'id': 16671869865, 'sha256': digest(WORK / 'artifact.zip')},
       'qualificationArtifact': {'id': 16671849919, 'sha256': digest(WORK / 'package-check.zip')},
       'archiveSha256': digest(archive_path), 'manifestSha256': digest(manifest_path),
       'installationIdentity': identity, 'driver': report['driver'],
       'relocatedLinks': 32, 'outputCheckedExecutions': executions,
       'runtime': {'actualElfInventoryMatchesManifest': True, 'toolCount': len(inventory['tools']),
                   'highestGlibcSymbol': inventory['highestGlibcSymbol'],
                   'requiredSharedLibraries': {k: len(v) for k,v in inventory['libraries'].items()},
                   'releaseBaselinePassed': True, 'hostedLoaderCheckPassed': True},
       'a65lodReplay': {'receipt': 'a65lod-release-sdk-a10a6085.json',
                       'sha256': digest(WORK / 'a65lod-release-sdk-a10a6085.json'),
                       'passed': 57, 'valid': 18, 'refusalsPreservingOutput': 39},
       'aslodReplay': {'receipt': aslod_path.name, 'sha256': digest(aslod_path),
                       'passed': 139, 'valid': 51, 'refusalsPreservingOutput': 87,
                       'truncatedInputRefusalRemovingPartialOutput': 1,
                       'converterSha256': aslod['converter_sha256']['aslod'],
                       'sourceHashes': aslod['source_sha256']},
       'scope': 'Actual downloaded Linux SDK from frozen-candidate release rehearsal only. No tag or publication is qualified by this Linux-only checkpoint. Complete release rehearsal assets, other native hosts, Wasm and staging remain separately required.',
       'verifierSha256': digest(Path(__file__))}
(WORK / 'release-linux-sdk-a10a6085.json').write_text(json.dumps(out, indent=2) + '\n')
(WORK / 'release-linux-sdk-a10a6085-reports.json.gz').write_bytes(gzip.compress(json.dumps(raw, indent=2).encode(), mtime=0))
print(json.dumps(out, indent=2))
