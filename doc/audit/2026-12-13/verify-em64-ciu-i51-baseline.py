#!/usr/bin/env python3
"""Verify the corrected full-push i51 inputs and compare an outside-tree refresh."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT = Path('/tmp/ack-604bb2ca1be0')
WORK = Path(__file__).resolve().parent / 'i51'
REV = '4160067e1ef91a4ac9ec4321be9442f726d28228'
TREE = '77f1ebda503fad758524517b3ae6d1dc62be57f1'
RUN = 49161746714
sha = lambda data: hashlib.sha256(data).hexdigest()
digest = lambda path: sha(path.read_bytes())
load = lambda path: json.loads(path.read_bytes())


def differences(before, after, path=''):
    if isinstance(before, dict) and isinstance(after, dict):
        rows = []
        for key in sorted(set(before) | set(after)):
            name = path + '.' + key if path else key
            if key not in before or key not in after:
                rows.append({'field': name, 'before': before.get(key), 'after': after.get(key)})
            else:
                rows.extend(differences(before[key], after[key], name))
        return rows
    return [] if before == after else [{'field': path, 'before': before, 'after': after}]


def main():
    metadata = load(WORK.parent / 'github-metadata.json')
    artifact = load(WORK / 'github-artifact.json')
    workflow = metadata['workflow']
    assert workflow['id'] == RUN and workflow['head_sha'] == REV
    assert workflow['event'] == 'push' and workflow['status'] == 'completed' and workflow['conclusion'] == 'success'
    assert artifact['name'] == 'ack-i51-baseline-' + REV
    assert artifact['workflow_run']['id'] == RUN and artifact['workflow_run']['head_sha'] == REV
    assert not artifact['expired']
    paths = ('i51-sweep.json', 'i51-languages/qualification.json')
    archive_path = WORK / 'original.zip'
    extraction_path = WORK / 'extraction.json'
    if archive_path.exists():
        assert archive_path.stat().st_size == artifact['size_in_bytes']
        assert 'sha256:' + digest(archive_path) == artifact['digest']
        entries = []
        with zipfile.ZipFile(archive_path) as archive:
            names = archive.namelist()
            assert len(set(names)) == len(names)
            assert set(name for name in names if not name.endswith('/')) == set(paths)
            for name in paths:
                data = archive.read(name)
                json.loads(data)
                target = WORK / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                assert target.read_bytes() == data
                entries.append({'file': name, 'bytes': len(data), 'sha256': sha(data)})
        extraction_path.write_text(json.dumps({'artifact': artifact, 'members': entries,
                                               'originalZipBytes': archive_path.stat().st_size,
                                               'originalZipSha256': digest(archive_path)}, indent=2) + '\n')
        archive_path.unlink()
    extraction = load(extraction_path)
    assert extraction['artifact'] == artifact
    assert len(extraction['members']) == 2 and {row['file'] for row in extraction['members']} == set(paths)
    for row in extraction['members']:
        path = WORK / row['file']
        assert path.stat().st_size == row['bytes'] and digest(path) == row['sha256']
    pinned = {}
    for name in ('scripts/i51-baseline.py', 'tests/i51/baseline.json'):
        blob = subprocess.check_output(['git', 'show', REV + ':' + name], cwd=ROOT)
        assert (ROOT / name).read_bytes() == blob
        target = WORK / ('tracked-baseline.json' if name.endswith('.json') else 'i51-baseline.py')
        target.write_bytes(blob)
        pinned[name] = sha(blob)
    tracked = WORK / 'tracked-baseline.json'
    generated = WORK / 'refreshed-baseline.json'
    arguments = [sys.executable, str(WORK / 'i51-baseline.py'), '--sweep', str(WORK / paths[0]),
                 '--languages', str(WORK / paths[1])]
    results = []
    for name, options in (('gate', ['--baseline', str(tracked)]),
                          ('refresh-outside-repository', ['--baseline', str(generated), '--update'])):
        process = subprocess.run(arguments + options, cwd=WORK, capture_output=True, text=True, timeout=30)
        row = {'name': name, 'command': arguments + options, 'returncode': process.returncode,
               'stdout': process.stdout, 'stderr': process.stderr}
        results.append(row)
        (WORK / (name + '-process.json')).write_text(json.dumps(row, indent=2) + '\n')
        assert process.returncode == 0 and not process.stderr, row
    before, after = load(tracked), load(generated)
    changed = differences(before, after)
    byte_identical = tracked.read_bytes() == generated.read_bytes()
    assert (ROOT / 'tests/i51/baseline.json').read_bytes() == tracked.read_bytes()
    assert subprocess.check_output(['git', 'rev-parse', REV + '^{tree}'], cwd=ROOT, text=True).strip() == TREE
    result = {'schemaVersion': 1, 'status': 'passed' if not changed and byte_identical else 'review-required',
              'source': {'revision': REV, 'tree': TREE, 'sha256': pinned},
              'workflowRun': RUN, 'workflowUrl': workflow['html_url'],
              'artifact': artifact, 'extraction': extraction,
              'paritySweepTests': len(after['sweep']['tests']), 'languageMatrixCells': len(after['languages']),
              'gatePassed': True, 'refreshPerformedOutsideRepository': True,
              'measurementsIdentical': not changed, 'baselineBytesIdentical': byte_identical,
              'trackedBaselineSha256': digest(tracked), 'refreshedBaselineSha256': digest(generated),
              'differences': changed, 'processes': results,
              'frozenBaselineUnmodified': True, 'originalZipRemoved': not archive_path.exists(),
              'scope': 'Original corrected full-push i51 sweep/language inputs, normal gate and exact ' 
                       'outside-tree baseline refresh; no ACK build or tracked-file modification.'}
    output = WORK / 'em64-ciu-i51-baseline.json'
    output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({key: value for key, value in result.items()
                      if key not in ('artifact', 'extraction', 'source', 'processes')}, indent=2))
    return 0 if result['status'] == 'passed' else 2


if __name__ == '__main__':
    raise SystemExit(main())
