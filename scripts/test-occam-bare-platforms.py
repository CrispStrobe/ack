#!/usr/bin/env python3
"""Execute real pc86 BIOS and z80bench port-latch Occam profiles.

pc86's boot image ends in a documented terminal loop after printing Halted.
The harness observes that complete boot transition, then terminates the host
emulator. It never substitutes this for a meaningful guest Unix exit status.
"""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import selectors
import subprocess
import time

from brickwright_provenance import sha256, staged_inventory

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = {
    'hello': b'ACK\n',
    'integers': b'65536\n-70000\n2147483647\n-2147483648\n',
    'arrays': b'separate strings\nadjacent strings\nabcd\nc\n',
    'byte-width': b'BYTE\n',
    'channels': b'100000\nABCD\n',
    'bounds': (str(ROOT / 'tests/occam/bounds.ocm')
               + ' (5) F: array bound error\nabort!\n').encode(),
    'deadlock': b'DEADLOCK\nabort!\n',
}
HALTED = b'\n\rHalted.\n\r'
RUNNING = b'\n\rRunning.\n\r'


def command(argv, cwd, env, data=b''):
    row = {'argv': [str(p) for p in argv], 'stdinHex': data.hex()}
    try:
        run = subprocess.run(argv, cwd=cwd, env=env, input=data,
                             capture_output=True, timeout=40)
        row.update(exitCode=run.returncode, timedOut=False,
                   stdoutHex=run.stdout.hex(), stderrHex=run.stderr.hex())
    except subprocess.TimeoutExpired as error:
        row.update(exitCode=None, timedOut=True,
                   stdoutHex=(error.stdout or b'').hex(),
                   stderrHex=(error.stderr or b'').hex())
    return row


