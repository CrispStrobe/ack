#!/usr/bin/env python3
"""Bounded review of retained PR125 evidence; no new execution claims."""
import argparse
import collections
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path, PurePosixPath
import stat
import subprocess
import tarfile
import types
import zipfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', required=True, type=Path)
parser.add_argument('--output', required=True, type=Path)
args = parser.parse_args()
REPO, OUT = args.repo.resolve(), args.output.resolve()
OUT.mkdir(parents=True, exist_ok=False)
REV = '7da0314f44e7902cfb914c183a2befd2158b3475'
HEAD = 'ade9c2ae45738e04c436ed84859db35b8c1f853a'
EVIDENCE = REPO / 'doc/audit/2026-12-03/dos86-matrix'
SAVED = EVIDENCE / 'remote-7da0314f'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def git(*args):
    return subprocess.check_output(['git', '-C', str(REPO), *args], timeout=30)

def implementation(revision):
    result = {}
    for row in git('ls-tree', '-r', '-z', revision).split(b'\0'):
        if not row:
            continue
        meta, raw_path = row.split(b'\t', 1)
        path = raw_path.decode()
        if path not in ('PLAN.md', 'README.md') and not path.startswith('doc/'):
            result[path] = meta.decode()
    return result

def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value

summary = {'status': 'failed', 'qualifiedSource': REV, 'reviewedCandidate': HEAD, 'verifierSha256': sha(Path(__file__).read_bytes()),
           'limits': ['Retained-byte review only; no new compiler/browser/emulator execution.',
                      'Original 200,078,339-byte artifact is not redownloaded or substituted by this subset.',
                      'External emulator/shared-library binaries are not included; their source-bound receipt identities are checked.',
                      'Only the DOS guest bytes receive the full deep execution audit; other matrix rows receive source-derived membership/receipt checks.']}
left, right = implementation(REV), implementation(HEAD)
assert left == right, 'post-qualification implementation changed'
summary['identicalImplementationEntries'] = len(left)

retention = json.loads((SAVED / 'retention.json').read_text())
inventories = {}
for name, record in [('retained', retention['retainedInventory']), ('omitted', retention['omittedInventory'])]:
    raw = gzip.decompress((SAVED / (name + '-files.json.gz')).read_bytes())
    assert len(raw) == record['bytes'] and sha(raw) == record['sha256'], name + ' inventory identity'
    inventories[name] = json.loads(raw)
retained = {row['path']: row for row in inventories['retained']['files']}
assert len(retained) == len(inventories['retained']['files']) == retention['retainedFiles']
omitted = {row['path']: row for row in inventories['omitted']['files']}
assert len(omitted) == len(inventories['omitted']['files']) == retention['omittedFiles']
assert not (set(retained) & set(omitted))
assert len(retained) + len(omitted) == retention['originalFiles']
archive = OUT / 'retained-evidence.tar.xz'
subprocess.run([__import__('sys').executable, str(SAVED / 'assemble-evidence.py'), '--output', str(archive)], check=True, timeout=30)
with archive.open('rb') as f:
    assert hashlib.file_digest(f, 'sha256').hexdigest() == retention['archive']['sha256']
assert archive.stat().st_size == retention['archive']['bytes']

keep = {}
observed = set()
byte_total = 0
with tarfile.open(archive, 'r|xz') as tar:
    for member in tar:
        name = member.name
        assert member.isfile() and name not in observed and name in retained
        assert not name.startswith('/') and '..' not in PurePosixPath(name).parts and '\\' not in name
        data = tar.extractfile(member).read()
        row = retained[name]
        assert len(data) == row['bytes'] and sha(data) == row['sha256'], name
        assert member.mode == 0o644 and member.uid == member.gid == member.mtime == 0
        observed.add(name)
        byte_total += len(data)
        if (name.startswith('wasm/targets/') or '/targets-node/' in name
                or name in ('wasm/package/manifest.json', 'wasm/dos-test-deps/provisioning.json')
                or name.startswith('wasm/dos-controls/') or name.startswith('wasm/occam-dos/')):
            keep[name] = data
        if name == 'wasm/ack-wasm.zip':
            (OUT / 'ack-wasm.zip').write_bytes(data)
