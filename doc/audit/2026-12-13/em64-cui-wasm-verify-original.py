#!/usr/bin/env python3
"""Independently audit retained CUI browser results in the original CI ZIP."""
import argparse
import base64
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import tarfile
import zipfile

def need(condition, message):
    if not condition:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def expected_core(case):
    fatal = {'Illegal odd or zero argument','Illegal instruction','Divide by 0','Integer overflow','Conversion error'}
    result = case['expectStatus'] == 1 and not case['expectStderrEmpty'] and case.get('expectStderrIncludes') in fatal
    need(case['expectStderrEmpty'] or result, 'unclassified native diagnostic')
    return result

def core_check(data, image, model):
    names = ('wsize psize ML HB DB NProc PI PC HP SP LB AB ES ES_def OnTrap '
             'IgnMask TrapPI FRASize FRA_def HL SL').split()
    fields, offset = {}, 0
    need(len(data) <= 16 * 1024 * 1024, 'oversized core')
    for key in names:
        end = data.find(b'\n', offset)
        need(offset <= end < 2048, 'missing core header')
        line = data[offset:end].decode('ascii')
        need(re.fullmatch(key + r'=-?(?:0|[1-9][0-9]*)', line), 'invalid core field')
        fields[key] = int(line.split('=', 1)[1])
        offset = end + 1
    word, pointer = int.from_bytes(image[8:10], 'little'), int.from_bytes(image[10:12], 'little')
    need(model == f'em{word}{pointer}' and word in (2,4) and pointer in (2,4), 'core model')
    need(fields['wsize'] == word and fields['psize'] == pointer, 'core register model')
    readp = lambda n: int.from_bytes(image[n:n+pointer], 'little')
    text_offset, text_bytes = 16 + 8 * pointer, readp(16)
    need(text_offset + text_bytes <= len(image), 'truncated image text')
    need(fields['DB'] == text_bytes and fields['NProc'] == readp(16 + 2 * pointer), 'core text shape')
    need(data[offset:offset+text_bytes] == image[text_offset:text_offset+text_bytes], 'core text identity')
    f = fields
    need(0 <= f['ML'] < (1 << (8 * pointer)) and 0 <= f['PI'] < f['NProc']
         and 0 < f['PC'] <= text_bytes and f['HB'] >= readp(16 + 5 * pointer)
         and f['HB'] <= f['HP'] <= f['HL'] < f['SL'] <= f['SP'] <= f['ML'] + 1
         and f['SP'] <= f['LB'] <= f['AB'] <= f['ML'] + 1
         and f['OnTrap'] == 2 and f['IgnMask'] == 0 and 0 <= f['FRASize'] <= 8,
         'inconsistent core registers')
    need(len(data) == offset + text_bytes + 2 * (f['HL'] + f['ML'] + 1 - f['SL'] + 8), 'core length')

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive', type=Path, required=True)
    p.add_argument('--artifact-metadata', type=Path, required=True)
    p.add_argument('--artifact-id', type=int, required=True)
    p.add_argument('--source-inventory', type=Path, default=Path(__file__).with_name('em64-cui-wasm-source-inventory.json.gz'))
    p.add_argument('--checkout-commit-metadata', type=Path, required=True)
    p.add_argument('--native-bundle', type=Path, default=Path(__file__).with_name('em64-cui-native-reports.tar.xz'))
    p.add_argument('--local-report', type=Path)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    metadata = json.loads(a.artifact_metadata.read_text())
    records = metadata.get('structuredContent', metadata)['artifacts']
    matches = [r for r in records if r['id'] == a.artifact_id]
    need(len(matches) == 1, 'artifact metadata identity')
    artifact = matches[0]
    reviewed = json.loads(gzip.decompress(a.source_inventory.read_bytes()))
    need(len(reviewed['files']) == reviewed['sourceFileCount']
         and sha(json.dumps(reviewed['files'],sort_keys=True,separators=(',',':')).encode()) == reviewed['sourceTreeSha256'],
         'reviewed source inventory integrity')
    need(artifact['workflow_run']['id'] == 49148698820
         and artifact['workflow_run']['head_sha'] == reviewed['revision'], 'artifact source run binding')
    checkout = json.loads(a.checkout_commit_metadata.read_text())
    digest = hashlib.sha256()
    with a.archive.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    need(a.archive.stat().st_size == artifact['size_in_bytes'], 'original archive size')
    need(artifact['digest'] == 'sha256:' + digest.hexdigest(), 'original archive digest')
    need(not artifact.get('expired'), 'expired artifact')
    audited = {}
    with zipfile.ZipFile(a.archive) as z:
        names = z.namelist()
        need(len(names) == len(set(names)), 'duplicate archive names')
        for n in names:
            path = PurePosixPath(n)
            need(not path.is_absolute() and '..' not in path.parts and '\\' not in n, 'unsafe archive path')
        def find(suffix):
            found = [n for n in names if n == suffix or n.endswith('/' + suffix)]
            need(len(found) == 1, 'nonunique/missing archive input: ' + suffix)
            return found[0]
        def read(name):
            data = z.read(name)
            audited[name] = {'bytes': len(data), 'sha256': sha(data)}
            return data
        def obj(name):
            return json.loads(read(name))
        native_name = find('em64-cui-native/qualification.json')
        native_dir = str(PurePosixPath(native_name).parent)
        native = obj(native_name)
        need(native['status'] == 'passed' and native['sourceCheckout'] == native['sourceAtEnd'], 'native gate/source')
        need(all(c['pass'] for c in native['checks']), 'native case failure')
        need(len(native['fixtures']) == 804 and len(native['runtimeCases']) == 792, 'native CUI case count')
        fixtures = {f['name']: f for f in native['fixtures']}
        need(len(fixtures) == 804, 'duplicate native fixture')
        native_checks = {c['name']:c for c in native['checks']}
        need(len(native_checks) == len(native['checks']) == 804 and set(native_checks) == set(fixtures), 'incomplete native check coverage')
        local = None
        if a.local_report:
            local = json.loads(a.local_report.read_text())
            need(local['status'] == 'passed', 'local reference did not pass')
            local_fixtures = {f['name']: f for f in local['fixtures']}
            need(set(local_fixtures) == set(fixtures), 'local/hosted fixture names')
        for f in fixtures.values():
            for kind in ('source', 'compact', 'image'):
                path = PurePosixPath(f[kind])
                need(len(path.parts) == 1, 'fixture escapes directory')
                need(sha(read(native_dir + '/' + f[kind])) == f[kind + 'Sha256'], 'native fixture hash')
            if local:
                need(all(f[k + 'Sha256'] == local_fixtures[f['name']][k + 'Sha256'] for k in ('source','compact','image')), 'local/hosted bytes differ')
        expected = {f['name']: f for f in native['runtimeCases']}
        need(len(expected) == 792, 'duplicate replay name')
        need(Counter(f['model'] for f in expected.values()) == {'em22':275,'em24':275,'em44':242}, 'replay model coverage')
        for name,c in native_checks.items():
            if name in expected:
                e = expected[name]
                need(c['status'] == e['expectStatus'] and c['stdoutHex'] == e['expectStdoutHex']
                     and (not c['stderr']) == e['expectStderrEmpty'], 'native observed outcome differs from expectation')
                if 'expectStderrIncludes' in e:
                    need(e['expectStderrIncludes'] in c['stderr'], 'native diagnostic differs')
            elif c['expectedFraWarning'] is not None:
                need(('Returned function result may be garbled' in c['messages']) == c['expectedFraWarning'], 'native FRA diagnostic')
        native_bundle_sha = sha(a.native_bundle.read_bytes())
        need(native_bundle_sha == '046010f2cea2986028989a5596f77bdeffb05496604a6a3fafdd120b84441f64', 'shared native bundle identity')
        with tarfile.open(a.native_bundle,'r:xz') as t:
            for profile in ('long32','long64'):
                base = profile + '/em64-cui/'
                shared = json.load(t.extractfile(base + 'qualification.json'))
                need(shared['status'] == 'passed' and shared['runtimeCases'] == native['runtimeCases'], 'shared native expectations differ')
                shared_fixtures = {f['name']:f for f in shared['fixtures']}
                need(set(shared_fixtures) == set(fixtures), 'shared native fixture set differs')
                shared_checks = {c['name']:c for c in shared['checks'] if not c['name'].endswith('-baseline')}
                need(set(shared_checks) == set(native_checks), 'shared native check set differs')
                need(all(all(c[k] == shared_checks[name][k] for k in ('pass','status','stdoutHex','expectedFraWarning'))
                         for name,c in native_checks.items()), 'native outcomes differ across build hosts')
                for name,f in fixtures.items():
                    sf = shared_fixtures[name]
                    for kind in ('source','compact','image'):
                        need(f[kind+'Sha256'] == sf[kind+'Sha256']
                             == sha(t.extractfile(base+sf[kind]).read()), 'shared native fixture bytes differ')
        # The artifact also retains a separate MIPS-only package. Bind the
        # manifest to the same build root as this CUI native report.
        manifest_name = str(PurePosixPath(native_dir).parent / 'package/manifest.json')
        need(manifest_name in names, 'missing parent package manifest')
        package_dir = str(PurePosixPath(manifest_name).parent)
        manifest_data = read(manifest_name)
        manifest = json.loads(manifest_data)
        build_receipt = obj(str(PurePosixPath(native_dir).parent / 'build-receipt.json'))
        need(build_receipt['manifestSha256'] == sha(manifest_data)
             and build_receipt['source'] == manifest['source'], 'build receipt/package binding')
        need(manifest['toolchain']['emscriptenVersion'] == '4.0.23', 'unpinned Emscripten version')
        ns, ms = native['sourceCheckout'], manifest['source']
        need(checkout['sha'] == ms['revision'] and checkout['tree']['sha'] == reviewed['tree'], 'actual checkout differs from reviewed tree')
        need(ms['sourceTreeSha256'] == reviewed['sourceTreeSha256']
             and ms['sourceFileCount'] == reviewed['sourceFileCount']
             and manifest['sourceExcludedPaths'] == reviewed['sourceExcludedPaths'], 'hosted source differs from independently reconstructed Git inventory')
        need(not ms['dirty'] and not ms['changedPaths'], 'dirty package source')
        need(all(ns[k] == ms[k] for k in ('repository','revision','dirty','changedPaths'))
             and ns['sha256'] == ms['sourceTreeSha256'] and ns['excludedPaths'] == manifest['sourceExcludedPaths'], 'native/package source mismatch')
        files = {f['path']: f for f in manifest['files']}
        need(len(files) == len(manifest['files']), 'duplicate package file')
        stage = manifest['stages']['/ack/lib/ack/em_int']
        assets = ('em.mjs','em-runtime.mjs','em-worker.mjs','cpm-runtime.mjs',stage['module'],stage['wasm'])
        for asset in assets:
            data = read(package_dir + '/' + asset)
            need(len(data) == files[asset]['bytes'] and sha(data) == files[asset]['sha256'], 'package runner asset hash')
        package = {'manifestSha256':sha(manifest_data),'source':ms,
                   'runner':{'moduleSha256':files[stage['module']]['sha256'],'wasmSha256':files[stage['wasm']]['sha256']}}
        summaries = {}
        for browser in ('chromium','firefox','webkit'):
            prefix = 'em64-cui-hosts/' + browser + '/'
            host = obj(find(prefix + 'qualification.json'))
            payload = obj(find(prefix + 'runner-cases.json'))
            need(host['status'] == 'passed' and host['package'] == package and payload['package'] == package, 'host/package identity')
            cases = {c['name']:c for c in payload['cases']}
            need(len(cases) == len(payload['cases']) == 792 and set(cases) == set(expected), 'payload case names')
            for name,c in cases.items():
                e = expected[name]
                need(all(c[k] == e[k] for k in ('model','expectStatus','expectStdoutHex','expectStderrEmpty')), 'payload expectation changed')
                need(c.get('expectStderrIncludes') == e.get('expectStderrIncludes'), 'payload diagnostic changed')
                need(c['expectCoreDump'] is expected_core(e), 'payload core requirement changed')
                image = base64.b64decode(c['artifactBase64'], validate=True)
                need(sha(image) == c['artifactSha256'] == e['imageSha256'] == fixtures[name]['imageSha256'], 'payload image hash')
                c['_image'] = image
            want_engines = {'node',browser} if browser == 'chromium' else {browser}
            need(set(host['engines']) == want_engines, 'wrong engine set')
            for engine,result in host['engines'].items():
                need(result['status'] == 'passed' and result['package'] == package, 'engine status/source')
                need(result['engine']['name'] == engine and result['engine'].get('version'), 'engine identity')
                raw_result = obj(find(prefix + engine + '-raw.json'))
                need(raw_result == result, 'raw engine report differs')
                rows = {r['name']:r for r in result['cases']}
                need(len(rows) == len(result['cases']) == 792 and set(rows) == set(cases), 'engine case names')
                core_count = 0
                for name,row in rows.items():
                    c = cases[name]
                    need(row['model'] == c['model'] and row['artifactSha256'] == c['artifactSha256'], 'engine case identity')
                    if c['model'] == 'em24':
                        need(row['status'] == 'refused-as-required' and row['executed'] is False
                             and row['code'] == 'UNSUPPORTED_OPTION', 'EM24 was not an explicit refusal')
                        continue
                    need(row['status'] == 'passed' and row['executed'] is True and row['exitCode'] == c['expectStatus']
                         and row['stdoutHex'] == c['expectStdoutHex'] and row['runner'] == package['runner']
                         and row['manifestSha256'] == package['manifestSha256'], 'engine outcome')
                    diagnostic = bytes.fromhex(row['stderrHex']).decode(errors='replace')
                    need((not diagnostic) == c['expectStderrEmpty'], 'stderr presence')
                    if 'expectStderrIncludes' in c:
                        need(c['expectStderrIncludes'] in diagnostic, 'stderr content')
                    files_hex = row['filesHex']
                    need(set(files_hex) == ({'int.core'} if c['expectCoreDump'] else set()), 'unexpected returned files')
                    if c['expectCoreDump']:
                        need(f'(Fatal error) program.out: trap "{c["expectStderrIncludes"]}" not caught' in diagnostic, 'wrong fatal trap shape')
                        core_check(bytes.fromhex(files_hex['int.core']), c['_image'], c['model'])
                        core_count += 1
                controls = {c['name']:c['status'] for c in result['controls']}
                need(core_count == sum(expected_core(c) for c in expected.values() if c['model'] != 'em24'), 'engine core count')
                wanted = {'oracle-rejects-wrong-status-and-bytes','oracle-rejects-missing-corrupt-or-extra-core-and-wrong-trap',
                          'fresh-state-after-interpreter-refusal','fresh-files-and-repeat-on-one-runner'}
                need(set(controls) == wanted and len(result['controls']) == 4 and set(controls.values()) == {'passed'}, 'engine controls')
                need(result['summary'] == {'executedCases':517,'refusedEm24Cases':275,'controls':4}, 'engine summary')
                if engine != 'node':
                    obs = result['observations']
                    need(not obs['externalRequests'] and not obs['pageErrors'] and result['mainThreadTimerTicks'] > 0
                         and len(obs['workers']) >= 517, 'browser observations')
                    need(len(set(obs['workers'])) == 1
                         and re.fullmatch(r'http://127\.0\.0\.1:[0-9]+/package/em-worker\.mjs',obs['workers'][0]), 'public worker endpoint')
                    need(result['engine']['playwrightVersion'] == '1.62.0', 'browser tool version')
                summaries[engine] = {**result['summary'],'verifiedCoreDumps':core_count,'engine':result['engine']}
        need(set(summaries) == {'node','chromium','firefox','webkit'}, 'missing engine')
    audit = {'status':'passed','scope':'CUI public EM22/44 execution; EM24 explicit API refusal',
             'originalArtifact':artifact,'archiveSha256':digest.hexdigest(),'nativeSource':ns,'package':package,
             'reviewedSource':{k:v for k,v in reviewed.items() if k != 'files'},
             'actualCheckout':{'sha':checkout['sha'],'tree':checkout['tree']['sha']},
             'sharedNativeFixtureBundle':{'file':'em64-cui-native-reports.tar.xz','bytes':a.native_bundle.stat().st_size,
                                         'sha256':native_bundle_sha,'profiles':['long32','long64'],
                                         'all804SourceCompactImageHashesMatch':True,'all792RuntimeExpectationsMatch':True},
             'nativeChecks':len(native['checks']),'nativeImages':804,'runtimeCases':792,
             'matchesLocalFixtures':bool(local),'engines':summaries,'auditedEntries':audited,
             'limitations':['Full workflow completion is recorded separately from these retained CUI runtime results.']}
    a.output.write_text(json.dumps(audit,indent=2)+'\n')
    print(json.dumps({k:v for k,v in audit.items() if k not in ('auditedEntries','originalArtifact','package','nativeSource')},indent=2))

if __name__ == '__main__':
    main()
