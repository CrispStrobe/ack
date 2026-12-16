#!/usr/bin/env python3
"""Exercise the shared oracle against real native cores without retaining core bodies."""
import base64
import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path('/tmp/ack-604bb2ca1be0')
WORK = Path(__file__).resolve().parent
INSTALLED = WORK.parent / 'installed'
IMAGES = INSTALLED / 'installed-replay'
INTERPRETER = INSTALLED / 'installed/ack/lib/ack/em_int'
sha = lambda data: hashlib.sha256(data).hexdigest()
b64 = lambda data: base64.b64encode(data).decode('ascii')
original = json.loads((IMAGES / 'qualification.json').read_text())
by_name = {item['name']: item for item in original['runtimeCases']}
selection = [
    ('good-em22', 'em22-ciu-2-to-2-checked-plain', 0),
    ('good-em44', 'em44-ciu-4-to-4-checked-plain', 0),
    ('refused-em24', 'em24-ciu-2-to-2-checked-plain', 0),
    ('masked-fatal', 'em44-invalid-3-to-14-masked-plain', 1024),
    ('zero-fatal', 'em44-invalid-3-to-14-plain', 0),
]
script = ROOT / 'scripts/test-wasm-em64.py'
sys.path.insert(0, str(script.parent))
spec = importlib.util.spec_from_file_location('wasm_em64_mask_probe', script)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
schema = []
for label, value, accepted in [('omitted', None, True), ('zero', 0, True), ('masked', 1024, True),
                              ('maximum', 65535, True), ('negative', -1, False),
                              ('too-large', 65536, False), ('fractional', 1.5, False),
                              ('boolean', True, False), ('boolean-false', False, False),
                              ('null', None, False), ('string', '1024', False),
                              ('array', [], False), ('object', {}, False)]:
    error, result = None, None
    try:
        result = module.expected_ignore_mask({} if label == 'omitted' else {'expectIgnoreMask': value})
    except Exception as caught:
        error = str(caught)
    assert (error is None) is accepted, (label, error)
    schema.append({'name': label, 'expectedAccepted': accepted, 'actualAccepted': error is None,
                   **({'error': error} if error else {'value': result})})

observations, fixtures = [], []
with tempfile.TemporaryDirectory(prefix='mask-oracle-', dir=WORK) as raw_work:
    work = Path(raw_work)
    old_harness = work / 'old-em64-values.mjs'
    old_harness.write_bytes(subprocess.check_output(['git', 'show', '4954b6e9:tests/wasm/em64-values.mjs'], cwd=ROOT))
    old_hash = sha(old_harness.read_bytes())
    for label, name, mask in selection:
        item = by_name[name]
        artifact = (IMAGES / item['image']).read_bytes()
        assert sha(artifact) == item['imageSha256']
        fixture = {key: item[key] for key in ('model', 'expectStatus', 'expectStdoutHex', 'expectStderrEmpty')}
        fixture.update(name=label, artifactBase64=b64(artifact), artifactSha256=sha(artifact),
                       expectIgnoreMask=mask, expectCoreDump=module.expected_core_dump(item))
        if 'expectStderrIncludes' in item:
            fixture['expectStderrIncludes'] = item['expectStderrIncludes']
        safe = {'name': label, 'originalFixture': name, 'imageSha256': sha(artifact), 'expectIgnoreMask': mask}
        if item['model'] != 'em24':
            (work / 'program.out').write_bytes(artifact)
            core_path = work / 'int.core'
            try:
                process = subprocess.run([str(INTERPRETER), '-n1000000', 'program.out'], cwd=work,
                                         capture_output=True, timeout=30)
                assert process.returncode == item['expectStatus']
                assert process.stdout.hex() == item['expectStdoutHex']
                assert (not process.stderr) is item['expectStderrEmpty']
                native = {'status': process.returncode, 'stdoutBase64': b64(process.stdout),
                          'stderrBase64': b64(process.stderr)}
                safe.update(nativeStatus=process.returncode, nativeStdoutHex=process.stdout.hex(),
                            nativeStderr=process.stderr.decode(errors='replace'))
                if fixture['expectCoreDump']:
                    core = core_path.read_bytes()
                    actual_mask = int(re.search(rb'^IgnMask=([0-9]+)$', core[:2048], re.M).group(1))
                    assert actual_mask == mask
                    native['coreBase64'] = b64(core)
                    safe.update(coreBytes=len(core), coreSha256=sha(core), coreIgnoreMask=actual_mask)
                else:
                    assert not core_path.exists()
                fixture['native'] = native
            finally:
                core_path.unlink(missing_ok=True)
        observations.append(safe)
        fixtures.append(fixture)
    process = subprocess.run(['node', str(WORK / 'check-mask-oracle.mjs'),
                              str(ROOT / 'tests/wasm/em64-values.mjs'), str(old_harness)],
                             input=json.dumps({'cases': fixtures}).encode(), capture_output=True, timeout=60)
    assert process.returncode == 0, process.stderr.decode(errors='replace')
    oracle = json.loads(process.stdout)

paths = ['tests/wasm/em64-values.mjs', 'scripts/test-wasm-em64.py',
         'tests/wide-integers/em64-ciu.py', 'tests/wide-integers/README.md']
receipt = {'schemaVersion': 1, 'status': 'passed',
           'capturedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(),
           'scope': 'Focused native-core and JavaScript/Python oracle regression. No browser/Wasm package qualification.',
           'baseRevision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
           'changedFileSha256': {path: sha((ROOT / path).read_bytes()) for path in paths},
           'oldHarnessRevision': '4954b6e9e75c926e0171bda1f62464191952b622', 'oldHarnessSha256': old_hash,
           'installedInterpreter': {'path': str(INTERPRETER), 'sha256': sha(INTERPRETER.read_bytes())},
           'nativeObservations': observations, 'pythonMaskSchema': schema, 'javascriptOracle': oracle,
           'corePayloadRetained': False,
           'verifierSha256': {p.name: sha(p.read_bytes()) for p in (Path(__file__), WORK / 'check-mask-oracle.mjs')}}
(WORK / 'em64-ciu-mask-oracle-regression.json').write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps({'status': 'passed', 'nativePrograms': 4, 'pythonSchemaCases': len(schema),
                  'javascriptObservations': len(oracle['observations']), 'controls': oracle['controls'],
                  'corePayloadRetained': False}, indent=2))
