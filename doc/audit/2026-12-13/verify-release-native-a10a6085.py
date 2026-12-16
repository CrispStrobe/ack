#!/usr/bin/env python3
"""Independently verify the remaining native rc1 rehearsal artifacts.

This checks archived bytes and original native CI observations on Linux. It
does not execute foreign-host binaries or qualify the Windows installer by
installation. The frozen source, workflow and artifact IDs are intentional.
"""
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
import zipfile

REV = 'a10a60854d286d69be0cd4cef9a474de8de422db'
TREE = '9834a041f4f6713aec88b85035db3b198db9319f'
RUN = 49099645387
VERSION = '0.1.0-rc.1'
ARTIFACTS = {'x86_64-release': 16674835174, 'x86_64-check': 16674232563,
             'windows-release': 16674172271, 'targets-windows': 16674072063,
             'targets-macos': 16675190228}

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', required=True, type=Path)
parser.add_argument('--work', required=True, type=Path)
parser.add_argument('--prior', required=True, type=Path)
args = parser.parse_args()
ROOT, WORK, PRIOR = args.repo.resolve(), args.work.resolve(), args.prior.resolve()

def sha(content):
    return hashlib.sha256(content).hexdigest()

def digest(path):
    return sha(path.read_bytes())

def load(path):
    return json.loads(path.read_bytes())

def source(path):
    return subprocess.check_output(['git', 'show', REV + ':' + path], cwd=ROOT)

def inventory(root):
    return {p.relative_to(root).as_posix(): digest(p) for p in sorted(root.rglob('*')) if p.is_file()}

assert subprocess.check_output(['git', 'rev-parse', REV + '^{tree}'], cwd=ROOT, text=True).strip() == TREE
subprocess.run(['git', 'merge-base', '--is-ancestor', REV, 'origin/main'], cwd=ROOT, check=True)
assert b'#define ACK_VERSION "0.1.0-rc.1"' in source('util/ack/version.h')
metadata = load(WORK / 'github-metadata.json')
artifacts = {x['id']: x for x in metadata['artifacts']}
jobs = {j['name']: j for j in metadata['jobs']}
for job in ('build-macos (x86_64)', 'build-windows', 'targets / macos-targets', 'targets / windows-targets'):
    assert jobs[job]['status'] == 'completed' and jobs[job]['conclusion'] == 'success'
downloads = {}
for stem, aid in ARTIFACTS.items():
    info = load(WORK / (stem + '-artifact.json'))
    original = artifacts[aid]
    path = WORK / info['name']
    assert info['id'] == aid and info['revision'] == REV
    assert original['workflow_run']['head_sha'] == REV and original['workflow_run']['id'] == RUN
    assert path.stat().st_size == info['bytes'] == original['size_in_bytes']
    assert digest(path) == info['sha256'] and original['digest'] == 'sha256:' + info['sha256']
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names))
        for name in names:
            member = Path(name)
            assert not member.is_absolute() and '..' not in member.parts
            if not name.endswith('/'):
                assert archive.read(name) == (WORK / stem / name).read_bytes()
    downloads[stem] = {**info, 'apiDigestVerified': True, 'extractedFilesVerified': True}

pinned = WORK / 'pinned-source'
for path in ('scripts/verify-native-package.py', 'tests/win32/pe-extent.py'):
    dest = pinned / path
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(source(path))
package_verifier = runpy.run_path(str(pinned / 'scripts/verify-native-package.py'))
mac_manifest_path = next((WORK / 'x86_64-release').glob('*.manifest.json'))
windows_manifest_path = next((WORK / 'windows-release').glob('*.manifest.json'))
identities = {}
for host, path in (('darwin-x86_64', mac_manifest_path), ('windows-x86_64', windows_manifest_path)):
    manifest = load(path)
    assert manifest['sourceTree'] == TREE and manifest['version'] == REV
    assert manifest['sourceCommitTime'] == subprocess.check_output(['git', 'show', '-s', '--format=%cI', REV], cwd=ROOT, text=True).strip()
    identities[host] = package_verifier['verify'](path, REV, host)
raw_mac = {p.name: load(p) for p in (WORK / 'x86_64-check').glob('*.json')}
mac = raw_mac['summary.json']
assert mac['success'] and mac['stagingHidden'] and mac['stagingRestored']
assert mac['revision'] == REV and mac['sourceTree'] == TREE
assert mac['archiveSha256'] == identities['darwin-x86_64']['sha256']
assert mac['manifestSha256'] == digest(mac_manifest_path)
assert mac['driver']['version'] == VERSION and mac['driver']['host'] == 'darwin-x86_64'
assert mac['driver']['stdout'] == 'ack (Amsterdam Compiler Kit, CrispStrobe fork) ' + VERSION + '\n'
rows = []
with tarfile.open(mac_manifest_path.parent / identities['darwin-x86_64']['artifact']) as archive:
    members = archive.getmembers()
    assert len({m.name for m in members}) == len(members)
    for member in members:
        path = Path(member.name)
        assert path.parts[0] == 'ack' and '..' not in path.parts
        name = path.relative_to('ack').as_posix()
        if member.issym():
            rows.append([name, 'symlink', member.linkname])
        elif member.isfile():
            with archive.extractfile(member) as stream:
                content = stream.read()
            rows.append([name, member.mode & 0o777, sha(content)])
            if name == 'bin/ack':
                assert sha(content) == mac['driver']['sha256']
                assert content[:4] == b'\xcf\xfa\xed\xfe'
                assert struct.unpack_from('<I', content, 4)[0] == 16777223
            if name == 'lib/ack/em_int':
                assert all(x['sha256'] == sha(content) for x in mac['runners'].values())
        else:
            assert member.isdir()
