#!/usr/bin/env python3
"""Audit the downloaded integrated SDK rehearsal at its immutable revision."""
import argparse
import datetime
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import runpy
import struct
import subprocess
import tarfile
import zipfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', type=Path, required=True)
parser.add_argument('--work', type=Path, required=True)
parser.add_argument('--revision', required=True)
parser.add_argument('--package-version')
parser.add_argument('--basename', default='release-rehearsal-audit')
parser.add_argument('--observed-failure-file', type=Path, action='append', default=[],
                    help='Retain a source/package-bound failure observed outside the package gate')
parser.add_argument('--publication-blocker', action='append', default=[],
                    help='Retain a release-selection blocker separately from package verification')
args = parser.parse_args()
ROOT = args.repo.resolve()
WORK = args.work.resolve()
FILES = WORK / 'staged/files'
REV = args.revision
LOCAL_REV = REV
TREE = subprocess.check_output(['git', 'rev-parse', REV + '^{tree}'], cwd=ROOT, text=True).strip()
PACKAGE_VERSION = args.package_version or REV
VERSION = re.search(r'^#define ACK_VERSION "([^"\n]+)"$',
                    subprocess.check_output(['git', 'show', REV + ':util/ack/version.h'], cwd=ROOT, text=True),
                    re.MULTILINE)[1]
EXPECTED_STDOUT = 'ACK smoke ok\n'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def digest(path):
    return sha(path.read_bytes())

def git_source(path):
    return subprocess.check_output(['git', 'show', LOCAL_REV + ':' + path], cwd=ROOT)

def load(path):
    return json.loads(path.read_bytes())

def execute(command, cwd, env):
    try:
        result = subprocess.run(list(map(str, command)), cwd=cwd, env=env,
                                capture_output=True, text=True, timeout=60)
    except OSError as error:
        return {'command': list(map(str, command)), 'returncode': None,
                'stdout': '', 'stderr': str(error), 'osError': error.errno}
    return {'command': list(map(str, command)), 'returncode': result.returncode,
            'stdout': result.stdout, 'stderr': result.stderr}

def verify_targets(pinned, jobs):
    info_path = WORK / 'target-artifacts.json'
    if not info_path.exists():
        return {'status': 'not downloaded; native job conclusions only'}
    artifacts = load(info_path)
    assert {a['stem'] for a in artifacts} == {'targets-linux', 'targets-macos', 'targets-windows'}
    result = {}
    for artifact in artifacts:
        assert artifact['revision'] == REV
        payload = WORK / artifact['name']
        assert payload.stat().st_size == artifact['bytes'] and digest(payload) == artifact['sha256']
        host = artifact['stem'].removeprefix('targets-')
        job = next(j for j in jobs if j['name'] == 'targets / ' + host + '-targets')
        assert job['status'] == 'completed' and job['conclusion'] == 'success'
        directory = WORK / artifact['stem']
        record = {'artifact': artifact, 'jobId': job['id'], 'verified': True}
        if host in ('linux', 'macos'):
            receipt_path = directory / '.obj/target-matrix/receipt.json'
            receipt = load(receipt_path)
            assert receipt['schema'] == 'ack-target-matrix/1'
            counts = {status: sum(x['status'] == status for x in receipt['platforms'])
                      for status in ('PASS', 'FAIL', 'SKIP')}
            assert counts == receipt['counts'] and counts['FAIL'] == 0
            text_path = directory / 'target-matrix.txt'
            assert ('{PASS} passed, {FAIL} failed, {SKIP} skipped'.format(**counts)) in text_path.read_text()
            if host == 'linux':
                assert text_path.read_bytes() == (FILES / 'target-matrix.txt').read_bytes()
            record.update(receipt=receipt, receiptSha256=digest(receipt_path),
                          matrixTextSha256=digest(text_path),
                          scope='Downloaded source-bound matrix receipt and text; individual target programs were run by CI, not replayed here.')
        else:
            names = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', REV,
                                             'tests/win32/programs'], cwd=ROOT, text=True).splitlines()
            sources = [name for name in names if Path(name).suffix in ('.c', '.p', '.mod')]
            assert len(sources) == 13
            expected_files = set(subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', REV,
                                                          'tests/win32/expected'], cwd=ROOT, text=True).splitlines())
            cases = []
            for source in sources:
                name = Path(source).stem
                case = {'name': name, 'sourceSha256': sha(git_source(source)),
                        'binarySha256': digest(directory / 'win32' / (name + '.exe'))}
                for suffix in ('out', 'err', 'status'):
                    expected_path = 'tests/win32/expected/' + name + '.' + suffix
                    expected = git_source(expected_path) if expected_path in expected_files else (b'0\n' if suffix == 'status' else b'')
                    assert (directory / 'reference' / (name + '.' + suffix)).read_bytes() == expected
                    assert (directory / 'win32' / (name + '.' + suffix)).read_bytes() == expected
                    case[suffix] = expected.decode()
                cases.append(case)
            checker = pinned / 'tests/win32/pe-extent.py'
            checker.parent.mkdir(parents=True, exist_ok=True)
            checker.write_bytes(git_source('tests/win32/pe-extent.py'))
            checked = subprocess.run(['python3', str(checker)] +
                                     [str(p) for p in sorted((directory / 'win32').glob('*.exe'))],
                                     capture_output=True, text=True, timeout=30)
            assert checked.returncode == 0
            record.update(cases=cases, count=len(cases),
                          peCheck={'checkerSha256': digest(checker), 'stdout': checked.stdout, 'stderr': checked.stderr},
                          scope='Native Windows observations compared with immutable source expected stdout, stderr and status; 13 PE32 binaries retained and rechecked structurally, not executed on this Linux audit host.')
        result[host] = record
    return result

