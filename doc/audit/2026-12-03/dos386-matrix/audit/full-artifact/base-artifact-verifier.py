#!/usr/bin/env python3
"""Independent retained-byte audit of a source-pinned ACK WASM artifact.

Without identity options, replay PR 121's original artifact. To audit another
artifact, supply all five identity options from its independently fetched
GitHub metadata; the package's own manifest is not an identity oracle.
"""
import argparse
import base64
import collections
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile
import zipfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parent / 'ack'
REVISION = '7dffb7982ff64109c60263814eb150064f5acef4'
ARTIFACT_SHA256 = '99b748514377fe0ce2a8c5e8e8929ea27d9dd24c8e341892438bf29eecc66a90'
ARTIFACT_BYTES = 196027997
ARTIFACT_ID = 15634637712
WORKFLOW_RUN = 46922891549
ARTIFACT = HERE / 'ack-pr121-7dffb798.zip'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def record(data):
    return {'bytes': len(data), 'sha256': sha(data)}


def verify(data, expected, label):
    check(len(data) == expected['bytes'], label + ': length')
    check(sha(data) == expected['sha256'], label + ': digest')


def archive_members(data, canonical=False):
    check(int.from_bytes(data[:2], 'little') == 0o177454, 'ACK archive magic')
    result = []
    offset = 2
    while offset < len(data):
        check(offset + 26 <= len(data), 'archive header bounds')
        header = data[offset:offset+26]
        size = (int.from_bytes(header[22:24], 'little') << 16) | int.from_bytes(header[24:26], 'little')
        offset += 26
        check(offset + size <= len(data), 'archive member bounds')
        if canonical:
            check(header[14:22] == bytes(6) + (0o644).to_bytes(2, 'little'), 'normalized metadata')
        result.append((header[:14], data[offset:offset+size]))
        offset += size
        if size % 2 and offset < len(data):
            check(data[offset] == 0, 'nonzero odd archive padding')
            offset += 1
    check(offset == len(data), 'trailing archive bytes')
    return result


def normalize(data):
    result = bytearray(data)
    offset = 2
    for _, payload in archive_members(data):
        result[offset+14:offset+22] = bytes(6) + (0o644).to_bytes(2, 'little')
        offset += 26 + len(payload)
        if len(payload) % 2 and offset < len(data):
            offset += 1
    return bytes(result)


