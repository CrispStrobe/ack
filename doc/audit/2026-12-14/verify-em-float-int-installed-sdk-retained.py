#!/usr/bin/env python3
"""Validate retained installed-SDK evidence without executing compiler tools.

No download, build, compiler, interpreter or loader execution occurs. The
original SDK binaries and raw core bodies are absent; their retained inventory
and original audit receipts are checked. The independent semantic verifiers
check retained CFI/CFU fixtures and the original frontend controls.
"""
import argparse
from collections import Counter
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import runpy
import tarfile

HERE = Path(__file__).resolve().parent
REV = '5438a910a1ca77b0804aff93deb82351a95cc7e6'
TREE = '0b593fd567e4838c912b55fb74fe3bb1d698533d'
SOURCE_HASH = '4aadb5bae52691a97d5da90e771ce40d42c32ef83e1cb7c83973fdc933fb9a03'
LOCAL_SHA = '352983b440640a4a63090d1aeed8f5a8cb86a762cce8461ffe02569c3304900f'
LOCAL_VERIFIER_SHA = 'f6faa26c15dfc75ef9ae9e2fd51eb28ba1b1b922cfde32d167feab32b8254d33'
AUDIT_SHA = '7e501526cb80bcfabf29b9e2179ebe19e9bb44335b21127a4e5ede44fd616af1'
FRONTEND_SHA = 'dc3c26b504c50f15fb63eb83ee10b4714636ad834212b1c9a0e70471bb73048c'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return sha(json.dumps(value, sort_keys=True, separators=(',', ':')).encode())


def require(value, message):
    if not value:
        raise ValueError(message)


def archive_bytes(path):
    with tarfile.open(fileobj=io.BytesIO(path.read_bytes()), mode='r:xz') as archive:
        members = archive.getmembers()
        require(len({m.name for m in members}) == len(members), 'duplicate archive members')
        require(all(m.isfile() and not PurePosixPath(m.name).is_absolute()
                    and '..' not in PurePosixPath(m.name).parts and '\\' not in m.name
                    and PurePosixPath(m.name).name != 'int.core' for m in members), 'unsafe archive member')
        payload = {m.name: archive.extractfile(m).read() for m in members}
    manifest = json.loads(payload['manifest.json'])
    require(set(payload) == set(manifest['files']) | {'manifest.json'}
            and manifest['rawCoreBodiesRetained'] is False, 'archive inventory/core policy')
    for name, item in manifest['files'].items():
        require(len(payload[name]) == item['bytes'] and sha(payload[name]) == item['sha256'],
                'archive file identity: ' + name)
    return payload, manifest


