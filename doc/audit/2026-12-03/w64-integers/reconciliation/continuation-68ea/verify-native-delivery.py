#!/usr/bin/env python3
"""Read retained native packages and Linux relocation receipts; never execute them."""
import argparse, hashlib, io, itertools, json, pathlib, subprocess, tarfile, zipfile

p = argparse.ArgumentParser()
p.add_argument('--root', type=pathlib.Path, required=True)
p.add_argument('--repo', type=pathlib.Path, required=True)
a = p.parse_args()
SOURCE = '68ea90ee35ea307e9a7d95fd6a3e03864f769403'
WINDOWS = 'd42044089a6b8bebc420cdc2eb4a7f6fe26cf385'
TREE = '50332b29b07e97d3fb745a96b21e63cff1894ad8'
sha = lambda b: hashlib.sha256(b).hexdigest()

def git(*args):
    return subprocess.check_output(['git', '-C', str(a.repo), *args])

def opened(artifact):
    path = a.root / f'artifact-{artifact}.zip'
    meta = json.loads((a.root / f'artifact-{artifact}-metadata.json').read_text())
    data = path.read_bytes()
    assert len(data) == meta['size_in_bytes']
    assert sha(data) == meta['digest'].removeprefix('sha256:')
    z = zipfile.ZipFile(io.BytesIO(data))
    names = z.namelist()
    assert len(names) == len(set(names))
    assert all(not pathlib.PurePosixPath(n).is_absolute() and '..' not in pathlib.PurePosixPath(n).parts for n in names)
    return z, {'artifactId': artifact, 'runId': meta['workflow_run']['id'], 'bytes': len(data), 'sha256': sha(data)}

results = {}
linux_manifest = linux_source = linux_tar = linux_inventory = None
for artifact, source, host in [(15763201542, SOURCE, 'linux-x86_64'), (15765211110, WINDOWS, 'windows-x86_64')]:
    z, identity = opened(artifact)
    with z:
        names = z.namelist()
        assert len(names) == 3
        manifest_name = next(n for n in names if n.endswith('.manifest.json'))
        checksum_name = next(n for n in names if n.endswith('.sha256'))
        manifest_bytes = z.read(manifest_name)
        manifest = json.loads(manifest_bytes)
        assert manifest['revision'] == source and manifest['sourceTree'] == TREE and manifest['host'] == host
        assert git('rev-parse', source + '^{tree}').decode().strip() == TREE
        payload = manifest['artifact']
        body = z.read(payload['filename'])
        assert len(body) == payload['bytes'] and sha(body) == payload['sha256']
        checksums = {}
        for line in z.read(checksum_name).decode().splitlines():
            digest, name = line.split('  ', 1)
            assert name not in checksums and sha(z.read(name)) == digest
            checksums[name] = digest
        assert set(checksums) == {manifest_name, payload['filename']}
        result = {'passed': True, 'archive': identity, 'source': source, 'tree': TREE,
                  'manifestSha256': sha(manifest_bytes), 'payload': payload, 'checksums': checksums}
        if host == 'linux-x86_64':
            with tarfile.open(fileobj=io.BytesIO(body), mode='r:gz') as t:
                members = t.getmembers()
                assert len(members) == len({m.name for m in members})
                inventory = []
                for member in sorted(members, key=lambda x: x.name):
                    path = pathlib.PurePosixPath(member.name)
                    assert not path.is_absolute() and '..' not in path.parts and path.parts[0] == 'ack'
                    relative = path.relative_to('ack').as_posix()
                    if member.issym():
                        inventory.append([relative, 'symlink', member.linkname])
                    elif member.isfile():
                        inventory.append([relative, member.mode & 0o777, sha(t.extractfile(member).read())])
                    else:
                        assert member.isdir()
                embedded = json.load(t.extractfile('ack/SOURCE.json'))
                assert embedded == {k: v for k, v in manifest.items() if k != 'artifact'}
            linux_manifest, linux_source, linux_tar = sha(manifest_bytes), embedded, payload['sha256']
            linux_inventory = {'fileCount': len(inventory), 'sha256': sha(json.dumps(inventory, separators=(',', ':')).encode())}
            result['installationInventory'] = linux_inventory
            result['tarMembers'] = len(members)
        results[host] = result

