#!/usr/bin/env python3
"""Exercise the restored verifier using a real audited release and mutations.

Synthetic wrappers retain real package bytes but carry artifact/run ID zero and
explicit controlFixture metadata. No control case is an independent build.
"""
import argparse
import copy
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('release_audit', HERE / 'verify-release.py')
verify = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verify)


def zip_bytes(files):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return stream.getvalue()


def fixture_metadata(metadata, contents):
    result = copy.deepcopy(metadata)
    result['controlFixture'] = True
    result['workflow-run']['id'] = 0
    artifact = result['artifact-list']['artifacts'][0]
    artifact['id'] = 0
    artifact['workflow_run']['id'] = 0
    artifact['size_in_bytes'] = len(contents)
    artifact['digest'] = 'sha256:' + verify.audit.sha(contents)
    for job in result['workflow-jobs']['jobs']:
        job['run_id'] = 0
    return result


def update_wrapper(files):
    files['SHA256SUMS'] = ''.join(verify.audit.sha(files[name]) + '  ' + name + '\n'
                                 for name in sorted(verify.CHECKSUMMED)).encode()
    return zip_bytes(files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--artifact', required=True, type=Path)
    parser.add_argument('--metadata', required=True, type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--scratch', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    metadata = verify.load_metadata(args.metadata)
    data = args.artifact.read_bytes()
    original = verify.flat_zip(data, 'control input')
    results = []
    args.scratch.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix='release-checker-controls-', dir=args.scratch) as temporary:
        root = Path(temporary)

        def case(name, contents=data, meta=None, revision=None, allow_control=True, error=None):
            path = root / str(len(results))
            path.mkdir()
            artifact = path / 'artifact.zip'
            artifact.write_bytes(contents)
            record = {'name': name, 'expected': 'reject' if error else 'accept', 'status': 'failed'}
            try:
                result, _ = verify.audit_release(artifact, meta or fixture_metadata(metadata, contents),
                                                 revision or args.revision, args.repo.resolve(),
                                                 path / 'extracted', allow_control)
                if error:
                    record['error'] = 'invalid control was accepted'
                else:
                    record.update(status='passed', observed='accepted',
                                  controlFixture=result['controlFixture'],
                                  source=result['source'], packageEntries=result['package']['packageEntries'])
            except ValueError as exc:
                record['observed'] = str(exc)
                if error and error in str(exc):
                    record['status'] = 'passed'
                else:
                    record['error'] = 'unexpected rejection'
            results.append(record)

        case('real downloaded workflow artifact and public identity', meta=metadata, allow_control=False)
        case('explicit synthetic control accepted')
        case('synthetic wrapper rejected as real', allow_control=False,
             error='synthetic fixture forbidden')
        case('wrong expected source rejected', revision='0' * 40, error='workflow expected source')
        for name, lines, error in (
            ('missing checksum rejected', original['SHA256SUMS'].splitlines()[:2], 'exactly three checksum'),
            ('extra checksum rejected', original['SHA256SUMS'].splitlines() + [b'0' * 64 + b'  extra'],
             'exactly three checksum'),
            ('duplicate checksum rejected', [original['SHA256SUMS'].splitlines()[0]] * 3,
             'unique expected checksum names')):
            files = dict(original)
            files['SHA256SUMS'] = b'\n'.join(lines) + b'\n'
            case(name, contents=zip_bytes(files), error=error)

        # All wrapper hashes, the inner ZIP receipt and public API identities are
        # repaired around the altered inner asset; only its manifest hash stays.
        files = dict(original)
        inner = verify.flat_zip(files['ack-wasm.zip'], 'mutation source')
        target = next(name for name in inner if name.endswith('.wasm'))
        inner[target] = bytes([inner[target][0] ^ 1]) + inner[target][1:]
        files['ack-wasm.zip'] = zip_bytes(inner)
        receipt = verify.read_json(files['build-receipt.json'])
        receipt['archive'].update(verify.record(files['ack-wasm.zip']))
        files['build-receipt.json'] = (json.dumps(receipt, sort_keys=True) + '\n').encode()
        contents = update_wrapper(files)
        changed = fixture_metadata(metadata, contents)
        for asset in changed['release-metadata']['assets']:
            asset['size'] = len(files[asset['name']])
            asset['digest'] = 'sha256:' + verify.audit.sha(files[asset['name']])
        case('nested asset corruption despite repaired outer identities', contents=contents,
             meta=changed, error='package ' + target + ': digest')

        changed = fixture_metadata(metadata, data)
        changed['release-metadata']['assets'][0]['digest'] = 'sha256:' + '0' * 64
        case('wrong public asset digest rejected', meta=changed, error='public asset API bytes/digest')
        changed = fixture_metadata(metadata, data)
        changed['tag-ref']['object']['sha'] = '0' * 40
        case('wrong public tag target rejected', meta=changed, error='public tag target')
        changed = fixture_metadata(metadata, data)
        changed['workflow-jobs']['jobs'][0]['steps'][0]['conclusion'] = 'skipped'
        case('skipped release step cannot count as passed', meta=changed, error='all actual release steps passed')

    summary = {'schemaVersion': 1, 'status': 'passed' if all(r['status'] == 'passed' for r in results) else 'failed',
               'inputSource': args.revision, 'inputArtifact': verify.record(data),
               'controlCount': len(results), 'controls': results,
               'verifier': verify.record((HERE / 'verify-release.py').read_bytes()),
               'limits': ['Checker controls reuse the downloaded predecessor package, with mutations isolated in temporary scratch.',
                          'Synthetic cases carry artifact/run ID zero and require explicit control mode.',
                          'No new compiler build, target execution, public download or current-main artifact qualification.']}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))
    return 0 if summary['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
