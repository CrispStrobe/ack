#!/usr/bin/env python3
"""Verify and reassemble the complete current-source matrix evidence archive."""
import argparse
import hashlib
import json
from pathlib import Path

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--output', type=Path, required=True)
a = p.parse_args()
root = Path(__file__).resolve().parent
manifest = json.loads((root / 'wasm-matrix-evidence.json').read_text())
digest = hashlib.sha256()
total = 0
with a.output.open('xb') as out:
    for part in manifest['parts']:
        if Path(part['path']).name != part['path']:
            raise ValueError('Noncanonical part path')
        data = (root / part['path']).read_bytes()
        if len(data) != part['bytes'] or hashlib.sha256(data).hexdigest() != part['sha256']:
            raise ValueError('Part identity mismatch: ' + part['path'])
        digest.update(data)
        total += len(data)
        out.write(data)
if total != manifest['bytes'] or digest.hexdigest() != manifest['sha256']:
    raise ValueError('Reassembled archive identity mismatch')
print(json.dumps({'status': 'verified', 'bytes': total, 'sha256': digest.hexdigest()}))
