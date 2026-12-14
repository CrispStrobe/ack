#!/usr/bin/env python3
"""Verify SDK rehearsal downloads selected by ID across recorded retry attempts.

Keep the historical seven ZIPs, normalized *-artifact.json files,
github-metadata.json (the complete current workflow and canonical latest jobs),
source-ci.json and source-ci-original.json inputs. Additional inputs are:

* github-artifacts-original.json: the complete, unchanged original artifact array
  or {total_count, artifacts} API response, including duplicate names;
* github-jobs-original.json: all original job objects from filter=all;
* github-attempts-original.json: complete workflow objects for attempts 1..N;
* artifact-selection.json: {schema: "ack-sdk-artifact-selection/1", revision,
  workflowRunId, artifacts: {stem: {artifactId, jobId, stepNumber}}}.

All seven selections are mandatory. jobId identifies the original execution,
not a later carried-forward job record; stepNumber identifies its upload step.
No input is rewritten, no ZIP is extracted and no compiler is executed. A
successful receipt still requires the separate historical semantic/package
audit. Failed reruns replace this verifier's own report with a failed status.
"""

import argparse
import datetime
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[1]
HISTORICAL = ROOT / 'doc/audit/2026-12-13/verify-sdk-artifact-downloads.py'
spec = importlib.util.spec_from_file_location('sdk_downloads_historical', HISTORICAL)
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
require, load, digest = old.require, old.load, old.digest
positive_integer, PREFIXES = old.positive_integer, old.PREFIXES

PRODUCERS = {
    'staged': 'stage',
    'linux-check': 'build-linux',
    'arm64-check': 'build-macos (arm64)',
    'x86_64-check': 'build-macos (x86_64)',
    'targets-linux': 'targets / linux-targets',
    'targets-macos': 'targets / macos-targets',
    'targets-windows': 'targets / windows-targets',
}
UPLOAD_NAMES = {
    'linux-check': 'Upload package qualification diagnostics',
    'arm64-check': 'Upload macOS package qualification diagnostics',
    'x86_64-check': 'Upload macOS package qualification diagnostics',
    'targets-linux': 'Preserve the target matrix receipt',
    'targets-macos': 'Preserve the target matrix receipt',
    'targets-windows': 'Preserve the target matrix receipt',
}
REQUIRED_JOBS = set(PRODUCERS.values()) | {'source', 'build-windows', 'wasm / package'}
EXECUTION_FIELDS = ('name', 'head_sha', 'started_at', 'completed_at', 'runner_id',
                    'runner_name', 'runner_group_name',
                    'labels', 'steps', 'status', 'conclusion')
SCHEMA = 'ack-sdk-artifact-downloads/2'
SCOPE = ('Original artifact IDs, retry execution lineage, ZIP bytes and exact extracted '
         'inventories only. Complete staging and successful workflow/source gates are '
         'required. This does not authenticate supplied API records or qualify package '
         'semantics, installation or execution; run the unchanged semantic audit next.')


def timestamp(value, description):
    require(isinstance(value, str) and
            re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z', value),
            f'invalid {description} timestamp')
    return datetime.datetime.fromisoformat(value[:-1] + '+00:00')


def records(value, field):
    """Accept a preserved array or one complete API response, never a partial page."""
    if isinstance(value, dict):
        rows = value.get(field)
        require(isinstance(rows, list) and positive_integer(value.get('total_count'))
                and value['total_count'] == len(rows), f'incomplete original {field} response')
    else:
        rows = value
    require(isinstance(rows, list) and rows, f'missing original {field} array')
    return rows


def same(left, right):
    # Python considers True == 1; original JSON field types are significant.
    return json.dumps(left, sort_keys=True, separators=(',', ':')) == \
        json.dumps(right, sort_keys=True, separators=(',', ':'))


def same_execution(left, right):
    # GitHub's original retry records use 0 for no runner group and null in
    # the carried-forward copy. Actual runner identity stays exact. Keep both
    # original group values in the receipt instead of changing either input.
    if 'runner_group_id' not in left or 'runner_group_id' not in right:
        return False
    groups = (left['runner_group_id'], right['runner_group_id'])
    if not all(value is None or (type(value) is int and value >= 0) for value in groups):
        return False
    group_matches = same(*groups) or all(value is None or value == 0 for value in groups)
    return group_matches and all(field in left and field in right and same(left[field], right[field])
                                 for field in EXECUTION_FIELDS)