def verify(args):
    audit_dir = args.audit_dir
    audit_bytes = (audit_dir / 'em-float-int-installed-sdk.json').read_bytes()
    require(sha(audit_bytes) == AUDIT_SHA, 'original SDK audit receipt changed')
    audit = json.loads(audit_bytes)
    compressed = (audit_dir / audit['retainedReports']['filename']).read_bytes()
    raw_bytes = gzip.decompress(compressed)
    require(len(compressed) == audit['retainedReports']['bytes'] and
            sha(compressed) == audit['retainedReports']['sha256'] and
            sha(raw_bytes) == audit['retainedReports']['uncompressedSha256'], 'retained reports integrity')
    reports = json.loads(raw_bytes)
    source_bytes = (audit_dir / 'em-float-int-source-tree-inventory.json.gz').read_bytes()
    require(sha(source_bytes) == audit['source']['inventoryGzipSha256'], 'source inventory compressed hash')
    source = json.loads(gzip.decompress(source_bytes))
    require(source['revision'] == REV and source['tree'] == TREE and
            len(source['files']) == source['fileCount'] == 11085 and
            canonical(source['files']) == source['sha256'] == SOURCE_HASH, 'canonical source inventory')
    require(sha((audit_dir / 'verify-em-float-int-installed-sdk.py').read_bytes()) == audit['verifierSha256'],
            'original SDK verifier identity')
    require(sha(args.native_verifier.read_bytes()) == audit['floatInteger']['independentVerifierSha256'],
            'independent native verifier identity')
    require(sha(args.local_verifier.read_bytes()) == LOCAL_VERIFIER_SHA, 'local verifier identity')
    native = runpy.run_path(str(args.native_verifier))
    local_verifier = runpy.run_path(str(args.local_verifier))
    retained, manifest = archive_bytes(args.archive)
    read = retained.__getitem__
    require(manifest['revision'] == REV and manifest['tree'] == TREE and
            manifest['installedSdkBinariesRetained'] is False, 'retention scope')
    local_bytes = args.local_archive.read_bytes()
    shared = manifest['sharedFixtureArchive']
    require(sha(local_bytes) == shared['sha256'] == LOCAL_SHA and len(local_bytes) == shared['bytes'],
            'shared local archive identity')
    local, local_manifest = archive_bytes(args.local_archive)
    require(local_manifest['head'] == REV and local_manifest['tree'] == TREE, 'local archive source')
    original_frontend = {name: json.loads(local['frontend/' + name])
                         for name in ('frontend.json', 'unmasked-frontend.json')}
    prior_frontend = local_verifier['verify_frontend'](local.__getitem__,
        original_frontend['frontend.json'], original_frontend['unmasked-frontend.json'],
        json.loads(local['build/build-receipt.json']))

    github = json.loads(read('metadata/github-metadata.json'))
    require(github == reports['github'], 'GitHub metadata body binding')
    require(all(github['workflow'][key] == value for key,value in audit['workflow'].items()), 'workflow summary')
    job = next(j for j in github['jobs'] if j['name'] == 'build-linux')
    require(job['id'] == audit['fullPushGate']['jobId'] == 151442909111 and job['run_id'] == 49227376835
            and job['conclusion'] == 'success' and len(job['steps']) == 126
            and all(s['status'] == 'completed' and s['conclusion'] == 'success' for s in job['steps']),
            'full push job/step result')
    for stem, artifact in github['artifacts'].items():
        extraction = json.loads(read('metadata/' + stem + '-extraction.json'))
        require(extraction['artifact'] == artifact and extraction['extraction'] == reports['extraction'][stem],
                stem + ' extraction receipt binding')
        expected = audit['artifactDownloads'][stem]
        require(artifact['id'] == expected['id'] and artifact['size_in_bytes'] == expected['bytes']
                and artifact['digest'] == 'sha256:' + expected['sha256']
                and extraction['extraction']['originalZipSha256'] == expected['sha256'], stem + ' artifact binding')
    package_name = 'ack-' + REV + '-linux-x86_64.manifest.json'
    package_bytes = read('sdk/' + package_name)
    package = json.loads(package_bytes)
    embedded_bytes = read('sdk/SOURCE.json')
    embedded = json.loads(embedded_bytes)
    require(package == reports['manifest'] and embedded == {k:v for k,v in package.items() if k != 'artifact'}
            and sha(package_bytes) == audit['package']['manifestSha256'], 'package/embedded source bodies')
    for name, checksum in reports['extraction']['sdk']['extractedFiles'].items():
        require(checksum == package['artifact']['sha256'] if name.endswith('.tar.gz') else
                sha(read('sdk/' + name)) == checksum, 'package identity file ' + name)
    installation = reports['installationInventory']
    identity = dict(fileCount=len(installation), sha256=sha(json.dumps(installation, separators=(',', ':')).encode()))
    require(identity == audit['package']['installationIdentity'] and len(installation) == 928,
            'recorded installation inventory digest')
    installed = {row[0]:row[1:] for row in installation}
    runtime = embedded['linuxRuntime']
    require(installed['SOURCE.json'][1] == sha(embedded_bytes) and
            all(installed[name][1] == checksum for name,checksum in runtime['sha256'].items()),
            'recorded installation/runtime tool hashes')
    logs = reports['originalRelocation']
    require(len(logs) == 53 and set(logs) == set(reports['extraction']['package-check']['extractedFiles']),
            'relocation log coverage')
    for name, checksum in reports['extraction']['package-check']['extractedFiles'].items():
        data = read('package-check/' + name)
        require(sha(data) == checksum and json.loads(data) == logs[name], 'original relocation log ' + name)
    summary = logs['summary.json']
    require(summary['success'] and summary['stagingHidden'] and summary['stagingRestored'] and
            summary['compilerInstallation'] == identity and summary['linuxRuntime'] == runtime
            and len(summary['checks']) == 32
            and sum(c['stage'] == 'executed-output-checked' for c in summary['checks']) == 16,
            'original relocation scope')

    selected = reports['extraction']['em64-ci']['extractedFiles']
    require(len(shared['bindings']) == 4361 and set(selected) == set(shared['bindings']) |
            {'em-float-int/qualification.json', 'em-float-int/run/int.mess'}, 'shared fixture inventory')
    for name, item in shared['bindings'].items():
        data = local[item['archiveMember']]
        require(item['archiveMember'] == 'regression/' + name.removeprefix('em-float-int/') and
                len(data) == item['bytes'] and sha(data) == item['sha256'] == selected[name], 'shared fixture ' + name)
    for name in ('qualification.json', 'run/int.mess'):
        require(sha(read('hosted/' + name)) == selected['em-float-int/' + name], 'hosted original report/log hash')
    process = json.loads(read('metadata/installed-replay-process.json'))
    require(process == reports['installedReplayProcess'] and process['returncode'] == 0, 'installed replay process')
    verified = {}
    for name,key,hash_key in (('hosted','hostedFloatInt','hostedReportSha256'),
                              ('installed','installedFloatInt','freshInstalledReportSha256')):
        data = read(name + '/qualification.json')
        report = json.loads(data)
        require(sha(data) == audit['floatInteger'][hash_key] and report == reports[key], name + ' original report body/hash')
        require(report['sourceAtEnd'] == report['sourceCheckout'] == audit['floatInteger']['localSource'], name + ' source')
        require(all(runtime['sha256']['lib/ack/' + Path(tool).name] == checksum
                    for tool, checksum in report['tools'].items()), name + ' SDK tool fingerprints')
        verified[name] = json.loads(json.dumps(native['verify_report'](
            report, lambda filename: local['regression/' + filename], baseline=False)))
        require(verified[name] == reports['independentVerification'][name], name + ' independent verification replay')
    hosted, fresh = reports['hostedFloatInt'], reports['installedFloatInt']
    for field in ('fixtures','oracles','oracleAnchors','runtimeCases'):
        require(hosted[field] == fresh[field], 'original/fresh equality ' + field)
    def normalized(report):
        interpreter = next(name for name in report['tools'] if Path(name).name == 'em_int')
        prefix = (str(Path(interpreter).parents[3] / 'em-float-int') if report is hosted
                  else str(Path(interpreter).parents[4] / 'installed-replay'))
        return [{**c, **{f:c[f].replace(interpreter, '<em_int>').replace(prefix + '/', '<fixtures>/')
                        for f in ('stderr','messages')}} for c in report['checks']]
    require(normalized(fresh) == normalized(hosted) and
            canonical(normalized(fresh)) == audit['floatInteger']['normalizedOutcomesSha256'], 'normalized original/fresh outcomes')

    frontend_bytes = read('frontend/qualification.json')
    frontend = json.loads(frontend_bytes)
    require(sha(frontend_bytes) == FRONTEND_SHA and frontend['status'] == 'passed'
            and frontend['revision'] == REV and frontend['tree'] == TREE, 'fresh frontend report identity')
    require(frontend['sdkSourceSha256'] == sha(embedded_bytes) and
            frontend['scriptSha256'] == sha((audit_dir / 'replay-installed-float-int-frontend.py').read_bytes()),
            'fresh frontend script/package identity')
    require(len(frontend['tools']) == 8 and all(runtime['sha256'][name] == value and installed[name][1] == value
                                               for name,value in frontend['tools'].items()), 'fresh frontend SDK tools')
    expected = {}
    for filename, original in original_frontend.items():
        require(frontend['originalReports'][filename] == sha(local['frontend/' + filename]), 'original frontend report binding')
        expected.update({row['name']:(row,filename=='unmasked-frontend.json') for row in original['records']})
    require(len(frontend['checks']) == len(expected) == 126 and
            {check['name'] for check in frontend['checks']} == set(expected), 'fresh frontend coverage')
    counts = Counter()
    files_checked = 0
    sdk_prefix = '/tmp/ack-float-int/sdk-audit/installed/ack/'
    for check in frontend['checks']:
        name = check['name']
        row,unmasked = expected[name]
        status = 0 if unmasked else row['expectedStatus']
        require(check['pass_'] and check['unmasked'] == unmasked and check['expectedStatus'] == status, name+' expected result')
        commands = check['commands']
        require(len(commands) == (3 if unmasked else 2), name+' command count')
        if unmasked:
            require(commands[0]['command'] == [sdk_prefix+'lib/ack/em_encode','mask.e','mask.k'], name+' helper command')
        require(commands[-2]['command'] == [sdk_prefix+'bin/ack', *row['compiled']['command'][1:]]
                and commands[-1]['command'] == [sdk_prefix+'lib/ack/em_int','-n1000000','-mexecution-messages.txt','program.out'],
                name+' fresh compile/execute commands')
        require(all(c['returncode'] == (status if i == len(commands)-1 else 0) and c['stdout'] == c['stderr'] == ''
                    for i,c in enumerate(commands)), name+' command results')
        prefix = 'frontend/' + name + '/'
        names = {path[len(prefix):] for path in retained if path.startswith(prefix)}
        wanted = {'case.c','case.i','case.k','program.out','execution-messages.txt'}
        if '-O1-' in name: wanted.add('case.m')
        if unmasked:
            wanted |= {'mask.e','mask.k'}
            if '-O1-' in name: wanted.add('mask.m')
        require(names == wanted, name+' fresh output inventory')
        for filename in sorted(wanted - {'execution-messages.txt'}):
            data = read(prefix+filename)
            require(data == local[prefix+filename] and sha(data) == row['inputs'][filename]['sha256'], name+' fresh file '+filename)
            files_checked += 1
        messages = read(prefix+'execution-messages.txt')
        require(messages == local[prefix+'candidate-messages.txt'] and sha(messages) == check['messagesSha256']
                and ('program exits with status ' + str(status)).encode() in messages, name+' fresh diagnostics')
        require(sha(read(prefix+'program.out')) == check['imageSha256'] and
                sha(read(prefix+'case.c')) == check['sourceSha256'], name+' fresh source/image hashes')
        counts['unmasked' if unmasked else 'wrongByte' if status else 'ordinary'] += 1
    require(dict(counts) == dict(ordinary=96,wrongByte=6,unmasked=24), 'fresh frontend totals')
    require(frontend['summary'] == dict(ordinaryCChecks=96,wrongByteControls=6,unmaskedControls=24,
                allOriginalImagesMatch=True,freshCompilations=126,freshExecutions=126), 'frontend summary')
    return dict(schemaVersion=1,status='passed',revision=REV,tree=TREE,
        verificationMode='Retained evidence only; no downloads, builds, compiler/interpreter/loader execution.',
        inputs={name:dict(bytes=path.stat().st_size,sha256=sha(path.read_bytes())) for name,path in (
            ('originalAudit',audit_dir/'em-float-int-installed-sdk.json'),
            ('retainedReports',audit_dir/audit['retainedReports']['filename']),
            ('retainedArchive',args.archive),('localArchive',args.local_archive),
            ('nativeVerifier',args.native_verifier),('localVerifier',args.local_verifier),('retainedVerifier',Path(__file__)))},
        sourceInventory=dict(files=11085,sha256=SOURCE_HASH),workflow=dict(id=49227376835,job=job['id'],successfulSteps=126),
        archive=dict(members=len(retained),uncompressedBytes=sum(map(len,retained.values())),sharedFixtureFiles=4361,
                     rawCoreBodiesRetained=False,installedSdkBinariesRetained=False),
        originalPackage=dict(installedEntryInventory=928,runtimeToolReceipts=104,linkedPrograms=32,outputCheckedExecutions=16,
                             originalExcludedCoreEntryNames=len(reports['extraction']['em64-ci']['coreOmissions']),
                             originalZipBodiesReverified=False,installedBinariesReverified=False),
        originalAndFreshFloatInteger=verified,originalFrontendSemanticVerification=prior_frontend,
        freshInstalledFrontend=dict(**frontend['summary'],sourceAndIntermediateFilesCompared=files_checked,
            diagnosticFilesCompared=126,toolFingerprintsCompared=8,qualificationSha256=sha(frontend_bytes),
            qualificationArchiveMember='frontend/qualification.json'),
        limitations=[
            'Original archive digests and installed file bytes/modes were checked by the original SDK audit. '
            'This retained pass verifies bound receipts/inventory; original SDK binaries and ZIPs are absent.',
            'Numeric CFI/CFU core observations are checked against exact contracts, but raw core contents and hashes are unavailable.',
            'Original ordinary component controls reference an overwritten initial component receipt. The local archive '
            'preserves this limitation and identical interpreter/source bindings; fresh SDK execution is separate.',
            'Native 32/64-bit host, public Node/browser execution, hardware execution, and release/version-tag publication are separate scopes.'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit-dir', type=Path, default=HERE)
    parser.add_argument('--archive', type=Path, default=HERE/'em-float-int-installed-sdk-retained.tar.xz')
    parser.add_argument('--local-archive', type=Path, default=HERE/'em-float-int-local.tar.xz')
    parser.add_argument('--native-verifier', type=Path, default=HERE/'verify-em-float-int-native.py')
    parser.add_argument('--local-verifier', type=Path, default=HERE/'verify-em-float-int-local.py')
    args = parser.parse_args()
    print(json.dumps(verify(args), indent=2))


if __name__ == '__main__':
    main()
