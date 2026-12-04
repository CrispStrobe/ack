#!/usr/bin/env python3
"""Independent retained-receipt audit of public EM execution; no browser reruns."""
import base64
import tarfile
import zipfile
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
from urllib.parse import urlsplit

SOURCE = '9875446c9900bb010847977123702416010013b7'
ROOT = Path(__file__).resolve().parent
TREE = '9a9517e9b980dd8a467ebccfed7cce0c073d01ee'
FIELDS = ('wsize', 'psize', 'ML', 'HB', 'DB', 'NProc', 'PI', 'PC', 'HP', 'SP',
          'LB', 'AB', 'ES', 'ES_def', 'OnTrap', 'IgnMask', 'TrapPI', 'FRASize',
          'FRA_def', 'HL', 'SL')
CONTROLS = {'oracle-rejects-wrong-status-and-bytes',
            'oracle-rejects-missing-corrupt-or-extra-core-and-wrong-trap',
            'fresh-state-after-interpreter-refusal',
            'fresh-files-and-repeat-on-one-runner'}
FATAL = {'Illegal odd or zero argument', 'Illegal instruction', 'Divide by 0'}


def sha(data): return hashlib.sha256(data).hexdigest()


def need(condition, message):
    if not condition: raise AssertionError(message)


def from_hex(value):
    need(isinstance(value, str) and re.fullmatch(r'(?:[0-9a-f]{2})*', value) is not None,
         'noncanonical byte hex')
    return bytes.fromhex(value)


def core_dump(data, image, model):
    """Interpret the layout directly from util/int/core.c's ordered writes."""
    need(0 < len(data) <= 16 * 1024 * 1024, 'empty or oversized diagnostic core')
    values, position = {}, 0
    for key in FIELDS:
        end = data.find(b'\n', position)
        need(position <= end < 2048, 'unterminated core header')
        line = data[position:end]
        match = re.fullmatch(key.encode() + rb'=(-?(?:0|[1-9][0-9]*))', line)
        need(match is not None, 'wrong core header field/order ' + key)
        number = int(match.group(1))
        need(abs(number) <= 2**53 - 1, 'core register not an exact JS integer')
        values[key], position = number, end + 1
    need(len(image) >= 16, 'missing image header')
    header = struct.unpack('<8H', image[:16])
    word, pointer = header[4:6]
    need(header[0] == 3757 and header[2] == 0 and header[3] == 3
         and (word, pointer) in ((2, 2), (4, 4)) and model == 'em%d%d' % (word, pointer), 'wrong image model')
    need((values['wsize'], values['psize']) == (word, pointer), 'wrong core model')
    start = 16 + 8 * pointer
    need(len(image) >= start, 'short image header')
    fields = [int.from_bytes(image[16+i*pointer:16+(i+1)*pointer], 'little') for i in range(8)]
    text_length, unused_data, procedures, entry, unused_line, static_length = fields[:6]
    need(start + text_length <= len(image), 'truncated image text')
    text = image[start:start+text_length]
    need(values['DB'] == text_length and values['NProc'] == procedures
         and data[position:position+text_length] == text, 'core is not from this image text')
    need(0 <= values['ML'] < 2**(pointer*8)
         and 0 <= values['PI'] < procedures and 0 < values['PC'] <= text_length
         and static_length <= values['HB'] <= values['HP'] <= values['HL']
         and values['HL'] < values['SL'] <= values['SP'] <= values['ML'] + 1
         and values['SP'] <= values['LB'] <= values['AB'] <= values['ML'] + 1
         and values['OnTrap'] == 2 and values['IgnMask'] == 0
         and 0 <= values['FRASize'] <= 8, 'inconsistent core registers')
    stack_length = values['ML'] + 1 - values['SL']
    # LOGGING is enabled. core.c writes text, data, stack, FRA, then FRA/data/stack shadows.
    expected_body = text_length + values['HL'] + stack_length + 8 + 8 + values['HL'] + stack_length
    need(len(data) == position + expected_body, 'truncated or extended core body')
    return {'headerBytes': position, 'bytes': len(data), 'sha256': sha(data),
            'textSha256': sha(text), 'registers': values}


