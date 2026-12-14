#!/usr/bin/env python3
"""Exercise retry selection without building an SDK or contacting GitHub.

Synthetic ZIPs test the byte/provenance gate only; they are not SDK packages.
The original two failed 891e676b attempts supply independent job/ID/time
observations and must remain refused as a complete rehearsal.
"""

import copy
import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile


sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/verify-sdk-artifact-downloads.py'
spec = importlib.util.spec_from_file_location('sdk_downloads', SCRIPT)
verify = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verify)
REVISION = 'a' * 40
RUN = 100
REPO = {'id': 1476300213, 'full_name': 'CrispStrobe/ack'}
RECORDED = ROOT / 'doc/audit/2026-12-14/rc1-891e676b-packages/reports'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')


def instant(clock):
    return '2026-12-14T' + clock + 'Z'


def make_run(attempt, conclusion, revision=REVISION, run_id=RUN):
    return {'id': run_id, 'name': 'Compiler packages and versioned releases',
            'head_sha': revision, 'head_branch': 'ci/release-rehearsal-regression',
            'path': '.github/workflows/release.yml', 'event': 'push',
            'status': 'completed', 'conclusion': conclusion, 'run_attempt': attempt,
            'run_started_at': instant('00:00:00' if attempt == 1 else '00:11:00'),
            'updated_at': instant('00:10:00' if attempt == 1 else '00:20:00'),
            'repository': REPO.copy(), 'head_repository': REPO.copy()}


def make_job(name, job_id, attempt=1):
    start = '00:01:00' if attempt == 1 else '00:12:00'
    end = '00:04:00' if attempt == 1 else '00:14:00'
    upload = '00:03:00' if attempt == 1 else '00:13:00'
    if name == 'stage':
        start, end = ('00:08:00', '00:09:00') if attempt == 1 else ('00:18:00', '00:19:00')
        upload = '00:08:30' if attempt == 1 else '00:18:30'
    skipped = name in ('publish', 'upload', 'wasm / publish')
    upload_name = 'unselected test step'
    for stem, producer in verify.PRODUCERS.items():
        if producer == name:
            upload_name = verify.UPLOAD_NAMES.get(stem, 'Run actions/upload-artifact@' + 'b' * 40)
    return {'id': job_id, 'run_id': RUN, 'head_sha': REVISION, 'name': name,
            'run_attempt': attempt, 'created_at': instant(start), 'started_at': instant(start),
            'completed_at': instant(end), 'status': 'completed',
            'conclusion': 'skipped' if skipped else 'success',
            'runner_id': 900 + job_id, 'runner_name': 'fixture-runner-' + str(job_id),
            'runner_group_id': 1, 'runner_group_name': 'fixture', 'labels': ['fixture'],
            'steps': [] if skipped else [
                {'number': 1, 'name': 'Fixture build', 'status': 'completed', 'conclusion': 'success',
                 'started_at': instant(start), 'completed_at': instant(upload)},
                {'number': 2, 'name': upload_name, 'status': 'completed', 'conclusion': 'success',
                 'started_at': instant(upload), 'completed_at': instant(upload[:-2] + '35')}]}


