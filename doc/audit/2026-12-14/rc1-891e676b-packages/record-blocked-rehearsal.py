#!/usr/bin/env python3
"""Retain scoped passing evidence and the actual blocked two-attempt rehearsal state."""
import argparse
import json
from pathlib import Path
import runpy
import subprocess

REV = '891e676b8a97a133aae49a0d0fa030cb2c0bb7a4'
TREE = '06c3fa36e86f3a44ef155035c48090ca208c4cd8'
RUN = 49237808513
SOURCE_RUN = 49237808517
REQUIRED = {'source', 'build-linux', 'build-windows', 'build-macos (x86_64)',
            'build-macos (arm64)', 'targets / linux-targets', 'targets / windows-targets',
            'targets / macos-targets', 'wasm / package', 'stage'}
EXECUTION_FIELDS = ('runner_id', 'runner_name', 'labels', 'started_at', 'completed_at', 'steps')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--repo', type=Path, default=Path('/workspace/scratch/eb75d2912d4a/ack'))
    args = parser.parse_args()
    work, repo = args.work.resolve(), args.repo.resolve()
    api = runpy.run_path(str(repo / 'doc/audit/2026-12-13/verify-sdk-artifact-downloads.py'))
    raw = work / 'reports/terminal-attempts'

    def identity(path):
        result = api['input_identity'](path)
        result['path'] = path.relative_to(work).as_posix() if path.is_relative_to(work) else str(path)
        return result

    def load(name):
        return api['load'](raw / (name + '.json'))

    def jobs(name, run_id=RUN):
        obj = load(name)
        rows = obj['jobs']
        require(obj['total_count'] == len(rows), name + ' is incomplete')
        require(len({row['id'] for row in rows}) == len(rows), name + ' has duplicate IDs')
        require(all(row['run_id'] == run_id and row['head_sha'] == REV for row in rows),
                name + ' source/run mismatch')
        return rows

    first, second = load('attempt1-run'), load('attempt2-run')
    for attempt, record in ((1, first), (2, second)):
        require(record['id'] == RUN and record['head_sha'] == REV and record['event'] == 'push'
                and record['status'] == 'completed' and record['conclusion'] == 'failure'
                and record['run_attempt'] == attempt, 'unexpected terminal attempt state')
    initial, retried = jobs('attempt1-jobs'), jobs('attempt2-jobs')
    latest, all_rows = jobs('latest-jobs'), jobs('all-jobs')
    require(len(initial) == len(retried) == len(latest) == 13 and len(all_rows) == 26,
            'unexpected original job inventory')
    require(all(row['run_attempt'] == 1 for row in initial)
            and all(row['run_attempt'] == 2 for row in retried), 'attempt fields differ')
    require(sorted(retried, key=lambda row: row['id']) == sorted(latest, key=lambda row: row['id']),
            'canonical latest response differs from actual attempt-2 API objects')
    by_id = {row['id']: row for row in all_rows}
    require(all(by_id.get(row['id']) == row for row in initial + latest),
            'original attempt/latest fields differ from original all-jobs API objects')
    histories, cancelled = [], []
    for rows in (initial, latest):
        require(len({row['name'] for row in rows}) == len(rows), 'duplicate logical job name')
        require({row['name'] for row in rows if row['conclusion'] == 'success'}
                == REQUIRED - {'build-macos (arm64)'}, 'unexpected successful job set')
        require(all(row['status'] == 'completed' and row['conclusion'] in ('success', 'skipped', 'cancelled')
                    for row in rows), 'unexpected nonterminal job state')
        arm = next(row for row in rows if row['name'] == 'build-macos (arm64)')
        require(arm['conclusion'] == 'cancelled' and arm['runner_id'] == 0
                and arm['runner_name'] == '' and arm['steps'] == [],
                'arm64 cancellation was not unassigned')
        cancelled.append(arm)
    require([row['id'] for row in cancelled] == [151477056684, 151498743166],
            'unexpected cancelled arm64 identities')
    for effective in latest:
        prior = next(row for row in initial if row['name'] == effective['name'])
        equal = {key: prior.get(key) == effective.get(key) for key in EXECUTION_FIELDS}
        carried = prior['conclusion'] == effective['conclusion'] == 'success' and all(equal.values())
        histories.append({
            'name': effective['name'],
            'original': {key: prior.get(key) for key in ('id', 'run_attempt', 'status', 'conclusion')},
            'canonicalEffective': {key: effective.get(key) for key in ('id', 'run_attempt', 'status', 'conclusion')},
            'executionFieldsEqual': equal, 'carriedForwardSuccessfulExecution': carried,
            'effectiveRunnerObservation': {key: effective.get(key) for key in EXECUTION_FIELDS if key != 'steps'},
            'effectiveStepTimestamps': [{key: step.get(key) for key in ('number', 'name', 'started_at', 'completed_at')}
                                        for step in effective['steps']],
        })
    require(sum(item['carriedForwardSuccessfulExecution'] for item in histories) == 8,
            'unexpected carried-forward successful execution count')
    artifacts = load('artifacts')
    require(artifacts['total_count'] == len(artifacts['artifacts']) == 12, 'artifact array is incomplete')
    artifact_rows = artifacts['artifacts']
    require(len({row['id'] for row in artifact_rows}) == len(artifact_rows), 'artifact IDs repeat')
    require(all(row['workflow_run']['id'] == RUN and row['workflow_run']['head_sha'] == REV
                for row in artifact_rows), 'artifact source/run mismatch')
    stages = [row for row in artifact_rows if row['name'] == 'ack-staged-' + REV]
    require({row['id'] for row in stages} == {16730772349, 16732261024}, 'staged-name duplication differs')
    require(not any(row['name'] == 'ack-package-check-darwin-arm64-' + REV for row in artifact_rows),
            'an arm64 package-check artifact unexpectedly exists')
    original_array = load('attempt1-artifacts')['artifacts']
    require(all(any(row == later for later in artifact_rows) for row in original_array),
            'an original artifact API object changed after retry')
    stage_inventories = []
    for stem, expected_id in (('staged-attempt1', 16730772349), ('staged-attempt2', 16732261024)):
        record = api['load'](work / ('download-records/' + stem + '-original.json'))
        archive = work / (stem + '.zip')
        require(record['id'] == expected_id and record in artifact_rows
                and archive.stat().st_size == record['size_in_bytes']
                and 'sha256:' + api['digest'](archive) == record['digest'], 'staged original ZIP identity differs')
        checked = api['compare_zip'](archive, work / stem)
        require(checked['fileCount'] == 18, 'partial staged member count differs')
        stage_inventories.append(checked)
    require(stage_inventories[0] == stage_inventories[1], 'staged extraction inventories differ')
    file_comparisons = []
    for entry in stage_inventories[0]['files']:
        left, right = work / 'staged-attempt1' / entry['name'], work / 'staged-attempt2' / entry['name']
        with left.open('rb') as original, right.open('rb') as retry:
            while True:
                block = original.read(1024 * 1024)
                require(block == retry.read(1024 * 1024), 'staged direct byte comparison failed')
                if not block:
                    break
        file_comparisons.append({**entry, 'directByteComparison': 'passed'})
    binding_path = work / 'reports/partial-stage-replay-binding.json'
    binding = api['load'](binding_path)
    require(binding['status'] == 'passed' and binding['stageKind'] == 'partial-attempt-1'
            and binding['boundFileCount'] == 8 and binding['stagedInventory']['payloadCount'] == 16
            and binding['originals']['staged']['originalApiRecord']['id'] == 16730772349,
            'original partial-stage replay binding differs')
    require(binding['checker']['sha256'] == api['digest'](work / 'verify-staged-replay-binding.py'),
            'original partial binding checker changed')
    source, source_jobs = load('source-run'), jobs('source-jobs', SOURCE_RUN)
    require(source['id'] == SOURCE_RUN and source['head_sha'] == REV and source['event'] == 'push'
            and source['status'] == 'completed' and source['conclusion'] == 'success', 'source CI did not pass')
    api['bound_jobs'](source_jobs, SOURCE_RUN, 'full push source CI')
    source_linux = next(row for row in source_jobs if row['name'] == 'build-linux')
    require(source_linux['conclusion'] == 'success' and len(source_linux['steps']) == 126
            and all(step['status'] == 'completed' and step['conclusion'] == 'success'
                    for step in source_linux['steps']), 'source CI is not the selected complete 126-step pass')
    verified_downloads = []
    for stem in ('linux-check', 'x86_64-check', 'targets-linux', 'targets-macos', 'targets-windows'):
        record = api['load'](work / ('download-records/' + stem + '-original.json'))
        archive = work / (stem + '.zip')
        require(record in artifact_rows and record['size_in_bytes'] == archive.stat().st_size
                and record['digest'] == 'sha256:' + api['digest'](archive), 'required artifact identity differs')
        checked = api['compare_zip'](archive, work / stem)
        verified_downloads.append({'stem': stem, 'originalApiRecord': record,
                                   'zip': identity(archive), 'exactExtractedFiles': checked['fileCount']})
    unchanged = []
    for name in ('verify-sdk-artifact-downloads.py', 'verify-sdk-rehearsal.py'):
        path = repo / 'doc/audit/2026-12-13' / name
        relative = path.relative_to(repo).as_posix()
        require(path.read_bytes() == subprocess.check_output(['git', 'show', REV + ':' + relative], cwd=repo),
                'historical complete-audit verifier changed')
        unchanged.append({'path': relative, **api['input_identity'](path)})
    report = {
        'schema': 'ack-rehearsal-blocked-closeout/1', 'status': 'blocked',
        'revision': REV, 'sourceTree': TREE, 'workflowRunId': RUN,
        'completeAuditPassed': False,
        'completeAuditBlockers': ['Both attempts completed with workflow conclusion failure.',
                                  'The required macOS arm64 job was cancelled without an assigned runner or any steps in both attempts.',
                                  'No macOS arm64 package-check artifact exists; both staged sets have 16 payloads and an explicit missing-arm64 note, not the required 19 payloads and empty missing.md.',
                                  'The unfiltered final artifact API array retains two same-named staged objects. It was not rewritten or filtered to satisfy the complete download verifier.'],
        'causeScope': 'This receipt proves the API observations. Public GitHub runner-capacity/service-error annotations are separately retained by the coordinating agent.',
        'originalInputs': {path.name: identity(path) for path in sorted(raw.glob('*.json'))},
        'attemptConclusions': [{'attempt': item['run_attempt'], 'status': item['status'], 'conclusion': item['conclusion']}
                               for item in (first, second)],
        'cancelledArm64Jobs': cancelled,
        'jobSelectionMethod': 'Canonical filter=latest API response unchanged, field-value-identical to attempt-2 and original all-jobs records. Failed latest records are retained; no earlier-success backfill occurs.',
        'jobHistory': histories, 'originalJobCount': 26, 'canonicalEffectiveJobCount': 13,
        'carriedForwardSuccessfulExecutionCount': 8,
        'carriedForwardScope': 'The eight matching executions retain identical runner, complete step records and execution timestamps. New attempt-2 IDs are canonical effective records, not eight fresh executions.',
        'sourcePushCI': {'runId': SOURCE_RUN, 'linuxJobId': source_linux['id'], 'successfulSteps': 126},
        'unfilteredArtifactCount': 12, 'duplicateStagedNameOriginalRecords': stages,
        'partialStageEquality': {'status': 'passed', 'fileCount': len(file_comparisons),
                                 'outerZipDigestsDiffer': stages[0]['digest'] != stages[1]['digest'],
                                 'files': file_comparisons, 'originalBindingReceipt': identity(binding_path),
                                 'scope': 'All 18 extracted files match byte for byte, including the 16 payloads, checksum inventory and missing note. This carries the existing eight-file Linux/Wasm identity binding to the second partial stage; it is not a new complete package audit or a new native/Node replay.'},
        'availableRequiredArtifactCollections': verified_downloads,
        'unchangedCompleteVerifiers': unchanged,
        'completeVerifierExecution': 'Not invoked: required successful workflow, arm64 artifact, complete staged set and unique original artifact names are absent. No fabricated final verifier inputs were produced.',
        'thirdRetryStartedByThisCollection': False,
        'checker': identity(Path(__file__).resolve()),
    }
    output = work / 'reports/blocked-closeout.json'
    require(not output.exists(), 'refusing to overwrite an existing blocked receipt')
    output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'status': 'blocked', 'completeAuditPassed': False,
                      'partialStageFilesIdentical': len(file_comparisons),
                      'carriedForwardExecutions': 8, 'sourceSuccessfulSteps': 126,
                      'report': str(output), 'sha256': api['digest'](output)}))


if __name__ == '__main__':
    main()