def verify_engine(raw, payload, native_cases, package, engine_name):
    need(raw['status'] == 'passed' and raw['package'] == package and 'error' not in raw, 'wrong engine package/outcome')
    need(raw['engine']['name'] == engine_name and isinstance(raw['engine']['version'], str)
         and raw['engine']['version'], 'wrong or missing engine version')
    cases = {item['name']: item for item in payload['cases']}
    need(len(cases) == len(payload['cases']) == len(raw['cases']), 'duplicate/missing engine fixture')
    need({row['name'] for row in raw['cases']} == set(cases), 'engine fixture set differs')
    cores, executions, refusals = [], 0, 0
    for row in raw['cases']:
        fixture = cases[row['name']]
        native = native_cases[row['name']]
        image = base64.b64decode(fixture['artifactBase64'], validate=True)
        need(row['model'] == fixture['model'] == native['model']
             and row['artifactSha256'] == fixture['artifactSha256'] == sha(image)
             and 'error' not in row, 'engine image identity or error')
        fatal = (native['expectStatus'] == 1 and not native['expectStderrEmpty']
                 and native.get('expectStderrIncludes') in FATAL)
        need(native['expectStderrEmpty'] or fatal, 'unclassified diagnostic expectation')
        need(type(fixture['expectCoreDump']) is bool and fixture['expectCoreDump'] == fatal, 'wrong core fixture contract')
        if fixture['model'] == 'em24':
            need(row['status'] == 'refused-as-required' and row.get('executed') is False
                 and row['code'] == 'UNSUPPORTED_OPTION' and isinstance(row.get('message'), str)
                 and not any(k in row for k in ('exitCode', 'stdoutHex', 'filesHex')), 'EM24 was not an unexecuted refusal')
            refusals += 1
            continue
        executions += 1
        need(row['status'] == 'passed' and row.get('executed') is True
             and type(row['exitCode']) is int and row['exitCode'] == native['expectStatus']
             and from_hex(row['stdoutHex']) == from_hex(native['expectStdoutHex']), 'wrong runtime result')
        need(row['runner'] == package['runner'] and row['manifestSha256'] == package['manifestSha256'], 'wrong runtime provider identity')
        stderr = from_hex(row['stderrHex']).decode()
        from_hex(row['messagesHex'])
        need(not stderr if native['expectStderrEmpty'] else bool(stderr), 'wrong diagnostic presence')
        files = row.get('filesHex')
        need(isinstance(files, dict) and set(files) == ({'int.core'} if fatal else set()), 'unexpected/missing returned file')
        if fatal:
            need('(Fatal error) program.out: trap "' + native['expectStderrIncludes'] + '" not caught' in stderr,
                 'wrong fatal trap')
            core = core_dump(from_hex(files['int.core']), image, fixture['model'])
            cores.append({'name': row['name'], 'model': fixture['model'], **core})
    controls = raw['controls']
    need(len(controls) == 4 and {row['name'] for row in controls} == CONTROLS
         and all(row['status'] == 'passed' and 'error' not in row for row in controls), 'failed/missing runtime controls')
    need(raw['summary'] == {'executedCases': executions, 'refusedEm24Cases': refusals, 'controls': 4}, 'wrong summary denominator')
    result = {'engine': raw['engine'], 'executedFixtureCases': executions, 'unexecutedEm24Refusals': refusals,
              'controlGroups': controls, 'validatedDiagnosticCores': len(cores), 'cores': cores}
    if engine_name != 'node':
        observation = raw['observations']
        need(observation['externalRequests'] == [] and observation['pageErrors'] == [], 'external request/page error')
        need(type(raw['mainThreadTimerTicks']) is int and raw['mainThreadTimerTicks'] > 0, 'missing responsiveness observation')
        workers = observation['workers']
        need(len(workers) == executions + 4, 'expected one worker per fixture and four freshness-control runs')
        origins = set()
        for url in workers:
            parts = urlsplit(url)
            need(parts.scheme == 'http' and parts.hostname == '127.0.0.1'
                 and parts.path == '/package/em-worker.mjs' and not parts.query and not parts.fragment, 'wrong worker URL')
            origins.add(parts.netloc)
        need(len(origins) == 1 and observation['requests'], 'missing or inconsistent local browser observations')
        paths = set()
        for url in observation['requests']:
            parts = urlsplit(url.removeprefix('blob:'))
            need(parts.scheme == 'http' and parts.netloc in origins, 'nonlocal observed request')
            paths.add(parts.path)
        need({'/', '/package/em.mjs', '/harness.mjs', '/cases.json'} <= paths, 'missing public harness requests')
        result['browser'] = {'workers': len(workers), 'requests': len(observation['requests']),
                             'externalRequests': 0, 'pageErrors': 0,
                             'mainThreadTimerTicks': raw['mainThreadTimerTicks'],
                             'observationSha256': sha(json.dumps(observation, sort_keys=True).encode())}
    return result