def original_execution(job, attempt):
    return (timestamp(attempt['run_started_at'], 'producer attempt start') <=
            timestamp(job.get('created_at'), 'producer creation') <=
            timestamp(job.get('started_at'), 'producer start') <=
            timestamp(job.get('completed_at'), 'producer end') <=
            timestamp(attempt['updated_at'], 'producer attempt end')
            and positive_integer(job.get('runner_id'))
            and isinstance(job.get('runner_name'), str) and bool(job['runner_name']))


def repository_id(workflow):
    repo, head_repo = workflow.get('repository'), workflow.get('head_repository')
    require(isinstance(repo, dict) and isinstance(head_repo, dict)
            and positive_integer(repo.get('id')) and type(head_repo.get('id')) is int
            and head_repo['id'] == repo['id']
            and repo.get('full_name') == head_repo.get('full_name') == 'CrispStrobe/ack',
            'workflow repository identity mismatch')
    return repo['id']


def job_history(metadata, jobs_input, attempts_input, revision, run_id):
    """Bind unmodified canonical latest jobs to every retained attempt.

    Failed earlier jobs are allowed in the history. This function intentionally
    does not bless the current conclusion; the audit's full-workflow gate does.
    It is also used to inspect historical partial inputs in the regression.
    """
    workflow = metadata.get('workflow')
    require(isinstance(workflow, dict) and type(workflow.get('id')) is int
            and workflow['id'] == run_id and workflow.get('head_sha') == revision
            and workflow.get('path') == '.github/workflows/release.yml'
            and workflow.get('name') == 'Compiler packages and versioned releases'
            and workflow.get('event') in ('push', 'workflow_dispatch')
            and positive_integer(workflow.get('run_attempt')), 'rehearsal workflow identity mismatch')
    repo_id = repository_id(workflow)
    current_attempt = workflow['run_attempt']
    attempts = records(attempts_input, 'workflow_runs')
    by_attempt = {}
    for attempt in attempts:
        require(isinstance(attempt, dict) and positive_integer(attempt.get('run_attempt')),
                'invalid original workflow attempt')
        number = attempt['run_attempt']
        require(number not in by_attempt, 'duplicate original workflow attempt')
        require(type(attempt.get('id')) is int and attempt['id'] == run_id
                and attempt.get('head_sha') == revision and repository_id(attempt) == repo_id
                and all(attempt.get(key) == workflow.get(key) for key in
                        ('path', 'name', 'event', 'head_branch'))
                and attempt.get('status') == 'completed'
                and attempt.get('conclusion') in ('success', 'failure', 'cancelled', 'timed_out'),
                'original workflow attempt source/run/status mismatch')
        start = timestamp(attempt.get('run_started_at'), 'attempt start')
        require(start <= timestamp(attempt.get('updated_at'), 'attempt end'),
                'original workflow attempt time order')
        by_attempt[number] = attempt
    require(set(by_attempt) == set(range(1, current_attempt + 1)),
            'original workflow attempts are incomplete')
    require(same(by_attempt[current_attempt], workflow),
            'current workflow differs from its original attempt record')
    for number in range(2, current_attempt + 1):
        require(timestamp(by_attempt[number]['run_started_at'], 'attempt start') >=
                timestamp(by_attempt[number - 1]['updated_at'], 'previous attempt end'),
                'overlapping or reversed workflow attempts')

    jobs = records(jobs_input, 'jobs')
    by_id, per_attempt = {}, {number: {} for number in by_attempt}
    for job in jobs:
        require(isinstance(job, dict) and positive_integer(job.get('id'))
                and job['id'] not in by_id, 'invalid or duplicate original job id')
        require(type(job.get('run_id')) is int and job['run_id'] == run_id
                and job.get('head_sha') == revision and positive_integer(job.get('run_attempt'))
                and job['run_attempt'] in by_attempt and isinstance(job.get('name'), str)
                and job['name'] and job.get('status') == 'completed',
                'original job source/run/attempt/status mismatch')
        group = per_attempt[job['run_attempt']]
        require(job['name'] not in group, 'duplicate original job name within an attempt')
        group[job['name']], by_id[job['id']] = job, job
    latest = metadata.get('jobs')
    require(isinstance(latest, list) and latest, 'missing canonical latest jobs')
    effective = {}
    for job in latest:
        require(isinstance(job, dict) and positive_integer(job.get('id'))
                and job.get('name') not in effective and job['id'] in by_id
                and same(job, by_id[job['id']]) and job['run_attempt'] == current_attempt,
                'canonical latest job differs from original all-attempt record')
        effective[job['name']] = job
    require(same(effective, per_attempt[current_attempt]), 'canonical latest job inventory is incomplete')
    require(all(set(group) == set(effective) for group in per_attempt.values()),
            'original all-attempt job inventory is incomplete')
    origins = {}
    for name, current in effective.items():
        if current.get('conclusion') != 'success':
            continue
        matches = [job for job in jobs if same_execution(job, current)
                   and original_execution(job, by_attempt[job['run_attempt']])]
        require(len(matches) == 1, 'successful latest job has no unique original execution: ' + name)
        origins[name] = matches[0]
    return {'workflow': workflow, 'repositoryId': repo_id, 'attempts': by_attempt,
            'jobs': by_id, 'latest': effective, 'origins': origins,
            'rawJobs': jobs, 'rawAttempts': attempts}