rows.sort(key=lambda row: row[0])
installation = {'fileCount': len(rows), 'sha256': sha(json.dumps(rows, separators=(',', ':')).encode())}
assert installation == mac['compilerInstallation'] and len(rows) == 927
assert set(mac['sources']) == {'c', 'p', 'mod', 'bas'}
for suffix, fixture in mac['sources'].items():
    assert fixture['sha256'] == sha(source('examples/brickwright/smoke.' + suffix))
expected_cells = {(model, suffix, optimization) for model in ('em22', 'em44')
                  for suffix in ('c', 'p', 'mod', 'bas') for optimization in ('default', 'O6')}
observed_cells = set()
for check in mac['checks']:
    assert check['optimization'] in ([], ['-O6'])
    optimization = 'O6' if check['optimization'] else 'default'
    cell = (check['platform'], check['languageSuffix'], optimization)
    assert cell not in observed_cells
    observed_cells.add(cell)
    name = '-'.join(cell)
    assert check['success'] and check['compileReturncode'] == 0
    assert check['stage'] == 'executed-output-checked' and check['executionReturncode'] == 0
    assert check['actualStdout'] == 'ACK smoke ok\n' and not check['actualStderr']
    for action in ('compile', 'execute'):
        log = raw_mac[name + '-' + action + '.json']
        assert log['returncode'] == 0 and not log['timedOut']
    assert raw_mac[name + '-execute.json']['stdout'] == 'ACK smoke ok\n'
    assert not raw_mac[name + '-execute.json']['stderr']
assert observed_cells == expected_cells and len(mac['checks']) == 16

target_macos_dir = WORK / 'targets-macos'
target_macos_path = target_macos_dir / '.obj/target-matrix/receipt.json'
target_macos = load(target_macos_path)
assert target_macos['schema'] == 'ack-target-matrix/1'
counts = {status: sum(x['status'] == status for x in target_macos['platforms']) for status in ('PASS', 'FAIL', 'SKIP')}
assert counts == target_macos['counts'] == {'PASS': 4, 'FAIL': 0, 'SKIP': 1}
assert {x['name'] for x in target_macos['platforms'] if x['status'] == 'PASS'} == {'em22', 'em24', 'em44', 'pc86-z80bench'}
assert [(x['name'], x['detail']) for x in target_macos['platforms'] if x['status'] == 'SKIP'] == [('cpm', 'qualified on linux only (this host is darwin)')]
target_text = (target_macos_dir / 'target-matrix.txt').read_text()
assert '4 passed, 0 failed, 1 skipped' in target_text

windows_dir = WORK / 'targets-windows'
names = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', REV, 'tests/win32'], cwd=ROOT, text=True).splitlines()
sources = [name for name in names if name.startswith('tests/win32/programs/') and Path(name).suffix in ('.c', '.p', '.mod')]
assert len(sources) == 13
expected_names = {Path(p).stem for p in sources}
assert {p.stem for p in (windows_dir / 'win32').glob('*.exe')} == expected_names
cases = []
for path in sources:
    name = Path(path).stem
    case = {'name': name, 'sourceSha256': sha(source(path)), 'binarySha256': digest(windows_dir / 'win32' / (name + '.exe'))}
    for suffix in ('out', 'err', 'status'):
        expected_path = 'tests/win32/expected/' + name + '.' + suffix
        expected = source(expected_path) if expected_path in names else (b'0\n' if suffix == 'status' else b'')
        assert (windows_dir / 'reference' / (name + '.' + suffix)).read_bytes() == expected
        assert (windows_dir / 'win32' / (name + '.' + suffix)).read_bytes() == expected
        case[suffix] = expected.decode()
    cases.append(case)
checker = pinned / 'tests/win32/pe-extent.py'
pe_result = subprocess.run(['python3', str(checker)] + [str(p) for p in sorted((windows_dir / 'win32').glob('*.exe'))], capture_output=True, text=True, timeout=30)
assert pe_result.returncode == 0 and not pe_result.stdout and not pe_result.stderr

