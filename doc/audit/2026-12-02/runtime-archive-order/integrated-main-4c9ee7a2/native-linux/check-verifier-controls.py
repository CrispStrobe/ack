#!/usr/bin/env python3
"""Replay real candidate bytes and demonstrate incomplete-checksum rejection.

Mutated ZIPs are synthetic checker inputs, never GitHub artifact evidence.
Only their actual size/digest fields change so the outer integrity check cannot
hide an absent inner membership/completeness check.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', required=True, type=Path)
parser.add_argument('--artifacts', required=True, type=Path)
parser.add_argument('--output', required=True, type=Path)
args = parser.parse_args()
repo = args.repo.resolve()
here = Path(__file__).resolve().parent
original = here.parent.parent / 'integrated-main-d2da1324/native-linux/verify-linux-package.py'
repaired = here / 'verify-linux-package.py'
identity_path = original.parent / 'candidate-replay-identity.json'
identity = json.loads(identity_path.read_text())
sha = lambda b: hashlib.sha256(b).hexdigest()
archive_path = args.artifacts.resolve() / identity['package']['file']
raw = archive_path.read_bytes()
assert len(raw) == identity['package']['bytes'] and sha(raw) == identity['package']['sha256']
with zipfile.ZipFile(archive_path) as z:
    members = [(i, z.read(i)) for i in z.infolist()]
checksum_name = next(i.filename for i, _ in members if i.filename.endswith('.sha256'))
checksum = next(data for info, data in members if info.filename == checksum_name)
results = []

with tempfile.TemporaryDirectory(prefix='ack-native-verifier-controls-') as tmp:
    tmp = Path(tmp)
    (tmp / identity['receipts']['file']).symlink_to(args.artifacts.resolve() / identity['receipts']['file'])
    for case in ('unchanged', 'empty-checksums', 'omitted-manifest-checksum',
                 'duplicate-checksum', 'unexpected-member', 'wrong-source'):
        altered = json.loads(json.dumps(identity))
        altered['controlFixture'] = case != 'unchanged'
        (tmp / identity['package']['file']).write_bytes(raw)
        if case in ('empty-checksums', 'omitted-manifest-checksum', 'duplicate-checksum', 'unexpected-member'):
            if case == 'empty-checksums':
                replacement = b''
            elif case == 'omitted-manifest-checksum':
                replacement = b''.join(line + b'\n' for line in checksum.splitlines() if not line.endswith(b'.manifest.json'))
            elif case == 'duplicate-checksum':
                replacement = checksum + checksum.splitlines()[0] + b'\n'
            else:
                replacement = checksum
            with zipfile.ZipFile(tmp / identity['package']['file'], 'w', compression=zipfile.ZIP_DEFLATED) as z:
                for info, data in members:
                    z.writestr(info, replacement if info.filename == checksum_name else data)
                if case == 'unexpected-member':
                    z.writestr('unexpected.txt', b'checker control, not a workflow artifact\n')
            mutated = (tmp / identity['package']['file']).read_bytes()
            altered['package'].update(bytes=len(mutated), sha256=sha(mutated))
        if case == 'wrong-source':
            altered['revision'] = '4c9ee7a2d19df66f12568a034bdc3f3c14e91806'
            altered['tree'] = subprocess.check_output(['git', '-C', str(repo), 'rev-parse', altered['revision'] + '^{tree}'], text=True).strip()
        case_identity = tmp / (case + '-identity.json')
        case_identity.write_text(json.dumps(altered))
        row = {'case': case, 'controlFixture': case != 'unchanged', 'packageBytes': altered['package']['bytes'],
               'packageSha256': altered['package']['sha256']}
        for label, script in (('original', original), ('repaired', repaired)):
            run = subprocess.run([sys.executable, '-B', str(script), '--repo', str(repo), '--artifacts', str(tmp),
                                  '--identity', str(case_identity), '--output', str(tmp / case / label)],
                                 capture_output=True, timeout=60)
            row[label] = {'returncode': run.returncode, 'stdoutSha256': sha(run.stdout),
                          'stderrSha256': sha(run.stderr),
                          'diagnostic': '\n'.join(run.stderr.decode(errors='replace').splitlines()[-3:])}
            expected_pass = case == 'unchanged' or (label == 'original' and case not in ('unchanged', 'wrong-source'))
            assert (run.returncode == 0) == expected_pass, (case, label, run.stderr.decode())
        results.append(row)

result = {'status': 'passed', 'scope': 'Checker controls only; no new compiler execution or GitHub artifact.',
          'candidateSource': identity['revision'], 'originalVerifierSha256': sha(original.read_bytes()),
          'repairedVerifierSha256': sha(repaired.read_bytes()), 'groups': len(results),
          'originalFalseAcceptances': 4, 'results': results}
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
