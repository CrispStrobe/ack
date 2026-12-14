#!/usr/bin/env python3
"""Bind replayed original Linux/Wasm bytes to the final staged release artifact."""
import argparse
import json
from pathlib import Path
import re
import runpy
import stat

REV = '891e676b8a97a133aae49a0d0fa030cb2c0bb7a4'
TREE = '06c3fa36e86f3a44ef155035c48090ca208c4cd8'
RUN = 49237808513
WORK = Path(__file__).resolve().parent
WASM = Path('/tmp/ack-rc1-891e676b-wasm')
REPO = Path('/workspace/scratch/eb75d2912d4a/ack')
API = runpy.run_path(str(REPO / 'doc/audit/2026-12-13/verify-sdk-artifact-downloads.py'))
PREFIX = 'ack-' + REV + '-'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    require(stat.S_ISREG(path.lstat().st_mode), 'not a regular input: ' + str(path))
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': API['digest'](path)}


def original_zip(record, path, extracted):
    run = record['workflow_run']
    require(run['id'] == RUN and run['head_sha'] == REV, 'original run/source mismatch')
    require(record['expired'] is False, 'original artifact is expired')
    observed = identity(path)
    require(observed['bytes'] == record['size_in_bytes'], 'original ZIP size mismatch')
    require(record['digest'] == 'sha256:' + observed['sha256'], 'original ZIP digest mismatch')
    checked = API['compare_zip'](path, extracted)
    return {'originalApiRecord': record, 'zip': observed,
            'exactExtractedFiles': checked['fileCount']}


