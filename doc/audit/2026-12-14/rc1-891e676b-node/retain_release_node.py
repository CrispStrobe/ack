#!/usr/bin/env python3
"""Retain completed Node replay evidence without raw core bodies or ZIP duplicates."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    a = p.parse_args()
    base, output = a.base.resolve(), a.output.resolve()
    require(not output.exists(), 'retained bundle already exists')
    replay = json.loads((base / 'replay.json').read_bytes())
    require(replay['status'] == 'passed' and len(replay['suites']) == 5, 'replay did not pass all five suites')
    names = ['artifact.json', 'original-artifacts-api.json', 'outer-inventory.json',
             'package-verification.json', 'source-inventory.json.gz', 'replay.json',
             'replay_release_node.py', 'retain_release_node.py',
             'replay.stdout.log', 'replay.stderr.log', 'README.md']
    names += [p.relative_to(base).as_posix() for p in (base / 'artifact').iterdir() if p.suffix != '.zip']
    names += [p.relative_to(base).as_posix() for p in (base / 'commands').iterdir()]
    for suite, summary in replay['suites'].items():
        root = base / 'replays' / suite
        require(not (root / 'node-raw.json').exists() and not (root / 'qualification.json').exists(), 'unomitted raw reports remain')
        receipt = json.loads((root / 'retention-receipt.json').read_bytes())
        require(receipt['status'] == 'passed' and receipt['coreCaseCount'] == summary['verifiedCoreCases'], 'retention receipt mismatch')
        for name, expected in receipt['derivatives'].items():
            require(identity((root / name).read_bytes()) == expected, 'retained derivative changed')
        for path in root.iterdir():
            require(path.is_file() and not path.is_symlink(), 'unexpected retained replay entry')
            if path.suffix == '.json':
                value = json.loads(path.read_bytes())
                def check(node):
                    if isinstance(node, dict):
                        require('filesHex' not in node or 'int.core' not in node['filesHex'], 'raw core body in retained JSON')
                        for item in node.values():
                            check(item)
                    elif isinstance(node, list):
                        for item in node:
                            check(item)
                check(value)
            names.append(path.relative_to(base).as_posix())
    require(len(names) == len(set(names)), 'duplicate retained files')
    files = {name: (base / name).read_bytes() for name in sorted(names)}
    manifest = {'schemaVersion': 1, 'status': 'passed',
                'scope': 'Exact fresh Node replay receipts and explicitly labelled derivatives. No raw core bodies, original artifact ZIP, package ZIP or extracted package bytes are copied into this evidence bundle.',
                'source': replay['source'], 'node': replay['node'], 'summary': replay['summary'],
                'omittedArchives': {name: identity((base / name).read_bytes()) for name in ('original.zip', 'artifact/ack-wasm.zip', 'artifact/ack-external-em-wasm.zip')},
                'files': {name: identity(data) for name, data in files.items()},
                'limits': ['Successful raw report identities and core identities remain in retention receipts; their removed bodies cannot be reverified from retained bytes.',
                           'Re-execution requires the exact package archive and the separately retained fresh native fixture directories.',
                           'No browser, compiler-frontend or complete release CI success is inferred.']}
    files['retained-manifest.json'] = (json.dumps(manifest, indent=2) + '\n').encode()
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode='w', format=tarfile.PAX_FORMAT) as tar:
        for name, data in sorted(files.items()):
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime, info.uid, info.gid = len(data), 0o644, 0, 0, 0
            tar.addfile(info, io.BytesIO(data))
    output.write_bytes(gzip.compress(buffer.getvalue(), mtime=0))
    with tarfile.open(output, 'r:gz') as tar:
        require(tar.getnames() == sorted(files), 'retained archive member set')
        for name, data in files.items():
            require(tar.extractfile(name).read() == data, 'retained archive bytes differ')
    receipt = {'status': 'passed', 'archive': {'path': str(output), **identity(output.read_bytes())},
               'memberCount': len(files), 'manifestSha256': identity(files['retained-manifest.json'])['sha256'],
               'summary': replay['summary'], 'scope': manifest['scope']}
    receipt_path = output.with_name(output.name + '.json')
    receipt_path.write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt, sort_keys=True))


if __name__ == '__main__':
    main()
