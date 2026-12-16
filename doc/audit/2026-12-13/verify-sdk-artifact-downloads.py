#!/usr/bin/env python3
"""Bind seven downloaded SDK rehearsal artifacts to their original GitHub records.

This verifies the original ZIPs and their extracted trees without extracting or
executing anything, and binds them to the successful rehearsal and full push CI
records. Run before verify-sdk-rehearsal.py; package semantics and the complete
rehearsal job inventory remain that verifier's responsibility. The raw API input
is the artifact array in github-artifacts-original.json, not a normalized
substitute. The caller must obtain these API records from the trusted repository.
"""

import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import zipfile


PREFIXES = {
    'staged': 'ack-staged-',
    'linux-check': 'ack-package-check-release-',
    'arm64-check': 'ack-package-check-darwin-arm64-',
    'x86_64-check': 'ack-package-check-darwin-x86_64-',
    'targets-linux': 'ack-target-matrix-linux-',
    'targets-macos': 'ack-target-matrix-macos-',
    'targets-windows': 'ack-target-matrix-windows-',
}
CHUNK = 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def regular(path):
    require(stat.S_ISREG(path.lstat().st_mode), f'not a regular file: {path}')


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f'duplicate JSON key: {key}')
        result[key] = value
    return result


def load(path):
    regular(path)
    return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_object)


def digest(path):
    regular(path)
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(CHUNK), b''):
            result.update(block)
    return result.hexdigest()


def positive_integer(value):
    return type(value) is int and value > 0


def input_identity(path):
    return {'name': path.name, 'bytes': path.stat().st_size, 'sha256': digest(path)}


def successful_workflow(record, revision, events, description):
    require(isinstance(record, dict) and positive_integer(record.get('id')),
            f'invalid {description} workflow record')
    require(record.get('head_sha') == revision and record.get('event') in events,
            f'{description} source or event mismatch')
    require(record.get('status') == 'completed' and record.get('conclusion') == 'success',
            f'{description} workflow is not successfully completed')
    return {key: record.get(key) for key in
            ('id', 'name', 'head_sha', 'event', 'status', 'conclusion',
             'path', 'run_attempt', 'html_url')}


def bound_jobs(records, run_id, description):
    require(isinstance(records, list) and records, f'missing {description} jobs')
    ids = set()
    for record in records:
        require(isinstance(record, dict) and positive_integer(record.get('id')),
                f'invalid {description} job record')
        require(record['id'] not in ids, f'duplicate {description} job id')
        ids.add(record['id'])
        require(type(record.get('run_id')) is int and record['run_id'] == run_id,
                f'{description} job belongs to another workflow run')
        require(record.get('status') == 'completed'
                and record.get('conclusion') in ('success', 'skipped'),
                f'{description} job is not successfully completed or skipped')
    return sorted(ids)


def verify_workflows(work, revision, run_id, normalized):
    metadata_path = work / 'github-metadata.json'
    metadata = load(metadata_path)
    require(isinstance(metadata, dict), 'invalid rehearsal metadata')
    workflow = successful_workflow(metadata.get('workflow'), revision,
                                   ('push', 'workflow_dispatch'), 'rehearsal')
    require(workflow['id'] == run_id, 'rehearsal workflow id differs from selected artifact run')
    rehearsal_jobs = bound_jobs(metadata.get('jobs'), run_id, 'rehearsal')
    artifacts = metadata.get('artifacts')
    require(isinstance(artifacts, list) and len(artifacts) == len(PREFIXES),
            'rehearsal metadata must contain the seven normalized artifacts')
    seen = set()
    for artifact in artifacts:
        require(isinstance(artifact, dict) and artifact.get('stem') in normalized,
                'unexpected normalized rehearsal artifact')
        stem = artifact['stem']
        require(stem not in seen and artifact == normalized[stem],
                f'duplicate or mismatched normalized rehearsal artifact: {stem}')
        seen.add(stem)
    require(seen == PREFIXES.keys(), 'rehearsal metadata artifact set is incomplete')

    selected_path = work / 'source-ci.json'
    original_path = work / 'source-ci-original.json'
    selected = load(selected_path)
    original = load(original_path)
    require(isinstance(selected, list) and all(isinstance(item, dict) for item in selected),
            'source-ci.json must contain workflow records')
    ccpp = [item for item in selected if item.get('name') == 'C/C++ CI']
    require(len(ccpp) == 1, 'select exactly one successful full push C/C++ CI run')
    source = successful_workflow(ccpp[0], revision, ('push',), 'source CI')
    require(isinstance(original, dict) and type(original.get('schemaVersion')) is int
            and original['schemaVersion'] == 1, 'invalid original source CI input')
    require(original.get('workflow') == ccpp[0],
            'selected source CI workflow differs from the original record')
    source_jobs = bound_jobs(original.get('jobs'), source['id'], 'source CI')
    linux = [job for job in original['jobs'] if job.get('name') == 'build-linux']
    require(len(linux) == 1 and linux[0]['conclusion'] == 'success',
            'source CI lacks a successful full Linux build job')
    return {'rehearsal': {'workflow': workflow, 'jobIds': rehearsal_jobs,
                          'input': input_identity(metadata_path),
                          'normalizedArtifactSetMatches': True},
            'sourcePushCI': {'workflow': source, 'jobIds': source_jobs,
                             'successfulLinuxJobId': linux[0]['id'],
                             'selectedWorkflowMatchesOriginal': True,
                             'selectedInput': input_identity(selected_path),
                             'originalInput': input_identity(original_path)}}