def compare(original_root, original_name, staged_name, staged_root):
    original = original_root / original_name
    staged = staged_root / 'files' / staged_name
    first, second = identity(original), identity(staged)
    require(first['bytes'] == second['bytes'] and first['sha256'] == second['sha256'],
            'replayed/staged byte identity mismatch: ' + staged_name)
    with original.open('rb') as left, staged.open('rb') as right:
        while True:
            chunk = left.read(1024 * 1024)
            require(chunk == right.read(1024 * 1024), 'direct byte comparison failed')
            if not chunk:
                break
    return {'original': first, 'staged': second, 'directByteComparison': 'passed'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage-stem', choices=('staged', 'staged-attempt1'), default='staged')
    args = parser.parse_args()
    partial = args.stage_stem == 'staged-attempt1'
    staged_root = WORK / args.stage_stem
    linux_record = API['load'](WORK / 'download-records/linux-package-original.json')
    wasm_record = API['load'](WASM / 'artifact.json')
    staged_record = API['load'](WORK / ('download-records/' + args.stage_stem + '-original.json'))
    require(linux_record['id'] == 16727213918, 'unexpected replayed Linux artifact')
    require(wasm_record['id'] == 16729200006, 'unexpected replayed Wasm artifact')
    records = {
        'linux': original_zip(linux_record, WORK / 'linux-package.zip', WORK / 'linux-package'),
        'wasm': original_zip(wasm_record, WASM / 'original.zip', WASM / 'artifact'),
        'staged': original_zip(staged_record, WORK / (args.stage_stem + '.zip'), staged_root),
    }
    sums_path = staged_root / 'files/SHA256SUMS'
    sums = {}
    for line in sums_path.read_text().splitlines():
        match = re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9._-]+)', line)
        require(match is not None and match[2] not in sums, 'invalid/duplicate staged checksum row')
        path = staged_root / 'files' / match[2]
        observed = identity(path)
        require(observed['sha256'] == match[1], 'staged payload checksum mismatch')
        sums[match[2]] = {'bytes': observed['bytes'], 'sha256': observed['sha256']}
    require(len(sums) == (16 if partial else 19), 'staged payload count differs from selected scope')
    require(set(sums) | {'SHA256SUMS'} == {path.name for path in (staged_root / 'files').iterdir()},
            'staged payload inventory is not exact')
    missing_path = staged_root / 'missing.md'
    missing = missing_path.read_text()
    require(('macOS arm64' in missing) if partial else not missing, 'missing-host scope differs')
    notes_path = staged_root / 'files/RELEASE-NOTES.md'
    stager_path = REPO / 'scripts/stage-release-assets.py'
    stager = runpy.run_path(str(stager_path))
    expected_missing = ('This staged build omits ' + stager['OPTIONAL_LABELS']['darwin-arm64'] +
                        '. Their builds did not finish. They may be added to this release later.\n') if partial else ''
    require(missing == expected_missing, 'missing-host note differs from frozen staging behavior')
    expected_notes = stager['release_notes'](REV, REV) + ('\n' + expected_missing if expected_missing else '')
    require(expected_notes.encode() == notes_path.read_bytes(),
            'staged release notes differ from frozen source rendering')
    bindings = []
    for suffix in ('tar.gz', 'manifest.json', 'sha256'):
        name = PREFIX + 'linux-x86_64.' + suffix
        bindings.append(compare(WORK / 'linux-package', name, name, staged_root))
    for source, target in (
            ('ack-wasm.zip', 'wasm.zip'),
            ('manifest.json', 'wasm.manifest.json'),
            ('build-receipt.json', 'wasm.build-receipt.json'),
            ('ack-external-em-wasm.zip', 'external-em-wasm.zip'),
            ('external-em-manifest.json', 'external-em-wasm.manifest.json')):
        bindings.append(compare(WASM / 'artifact', source, PREFIX + target, staged_root))
    linux_manifest = API['load'](WORK / 'linux-package' / (PREFIX + 'linux-x86_64.manifest.json'))
    require(linux_manifest['revision'] == REV and linux_manifest['sourceTree'] == TREE,
            'Linux manifest source differs')
    for name in ('manifest.json', 'external-em-manifest.json'):
        source = API['load'](WASM / 'artifact' / name)['source']
        require(source['revision'] == REV and source['dirty'] is False
                and source['changedPaths'] == [], 'Wasm manifest source differs')
    linux_replay_path = Path('/tmp/ack-rc1-891e676b-replays/replay.json')
    wasm_replay_path = WASM / 'replay.json'
    receipt = {
        'schema': 'ack-staged-release-replay-binding/1',
        'status': 'passed',
        'revision': REV, 'sourceTree': TREE, 'workflowRunId': RUN,
        'scope': 'Direct byte binding of eight files from the original replayed Linux and Wasm release artifacts to the ' + ('original partial attempt-1' if partial else 'final') + ' staged release ZIP. This receipt does not replace the complete package audit or the separate native and Node execution receipts.',
        'stageKind': 'partial-attempt-1' if partial else 'final',
        'completePackageAuditPerformedByThisReceipt': False,
        'originals': records,
        'stagedInventory': {'payloadCount': len(sums), 'payloads': sums,
                            'checksumFile': identity(sums_path), 'checksumInventoryExact': True,
                            'releaseNotes': identity(notes_path), 'sourceRenderedNotesMatch': True,
                            'missingFile': identity(missing_path), 'missingText': missing},
        'bindings': bindings,
        'boundFileCount': len(bindings),
        'separateReplayReceipts': [identity(linux_replay_path), identity(wasm_replay_path)],
        'checker': identity(Path(__file__)),
        'downloadVerifier': identity(REPO / 'doc/audit/2026-12-13/verify-sdk-artifact-downloads.py'),
        'stager': identity(stager_path),
        'limitations': ['The stager publishes the external Wasm archive and manifest, but not its build receipt. The original external build receipt remains retained with the original Wasm artifact.',
                        'The separate fresh Wasm replay used Node; this is not a new browser replay.'],
    }
    output = WORK / ('reports/partial-stage-replay-binding.json' if partial else 'reports/staged-replay-binding.json')
    require(not output.exists(), 'refusing to overwrite an existing binding receipt')
    output.write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({'status': 'passed', 'boundFileCount': len(bindings),
                      'receipt': str(output), 'sha256': API['digest'](output)}))


if __name__ == '__main__':
    main()