def main():
    metadata = load(WORK / 'github-metadata.json')
    source_push_ci = load(WORK / 'source-ci.json')
    ccpp_runs = [run for run in source_push_ci if run['name'] == 'C/C++ CI']
    assert ccpp_runs and ccpp_runs[0]['status'] == 'completed' and ccpp_runs[0]['conclusion'] == 'success'
    subprocess.run(['git', 'merge-base', '--is-ancestor', REV, 'origin/main'], cwd=ROOT, check=True)
    assert metadata['workflow']['conclusion'] == 'success'
    assert metadata['workflow']['head_sha'] == REV
    assert subprocess.check_output(['git', 'rev-parse', LOCAL_REV + '^{tree}'], cwd=ROOT, text=True).strip() == TREE
    jobs = metadata['jobs']
    expected_jobs = {'source', 'build-linux', 'build-windows', 'build-macos (x86_64)',
                     'build-macos (arm64)', 'targets / linux-targets', 'targets / windows-targets',
                     'targets / macos-targets', 'wasm / package', 'stage'}
    assert {j['name'] for j in jobs if j['conclusion'] == 'success'} == expected_jobs
    assert all(j['status'] == 'completed' and j['conclusion'] in ('success', 'skipped') for j in jobs)
    artifact_checks = {}
    for stem in ('staged', 'linux-check', 'arm64-check', 'x86_64-check'):
        info = load(WORK / (stem + '-artifact.json'))
        payload = WORK / info['name']
        assert payload.stat().st_size == info['bytes'] and digest(payload) == info['sha256']
        assert any(a['id'] == info['id'] and a['sha256'] == info['sha256'] and a['bytes'] == info['bytes']
                   for a in metadata['artifacts'])
        artifact_checks[stem] = {**info, 'verified': True}

    inventory = {}
    for line in (FILES / 'SHA256SUMS').read_text().splitlines():
        match = re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9._-]+)', line)
        assert match and match[2] not in inventory
        path = FILES / match[2]
        assert path.is_file() and digest(path) == match[1]
        inventory[match[2]] = {'bytes': path.stat().st_size, 'sha256': match[1]}
    assert len(inventory) == 19
    assert set(inventory) | {'SHA256SUMS'} == {p.name for p in FILES.iterdir()}
    assert {'RELEASE-NOTES.md', 'target-matrix.txt'} <= inventory.keys()
    assert not (WORK / 'staged/missing.md').read_bytes()
    sums = subprocess.run(['sha256sum', '--strict', '--check', 'SHA256SUMS'], cwd=FILES,
                           capture_output=True, text=True, check=True)
    assert len(sums.stdout.splitlines()) == 19

    pinned = WORK / 'pinned-source'
    source_paths = ['scripts/verify-native-package.py', 'scripts/stage-release-assets.py',
                    'scripts/linux_runtime.py', 'scripts/check-relocated-package.py',
                    'util/ack/version.h', 'doc/RELEASE-NOTES-' + VERSION + '.md', 'README.md', 'CHANGELOG.md']
    source_paths += ['examples/brickwright/smoke.' + x for x in ('c', 'p', 'mod', 'bas')]
    for name in source_paths:
        path = pinned / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(git_source(name))
    verifier = runpy.run_path(str(pinned / 'scripts/verify-native-package.py'))
    stager = runpy.run_path(str(pinned / 'scripts/stage-release-assets.py'))
    assert stager['release_notes'](PACKAGE_VERSION, REV).encode() == (FILES / 'RELEASE-NOTES.md').read_bytes()
    target_text = (FILES / 'target-matrix.txt').read_text()
    assert '16 passed, 0 failed, 2 skipped' in target_text
    assert 'linuxarm      SKIP' in target_text and 'win32         SKIP' in target_text

    native = {}
    reports = {}
    raw_reports = {}
    for host in ('linux-x86_64', 'darwin-arm64', 'darwin-x86_64', 'windows-x86_64'):
        manifest_path = FILES / ('ack-' + PACKAGE_VERSION + '-' + host + '.manifest.json')
        manifest = load(manifest_path)
        assert manifest['sourceTree'] == TREE and manifest['version'] == PACKAGE_VERSION
        identity = verifier['verify'](manifest_path, REV, host)
        native[host] = identity
        if host == 'windows-x86_64':
            continue
        check_stem = {'linux-x86_64': 'linux-check', 'darwin-arm64': 'arm64-check',
                      'darwin-x86_64': 'x86_64-check'}[host]
        report_dir = WORK / check_stem
        report = load(report_dir / 'summary.json')
        assert report['success'] and report['stagingHidden'] and report['stagingRestored']
        assert report['revision'] == REV and report['sourceTree'] == TREE
        assert report['archiveSha256'] == identity['sha256']
        assert report['manifestSha256'] == digest(manifest_path)
        assert report['driver']['version'] == VERSION and report['driver']['host'] == host
        assert report['driver']['stdout'] == 'ack (Amsterdam Compiler Kit, CrispStrobe fork) ' + VERSION + '\n'
        paths = []
        with tarfile.open(FILES / identity['artifact']) as archive:
            members = archive.getmembers()
            assert len({m.name for m in members}) == len(members)
            for member in members:
                path = Path(member.name)
                assert path.parts[0] == 'ack' and '..' not in path.parts
                name = path.relative_to('ack').as_posix()
                if member.issym():
                    paths.append([name, 'symlink', member.linkname])
                elif member.isfile():
                    with archive.extractfile(member) as stream:
                        payload = stream.read()
                    paths.append([name, member.mode & 0o777, sha(payload)])
                    if name == 'bin/ack':
                        assert sha(payload) == report['driver']['sha256']
                        if host.startswith('darwin-'):
                            assert payload[:4] == b'\xcf\xfa\xed\xfe'
                            assert struct.unpack_from('<I', payload, 4)[0] == {'darwin-arm64': 16777228, 'darwin-x86_64': 16777223}[host]
                    if name == 'lib/ack/em_int' and host.startswith('darwin-'):
                        assert all(r['sha256'] == sha(payload) for r in report['runners'].values())
                else:
                    assert member.isdir()
        paths.sort(key=lambda row: row[0])
        installation = {'fileCount': len(paths), 'sha256': sha(json.dumps(paths, separators=(',', ':')).encode())}
        assert installation == report['compilerInstallation']
        for suffix, source in report['sources'].items():
            assert source['sha256'] == sha(git_source('examples/brickwright/smoke.' + suffix))
        native_logs = {p.name: load(p) for p in report_dir.glob('*.json')}
        raw_reports[host] = native_logs
        executions = 0
        for check in report['checks']:
            name = check['platform'] + '-' + check['languageSuffix'] + '-' + ('O6' if check['optimization'] else 'default')
            assert check['success'] and check['compileReturncode'] == 0
            compile_log = native_logs[name + '-compile.json']
            assert compile_log['returncode'] == 0 and not compile_log['timedOut']
            if check['stage'] == 'executed-output-checked':
                executions += 1
                assert check['executionReturncode'] == 0 and check['actualStdout'] == EXPECTED_STDOUT and not check['actualStderr']
                run_log = native_logs[name + '-execute.json']
                assert run_log['returncode'] == 0 and run_log['stdout'] == EXPECTED_STDOUT
                assert not run_log['stderr'] and not run_log['timedOut']
            else:
                assert check['stage'] == 'linked' and check['platform'] in ('cpm', 'msdos86')
        assert executions == 16
        assert len(report['checks']) == (32 if host == 'linux-x86_64' else 16)
        if host == 'linux-x86_64':
            assert report['linuxRuntime'] == manifest['linuxRuntime']
            assert native_logs['linux-runtime.json']['returncode'] == 0
            assert native_logs['linux-runtime.json']['stdout'] == 'Linux runtime check passed for 104 SDK tools\n'
        reports[host] = {'artifact': artifact_checks[check_stem], 'summarySha256': digest(report_dir / 'summary.json'),
                         'archiveSha256': identity['sha256'], 'manifestSha256': digest(manifest_path),
                         'sourceTree': TREE, 'nativeRunner': report['host'], 'driver': report['driver'],
                         'installationIdentity': installation, 'installationIdentityRecomputedFromArchive': True,
                         'originalStagingHidden': True, 'originalStagingRestored': True, 'fixturesMatchSource': True,
                         'linkedPrograms': len(report['checks']), 'executedPrograms': executions,
                         'checks': report['checks'], 'nativeLogSha256': {p.name: digest(p) for p in sorted(report_dir.glob('*.json'))}}

    wasm = {}
    for suffix in ('wasm', 'external-em-wasm'):
        manifest_path = FILES / ('ack-' + PACKAGE_VERSION + '-' + suffix + '.manifest.json')
        manifest = load(manifest_path)
        assert manifest['source']['revision'] == REV and not manifest['source']['dirty']
        assert manifest['source']['changedPaths'] == []
        archive_path = FILES / ('ack-' + PACKAGE_VERSION + '-' + suffix + '.zip')
        with zipfile.ZipFile(archive_path) as archive:
            assert len(set(archive.namelist())) == len(archive.namelist())
            assert json.loads(archive.read('manifest.json')) == manifest
            for entry in manifest['files']:
                payload = archive.read(entry['path'])
                assert len(payload) == entry['bytes'] and sha(payload) == entry['sha256']
            assert set(archive.namelist()) == {x['path'] for x in manifest['files']} | {'manifest.json'}
        wasm[suffix] = {'source': manifest['source'], 'manifestSha256': digest(manifest_path),
                        'archiveSha256': digest(archive_path), 'verifiedPayloadFiles': len(manifest['files'])}
    receipt = load(FILES / ('ack-' + PACKAGE_VERSION + '-wasm.build-receipt.json'))
    assert receipt['source'] == wasm['wasm']['source']
    assert receipt['archive']['sha256'] == wasm['wasm']['archiveSha256']
    assert receipt['manifestSha256'] == wasm['wasm']['manifestSha256']

    sdk = WORK / 'linux-sdk/ack'
    if not sdk.exists():
        (WORK / 'linux-sdk').mkdir(exist_ok=True)
        with tarfile.open(FILES / native['linux-x86_64']['artifact']) as archive:
            archive.extractall(WORK / 'linux-sdk', filter='data')
    runtime = runpy.run_path(str(pinned / 'scripts/linux_runtime.py'))
    runtime_inventory = runtime['inventory'](sdk)
    assert runtime_inventory == load(sdk / 'SOURCE.json')['linuxRuntime']
    assert runtime_inventory == raw_reports['linux-x86_64']['summary.json']['linuxRuntime']
    runtime['check_release_baseline'](runtime_inventory)
    env = dict(os.environ, ACKDIR=str(sdk), AB_SANDBOX='no')
    local_work = WORK / 'local-replay'
    local_work.mkdir(exist_ok=True)
    version = execute([sdk / 'bin/ack', '--version'], local_work, env)
    assert version['returncode'] == 0 and version['stdout'] == 'ack (Amsterdam Compiler Kit, CrispStrobe fork) ' + VERSION + '\n' and not version['stderr']
    runtime_result = execute([sdk / 'bin/ack-check-runtime'], local_work, env)
    assert runtime_inventory['highestGlibcSymbol'] == 'GLIBC_2.34'
    assert len(runtime_inventory['libraries']['libconfig.so.9']) == 10
    if runtime_result['returncode'] == 0:
        assert runtime_result['stdout'] == 'Linux runtime check passed for 104 SDK tools\n' and not runtime_result['stderr']
        runtime_status = 'passed'
        options = [[], ['-O6']]
    else:
        assert runtime_result['returncode'] == 1 and '10 of 104 tools failed the loader check' in runtime_result['stderr']
        assert runtime_result['stderr'].count('libconfig.so.9: cannot open shared object file') == 10
        assert 'GLIBC_' not in runtime_result['stderr']
        runtime_status = 'declared external libconfig.so.9 absent locally; installed checker detects all ten affected EGO passes'
        options = [[], ['-O1']]
    local_checks = []
    for index, flags in enumerate(options):
        model = 'em44'
        source = local_work / 'smoke.c'
        source.write_bytes(git_source('examples/brickwright/smoke.c'))
        image = local_work / ('smoke-' + str(index) + '.out')
        compiled = execute([sdk / 'bin/ack', '-m' + model, '-ansi', *flags, '-o', image, source], local_work, env)
        assert compiled['returncode'] == 0 and image.is_file(), compiled
        command = [sdk / 'lib/ack/em_int', image]
        executed = execute(command, local_work, env)
        assert executed['returncode'] == 0 and executed['stdout'] == EXPECTED_STDOUT and not executed['stderr']
        local_checks.append({'model': model, 'optimization': flags, 'sourceSha256': digest(source),
                             'imageSha256': digest(image), 'compile': compiled, 'execution': executed})
    local = {'host': platform.platform(), 'sourceRevision': REV, 'driverVersion': version,
             'runtimeInventoryRecomputed': True, 'toolCount': len(runtime_inventory['tools']),
             'highestGlibcSymbol': runtime_inventory['highestGlibcSymbol'],
             'requiredSharedLibraries': {key: len(value) for key, value in runtime_inventory['libraries'].items()},
             'releaseBaselinePassed': True,
             'installedRuntimeChecker': {'sha256': digest(sdk / 'bin/ack-check-runtime'),
                                         'status': runtime_status, 'result': runtime_result},
             'programs': local_checks, 'compiledLocally': 'guest smoke images only; SDK binaries were downloaded, not rebuilt'}
    target_audit = verify_targets(pinned, jobs)
    observed_failures = []
    for path in args.observed_failure_file:
        failure = load(path)
        assert failure['revision'] == REV and failure['sourceTree'] == TREE
        assert failure['packageSha256'] == native['linux-x86_64']['sha256']
        tool = Path(failure['tool'])
        assert not tool.is_absolute() and '..' not in tool.parts
        assert failure['toolSha256'] == digest(sdk / tool)
        observed_failures.append({'filename': path.name, 'sha256': digest(path), 'evidence': failure})
    audit_status = 'package-checks-passed; publication-blocked' if args.publication_blocker or observed_failures else 'passed'
    output = WORK / 'reports'
    output.mkdir(parents=True, exist_ok=True)
    raw_path = output / (args.basename + '-reports.json.gz')
    raw_bytes = json.dumps({'github': metadata, 'hostReports': raw_reports, 'targetAudit': target_audit, 'observedFailures': observed_failures, 'localReplay': local}, indent=2).encode() + b'\n'
    raw_path.write_bytes(gzip.compress(raw_bytes, mtime=0))
    audit = {'schemaVersion': 1, 'verifiedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(),
             'status': audit_status, 'scope': 'Rehearsal at the named immutable source, including staged package identity, all three hosted relocation reports and actual ELF runtime requirements. No tag or release is published by this read-only audit.',
             'workflow': metadata['workflow'], 'source': {'revision': REV, 'tree': TREE, 'driverVersion': VERSION,
                                                        'localContentRevision': LOCAL_REV, 'completeTreeIdentityVerified': True},
             'sourcePushCI': source_push_ci, 'jobsAtVerification': jobs,
             'artifactDownloads': artifact_checks,
             'staged': {'payloadCount': len(inventory), 'checksumInventoryExact': True, 'sha256sumStatus': 'passed',
                        'checksumFileSha256': digest(FILES / 'SHA256SUMS'), 'missingOptionalAssets': [],
                        'releaseNotesMatchSourceRendering': True, 'files': inventory},
             'targetMatrix': {'linux': {'passed': 16, 'failed': 0, 'skipped': 2,
                                       'skips': {'linuxarm': 'mach/arm/tests/run.sh is absent', 'win32': 'wine is absent from Linux runner'}},
                              'nativeWindowsJob': next(j['id'] for j in jobs if j['name'] == 'targets / windows-targets'),
                              'nativeMacOSJob': next(j['id'] for j in jobs if j['name'] == 'targets / macos-targets'),
                              'scope': 'Windows and macOS have independent successful native jobs; the attached text is the Linux subset.'},
             'downloadedTargetReceipts': target_audit, 'observedFailuresOutsidePackageGates': observed_failures,
             'nativePackageIdentities': native, 'relocatedPackageReports': reports,
             'wasmIdentities': wasm, 'localLinuxReplay': local,
             'qualificationReportArchive': {'filename': raw_path.name, 'bytes': raw_path.stat().st_size,
                                            'sha256': digest(raw_path), 'uncompressedSha256': sha(raw_bytes)},
             'verifier': {'sha256': digest(Path(__file__)), 'sourceScripts': {name: sha(git_source(name)) for name in source_paths}},
             'tagEligibility': {'auditedRevision': REV, 'rehearsalPrerequisitesComplete': True,
                                'sourceReachableFromMain': True,
                                'fullPushCcppCIPassed': ccpp_runs[0],
                                'publishedTagOrReleaseByThisAudit': False,
                                'blockers': args.publication_blocker,
                                'packageVerificationOnly': True,
                                'remainingPublicationChecks': ['Tag-triggered build and publication must succeed.', 'Download published assets, verify SHA256SUMS, and execute Linux ack --version.']},
             'limits': ['Mac binaries were executed on their original native CI runners, not in this Linux audit.',
                        'CI smoke-image digests are retained observations; those images are not retained in the package-check artifacts.',
                        'Local smoke replay uses the packaged full EM interpreter. Native Linux/qemu and full positive loader checks are established by the original CI reports. Any missing local libconfig runtime is recorded separately.',
                        'Package identity and checksums are verified; packages and installer remain unsigned.',
                        'This audit qualifies only the named source tree, not subsequent main revisions.']}
    (output / (args.basename + '.json')).write_text(json.dumps(audit, indent=2) + '\n')
    (WORK / 'local-replay.json').write_text(json.dumps(local, indent=2) + '\n')
    print(json.dumps({'status': audit_status, 'payloads': len(inventory), 'nativePackages': len(native),
                      'hostedRelocatedExecutions': sum(x['executedPrograms'] for x in reports.values()),
                      'localSmokeCompilations': len(local_checks), 'localSmokeExecutions': len(local_checks), 'localRuntime': runtime_status,
                      'audit': str(output / (args.basename + '.json'))}, indent=2))

if __name__ == '__main__':
    main()
