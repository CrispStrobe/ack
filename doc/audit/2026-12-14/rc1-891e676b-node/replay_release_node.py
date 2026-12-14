#!/usr/bin/env python3
"""Verify the original release artifact and replay its public EM stage in Node.

Uses unchanged source-bound ACK runners and fresh installed-native fixtures.
Successful raw reports are replaced by explicitly labelled derivatives that omit
int.core bodies only after independent core verification. Failure evidence is
left untouched. This creates no browser, compiler-frontend or CI-success claim.
"""
import argparse
import base64
import copy
import datetime
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import signal
import stat
import subprocess
import sys
import zipfile

REVISION = '891e676b8a97a133aae49a0d0fa030cb2c0bb7a4'
TREE = '06c3fa36e86f3a44ef155035c48090ca208c4cd8'
INVENTORY = 'f809a1b0eb4ade610bb0e5efb5f06285996cb15edcf853f7e8647391c2e5729e'
ARTIFACT = 16729200006
RUN = 49237808513
SUITES = {'em64-cui': (792, 517, 275), 'em64-ciu': (681, 448, 233),
          'em64-integer-float': (936, 624, 312), 'em-float-convert': (816, 544, 272),
          'em-float-int': (1191, 777, 414)}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def record(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return {'bytes': path.stat().st_size, 'sha256': h.hexdigest()}


def load(path):
    return json.loads(path.read_bytes())


def write(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def verify_package(base, source):
    outer = load(base / 'outer-inventory.json')
    api_bytes = (base / 'original-artifacts-api.json').read_bytes()
    need(sha(api_bytes) == outer['originalMetadataSha256'], 'raw metadata changed')
    api = json.loads(api_bytes)
    records = api.get('structuredContent', api)['artifacts']
    artifacts = [a for a in records if a['id'] == ARTIFACT]
    need(len(artifacts) == 1 and artifacts[0] == outer['artifact'] == load(base / 'artifact.json'), 'artifact metadata binding')
    artifact = artifacts[0]
    need(artifact['name'] == 'brickwright-ack-wasm' and not artifact['expired']
         and artifact['workflow_run']['id'] == RUN
         and artifact['workflow_run']['head_sha'] == REVISION, 'wrong artifact/run/source')
    original = record(base / 'original.zip')
    need(original['bytes'] == artifact['size_in_bytes']
         and 'sha256:' + original['sha256'] == artifact['digest'], 'original ZIP digest/size')
    with zipfile.ZipFile(base / 'original.zip') as archive:
        members = archive.infolist()
        need(len(members) == len(set(a.filename for a in members)) == 11, 'outer inventory count/duplicates')
        need(set(a.filename for a in members) == set(outer['files']), 'outer inventory set')
        for item in members:
            need(re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]*', item.filename)
                 and not item.is_dir() and not stat.S_ISLNK(item.external_attr >> 16), 'unsafe outer entry')
            data = archive.read(item)
            observed = {'bytes': len(data), 'sha256': sha(data)}
            need(observed == outer['files'][item.filename]
                 and observed == record(base / 'artifact' / item.filename), 'outer extracted member changed')
    a = base / 'artifact'
    for checksum, count in (('SHA256SUMS', 5), ('external-em-SHA256SUMS', 4)):
        lines = (a / checksum).read_text().splitlines()
        need(len(lines) == count, 'checksum file member count')
        names = set()
        for line in lines:
            match = re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9_][A-Za-z0-9_.-]*)', line)
            need(match is not None, 'invalid checksum row')
            digest, name = match.groups()
            need(name not in names and record(a / name)['sha256'] == digest, 'checksum mismatch/duplicate')
            names.add(name)
    manifest_bytes = (a / 'manifest.json').read_bytes()
    manifest = json.loads(manifest_bytes)
    expected_source = {'repository': source['repository'], 'revision': source['revision'],
                       'sourceTreeSha256': source['sha256'], 'dirty': source['dirty'],
                       'changedPaths': source['changedPaths'], 'sourceFileCount': len(source['files'])}
    need(manifest['source'] == expected_source and manifest['sourceExcludedPaths'] == source['excludedPaths'], 'package source differs')
    receipt = load(a / 'build-receipt.json')
    archive_identity = record(a / 'ack-wasm.zip')
    need(receipt['source'] == expected_source
         and receipt['manifestSha256'] == sha(manifest_bytes)
         and all(receipt['archive'][k] == v for k, v in archive_identity.items()), 'build receipt/package binding')
    files = {f['path']: f for f in manifest['files']}
    need(len(files) == len(manifest['files']) == 165, 'package manifest count/duplicates')
    package = base / 'package'
    package.mkdir(exist_ok=True)
    inventory = []
    with zipfile.ZipFile(a / 'ack-wasm.zip') as archive:
        members = archive.infolist()
        need(len(members) == len(set(x.filename for x in members)) == 166, 'package ZIP count/duplicates')
        need(set(x.filename for x in members) == set(files) | {'manifest.json'}, 'package ZIP manifest inventory')
        for item in members:
            name = item.filename
            mode = item.external_attr >> 16
            need(re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]*', name)
                 and stat.S_ISREG(mode) and stat.S_IMODE(mode) == 0o644, 'package entry type/mode')
            data = archive.read(item)
            observed = {'bytes': len(data), 'sha256': sha(data)}
            expected = {'bytes': len(manifest_bytes), 'sha256': sha(manifest_bytes)} if name == 'manifest.json' else {k: files[name][k] for k in ('bytes', 'sha256')}
            need(observed == expected, 'package entry content differs: ' + name)
            path = package / name
            if path.exists():
                need(not path.is_symlink() and record(path) == observed, 'existing package content differs')
            else:
                path.write_bytes(data)
                path.chmod(0o644)
            need(stat.S_ISREG(path.lstat().st_mode) and stat.S_IMODE(path.stat().st_mode) == 0o644, 'installed package mode')
            inventory.append({'path': name, 'mode': '0644', **observed})
    need({p.name for p in package.iterdir()} == set(files) | {'manifest.json'}, 'unexpected installed package entry')
    return {'artifact': artifact, 'originalZip': original,
            'rawArtifactMetadata': record(base / 'original-artifacts-api.json'),
            'packageArchive': archive_identity, 'manifest': record(a / 'manifest.json'),
            'buildReceipt': record(a / 'build-receipt.json'), 'source': expected_source,
            'files': sorted(inventory, key=lambda x: x['path'])}


