#!/usr/bin/env python3
"""Retain original fresh SDK replay outputs; verify integrity without executing tools."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import tarfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--increments', type=Path, required=True)
    parser.add_argument('--frontend', type=Path, required=True)
    parser.add_argument('--helpers', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.exists(), 'archive already exists')
    inc = json.loads((args.increments / 'replay.json').read_bytes())
    frontend = json.loads((args.frontend / 'frontend-replay.json').read_bytes())
    require(inc['status'] == frontend['status'] == 'passed', 'replay did not pass')
    require(inc['revision'] == frontend['revision'] == '891e676b8a97a133aae49a0d0fa030cb2c0bb7a4', 'source revision')
    require(inc['sourceTree'] == frontend['sourceTree'] == '06c3fa36e86f3a44ef155035c48090ca208c4cd8', 'source tree')
    require(inc['package'] == frontend['package'], 'package mismatch')
    require(inc['sourceCheckout'] == inc['sourceAtEnd'] == frontend['sourceCheckout'], 'source inventory mismatch')
    expected = {'apelod': 74, 'em64-cui': 804, 'em64-ciu': 693, 'em64-integer-float': 936,
                'em-float-convert': 816, 'em-float-int': 1191}
    require({k: v['checks'] for k, v in inc['suites'].items()} == expected, 'suite coverage')
    require(frontend['frontend']['freshCompilations'] == frontend['frontend']['freshExecutions'] == 126, 'frontend coverage')
    files = {}
    for prefix, root in (('increments', args.increments), ('frontend', args.frontend)):
        for path in sorted(root.rglob('*')):
            require(not path.is_symlink(), 'unexpected replay symlink')
            if path.is_dir():
                continue
            require(path.is_file() and path.name not in ('int.core', 'core'), 'unexpected replay file')
            files[prefix + '/' + path.relative_to(root).as_posix()] = path
    for name in ('replay_linux_sdk.py', 'replay_frontend.py', 'README.md', 'retain-sdk-replays.py'):
        files['helpers/' + name] = args.helpers / name
    records = {name: {'bytes': path.stat().st_size, 'sha256': sha(path.read_bytes())}
               for name, path in files.items()}
    manifest = {
        'schema': 'ack-release-linux-replay-retention/1', 'revision': inc['revision'],
        'sourceTree': inc['sourceTree'], 'sourceCheckout': inc['sourceCheckout'], 'package': inc['package'],
        'files': records, 'rawCoreBodiesRetained': False, 'suiteChecks': expected,
        'freshFrontendCompilations': 126, 'freshFrontendExecutions': 126,
        'scope': 'Exact original fresh replay output bytes and helpers. Integrity verification does not execute the SDK, repeat CI, or establish absent original package bytes.'}
    manifest_bytes = (json.dumps(manifest, indent=2) + '\n').encode()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(args.output, 'w:xz', preset=6) as archive:
        for name, path in files.items():
            payload = path.read_bytes()
            require(sha(payload) == records[name]['sha256'], 'file changed during retention: ' + name)
            member = tarfile.TarInfo(name)
            member.size, member.mode, member.mtime = len(payload), 0o644, 0
            archive.addfile(member, io.BytesIO(payload))
        member = tarfile.TarInfo('manifest.json')
        member.size, member.mode, member.mtime = len(manifest_bytes), 0o644, 0
        archive.addfile(member, io.BytesIO(manifest_bytes))
    with tarfile.open(args.output, 'r:xz') as archive:
        members = archive.getmembers()
        require(len(members) == len(files) + 1 and len({m.name for m in members}) == len(members), 'archive inventory')
        require(all(m.isfile() for m in members), 'archive member type')
        require(archive.extractfile('manifest.json').read() == manifest_bytes, 'retained manifest differs')
        for name, record in records.items():
            payload = archive.extractfile(name).read()
            require(len(payload) == record['bytes'] and sha(payload) == record['sha256'], 'retained body differs: ' + name)
    receipt = {k: v for k, v in manifest.items() if k != 'files'}
    receipt.update(archive=args.output.name, bytes=args.output.stat().st_size,
                   sha256=sha(args.output.read_bytes()), manifestSha256=sha(manifest_bytes),
                   files=len(files), archiveEntries=len(files) + 1, integrityStatus='passed',
                   verifierSha256=sha(Path(__file__).read_bytes()),
                   originalReports={name: records[name] for name in
                       ('increments/replay.json', 'frontend/frontend-replay.json', 'frontend/c-frontend/qualification.json')})
    receipt_path = args.output.with_suffix('').with_suffix('.json')
    receipt_path.write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({'archive': str(args.output), 'receipt': str(receipt_path), 'files': len(files),
                      'bytes': receipt['bytes'], 'sha256': receipt['sha256'], 'integrityStatus': 'passed'}, indent=2))


if __name__ == '__main__':
    main()