assert observed == set(retained)
assert byte_total == retention['retainedUncompressedBytes']
summary['retainedInventory'] = {'files': len(observed), 'bytes': byte_total,
                              'omittedFilesAccounted': len(omitted),
                              'archiveBytes': archive.stat().st_size,
                              'archiveSha256': retention['archive']['sha256']}

audit = load_module('pr125_dos_audit', EVIDENCE / 'remote-audit/verify-dos86-artifact.py')
member_helper = load_module('pr125_membership', SAVED / 'matrix-membership.py')
old_helper = load_module('pr125_old_membership', SAVED / 'original-matrix-membership.py')
expected = audit.expectations(member_helper, REPO, REV)
baseline = audit.expectations(old_helper, REPO, audit.BASELINE)
assert expected['fixtures'] == baseline['fixtures'] and expected['cells'] == baseline['cells']
assert len(expected['cells']) == 592
source_paths = {'scripts/dos_execution.py', 'scripts/test-wasm-targets.py', 'tests/occam/dos-runner.s',
                'tests/occam/dos-test-dependencies.json', 'scripts/fetch-dos-test-deps.py',
                'tests/wasm/target-contract.mjs', 'tests/wasm/target-node.mjs'}
source = {path: git('show', REV + ':' + path) for path in source_paths}
tree = git('rev-parse', REV + '^{tree}').decode().strip()
provisioning = audit.load_json(keep['wasm/dos-test-deps/provisioning.json'])
manifest = audit.load_json(source['tests/occam/dos-test-dependencies.json'])
assert provisioning['manifestSha256'] == sha(source['tests/occam/dos-test-dependencies.json'])
archives = {row['url'].rsplit('/', 1)[-1]: row['SHA256'] for row in manifest['debianPackages']}
archives[manifest['cwsdpmi']['url'].rsplit('/', 1)[-1]] = manifest['cwsdpmi']['sha256']
assert provisioning['archives'] == archives
assert provisioning['headlessDosProbe'] == {'exitCode': 0, 'outputHex': b'DOS-DEPENDENCIES-OK\r\n'.hex()}

class RetainedFiles:
    def getinfo(self, name):
        data = keep[name]
        return types.SimpleNamespace(is_dir=lambda: False, file_size=len(data), external_attr=stat.S_IFREG << 16)
    def read(self, name):
        return keep[name]
    def namelist(self):
        return list(keep)

results = []
native_reference = None
for browser in ('chromium', 'firefox', 'webkit'):
    prefix = 'wasm/targets/' + browser
    report = audit.load_json(keep[prefix + '/qualification.json'])
    assert report['buildManifest'] == audit.load_json(keep['wasm/package/manifest.json'])
    result = audit.audit_dos_report(RetainedFiles(), prefix, report, expected, source, REV, tree, provisioning)
    native = result.pop('nativeBytes')
    assert native_reference is None or native == native_reference
    native_reference = native
    for host, rows in {'native': report['nativeCells'], **{host: row['cells'] for host, row in report['engines'].items()}}.items():
        counts = collections.Counter(row['execution']['status'] for row in rows)
        assert len(rows) == 592 and counts == {'passed': 432, 'not-run': 160}
        assert report['summary'][host]['executionsFailed'] == 0
    result['fullMatrixSummary'] = report['summary']
    results.append(result)
summary['dos86Matrices'] = results
summary['dosExecutionObservations'] = sum(len(rows) for result in results for rows in result['groups'].values())
summary['distinctDOS86Cells'] = len(native_reference)

# The membership helper only reads cases/qualification, so a separate explicitly
# scoped ZIP carries those exact retained bytes, never masquerading as the artifact.
receipts_zip = OUT / 'matrix-receipts-only.zip'
with zipfile.ZipFile(receipts_zip, 'w', compression=zipfile.ZIP_DEFLATED) as z:
    for name, data in keep.items():
        if (name.startswith('wasm/targets/') or '/targets-node/' in name) and name.endswith(('/cases.json', '/qualification.json')):
            z.writestr(name, data)
summary['matrixMembership'] = member_helper.verify_reports(receipts_zip, REV, expected)
summary['status'] = 'passed'
(OUT / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
print(json.dumps({key: value for key, value in summary.items() if key not in ('dos86Matrices', 'matrixMembership')}, indent=2))