def artifact_index(originals_input, revision, run_id, repo_id):
    originals = records(originals_input, 'artifacts')
    by_id = {}
    for item in originals:
        require(isinstance(item, dict) and positive_integer(item.get('id'))
                and item['id'] not in by_id and isinstance(item.get('name'), str)
                and item['name'], 'invalid or duplicate original artifact id')
        source = item.get('workflow_run')
        require(isinstance(source, dict) and type(source.get('id')) is int
                and source['id'] == run_id and source.get('head_sha') == revision
                and type(source.get('repository_id')) is int and source['repository_id'] == repo_id
                and type(source.get('head_repository_id')) is int
                and source['head_repository_id'] == repo_id, 'original artifact source/run mismatch')
        by_id[item['id']] = item
    return originals, by_id


def bind_artifact(stem, choice, original, history):
    require(isinstance(choice, dict) and set(choice) == {'artifactId', 'jobId', 'stepNumber'}
            and all(positive_integer(value) for value in choice.values()),
            f'invalid explicit artifact selection: {stem}')
    require(choice['artifactId'] == original['id'], f'artifact ID selection mismatch: {stem}')
    producer = history['jobs'].get(choice['jobId'])
    current = history['latest'].get(PRODUCERS[stem])
    require(producer is not None and current is not None
            and producer['name'] == current['name'] == PRODUCERS[stem]
            and producer.get('conclusion') == current.get('conclusion') == 'success',
            f'selected producer or latest job did not succeed: {stem}')
    require(same_execution(producer, current),
            f'selected producer was superseded by a different execution: {stem}')
    started = timestamp(producer.get('started_at'), 'producer start')
    finished = timestamp(producer.get('completed_at'), 'producer end')
    attempt = history['attempts'][producer['run_attempt']]
    require(original_execution(producer, attempt)
            and producer['id'] == history['origins'][producer['name']]['id'],
            f'selected producer is not an original assigned execution: {stem}')
    steps = producer.get('steps')
    require(isinstance(steps, list) and steps, f'missing producer steps: {stem}')
    numbers = set()
    for step in steps:
        require(isinstance(step, dict) and positive_integer(step.get('number'))
                and step['number'] not in numbers, f'invalid or duplicate producer step: {stem}')
        numbers.add(step['number'])
    upload = next((step for step in steps if step['number'] == choice['stepNumber']), None)
    require(upload is not None and upload.get('status') == 'completed'
            and upload.get('conclusion') == 'success', f'upload step did not succeed: {stem}')
    name = upload.get('name')
    require(isinstance(name, str) and
            (bool(re.fullmatch(r'Run actions/upload-artifact@[0-9a-f]{40}', name))
             if stem == 'staged' else name == UPLOAD_NAMES[stem]),
            f'selected step is not the expected upload: {stem}')
    begin = timestamp(upload.get('started_at'), 'upload start')
    end = timestamp(upload.get('completed_at'), 'upload end')
    created = timestamp(original.get('created_at'), 'artifact creation')
    require(started <= begin <= created <= end <= finished,
            f'artifact creation falls outside the selected upload: {stem}')
    return {'artifactId': original['id'], 'producerJobId': producer['id'],
            'producerAttempt': producer['run_attempt'], 'uploadStepNumber': upload['number'],
            'effectiveJobId': current['id'], 'effectiveAttempt': current['run_attempt'],
            'carriedForwardExecution': producer['id'] != current['id'],
            'runnerGroupIds': {'producer': producer['runner_group_id'], 'effective': current['runner_group_id']},
            'artifactCreatedAt': original['created_at']}


