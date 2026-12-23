#!/usr/bin/env python3
"""Qualify installed CP/M Occam with bounded, real 8080/BDOS executions.

CP/M warm boot does not preserve a Unix exit status. Exact output and file
oracles, including explicit rejection markers, therefore determine success.
Console EOF is deliberately not invented: interactive checks hold the input
writer open and require readiness polling or supply a later real character.
"""
import argparse
import fcntl
import json
import os
from pathlib import Path
import selectors
import subprocess

from brickwright_provenance import sha256, staged_inventory

ROOT = Path(__file__).resolve().parents[1]
BASE_CASES = {
    'hello': b'ACK\r\n',
    'integers': b'65536\r\n-70000\r\n2147483647\r\n-2147483648\r\n',
    'arrays': b'separate strings\r\nadjacent strings\r\nabcd\r\nc\r\n',
    'byte-width': b'BYTE\r\n',
    'channels': b'100000\r\nABCD\r\n',
    'alt-input': b'ready\r\n',
    'bounds': (str(ROOT / 'tests/occam/bounds.ocm')
               + ' (5) F: array bound error\r\nabort!\r\n').encode(),
    'deadlock': b'DEADLOCK\r\nabort!\r\n',
}
CPM_CASES = {
    'console': (b'\x00\xffQ', b'\x00\xffQR\nT\r\n'),
    'files': (b'', b'FILE\r\n'),
    'reject-byte': (b'Q', b'REJECT\r\n'),
    'wait-input': (b'Q', b'WQ\n'),
    'invalid-close': (b'', b'Occam close: invalid file channel\r\nabort!\r\n'),
    'no-clock': (b'', b'Occam NOW is unavailable on CP/M\r\nabort!\r\n'),
}
COMMON = ('builtin.c', 'chan_strct.c', 'channel.c', 'co.c', 'now.c', 'ocrt.c',
          'par.c', 'parco.c', 'misc.e', 'par_misc.e', 'adapters/cpm.c', 'unixio.h')


def command(argv, cwd, env, data=b''):
    row = {'argv': [str(p) for p in argv], 'stdinHex': data.hex()}
    # Write the input before the program starts: it may ask at once whether a
    # character is ready. The data is short enough for the buffer of the pipe.
    read_fd, write_fd = os.pipe()
    with os.fdopen(write_fd, 'wb') as writer:
        writer.write(data)
    try:
        run = subprocess.run(argv, cwd=cwd, env=env, stdin=read_fd,
                             capture_output=True, timeout=30)
        row.update(exitCode=run.returncode, timedOut=False,
                   stdoutHex=run.stdout.hex(), stderrHex=run.stderr.hex())
    except subprocess.TimeoutExpired as error:
        row.update(exitCode=None, timedOut=True,
                   stdoutHex=(error.stdout or b'').hex(),
                   stderrHex=(error.stderr or b'').hex())
    finally:
        os.close(read_fd)
    return row