def walk_error(error):
    raise error


def member_name(info):
    name = info.orig_filename
    require(name == info.filename and name and '\\' not in name
            and ':' not in name and not any(ord(c) < 32 or ord(c) == 127 for c in name),
            f'unsafe ZIP member name: {name!r}')
    directory = name.endswith('/')
    parts = (name[:-1] if directory else name).split('/')
    require(all(part not in ('', '.', '..') for part in parts),
            f'noncanonical ZIP member name: {name!r}')
    kind = stat.S_IFMT(info.external_attr >> 16)
    expected = stat.S_IFDIR if directory else stat.S_IFREG
    require(kind in (0, expected), f'nonregular or inconsistent ZIP member: {name!r}')
    require(not directory or info.file_size == 0, f'nonempty ZIP directory: {name!r}')
    return '/'.join(parts), directory


def compare_zip(archive_path, root):
    require(stat.S_ISDIR(root.lstat().st_mode), f'not a real directory: {root}')
    files, directories, names = {}, set(), set()
    with zipfile.ZipFile(archive_path) as archive:
        for info in archive.infolist():
            name, directory = member_name(info)
            require(name not in names, f'duplicate ZIP path: {name}')
            names.add(name)
            parts = name.split('/')
            directories.update('/'.join(parts[:i]) for i in range(1, len(parts)))
            if directory:
                directories.add(name)
            else:
                files[name] = info
        require(files and not files.keys() & directories,
                f'empty ZIP or file/directory collision: {archive_path.name}')

        actual_files, actual_directories = set(), set()
        for parent, subdirs, entries in os.walk(root, followlinks=False, onerror=walk_error):
            for entry in subdirs + entries:
                path = Path(parent) / entry
                name = path.relative_to(root).as_posix()
                mode = path.lstat().st_mode
                if stat.S_ISDIR(mode):
                    actual_directories.add(name)
                else:
                    require(stat.S_ISREG(mode), f'nonregular extracted path: {path}')
                    actual_files.add(name)
        require(actual_files == files.keys(),
                f'extracted file inventory differs for {archive_path.name}: '
                f'missing={sorted(files.keys() - actual_files)}, '
                f'extra={sorted(actual_files - files.keys())}')
        require(actual_directories == directories,
                f'extracted directory inventory differs for {archive_path.name}: '
                f'missing={sorted(directories - actual_directories)}, '
                f'extra={sorted(actual_directories - directories)}')

        inventory = []
        for name, info in sorted(files.items()):
            path = root / name
            require(path.stat().st_size == info.file_size, f'extracted size differs: {path}')
            hashed = hashlib.sha256()
            with archive.open(info) as original, path.open('rb') as extracted:
                while True:
                    block = original.read(CHUNK)
                    require(extracted.read(CHUNK) == block, f'extracted bytes differ: {path}')
                    if not block:
                        break
                    hashed.update(block)
            inventory.append({'name': name, 'bytes': info.file_size,
                              'sha256': hashed.hexdigest()})
    return {'files': inventory, 'directories': sorted(directories),
            'fileCount': len(inventory), 'memberCount': len(names)}


