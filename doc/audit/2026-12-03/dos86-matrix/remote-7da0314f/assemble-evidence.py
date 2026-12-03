#!/usr/bin/env python3
"""Reassemble the exact audited archive from its hash-verified transport parts."""
import argparse
import hashlib
import json
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
root = Path(__file__).resolve().parent
index = json.loads((root / 'archive-parts.json').read_text())
digest, total = hashlib.sha256(), 0
with args.output.open('xb') as output:
    for row in index['parts']:
        path = Path(row['path'])
        if path.name != row['path']:
            raise ValueError('part must be a sibling file')
        data = (root / path).read_bytes()
        if len(data) != row['bytes'] or hashlib.sha256(data).hexdigest() != row['sha256']:
            raise ValueError('part identity mismatch: ' + row['path'])
        output.write(data)
        digest.update(data)
        total += len(data)
if total != index['archive']['bytes'] or digest.hexdigest() != index['archive']['sha256']:
    raise ValueError('reassembled archive identity mismatch')
print(json.dumps({'status': 'passed', 'path': str(args.output),
                  'bytes': total, 'sha256': digest.hexdigest()}))