prior_path = PRIOR / 'reports/release-rehearsal-a10a6085-checkpoint.json'
prior = load(prior_path)
assert prior_path.read_bytes() == (ROOT / 'doc/audit/2026-12-13/release-rehearsal-a10a6085-checkpoint.json').read_bytes()
assert prior['source']['revision'] == REV and prior['source']['tree'] == TREE
assert prior['verified']['linuxSdk']['installedEntries'] == 928
assert prior['verified']['linuxSdk']['a65lodCases'] == 57 and prior['verified']['linuxSdk']['aslodCases'] == 139
assert prior['verified']['appleSiliconSdk']['installation']['fileCount'] == 927
for stem in ('linux-release', 'linux-check', 'arm64-release', 'arm64-check', 'targets-linux'):
    info = prior['downloads'][stem]
    original = artifacts[info['id']]
    original_path = PRIOR / info['name']
    assert original['workflow_run']['head_sha'] == REV and original['workflow_run']['id'] == RUN
    assert original_path.stat().st_size == original['size_in_bytes'] == info['bytes']
    assert original['digest'] == 'sha256:' + digest(original_path) == 'sha256:' + info['sha256']

limits = [
    'No Mac or Windows executables were run by this Linux audit; original native CI observations were checked against archive and source identities.',
    'Windows installer identity, size and digest are verified. No installed-Windows-SDK inventory or post-install relocation claim is made.',
    'The 13 Windows PE32 executions come from the separate target-matrix build of the same source, not from an installation of the setup.exe payload.',
    'Mac smoke-image hashes are retained CI observations; those images are not included in the relocation-check artifact and were not reconstructed here.',
    'Linux and Apple Silicon qualification is reused from the identical previously audited artifact bytes; it was not rerun by this audit.',
    'Packages remain unsigned; frozen candidate a10a6085 excludes later main changes #352 and #353.',
]
summary = {
    'schemaVersion': 1, 'verifiedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'status': 'passed', 'source': {'revision': REV, 'tree': TREE, 'driverVersion': VERSION},
    'workflow': {'id': RUN, 'url': 'https://github.com/CrispStrobe/ack/actions/runs/' + str(RUN)},
    'scope': 'Completes native artifact and target receipt audit for the frozen rc1 rehearsal, supplementing the earlier Linux/Apple Silicon audit. No tag or release is published.',
    'artifactDownloads': downloads,
    'nativePackages': identities,
    'intelMacRelocation': {'jobId': jobs['build-macos (x86_64)']['id'], 'summarySha256': digest(WORK / 'x86_64-check/summary.json'),
                           'driver': mac['driver'], 'installation': installation, 'stagingHidden': True, 'stagingRestored': True,
                           'outputCheckedExecutions': 16, 'cells': sorted([list(x) for x in expected_cells]),
                           'rawLogSha256': inventory(WORK / 'x86_64-check')},
    'macosTargets': {'jobId': jobs['targets / macos-targets']['id'], 'counts': counts,
                    'receiptSha256': digest(target_macos_path), 'matrixTextSha256': digest(target_macos_dir / 'target-matrix.txt'),
                    'passed': ['em22', 'em24', 'em44', 'pc86-z80bench'], 'skipped': {'cpm': 'qualified on linux only (this host is darwin)'}},
    'windowsTargets': {'jobId': jobs['targets / windows-targets']['id'], 'programCount': 13,
                       'sourceExpectedOutputsMatch': True, 'pe32StructureChecksPassed': True, 'cases': cases,
                       'checkerSha256': digest(checker), 'artifactFilesSha256': inventory(windows_dir)},
    'reusedPriorQualification': {'receipt': prior_path.name, 'sha256': digest(prior_path),
                                 'downloadedZipDigestsRechecked': True,
                                 'linux': prior['verified']['linuxSdk'],
                                 'appleSilicon': prior['verified']['appleSiliconSdk'],
                                 'linuxTargets': prior['verified']['linuxTargets']},
    'limits': limits, 'verifier': {'filename': Path(__file__).name, 'sha256': digest(Path(__file__)),
                                  'sourceScripts': {str(p.relative_to(pinned)): digest(p) for p in pinned.rglob('*.py')}},
}
raw = {'github': metadata, 'intelMacRelocationReports': raw_mac,
       'macosTargetReceipt': target_macos, 'macosTargetText': target_text,
       'windowsTargetCases': cases, 'priorReceipt': prior}
out = WORK / 'reports'
out.mkdir(exist_ok=True)
raw_path = out / 'release-native-a10a6085-complete-reports.json.gz'
raw_bytes = json.dumps(raw, indent=2).encode() + b'\n'
raw_path.write_bytes(gzip.compress(raw_bytes, mtime=0))
summary['rawReports'] = {'filename': raw_path.name, 'bytes': raw_path.stat().st_size,
                         'sha256': digest(raw_path), 'uncompressedSha256': sha(raw_bytes)}
out_path = out / 'release-native-a10a6085-complete.json'
out_path.write_text(json.dumps(summary, indent=2) + '\n')
print(json.dumps({'status': 'passed', 'intelMacInstalledEntries': 927, 'intelMacNativeExecutions': 16,
                  'macosTargets': counts, 'windowsNativePrograms': 13,
                  'windowsInstallerIdentityVerified': True, 'report': str(out_path)}, indent=2))
