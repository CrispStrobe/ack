#!/usr/bin/env python3
"""Audit the original CFI/CFU Linux SDK and replay its installed tools, with no build.

Use the exact clean source checkout, original sdk.zip, package-check.zip and
em64-ci.zip, github-metadata.json, and the independent CFI/CFU native verifier.
Only safe reports are retained. Core bodies are excluded and transient ZIPs
are deleted after successful audit. A repeat can use the hashed safe extracts.
"""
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

REV = '5438a910a1ca77b0804aff93deb82351a95cc7e6'
TREE = '0b593fd567e4838c912b55fb74fe3bb1d698533d'
RUN = 49227376835
SOURCE_HASH = '4aadb5bae52691a97d5da90e771ce40d42c32ef83e1cb7c83973fdc933fb9a03'

def require(condition, message):
    if not condition:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def digest(path):
    return sha(path.read_bytes())

def canonical(value):
    return sha(json.dumps(value, sort_keys=True, separators=(',', ':')).encode())

def load(path):
    return json.loads(path.read_bytes())

def write(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')

def extract(work, stem, artifact):
    payload, output = work / (stem + '.zip'), work / stem
    record_path = work / (stem + '-extraction.json')
    require(artifact['workflow_run']['id'] == RUN and artifact['workflow_run']['head_sha'] == REV,
            stem + ' artifact provenance')
    if not payload.exists():
        prior = load(record_path)
        require(prior['artifact'] == artifact, stem + ' extraction identity')
        record = prior['extraction']
        require(record['originalZipBytes'] == artifact['size_in_bytes'] and
                'sha256:' + record['originalZipSha256'] == artifact['digest'], stem + ' recorded ZIP identity')
        require(set(record['extractedFiles']) == {p.relative_to(output).as_posix() for p in output.rglob('*') if p.is_file()},
                stem + ' extraction members')
        for name, expected in record['extractedFiles'].items():
            require(digest(output / name) == expected, stem + ' extracted file ' + name)
        return output, record
    require(payload.stat().st_size == artifact['size_in_bytes'] and
            'sha256:' + digest(payload) == artifact['digest'], stem + ' original ZIP integrity')
    output.mkdir(exist_ok=True)
    extracted, omitted = {}, []
    with zipfile.ZipFile(payload) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)), stem + ' duplicate ZIP members')
        for name in names:
            path = Path(name)
            require(not path.is_absolute() and '..' not in path.parts, stem + ' ZIP member path')
            if name.endswith('/'):
                continue
            if path.name == 'int.core':
                omitted.append(name)
                continue
            if stem == 'em64-ci' and not name.startswith('em-float-int/'):
                continue
            data = archive.read(name)
            target = output / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            require(target.read_bytes() == data, stem + ' extracted bytes')
            extracted[name] = sha(data)
    record = {'extractedFiles': extracted, 'coreOmissions': omitted,
              'originalZipBytes': payload.stat().st_size, 'originalZipSha256': digest(payload),
              'selection': 'CFI/CFU subtree only' if stem == 'em64-ci' else 'all safe files'}
    write(record_path, {'artifact': artifact, 'extraction': record})
    return output, record

