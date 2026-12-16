#!/usr/bin/env python3
"""Audit the published aslod head's actual full-CI Linux SDK and receipts."""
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

WORK = Path(__file__).resolve().parent
REPO = WORK.parent / 'ack'
REV = 'a10a60854d286d69be0cd4cef9a474de8de422db'
TREE = '9834a041f4f6713aec88b85035db3b198db9319f'
RUN = 49096412791

def sha(data): return hashlib.sha256(data).hexdigest()
def digest(path): return sha(path.read_bytes())
def load(path): return json.loads(path.read_bytes())
def source(path): return subprocess.check_output(['git', 'show', REV + ':' + path], cwd=REPO)
def canonical_hash(value): return sha(json.dumps(value, sort_keys=True, separators=(',', ':')).encode())

def extract_zip(stem, info):
    payload = WORK / (stem + '.zip')
    assert payload.stat().st_size == info['size_in_bytes']
    assert 'sha256:' + digest(payload) == info['digest']
    assert info['workflow_run']['id'] == RUN and info['workflow_run']['head_sha'] == REV
    output = WORK / stem
    output.mkdir(exist_ok=True)
    with zipfile.ZipFile(payload) as archive:
        names = archive.namelist()
        assert len(set(names)) == len(names)
        assert all(not Path(n).is_absolute() and '..' not in Path(n).parts for n in names)
        archive.extractall(output)
    return output