def normalized_artifacts(work):
    normalized = {stem: load(work / (stem + '-artifact.json'))
                  for stem in ('staged', 'linux-check', 'arm64-check', 'x86_64-check')}
    targets = load(work / 'target-artifacts.json')
    require(isinstance(targets, list) and len(targets) == 3, 'three target artifact records are required')
    for record in targets:
        require(isinstance(record, dict) and record.get('stem') in PREFIXES
                and record['stem'].startswith('targets-') and record['stem'] not in normalized,
                'duplicate or unexpected normalized target artifact')
        normalized[record['stem']] = record
    require(normalized.keys() == PREFIXES.keys(), 'the seven normalized artifact records are required')
    return normalized


def complete_staging(work):
    """Preserve the historical complete-set floor; semantic checks stay separate."""
    staged, files = work / 'staged', work / 'staged/files'
    require(stat.S_ISDIR(files.lstat().st_mode), 'staged files must be a real directory')
    old.regular(staged / 'missing.md')
    require((staged / 'missing.md').read_bytes() == b'', 'complete staging has missing optional assets')
    sums = files / 'SHA256SUMS'
    old.regular(sums)
    inventory = {}
    for line in sums.read_text(encoding='utf-8').splitlines():
        match = re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9._-]+)', line)
        require(match is not None and match[2] not in inventory, 'invalid or duplicate staged checksum')
        name, checksum = match[2], match[1]
        require(digest(files / name) == checksum, 'staged payload checksum mismatch: ' + name)
        inventory[name] = checksum
    require(len(inventory) == 19 and {'RELEASE-NOTES.md', 'target-matrix.txt'} <= inventory.keys()
            and set(inventory) | {'SHA256SUMS'} == {path.name for path in files.iterdir()},
            'complete staging requires the historical 19-payload inventory')
    return {'payloadCount': len(inventory), 'checksumsSha256': digest(sums),
            'missingAssets': [], 'packageSemanticsVerified': False}


