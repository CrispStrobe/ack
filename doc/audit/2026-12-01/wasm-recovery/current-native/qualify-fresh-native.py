#!/usr/bin/env python3
"""Run unchanged repository i51 gates after an explicitly ready native build."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory(root):
    return {str(p.relative_to(root)): sha(p)
            for p in sorted(root.rglob('*')) if p.is_file()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--runner', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root, staging, runner, output = (p.resolve() for p in
        (args.source, args.staging, args.runner, args.output))
    output.mkdir(parents=True, exist_ok=True)

    def git(*words):
        return subprocess.check_output(['git', *words], cwd=root, text=True).strip()

    head, tree, status = git('rev-parse', 'HEAD'), git('rev-parse', 'HEAD^{tree}'), git('status', '--porcelain')
    if head != args.revision or status:
        raise SystemExit('Refusing to qualify a different or dirty source tree: ' + head + '\n' + status)
    before = inventory(staging)
    source_before = {p: sha(root / p) for p in git('ls-files').splitlines() if (root / p).is_file()}
    report = {
        'schemaVersion': 1, 'sourceRevision': head, 'sourceTree': tree, 'sourceStatus': status,
        'scope': 'Fresh native i51 CPU/runtime qualification; compiler and runner identities retained.',
        'sourceFileSha256': source_before, 'stagingSha256': before,
        'runnerSha256': sha(runner), 'orchestrationSha256': sha(Path(__file__)),
        'startedAtUnix': time.time(), 'cases': [], 'passed': False,
    }

    def save():
        (output / 'index.json').write_text(json.dumps(report, indent=2) + '\n')

    save()
    jobs = [
        ('interrupt-stack', 'scripts/test-i51-interrupt-stack.py', 40),
        ('pascal-writes', 'scripts/test-pascal-writes.py', 18),
        ('smallboard-runtime', 'scripts/test-smallboard-runtime.py', 104),
    ]
    for name, harness, count in jobs:
        destination = output / name
        command = [sys.executable, harness, '--staging', str(staging),
                   '--emu8051-run', str(runner), '--output', str(destination)]
        print('Running', name, flush=True)
        result = subprocess.run(command, cwd=root, capture_output=True, timeout=600)
        (output / (name + '.stdout.log')).write_bytes(result.stdout)
        (output / (name + '.stderr.log')).write_bytes(result.stderr)
        receipt = destination / 'qualification.json'
        detail = json.loads(receipt.read_text()) if receipt.is_file() else {}
        rows = detail.get('cases', [])
        row = {'name': name, 'command': command, 'harnessSha256': sha(root / harness),
               'exitCode': result.returncode, 'expectedCells': count, 'actualCells': len(rows),
               'sourceRevision': detail.get('sourceRevision'),
               'receipt': str(receipt.relative_to(output)),
               'receiptSha256': sha(receipt) if receipt.is_file() else None,
               'passed': result.returncode == 0 and result.stderr == b''
                         and detail.get('passed') is True and len(rows) == count
                         and all(item.get('passed') is True for item in rows)
                         and detail.get('sourceRevision') == head}
        report['cases'].append(row)
        print(name, row['passed'], len(rows), flush=True)
        save()

    for target, part in [('stc12', 0), ('stc15', 1), ('stc89', 2), ('stc15w', 3), ('mcs51', 2)]:
        name, harness = 'examples-' + target, 'scripts/i51-examples.py'
        command = [sys.executable, harness, '--staging', str(staging),
                   '--emu8051-run', str(runner), '--plat', target, '--part', str(part)]
        print('Running', name, flush=True)
        result = subprocess.run(command, cwd=root, capture_output=True, timeout=600)
        (output / (name + '.stdout.log')).write_bytes(result.stdout)
        (output / (name + '.stderr.log')).write_bytes(result.stderr)
        lines = result.stdout.decode().splitlines()
        checked = len(lines) == 3 and lines[0].startswith('blink: 6 toggles of P1.0, ') and lines[1:] == [
            'hello: greeting and 3 counter lines, status 0',
            'hello.p: greeting and 3 counter lines, status 0']
        row = {'name': name, 'command': command, 'harnessSha256': sha(root / harness),
               'exitCode': result.returncode, 'stdout': lines,
               'passed': result.returncode == 0 and result.stderr == b'' and checked}
        report['cases'].append(row)
        print(name, row['passed'], flush=True)
        save()

    source_after = {p: sha(root / p) for p in git('ls-files').splitlines() if (root / p).is_file()}
    after = inventory(staging)
    report['sourceUnchanged'] = git('rev-parse', 'HEAD') == head and not git('status', '--porcelain') and source_after == source_before
    report['stagingUnchanged'] = before == after
    report['runnerUnchanged'] = sha(runner) == report['runnerSha256']
    report['finishedAtUnix'] = time.time()
    report['passed'] = all(row['passed'] for row in report['cases']) and all(
        report[key] for key in ('sourceUnchanged', 'stagingUnchanged', 'runnerUnchanged'))
    save()
    print(json.dumps({key: report[key] for key in (
        'sourceRevision', 'sourceTree', 'sourceUnchanged', 'stagingUnchanged', 'runnerUnchanged', 'passed')}), flush=True)
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
