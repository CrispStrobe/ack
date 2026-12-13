#!/usr/bin/env python3
"""Capture the corrected public CIU gate independently of full artifact qualification."""
import concurrent.futures
import argparse
import datetime
import gzip
import hashlib
import json
from pathlib import Path
import urllib.request

WORK = Path(__file__).resolve().parent
EVIDENCE = WORK.parent
RUN, JOB = 49161755702, 151232050630
HEAD = '4160067e1ef91a4ac9ec4321be9442f726d28228'
TREE = '77f1ebda503fad758524517b3ae6d1dc62be57f1'
CHECKOUT = 'fb7a5f94f86976a68714fc38e190a2bc10a9cb09'
INVENTORY = 'e21405b83d33178eceef1c3cc86c956a13f72648b9a98652d574dbeb3b688d8e'
API = 'https://api.github.com/repos/CrispStrobe/ack'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--final-workflow', action='store_true')
args = parser.parse_args()
output_stem = 'em64-ciu-corrected-public-' + ('final-workflow' if args.final_workflow else 'gates')
sha = lambda data: hashlib.sha256(data).hexdigest()
load = lambda path: json.loads(path.read_bytes())
required = load(EVIDENCE / 'reviewed-source.json')['requiredPublicSteps']
assert len(required) == len(set(required)) == 12

def get(path):
    request = urllib.request.Request(API + path, headers={
        'Accept': 'application/vnd.github+json', 'Cache-Control': 'no-cache',
        'User-Agent': 'ACK-CIU-corrected-public-gate-audit'})
    with urllib.request.urlopen(request, timeout=25) as response:
        return json.load(response)

with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
    workflow, jobs, artifacts = list(pool.map(get, (
        f'/actions/runs/{RUN}', f'/actions/runs/{RUN}/jobs?per_page=100',
        f'/actions/runs/{RUN}/artifacts?per_page=100')))
captured = datetime.datetime.now(datetime.timezone.utc).isoformat()
initial = load(WORK / 'initial-source-binding.json')
reviewed, checkout = initial['reviewedCommit'], initial['expectedCheckoutCommit']
assert workflow['id'] == RUN and workflow['head_sha'] == HEAD and workflow['event'] == 'pull_request'
assert reviewed['sha'] == HEAD and reviewed['commit']['tree']['sha'] == TREE
assert checkout['sha'] == CHECKOUT and checkout['commit']['tree']['sha'] == TREE
assert [item['sha'] for item in checkout['parents']] == ['580c12f6fc27245fa4393e144a564e10ad2806f0', HEAD]
matches = [job for job in jobs['jobs'] if job['id'] == JOB]
assert len(matches) == 1
job = matches[0]
assert job['run_id'] == RUN and job['name'] == 'multi-language-cpm'
steps = []
for name in required:
    matches = [step for step in job['steps'] if step['name'] == name]
    assert len(matches) <= 1
    steps.append(matches[0] if matches else {'name': name, 'notYetListed': True})
passed = all(step.get('status') == 'completed' and step.get('conclusion') == 'success' for step in steps)
failed = any(step.get('conclusion') == 'failure' for step in steps)
inventory = json.loads(gzip.decompress((EVIDENCE / 'native-corrected/source-tree-inventory.json.gz').read_bytes()))
assert inventory['revision'] == HEAD and inventory['sha256'] == INVENTORY and len(inventory['files']) == 10946
assert sha(json.dumps(inventory['files'], sort_keys=True, separators=(',', ':')).encode()) == INVENTORY
native = load(EVIDENCE / 'ciu-mask-fix/native/qualification.json')
fatal_diagnostics = {'Illegal odd or zero argument', 'Illegal instruction', 'Divide by 0', 'Integer overflow', 'Conversion error'}
fatal = [case for case in native['runtimeCases'] if case['expectStatus'] == 1
         and case.get('expectStderrIncludes') in fatal_diagnostics]
