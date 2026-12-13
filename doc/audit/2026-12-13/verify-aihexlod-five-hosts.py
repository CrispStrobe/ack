#!/usr/bin/env python3
"""Verify the source-bound five-host aihexlod reports for PR #355."""
import argparse
import datetime
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

HEAD = '0e54f40b04339e9912e977a8333eb3fac1834bc8'
BASE = 'b18cf3990adf1ff98a8fce2e908a20682d1c6694'
LOCAL = '4f04bb323e9ffdb441cf9ed9f676b6a851eac941'
CHECKOUT = '9751c49c65f1214b300b2f3b0281a2c2e7df9da9'
TREE = '70e807052229324a9f0f7911d0b0668f367e693f'
RUN = 49119088482
PROFILES = {
    'linux-lp64': ('ubuntu-24.04-lp64', 'probe (ubuntu-24.04, lp64, gcc, --sanitize)', 'lp64', 8, 8, True, 'Linux-'),
    'macos-arm64': ('macos-15-lp64', 'probe (macos-15, lp64, clang)', 'lp64', 8, 8, False, 'arm64'),
    'macos-x86_64': ('macos-15-intel-lp64', 'probe (macos-15-intel, lp64, clang)', 'lp64', 8, 8, False, 'x86_64'),
    'windows-llp64': ('windows-latest-llp64', 'probe (windows-latest, llp64, gcc)', 'llp64', 4, 8, False, 'Windows-'),
    'wasm32': ('ubuntu-24.04-wasm32', 'probe (ubuntu-24.04, wasm32, emcc, --sanitize)', 'wasm32', 4, 4, True, 'Linux-'),
}
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', required=True, type=Path)
parser.add_argument('--work', required=True, type=Path)
args = parser.parse_args()
ROOT, WORK = args.repo.resolve(), args.work.resolve()

def sha(content): return hashlib.sha256(content).hexdigest()
def digest(path): return sha(path.read_bytes())
def load(path): return json.loads(path.read_bytes())
def git(*args): return subprocess.check_output(['git', *args], cwd=ROOT)
def source(path): return git('show', HEAD + ':' + path)
def canonical(data): return json.dumps(data, sort_keys=True, separators=(',', ':')).encode()