def verify_boundary(root, pinned, sdk, converter_hash):
    paths = list(root.rglob('i51-memory-limits/qualification.json'))
    assert len(paths) == 1
    path = paths[0]
    work = path.parent
    receipt = load(path)
    assert receipt['passed'] and receipt['sourceRevision'] == REV
    assert receipt['sourceStatus'] == ''
    assert receipt['sourceIdentityAfter'] == {'revision': REV, 'status': ''}
    assert receipt['stagingUnchanged'] and receipt['sourceInputsUnchanged']
    assert receipt['stagingInventorySha256'] == canonical_hash(receipt['stagingSha256'])
    assert receipt['stagingInventoryAfterSha256'] == receipt['stagingInventorySha256']
    assert receipt['stagingSha256']['bin/aslod'] == converter_hash
    generated = {'SOURCE.json', 'share/doc/ack/Copyright', 'share/doc/ack/SOURCE.txt'}
    matched = []
    for name, value in receipt['stagingSha256'].items():
        if name in generated:
            continue
        file = sdk / name
        assert file.is_file() and digest(file) == value, name
        matched.append(name)
    for name, value in receipt['sourceInputSha256'].items():
        data = source(name)
        assert sha(data) == value, name
        target = pinned / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    helpers = runpy.run_path(str(pinned / 'scripts/test-i51-memory-limits.py'))
    assert receipt['mainSourceSha256'] == sha(helpers['MAIN'])
    assert len(receipt['targets']) == 5 and len(receipt['cases']) == 45
    assert {t['target'] for t in receipt['targets']} == set(helpers['TARGETS'])
    limits = {}
    for target in receipt['targets']:
        assert target['passed'] and target['descriptorMatchesSource']
        name = target['target']
        baseline = work / name / 'baseline/program.out'
        assert digest(baseline) == target['baselineArtifactSha256']
        sections, _ = helpers['linked_image'](baseline)
        assert sections == target['baselineSections']
        descriptor = sdk / 'share/ack/descr' / name
        assert digest(descriptor) == target['installedDescriptorSha256']
        assert helpers['converter_limits'](descriptor) == target['converterLimits']
        symbols = {}
        for line in (work / name / 'baseline/symbols.stdout').read_text().splitlines():
            fields = line.split()
            if len(fields) == 4 and fields[3] in ('.stacktop', '.minstack', '.isrtop', 'endbss'):
                assert fields[3] not in symbols
                symbols[fields[3]] = int(fields[0], 16)
        assert symbols == target['linkedSymbols']
        limit = symbols['.stacktop'] - symbols['.minstack']
        assert limit == target['expectedRamLimit'] == target['converterLimits']['ram']
        assert sections[3]['base'] + sections[3]['size'] == symbols['endbss']
        limits[name] = limit
    accepted = refused = 0
    for case in receipt['cases']:
        assert case['passed']
        directory = work / case['target'] / (case['layout'] + '-' + case['boundary'])
        assert (directory / 'main.c').read_bytes() == helpers['MAIN']
        assert digest(directory / 'padding.s') == case['paddingSourceSha256']
        assert digest(directory / 'program.out') == case['linkedArtifactSha256']
        sections, expected = helpers['linked_image'](directory / 'program.out')
        assert sections == case['sections']
        assert len(expected) == case['expectedImageBytes'] and sha(expected) == case['expectedImageSha256']
        end = sections[3]['base'] + sections[3]['size']
        limit = limits[case['target']]
        assert end == case['actualEnd'] == case['expectedEnd']
        assert limit == case['expectedRamLimit']
        assert case['expectedAccepted'] == (case['boundary'] != 'above')
        assert end - limit == {'below': -1, 'at': 0, 'above': 1}[case['boundary']]
        for label, filename in [('driver', 'driver.ihx'), ('converter', 'direct.ihx')]:
            observed = case[label]
            assert observed['passed']
            assert (directory / (label + '.stdout')).read_text() == observed['stdout']
            assert (directory / (label + '.stderr')).read_text() == observed['stderr']
            image = directory / filename
            if case['expectedAccepted']:
                assert observed['exitCode'] == 0 and not observed['stderr'] and not observed['stdout']
                assert observed['outputExists'] and image.exists()
                assert digest(image) == observed['artifactSha256']
                assert helpers['hex_image'](image) == expected
            else:
                assert observed['exitCode'] != 0 and not observed['outputExists'] and not image.exists()
                assert not observed['stdout']
                diagnostic = f'data and bss end at 0x{end:x}; the limit is 0x{limit:x} (RAM below the stack).'
                assert diagnostic in observed['stderr']
        accepted += int(case['expectedAccepted'])
        refused += int(not case['expectedAccepted'])
    assert (accepted, refused) == (30, 15)
    return {'receiptSha256': digest(path), 'targets': 5, 'boundaryCases': 45,
            'acceptedCases': 30, 'refusedCases': 15, 'driverAndDirectConverterChecked': True,
            'installedStagingFileHashesMatched': len(matched), 'sourceInputsVerified': True,
            'caseImagesIndependentlyDecoded': True, 'limits': limits}, receipt

