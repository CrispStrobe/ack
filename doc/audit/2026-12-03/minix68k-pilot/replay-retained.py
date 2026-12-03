#!/usr/bin/env python3
"""Verify every retained part/file/mode, then independently audit the pilot."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tarfile


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def verify(data, expected, label):
    require(identity(data) == {key: expected[key] for key in ('bytes', 'sha256')}, label)


def safe_name(name):
    p = PurePosixPath(name)
    require(isinstance(name, str) and name and not p.is_absolute()
            and '..' not in p.parts and str(p) == name, 'unsafe retained path')
    return p


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--retention-dir', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    args.repo, args.retention_dir, args.output = [path.resolve() for path in
        (args.repo, args.retention_dir, args.output)]
    require(re.fullmatch(r'[0-9a-f]{40}', args.revision), 'full expected revision required')
    require(not args.output.exists(), 'fresh replay output required')
    args.output.mkdir(parents=True)
    summary = {'status': 'failed', 'source': args.revision, 'errors': [],
               'replayer': identity(Path(__file__).read_bytes())}
    try:
        meta = json.loads((args.retention_dir / 'retention.json').read_bytes())
        require(meta['schemaVersion'] == 1 and meta['source'] == args.revision,
                'retention source identity differs from expected revision')
        parts = meta['parts']
        require(parts and len({row['path'] for row in parts}) == len(parts),
                'unique ordered archive parts required')
        combined = bytearray()
        for row in parts:
            safe_name(row['path'])
            data = (args.retention_dir / row['path']).read_bytes()
            verify(data, row, 'archive part byte identity: ' + row['path'])
            combined.extend(data)
        verify(combined, meta['archive'], 'reassembled archive identity')
        inventory = meta['inventory']
        safe_name(inventory['path'])
        compressed = (args.retention_dir / inventory['path']).read_bytes()
        verify(compressed, inventory, 'compressed inventory identity')
        decoded = gzip.decompress(compressed)
        verify(decoded, {'bytes': inventory['decodedBytes'],
                         'sha256': inventory['decodedSha256']}, 'decoded inventory identity')
        rows = json.loads(decoded)['files']
        require(len(rows) == meta['files'] == len({row['path'] for row in rows}),
                'complete unique file inventory required')
        require(sum(row['bytes'] for row in rows) == meta['fileBytes'], 'inventory byte total')
        expected = {row['path']: row for row in rows}
        for row in rows:
            safe_name(row['path'])
            require(row['mode'] in (0o644, 0o755), 'review unsupported retained mode')
        extracted = args.output / 'evidence'
        extracted.mkdir()
        with tarfile.open(fileobj=io.BytesIO(combined), mode='r:xz') as archive:
            members = archive.getmembers()
            require(len(members) == len(expected)
                    and {member.name for member in members} == set(expected),
                    'exact archive member inventory required')
            for member in members:
                require(member.isfile(), 'regular retained members only')
                row = expected[member.name]
                require(member.mode == row['mode'] and member.size == row['bytes'],
                        'retained member size/mode differs: ' + member.name)
                data = archive.extractfile(member).read()
                verify(data, row, 'retained member bytes: ' + member.name)
                target = extracted / member.name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                target.chmod(row['mode'])
        auditor = Path(__file__).with_name('audit-pilot.py')
        command = [sys.executable, str(auditor), '--repo', str(args.repo),
                   '--revision', args.revision, '--evidence-dir', str(extracted),
                   '--output', str(args.output / 'independent-audit.json')]
        with (args.output / 'audit.stdout').open('wb') as stdout, \
                (args.output / 'audit.stderr').open('wb') as stderr:
            result = subprocess.run(command, stdout=stdout, stderr=stderr, timeout=120)
        summary['auditCommand'] = command
        require(result.returncode == 0, 'independent retained audit failed; see retained output')
        audited = json.loads((args.output / 'independent-audit.json').read_bytes())
        require(audited['status'] == 'passed', 'passing independent result required')
        summary.update(status='passed', archive=meta['archive'], parts=len(parts),
            retainedFiles=len(rows), retainedBytes=meta['fileBytes'],
            allBytesAndModesVerified=True, pilot=audited['summary'],
            actualExecutionObservations=audited['actualExecutionObservations'],
            compilerStagedFiles=audited['compilerStagedFiles'],
            independentAudit=identity((args.output / 'independent-audit.json').read_bytes()),
            limits=['Retained-byte/source replay; no new compiler, CPU or browser execution.',
                    'Local retained archive and original compiler/Actions artifacts retain distinct identities.'])
    except Exception as error:
        summary['errors'].append(str(error))
    (args.output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))
    return 0 if summary['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
