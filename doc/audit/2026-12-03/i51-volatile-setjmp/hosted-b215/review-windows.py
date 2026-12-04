#!/usr/bin/env python3
"""Independently verify the retained PR150 Windows source/artifact receipt."""
import hashlib
import argparse
import json
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repository', type=Path, required=True,
                    help='ACK checkout containing the exact b215 repair Git objects')
REPO = parser.parse_args().repository.resolve()
REV = 'b215e92cc0cce317ff869a13d366da1a9bcb7e85'
CHECKOUT = '5a30f8e377aac62df5bcdbce6ca5ab4f60af6a1e'
TREE = '6061053d93bc2147804d7acb6f77fe0280b195cb'


def sha(data):
    return hashlib.sha256(data).hexdigest()


with zipfile.ZipFile(ROOT / 'windows-diagnostics.zip') as z:
    inv = json.loads(z.read('source/source-inventory.json'))
    q = json.loads(z.read('source/qualification.json'))
    pad = json.loads(z.read('padding/summary.json'))
    tree = {}
    for entry in subprocess.check_output(['git', 'ls-tree', '-rz', REV], cwd=REPO).split(b'\0'):
        if entry:
            meta, path = entry.split(b'\t', 1)
            mode, kind, digest = meta.decode().split()
            tree[path.decode()] = {'sha': digest, 'mode': mode, 'type': kind}
    proc = subprocess.Popen(['git', 'cat-file', '--batch'], cwd=REPO,
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    checked, symlinks, untracked = [], [], []
    for entry in inv['files']:
        path = entry['path']
        if path not in tree:
            untracked.append(entry)
            continue
        proc.stdin.write((tree[path]['sha'] + '\n').encode())
        proc.stdin.flush()
        header = proc.stdout.readline().split()
        assert header[1] == b'blob', (path, header)
        data = proc.stdout.read(int(header[2]))
        assert proc.stdout.read(1) == b'\n'
        if entry['type'] == 'symlink':
            assert tree[path]['mode'] == '120000'
            assert entry['target'] == data.decode(), path
            symlinks.append(path)
        else:
            assert entry['type'] == 'file'
            assert entry['sha256'] == sha(data), path
            assert entry['bytes'] == len(data), path
        checked.append(path)
    proc.stdin.close()
    assert proc.wait() == 0
    assert set(checked) == set(tree), sorted(set(tree) - set(checked))
    assert [x['path'] for x in untracked] == ['ack-setup.exe']
    assert inv['revision'] == CHECKOUT
    assert inv['dirty'] and inv['changedPaths'] == ['?? ack-setup.exe']
    assert q['sourceCheckout'] == {k: v for k, v in inv.items() if k != 'files'}
    assert q['passed'] and q['status'] == 'passed'
    assert all(c['passed'] for c in q['cells'])
    assert all(c['passed'] for c in q['comparisons'])
    rehashed = {}

    def walk(value):
        if isinstance(value, dict):
            if isinstance(value.get('path'), str) and value.get('sha256') and ':' not in value['path']:
                path = 'source/' + value['path']
                data = z.read(path)
                assert sha(data) == value['sha256'], path
                if 'bytes' in value:
                    assert len(data) == value['bytes'], path
                rehashed[path] = sha(data)
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(q)
    assert pad['status'] == 'passed' and pad['failed'] == 0

with zipfile.ZipFile(ROOT / 'windows-installer.zip') as z:
    manifest = json.loads(z.read(next(n for n in z.namelist() if n.endswith('.manifest.json'))))
    artifact = manifest['artifact']
    data = z.read(artifact['filename'])
    assert len(data) == artifact['bytes'] and sha(data) == artifact['sha256']
    assert manifest['revision'] == CHECKOUT and manifest['sourceTree'] == TREE
    checksum = z.read(next(n for n in z.namelist() if n.endswith('.sha256'))).decode().strip()
    checksum_entries = {}
    for line in checksum.splitlines():
        digest, filename = line.split(maxsplit=1)
        filename = filename.lstrip('*')
        assert sha(z.read(filename)) == digest, filename
        checksum_entries[filename] = digest
    assert checksum_entries[artifact['filename']] == sha(data)
    assert len(checksum_entries) == 2
    assert untracked[0]['bytes'] == len(data) and untracked[0]['sha256'] == sha(data)

result = {
    'schemaVersion': 1,
    'pass': True,
    'run': 47194117116,
    'windowsJob': 144567321088,
    'repairSource': REV,
    'actualCheckout': CHECKOUT,
    'actualCheckoutParents': ['86472a9116c6750db79524a144ba7e86c5a5f254', REV],
    'actualTree': TREE,
    'checkoutTreeEqualsRepairTree': True,
    'trackedEntriesComparedToRepairGitBlobs': len(checked),
    'trackedRegularFilesRehashed': len(checked) - len(symlinks),
    'trackedSymlinkTargetsCompared': len(symlinks),
    'untracked': untracked,
    'rawSourceCheckout': q['sourceCheckout'],
    'sourceRecordCells': len(q['cells']),
    'sourceRecordComparisons': len(q['comparisons']),
    'retainedSourceRecordsRehashed': len(rehashed),
    'archivePaddingPassed': pad['passed'],
    'archivePaddingFailed': pad['failed'],
    'installer': artifact,
    'checksumFilesVerified': checksum_entries,
    'artifacts': [
        {'id': ident, 'name': name, 'bytes': (ROOT / name).stat().st_size,
         'sha256': sha((ROOT / name).read_bytes())}
        for ident, name in [(15772127378, 'windows-diagnostics.zip'),
                            (15772207203, 'windows-installer.zip')]
    ],
    'limits': [
        'Source/artifact binding and retained diagnostic receipts; no Windows installation or native full-interpreter execution claim.',
        'The Windows checkout reports an untracked generated installer. Its bytes match the delivered installer; the raw dirty state is preserved.',
        'Job log retrieval twice failed with connector Transport closed errors. Actual checkout is independently corroborated by the source inventory, installer manifest, and exact tracked Git-blob comparison.',
        'Initial audit attempts assumed regular-file hashes for symlinks and one checksum line. The corrected audit compares eight Git symlink targets and both checksum entries; no source or package mismatch was found.'
    ]
}
(ROOT / 'windows-review.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
