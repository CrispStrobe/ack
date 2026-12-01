#!/usr/bin/env python3
"""Qualify PDP V7 Occam target links and the source-bound adapter contract.

Host syscall observations validate the V7 structure/request contract and the
explicit device/pipe rejection. They are never represented as PDP execution.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from brickwright_provenance import sha256

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = '\n'.join(name + ' passed' for name in (
    'regular-byte-0', 'regular-byte-255', 'regular-eof', 'character-device',
    'block-device', 'directory', 'unknown-file-type', 'pipe-with-regular-inode',
    'invalid-descriptor', 'seek-error', 'read-error', 'raw-mode', 'text-mode',
    'nonterminal-mode', 'get-mode-error', 'set-mode-error')) + '\n'


def command(argv, cwd, env):
    row = {'argv': [str(p) for p in argv]}
    try:
        run = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, timeout=60)
        row.update(exitCode=run.returncode, timedOut=False,
                   stdoutHex=run.stdout.hex(), stderrHex=run.stderr.hex())
    except subprocess.TimeoutExpired as error:
        row.update(exitCode=None, timedOut=True,
                   stdoutHex=(error.stdout or b'').hex(),
                   stderrHex=(error.stderr or b'').hex())
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cc', default='cc')
    args = parser.parse_args()
    stage, out = args.staging.resolve(), args.output.resolve()
    if out.exists() or out.is_relative_to(stage):
        parser.error('use a fresh output directory outside staging')
    cc = Path(shutil.which(args.cc) or args.cc).resolve()
    out.mkdir(parents=True)
    sources = [ROOT / name for name in (
        'lang/occam/lib/adapters/pdpv7.c', 'tests/occam-platforms/pdpv7-contract.c',
        'plat/pdpv7/libsys/fstat.s', 'plat/pdpv7/libsys/lseek.s',
        'plat/pdpv7/libsys/ioctl.s', 'scripts/test-occam-platform-links.py',
        'scripts/test-occam-pdpv7.py')]
    report = {'schemaVersion': 1, 'status': 'failed',
              'scope': '28 real PDP target links and 16 host adapter contract checks plus one rejected byte oracle; no PDP CPU or V7 OS execution.',
              'sourceRevision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
              'sourceDirty': bool(subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=ROOT)),
              'sourceSha256': {str(p.relative_to(ROOT)): sha256(p) for p in sources},
              'hostCompilerSha256': sha256(cc)}
    env = os.environ | {'ACKDIR': str(stage)}
    try:
        report['targetLinks'] = links = command([
            sys.executable, ROOT / 'scripts/test-occam-platform-links.py',
            '--staging', stage, '--target', 'pdpv7', '--installed-only',
            '--output', out / 'links'], out, env)
        link_receipt = out / 'links/qualification.json'
        if links['exitCode'] != 0 or not link_receipt.is_file():
            raise RuntimeError('PDP target link gate failed')
        link_report = json.loads(link_receipt.read_text())
        if link_report['status'] != 'passed' or len(link_report['cells']) != 28:
            raise RuntimeError('PDP target link receipt is incomplete')
        report['targetLinkReceiptSha256'] = sha256(link_receipt)
        program = out / 'pdpv7-contract'
        report['hostBuild'] = built = command([
            cc, '-std=c99', '-D_DEFAULT_SOURCE', '-DEM_WSIZE=2',
            '-I' + str(ROOT / 'h'), '-I' + str(ROOT / 'lang/occam/lib'),
            '-o', program, ROOT / 'tests/occam-platforms/pdpv7-contract.c'], out, env)
        if built['exitCode'] != 0:
            raise RuntimeError('host adapter contract compilation failed')
        report['hostArtifactSha256'] = sha256(program)
        report['hostPositive'] = positive = command([program], out, env)
        report['hostRejectedOracle'] = wrong = command([program, '--wrong-expectation'], out, env)
        report['expectedPositiveStdoutHex'] = EXPECTED.encode().hex()
        report['expectedRejectedStdoutHex'] = b'PDP V7 contract rejected wrong expectation\n'.hex()
        if (positive['exitCode'] != 0 or positive['stdoutHex'] != report['expectedPositiveStdoutHex']
                or positive['stderrHex'] or wrong['exitCode'] != 91
                or wrong['stdoutHex'] != report['expectedRejectedStdoutHex'] or wrong['stderrHex']):
            raise RuntimeError('host adapter contract failed')
        if report['sourceSha256'] != {str(p.relative_to(ROOT)): sha256(p) for p in sources}:
            raise RuntimeError('relevant source changed during qualification')
        report['status'] = 'passed'
    except Exception as error:
        report['error'] = str(error)
    finally:
        (out / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')
    print('PDP V7 Occam', report['status'], report.get('error', ''))
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