def main():
    metadata = load(WORK / 'github-metadata.json')
    run = metadata['workflow']
    assert run['id'] == RUN and run['head_sha'] == REV and run['event'] == 'push'
    assert subprocess.check_output(['git', 'rev-parse', REV + '^{tree}'], cwd=REPO, text=True).strip() == TREE
    job = next(j for j in metadata['jobs'] if j['name'] == 'build-linux')
    assert job['id'] == 151024340761
    required = {'Installed flat and i51 converter preserves exact bytes and limits',
                'Package the Linux compiler', 'Verify the native Linux package identity offline',
                'Qualify the extracted Linux package'}
    assert required <= {s['name'] for s in job['steps'] if s['conclusion'] == 'success'}
    dirs = {stem: extract_zip(stem, info) for stem, info in metadata['artifacts'].items()}
    pinned = WORK / 'pinned-source'
    source_paths = ['scripts/verify-native-package.py', 'scripts/linux_runtime.py',
                    'scripts/test-aslod.py', 'scripts/test-i51-memory-limits.py',
                    'util/amisc/aslod.c', 'h/out.h', 'util/ack/version.h']
    hashes = {}
    for name in source_paths:
        file = pinned / name
        file.parent.mkdir(parents=True, exist_ok=True)
        data = source(name)
        file.write_bytes(data)
        hashes[name] = sha(data)
    paths = list(dirs['sdk-artifact'].rglob('*.manifest.json'))
    assert len(paths) == 1
    manifest_path = paths[0]
    manifest = load(manifest_path)
    assert manifest['sourceTree'] == TREE and manifest['version'] == REV
    verifier = runpy.run_path(str(pinned / 'scripts/verify-native-package.py'))
    identity = verifier['verify'](manifest_path, REV, 'linux-x86_64')
    archive_path = manifest_path.parent / identity['artifact']
    sdk_parent = WORK / 'installed'
    sdk_parent.mkdir(exist_ok=True)
    with tarfile.open(archive_path) as archive:
        archive.extractall(sdk_parent, filter='data')
    sdk = sdk_parent / 'ack'
    converter_hash = digest(sdk / 'bin/aslod')
    assert converter_hash == manifest['linuxRuntime']['sha256']['bin/aslod']
    assert load(sdk / 'SOURCE.json') == {k:v for k,v in manifest.items() if k != 'artifact'}
    paths = list(dirs['package-check'].rglob('summary.json'))
    assert len(paths) == 1
    summary_path = paths[0]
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
            if member.issym(): installation.append([name, 'symlink', member.linkname])
            elif member.isfile():
                with archive.extractfile(member) as stream: data = stream.read()
                installation.append([name, member.mode & 0o777, sha(data)])
            else: assert member.isdir()
    installation.sort(key=lambda r:r[0])
    installation_identity = {'fileCount': len(installation), 'sha256': sha(json.dumps(installation, separators=(',', ':')).encode())}
    assert summary['compilerInstallation'] == installation_identity
    assert summary['driver']['version'] == '0.1.0-rc.1'
    assert summary['driver']['stdout'] == 'ack (Amsterdam Compiler Kit, CrispStrobe fork) 0.1.0-rc.1\n'
    assert summary['driver']['sha256'] == digest(sdk / 'bin/ack')
    logs = {p.name: load(p) for p in summary_path.parent.glob('*.json')}
    for suffix, fixture in summary['sources'].items():
        assert fixture['sha256'] == sha(source('examples/brickwright/smoke.' + suffix))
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
        else: assert check['stage'] == 'linked' and check['platform'] in ('cpm', 'msdos86')
    assert executions == 16
    runtime = runpy.run_path(str(pinned / 'scripts/linux_runtime.py'))
    inventory = runtime['inventory'](sdk)
    assert inventory == manifest['linuxRuntime'] == summary['linuxRuntime']
    runtime['check_release_baseline'](inventory)
    assert logs['linux-runtime.json']['returncode'] == 0
    assert logs['linux-runtime.json']['stdout'] == f'Linux runtime check passed for {len(inventory["tools"])} SDK tools\n'
    output = WORK / 'aslod-installed-replay.json'
    replay = subprocess.run([sys.executable, str(pinned / 'scripts/test-aslod.py'), '--aslod', str(sdk / 'bin/aslod'), '--output', str(output)], capture_output=True, text=True, timeout=300)
    assert replay.returncode == 0, replay.stderr
    installed = load(output)
    native = load(WORK.parent / 'aslod-fixed-ubsan.json')
    paths = list(dirs['i51-suites'].rglob('aslod-installed.json'))
    assert len(paths) == 1
    hosted = load(paths[0])
    expected_source = {name: hashes[name] for name in ('scripts/test-aslod.py', 'util/amisc/aslod.c', 'h/out.h')}
    for receipt in [installed, hosted, native]:
        assert receipt['count'] == len(receipt['checks']) == 139
        assert receipt['source_unchanged'] and receipt['converter_unchanged']
        assert receipt['source_sha256'] == expected_source
    assert installed['mode'] == hosted['mode'] == 'installed' and native['sanitized']
    assert list(installed['converter_sha256'].values()) == list(hosted['converter_sha256'].values()) == [converter_hash]
    assert installed['checks'] == hosted['checks'] == native['checks']
    cases = installed['checks']
    counts = {'passed': len(cases), 'validImages': sum(c['returncode'] == 0 for c in cases.values()),
              'refusalsPreservingOutput': sum(c.get('output_preserved', False) for c in cases.values()),
              'truncatedInputOutputRemoved': sum(c.get('output_absent', False) for c in cases.values())}
    assert counts == {'passed': 139, 'validImages': 51, 'refusalsPreservingOutput': 87, 'truncatedInputOutputRemoved': 1}
    boundary, boundary_raw = verify_boundary(dirs['i51-suites'], pinned, sdk, converter_hash)
    gate = {'workflowStatus': run['status'], 'workflowConclusion': run['conclusion'],
            'jobId': job['id'], 'jobStatus': job['status'], 'jobConclusion': job['conclusion'],
            'totalSteps': len(job['steps']),
            'successfulStepCount': sum(s['conclusion'] == 'success' for s in job['steps']),
            'steps': job['steps']}
    full_success = run['status'] == job['status'] == 'completed' and run['conclusion'] == job['conclusion'] == 'success'
    if full_success: assert all(s['status'] == 'completed' and s['conclusion'] == 'success' for s in job['steps'])
    raw = {'github': metadata, 'manifest': manifest, 'relocation': logs,
           'installedAslod': installed, 'hostedAslod': hosted, 'nativeUbsan': native,
           'i51Boundaries': boundary_raw, 'localReplayProcess': {'returncode': replay.returncode, 'stdout': replay.stdout, 'stderr': replay.stderr}}
    raw_bytes = json.dumps(raw, indent=2).encode() + b'\n'
    raw_path = WORK / 'aslod-installed-hosted-reports.json.gz'
    raw_path.write_bytes(gzip.compress(raw_bytes, mtime=0))
    audit = {'schemaVersion': 1, 'verifiedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(),
             'status': 'passed' if full_success else 'artifact-checks-passed; full-push-gate-pending',
             'source': {'revision': REV, 'tree': TREE, 'sourceSha256': hashes},
             'workflow': {'id': RUN, 'url': run['html_url'], 'event': run['event'], 'head': run['head_sha']},
             'fullPushGate': gate,
             'artifactDownloads': {k: {'id': a['id'], 'name': a['name'], 'bytes': a['size_in_bytes'], 'sha256': a['digest'].removeprefix('sha256:')} for k,a in metadata['artifacts'].items()},
             'package': {**identity, 'manifestSha256': digest(manifest_path), 'embeddedSourceMatches': True, 'installationIdentity': installation_identity},
             'runtime': {'actualInventoryMatchesManifest': True, 'releaseBaselinePassed': True, 'toolCount': len(inventory['tools']), 'highestGlibcSymbol': inventory['highestGlibcSymbol'], 'libraries': {k:len(v) for k,v in inventory['libraries'].items()}},
             'relocation': {'linkedPrograms': 32, 'outputCheckedExecutions': 16, 'stagingHidden': True, 'stagingRestored': True},
             'aslod': {**counts, 'installedSha256': converter_hash, 'hostedEqualsLocalInstalledEqualsNativeUbsan': True, 'canonicalCasesSha256': canonical_hash(cases)},
             'i51Boundaries': boundary,
             'retainedReports': {'filename': raw_path.name, 'bytes': raw_path.stat().st_size, 'sha256': digest(raw_path), 'uncompressedSha256': sha(raw_bytes)},
             'verifierSha256': digest(Path(__file__)),
             'scope': 'Actual downloaded Linux SDK and source-bound hosted receipts at the named immutable PR head. Converter replay used the installed binary with no rebuild. i51 linked images and HEX observations were independently decoded; no new CPU or hardware qualification is claimed.'}
    (WORK / 'aslod-installed-hosted.json').write_text(json.dumps(audit, indent=2) + '\n')
    print(json.dumps({k:v for k,v in audit.items() if k not in ('fullPushGate', 'source')}, indent=2))

if __name__ == '__main__': main()