def audit(work, revision, run_id):
    require(isinstance(revision, str) and re.fullmatch(r'[0-9a-f]{40}', revision),
            'revision must be a full Git SHA')
    require(positive_integer(run_id), 'run id must be positive')
    inputs = {name: load(work / name) for name in (
        'github-metadata.json', 'github-artifacts-original.json', 'github-jobs-original.json',
        'github-attempts-original.json', 'artifact-selection.json')}
    metadata = inputs['github-metadata.json']
    require(isinstance(metadata, dict), 'invalid rehearsal metadata')
    history = job_history(metadata, inputs['github-jobs-original.json'],
                          inputs['github-attempts-original.json'], revision, run_id)
    original_rows, originals = artifact_index(inputs['github-artifacts-original.json'],
                                              revision, run_id, history['repositoryId'])
    selection = inputs['artifact-selection.json']
    require(isinstance(selection, dict) and set(selection) ==
            {'schema', 'revision', 'workflowRunId', 'artifacts'}
            and selection['schema'] == 'ack-sdk-artifact-selection/1'
            and selection['revision'] == revision and type(selection['workflowRunId']) is int
            and selection['workflowRunId'] == run_id and isinstance(selection['artifacts'], dict)
            and selection['artifacts'].keys() == PREFIXES.keys(),
            'explicit selection must identify all seven artifacts for this source/run')
    normalized = normalized_artifacts(work)
    # Reuse the original gate, including exact normalized records and full push
    # source CI. Earlier failed attempts are history, never replacement inputs.
    workflows = old.verify_workflows(work, revision, run_id, normalized)
    require({name for name, job in history['latest'].items()
             if job['conclusion'] == 'success'} == REQUIRED_JOBS,
            'latest rehearsal lacks the ten successful required jobs')
    source = load(work / 'source-ci-original.json')['workflow']
    require(repository_id(source) == history['repositoryId']
            and source.get('path') == '.github/workflows/ccpp.yml', 'source CI repository/path mismatch')

    checked, bindings, selected_ids = {}, {}, set()
    for stem, prefix in PREFIXES.items():
        choice, info = selection['artifacts'][stem], normalized[stem]
        require(isinstance(choice, dict) and positive_integer(choice.get('artifactId'))
                and choice['artifactId'] in originals and choice['artifactId'] not in selected_ids,
                f'missing or duplicate selected artifact ID: {stem}')
        original = originals[choice['artifactId']]
        selected_ids.add(original['id'])
        upstream = prefix + revision
        require(original['name'] == upstream and original.get('expired') is False,
                f'wrong-name, expired or unknown original artifact: {stem}')
        require(isinstance(info, dict) and info.get('stem') == stem and info.get('name') == stem + '.zip'
                and info.get('upstreamName') == upstream and info.get('revision') == revision
                and type(info.get('id')) is int and info['id'] == original['id']
                and type(info.get('workflowRunId')) is int and info['workflowRunId'] == run_id,
                f'normalized artifact identity mismatch: {stem}')
        checksum = info.get('sha256')
        require(positive_integer(original.get('size_in_bytes')) and type(info.get('bytes')) is int
                and info['bytes'] == original['size_in_bytes'] and isinstance(checksum, str)
                and re.fullmatch(r'[0-9a-f]{64}', checksum)
                and original.get('digest') == 'sha256:' + checksum,
                f'original and normalized artifact digest/size mismatch: {stem}')
        bindings[stem] = bind_artifact(stem, choice, original, history)
        payload = work / info['name']
        old.regular(payload)
        require(payload.stat().st_size == info['bytes'] and digest(payload) == checksum,
                f'download does not match the original API digest/size: {stem}')
        checked[stem] = {'originalApiRecord': original, 'normalizedRecord': info,
                         'verifiedSha256': checksum, 'verifiedBytes': info['bytes'],
                         'extractedInventory': old.compare_zip(payload, work / stem)}
    stage = complete_staging(work)
    return {'schema': SCHEMA, 'status': 'passed', 'scope': SCOPE,
            'observedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'revision': revision, 'workflowRunId': run_id, 'packageExecutionQualified': False,
            'workflowProvenance': workflows, 'stageInventory': stage,
            'inputIdentities': {name: old.input_identity(work / name) for name in inputs},
            'originalApiInput': old.input_identity(work / 'github-artifacts-original.json'),
            'retryProvenance': {'selection': selection, 'originalArtifactRecords': original_rows,
                                'originalJobRecords': history['rawJobs'],
                                'originalAttemptRecords': history['rawAttempts'], 'bindings': bindings,
                                'executionOrigins': {
                                    name: {'producerJobId': job['id'], 'producerAttempt': job['run_attempt'],
                                           'effectiveJobId': history['latest'][name]['id'],
                                           'effectiveAttempt': history['latest'][name]['run_attempt'],
                                           'carriedForwardExecution': job['id'] != history['latest'][name]['id'],
                                           'runnerGroupIds': {'producer': job['runner_group_id'],
                                                              'effective': history['latest'][name]['runner_group_id']}}
                                    for name, job in history['origins'].items()}},
            'artifactCount': len(checked), 'artifacts': checked,
            'verifiers': {'currentSha256': digest(Path(__file__)),
                          'historicalSha256': digest(HISTORICAL)}}


def write_report(output, value):
    if output.exists() or output.is_symlink():
        old.regular(output)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=output.parent,
                                         prefix='sdk-download-', suffix='.json', delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(json.dumps(value, indent=2) + '\n')
        os.replace(temporary, output)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--run-id', required=True, type=int)
    args = parser.parse_args()
    work = args.work.resolve(strict=True)
    reports = work / 'reports'
    if reports.exists() or reports.is_symlink():
        require(stat.S_ISDIR(reports.lstat().st_mode), 'reports must be a real directory')
    else:
        reports.mkdir()
    output = reports / 'sdk-artifact-downloads-retry.json'
    status = {'schema': SCHEMA, 'status': 'running', 'scope': SCOPE,
              'revision': args.revision, 'workflowRunId': args.run_id,
              'packageExecutionQualified': False}
    # Invalidate this invocation's previous receipt before any input is read.
    # An interrupted or failed rerun must never leave the old "passed" result.
    write_report(output, status)
    try:
        result = audit(work, args.revision, args.run_id)
    except Exception as error:
        write_report(output, dict(status, status='failed', error=str(error)))
        raise
    write_report(output, result)
    print(json.dumps({'status': 'passed', 'revision': args.revision, 'workflowRunId': args.run_id,
                      'artifacts': result['artifactCount'], 'payloads': result['stageInventory']['payloadCount'],
                      'packageExecutionQualified': False, 'report': str(output), 'reportSha256': digest(output)}))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile, RuntimeError) as error:
        print(f'artifact verification failed: {error}', file=sys.stderr)
        sys.exit(1)
