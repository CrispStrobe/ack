#!/usr/bin/env python3
"""Prove that intermediate drift fails even when the executable is unchanged."""
import hashlib
from pathlib import Path
import runpy
import shutil
import sys
import tempfile


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
test = runpy.run_path(str(Path(sys.path[0]) / 'test-host-repro.py'))
source = Path(sys.argv[1]) / 'cpm-O1/native-1'
names = ['mul.' + s for s in test['stages']('cpm', 1)] + ['program.com']


def comparison(copy):
    row = dict(comparisons=[], firstDifference={})
    errors = test['compare_row'](row, [source, copy], names)
    if len(errors) != 1:
        raise AssertionError(errors)
    return row['firstDifference'][copy.name], {c['name']: c for c in row['comparisons']}


with tempfile.TemporaryDirectory() as tmp:
    changed = Path(tmp) / 'changed'
    shutil.copytree(source, changed)
    original = (changed / 'mul.o').read_bytes()
    modified = bytearray(original)
    modified[17] ^= 1
    (changed / 'mul.o').write_bytes(modified)
    first, checks = comparison(changed)
    obj = checks['mul.o']
    assert first == 'mul.o' and obj['firstDifference']['offset'] == 17
    assert obj['leftSha256'] == hashlib.sha256(original).hexdigest()
    assert obj['rightSha256'] == hashlib.sha256(modified).hexdigest()
    assert checks['program.com']['equal']
    em = changed / 'mul.k'
    em.write_bytes(em.read_bytes()[:-1])
    first, checks = comparison(changed)
    assert first == 'mul.k' and checks['mul.k']['firstDifference']['offset'] == em.stat().st_size
    em.unlink()
    first, checks = comparison(changed)
    assert first == 'mul.k' and checks['mul.k']['error'] == 'comparison artifact missing'
print('Detected a changed object, a truncated EM file and a missing EM file before identical images')
