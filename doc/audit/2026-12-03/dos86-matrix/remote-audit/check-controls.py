#!/usr/bin/env python3
"""Bounded controls over copied real local DOS86 retained execution evidence."""
import argparse
import importlib.util
import json
from pathlib import Path
import subprocess
import zipfile

HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', type=Path, default=Path.cwd())
parser.add_argument('--output', type=Path)
args = parser.parse_args()
REPO = args.repo.resolve()
spec = importlib.util.spec_from_file_location('dos_audit', HERE / 'verify-dos86-artifact.py')
audit = importlib.util.module_from_spec(spec); spec.loader.exec_module(audit)
revision = '7da0314f44e7902cfb914c183a2befd2158b3475'
out = (args.output or REPO / '.obj/dos86-audit-controls').resolve()
if out.exists():
    parser.error('use a fresh controls output directory')
out.mkdir(parents=True)
helpers = out / 'helpers'; helpers.mkdir(exist_ok=True)
audit.prepare_helpers(REPO, revision, helpers)
expected = audit.expectations(audit.module(helpers / 'matrix-membership.py', 'control_current'), REPO, revision)
baseline = audit.expectations(audit.module(helpers / 'original-matrix-membership.py', 'control_baseline'), REPO, audit.BASELINE)
assert expected['fixtures'] == baseline['fixtures'] and expected['cells'] == baseline['cells']
paths = ('scripts/dos_execution.py', 'scripts/test-wasm-targets.py', 'tests/occam/dos-runner.s',
         'tests/occam/dos-test-dependencies.json', 'scripts/fetch-dos-test-deps.py',
         'tests/wasm/target-contract.mjs', 'tests/wasm/target-node.mjs')
sources = {name: audit.git(REPO, revision, name) for name in paths}
tree = subprocess.check_output(['git', '-C', str(REPO), 'rev-parse', revision + '^{tree}'], text=True).strip()
prefix = 'wasm/targets/firefox'
local = REPO / '.obj/dos86-firefox-7da0314f'
original = {prefix + '/' + p.relative_to(local).as_posix(): p.read_bytes() for p in local.rglob('*') if p.is_file()}
original['wasm/dos-test-deps/provisioning.json'] = (REPO / '.obj/dos-test-deps/provisioning.json').read_bytes()
provisioning = audit.load_json(original['wasm/dos-test-deps/provisioning.json'])
report_path = prefix + '/qualification.json'
results = []
for name in ('positive', 'missing-result', 'modified-result', 'wrong-stdout', 'absent-cell'):
    entries = dict(original)
    report = audit.load_json(entries[report_path])
    cell = report['nativeCells'][0]
    cell_prefix = prefix + '/' + str(Path(cell['artifact']['path']).parent)
    guest_prefix = cell_prefix + '/dos-execution/'
    if name == 'missing-result':
        del entries[guest_prefix + 'RESULT.BIN']
    elif name in ('modified-result', 'wrong-stdout'):
        filename, data = ('RESULT.BIN', b'\x01\x00') if name == 'modified-result' else ('STDOUT.TXT', b'wrong output\r\n')
        entries[guest_prefix + filename] = data
        execution = cell['execution']
        execution['files'][filename] = audit.identity(data)
        if name == 'modified-result':
            execution['dosResultHex'] = data.hex()
        else:
            execution.update(stdoutHex=data.hex(), stdout=data.decode(), normalizedOutput=data.replace(b'\r\n', b'\n').decode())
        encoded = (json.dumps(execution, indent=2) + '\n').encode()
        entries[guest_prefix + 'execution.json'] = encoded
        entries[cell_prefix + '/execution.json'] = encoded
    elif name == 'absent-cell':
        report['nativeCells'].pop(0)
    entries[report_path] = (json.dumps(report, indent=2) + '\n').encode()
    archive = out / (name + '.zip')
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as z:
        for path, data in sorted(entries.items()): z.writestr(path, data)
    rejected = False
    try:
        with zipfile.ZipFile(archive) as z:
            result = audit.audit_dos_report(z, prefix, report, expected, sources, revision, tree, provisioning)
        observed = {host: len(cells) for host, cells in result['groups'].items()}
        error = None
    except Exception as exc:
        rejected = True; observed = {}; error = str(exc)
    passed = rejected == (name != 'positive')
    results.append({'control': name, 'passed': passed, 'rejected': rejected, 'observedGroups': observed,
                    'error': error, 'archive': audit.identity(archive.read_bytes())})
    print(name, 'passed' if passed else 'FAILED', error or observed, flush=True)
summary = {'status': 'passed' if all(row['passed'] for row in results) else 'failed',
           'scope': 'Audit controls over copied real local native/Firefox DOS86 evidence; not the remote full artifact.',
           'source': revision, 'unchangedFullSourceCells': len(expected['cells']),
           'auditScript': audit.identity((HERE / 'verify-dos86-artifact.py').read_bytes()), 'controls': results}
(out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
raise SystemExit(0 if summary['status'] == 'passed' else 1)
