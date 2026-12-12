#!/usr/bin/env python3
"""Prove that intermediate drift fails even when the executable is unchanged."""
import hashlib
import os
from pathlib import Path
import runpy
import shutil
import subprocess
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
    assert checks['mul.k']['leftSha256'] == hashlib.sha256((source / 'mul.k').read_bytes()).hexdigest()

    partial = Path(tmp) / 'native-1'
    partial.mkdir()
    row = dict(files=names)
    program = ("import pathlib, sys; pathlib.Path('mul.k').write_bytes(b'EM'); "
               "sys.stderr.buffer.write(b'stop'); sys.exit(7)")
    try:
        test['run_native']([sys.executable, '-c', program], partial, os.environ, row)
    except subprocess.CalledProcessError:
        failure = row['nativeFailure']
        assert failure['exitCode'] == 7 and failure['stderrHex'] == b'stop'.hex()
        assert failure['firstMissing'] == 'mul.m'
        assert failure['files'] == {'mul.k': dict(bytes=2, sha256=hashlib.sha256(b'EM').hexdigest())}
    else:
        raise AssertionError('accepted a partial native build')
print('Detected changed, truncated and missing intermediates and retained the partial native build')
