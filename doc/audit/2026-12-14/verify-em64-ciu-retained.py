#!/usr/bin/env python3
"""Verify retained results for #363. Original core bodies require the original ZIP."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import base64
import gzip
import json
import re
import tarfile


HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / '2026-12-13'
PREFIX = 'em64-ciu-corrected-public-'


def require(condition, label):
    if not condition:
        raise ValueError(label)


def digest(data):
    return sha256(data).hexdigest()


def read(name):
    raw = (HERE / (PREFIX + name)).read_bytes()
    return json.loads(gzip.decompress(raw) if name.endswith('.gz') else raw)


def main():
    api = read('final-workflow.json.gz')
    audit = read('artifact.json.gz')
    omissions = read('standalone-omissions.json.gz')
    first = json.loads((PREVIOUS / (PREFIX + 'gates.json')).read_bytes())
    run, job = api['workflow'], api['jobs'][0]
    require(run['id'] == job['run_id'] == 49161755702 and job['id'] == 151232050630,
            'run/job identity')
    require(run['status'] == job['status'] == 'completed' and
            run['conclusion'] == job['conclusion'] == 'success', 'workflow result')
    require(len(first['requiredPublicSteps']) == 12, 'required step count')
    for step in first['requiredPublicSteps']:
        matches = [s for s in job['steps'] if s['name'] == step['name']]
        require(len(matches) == 1 and matches[0]['conclusion'] == 'success' and
                matches[0]['number'] == step['number'], 'required gate')
    artifact, = api['artifacts']
    require(artifact == audit['originalArtifact'] and artifact['id'] == 16700133386 and
            artifact['workflow_run']['id'] == run['id'] and
            artifact['workflow_run']['head_sha'] == first['source']['reviewedHead'],
            'artifact identity')
    require(artifact['digest'] == 'sha256:' + audit['archiveSha256'] and
            audit['archiveSha256'] == omissions['archiveSha256'] ==
            '32be83a66fd722ab5db517d13bad45f8d713ee4cb5b683018e7ab5de1f0bfc17',
            'original ZIP digest')
    require(len(omissions['omitted']) == omissions['standaloneCoreFilesOmitted'] == 269 and
            all(set(f) == {'bytes', 'sha256'} and f['bytes'] >= 0 and
                re.fullmatch('[0-9a-f]{64}', f['sha256']) for f in omissions['omitted'].values()),
            'standalone omission ledger')
    require(audit['status'] == 'passed' and audit['matchesLocalFixtures'] and
            audit['actualCheckout']['sha'] == first['source']['expectedCheckout'] and
            audit['actualCheckout']['tree'] == first['source']['reviewedTree'] and
            audit['reviewedSource']['sha256'] == first['source']['canonicalInventorySha256'] and
            audit['verifierSha256'] == digest((PREVIOUS / 'verify-em64-ciu-corrected-public.py').read_bytes()),
            'reviewed source and verifier')
    retained = audit['retainedReports']
    packed = (HERE / (PREFIX + 'artifact-reports.json.gz')).read_bytes()
    unpacked = gzip.decompress(packed)
    require(len(packed) == retained['bytes'] and digest(packed) == retained['sha256'] and
            digest(unpacked) == retained['uncompressedSha256'], 'retained report digests')
    require(not re.search(rb'"file_uri"|[?&](?:sig|signature|token|access_token|x-amz-signature)=',
                          unpacked, re.I), 'transient reference')
    bundle = json.loads(unpacked)
    reports = bundle['reports']
    require(len(reports) == 13 and set(reports) <= set(audit['auditedEntries']),
            'selected report identity')
    redactions = {r['path']: r for r in bundle['coreRedactions']}
    require(len(redactions) == len(bundle['coreRedactions']) ==
            retained['redactedCoreOccurrences'] == 1872, 'core occurrence count')
    native = reports['wasm/em64-ciu-native/qualification.json']
    manifest = reports['wasm/package/manifest.json']
    build = reports['wasm/build-receipt.json']
    package = audit['package']
    require(build['source'] == manifest['source'] == package['source'] and
            build['manifestSha256'] == package['manifestSha256'] ==
            audit['auditedEntries']['wasm/package/manifest.json']['sha256'] and
            manifest['source']['revision'] == audit['actualCheckout']['sha'] and
            manifest['source']['sourceTreeSha256'] == audit['reviewedSource']['sha256'] and
            manifest['toolchain']['emscriptenVersion'] == '4.0.23', 'package binding')
    require(native['status'] == 'passed' and native['sourceAtEnd'] == native['sourceCheckout']
            == audit['nativeSource'] and len(native['checks']) == 693 and
            all(c['pass'] for c in native['checks']), 'native results')
    native_file = PREVIOUS / 'em64-ciu-corrected-native-reports.tar.xz'
    require(digest(native_file.read_bytes()) ==
            'eaf4e460c653eb33c1439dd0d3fd9288af705eb416f2b464e71f07e020429e95',
            'shared native archive')
    with tarfile.open(native_file, 'r:xz') as archive:
        for profile in ('long32', 'long64'):
            data = archive.extractfile('retained/' + profile + '/em64-ciu/qualification.json').read()
            shared = json.loads(data)
            require(digest(data) == audit['sharedNativeReports'][profile]['sha256'] and
                    shared['runtimeCases'] == native['runtimeCases'] and
                    shared['fixtures'] == native['fixtures'], 'native reference ' + profile)
    expected = {c['name']: c for c in native['runtimeCases']}
    require(len(expected) == len(native['runtimeCases']) == 681, 'runtime coverage')
    engines = {}
    for browser in ('chromium', 'firefox', 'webkit'):
        root = 'wasm/em64-ciu-hosts/' + browser + '/'
        key = root + 'qualification.json'
        host = reports[key]
        payload = reports[root + 'runner-cases.json']
        require(payload['package'] == host['package'] == package and host['status'] == 'passed',
                'host identity')
        require(len(payload['cases']) == 681 and {c['name'] for c in payload['cases']} == set(expected),
                'input identities')
        for case in payload['cases']:
            ref = expected[case['name']]
            require(digest(base64.b64decode(case['artifactBase64'], validate=True)) ==
                    case['artifactSha256'] == ref['imageSha256'] and
                    case['expectIgnoreMask'] == ref['expectIgnoreMask'], 'input contract')
        for name, result in host['engines'].items():
            raw = root + name + '-raw.json'
            require(result == reports[raw] and result['status'] == 'passed' and
                    result['package'] == package and result['engine']['name'] == name,
                    'engine identity')
            require(len(result['cases']) == 681 and {r['name'] for r in result['cases']} == set(expected),
                    'engine case set')
            counts, masks = Counter(), Counter()
            for index, row in enumerate(result['cases']):
                ref = expected[row['name']]
                require(row['model'] == ref['model'] and row['artifactSha256'] == ref['imageSha256'],
                        'output identity')
                if ref['model'] == 'em24':
                    require(row['executed'] is False and row['status'] == 'refused-as-required' and
                            row['code'] == 'UNSUPPORTED_OPTION', 'public EM24 refusal')
                    counts['refusedEm24Cases'] += 1
                    continue
                counts['executedCases'] += 1
                require(row['executed'] is True and row['status'] == 'passed' and
                        row['exitCode'] == ref['expectStatus'] and row['stdoutHex'] == ref['expectStdoutHex']
                        and row['runner'] == package['runner'] and
                        row['manifestSha256'] == package['manifestSha256'], 'execution output')
                diagnostic = bytes.fromhex(row['stderrHex']).decode(errors='replace')
                require((not diagnostic) == ref['expectStderrEmpty'] and
                        ref.get('expectStderrIncludes', '') in diagnostic, 'diagnostic')
                if not diagnostic:
                    require(not row['filesHex'], 'unexpected returned file')
                    continue
                masks[str(ref['expectIgnoreMask'])] += 1
                require(set(row['filesHex']) == {'int.core'}, 'missing omission marker')
                marker = row['filesHex']['int.core']
                require(set(marker) == {'sha256', 'bytes', 'payloadRetained'} and
                        marker['payloadRetained'] is False and marker['bytes'] > 0 and
                        re.fullmatch('[0-9a-f]{64}', marker['sha256']), 'core metadata')
                for path in (key + '/engines/' + name, raw):
                    ptr = f'/{path}/cases/{index}/filesHex/int.core'
                    require(redactions.pop(ptr) == {'path': ptr, **marker}, 'core omission provenance')
            counts['controls'] = len(result['controls'])
            require(all(c['status'] == 'passed' for c in result['controls']) and
                    counts == result['summary'] == {'executedCases': 448, 'refusedEm24Cases': 233,
                                                    'controls': 5}, 'totals')
            require(masks == audit['engines'][name]['ignoreMaskCounts'] == {'0': 216, '1024': 18},
                    'expected masks and original audit counts')
            engines[name] = {**counts, 'coreExpectationsByMask': dict(masks)}
    require(set(engines) == {'node', 'chromium', 'firefox', 'webkit'} and not redactions,
            'engine and omission coverage')
    print(json.dumps({'status': 'passed', 'engines': engines, 'coreBodiesRechecked': False}, indent=2))


if __name__ == '__main__':
    main()
