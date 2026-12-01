#!/usr/bin/env python3
"""Capture flash sizes, static RAM ends and UART bytes without relaxing limits.

This is a measurement receipt, not a pass/fail test. Use the separately checked
integer, callback and Pascal-output regressions for independent output oracles.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path('.'))
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--runner', type=Path, required=True)
    parser.add_argument('--compiler-revision', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    repo, staging, runner, output = (x.resolve() for x in
        [args.repo, args.staging, args.runner, args.output])
    output.mkdir(parents=True, exist_ok=True)
    fixtures = [
        ('pascal-empty', '.p', 'program p; begin end.\n', None),
        ('modula2-empty', '.mod', 'MODULE m; BEGIN END m.\n', None),
        ('basic-empty', '.bas', '10 END\n', None),
    ]
    for language, extension in [('pascal', '.p'), ('modula2', '.mod'), ('basic', '.bas')]:
        for name in ['hello', 'integers']:
            path = Path('tests/wasm') / language / (name + extension)
            fixtures.append((language + '-' + name, extension, (repo / path).read_text(), str(path)))
    path = Path('tests/wasm/pascal/compact-integers.p')
    fixtures.append(('pascal-old-compact', '.p', (repo / path).read_text(), str(path)))
    report = {'compilerSourceRevision': args.compiler_revision,
        'scope': 'Flash/static RAM measurement and native CPU-emulator observations; no physical board claim',
        'runnerSha256': sha(runner), 'probeSha256': sha(Path(__file__)),
        'stagedFiles': {}, 'cases': []}
    for relative in ['bin/ack', 'bin/aslod', 'lib/ack/em_pc', 'lib/ack/em_m2', 'lib/ack/em_bem']:
        report['stagedFiles'][relative] = sha(staging / relative)
    for target, part, limit in [('stc89', 2, 8192), ('stc15w', 3, 8185)]:
        for path in sorted((staging / 'share/ack' / target).glob('*.a')):
            report['stagedFiles'][str(path.relative_to(staging))] = sha(path)
        for name, extension, source, source_path in fixtures:
            for optimization in (0, 1):
                directory = output / f'{target}-{name}-O{optimization}'
                directory.mkdir(exist_ok=True)
                entry = directory / ('main' + extension)
                entry.write_text(source)
                image = directory / 'program.ihx'
                image.unlink(missing_ok=True)
                command = [str(staging / 'bin/ack'), '-m' + target, '-O' + str(optimization),
                           '-o', image.name, entry.name]
                env = os.environ | {'ACKDIR': str(staging)}
                result = subprocess.run(command, cwd=directory, env=env, capture_output=True, timeout=60)
                row = {'target': target, 'case': name, 'optimization': optimization,
                    'sourcePath': source_path, 'sourceSha256': sha(entry),
                    'inlineSource': source if source_path is None else None,
                    'compileCommand': command, 'compileExitCode': result.returncode,
                    'compileStdout': result.stdout.decode(errors='replace'),
                    'compileStderr': result.stderr.decode(errors='replace'), 'limitBytes': limit}
                if result.returncode == 0:
                    records = [bytes.fromhex(line[1:]) for line in image.read_text().splitlines()]
                    if any(len(r) != r[0] + 5 or sum(r) % 256 for r in records):
                        raise ValueError('bad Intel HEX record')
                    row.update(imageBytes=sum(r[0] for r in records if r[3] == 0),
                               artifactSha256=sha(image))
                    run_command = [str(runner), '-p', str(part), '-n', '100000000', str(image)]
                    run = subprocess.run(run_command, input=b'', capture_output=True, timeout=30)
                    row.update(runCommand=run_command, exitCode=run.returncode,
                        stdoutHex=run.stdout.hex(), runStderr=run.stderr.decode(errors='replace'))
                else:
                    size = re.search(r'image is (\d+) bytes; the limit is (\d+)', row['compileStderr'])
                    if size:
                        row['imageBytes'] = int(size[1])
                # The raw linker output is used only to read symbols. An image
                # rejected by aslod is never loaded into the CPU emulator.
                command = [str(staging / 'bin/ack'), '-m' + target, '-O' + str(optimization),
                           '-c.out', '-o', 'program.out', entry.name]
                link = subprocess.run(command, cwd=directory, env=env, capture_output=True, timeout=60)
                row.update(symbolCompileCommand=command, symbolCompileExitCode=link.returncode)
                if link.returncode == 0:
                    symbols = subprocess.check_output([str(staging / 'bin/anm'), str(directory / 'program.out')], text=True)
                    match = re.search(r'^\s*([0-9a-f]+)\s+\d+\s+\S+\s+endbss$', symbols, re.M)
                    if not match:
                        raise ValueError('missing endbss symbol')
                    end = int(match[1], 16)
                    row.update(staticEndBytes=end, mainStackTopBytes=224,
                        remainingStackBytes=224-end, resetMinStackBytes=48)
                report['cases'].append(row)
                print(target, name, optimization, row.get('imageBytes'), row.get('stdoutHex'), flush=True)
                (output / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')

if __name__ == '__main__':
    main()