def run_pc(argv, cwd, env, data, delayed=False, nonblocking=False, timeout=40):
    read_fd, write_fd = os.pipe()
    original_flags = fcntl.fcntl(read_fd, fcntl.F_GETFL)
    fcntl.fcntl(read_fd, fcntl.F_SETFL, original_flags | os.O_NONBLOCK if nonblocking else original_flags)
    before = fcntl.fcntl(read_fd, fcntl.F_GETFL)
    row = {'argv': [str(p) for p in argv], 'stdinHex': data.hex(),
           'pipeWriterHeldOpen': True, 'hostNonblocking': nonblocking,
           'inputFlagsBefore': before, 'delayedInput': delayed,
           'observedWaiting': not delayed, 'reachedBootTerminalLoop': False}
    process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=read_fd,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    stdout = b''
    try:
        if not delayed and data:
            os.write(write_fd, data)
        sent = not delayed
        deadline = time.monotonic() + timeout
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            while time.monotonic() < deadline:
                if selector.select(timeout=0.1):
                    chunk = os.read(process.stdout.fileno(), 4096)
                    stdout += chunk
                    if not chunk and process.poll() is not None:
                        break
                if delayed and not sent and RUNNING + b'W' in stdout:
                    try:
                        process.wait(timeout=0.1)
                    except subprocess.TimeoutExpired:
                        row['observedWaiting'] = True
                    os.write(write_fd, data)
                    sent = True
                if stdout.endswith(HALTED):
                    row['reachedBootTerminalLoop'] = True
                    break
                if process.poll() is not None:
                    break
        row['timedOut'] = not row['reachedBootTerminalLoop'] and process.poll() is None
        row['stoppedAfterBootLoop'] = row['reachedBootTerminalLoop'] and process.poll() is None
        if process.poll() is None:
            process.terminate()
        tail, stderr = process.communicate(timeout=5)
        stdout += tail
        row.update(exitCode=process.returncode, stdoutHex=stdout.hex(), stderrHex=stderr.hex())
        match = re.fullmatch(rb'ACKBOOT\n\r\.*\n\rRunning\.\n\r(.*)\n\rHalted\.\n\r', stdout, re.S)
        row['bodyHex'] = match.group(1).hex() if match else None
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        row['inputFlagsAfter'] = fcntl.fcntl(read_fd, fcntl.F_GETFL)
        os.close(read_fd)
        os.close(write_fd)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--pc86-emulator', type=Path, required=True)
    parser.add_argument('--z80bench-emulator', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    stage, out = args.staging.resolve(), args.output.resolve()
    runners = {'pc86': args.pc86_emulator.resolve(), 'z80bench': args.z80bench_emulator.resolve()}
    if out.exists() or out.is_relative_to(stage):
        parser.error('use a fresh output directory outside staging')
    out.mkdir(parents=True)
    env = os.environ | {'ACKDIR': str(stage)}
    sources = ([ROOT / 'lang/occam/lib/adapters' / name for name in ('pc86.c', 'pc86.s', 'z80bench.c')]
               + [ROOT / 'lang/occam/lib' / name for name in ('now.c', 'unixio.h')]
               + [ROOT / 'plat/pc86/emu/main.c', Path(__file__).resolve()]
               + [ROOT / 'tests/occam-platforms/pc86-direct-input.c']
               + [ROOT / 'tests/occam-platforms/pc86-descriptors.c']
               + [ROOT / 'tests/occam-platforms/z80bench-descriptors.c']
               + [ROOT / 'plat' / target / 'libsys' / name for target in ('pc86', 'z80bench') for name in
                  ('close.c', 'read.c', 'write.c', 'isatty.c', 'libsys.h')]
               + sorted((ROOT / 'tests/occam-platforms').glob('*.ocm'))
               + [ROOT / 'tests/occam' / (name + '.ocm') for name in [*EXPECTED, 'alt-input']]
               + sorted((ROOT / 'tests/occam-cpm').glob('*.ocm')))
    report = {'schemaVersion': 1, 'status': 'failed',
              'scope': 'Real native pc86 BIOS and z80bench CPU/port executions. No physical board, file storage, advancing clock or complete language claim.',
              'sourceRevision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
              'sourceDirty': bool(subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=ROOT)),
              'sourceSha256': {str(p.relative_to(ROOT)): sha256(p) for p in sources},
              'inputStaging': staged_inventory(stage),
              'emulatorSha256': {target: sha256(p) for target, p in runners.items()}, 'cases': []}

    def save():
        (out / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')

    def check(target, opt, name, source, expected, data=b'', bench_byte=90, delayed=False, nonblocking=False):
        directory = out / f'{target}-O{opt}-{name}'
        directory.mkdir()
        artifact = directory / ('program.img' if target == 'pc86' else 'program.bin')
        row = {'target': target, 'optimization': opt, 'name': name,
               'source': str(source.relative_to(ROOT)), 'expectedBodyHex': expected.hex(), 'passed': False}
        report['cases'].append(row)
        row['compile'] = built = command([stage / 'bin/ack', '-m' + target, '-O' + str(opt),
                                          '-o', artifact, source], directory, env)
        if built['exitCode'] == 0 and artifact.exists():
            row['artifact'] = {'sha256': sha256(artifact), 'bytes': artifact.stat().st_size}
            if target == 'pc86':
                row['execution'] = run = run_pc([runners[target], artifact], directory, env, data, delayed, nonblocking)
                row['passed'] = (run['reachedBootTerminalLoop'] and not run['timedOut'] and run['stderrHex'] == ''
                                 and run['bodyHex'] == expected.hex() and run['observedWaiting']
                                 and run['inputFlagsBefore'] == run['inputFlagsAfter'])
            else:
                row['execution'] = run = command([runners[target], '-i', str(bench_byte), '-n', '100000000', artifact], directory, env)
                row['passed'] = (run['exitCode'] == 0 and not run['timedOut'] and run['stderrHex'] == ''
                                 and run['stdoutHex'] == expected.hex())
        print(target, opt, name, 'passed' if row['passed'] else 'FAILED', flush=True)
        save()

    try:
        for target in runners:
            convert = (lambda data: data.replace(b'\n', b'\n\r')) if target == 'pc86' else (lambda data: data)
            for opt in (0, 1):
                for name, expected in EXPECTED.items():
                    check(target, opt, name, ROOT / 'tests/occam' / (name + '.ocm'), convert(expected))
                check(target, opt, 'no-files', ROOT / 'tests/occam-platforms/no-files.ocm', convert(b'NOFILE\n'))
                check(target, opt, 'no-clock', ROOT / 'tests/occam-cpm/no-clock.ocm',
                      convert(f'Occam NOW is unavailable on {target}\nabort!\n'.encode()))
                if target == 'pc86':
                    check(target, opt, 'descriptors', ROOT / 'tests/occam-platforms/pc86-descriptors.c', b'FD passed\n\r')
                    check(target, opt, 'binary-console', ROOT / 'tests/occam-cpm/console.ocm', b'\0\xffQR\nT\n\r', b'\0\xffQ')
                    check(target, opt, 'wrong-byte', ROOT / 'tests/occam-cpm/reject-byte.ocm', b'QREJECT\n\r', b'Q')
                    for nonblocking in (False, True):
                        suffix = 'nonblocking' if nonblocking else 'blocking'
                        check(target, opt, 'alt-' + suffix, ROOT / 'tests/occam/alt-input.ocm',
                              b'ready\n\r', nonblocking=nonblocking)
                        check(target, opt, 'delayed-' + suffix, ROOT / 'tests/occam-cpm/wait-input.ocm',
                              b'WQ\n', b'Q', delayed=True, nonblocking=nonblocking)
                        check(target, opt, 'direct-input-' + suffix, ROOT / 'tests/occam-platforms/pc86-direct-input.c',
                              b'WQCINPUT\n\r', b'Q', delayed=True, nonblocking=nonblocking)
                else:
                    check(target, opt, 'descriptors', ROOT / 'tests/occam-platforms/z80bench-descriptors.c', b'FD passed\n')
                    check(target, opt, 'latch', ROOT / 'tests/occam-platforms/latch.ocm', b'LATCH\n')
                    check(target, opt, 'wrong-latch', ROOT / 'tests/occam-platforms/latch.ocm', b'REJECT\n', bench_byte=91)
                    check(target, opt, 'no-terminal', ROOT / 'tests/occam-platforms/no-terminal.ocm',
                          b'Occam terminal modes are unavailable on z80bench\nabort!\n')
        if report['inputStaging'] != staged_inventory(stage):
            raise RuntimeError('installed compiler/runtime changed during qualification')
        if report['emulatorSha256'] != {target: sha256(p) for target, p in runners.items()}:
            raise RuntimeError('emulator changed during qualification')
        if report['sourceSha256'] != {str(p.relative_to(ROOT)): sha256(p) for p in sources}:
            raise RuntimeError('relevant source changed during qualification')
        report['status'] = 'passed' if all(row['passed'] for row in report['cases']) else 'failed'
    except Exception as error:
        report['error'] = str(error)
    finally:
        save()
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