def audit(work, revision, run_id):
    raw_path = work / 'github-artifacts-original.json'
    originals = load(raw_path)
    require(isinstance(originals, list) and originals, 'original API input must be an artifact array')
    by_name, ids = {}, set()
    for record in originals:
        require(isinstance(record, dict), 'original API artifact must be an object')
        require(positive_integer(record.get('id')) and isinstance(record.get('name'), str),
                'original API artifact has an invalid id or name')
        require(record['id'] not in ids and record['name'] not in by_name,
                'original API artifact ids and names must be unique')
        ids.add(record['id'])
        by_name[record['name']] = record

    normalized = {}
    for stem in ('staged', 'linux-check', 'arm64-check', 'x86_64-check'):
        normalized[stem] = load(work / (stem + '-artifact.json'))
    targets = load(work / 'target-artifacts.json')
    require(isinstance(targets, list) and len(targets) == 3,
            'target-artifacts.json must contain exactly three records')
    for record in targets:
        require(isinstance(record, dict) and record.get('stem') in PREFIXES
                and record['stem'].startswith('targets-') and record['stem'] not in normalized,
                'duplicate or unexpected normalized target artifact')
        normalized[record['stem']] = record
    require(normalized.keys() == PREFIXES.keys(), 'the seven required artifact records are missing')
    workflows = verify_workflows(work, revision, run_id, normalized)

    checked = {}
    for stem, prefix in PREFIXES.items():
        upstream = prefix + revision
        require(upstream in by_name, f'missing original API artifact: {upstream}')
        original, info = by_name[upstream], normalized[stem]
        require(isinstance(info, dict), f'normalized {stem} artifact must be an object')
        require(info.get('stem') == stem and info.get('name') == stem + '.zip'
                and info.get('upstreamName') == upstream and info.get('revision') == revision,
                f'normalized identity mismatch: {stem}')
        require(positive_integer(info.get('id')) and info['id'] == original['id']
                and type(info.get('workflowRunId')) is int and info['workflowRunId'] == run_id,
                f'normalized API id or workflow mismatch: {stem}')
        require(original.get('expired') is False, f'expired or unknown API artifact: {stem}')
        source = original.get('workflow_run')
        require(isinstance(source, dict) and type(source.get('id')) is int
                and source['id'] == run_id and source.get('head_sha') == revision,
                f'original API workflow/source mismatch: {stem}')
        require(positive_integer(original.get('size_in_bytes'))
                and type(info.get('bytes')) is int and info['bytes'] == original['size_in_bytes'],
                f'original API and normalized sizes differ: {stem}')
        checksum = info.get('sha256')
        require(isinstance(checksum, str) and re.fullmatch(r'[0-9a-f]{64}', checksum)
                and original.get('digest') == 'sha256:' + checksum,
                f'original API and normalized digests differ: {stem}')
        payload = work / info['name']
        regular(payload)
        require(payload.stat().st_size == info['bytes'] and digest(payload) == checksum,
                f'download does not match the original API digest/size: {stem}')
        checked[stem] = {'originalApiRecord': original, 'normalizedRecord': info,
                         'verifiedSha256': checksum, 'verifiedBytes': info['bytes'],
                         'extractedInventory': compare_zip(payload, work / stem)}

    return {'schema': 'ack-sdk-artifact-downloads/1', 'status': 'passed',
            'observedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'revision': revision, 'workflowRunId': run_id,
            'scope': 'Original GitHub API source/run identities, unexpired artifact records, '
                     'ZIP hashes and sizes, safe members and exact extracted inventories. '
                     'Successful rehearsal and exact-source full push CI records are cross-bound. '
                     'This does not independently authenticate the API download or qualify package execution.',
            'workflowProvenance': workflows,
            'originalApiInput': {'name': raw_path.name, 'bytes': raw_path.stat().st_size,
                                 'sha256': digest(raw_path), 'recordCount': len(originals)},
            'artifactCount': len(checked), 'artifacts': checked}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--run-id', required=True, type=int)
    args = parser.parse_args()
    require(re.fullmatch(r'[0-9a-f]{40}', args.revision), 'revision must be a full Git SHA')
    require(args.run_id > 0, 'run id must be positive')
    work = args.work.resolve(strict=True)
    result = audit(work, args.revision, args.run_id)
    reports = work / 'reports'
    if reports.exists() or reports.is_symlink():
        require(stat.S_ISDIR(reports.lstat().st_mode), 'reports must be a real directory')
    else:
        reports.mkdir()
    output = reports / 'sdk-artifact-downloads.json'
    if output.exists() or output.is_symlink():
        regular(output)
    output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': 'passed', 'revision': args.revision,
                      'workflowRunId': args.run_id, 'artifacts': result['artifactCount'],
                      'files': sum(x['extractedInventory']['fileCount']
                                   for x in result['artifacts'].values()),
                      'report': str(output), 'reportSha256': digest(output)}))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError) as error:
        print(f'artifact verification failed: {error}', file=sys.stderr)
        sys.exit(1)