def source_inventory(excluded, revision=REVISION):
    tree = subprocess.check_output(['git', '-C', str(REPO), 'ls-tree', '-r', '-z', revision])
    entries = []
    blobs = {}
    process = subprocess.Popen(['git', '-C', str(REPO), 'cat-file', '--batch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        for item in sorted(tree.rstrip(b'\0').split(b'\0'), key=lambda x: x.split(b'\t', 1)[1]):
            metadata, path_raw = item.split(b'\t', 1)
            mode, kind, oid = metadata.split()
            path = path_raw.decode()
            if any(path == ex or path.startswith(ex + '/') for ex in excluded):
                continue
            check(kind == b'blob', 'unsupported source type: ' + path)
            process.stdin.write(oid + b'\n')
            process.stdin.flush()
            header = process.stdout.readline().split()
            check(header[:2] == [oid, b'blob'], 'git object mismatch')
            data = process.stdout.read(int(header[2]))
            check(process.stdout.read(1) == b'\n', 'git object delimiter')
            entry = {'path': path}
            if mode == b'120000':
                entry.update(mode=0o777, type='symlink', target=data.decode())
            else:
                check(mode in (b'100644', b'100755'), 'unsupported source mode')
                entry.update(mode=int(mode, 8) & 0o777, type='file', **record(data))
            entries.append(entry)
            blobs[path] = record(data)
    finally:
        process.stdin.close()
        process.wait()
    digest = sha(json.dumps(entries, sort_keys=True, separators=(',', ':')).encode())
    return {'files': len(entries), 'sha256': digest}, blobs


def main():
    global HERE, REPO, ARTIFACT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=REPO, help='ACK checkout containing the pinned source Git objects')
    parser.add_argument('--artifact', type=Path, default=ARTIFACT, help='Downloaded GitHub Actions artifact ZIP')
    parser.add_argument('--output', type=Path, default=HERE, help='Directory for summary, retained receipts and extracted package')
    parser.add_argument('--revision', help='Expected full 40-character source commit SHA (requires all identity options)')
    parser.add_argument('--artifact-sha256', help='Expected outer artifact SHA-256 from GitHub metadata')
    parser.add_argument('--artifact-bytes', type=int, help='Expected outer artifact size from GitHub metadata')
    parser.add_argument('--artifact-id', type=int, help='GitHub Actions artifact ID')
    parser.add_argument('--workflow-run', type=int, help='GitHub Actions workflow run ID')
    args = parser.parse_args()
    identity_options = ('revision', 'artifact_sha256', 'artifact_bytes', 'artifact_id', 'workflow_run')
    supplied = [getattr(args, name) is not None for name in identity_options]
    if any(supplied) and not all(supplied):
        parser.error('identity override requires --revision, --artifact-sha256, --artifact-bytes, --artifact-id and --workflow-run together')
    if all(supplied):
        if not re.fullmatch(r'[0-9a-f]{40}', args.revision):
            parser.error('--revision must be a full lowercase 40-character commit SHA')
        if not re.fullmatch(r'[0-9a-f]{64}', args.artifact_sha256):
            parser.error('--artifact-sha256 must be a lowercase 64-character SHA-256')
        if any(getattr(args, name) <= 0 for name in ('artifact_bytes', 'artifact_id', 'workflow_run')):
            parser.error('--artifact-bytes, --artifact-id and --workflow-run must be positive')
    else:
        args.revision, args.artifact_sha256, args.artifact_bytes, args.artifact_id, args.workflow_run = (
            REVISION, ARTIFACT_SHA256, ARTIFACT_BYTES, ARTIFACT_ID, WORKFLOW_RUN)
    revision = args.revision
    original_identity = (revision, args.artifact_sha256, args.artifact_bytes, args.artifact_id, args.workflow_run) == (
        REVISION, ARTIFACT_SHA256, ARTIFACT_BYTES, ARTIFACT_ID, WORKFLOW_RUN)
    HERE, REPO, ARTIFACT = args.output.resolve(), args.repo.resolve(), args.artifact.resolve()
    HERE.mkdir(parents=True, exist_ok=True)
    outer = ARTIFACT.read_bytes()
    check(len(outer) == args.artifact_bytes and sha(outer) == args.artifact_sha256, 'outer artifact identity')
    summary = {'schemaVersion': 1, 'source': revision, 'artifact': {'id': args.artifact_id, **record(outer)}, 'workflowRun': args.workflow_run}
    raw = HERE / 'raw'
    raw.mkdir(exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(outer)) as z:
        check(z.testzip() is None, 'outer ZIP CRCs')
        check(len(z.namelist()) == len(set(z.namelist())), 'duplicate outer ZIP paths')
        summary['outerZipEntries'] = len(z.namelist())
        packages = {}
        payloads = {}
        package_bytes = {}
        for label, prefix in [('full', 'wasm'), ('mips', 'wasm-mips-only/.obj/wasm')]:
            receipt = json.loads(z.read(prefix + '/build-receipt.json'))
            data = z.read(prefix + '/ack-wasm.zip')
            verify(data, receipt['archive'], label + ' ZIP receipt')
            with zipfile.ZipFile(io.BytesIO(data)) as package:
                check(package.testzip() is None, label + ' nested ZIP CRCs')
                manifest_data = package.read('manifest.json')
                manifest = json.loads(manifest_data)
                check(sha(manifest_data) == receipt['manifestSha256'], label + ' manifest identity')
                check(manifest_data == z.read(prefix + '/package/manifest.json'), label + ' retained manifest')
                check(manifest['source'] == receipt['source'], label + ' receipt source')
                check(manifest['source']['revision'] == revision and manifest['source']['dirty'] is False and not manifest['source']['changedPaths'], label + ' clean source identity')
                check(set(package.namelist()) == {'manifest.json'} | {x['path'] for x in manifest['files']}, label + ' package membership')
                retained = {}
                for entry in manifest['files']:
                    path = entry['path']
                    contents = package.read(path)
                    verify(contents, entry, label + '/' + path)
                    check(contents == z.read(prefix + '/package/' + path), label + ' retained package/' + path)
                    retained[path] = contents
                filesystem = json.loads(retained[manifest['filesystem']])
                inv = {x['path']: x for x in manifest['filesystemInventory']}
                check(len(inv) == manifest['filesystemFileCount'] == len(filesystem['files']), label + ' payload count')
                decoded = {}
                archives = []
                for entry in filesystem['files']:
                    path = entry['path']
                    check(path not in decoded, label + ' duplicate filesystem path')
                    contents = base64.b64decode(entry['data'], validate=True)
                    verify(contents, inv[path], label + ' payload ' + path)
                    decoded[path] = contents
                    if path.endswith('.a'):
                        members = archive_members(contents, canonical=True)
                        archives.append({'path': path, 'members': len(members), **record(contents)})
                packages[label] = {'archive': record(data), 'manifest': record(manifest_data), 'files': len(package.namelist()), 'payloads': len(decoded), 'archives': len(archives), 'wasmModules': sum(p.endswith('.wasm') for p in retained), 'source': manifest['source']}
                payloads[label] = decoded
                package_bytes[label] = retained
                gzip.open(raw / (label + '-manifest.json.gz'), 'wb').write(manifest_data)
                gzip.open(raw / (label + '-build-receipt.json.gz'), 'wb').write(z.read(prefix + '/build-receipt.json'))
                (raw / (label + '-archives.json')).write_text(json.dumps(archives, indent=2) + '\n')
                if label == 'full':
                    destination = HERE / 'package'
                    destination.mkdir(exist_ok=True)
                    for member in package.namelist():
                        check('/' not in member and member not in ('.', '..'), 'flat package extraction')
                        (destination / member).write_bytes(package.read(member))
                    source, git_blobs = source_inventory(manifest['sourceExcludedPaths'], revision)
                    check(source['files'] == manifest['source']['sourceFileCount'] and source['sha256'] == manifest['source']['sourceTreeSha256'], 'independent Git source inventory')
                    summary['sourceInventory'] = source
        summary['packages'] = packages
        check(z.read('wasm/ack-wasm-cpm.zip') == z.read('wasm/ack-wasm.zip'), 'legacy package alias identity')
        common_payloads = sorted(set(payloads['full']) & set(payloads['mips']))
        different_payloads = [p for p in common_payloads if payloads['full'][p] != payloads['mips'][p]]
        common_modules = sorted(p for p in set(package_bytes['full']) & set(package_bytes['mips']) if p.endswith('.wasm'))
        different_modules = [p for p in common_modules if package_bytes['full'][p] != package_bytes['mips'][p]]
        summary['independentFullAndMipsBuilds'] = {'commonPayloads': len(common_payloads), 'commonArchives': sum(p.endswith('.a') for p in common_payloads), 'differentPayloads': different_payloads, 'commonWasmModules': len(common_modules), 'differentWasmModules': different_modules, 'scope': 'Independent full and isolated MIPS builds within one Linux CI job; not cross-host/full-package reproducibility'}
        matrices = []
        for path in ['wasm/targets/' + host + '/qualification.json' for host in ('chromium', 'firefox', 'webkit')] + ['wasm-mips-only/.obj/wasm/targets-node/qualification.json']:
            d = json.loads(z.read(path))
            check(d['status'] == 'passed' and d['compilerSource']['revision'] == revision and not d['compilerSource']['dirty'], 'matrix source/status')
            root = path.rsplit('/', 1)[0] + '/'
            cells = {}
            count = 0
            def key(cell):
                return (cell['target'], cell['id'], cell['optimize'])
            def artifact(cell):
                data = z.read(root + cell['artifact']['path'])
                verify(data, cell['artifact'], 'matrix artifact')
                return data
            def execution(cell):
                ex = cell.get('execution', {})
                if ex.get('status') == 'passed':
                    check(ex['normalizedOutput'] == ex['expectedOutput'] and not ex['timedOut'], 'matrix execution output/timeout expectations')
                    if ex['expectedExitCode'] is not None:
                        check(ex['exitCode'] == ex['expectedExitCode'], 'matrix guest exit expectation')
                    else:
                        check(ex.get('runner') == 'pc86-bios' and ex.get('guestExitStatusAvailable') is False, 'unavailable guest exit contract')
                        boot = ex['bootObservation']
                        check(boot['reachedBootTerminalLoop'] and boot['stoppedAfterBootLoop'] and not boot['timedOut'] and boot['exitCode'] == ex['exitCode'], 'bounded PC boot terminal loop')
                else:
                    check(ex.get('status') == 'not-run', 'unexpected matrix execution status')
            for cell in d['nativeCells']:
                check(cell['compile']['status'] == 'passed' and cell['compile']['exitCode'] == 0 and not cell['compile']['timedOut'], 'native compile status')
                cells[key(cell)] = artifact(cell)
                execution(cell)
            for host, result in d['engines'].items():
                check(result['status'] == 'passed' and len(result['cells']) == len(cells), 'host matrix completeness')
                for cell in result['cells']:
                    check(cell['status'] == 'passed' and all(s['exitCode'] == 0 for s in cell['stages']), 'host compile status')
                    check(artifact(cell) == cells[key(cell)], 'actual native/hosted bytes')
                    execution(cell)
                    count += 1
            matrices.append({'report': path, 'nativeArtifacts': len(cells), 'hostedArtifactsAndDirectComparisons': count, 'summary': d['summary']})
            gzip.open(raw / path.replace('/', '__').replace('.json', '.json.gz'), 'wb').write(z.read(path))
        summary['matrices'] = matrices
        rebuild_root = 'wasm/em-library-reproducibility/rebuild/'
        rebuild = json.loads(z.read(rebuild_root + 'summary.json'))
        plan = json.loads(z.read(rebuild_root + 'plan.json'))
        check(rebuild['status'] == 'passed' and rebuild['source']['revision'] == revision and not rebuild['errors'], 'regeneration status/source')
        def tar_payloads(name):
            data = z.read(rebuild_root + name)
            with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
                members = archive.getmembers()
                check(all(m.isfile() for m in members), 'non-file tar member')
                check(len(members) == len({m.name for m in members}), 'duplicate tar member')
                return {m.name: archive.extractfile(m).read() for m in members}
        before = tar_payloads('baseline/native-members-and-archives.tar.gz')
        after = tar_payloads('outputs-after-attempt.tar.gz')
        rebuilt = tar_payloads('rebuilt-archives.tar.gz')
        for path in plan['members']:
            check(before[path] == after[path], 'actual regenerated member bytes: ' + path)
        for row in plan['archives']:
            path = row['raw']
            check(after[path] == after[row['staged']] == rebuilt[path], 'raw/staged/rebuilt archive identity')
            check(normalize(before[path]) == normalize(after[path]) == payloads['full'][row['virtual']], 'normalized archive/package identity')
            actual_members = archive_members(after[path])
            expected_members = [(PurePosixPath(p).name.encode()[:14].ljust(14, b'\0'), after[p]) for p in row['members']]
            check(actual_members == expected_members, 'archive ordered member names and payloads')
        for command in rebuild['commands']:
            verify(z.read(rebuild_root + command['log']), command['output'], 'regeneration command log')
            check(command['exitCode'] == 0 and not command['timedOut'], 'regeneration command success')
        recipe_pattern = re.compile(r'^\[\d+/\d+\] sh (.+)$', re.M)
        for filename in ('rebuild-preview.log', 'rebuild.log'):
            recipes = recipe_pattern.findall(z.read(rebuild_root + filename).decode())
            check(len(recipes) == len(plan['recipes']) and set(recipes) == set(plan['recipes']), 'actual recipe set ' + filename)
        summary['emRegeneration'] = {'members': len(plan['members']), 'archives': len(plan['archives']), 'recipesScheduledAndExecuted': len(plan['recipes']), 'rawArchiveChanges': sum(before[r['raw']] != after[r['raw']] for r in plan['archives']), 'orderedMemberPayloadsAndZeroPadding': 'passed', 'normalizedPackageIdentity': 'passed'}
        gzip.open(raw / 'em-regeneration-summary.json.gz', 'wb').write(z.read(rebuild_root + 'summary.json'))
        statuses = []
        for name in z.namelist():
            if name.endswith('/qualification.json'):
                data = json.loads(z.read(name))
                status = data.get('status')
                passed = data.get('passed')
                check(status in (None, 'passed'), 'qualification status ' + name)
                check(passed in (None, True), 'qualification passed field ' + name)
                statuses.append({'path': name, 'status': status, 'passed': passed})
        summary['otherQualificationTopLevelScan'] = {'reports': len(statuses), 'explicitStatusPassed': sum(x['status'] == 'passed' for x in statuses), 'explicitBooleanPassed': sum(x['passed'] is True for x in statuses), 'missingTopLevelStatus': sum(x['status'] is None and x['passed'] is None for x in statuses)}
        (raw / 'qualification-statuses.json').write_text(json.dumps(statuses, indent=2) + '\n')
    source_limit = ('This artifact predates current main and the subsequent premerge CI changes.' if original_identity else
                    'This audit qualifies only the recorded source and artifact; later source revisions require their own qualification.')
    summary['limits'] = ['Retained-byte verification, not new compiler/browser executions.', 'Matrix expected outputs checked against retained receipts; fixture semantics not independently rerun.', 'Protected input inventory and native tool hashes are recorded; complete original native staging bytes are absent.', 'Other runtime qualification reports checked at top-level only.', 'Execution exclusions are independently measured in each matrix summary.', 'Independent full/MIPS comparison does not establish cross-host or whole-package reproducibility.', source_limit]
    summary['status'] = 'passed'
    (HERE / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