def held_open_input(argv, cwd, env, nonblocking, delayed):
    """Keep the host pipe writer open; never substitute host EOF for readiness."""
    read_fd, write_fd = os.pipe()
    flags = fcntl.fcntl(read_fd, fcntl.F_GETFL)
    fcntl.fcntl(read_fd, fcntl.F_SETFL,
                flags | os.O_NONBLOCK if nonblocking else flags & ~os.O_NONBLOCK)
    before = fcntl.fcntl(read_fd, fcntl.F_GETFL)
    row = {'argv': [str(p) for p in argv], 'pipeWriterHeldOpen': True,
           'delayedCharacter': delayed, 'hostNonblocking': nonblocking,
           'inputFlagsBefore': before, 'observedWaiting': not delayed}
    process = None
    prefix = b''
    try:
        process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=read_fd,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if delayed:
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                if selector.select(timeout=10):
                    prefix = os.read(process.stdout.fileno(), 1)
            row['readyPrefixHex'] = prefix.hex()
            if prefix == b'W':
                try:
                    process.wait(timeout=0.1)
                except subprocess.TimeoutExpired:
                    row['observedWaiting'] = True
            os.write(write_fd, b'Q')
        stdout, stderr = process.communicate(timeout=10)
        row.update(exitCode=process.returncode, timedOut=False,
                   stdoutHex=(prefix + stdout).hex(), stderrHex=stderr.hex())
    except subprocess.TimeoutExpired:
        process.kill()
        stdout, stderr = process.communicate()
        row.update(exitCode=process.returncode, timedOut=True,
                   stdoutHex=(prefix + stdout).hex(), stderrHex=stderr.hex())
    finally:
        if process is not None and process.poll() is None:
            process.kill()
            process.wait()
        row['inputFlagsAfter'] = fcntl.fcntl(read_fd, fcntl.F_GETFL)
        os.close(read_fd)
        os.close(write_fd)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--emulator', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    stage, emulator, out = args.staging.resolve(), args.emulator.resolve(), args.output.resolve()
    if out.exists():
        parser.error('use a fresh output directory')
    if out.is_relative_to(stage):
        parser.error('output must be outside the installed compiler')
    out.mkdir(parents=True)
    env = os.environ | {'ACKDIR': str(stage)}
    sources = ([ROOT / 'lang/occam/lib' / name for name in COMMON]
               + [ROOT / 'h' / name for name in ('ocm_chan.h', 'ocm_proc.h', 'ocm_parco.h')]
               + [ROOT / 'tests/occam' / (name + '.ocm') for name in BASE_CASES]
               + sorted((ROOT / 'tests/occam-cpm').glob('*.ocm'))
               + [ROOT / 'tests/occam-cpm/bdos-input.c', ROOT / 'plat/cpm/emu/biosbdos.c']
               + [Path(__file__).resolve()])
    report = {
        'schemaVersion': 1, 'status': 'failed',
        'scope': 'Installed CP/M Occam component on the real CPU/BDOS emulator; exact bytes, file records, scheduler readiness and diagnostic negatives. No physical hardware, complete language conformance or advancing clock claim.',
        'sourceRevision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'sourceDirty': bool(subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=ROOT)),
        'sourcesSha256': {str(p.relative_to(ROOT)): sha256(p) for p in sources},
        'inputStaging': staged_inventory(stage),
        'emulatorSha256': sha256(emulator), 'cases': [],
    }
    receipt = out / 'qualification.json'

    def save():
        receipt.write_text(json.dumps(report, indent=2) + '\n')

    def check(name, opt, source, expected, data=b'', interactive=None, nonblocking=False):
        label = f'{name}-O{opt}'
        if interactive is not None:
            label += '-held-' + ('nonblocking' if nonblocking else 'blocking')
        directory = out / label
        directory.mkdir()
        artifact = directory / 'program.com'
        row = {'name': label, 'fixture': str(source.relative_to(ROOT)),
               'optimization': opt, 'expectedStdoutHex': expected.hex(), 'passed': False}
        report['cases'].append(row)
        row['compile'] = built = command(
            [stage / 'bin/ack', '-mcpm', '-O' + str(opt), '-o', artifact, source], directory, env)
        if built['exitCode'] == 0 and artifact.is_file():
            row['artifact'] = {'sha256': sha256(artifact), 'bytes': artifact.stat().st_size}
            argv = [emulator, artifact]
            row['execution'] = run = (
                command(argv, directory, env, data) if interactive is None else
                held_open_input(argv, directory, env, nonblocking, interactive))
            row['passed'] = (run['exitCode'] == 0 and not run['timedOut']
                             and run['stdoutHex'] == expected.hex() and run['stderrHex'] == '')
            if interactive is not None:
                row['passed'] = (row['passed'] and run['observedWaiting']
                                 and run['inputFlagsBefore'] == run['inputFlagsAfter'])
            if name == 'files':
                path = directory / 'ocmtest.dat'
                contents = path.read_bytes() if path.exists() else None
                expected_file = bytes([0, 255, *range(2, 128)])
                row['file'] = {'name': path.name, 'expectedHex': expected_file.hex(),
                               'actualHex': contents.hex() if contents is not None else None}
                row['passed'] = row['passed'] and contents == expected_file
        print(label, 'passed' if row['passed'] else 'FAILED', flush=True)
        save()

    try:
        for opt in (0, 1):
            for name, expected in BASE_CASES.items():
                check(name, opt, ROOT / 'tests/occam' / (name + '.ocm'), expected)
            for name, (data, expected) in CPM_CASES.items():
                check(name, opt, ROOT / 'tests/occam-cpm' / (name + '.ocm'), expected, data)
            check('bdos-input', opt, ROOT / 'tests/occam-cpm/bdos-input.c',
                  b'BDOS input passed\r\n', b'\x00\xffQ')
            for nonblocking in (False, True):
                check('alt-input', opt, ROOT / 'tests/occam/alt-input.ocm', b'ready\r\n',
                      interactive=False, nonblocking=nonblocking)
                check('wait-input', opt, ROOT / 'tests/occam-cpm/wait-input.ocm', b'WQ\n',
                      interactive=True, nonblocking=nonblocking)
        if staged_inventory(stage) != report['inputStaging'] or sha256(emulator) != report['emulatorSha256']:
            raise RuntimeError('installed compiler/runtime changed during qualification')
        if {str(p.relative_to(ROOT)): sha256(p) for p in sources} != report['sourcesSha256']:
            raise RuntimeError('relevant source changed during qualification')
        report['status'] = 'passed' if all(row['passed'] for row in report['cases']) else 'failed'
    except Exception as error:
        report['error'] = str(error)
    finally:
        save()
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
