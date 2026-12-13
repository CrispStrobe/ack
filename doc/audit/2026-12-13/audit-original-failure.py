#!/usr/bin/env python3
"""Bind the original public failure to its artifact and retain no core payloads."""
import base64
from collections import Counter
import datetime
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import zipfile

WORK = Path(__file__).resolve().parent
ROOT = Path('/tmp/ack-604bb2ca1be0')
HEAD = '4954b6e9e75c926e0171bda1f62464191952b622'
CHECKOUT = '77fd86f522a38efe3603e5bf5107fdc97280f18f'
INVENTORY = '877d39997f76ad667dcf5bdad6358daffd2cbe336bbcc5deefcd9e15b9c3fb4d'
sha = lambda data: hashlib.sha256(data).hexdigest()
load = lambda path: json.loads(path.read_bytes())
artifact = load(WORK / 'em64-ciu-public-gates.json')['artifactAudit']['availableTargetArtifacts'][0]
archive = WORK / 'original-public.zip'
assert archive.stat().st_size == artifact['size_in_bytes']
assert 'sha256:' + sha(archive.read_bytes()) == artifact['digest']
selected_hashes, selected = {}, {}
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    def read(name):
        data = z.read(name)
        selected_hashes[name] = {'bytes': len(data), 'sha256': sha(data)}
        return data
    def read_json(name):
        selected[name] = json.loads(read(name))
        return selected[name]
    manifest = read_json('wasm/package/manifest.json')
    build = read_json('wasm/build-receipt.json')
    source = manifest['source']
    assert source['revision'] == CHECKOUT and source['sourceTreeSha256'] == INVENTORY
    assert source['sourceFileCount'] == 10946 and not source['dirty'] and not source['changedPaths']
    assert build['source'] == source
    manifest_sha = selected_hashes['wasm/package/manifest.json']['sha256']
    assert build['manifestSha256'] == manifest_sha
    for item in manifest['files']:
        data = z.read('wasm/package/' + item['path'])
        assert len(data) == item['bytes'] and sha(data) == item['sha256'], item['path']
    native = read_json('wasm/em64-ciu-native/qualification.json')
    installed = load(WORK.parent / 'installed/installed-replay/qualification.json')
    corrected = load(WORK.parent / 'ciu-mask-fix/native/qualification.json')
    assert native['status'] == 'passed' and len(native['checks']) == 693
    assert native['runtimeCases'] == installed['runtimeCases']
    assert native['oracles'] == installed['oracles']
    assert native['sourceCheckout']['revision'] == CHECKOUT
    assert native['sourceCheckout']['sha256'] == INVENTORY
    assert native['sourceCheckout'] == native['sourceAtEnd']
    assert native['fixtures'] == installed['fixtures']
    for item in native['fixtures']:
        for key in ('source', 'compact', 'image'):
            data = z.read('wasm/em64-ciu-native/' + item[key])
            assert sha(data) == item[key + 'Sha256']
    prefix = 'wasm/em64-ciu-hosts/chromium/'
    payload = read_json(prefix + 'runner-cases.json')
    raw = read_json(prefix + 'node-raw.json')
    process = read_json(prefix + 'node-process.json')
    qualification = read_json(prefix + 'qualification.json')
    assert raw['status'] == qualification['status'] == 'failed' and process['status'] == 1
    assert qualification['engines'] == {'node': raw}
    assert payload['package']['source'] == source and payload['package']['manifestSha256'] == manifest_sha
    package_files = {item['path']: item for item in manifest['files']}
    stage = manifest['stages']['/ack/lib/ack/em_int']
    assert payload['package']['runner'] == {'moduleSha256': package_files[stage['module']]['sha256'],
                                         'wasmSha256': package_files[stage['wasm']]['sha256']}
    fixtures = {item['name']: item for item in native['runtimeCases']}
    expectations = {item['name']: item for item in corrected['runtimeCases']}
    cases = {item['name']: item for item in payload['cases']}
    rows = {item['name']: item for item in raw['cases']}
    assert len(rows) == len(raw['cases']) == len(cases) == len(fixtures) == 681
    assert rows.keys() == cases.keys() == fixtures.keys() == expectations.keys()
    counts = dict(Counter(item['status'] for item in rows.values()))
    assert counts == {'passed': 430, 'failed': 18, 'refused-as-required': 233}
    probe_cases = []
    for name, row in rows.items():
        case, native_case, expected = cases[name], fixtures[name], expectations[name]
        assert {k: v for k, v in expected.items() if k != 'expectIgnoreMask'} == native_case
        image = base64.b64decode(case['artifactBase64'], validate=True)
        assert sha(image) == case['artifactSha256'] == row['artifactSha256'] == native_case['imageSha256']
        assert image == z.read('wasm/em64-ciu-native/' + native_case['image'])
        assert 'expectIgnoreMask' not in case
        if case['model'] == 'em24':
            assert row['status'] == 'refused-as-required' and not row['executed']
            assert row['code'] == 'UNSUPPORTED_OPTION'
            continue
        assert row['executed'] and row['exitCode'] == case['expectStatus']
        assert row['stdoutHex'] == case['expectStdoutHex']
        assert (not row['stderrHex']) is case['expectStderrEmpty']
        assert row['runner'] == payload['package']['runner'] and row['manifestSha256'] == manifest_sha
        if 'expectStderrIncludes' in case:
            assert case['expectStderrIncludes'] in bytes.fromhex(row['stderrHex']).decode()
        if case['expectCoreDump']:
            assert set(row['filesHex']) == {'int.core'}
            probe_cases.append({'fixture': {**case, 'expectIgnoreMask': expected['expectIgnoreMask']},
                                'artifactBase64': case['artifactBase64'], 'coreHex': row['filesHex']['int.core']})
        else:
            assert row['filesHex'] == {}
        if row['status'] == 'failed':
            assert expected['expectIgnoreMask'] == 1024
            assert row['error']['message'] == name + ': inconsistent fatal core registers'
    assert len(probe_cases) == 234
    assert len(raw['controls']) == 4 and all(item['status'] == 'passed' for item in raw['controls'])
    assert not any(name.startswith('wasm/em64-ciu-hosts/') and name.endswith('-raw.json')
                   and not name.endswith('/node-raw.json') for name in z.namelist())