def command(argv, cwd, base, label):
    logs = base / 'commands'
    logs.mkdir(exist_ok=True)
    out, err, receipt = [logs / (label + ext) for ext in ('.stdout.bin', '.stderr.bin', '.json')]
    need(not any(p.exists() for p in (out, err, receipt)), 'command already recorded')
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', LC_ALL='C')
    result = {'command': [str(a) for a in argv], 'cwd': str(cwd),
              'environmentOverrides': {'PYTHONDONTWRITEBYTECODE': '1', 'LC_ALL': 'C'},
              'startedAt': now(), 'status': 'running', 'timeoutSeconds': 1830}
    write(receipt, result)
    try:
        with out.open('wb') as stdout, err.open('wb') as stderr:
            p = subprocess.Popen(result['command'], cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                 stdout=stdout, stderr=stderr, start_new_session=True)
            try:
                p.wait(timeout=1830)
                result['timedOut'] = False
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
                p.wait()
                result['timedOut'] = True
            result.update(returncode=p.returncode, status='completed')
    except Exception as error:
        result.update(status='failed-to-execute', error=str(error))
        raise
    finally:
        result.update(completedAt=now(), stdout={'path': out.relative_to(base).as_posix(), **record(out)},
                      stderr={'path': err.relative_to(base).as_posix(), **record(err)})
        write(receipt, result)
    return result


