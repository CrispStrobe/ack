#!/usr/bin/env python3
"""Collect a source-bound original artifact; never alter repository source."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import urllib.request
import zipfile

REV = '891e676b8a97a133aae49a0d0fa030cb2c0bb7a4'
RUN = 49237808513
REPO = Path('/workspace/scratch/eb75d2912d4a/ack')
WORK = Path(__file__).resolve().parent
API = runpy.run_path(str(REPO / 'doc/audit/2026-12-13/verify-sdk-artifact-downloads.py'))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(chunk)
    return result.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stem', required=True)
    args = parser.parse_args()
    stem = args.stem
    require(stem in {*API['PREFIXES'], 'linux-package', 'staged-attempt1', 'staged-attempt2'}, 'unexpected artifact stem')
    request_path = WORK / 'download-records' / (stem + '-request.json')
    record_path = WORK / 'download-records' / (stem + '-original.json')
    original = API['load'](record_path)
    prefix = ('ack-release-linux-' if stem == 'linux-package' else
              'ack-staged-' if stem in ('staged-attempt1', 'staged-attempt2') else API['PREFIXES'][stem])
    require(original['name'] == prefix + REV and original['expired'] is False,
            'artifact name or expiry mismatch')
    require(original['workflow_run']['id'] == RUN
            and original['workflow_run']['head_sha'] == REV,
            'artifact source or workflow mismatch')
    expected = original['digest'].removeprefix('sha256:')
    require(original['digest'] == 'sha256:' + expected and len(expected) == 64,
            'missing original digest')
    archive_path = WORK / (stem + '.zip')
    if not archive_path.exists():
        request = API['load'](request_path)
        require(request['artifact_id'] == original['id'], 'download artifact ID mismatch')
        partial = archive_path.with_suffix('.zip.partial')
        require(not partial.exists(), 'incomplete download already exists')
        with urllib.request.urlopen(request['file_uri']['download_url'], timeout=60) as source, partial.open('xb') as target:
            shutil.copyfileobj(source, target, 1024 * 1024)
        require(partial.stat().st_size == original['size_in_bytes']
                and digest(partial) == expected, 'original ZIP digest or size mismatch')
        partial.rename(archive_path)
    require(archive_path.stat().st_size == original['size_in_bytes']
            and digest(archive_path) == expected, 'stored ZIP digest or size mismatch')
    request_path.unlink(missing_ok=True)
    root = WORK / stem
    if not root.exists():
        with zipfile.ZipFile(archive_path) as archive:
            checked = []
            paths, files, directories = set(), set(), set()
            for entry in archive.infolist():
                name, directory = API['member_name'](entry)
                require(name not in paths, 'duplicate ZIP path: ' + name)
                paths.add(name)
                parts = name.split('/')
                directories.update('/'.join(parts[:index]) for index in range(1, len(parts)))
                (directories if directory else files).add(name)
                checked.append((entry, name, directory))
            require(files and not files & directories, 'file/directory ZIP collision')
            root.mkdir()
            for name in sorted(directories):
                (root / name).mkdir(parents=True, exist_ok=True)
            for entry, name, directory in checked:
                if directory:
                    continue
                target = root / name
                with archive.open(entry) as source, target.open('xb') as output:
                    shutil.copyfileobj(source, output, 1024 * 1024)
    inventory = API['compare_zip'](archive_path, root)
    normalized = dict(id=original['id'], name=archive_path.name,
                      upstreamName=original['name'], revision=REV, stem=stem,
                      workflowRunId=RUN, bytes=original['size_in_bytes'], sha256=expected)
    (WORK / (stem + '-artifact.json')).write_text(json.dumps(normalized, indent=2) + '\n')
    receipt = dict(schema='ack-sdk-original-artifact-collection/1', status='passed',
                   original=original, normalized=normalized, extractedInventory=inventory,
                   collectorSha256=digest(Path(__file__)))
    (WORK / 'download-records' / (stem + '-verified.json')).write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(dict(stem=stem, status='passed', id=original['id'],
                         bytes=original['size_in_bytes'], sha256=expected,
                         files=inventory['fileCount'])))


if __name__ == '__main__':
    main()
