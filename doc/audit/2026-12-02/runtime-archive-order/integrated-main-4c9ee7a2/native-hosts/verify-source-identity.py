#!/usr/bin/env python3
"""Compare every implementation Git leaf at independently selected revisions.

Only PLAN.md, README.md and doc/** are excluded. The immutable workflow head
and actual checkout must be selected independently; a mutable PR API object
does not identify a past workflow checkout.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', required=True, type=Path)
parser.add_argument('--baseline', required=True)
parser.add_argument('--revision', action='append', required=True)
parser.add_argument('--output', required=True, type=Path)
args = parser.parse_args()
revisions = sorted(set([args.baseline, *args.revision]))
if any(re.fullmatch(r'[0-9a-f]{40}', r) is None for r in revisions):
    raise ValueError('full Git commit identities required')

def inventory(revision):
    raw = subprocess.check_output(['git', '-C', str(args.repo), 'ls-tree', '-r', '-z', revision], timeout=30)
    records = {}
    for row in raw.rstrip(b'\0').split(b'\0'):
        metadata, raw_path = row.split(b'\t', 1)
        mode, kind, oid = metadata.decode().split()
        records[raw_path.decode()] = {'mode': mode, 'kind': kind, 'oid': oid}
    implementation = {p: r for p, r in records.items()
                      if p not in ('PLAN.md', 'README.md') and not p.startswith('doc/')}
    tree = subprocess.check_output(['git', '-C', str(args.repo), 'rev-parse', revision + '^{tree}'], text=True, timeout=30).strip()
    return records, implementation, tree

baseline_all, baseline_impl, _ = inventory(args.baseline)
results = []
for revision in revisions:
    all_files, impl, tree = inventory(revision)
    if impl != baseline_impl:
        differences = sorted(p for p in set(impl) | set(baseline_impl) if impl.get(p) != baseline_impl.get(p))
        raise ValueError('implementation differs at ' + revision + ': ' + repr(differences))
    serialized = json.dumps(impl, sort_keys=True, separators=(',', ':')).encode()
    results.append({'revision': revision, 'tree': tree, 'allLeaves': len(all_files),
                    'implementationLeaves': len(impl), 'implementationInventorySha256': hashlib.sha256(serialized).hexdigest(),
                    'documentationDifferences': sorted(p for p in set(all_files) | set(baseline_all)
                                                       if all_files.get(p) != baseline_all.get(p))})
result = {'status': 'passed', 'scope': 'Exact Git leaf-content identity only; no CI result is inferred.',
          'baseline': args.baseline, 'excludedPaths': ['PLAN.md', 'README.md', 'doc/**'], 'revisions': results}
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps({'status': 'passed', 'implementationLeaves': len(baseline_impl),
                  'revisions': [{'revision': r['revision'], 'tree': r['tree']} for r in results]}, indent=2))
