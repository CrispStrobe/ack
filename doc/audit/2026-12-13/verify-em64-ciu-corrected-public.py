#!/usr/bin/env python3
"""Independently audit retained CIU browser results in the original CI ZIP."""
import argparse
import base64
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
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

def core_check(data, image, model, expected_ignore_mask):
    need(type(expected_ignore_mask) is int and 0 <= expected_ignore_mask <= 0xffff, 'invalid expected ignore mask')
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
        need(abs(fields[key]) <= 2**53 - 1, 'unsafe core field integer')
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
         and f['OnTrap'] == 2 and f['IgnMask'] == expected_ignore_mask and 0 <= f['FRASize'] <= 8,
         'inconsistent core registers')
    need(len(data) == offset + text_bytes + 2 * (f['HL'] + f['ML'] + 1 - f['SL'] + 8), 'core length')
    return {'headerBytes': offset, **fields}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive', type=Path, required=True)
    p.add_argument('--artifact-metadata', type=Path, required=True)
    p.add_argument('--artifact-id', type=int, required=True)
    p.add_argument('--source-inventory', type=Path, default=Path(__file__).with_name('em64-ciu-wasm-source-inventory.json.gz'))
    p.add_argument('--checkout-commit-metadata', type=Path, required=True)
    p.add_argument('--native-report-dir', type=Path, required=True)
    p.add_argument('--local-report', type=Path)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--retained-bundle', type=Path, required=True)
    p.add_argument('--delete-archive-after-retention', action='store_true')
    a = p.parse_args()
    metadata = json.loads(a.artifact_metadata.read_text())
    records = metadata.get('structuredContent', metadata)['artifacts']
    matches = [r for r in records if r['id'] == a.artifact_id]
    need(len(matches) == 1, 'artifact metadata identity')
    artifact = matches[0]
    reviewed = json.loads(gzip.decompress(a.source_inventory.read_bytes()))
    need(len(reviewed['files']) == reviewed['fileCount']
         and sha(json.dumps(reviewed['files'],sort_keys=True,separators=(',',':')).encode()) == reviewed['sha256'],
         'reviewed source inventory integrity')
    reviewed_files = {item['path']: item for item in reviewed['files']}
    need(len(reviewed_files) == len(reviewed['files']), 'duplicate reviewed source files')
    need(artifact['workflow_run']['id'] == 49161755702
         and artifact['workflow_run']['head_sha'] == reviewed['revision'], 'artifact source run binding')
    checkout = json.loads(a.checkout_commit_metadata.read_text())['expectedCheckoutCommit']
    need(checkout['sha'] == 'fb7a5f94f86976a68714fc38e190a2bc10a9cb09'
         and reviewed['revision'] == '4160067e1ef91a4ac9ec4321be9442f726d28228'
         and reviewed['tree'] == '77f1ebda503fad758524517b3ae6d1dc62be57f1'
         and reviewed['sha256'] == 'e21405b83d33178eceef1c3cc86c956a13f72648b9a98652d574dbeb3b688d8e', 'corrected source binding')
    digest = hashlib.sha256()
    with a.archive.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    need(a.archive.stat().st_size == artifact['size_in_bytes'], 'original archive size')
    need(artifact['digest'] == 'sha256:' + digest.hexdigest(), 'original archive digest')
    need(not artifact.get('expired'), 'expired artifact')
    audited, retained, reference_reports = {}, {}, {}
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
            retained[name] = json.loads(read(name))
            return retained[name]
        native_name = find('em64-ciu-native/qualification.json')
        native_dir = str(PurePosixPath(native_name).parent)
        native = obj(native_name)
        need(native['status'] == 'passed' and native['sourceCheckout'] == native['sourceAtEnd'], 'native gate/source')
        need(all(c['pass'] for c in native['checks']), 'native case failure')
        need(len(native['fixtures']) == 693 and len(native['runtimeCases']) == 681, 'native CIU case count')
        fixtures = {f['name']: f for f in native['fixtures']}
        need(len(fixtures) == 693, 'duplicate native fixture')
        native_checks = {c['name']:c for c in native['checks']}
        need(len(native_checks) == len(native['checks']) == 693 and set(native_checks) == set(fixtures), 'incomplete native check coverage')
        local = None
        if a.local_report:
            local = json.loads(a.local_report.read_text())
            need(local['status'] == 'passed', 'local reference did not pass')
            need(local['runtimeCases'] == native['runtimeCases'] and local['oracles'] == native['oracles'],
                 'local/hosted expectations differ')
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
        need(len(expected) == 681, 'duplicate replay name')
        need(Counter(f['model'] for f in expected.values()) == {'em22':233,'em24':233,'em44':215}, 'replay model coverage')
        fra_checks = [c for name,c in native_checks.items() if name not in expected]
        need(len(fra_checks) == 12 and all(type(c['expectedFraWarning']) is bool
             and c['status'] == 0 and not c['stdoutHex'] and not c['stderr'] for c in fra_checks),
             'missing or malformed native-only FRA checks')
        for name,c in native_checks.items():
            if name in expected:
                e = expected[name]
                need(c['status'] == e['expectStatus'] and c['stdoutHex'] == e['expectStdoutHex']
                     and (not c['stderr']) == e['expectStderrEmpty'], 'native observed outcome differs from expectation')
                if 'expectStderrIncludes' in e:
                    need(e['expectStderrIncludes'] in c['stderr'], 'native diagnostic differs')
            else:
                need(('Returned function result may be garbled' in c['messages']) == c['expectedFraWarning'], 'native FRA diagnostic')
        for profile in ('long32','long64'):
            base = a.native_report_dir / profile / 'em64-ciu'
            report_path = base / 'qualification.json'
            shared = json.loads(report_path.read_bytes())
            reference_reports[profile] = {'path':str(report_path),'bytes':report_path.stat().st_size,
                                          'sha256':sha(report_path.read_bytes())}
            need(shared['status'] == 'passed' and shared['runtimeCases'] == native['runtimeCases'], 'shared native expectations differ')
            need(shared['sourceAtEnd'] == shared['sourceCheckout'] == native['sourceCheckout'],
                 'shared native source differs or changed during execution')
            shared_fixtures = {f['name']:f for f in shared['fixtures']}
            need(len(shared_fixtures) == len(shared['fixtures']) and set(shared_fixtures) == set(fixtures),
                 'shared native fixture set differs or has duplicates')
            shared_checks = {c['name']:c for c in shared['checks'] if not c['name'].endswith('-baseline')}
            need(set(shared_checks) == set(native_checks), 'shared native check set differs')
            need(all(all(c[k] == shared_checks[name][k] for k in ('pass','status','stdoutHex','expectedFraWarning'))
                     for name,c in native_checks.items()), 'native outcomes differ across build hosts')
            for name,f in fixtures.items():
                sf = shared_fixtures[name]
                for kind in ('source','compact','image'):
                    need(f[kind+'Sha256'] == sf[kind+'Sha256']
                         == sha((base/sf[kind]).read_bytes()), 'shared native fixture bytes differ')
        # The artifact also retains a separate MIPS-only package. Bind the
        # manifest to the same build root as this CIU native report.
        manifest_name = str(PurePosixPath(native_dir).parent / 'package/manifest.json')
        need(manifest_name in names, 'missing parent package manifest')
        package_dir = str(PurePosixPath(manifest_name).parent)
        manifest_data = read(manifest_name)
        manifest = json.loads(manifest_data)
        retained[manifest_name] = manifest
        build_receipt = obj(str(PurePosixPath(native_dir).parent / 'build-receipt.json'))
        need(build_receipt['manifestSha256'] == sha(manifest_data)
             and build_receipt['source'] == manifest['source'], 'build receipt/package binding')
        need(manifest['toolchain']['emscriptenVersion'] == '4.0.23', 'unpinned Emscripten version')
        ns, ms = native['sourceCheckout'], manifest['source']
        need(checkout['sha'] == ms['revision'] and checkout['commit']['tree']['sha'] == reviewed['tree'], 'actual checkout differs from reviewed tree')
        need(ms['sourceTreeSha256'] == reviewed['sha256']
             and ms['sourceFileCount'] == reviewed['fileCount']
             and manifest['sourceExcludedPaths'] == reviewed['excludedPaths'], 'hosted source differs from independently reconstructed Git inventory')
        need(not ms['dirty'] and not ms['changedPaths'], 'dirty package source')
        need(all(ns[k] == ms[k] for k in ('repository','revision','dirty','changedPaths'))
             and ns['sha256'] == ms['sourceTreeSha256'] and ns['excludedPaths'] == manifest['sourceExcludedPaths'], 'native/package source mismatch')
        files = {f['path']: f for f in manifest['files']}
        need(len(files) == len(manifest['files']), 'duplicate package file')
        stage = manifest['stages']['/ack/lib/ack/em_int']
        assets = ('em.mjs','em-runtime.mjs','em-worker.mjs','cpm-runtime.mjs',stage['module'],stage['wasm'])
        need(set(assets).issubset(files), 'missing runner assets')
        for asset in files:
            data = read(package_dir + '/' + asset)
            need(len(data) == files[asset]['bytes'] and sha(data) == files[asset]['sha256'], 'package runner asset hash')
        package = {'manifestSha256':sha(manifest_data),'source':ms,
                   'runner':{'moduleSha256':files[stage['module']]['sha256'],'wasmSha256':files[stage['wasm']]['sha256']}}
        extracted_dir = str(PurePosixPath(native_dir).parent / 'extracted')
        expected_inputs = {native_name:audited[native_name]['sha256'],
                           extracted_dir + '/manifest.json':sha(manifest_data)}
        expected_inputs.update({extracted_dir + '/' + name:files[name]['sha256'] for name in assets})
        expected_inputs.update({native_dir + '/' + item['image']:item['imageSha256'] for item in expected.values()})
        harness_sources = {name:reviewed_files[name]['sha256']
                           for name in ('tests/wasm/em64-values.mjs','scripts/test-wasm-em64.py')}
        expected_inputs.update(harness_sources)
        summaries = {}
        for browser in ('chromium','firefox','webkit'):
            prefix = 'em64-ciu-hosts/' + browser + '/'
            host = obj(find(prefix + 'qualification.json'))
            payload = obj(find(prefix + 'runner-cases.json'))
            need(host['status'] == 'passed' and host['package'] == package and payload['package'] == package, 'host/package identity')
            need(len(host['inputs']) == len(expected_inputs), 'host input ledger count')
            matched_inputs = set()
            for path, input_digest in host['inputs'].items():
                matches = [suffix for suffix in expected_inputs if path.endswith('/' + suffix)]
                need(len(matches) == 1 and matches[0] not in matched_inputs
                     and input_digest == expected_inputs[matches[0]], 'host input ledger differs from original package/image/reviewed harness bytes')
                matched_inputs.add(matches[0])
            need(matched_inputs == set(expected_inputs), 'missing host input ledger entries')
            cases = {c['name']:c for c in payload['cases']}
            need(len(cases) == len(payload['cases']) == 681 and set(cases) == set(expected), 'payload case names')
            for name,c in cases.items():
                e = expected[name]
                need(all(c[k] == e[k] for k in ('model','expectStatus','expectStdoutHex','expectStderrEmpty')), 'payload expectation changed')
                need(c.get('expectStderrIncludes') == e.get('expectStderrIncludes'), 'payload diagnostic changed')
                need(c['expectCoreDump'] is expected_core(e), 'payload core requirement changed')
                need(type(e.get('expectIgnoreMask')) is int and 0 <= e['expectIgnoreMask'] <= 0xffff
                     and type(c.get('expectIgnoreMask')) is int
                     and c['expectIgnoreMask'] == e['expectIgnoreMask'], 'payload ignore mask requirement changed')
                image = base64.b64decode(c['artifactBase64'], validate=True)
                need(sha(image) == c['artifactSha256'] == e['imageSha256'] == fixtures[name]['imageSha256'], 'payload image hash')
                c['_image'] = image
            want_engines = {'node',browser} if browser == 'chromium' else {browser}
            need(set(host['engines']) == want_engines, 'wrong engine set')
            for engine,result in host['engines'].items():
                need(result['status'] == 'passed' and result['package'] == package, 'engine status/source')
                need(result['engine']['name'] == engine and result['engine'].get('version'), 'engine identity')
                if engine == 'node':
                    need(result['engine']['version'] == '22.16.0', 'Node tool version')
                raw_result = obj(find(prefix + engine + '-raw.json'))
                need(raw_result == result, 'raw engine report differs')
                rows = {r['name']:r for r in result['cases']}
                need(len(rows) == len(result['cases']) == 681 and set(rows) == set(cases), 'engine case names')
                core_count, mask_counts = 0, Counter()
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
                        header = core_check(bytes.fromhex(files_hex['int.core']), c['_image'], c['model'], c['expectIgnoreMask'])
                        mask_counts[str(header['IgnMask'])] += 1
                        core_count += 1
                controls = {c['name']:c['status'] for c in result['controls']}
                need(core_count == sum(expected_core(c) for c in expected.values() if c['model'] != 'em24'), 'engine core count')
                wanted = {'oracle-rejects-wrong-status-and-bytes','oracle-rejects-missing-corrupt-or-extra-core-and-wrong-trap',
                          'oracle-rejects-wrong-ignore-mask','fresh-state-after-interpreter-refusal','fresh-files-and-repeat-on-one-runner'}
                need(set(controls) == wanted and len(result['controls']) == 5 and set(controls.values()) == {'passed'}, 'engine controls')
                need(result['summary'] == {'executedCases':448,'refusedEm24Cases':233,'controls':5}, 'engine summary')
                if engine != 'node':
                    obs = result['observations']
                    need(not obs['externalRequests'] and not obs['pageErrors'] and result['mainThreadTimerTicks'] > 0
                         and len(obs['workers']) >= 448, 'browser observations')
                    need(len(set(obs['workers'])) == 1
                         and re.fullmatch(r'http://127\.0\.0\.1:[0-9]+/package/em-worker\.mjs',obs['workers'][0]), 'public worker endpoint')
                    need(result['engine']['playwrightVersion'] == '1.62.0', 'browser tool version')
                summaries[engine] = {**result['summary'],'verifiedCoreDumps':core_count,'ignoreMaskCounts':dict(mask_counts),'engine':result['engine']}
        need(set(summaries) == {'node','chromium','firefox','webkit'}, 'missing engine')
    audit = {'status':'passed','scope':'CIU public EM22/44 execution; EM24 explicit API refusal',
             'originalArtifact':artifact,'archiveSha256':digest.hexdigest(),'nativeSource':ns,'package':package,
             'reviewedSource':{k:v for k,v in reviewed.items() if k != 'files'},
             'actualCheckout':{'sha':checkout['sha'],'tree':checkout['commit']['tree']['sha']},
             'sharedNativeReports':reference_reports,
             'packageEntriesVerified':len(files),
             'hostInputEntriesVerifiedPerBrowser':len(expected_inputs),'harnessSourceHashes':harness_sources,
             'nativeChecks':len(native['checks']),'nativeImages':693,'runtimeCases':681,
             'matchesLocalFixtures':bool(local),'engines':summaries,'auditedEntries':audited,
             'limitations':['Full workflow completion is recorded separately from these retained CIU runtime results.']}
    redacted = []
    def sanitize(value, path=''):
        if isinstance(value, dict):
            result = {}
            for key, item in value.items():
                child = path + '/' + key
                if key == 'int.core':
                    core = bytes.fromhex(item)
                    entry = {'path':child,'bytes':len(core),'sha256':sha(core),'payloadRetained':False}
                    redacted.append(entry)
                    result[key] = {k:v for k,v in entry.items() if k != 'path'}
                elif key != '_image':
                    result[key] = sanitize(item, child)
            return result
        if isinstance(value, list):
            return [sanitize(item,path+'/'+str(index)) for index,item in enumerate(value)]
        return value
    safe_reports = sanitize(retained)
    expected_occurrences = 2 * sum(value['verifiedCoreDumps'] for value in summaries.values())
    need(len(redacted) == expected_occurrences, 'unexpected retained core occurrence count')
    bundle_bytes = (json.dumps({'reports':safe_reports,'coreRedactions':redacted},indent=2)+'\n').encode()
    a.retained_bundle.write_bytes(gzip.compress(bundle_bytes,mtime=0))
    audit['retainedReports'] = {'filename':a.retained_bundle.name,'bytes':a.retained_bundle.stat().st_size,
        'sha256':sha(a.retained_bundle.read_bytes()),'uncompressedSha256':sha(bundle_bytes),
        'corePayloadRetained':False,'redactedCoreOccurrences':len(redacted)}
    audit['verifierSha256'] = sha(Path(__file__).read_bytes())
    a.output.write_text(json.dumps(audit,indent=2)+'\n')
    if a.delete_archive_after_retention:
        a.archive.unlink()
    print(json.dumps({k:v for k,v in audit.items() if k not in ('auditedEntries','originalArtifact','package','nativeSource')},indent=2))

if __name__ == '__main__':
    main()