executed = [case for case in native['runtimeCases'] if case['model'] != 'em24']
public_fatal = [case for case in fatal if case['model'] != 'em24']
expected = {'runtimeCasesPerEngine': len(native['runtimeCases']),
    'executedEm22Em44PerEngine': len(executed),
    'refusedEm24PerEngine': sum(case['model'] == 'em24' for case in native['runtimeCases']),
    'fatalExecutedCasesPerEngine': len(public_fatal),
    'maskedFatalExecutedCasesPerEngine': sum(case['expectIgnoreMask'] == 1024 for case in public_fatal),
    'nativeFatalCasesAcrossAllModels': len(fatal),
    'nativeOnlyFraChecksExcluded': len(native['checks']) - len(native['runtimeCases']),
    'controlsPerEngine': 5}
target_artifacts = [artifact for artifact in artifacts['artifacts'] if artifact['name'].startswith('ack-wasm-targets-')]
for artifact in target_artifacts:
    assert artifact['workflow_run']['id'] == RUN and artifact['workflow_run']['head_sha'] == HEAD
raw = {'capturedAt': captured, 'workflow': workflow, 'jobs': jobs, 'artifacts': artifacts,
       'reviewedCommit': reviewed, 'expectedCheckoutCommit': checkout}
raw_bytes = (json.dumps(raw, indent=2) + '\n').encode()
raw_path = WORK / (output_stem + '-reports.json.gz')
raw_path.write_bytes(gzip.compress(raw_bytes, mtime=0))
receipt = {'schemaVersion': 1, 'capturedAt': captured,
    'status': 'required-public-gates-passed' if passed else 'required-public-gates-failed' if failed else 'required-public-gates-pending',
    'source': {'reviewedHead': HEAD, 'reviewedTree': TREE, 'expectedCheckout': CHECKOUT,
               'expectedCheckoutTreeMatchesReviewed': True, 'canonicalInventorySha256': INVENTORY,
               'sourceFileCount': len(inventory['files']), 'actualPackageCheckoutVerified': False},
    'workflow': {key: workflow[key] for key in ('id', 'name', 'head_sha', 'head_branch', 'status', 'conclusion', 'event', 'html_url')},
    'job': {'id': JOB, 'name': job['name'], 'status': job['status'], 'conclusion': job['conclusion'],
            'successfulSteps': sum(step['conclusion'] == 'success' for step in job['steps']),
            'activeSteps': [step for step in job['steps'] if step['status'] == 'in_progress'],
            'failedSteps': [step for step in job['steps'] if step['conclusion'] == 'failure']},
    'requiredPublicSteps': steps, 'requiredStepCount': len(required),
    'requiredStepsPassed': sum(step.get('status') == 'completed' and step.get('conclusion') == 'success' for step in steps),
    'allRequiredStepsPassed': passed,
    'expectedArtifactContract': {**expected, 'engines': ['node', 'chromium', 'firefox', 'webkit'],
        'derivedFromReportSha256': sha((EVIDENCE / 'ciu-mask-fix/native/qualification.json').read_bytes()),
        'contractSource': 'Corrected local native fixture expectations. New public per-engine artifact counts remain unverified.'},
    'artifactAudit': {'status': 'pending', 'availableTargetArtifacts': target_artifacts,
                      'originalZipDownloaded': False, 'originalPerEngineResultsVerified': False,
                      'packageAndRunnerAssetHashesVerified': False},
    'retainedReports': {'filename': raw_path.name, 'bytes': raw_path.stat().st_size,
                        'sha256': sha(raw_path.read_bytes()), 'uncompressedSha256': sha(raw_bytes)},
    'captureScriptSha256': sha(Path(__file__).read_bytes()),
    'scope': 'Required public step outcomes on the reviewed corrected head. Broader workflow outcome and independent original package/per-engine artifact audit remain separate gates.'}
receipt_path = WORK / (output_stem + '.json')
receipt_path.write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps({'status': receipt['status'], 'capturedAt': captured,
    'requiredStepsPassed': receipt['requiredStepsPassed'], 'workflowStatus': workflow['status'],
    'workflowConclusion': workflow['conclusion'], 'availableTargetArtifacts': len(target_artifacts),
    'activeSteps': [step['name'] for step in receipt['job']['activeSteps']]}, indent=2))