z, identity = opened(15762029836)
with z:
    summary = json.loads(z.read('summary.json'))
    assert summary['success'] is True and summary['stagingHidden'] is True and summary['stagingRestored'] is True
    assert summary['revision'] == SOURCE and summary['sourceTree'] == TREE
    assert summary['archiveSha256'] == linux_tar and summary['manifestSha256'] == linux_manifest
    assert summary['compilerInstallation'] == linux_inventory
    workspace = summary['workspace']
    assert workspace.startswith('/tmp/')
    assert summary['environment'] == {'ACKDIR': workspace + '/ack', 'TMPDIR': workspace + '/temporary'}
    fixtures = {suffix: sha(git('show', SOURCE + ':examples/brickwright/smoke.' + suffix)) for suffix in ('c', 'p', 'mod', 'bas')}
    assert set(summary['sources']) == set(fixtures)
    for suffix, digest in fixtures.items():
        assert summary['sources'][suffix] == {'path': workspace + '/work/smoke.' + suffix, 'sha256': digest}
    actual = {(r['platform'], r['languageSuffix'], tuple(r['optimization'])): r for r in summary['checks']}
    expected = set(itertools.product(('linux386', 'linux68k', 'msdos86', 'cpm'), fixtures, ((), ('-O6',))))
    assert len(actual) == len(summary['checks']) == 32 and set(actual) == expected
    executions = 0
    for (target, suffix, optimization), row in actual.items():
        name = target + '-' + suffix + '-' + ('O6' if optimization else 'default')
        binary = workspace + '/work/' + name
        compile_receipt = json.loads(z.read(name + '-compile.json'))
        command = [workspace + '/ack/bin/ack', '-m' + target]
        if suffix == 'c': command += ['-ansi']
        command += list(optimization) + ['-o', binary, summary['sources'][suffix]['path']]
        assert compile_receipt['command'] == command and compile_receipt['returncode'] == 0
        assert compile_receipt['timedOut'] is False and compile_receipt['timeoutSeconds'] == 60
        assert row['compileReturncode'] == 0 and row['success'] is True and row['binaryPath'] == binary
        if target.startswith('linux'):
            execution = json.loads(z.read(name + '-execute.json'))
            assert execution['command'] == [summary['runners'][target]['executable'], binary]
            assert execution['returncode'] == 0 and execution['timedOut'] is False and execution['timeoutSeconds'] == 30
            assert execution['stdout'] == row['actualStdout'] == row['expectedStdout'] == 'ACK smoke ok\n'
            assert execution['stderr'] == row['actualStderr'] == '' and row['executionReturncode'] == 0
            assert row['stage'] == 'executed-output-checked'
            executions += 1
        else:
            assert row['stage'] == 'linked' and 'executionReturncode' not in row
    assert executions == 16
    results['linux-relocation'] = {'passed': True, 'archive': identity, 'checks': 32, 'executions': executions,
                                   'linkOnly': 16, 'installationInventory': linux_inventory,
                                   'packageAndSourceIdentityMatch': True, 'fixtureHashesMatchPinnedGit': True,
                                   'stagingHiddenAndRestoredObserved': True}

report = {'schema': 'ack-native-delivery-artifact-audit-v1', 'passed': True, 'results': results,
          'auditorSha256': sha(pathlib.Path(__file__).read_bytes()),
          'limitations': ['Read-only retained-evidence audit; no installation, compiler, emulator or guest rerun.',
                         'The Linux relocation artifact retains commands and results, but not output executables; binary hashes there are receipt-bound.',
                         'The Windows package check authenticates installer bytes and source manifest, not an actual Windows installation.',
                         'Runner executable digests and host labels are retained metadata; no new architecture claim.']}
(a.root / 'native-delivery-review.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