assert git('rev-parse', HEAD + '^{tree}').decode().strip() == TREE
metadata = load(WORK / 'github-complete.json')
workflow = metadata['workflow']
assert workflow['id'] == RUN and workflow['head_sha'] == HEAD
assert workflow['head_commit']['tree_id'] == TREE
assert workflow['event'] == 'pull_request' and workflow['status'] == 'completed' and workflow['conclusion'] == 'success'
assert workflow['pull_requests'][0]['number'] == 355
assert workflow['pull_requests'][0]['head']['sha'] == HEAD and workflow['pull_requests'][0]['base']['sha'] == BASE
checkout = metadata['mergeCheckout']
assert checkout['sha'] == CHECKOUT and checkout['tree']['sha'] == TREE
assert [p['sha'] for p in checkout['parents']] == [BASE, HEAD]
jobs = {j['name']: j for j in metadata['jobs']}
assert set(jobs) == {x[1] for x in PROFILES.values()}
assert all(j['run_id'] == RUN and j['head_sha'] == HEAD and j['status'] == 'completed' and j['conclusion'] == 'success' for j in jobs.values())
artifacts = {x['name']: x for x in metadata['artifacts']}
assert len(artifacts) == 5
source_paths = ['scripts/test-aihexlod.py', 'util/amisc/aihexlod.c', 'h/out.h']
source_hashes = {path: sha(source(path)) for path in source_paths}
workflow_paths = ['.github/workflows/host-widths.yml', '.github/workflows/ccpp.yml']
workflow_hashes = {path: sha(source(path)) for path in workflow_paths}
preflight_path = ROOT / 'doc/audit/2026-12-13/aihexlod-preflight-reports.json.gz'
assert preflight_path.read_bytes() == source('doc/audit/2026-12-13/aihexlod-preflight-reports.json.gz')
preflight = json.loads(gzip.decompress(preflight_path.read_bytes()))['fatalGccUbsan']
assert preflight['source_sha256'] == source_hashes
assert preflight['count'] == 48
expected = {k: v for k, v in preflight['checks'].items() if k != 'buffered-stdout-error'}
assert len(expected) == 47
common = {k: v for k, v in expected.items() if k != 'maximum-file-offset'}
assert len(common) == 46
profile_results, reports, downloads = {}, {}, {}
for profile, (artifact_stem, job_name, model, long_bytes, pointer_bytes, sanitized, host_marker) in PROFILES.items():
    artifact_name = 'ack-widths-' + artifact_stem + '-' + CHECKOUT
    artifact = artifacts[artifact_name]
    assert artifact['workflow_run']['id'] == RUN and artifact['workflow_run']['head_sha'] == HEAD
    assert not artifact['expired']
    path = WORK / (artifact_name + '.zip')
    assert path.stat().st_size == artifact['size_in_bytes']
    artifact_sha = digest(path)
    assert artifact['digest'] == 'sha256:' + artifact_sha
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names))
        assert 'aihexlod.json' in names and 'host-widths.json' in names
        raw = {name: json.loads(archive.read(name)) for name in names if name.endswith('.json')}
        report_sha = sha(archive.read('aihexlod.json'))
        width_sha = sha(archive.read('host-widths.json'))
    report, widths = raw['aihexlod.json'], raw['host-widths.json']
    assert report['model'] == widths['model'] == model
    assert report['runner'] == widths['runner'] and host_marker in report['runner']
    if profile.startswith('macos-'): assert report['runner'].startswith('macOS-')
    assert report['sanitized'] is sanitized and widths['sanitized'] is sanitized
    assert widths['passed'] and widths['exit'] == 0
    assert widths['measured']['bits_per_byte'] == 8 and widths['measured']['int'] == 4
    assert widths['measured']['long'] == long_bytes and widths['measured']['pointer'] == pointer_bytes
    assert report['source_sha256'] == source_hashes
    assert report['source_unchanged'] and report['converter_unchanged'] and report['mode'] == 'component'
    assert report['count'] == len(report['checks']) == 47 and set(report['checks']) == set(expected)
    actual_common = {k: v for k, v in report['checks'].items() if k != 'maximum-file-offset'}
    assert actual_common == common
    offset = report['checks']['maximum-file-offset']
    expected_offset = dict(expected['maximum-file-offset'])
    if long_bytes == 4:
        expected_offset.update(error='flash section offset does not fit host file positions', output_preserved=True, output_absent=False)
    assert offset == expected_offset
    assert sum(x['returncode'] == 0 for x in report['checks'].values()) == 34
    assert sum(x['returncode'] == 1 for x in report['checks'].values()) == 13
    if model == 'wasm32':
        assert '4.0.23' in report['compiler']
        assert set(report['converter_sha256']) == {'aihexlod.js', 'aihexlod.wasm'}
    else:
        assert set(report['converter_sha256']) == {'aihexlod.exe'}
    job = jobs[job_name]
    step_name = 'Check AVR flash conversion on Windows' if model == 'llp64' else 'Check native LP64 or Emscripten wasm32'
    step = next(s for s in job['steps'] if s['name'] == step_name)
    assert step['status'] == 'completed' and step['conclusion'] == 'success'
    downloads[profile] = {'id': artifact['id'], 'name': path.name, 'bytes': path.stat().st_size,
                          'sha256': artifact_sha, 'apiDigestVerified': True,
                          'workflowRunId': RUN, 'workflowHead': HEAD, 'checkoutRevision': CHECKOUT}
    profile_results[profile] = {'jobId': job['id'], 'jobUrl': job['html_url'], 'conclusion': 'success',
        'runner': report['runner'], 'compiler': report['compiler'], 'model': model, 'fatalUbsan': sanitized,
        'measuredWidths': {'int': 4, 'long': long_bytes, 'pointer': pointer_bytes},
        'reportSha256': report_sha, 'widthReportSha256': width_sha,
        'sourceHashesMatchReviewedTree': True, 'converterHashesReportedByCi': report['converter_sha256'],
        'passedCases': 47, 'exactOutputs': 34, 'refusals': 13,
        'preservedOutputs': sum(x.get('output_preserved', False) for x in report['checks'].values()),
        'removedPartialOutputs': sum(x.get('output_absent', False) for x in report['checks'].values()),
        'commonCasesMatchLocalAndEveryOtherHost': True, 'maximumFileOffset': offset}
    reports[profile] = raw

