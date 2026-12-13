#!/usr/bin/env python3
"""Verify retained Linux/macOS target results without executing any target."""

import argparse
import collections
import datetime
import gzip
import hashlib
import json
import pathlib
import re
import stat
import subprocess
import zipfile

REV = '720a039eedeb062d4ffa9d570bc9e973cda91be8'
CHECKOUT = '5ed1f9d9d198e6f91f1e7df930e996a2db2fb0bc'
TREE = 'aaa144e84518bcb991c2d6fdb934cbe548d176fe'
RUN = 49139960811
PROFILES = {
    'linux-x86_64': ('linux-targets', 151162335960, 'linux'),
    'macos-x86_64': ('macos-targets', 151162336279, 'macos'),
}
QUALIFICATION_NAMES = {
    'linux-x86_64': {'bare-platforms', 'cpm-occam', 'dos', 'em22-fortran', 'em24-a68', 'em44-occam', 'linuxppc-occam'},
    'macos-x86_64': {'bare-platforms', 'em22-fortran', 'em24-a68', 'em44-occam'},
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_text())


def git_inventory(repo):
    """Hash immutable Git blobs once, including exact symlink targets."""
    raw = subprocess.check_output(['git', 'ls-tree', '-rz', REV], cwd=repo)
    files = {}
    objects = {}
    for row in raw.split(b'\0'):
        if not row:
            continue
        header, name = row.split(b'\t', 1)
        mode, kind, oid = header.decode().split()
        assert kind == 'blob'
        files[name.decode()] = (mode, oid)
        objects[oid] = None
    process = subprocess.Popen(['git', 'cat-file', '--batch'], cwd=repo,
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    for oid in objects:
        process.stdin.write((oid + '\n').encode())
        process.stdin.flush()
        header = process.stdout.readline().decode().strip().split()
        assert header[:2] == [oid, 'blob']
        size = int(header[2])
        data = process.stdout.read(size)
        assert len(data) == size and process.stdout.read(1) == b'\n'
        objects[oid] = {'bytes': size, 'sha256': sha(data)}
        if size < 4096:
            objects[oid]['smallBytes'] = data
    process.stdin.close()
    assert process.wait() == 0
    result = {}
    for path, (mode, oid) in files.items():
        blob = objects[oid]
        if mode == '120000':
            result[path] = {'path': path, 'type': 'symlink',
                            'target': blob['smallBytes'].decode()}
        else:
            assert mode in ('100644', '100755')
            result[path] = {'path': path, 'mode': int(mode[-3:], 8), 'type': 'file',
                            'bytes': blob['bytes'], 'sha256': blob['sha256']}
    return result


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', required=True, type=pathlib.Path)
parser.add_argument('--work', required=True, type=pathlib.Path)
parser.add_argument('--output-dir', required=True, type=pathlib.Path)
args = parser.parse_args()
repo = args.repo.resolve()
work = args.work.resolve()
dest = args.output_dir.resolve()
source = read(work / 'candidate-original.json')
merge = read(work / 'merge-original.json')
assert source['sha'] == REV and merge['sha'] == CHECKOUT
assert source['tree']['sha'] == merge['tree']['sha'] == TREE
assert REV in {p['sha'] for p in merge['parents']}
assert subprocess.check_output(['git', 'rev-parse', REV + '^{tree}'], cwd=repo, text=True).strip() == TREE
workflow = read(work / 'workflow-original.json')
jobs_record = read(work / 'jobs-original.json')
artifacts_record = read(work / 'artifacts-original.json')
assert workflow['id'] == RUN and workflow['head_sha'] == REV
assert workflow['event'] == 'pull_request'
assert workflow['status'] == 'completed' and workflow['conclusion'] == 'success'
jobs = {j['name']: j for j in jobs_record['jobs']}
artifacts = {a['id']: a for a in artifacts_record['artifacts']}
assert len(jobs) == len(jobs_record['jobs']) == 3
assert set(jobs) == {'linux-targets', 'macos-targets', 'windows-targets'}
assert len(artifacts) == len(artifacts_record['artifacts']) == 3
inventory = git_inventory(repo)
result = {
    'schemaVersion': 1,
    'verifiedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'status': 'passed',
    'scope': 'Verification of original Linux and Intel macOS target-matrix receipts, source bindings and downloaded ZIP identities. No compiler, emulator or target executable was rerun.',
    'source': {'publishedHead': REV, 'syntheticMergeCheckout': CHECKOUT,
               'identicalCompleteTree': TREE, 'gitEntriesHashed': len(inventory)},
    'workflow': {k: workflow[k] for k in ('id', 'name', 'head_sha', 'head_branch', 'status', 'conclusion', 'event', 'run_attempt', 'html_url')},
    'profiles': {},
}
result['source']['filesSha256'] = {
    p: inventory[p]['sha256'] for p in
    ('.github/workflows/target-matrix.yml', 'scripts/target-matrix.py', 'util/amisc/apelod.c')
}
raw = {'sourceCommit': source, 'syntheticMergeCommit': merge,
       'workflow': workflow, 'jobs': jobs_record, 'artifacts': artifacts_record,
       'profiles': {}}

for profile, (job_name, job_id, suffix) in PROFILES.items():
    job = jobs[job_name]
    assert job['id'] == job_id and job['run_id'] == RUN
    assert job['status'] == 'completed' and job['conclusion'] == 'success'
    if 'head_sha' in job:
        assert job['head_sha'] in (REV, CHECKOUT)
    meta = read(work / (profile + '-artifact-original.json'))
    assert artifacts[meta['id']] == meta
    assert meta['workflow_run']['id'] == RUN and meta['workflow_run']['head_sha'] == REV
    assert meta['name'] == 'ack-target-matrix-' + suffix + '-' + CHECKOUT
    zip_bytes = (work / (profile + '.zip')).read_bytes()
    assert len(zip_bytes) == meta['size_in_bytes']
    assert 'sha256:' + sha(zip_bytes) == meta['digest']
    folder = work / profile
    entries = {}
    with zipfile.ZipFile(work / (profile + '.zip')) as z:
        names = [entry.filename for entry in z.infolist()]
        assert len(names) == len(set(names))
        for entry in z.infolist():
            path = pathlib.PurePosixPath(entry.filename)
            assert not path.is_absolute() and '..' not in path.parts
            assert not stat.S_ISLNK(entry.external_attr >> 16)
            if entry.is_dir():
                continue
            data = z.read(entry)
            assert (folder / entry.filename).read_bytes() == data
            entries[entry.filename] = {'bytes': len(data), 'sha256': sha(data)}
    assert set(entries) == {str(p.relative_to(folder)) for p in folder.rglob('*') if p.is_file()}
    receipt_name = '.obj/target-matrix/receipt.json'
    receipt_bytes = (folder / receipt_name).read_bytes()
    receipt = json.loads(receipt_bytes)
    assert receipt['schema'] == 'ack-target-matrix/1'
    rows = receipt['platforms']
    counts = dict(collections.Counter(row['status'] for row in rows))
    counts = {key: counts.get(key, 0) for key in ('PASS', 'FAIL', 'SKIP')}
    assert counts == receipt['counts'] and counts['FAIL'] == 0
    assert len({row['name'] for row in rows}) == len(rows)
    assert all(row['status'] in counts for row in rows)
    log_bytes = (folder / 'target-matrix.txt').read_bytes()
    log = log_bytes.decode()
    total = '%d passed, %d failed, %d skipped' % (counts['PASS'], counts['FAIL'], counts['SKIP'])
    assert total in log
    for row in rows:
        assert re.search(r'^' + re.escape(row['name']) + r'\s+' + row['status'] + r'\b', log, re.M)
    qualifications = {}
    for name in sorted(entries):
        if not name.endswith('/qualification.json'):
            continue
        report = read(folder / name)
        q = {'bytes': entries[name]['bytes'], 'sha256': entries[name]['sha256']}
        revisions = [report[k] for k in ('sourceRevision', 'revision') if k in report]
        source_manifest = report.get('source')
        if isinstance(source_manifest, dict) and 'revision' in source_manifest:
            revisions.append(source_manifest['revision'])
        assert revisions and all(value == CHECKOUT for value in revisions)
        q['sourceRevision'] = CHECKOUT
        for key in ('status', 'scope', 'summary', 'sourceDirty', 'worktree_dirty'):
            if key in report:
                q[key] = report[key]
        if 'status' in report:
            assert report['status'] == 'passed'
        for key in ('cases', 'cells', 'results'):
            if key not in report:
                continue
            cells = report[key]
            assert isinstance(cells, list)
            q[key + 'Records'] = len(cells)
            if all('passed' in cell for cell in cells):
                assert all(cell['passed'] is True for cell in cells)
                q['reportedPassedRecords'] = len(cells)
            if key == 'results':
                q['resultKinds'] = dict(collections.Counter(cell['kind'] for cell in cells))
                q['resultCountNote'] = 'Result records have no per-record passed field; matrix PASS is retained without reinterpreting expected diagnostic exits.'
        q['sourceHashMapsVerified'] = {}
        for key in ('sourceSha256', 'sourcesSha256', 'source_sha256'):
            if key not in report:
                continue
            hashes = report[key]
            for path, value in hashes.items():
                assert inventory[path]['sha256'] == value, (name, path)
            q['sourceHashMapsVerified'][key] = len(hashes)
        if isinstance(source_manifest, dict) and 'files' in source_manifest:
            listed = {entry['path']: entry for entry in source_manifest['files']}
            assert len(listed) == len(source_manifest['files'])
            assert set(listed) == set(inventory) | {'target-matrix.txt'}
            for path, entry in inventory.items():
                if entry['type'] == 'symlink':
                    # Git records link type and target, not host symlink
                    # permission bits (777 on Linux; 755 on this macOS job).
                    actual = {k: v for k, v in listed[path].items() if k != 'mode'}
                    assert actual == entry, (name, path)
                else:
                    assert listed[path] == entry, (name, path)
            generated = listed['target-matrix.txt']
            assert generated['type'] == 'file'
            assert generated['bytes'] <= len(log_bytes)
            assert sha(log_bytes[:generated['bytes']]) == generated['sha256']
            assert source_manifest['dirty'] is True
            assert source_manifest['changedPaths'] == ['?? target-matrix.txt']
            q['sourceManifest'] = {
                'trackedEntriesVerified': len(inventory),
                'originalManifestSha256': source_manifest['sha256'],
                'recordedDirty': source_manifest['dirty'],
                'recordedChangedPaths': source_manifest['changedPaths'],
                'generatedLogSnapshot': generated,
                'generatedLogMatchesPrefixOfRetainedLog': True,
                'symlinkModesRecordedByHost': dict(collections.Counter(
                    str(entry['mode']) for entry in source_manifest['files']
                    if entry['type'] == 'symlink')),
                'symlinkModeNote': 'Link type and exact target are verified against Git; host-specific symlink permission bits are retained but are not encoded in the Git tree.',
            }
        qualifications[name] = q
    assert set(qualifications) == {'.obj/target-matrix/' + name + '/qualification.json' for name in QUALIFICATION_NAMES[profile]}
    result['profiles'][profile] = {
        'jobId': job_id, 'jobUrl': job['html_url'], 'conclusion': job['conclusion'],
        'artifact': {'id': meta['id'], 'name': meta['name'], 'bytes': len(zip_bytes),
                     'sha256': sha(zip_bytes), 'apiDigestVerified': True,
                     'safeMembersAndExtractedFilesVerified': len(entries)},
        'receipt': {'path': receipt_name, 'bytes': len(receipt_bytes), 'sha256': sha(receipt_bytes)},
        'log': {'path': 'target-matrix.txt', 'bytes': len(log_bytes), 'sha256': sha(log_bytes)},
        'reportedCounts': counts, 'platformRows': len(rows), 'platforms': rows,
        'qualificationReports': qualifications,
    }
    raw['profiles'][profile] = {
        'artifact': meta, 'matrixReceiptText': receipt_bytes.decode(),
        'targetMatrixText': log, 'zipEntries': entries,
    }

dest.mkdir(parents=True, exist_ok=True)
output = dest / 'apelod-target-matrix.json'
raw_path = dest / 'apelod-target-matrix-receipts.json.gz'
assert not output.exists() and not raw_path.exists()
raw_bytes = json.dumps(raw, indent=2).encode() + b'\n'
packed = gzip.compress(raw_bytes, mtime=0)
raw_path.write_bytes(packed)
result['rawReceipts'] = {'filename': raw_path.name, 'bytes': len(packed),
                         'sha256': sha(packed), 'uncompressedSha256': sha(raw_bytes)}
result['verifier'] = {'filename': 'verify-apelod-target-matrix.py',
                      'sha256': sha(pathlib.Path(__file__).read_bytes())}
result['limits'] = [
    'PASS/FAIL/SKIP counts are original matrix row results, not a count of individual program executions.',
    'Linux win32 is explicitly skipped because Wine was unavailable; native Windows execution is verified in the separate Windows target receipt.',
    'Intel macOS cpm is explicitly skipped by the matrix host policy as qualified on Linux only; it is not counted as a Mac runtime pass.',
    'This audit does not rerun targets or reinterpret qualification records whose original schemas do not contain a passed field.',
    'The compact retained payload includes original matrix receipts, logs, API metadata and all ZIP-entry hashes; full qualification JSON and generated binaries remain in the identified original ZIPs.',
]
output.write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps({'status': 'passed', 'receipt': str(output), 'receiptSha256': sha(output.read_bytes()),
                  'rawReceipts': result['rawReceipts'],
                  'profiles': {k: v['reportedCounts'] for k, v in result['profiles'].items()}}, indent=2))