def retain_suite(repo, directory, native_report, package, runner):
    report_path, raw_path = directory / 'qualification.json', directory / 'node-raw.json'
    report, raw, payload = load(report_path), load(raw_path), load(directory / 'runner-cases.json')
    need(report['status'] == 'passed' and set(report['engines']) == {'node'}
         and report['engines']['node'] == raw, 'report/raw Node scope binding')
    args = argparse.Namespace(native_report=native_report, package=package)
    expected_payload, inputs = runner['read_inputs'](args)
    need(payload == expected_payload and report['inputs'] == {str(p): h for p,h in inputs.items()}, 'fresh fixture/code binding')
    need(report['package'] == payload['package'], 'report package binding')
    runner['verify_result'](raw, payload)
    counts = SUITES[directory.name]
    need(len(raw['cases']) == counts[0] and raw['summary'] == {'executedCases': counts[1], 'refusedEm24Cases': counts[2], 'controls': 5}
         and report['summary'] == {'node': raw['summary']}, 'suite count mismatch')
    independent_path = repo / 'doc/audit/2026-12-13/verify-em64-ciu-corrected-public.py'
    independent = runpy.run_path(str(independent_path))
    contracts = {c['name']: c for c in payload['cases']}
    retained_raw = copy.deepcopy(raw)
    cores = []
    for row in retained_raw['cases']:
        if not row.get('executed') or not row.get('filesHex'):
            continue
        fixture = contracts[row['name']]
        need(set(row['filesHex']) == {'int.core'} and fixture['expectCoreDump'], 'unexpected core')
        core = bytes.fromhex(row['filesHex']['int.core'])
        image = base64.b64decode(fixture['artifactBase64'], validate=True)
        fields = independent['core_check'](core, image, fixture['model'], fixture['expectIgnoreMask'])
        if 'expectFraDefined' in fixture:
            need(fields['FRA_def'] == int(fixture['expectFraDefined']), 'FRA defined contract')
        if 'expectFraSize' in fixture:
            need(fields['FRASize'] == fixture['expectFraSize'], 'FRA size contract')
        if 'expectStackBytes' in fixture:
            need(fields['LB'] - fields['SP'] == fixture['expectStackBytes'], 'stack extent contract')
        core_record = {'path': 'int.core', 'bytes': len(core), 'sha256': sha(core), 'registers': fields,
                       'bodyRetained': False, 'verification': 'independent core_check plus fixture FRA/stack expectations'}
        cores.append({'case': row['name'], 'model': row['model'], 'artifactSha256': row['artifactSha256'], **core_record})
        del row['filesHex']
        row['returnedFileNames'] = ['int.core']
        row['omittedFiles'] = [core_record]
    original_files = {p.name: record(p) for p in (report_path, raw_path)}
    retention = {'format': 'derived report; returned int.core bodies omitted after validation',
                 'originalFiles': original_files, 'coreCaseCount': len(cores),
                 'removedCoreBodyOccurrences': len(cores) * 2,
                 'independentCoreVerifier': {'path': str(independent_path), **record(independent_path)},
                 'limit': 'Original core bodies are absent; retained hashes/registers cannot repeat body verification.'}
    retained_report = copy.deepcopy(report)
    retained_report['engines']['node'] = retained_raw
    retained_report['retention'] = retention
    retained_raw['retention'] = retention
    write(directory / 'node-retained.json', retained_raw)
    write(directory / 'qualification-retained.json', retained_report)
    write(directory / 'core-ledger.json', {'cases': cores, 'retention': retention})
    receipt = {'status': 'passed', 'completedAt': now(), 'originalFiles': original_files,
               'derivatives': {name: record(directory / name) for name in ('node-retained.json', 'qualification-retained.json', 'core-ledger.json')},
               'coreCaseCount': len(cores), 'removedCoreBodyOccurrences': len(cores) * 2,
               'operation': 'Verified raw reports, wrote explicit derivatives, deleted original raw reports; no raw core bodies retained.'}
    write(directory / 'retention-receipt.json', receipt)
    # Only successful and independently checked reports are removed. A failure
    # before this point keeps the original runner output intact for diagnosis.
    raw_path.unlink()
    report_path.unlink()
    return {'status': 'passed', 'engine': raw['engine'], **raw['summary'],
            'verifiedCoreCases': len(cores), 'nativeReport': {'path': str(native_report), **record(native_report)},
            'runnerCases': record(directory / 'runner-cases.json'),
            'retainedQualification': record(directory / 'qualification-retained.json'),
            'retentionReceipt': record(directory / 'retention-receipt.json')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--base', type=Path, required=True)
    parser.add_argument('--native', type=Path, required=True)
    parser.add_argument('--node', type=Path, required=True)
    parser.add_argument('--native-helper', type=Path, required=True)
    args = parser.parse_args()
    repo, base, native, node = [p.resolve() for p in (args.repo, args.base, args.native, args.node)]
    need(not (base / 'replay.json').exists(), 'replay already exists')
    result = {'schemaVersion': 1, 'status': 'running', 'startedAt': now(), 'suites': {},
              'scope': 'Fresh Node-only public EM22/EM44 worker execution from the exact release Wasm archive against fresh installed-Linux SDK images. EM24 is explicitly refused. No browser, frontend or overall CI-success qualification is inferred.'}
    write(base / 'replay.json', result)
    helper = runpy.run_path(str(args.native_helper))
    sys.path.insert(0, str(repo / 'scripts'))
    runner = runpy.run_path(str(repo / 'scripts/test-wasm-em64.py'))
    try:
        source = helper['source_record'](repo, REVISION, TREE)
        need(source['sha256'] == INVENTORY and len(source['files']) == 11117, 'source inventory identity')
        (base / 'source-inventory.json.gz').write_bytes(gzip.compress((json.dumps(source, indent=2) + '\n').encode(), mtime=0))
        result['source'] = {'revision': REVISION, 'tree': TREE, 'sha256': INVENTORY, 'fileCount': len(source['files']), 'inventory': record(base / 'source-inventory.json.gz')}
        package = verify_package(base, source)
        write(base / 'package-verification.json', package)
        result['packageVerification'] = record(base / 'package-verification.json')
        result['code'] = {str(p): record(p) for p in (Path(__file__).resolve(), args.native_helper.resolve(), repo / 'scripts/test-wasm-em64.py', repo / 'tests/wasm/em64-values.mjs', repo / 'scripts/brickwright_provenance.py', repo / 'doc/audit/2026-12-13/verify-em64-ciu-corrected-public.py')}
        result['node'] = {'path': str(node), 'version': subprocess.check_output([str(node), '--version'], text=True).strip(), **record(node)}
        result['python'] = {'path': sys.executable, 'version': sys.version, **record(Path(sys.executable).resolve())}
        write(base / 'replay.json', result)
        for name in SUITES:
            directory = base / 'replays' / name
            need(not directory.exists(), 'suite output already exists')
            directory.parent.mkdir(exist_ok=True)
            native_report = native / name / 'qualification.json'
            argv = [sys.executable, '-B', str(repo / 'scripts/test-wasm-em64.py'), '--package', str(base / 'package'), '--native-report', str(native_report), '--output', str(directory), '--node', str(node), '--timeout', '1800']
            print(now(), 'starting', name, flush=True)
            command_result = command(argv, repo, base, name)
            need(command_result['returncode'] == 0 and not command_result['timedOut'], 'runner failed: ' + name)
            result['suites'][name] = retain_suite(repo, directory, native_report, base / 'package', runner)
            result['suites'][name]['commandReceipt'] = record(base / 'commands' / (name + '.json'))
            write(base / 'replay.json', result)
            print(now(), 'passed', name, json.dumps(result['suites'][name], sort_keys=True), flush=True)
        need(helper['source_record'](repo, REVISION, TREE) == source, 'source changed during replay')
        need(verify_package(base, source) == package, 'package changed during replay')
        need(record(node) == {k: result['node'][k] for k in ('bytes', 'sha256')}, 'Node bytes changed during replay')
        need(all(record(Path(p)) == ident for p, ident in result['code'].items()), 'qualification code changed during replay')
        result['summary'] = {key: sum(s[key] for s in result['suites'].values()) for key in ('executedCases', 'refusedEm24Cases', 'controls', 'verifiedCoreCases')}
        result['status'] = 'passed'
    except Exception as error:
        result.update(status='failed', error={'type': type(error).__name__, 'message': str(error)})
        raise
    finally:
        result['completedAt'] = now()
        write(base / 'replay.json', result)
    print(json.dumps({'status': result['status'], 'summary': result['summary']}, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