def inventory(root):
    result = []
    for path in sorted(root.rglob('*')):
        name = path.relative_to(root).as_posix()
        if path.is_symlink():
            result.append([name, 'symlink', str(path.readlink())])
        elif path.is_file():
            result.append([name, path.stat().st_mode & 0o777, digest(path)])
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', required=True, type=Path)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--native-verifier', required=True, type=Path)
    parser.add_argument('--native-report', action='append', default=[], type=Path)
    args = parser.parse_args()
    root, work = args.source_root.resolve(), args.work.resolve()
    def git(*arguments):
        return subprocess.check_output(['git', *arguments], cwd=root, text=True).strip()
    require(git('rev-parse', 'HEAD') == REV and git('rev-parse', 'HEAD^{tree}') == TREE, 'wrong source checkout')
    source_module = runpy.run_path(str(root / 'scripts/brickwright_provenance.py'))
    source = source_module['source_metadata'](root, excluded_paths=('.obj', '.ninja_log', 'compile_commands.json', 'bdos.img'))
    require(not source['dirty'] and not source['changedPaths'] and source['sha256'] == SOURCE_HASH,
            'dirty or mismatched source inventory')
    source_inventory = {'revision': REV, 'tree': TREE, 'sha256': SOURCE_HASH,
                        'fileCount': len(source['files']), 'files': source['files']}
    inventory_path = work / 'em-float-int-source-tree-inventory.json.gz'
    inventory_path.write_bytes(gzip.compress((json.dumps(source_inventory, indent=2) + '\n').encode(), mtime=0))
    source.pop('files')
    metadata = load(work / 'github-metadata.json')
    workflow = metadata['workflow']
    require(workflow['id'] == RUN and workflow['head_sha'] == REV and workflow['event'] == 'push'
            and workflow['status'] == 'completed' and workflow['conclusion'] == 'success', 'full push gate')
    job = next(j for j in metadata['jobs'] if j['name'] == 'build-linux')
    require(job['run_id'] == RUN and job['status'] == 'completed' and job['conclusion'] == 'success', 'full Linux job')
    require(all(s['status'] == 'completed' and s['conclusion'] == 'success' for s in job['steps']), 'full Linux steps')
    required = {'Check exact64 EM constants and comparisons', 'Preserve exact64 EM evidence',
                'Package the Linux compiler', 'Verify the native Linux package identity offline',
                'Qualify the extracted Linux package', 'Upload package qualification diagnostics',
                'Upload Linux compiler and source manifest'}
    require(required <= {s['name'] for s in job['steps']}, 'missing full Linux qualification step')
    require(set(metadata['artifacts']) == {'sdk', 'package-check', 'em64-ci'}, 'artifact cohort')
    directories, extraction = {}, {}
    for stem, artifact in metadata['artifacts'].items():
        directories[stem], extraction[stem] = extract(work, stem, artifact)
    manifest_path = directories['sdk'] / ('ack-' + REV + '-linux-x86_64.manifest.json')
    manifest = load(manifest_path)
    require(manifest['sourceTree'] == TREE and manifest['version'] == REV and
            manifest['sourceCommitTime'] == git('show', '-s', '--format=%cI', REV), 'package source')
    verifier = runpy.run_path(str(root / 'scripts/verify-native-package.py'))
    identity = verifier['verify'](manifest_path, REV, 'linux-x86_64')
    archive_path = manifest_path.parent / identity['artifact']
    summary_path = directories['package-check'] / 'summary.json'
    summary = load(summary_path)
    require(summary['success'] and summary['stagingHidden'] and summary['stagingRestored'] and
            summary['revision'] == REV and summary['sourceTree'] == TREE and
            summary['archiveSha256'] == identity['sha256'] and summary['manifestSha256'] == digest(manifest_path),
            'relocation identity')
    installation = []
    with tarfile.open(archive_path) as archive:
        members = archive.getmembers()
        require(len({m.name for m in members}) == len(members), 'duplicate SDK archive paths')
        for member in members:
            path = Path(member.name)
            require(path.parts[0] == 'ack' and '..' not in path.parts, 'SDK archive path')
            name = path.relative_to('ack').as_posix()
            if member.issym():
                installation.append([name, 'symlink', member.linkname])
            elif member.isfile():
                with archive.extractfile(member) as stream:
                    installation.append([name, member.mode & 0o777, sha(stream.read())])
            else:
                require(member.isdir(), 'SDK archive member type')
        sdk_parent = work / 'installed'
        sdk_parent.mkdir(exist_ok=True)
        archive.extractall(sdk_parent, filter='data')
    installation.sort(key=lambda row: row[0])
    installation_identity = {'fileCount': len(installation),
                             'sha256': sha(json.dumps(installation, separators=(',', ':')).encode())}
    require(installation_identity['fileCount'] == 928 and summary['compilerInstallation'] == installation_identity,
            'SDK installation identity')
    sdk = sdk_parent / 'ack'
    require(inventory(sdk) == installation, 'SDK extracted file bytes or modes')
    require(load(sdk / 'SOURCE.json') == {k: v for k, v in manifest.items() if k != 'artifact'}, 'SDK embedded source')
    require(summary['driver']['sha256'] == digest(sdk / 'bin/ack'), 'relocated driver identity')
    logs = {p.name: load(p) for p in summary_path.parent.glob('*.json')}
    for suffix, fixture in summary['sources'].items():
        require(fixture['sha256'] == digest(root / ('examples/brickwright/smoke.' + suffix)), 'relocation source fixture')
    executions = 0
    for check in summary['checks']:
        name = check['platform'] + '-' + check['languageSuffix'] + '-' + ('O6' if check['optimization'] else 'default')
        compiled = logs[name + '-compile.json']
        require(check['success'] and check['compileReturncode'] == compiled['returncode'] == 0
                and not compiled['timedOut'], 'relocated compiler ' + name)
        if check['stage'] == 'executed-output-checked':
            execution = logs[name + '-execute.json']
            require(check['executionReturncode'] == execution['returncode'] == 0 and
                    check['actualStdout'] == execution['stdout'] == 'ACK smoke ok\n' and
                    not check['actualStderr'] and not execution['stderr'] and not execution['timedOut'],
                    'relocated execution ' + name)
            executions += 1
        else:
            require(check['stage'] == 'linked' and check['platform'] in ('cpm', 'msdos86'), 'relocated link-only platform')
    require(len(summary['checks']) == 32 and executions == 16, 'relocation coverage')
    runtime = runpy.run_path(str(root / 'scripts/linux_runtime.py'))
    requirements = runtime['inventory'](sdk)
    require(requirements == manifest['linuxRuntime'] == summary['linuxRuntime'], 'runtime inventory')
    runtime['check_release_baseline'](requirements)
    require(len(requirements['tools']) == 104 and requirements['highestGlibcSymbol'] == 'GLIBC_2.34', 'runtime baseline')
    require(logs['linux-runtime.json']['returncode'] == 0 and not logs['linux-runtime.json']['stderr'] and
            logs['linux-runtime.json']['stdout'] == 'Linux runtime check passed for 104 SDK tools\n', 'original loader check')
    version = subprocess.run([sdk / 'bin/ack', '--version'], capture_output=True, text=True, timeout=30)
    require(version.returncode == 0 and not version.stderr and version.stdout == summary['driver']['stdout'], 'SDK driver version')
    replay_dir, process_path = work / 'installed-replay', work / 'installed-replay-process.json'
    report_path = replay_dir / 'qualification.json'
    if not report_path.exists():
        argv = [sys.executable, str(root / 'tests/wide-integers/em-float-int.py'),
                '--staging', str(sdk), '--output', str(replay_dir)]
        proc = subprocess.run(argv, cwd=root, capture_output=True, text=True, timeout=300)
        write(process_path, {'command': argv, 'returncode': proc.returncode, 'stdout': proc.stdout, 'stderr': proc.stderr})
    process = load(process_path)
    require(process['returncode'] == 0, 'SDK CFI/CFU replay failed: ' + str(process))
    installed = load(report_path)
    hosted_path = directories['em64-ci'] / 'em-float-int/qualification.json'
    hosted = load(hosted_path)
    for report in (installed, hosted):
        require(report['status'] == 'passed' and report['sourceAtEnd'] == report['sourceCheckout'] == source, 'CFI/CFU source identity')
        require(len(report['checks']) == len(report['fixtures']) == len(report['runtimeCases']) == 1191 and
                all(check['pass'] for check in report['checks']), 'CFI/CFU coverage')
        names = {Path(name).name for name in report['tools']}
        require(len(report['tools']) == len(names) == 6 and
                names == {'em_encode', 'em_decode', 'em_opt', 'em_opt2', 'em_ass', 'em_int'}, 'CFI/CFU tool cohort')
        for name, expected in report['tools'].items():
            require(digest(sdk / 'lib/ack' / Path(name).name) == expected, 'CFI/CFU actual SDK tool identity')
    for field in ('fixtures', 'oracles', 'oracleAnchors', 'runtimeCases'):
        require(installed[field] == hosted[field], 'SDK and hosted CFI/CFU disagree: ' + field)
    def outcomes(report, fixture_dir):
        interpreter = next(name for name in report['tools'] if Path(name).name == 'em_int')
        return [{**check, **{field: check[field].replace(interpreter, '<em_int>')
                            .replace(str(fixture_dir) + '/', '<fixtures>/')
                            for field in ('stderr', 'messages')}} for check in report['checks']]
    hosted_tool = next(name for name in hosted['tools'] if Path(name).name == 'em_int')
    hosted_fixture_dir = Path(hosted_tool).parents[3] / 'em-float-int'
    normalized_outcomes = outcomes(installed, replay_dir)
    require(normalized_outcomes == outcomes(hosted, hosted_fixture_dir), 'SDK and hosted CFI/CFU outcomes disagree')
    independent = runpy.run_path(str(args.native_verifier.resolve()))
    verification = {}
    for key, report, directory in (('installed', installed, replay_dir), ('hosted', hosted, hosted_path.parent)):
        verification[key] = independent['verify_report'](report, lambda name: (directory / name).read_bytes(), baseline=False)
    native_comparisons = {}
    for path in args.native_report:
        report = load(path)
        require(report['status'] == 'passed' and report['sourceCheckout']['sha256'] == SOURCE_HASH and
                report['sourceCheckout'] == report['sourceAtEnd'], 'native report source identity')
        current = report['fixtures']
        require(current == installed['fixtures'], 'native CFI/CFU fixture disagreement')
        for field in ('oracles', 'oracleAnchors', 'runtimeCases'):
            require(report[field] == installed[field], 'native CFI/CFU disagreement: ' + field)
        native_comparisons[str(path)] = {'reportSha256': digest(path), 'fixtures': len(current),
                                       'runtimeCases': len(report['runtimeCases']),
                                       'fixtureOracleAndContractIdentitiesMatch': True}
    require(not list(work.rglob('int.core')), 'unexpected retained core body')
    raw = {'github': metadata, 'manifest': manifest, 'originalRelocation': logs,
           'hostedFloatInt': hosted, 'installedFloatInt': installed, 'installedReplayProcess': process,
           'extraction': extraction, 'installationInventory': installation, 'independentVerification': verification}
    raw_bytes = (json.dumps(raw, indent=2) + '\n').encode()
    raw_path = work / 'em-float-int-installed-sdk-reports.json.gz'
    raw_path.write_bytes(gzip.compress(raw_bytes, mtime=0))
    audit = {'schemaVersion': 1, 'status': 'passed', 'verifiedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(),
             'source': {'revision': REV, 'tree': TREE, 'canonicalInventorySha256': SOURCE_HASH,
                        'inventoryFiles': source_inventory['fileCount'], 'inventoryGzipSha256': digest(inventory_path)},
             'workflow': {k: workflow[k] for k in ('id', 'name', 'head_sha', 'head_branch', 'status', 'conclusion', 'event', 'html_url')},
             'fullPushGate': {'jobId': job['id'], 'totalSteps': len(job['steps']),
                              'successfulSteps': sum(s['conclusion'] == 'success' for s in job['steps'])},
             'artifactDownloads': {key: {'id': a['id'], 'name': a['name'], 'bytes': a['size_in_bytes'],
                                         'sha256': a['digest'].removeprefix('sha256:')} for key, a in metadata['artifacts'].items()},
             'originalArtifactDigestsAndExtractedBytesVerified': True,
             'package': {**identity, 'manifestSha256': digest(manifest_path), 'installationIdentity': installation_identity,
                         'actualInventoryMatches': True, 'embeddedSourceMatches': True},
             'runtime': {'actualInventoryMatchesManifest': True, 'releaseBaselinePassed': True,
                         'toolCount': len(requirements['tools']), 'highestGlibcSymbol': requirements['highestGlibcSymbol'],
                         'originalHostedLoaderCheckPassed': True},
             'relocation': {'linkedPrograms': 32, 'outputCheckedExecutions': 16, 'stagingHidden': True, 'stagingRestored': True},
             'floatInteger': {**verification['installed'], 'allHostedSourceCompactAndImageHashesMatchFreshInstalled': True,
                     'hostedOraclesAndExpectedRuntimeResultsMatchFreshInstalled': True,
                     'allSixHostedToolsMatchActualInstalledSdk': True, 'localSource': source,
                     'canonicalFixturesSha256': canonical(installed['fixtures']), 'canonicalOraclesSha256': canonical(installed['oracles']),
                     'canonicalRuntimeContractsSha256': canonical(installed['runtimeCases']),
                     'normalizedOutcomesSha256': canonical(normalized_outcomes),
                     'outcomeNormalization': 'Only the recorded interpreter path and fixture-directory prefix in diagnostics are replaced.',
                     'hostedReportSha256': digest(hosted_path), 'freshInstalledReportSha256': digest(report_path),
                     'independentVerifierSha256': digest(args.native_verifier.resolve()), 'nativeComparisons': native_comparisons},
             'retainedReports': {'filename': raw_path.name, 'bytes': raw_path.stat().st_size,
                                 'sha256': digest(raw_path), 'uncompressedSha256': sha(raw_bytes)},
             'verifierSha256': digest(Path(__file__)),
             'scope': 'Original downloaded full-push Linux SDK, all installed file bytes/modes, original relocation/runtime receipts, and fresh installed CFI/CFU replay without rebuilding. Native long32/long64 and public Node/browser audits are separate. No foreign-host execution, hardware execution, or SDK version-tag publication is established here.'}
    write(work / 'em-float-int-installed-sdk.json', audit)
    for stem in metadata['artifacts']:
        (work / (stem + '.zip')).unlink(missing_ok=True)
    print(json.dumps(audit, indent=2))

if __name__ == '__main__':
    main()