def create_fixture(work, retry=True):
    """Use small placeholders; the independent semantic audit must reject them."""
    names = sorted(verify.REQUIRED_JOBS | {'publish', 'upload', 'wasm / publish'})
    first = {name: make_job(name, 1000 + index) for index, name in enumerate(names)}
    if retry:
        first['build-macos (arm64)'].update(conclusion='cancelled', runner_id=0,
                                           runner_name='', steps=[])
        latest = {}
        for index, name in enumerate(names):
            if name in ('build-macos (arm64)', 'stage'):
                job = make_job(name, 2000 + index, 2)
            else:
                job = copy.deepcopy(first[name])
                job.update(id=2000 + index, run_attempt=2, created_at=instant('00:11:01'))
            latest[name] = job
        attempts = [make_run(1, 'failure'), make_run(2, 'success')]
        all_jobs = list(first.values()) + list(latest.values())
    else:
        latest = first
        attempts, all_jobs = [make_run(1, 'success')], list(first.values())
    originals, normalized, choices = [], {}, {}
    for index, (stem, prefix) in enumerate(verify.PREFIXES.items()):
        folder = work / stem
        folder.mkdir()
        if stem == 'staged':
            files = {'files/RELEASE-NOTES.md': b'SYNTHETIC TEST ONLY\n',
                     'files/target-matrix.txt': b'SYNTHETIC TEST ONLY\n'}
            files.update({'files/placeholder-%02d' % n: b'test data\n' for n in range(17)})
            files['files/SHA256SUMS'] = ''.join(sha(data) + '  ' + name[6:] + '\n'
                                              for name, data in files.items()).encode()
            files['missing.md'] = b''
        else:
            files = {'placeholder.txt': ('synthetic ' + stem + '\n').encode()}
        for name, data in files.items():
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            for name, data in files.items():
                archive.writestr(name, data)
        payload = buffer.getvalue()
        (work / (stem + '.zip')).write_bytes(payload)
        producer = (latest if retry and stem in ('staged', 'arm64-check') else first)[verify.PRODUCERS[stem]]
        created = producer['steps'][1]['started_at']
        artifact_id = 5000 + index
        original = {'id': artifact_id, 'name': prefix + REVISION, 'size_in_bytes': len(payload),
                    'digest': 'sha256:' + sha(payload), 'expired': False, 'created_at': created,
                    'workflow_run': {'id': RUN, 'head_sha': REVISION,
                                     'repository_id': REPO['id'], 'head_repository_id': REPO['id']}}
        originals.append(original)
        normalized[stem] = {'stem': stem, 'name': stem + '.zip', 'upstreamName': original['name'],
                            'revision': REVISION, 'id': artifact_id, 'workflowRunId': RUN,
                            'bytes': len(payload), 'sha256': sha(payload)}
        choices[stem] = {'artifactId': artifact_id, 'jobId': producer['id'], 'stepNumber': 2}
        if not stem.startswith('targets-'):
            write_json(work / (stem + '-artifact.json'), normalized[stem])
    if retry:
        superseded = copy.deepcopy(originals[0])
        superseded.update(id=4999, created_at=first['stage']['steps'][1]['started_at'],
                          digest='sha256:' + sha(b'superseded test artifact'), size_in_bytes=24)
        originals.insert(0, superseded)
    write_json(work / 'target-artifacts.json', [normalized[stem] for stem in normalized if stem.startswith('targets-')])
    write_json(work / 'github-artifacts-original.json', {'total_count': len(originals), 'artifacts': originals})
    write_json(work / 'github-jobs-original.json', {'total_count': len(all_jobs), 'jobs': all_jobs})
    write_json(work / 'github-attempts-original.json', attempts)
    write_json(work / 'github-metadata.json', {'workflow': attempts[-1], 'jobs': list(latest.values()),
                                              'artifacts': list(normalized.values())})
    write_json(work / 'artifact-selection.json', {'schema': 'ack-sdk-artifact-selection/1',
                                                'revision': REVISION, 'workflowRunId': RUN, 'artifacts': choices})
    source = make_run(1, 'success', run_id=101)
    source.update(name='C/C++ CI', path='.github/workflows/ccpp.yml')
    source_job = make_job('build-linux', 3000)
    source_job['run_id'] = 101
    write_json(work / 'source-ci.json', [source])
    write_json(work / 'source-ci-original.json', {'schemaVersion': 1, 'workflow': source, 'jobs': [source_job]})


def edit(work, name, change):
    path = work / name
    data = json.loads(path.read_bytes())
    change(data)
    write_json(path, data)


def current_job(work, name, change):
    def alter(rows):
        for job in rows:
            if job['name'] == name and job['run_attempt'] == 2:
                change(job)
    edit(work, 'github-jobs-original.json', lambda d: alter(d['jobs']))
    edit(work, 'github-metadata.json', lambda d: alter(d['jobs']))


