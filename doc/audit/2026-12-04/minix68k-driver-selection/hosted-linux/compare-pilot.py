#!/usr/bin/env python3
"""Compare a fresh native pilot with the hosted capture and trace four full links."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def compare_files(original, replay):
    counts = {
        'result.json': 33, 'execution.stderr': 33, 'execution.stdout': 33,
        'main.o': 11, 'program.out': 44, 'optimization.e': 4,
        'optimization.stdout': 4, 'optimization.stderr': 4,
    }
    files = []
    for filename, count in counts.items():
        paths = sorted(path.relative_to(original) for path in original.glob('*/' + filename))
        copies = sorted(path.relative_to(replay) for path in replay.glob('*/' + filename))
        require(paths == copies and len(paths) == count, 'changed file membership for ' + filename)
        for path in paths:
            data = (original / path).read_bytes()
            require(data == (replay / path).read_bytes(), 'different bytes for ' + str(path))
            files.append([path.as_posix(), len(data), sha256(data)])
    encoded = json.dumps(sorted(files), separators=(',', ':')).encode()
    return {'countsByFilename': counts, 'fileCount': len(files), 'inventorySha256': sha256(encoded)}


def trace_link(sdk, original, case, flag, directory):
    directory.mkdir()
    cell = original / case
    shutil.copyfile(cell / 'main.c', directory / 'main.c')
    args = ['-v', '-mminix68k', flag, '-o', 'program.out', 'main.c']
    proc = subprocess.run([str(sdk / 'bin/ack'), *args], cwd=directory, timeout=30,
                          env={**os.environ, 'ACKDIR': str(sdk)}, capture_output=True, check=True)
    lines = proc.stdout.decode().splitlines()
    require(lines == ['cpp main.c', 'cem main.i', 'opt main.k', 'be main.m',
                      'as main.s', 'led main.o', 'cv main.out'] and not proc.stderr,
            'unexpected linked driver trace for ' + case)
    linked = (directory / 'program.out').read_bytes()
    require(linked == (cell / 'program.out').read_bytes(), 'different full link for ' + case)
    readable = (cell / 'optimization.e').read_bytes()
    guest = original / (case + '-run')
    result = json.loads((guest / 'result.json').read_bytes())
    return {
        'case': case, 'linkArgs': args, 'linkTrace': lines,
        'linkedBytes': len(linked), 'linkedSha256': sha256(linked),
        'readableTrace': (cell / 'optimization.stdout').read_text().splitlines(),
        'readableBytes': len(readable), 'readableSha256': sha256(readable),
        'guestExit': result['guestExit'], 'instructions': result['instructions'],
        'stdout': (guest / 'execution.stdout').read_text(), 'stderr': (guest / 'execution.stderr').read_text(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('hosted', type=Path, help='extracted original workflow artifact')
    parser.add_argument('fresh', type=Path, help='fresh output of test-minix68k-pilot.py')
    parser.add_argument('sdk', type=Path, help='relocated hosted staging directory')
    args = parser.parse_args()
    original = args.hosted / 'pilot'
    for directory in (original, args.fresh):
        report = json.loads((directory / 'qualification.json').read_bytes())
        require(report['status'] == 'passed' and report['errors'] == [] and report['summary'] == {
            'nativeCells': 4, 'checkedExecutions': 4, 'independentControls': 29,
        }, 'pilot qualification failed: ' + str(directory))
    result = {'comparedFiles': compare_files(original, args.fresh), 'cells': []}
    with tempfile.TemporaryDirectory() as temp:
        for fixture in ('hello', 'integers'):
            for flag in ('-O0', '-O1'):
                case = fixture + flag
                result['cells'].append(trace_link(args.sdk.resolve(), original, case, flag, Path(temp) / case))
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