@lru_cache(maxsize=None)
def git(*args):
    return subprocess.check_output(['git', '-C', str(ROOT), *args])


def inventory_hash():
    entries = []
    with subprocess.Popen(['git','-C',str(ROOT),'cat-file','--batch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as gitcat:
        for line in git('ls-tree','--full-tree','-r','-z',SOURCE).split(b'\0'):
            if not line:
                continue
            meta, name = line.split(b'\t', 1)
            mode, kind, oid = meta.split()
            assert kind == b'blob'
            gitcat.stdin.write(oid + b'\n')
            gitcat.stdin.flush()
            header = gitcat.stdout.readline().split()
            assert header[:2] == [oid, b'blob']
            contents = gitcat.stdout.read(int(header[2]))
            assert gitcat.stdout.read(1) == b'\n'
            record = {'path': name.decode(), 'mode': int(mode,8) & 0o777}
            if mode == b'120000':
                record.update(mode=0o777, type='symlink', target=contents.decode())
            else:
                record.update(type='file', bytes=len(contents), sha256=sha(contents))
            entries.append(record)
        gitcat.stdin.close()
        assert gitcat.wait() == 0
    entries.sort(key=lambda e:e['path'])
    return len(entries), sha(json.dumps(entries,sort_keys=True,separators=(',',':')).encode())


def read_tar(path):
    with tarfile.open(path, 'r:xz') as tar:
        files = {}
        for item in tar:
            if item.isdir():
                continue
            assert item.isfile() and item.name not in files
            files[item.name] = tar.extractfile(item).read()
        return files


def data_models(files, archive, manifest, filesystem):
    declaration = json.loads(archive['data-models.json'])
    live = json.loads(archive['data-model-live.json'])
    targets = ['cpm','em22','em44']
    assert declaration['targets'] == live['targets'] == live['advertisedTargets'] == manifest['capabilities']['targets'] == targets
    assert declaration['status'] == live['status'] == 'passed'
    assert declaration['filesystemSha256'] == sha(files['filesystem.json'])
    assert declaration['manifestSha256'] == live['package']['manifestSha256'] == sha(files['manifest.json'])
    assert live['package']['source'] == manifest['source']
    assert live['harness']['sha256'] == sha(git('show',SOURCE+':'+live['harness']['path']))
    assert set(declaration['descriptors']) == {'/ack/share/ack/descr/' + d for d in [*targets,'fe']}
    for name, row in declaration['descriptors'].items():
        raw = git('show', SOURCE+':'+row['sourcePath'])
        assert len(raw) == row['bytes'] and sha(raw) == row['sha256'] and raw == filesystem[name]
    pairs = set()
    for cell in live['cells']:
        target, opt = cell['target'], cell['optimize']
        pair = (target,opt)
        assert pair not in pairs and cell['status'] == 'passed'
        pairs.add(pair)
        model = manifest['capabilities']['targetDetails'][target]['dataModel']
        assert cell['declaredModel'] == model
        good, bad = cell['positive'], cell['negative']
        for observation in [good,bad]:
            assert observation['status'] == 'passed'
            source = observation['source']['text'].encode()
            assert sha(source) == observation['source']['sha256'] and len(source) == observation['source']['bytes']
            req = observation['request']
            assert (req['target'],req['optimize'],req['language']) == (target,opt,'c')
        lines = good['source']['text'].splitlines()
        for key, ty in model['c'].items():
            if ty is None:
                continue
            spelling = {'longLong':'long long','longDouble':'long double','pointer':'void *'}.get(key,key)
            assert f"typedef char size_{key}[(sizeof({spelling}) == {ty['bytes']}) ? 1 : -1];" in lines
            assert f"typedef char align_{key}[((sizeof(struct layout_{key}) - sizeof({spelling})) == {ty['alignmentBytes']}) ? 1 : -1];" in lines
        deliberate = f"typedef char deliberate_wrong_int_size[(sizeof(int) == {model['c']['int']['bytes']+1}) ? 1 : -1];"
        assert bad['source']['text'].splitlines() == lines[:-1] + [deliberate,lines[-1]]
        linked, refused = good['result'], bad['error']
        assert linked['exitCode'] == 0 and linked['target'] == target and not linked['stderr']
        assert linked['stages'] and all(s['exitCode'] == 0 for s in linked['stages'])
        binary = base64.b64decode(linked['artifact']['base64'],validate=True)
        assert len(binary) == linked['artifact']['bytes'] > 0 and sha(binary) == linked['artifact']['sha256']
        assert refused['code'] == 'COMPILE_FAILED' and refused['exitCode'] != 0
        stage = refused['stages'][-1]
        assert stage['program'].endswith('/em_cemcom.ansi') and stage['exitCode'] != 0
        assert 'array size is negative' in refused['diagnostics']
    assert pairs == {(t,o) for t in targets for o in (0,1)}
    assert live['summary'] == {'cells':6,'expectedCells':6,'linked':6,'checkedFrontendRefusals':6,'failed':0}
    return live['summary']


def main():
    archive = read_tar(ROOT/'qualification.tar.xz')
    native = read_tar(ROOT.parent/'elf64.tar.xz')
    raw = (ROOT/'ack-wasm-em22-em44-cpm.zip').read_bytes()
    build = json.loads(archive['build-receipt.json'])
    assert sha(raw) == build['archive']['sha256'] == '72f88a634c33bb9c7c53f33f3d86642604c89faa4a819e9979c7b12b0421ffbe'
    assert len(raw) == build['archive']['bytes'] == 1987126
    with zipfile.ZipFile(ROOT/'ack-wasm-em22-em44-cpm.zip') as z:
        assert len(z.namelist()) == len(set(z.namelist())) and z.testzip() is None
        files = {name:z.read(name) for name in z.namelist()}
    manifest = json.loads(files['manifest.json'])
    assert build['manifestSha256'] == sha(files['manifest.json'])
    assert set(files) == {row['path'] for row in manifest['files']} | {'manifest.json'}
    for row in manifest['files']:
        item = files[row['path']]
        assert len(item) == row['bytes'] and sha(item) == row['sha256']
    fs = {row['path']:base64.b64decode(row['data'],validate=True) for row in json.loads(files['filesystem.json'])['files']}
    assert len(fs) == manifest['filesystemFileCount'] == len(manifest['filesystemInventory'])
    for member in manifest['filesystemInventory']:
        item = fs[member['path']]
        assert len(item) == member['bytes'] and sha(item) == member['sha256']
    assert git('rev-parse',SOURCE+'^{tree}').decode().strip() == TREE
    count, tree_hash = inventory_hash()
    source = manifest['source']
    assert source == build['source'] and source['sourceTreeSha256'] == tree_hash and source['sourceFileCount'] == count
    assert source['revision'] == SOURCE and source['dirty'] is False and source['changedPaths'] == []
    for field in ['emscriptenVersion','expectedReleaseArchiveId','compilerSourceRevision']:
        assert manifest['toolchain'][field].encode() in git('show',SOURCE+':scripts/build-wasm.py')
    stage = manifest['stages']['/ack/lib/ack/em_int']
    identity = {'manifestSha256':sha(files['manifest.json']),'source':source,
                'runner':{'moduleSha256':sha(files[stage['module']]),'wasmSha256':sha(files[stage['wasm']])}}
    totals = {'executions':0,'refusals':0,'controlGroups':0,'parsedCores':0}
    summaries = {}
    for suite in ['values','unsigned']:
        nr = json.loads(native[suite+'/qualification.json'])
        cases = {c['name']:c for c in nr['runtimeCases']}
        assert nr['sourceCheckout']['revision'] == SOURCE and nr['sourceCheckout']['sha256'] == tree_hash
        summaries[suite] = {}
        for browser in ['chromium','firefox','webkit']:
            directory = browser+'/'+suite+'/'
            read = lambda name:json.loads(archive[directory+name+'.json'])
            q, payload = read('qualification'),read('runner-cases')
            assert q['status'] == 'passed' and payload['package'] == q['package'] == identity
            needed = [*cases]
            assert sorted(needed) == sorted(c['name'] for c in payload['cases'])
            for item in payload['cases']:
                c = cases[item['name']]
                b = base64.b64decode(item['artifactBase64'],validate=True)
                assert sha(b) == item['artifactSha256'] == c['imageSha256'] and b == native[suite+'/'+c['image']]
            for path, hexsum in q['inputs'].items():
                if '/public-w64/extracted/' in path:
                    matched = files[path.split('/public-w64/extracted/')[1]]
                elif '/native-results/' in path:
                    matched = native[path.split('/native-results/')[1]]
                else:
                    sub = path.split('/ack/')[1]
                    assert sub in ('tests/wasm/em64-values.mjs','scripts/test-wasm-em64.py')
                    matched = git('show',SOURCE+':'+sub)
                assert sha(matched) == hexsum
            assert set(q['engines']) == ({browser,'node'} if browser == 'chromium' else {browser})
            for name in q['engines']:
                orig = read(name+'-raw')
                assert orig == q['engines'][name] and q['summary'][name] == orig['summary']
                result = verify_engine(orig,payload,cases,identity,name)
                if name == 'node':
                    proc = read('node-process')
                    assert proc['status'] == 0 and not proc['stderr'] and 'EM64 public runner: passed' in proc['stdout']
                else:
                    assert read(name+'-observations') == orig['observations']
                row = dict(executions=result['executedFixtureCases'],refusals=result['unexecutedEm24Refusals'],
                           controlGroups=len(result['controlGroups']),parsedCores=result['validatedDiagnosticCores'])
                for key,n in row.items():
                    totals[key] += n
                summaries[suite][name] = {'version':orig['engine']['version'],**row}
    assert totals == {'executions':472,'refusals':236,'controlGroups':32,'parsedCores':176}
    report = {'revision':SOURCE,'tree':TREE,'sourceFilesVerified':count,'packageSha256':sha(raw),
              'manifestAssetsVerified':len(manifest['files']),'filesystemPayloadsVerified':len(fs),
              'toolchain':manifest['toolchain'],'publicRunner':summaries,'totals':totals,
              'dataModelCompileChecks':data_models(files,archive,manifest,fs)}
    print(json.dumps(report,indent=2))


if __name__ == '__main__':
    main()