def repack(work, stem):
    """Keep the ZIP and original digest consistent to reach the staging gate."""
    buffer = io.BytesIO()
    folder = work / stem
    with zipfile.ZipFile(buffer, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(folder.rglob('*')):
            if path.is_file():
                archive.write(path, path.relative_to(folder).as_posix())
    data = buffer.getvalue()
    (work / (stem + '.zip')).write_bytes(data)
    chosen = json.loads((work / 'artifact-selection.json').read_bytes())['artifacts'][stem]['artifactId']
    edit(work, 'github-artifacts-original.json', lambda d: [
        item.update(size_in_bytes=len(data), digest='sha256:' + sha(data))
        for item in d['artifacts'] if item['id'] == chosen])
    edit(work, stem + '-artifact.json', lambda d: d.update(bytes=len(data), sha256=sha(data)))
    edit(work, 'github-metadata.json', lambda d: [item.update(bytes=len(data), sha256=sha(data))
                                               for item in d['artifacts'] if item['stem'] == stem])


class DownloadVerification(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='ack-sdk-download-test-')
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name)
        create_fixture(self.work)

    def audit(self):
        return verify.audit(self.work, REVISION, RUN)

    def refused(self, message):
        with self.assertRaisesRegex((ValueError, OSError), message):
            self.audit()

    def test_complete_retry_keeps_every_record_and_original_execution(self):
        before = {p.name: p.read_bytes() for p in self.work.glob('*.json')}
        result = self.audit()
        self.assertEqual(result['status'], 'passed')
        self.assertFalse(result['packageExecutionQualified'])
        self.assertFalse(result['stageInventory']['packageSemanticsVerified'])
        provenance = result['retryProvenance']
        self.assertEqual(len(provenance['originalArtifactRecords']), 8)
        self.assertEqual(len(provenance['originalJobRecords']), 26)
        self.assertEqual(len(provenance['originalAttemptRecords']), 2)
        self.assertEqual([x['id'] for x in provenance['originalArtifactRecords'][:2]], [4999, 5000])
        self.assertEqual(sum(x['carriedForwardExecution'] for x in provenance['bindings'].values()), 5)
        self.assertEqual(sum(x['carriedForwardExecution'] for x in provenance['executionOrigins'].values()), 8)
        self.assertEqual(provenance['bindings']['staged']['producerAttempt'], 2)
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.work.glob('*.json')})

    def test_single_attempt_preserves_old_byte_checks(self):
        with tempfile.TemporaryDirectory(prefix='ack-sdk-single-') as name:
            work = Path(name)
            create_fixture(work, retry=False)
            # The frozen verifier expects the array form of the same original data.
            original = json.loads((work / 'github-artifacts-original.json').read_bytes())['artifacts']
            write_json(work / 'github-artifacts-original.json', original)
            before = verify.old.audit(work, REVISION, RUN)
            after = verify.audit(work, REVISION, RUN)
            self.assertEqual(before['artifacts'], after['artifacts'])
            self.assertEqual(before['workflowProvenance'], after['workflowProvenance'])
            self.assertFalse(any(x['carriedForwardExecution'] for x in after['retryProvenance']['bindings'].values()))

    def test_duplicate_names_fail_old_verifier_and_pass_only_explicit_selection(self):
        array = json.loads((self.work / 'github-artifacts-original.json').read_bytes())['artifacts']
        write_json(self.work / 'github-artifacts-original.json', array)
        with self.assertRaisesRegex(ValueError, 'ids and names must be unique'):
            verify.old.audit(self.work, REVISION, RUN)
        self.assertEqual(self.audit()['artifactCount'], 7)
        edit(self.work, 'artifact-selection.json', lambda d: d['artifacts'].pop('staged'))
        self.refused('all seven artifacts')

    def test_duplicate_artifact_ids_are_refused(self):
        edit(self.work, 'github-artifacts-original.json', lambda d: d['artifacts'][0].update(id=5000))
        self.refused('duplicate original artifact id')

    def test_original_array_cannot_be_a_partial_api_page(self):
        edit(self.work, 'github-artifacts-original.json', lambda d: d.update(total_count=d['total_count'] + 1))
        self.refused('incomplete original artifacts response')

    def test_all_artifacts_must_belong_to_original_source_and_run(self):
        # Even the unselected old stage record must belong to this source/run.
        edit(self.work, 'github-artifacts-original.json', lambda d: d['artifacts'][0]['workflow_run'].update(head_sha='c' * 40))
        self.refused('original artifact source/run mismatch')

    def test_all_job_attempts_remain_bound(self):
        edit(self.work, 'github-jobs-original.json', lambda d: d['jobs'][0].update(run_id=999))
        self.refused('original job source/run/attempt/status mismatch')

    def test_missing_original_attempt_is_refused(self):
        edit(self.work, 'github-attempts-original.json', lambda d: d.pop(0))
        self.refused('attempts are incomplete')

    def test_missing_original_job_is_refused(self):
        edit(self.work, 'github-jobs-original.json', lambda d: (d['jobs'].pop(0), d.update(total_count=25)))
        self.refused('all-attempt job inventory is incomplete')

    def test_latest_failed_job_is_never_backfilled(self):
        current_job(self.work, 'build-linux', lambda d: d.update(conclusion='failure'))
        self.refused('not successfully completed or skipped')

    def test_latest_failed_workflow_is_never_backfilled(self):
        edit(self.work, 'github-metadata.json', lambda d: d['workflow'].update(conclusion='failure'))
        edit(self.work, 'github-attempts-original.json', lambda d: d[-1].update(conclusion='failure'))
        self.refused('workflow is not successfully completed')

    def test_latest_job_cannot_be_synthesized_from_old_metadata(self):
        edit(self.work, 'github-metadata.json', lambda d: d['jobs'][0].update(id=1000))
        self.refused('canonical latest job differs')

    def test_reused_job_must_keep_exact_execution_fields(self):
        current_job(self.work, 'build-linux', lambda d: d['steps'][0].update(name='changed execution'))
        self.refused('no unique original execution')

    def test_only_absent_runner_group_metadata_may_differ(self):
        original, carried = make_job('build-linux', 1), make_job('build-linux', 1)
        original['runner_group_id'], carried['runner_group_id'] = 0, None
        self.assertTrue(verify.same_execution(original, carried))
        for value in (False, True, 1, '0'):
            with self.subTest(value=value):
                carried['runner_group_id'] = value
                self.assertFalse(verify.same_execution(original, carried))
        carried.pop('runner_group_id')
        self.assertFalse(verify.same_execution(original, carried))
        original['runner_group_id'], carried['runner_group_id'] = 1, 2
        self.assertFalse(verify.same_execution(original, carried))

    def test_carried_forward_id_is_not_an_original_producer(self):
        choices = json.loads((self.work / 'artifact-selection.json').read_bytes())['artifacts']
        new_id = choices['linux-check']['jobId'] + 1000
        edit(self.work, 'artifact-selection.json', lambda d: d['artifacts']['linux-check'].update(jobId=new_id))
        self.refused('not an original assigned execution')

    def test_older_stage_cannot_replace_latest_stage(self):
        edit(self.work, 'artifact-selection.json', lambda d: d['artifacts']['staged'].update(jobId=d['artifacts']['staged']['jobId'] - 1000))
        self.refused('superseded by a different execution')

    def test_artifact_must_be_created_inside_selected_upload(self):
        edit(self.work, 'github-artifacts-original.json', lambda d: d['artifacts'][1].update(created_at=instant('00:08:30')))
        self.refused('outside the selected upload')

    def test_selected_step_must_be_an_upload(self):
        edit(self.work, 'artifact-selection.json', lambda d: d['artifacts']['staged'].update(stepNumber=1))
        self.refused('not the expected upload')

    def test_boolean_ids_counts_and_step_numbers_are_refused(self):
        mutations = [
            ('artifact-selection.json', lambda d: d['artifacts']['staged'].update(artifactId=True)),
            ('artifact-selection.json', lambda d: d['artifacts']['staged'].update(jobId=True)),
            ('artifact-selection.json', lambda d: d['artifacts']['staged'].update(stepNumber=True)),
            ('github-jobs-original.json', lambda d: d['jobs'][0].update(run_attempt=True)),
            ('github-artifacts-original.json', lambda d: d.update(total_count=True)),
        ]
        for filename, mutation in mutations:
            with self.subTest(filename=filename), tempfile.TemporaryDirectory() as name:
                work = Path(name)
                create_fixture(work)
                edit(work, filename, mutation)
                with self.assertRaises(ValueError):
                    verify.audit(work, REVISION, RUN)
        with self.assertRaisesRegex(ValueError, 'run id must be positive'):
            verify.audit(self.work, REVISION, True)

    def test_failed_or_wrong_source_push_gate_stays_required(self):
        for filename in ('source-ci.json', 'source-ci-original.json'):
            edit(self.work, filename, lambda d: (d[0] if isinstance(d, list) else d['workflow']).update(conclusion='failure'))
        self.refused('source CI workflow is not successfully completed')

    def test_zip_bytes_and_extracted_inventory_are_still_checked(self):
        path = self.work / 'linux-check/placeholder.txt'
        path.write_text('changed\n')
        self.refused('extracted size differs|extracted bytes differ')
        path.write_text('synthetic linux-check\n')
        (self.work / 'linux-check.zip').write_bytes(b'changed original ZIP')
        self.refused('does not match the original API')

    def test_extra_extracted_file_is_refused(self):
        (self.work / 'linux-check/unexpected.txt').write_text('extra\n')
        self.refused('extracted file inventory differs')

    def test_a_partial_staged_set_is_not_qualified(self):
        (self.work / 'staged/missing.md').write_text('Missing arm64\n')
        repack(self.work, 'staged')
        self.refused('missing optional assets')
        (self.work / 'staged/missing.md').write_text('')
        sums = self.work / 'staged/files/SHA256SUMS'
        sums.write_text(''.join(line + '\n' for line in sums.read_text().splitlines() if not line.endswith('placeholder-00')))
        (self.work / 'staged/files/placeholder-00').unlink()
        repack(self.work, 'staged')
        self.refused('19-payload inventory')

    def test_duplicate_json_keys_are_refused(self):
        (self.work / 'artifact-selection.json').write_text('{"schema":"one","schema":"two"}')
        self.refused('duplicate JSON key')

    def test_failed_cli_rerun_cannot_leave_a_passed_report(self):
        command = [sys.executable, '-B', str(SCRIPT), '--work', str(self.work),
                   '--revision', REVISION, '--run-id', str(RUN)]
        successful = subprocess.run(command, capture_output=True, text=True, timeout=30)
        self.assertEqual(successful.returncode, 0, successful.stderr)
        report = self.work / 'reports/sdk-artifact-downloads-retry.json'
        self.assertEqual(json.loads(report.read_bytes())['status'], 'passed')
        (self.work / 'artifact-selection.json').unlink()
        failed = subprocess.run(command, capture_output=True, text=True, timeout=30)
        self.assertNotEqual(failed.returncode, 0)
        receipt = json.loads(report.read_bytes())
        self.assertEqual(receipt['status'], 'failed')
        self.assertFalse(receipt['packageExecutionQualified'])
        self.assertNotIn('artifacts', receipt)


class OriginalEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        manifest = json.loads((RECORDED / 'blocked-closeout.json').read_bytes())['originalInputs']
        cls.raw = {}
        for name in ('attempt1-run.json', 'attempt2-run.json', 'all-jobs.json', 'latest-jobs.json', 'artifacts.json'):
            data = (RECORDED / 'terminal-attempts' / name).read_bytes()
            if len(data) != manifest[name]['bytes'] or sha(data) != manifest[name]['sha256']:
                raise ValueError('tracked original evidence identity mismatch: ' + name)
            cls.raw[name] = json.loads(data)
        cls.revision = cls.raw['attempt2-run.json']['head_sha']
        cls.run_id = cls.raw['attempt2-run.json']['id']
        cls.metadata = {'workflow': cls.raw['attempt2-run.json'], 'jobs': cls.raw['latest-jobs.json']['jobs']}

    def history(self):
        return verify.job_history(self.metadata, self.raw['all-jobs.json'],
                                  [self.raw['attempt1-run.json'], self.raw['attempt2-run.json']],
                                  self.revision, self.run_id)

    def test_actual_duplicate_stage_and_carried_forward_bindings(self):
        history = self.history()
        rows, originals = verify.artifact_index(self.raw['artifacts.json'], self.revision, self.run_id, REPO['id'])
        self.assertEqual(len(rows), 12)
        self.assertEqual(sum(item['name'] == 'ack-staged-' + self.revision for item in rows), 2)
        self.assertEqual(sum(job['id'] != history['latest'][name]['id']
                             for name, job in history['origins'].items()), 8)
        observed = {
            'staged': (16732261024, 151506840915, 7, False),
            'linux-check': (16726649903, 151477056671, 7, True),
            'x86_64-check': (16728643701, 151477056681, 6, True),
            'targets-linux': (16727349533, 151477056942, 11, True),
            'targets-macos': (16729102685, 151477056864, 6, True),
            'targets-windows': (16729882749, 151477056987, 6, True),
        }
        for stem, (artifact_id, job_id, step, carried) in observed.items():
            with self.subTest(stem=stem):
                choice = {'artifactId': artifact_id, 'jobId': job_id, 'stepNumber': step}
                result = verify.bind_artifact(stem, choice, originals[artifact_id], history)
                self.assertEqual(result['carriedForwardExecution'], carried)
        with self.assertRaisesRegex(ValueError, 'superseded by a different execution'):
            verify.bind_artifact('staged', {'artifactId': 16730772349, 'jobId': 151498103487, 'stepNumber': 7},
                                  originals[16730772349], history)

    def test_actual_failed_attempts_cannot_reach_complete_download_acceptance(self):
        for name in ('attempt1-run.json', 'attempt2-run.json'):
            with self.subTest(attempt=name), self.assertRaisesRegex(ValueError, 'not successfully completed'):
                verify.old.successful_workflow(self.raw[name], self.revision, ('push',), 'rehearsal')
        for job in self.raw['all-jobs.json']['jobs']:
            if job['name'] == 'build-macos (arm64)':
                self.assertEqual(job['conclusion'], 'cancelled')
                self.assertEqual(job['steps'], [])
                self.assertEqual(job['runner_id'], 0)
        artifact = json.loads((RECORDED / 'blocked-closeout.json').read_bytes())
        self.assertFalse(artifact['completeAuditPassed'])
        # The real partial files have 16 checksums and a nonempty omission note.
        self.assertEqual(len((RECORDED / 'partial-stage/SHA256SUMS').read_text().splitlines()), 16)
        self.assertTrue((RECORDED / 'partial-stage/missing.md').read_bytes())

    def test_historical_complete_receipt_retains_unchanged_verifier(self):
        receipt = json.loads(gzip.decompress((ROOT / 'doc/audit/2026-12-13/release-artifact-downloads-31da8062.json.gz').read_bytes()))
        self.assertEqual(receipt['status'], 'passed')
        self.assertEqual(receipt['artifactCount'], 7)
        self.assertEqual(sha(verify.HISTORICAL.read_bytes()),
                         'a1abc9e9b1578ace24af9aedc67bd61c84fa7fde666a25c0d968cd055abedc0d')
        # These are retained historical records, not newly downloaded artifacts.
        inputs = json.loads(gzip.decompress((ROOT / 'doc/audit/2026-12-13/release-candidate-31da8062-reports.json.gz').read_bytes()))['inputs']
        old_jobs = json.loads(inputs['jobs-original.json']['contentUtf8'])
        self.assertTrue(all('run_attempt' not in job for job in old_jobs))
        # Never invent absent original attempt/runner fields to claim new lineage.


if __name__ == '__main__':
    unittest.main(verbosity=2)