out = WORK / 'reports'
out.mkdir(exist_ok=True)
raw_path = out / 'aihexlod-five-hosts-reports.json.gz'
raw_bytes = json.dumps({'github': metadata, 'downloads': downloads, 'reports': reports,
                       'localPreflight': preflight, 'sourceSha256': source_hashes,
                       'workflowSha256': workflow_hashes}, indent=2).encode() + b'\n'
raw_path.write_bytes(gzip.compress(raw_bytes, mtime=0))
summary = {'schemaVersion': 1, 'verifiedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(),
           'status': 'passed',
           'scope': 'Independent downloaded-artifact audit of the aihexlod component qualification on all five configured host profiles. All five jobs and their AVR checks passed; no compiler is rebuilt or guest image executed by this audit.',
           'source': {'publishedHead': HEAD, 'base': BASE, 'syntheticMergeCheckout': CHECKOUT,
                      'reviewedLocalCommit': LOCAL, 'identicalCompleteTree': TREE,
                      'sourceSha256': source_hashes, 'workflowSha256': workflow_hashes},
           'workflow': {k: workflow[k] for k in ('id', 'name', 'head_sha', 'head_branch', 'status', 'conclusion', 'event', 'run_attempt', 'html_url')},
           'profiles': profile_results, 'downloads': downloads,
           'comparison': {'profiles': 5, 'passedCasesEach': 47, 'totalPassedCases': 235,
                          'identicalCommonCaseDictionaries': 46, 'commonDictionarySha256': sha(canonical(common)),
                          'localPreflightReportArchive': preflight_path.name, 'localPreflightReportArchiveSha256': digest(preflight_path),
                          'modelSpecificCase': 'maximum-file-offset',
                          'long32Behavior': 'Reject an unrepresentable fseek offset before replacing existing output.',
                          'lp64Behavior': 'Representable seek succeeds; the deliberately absent payload causes short-read failure and partial-output removal.',
                          'allFixtureInputsIdenticalAcrossProfiles': True},
           'rawReports': {'filename': raw_path.name, 'bytes': raw_path.stat().st_size, 'sha256': digest(raw_path), 'uncompressedSha256': sha(raw_bytes)},
           'verifier': {'filename': Path(__file__).name, 'sha256': digest(Path(__file__))},
           'limits': ['Reports retain original CI observations; component executables are not packaged in these artifacts and are not rerun here.',
                      'HEX text comparisons normalize CRLF to LF; input-object digests are byte-exact.',
                      'The /dev/full stdout failure is a separate 48th installed-Linux CI case, not part of this 47-case cross-host matrix.',
                      'Full push C/C++ CI and actual installed SDK replay remain separate gates.',
                      'This does not qualify AVR CPU execution, initialized-SRAM copying, native64 targets or the frozen SDK candidate a10a6085.']}
summary_path = out / 'aihexlod-five-hosts.json'
summary_path.write_text(json.dumps(summary, indent=2) + '\n')
print(json.dumps({'status': 'passed', 'hosts': 5, 'casesEach': 47, 'totalCases': 235,
                  'identicalCommonCases': 46, 'modelSpecificCases': 1, 'summary': str(summary_path)}, indent=2))