with tempfile.TemporaryDirectory(prefix='original-mask-audit-', dir=WORK) as raw_work:
    old = Path(raw_work) / 'old.mjs'
    old.write_bytes(subprocess.check_output(['git', 'show', HEAD + ':tests/wasm/em64-values.mjs'], cwd=ROOT))
    process = subprocess.run(['node', str(WORK / 'check-original-core-masks.mjs'),
                              str(ROOT / 'tests/wasm/em64-values.mjs'), str(old)],
                             input=json.dumps(probe_cases).encode(), capture_output=True, timeout=60)
    assert process.returncode == 0, process.stderr.decode(errors='replace')
    mask_checks = json.loads(process.stdout)
assert sum(not item['previousOracleAccepted'] for item in mask_checks) == 18
assert sum(item['observedIgnoreMask'] == 1024 for item in mask_checks) == 18
assert all(item['observedIgnoreMask'] == item['expectIgnoreMask'] for item in mask_checks)
redacted_cores = []
def sanitize(value, path=''):
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            child_path = path + '/' + key
            if key == 'int.core':
                core = bytes.fromhex(item)
                evidence = {'bytes': len(core), 'sha256': sha(core), 'payloadRetained': False}
                redacted_cores.append({'path': child_path, **evidence})
                result[key] = evidence
            else:
                result[key] = sanitize(item, child_path)
        return result
    if isinstance(value, list):
        return [sanitize(item, path + '/' + str(index)) for index, item in enumerate(value)]
    return value
safe = sanitize(selected)
assert len(redacted_cores) == 468
bundle = WORK / 'em64-ciu-original-public-failure-reports.json.gz'
bundle.write_bytes(gzip.compress((json.dumps({'reports': safe, 'coreRedactions': redacted_cores,
                                            'maskChecks': mask_checks}, indent=2) + '\n').encode(), mtime=0))
receipt = {'schemaVersion': 1, 'status': 'original-failure-confirmed',
    'capturedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': 'Original failed public Node run only; corrected JavaScript rechecks original Wasm cores. No corrected-head hosted success or browser execution claimed.',
    'reviewedHead': HEAD, 'reviewedTree': '633ebf88ef589fd9399ad318b33b05b7d7647320',
    'artifact': artifact, 'originalZipBytesVerified': True, 'originalZipCrcVerified': True,
    'actualPackageSource': source, 'packageManifestSha256': manifest_sha,
    'packageEntriesVerified': len(manifest['files']), 'originalReportBytes': selected_hashes,
    'nativeImageSetsCompared': 693, 'runtimeCaseExpectationsCompared': 681,
    'originalNodeCounts': counts, 'originalNodeControlCount': 4, 'originalBrowserReports': 0,
    'executedCoreChecks': len(mask_checks), 'actualMaskedCores': 18,
    'previousOracleRejections': 18, 'correctedOracleAcceptances': 234,
    'oppositeMaskExpectationRejections': 234,
    'correctedHarnessSha256': sha((ROOT / 'tests/wasm/em64-values.mjs').read_bytes()),
    'correctedExpectationsReportSha256': sha((WORK.parent / 'ciu-mask-fix/native/qualification.json').read_bytes()),
    'retainedReports': {'filename': bundle.name, 'bytes': bundle.stat().st_size, 'sha256': sha(bundle.read_bytes())},
    'redactedCoreOccurrences': len(redacted_cores), 'corePayloadRetained': False,
    'verifierSha256': {p.name: sha(p.read_bytes()) for p in (Path(__file__), WORK / 'check-original-core-masks.mjs')}}
(WORK / 'em64-ciu-original-public-failure.json').write_text(json.dumps(receipt, indent=2) + '\n')
archive.unlink()
print(json.dumps({key: receipt[key] for key in ('status', 'packageEntriesVerified', 'originalNodeCounts',
    'executedCoreChecks', 'previousOracleRejections', 'correctedOracleAcceptances',
    'oppositeMaskExpectationRejections', 'corePayloadRetained')}, indent=2))
