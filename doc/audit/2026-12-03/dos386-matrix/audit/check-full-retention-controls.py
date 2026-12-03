#!/usr/bin/env python3
"""Challenge retained replay with repaired inventory loss and a missing EM input.

Original evidence is never modified. The positive input is a completed full
retained replay; negative controls use copied metadata or a reader that makes
one original member unavailable. No compiler, browser or emulator is run.
"""
import argparse
import copy
import gzip
import importlib.util
import json
from pathlib import Path
import shutil

SPEC = importlib.util.spec_from_file_location('controlled_full_retained_replay', Path(__file__).with_name('replay-full-retained.py'))
replay = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(replay)
audit = replay.audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--evidence-dir', required=True, type=Path)
    parser.add_argument('--passed-replay', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    audit.require(not args.output.exists(), 'fresh retention-control output required')
    args.output.mkdir(parents=True)
    result = {'status': 'failed', 'scope': 'Independent retention controls; no source, original evidence or guest execution modified.',
              'verifier': audit.identity(Path(__file__).read_bytes()), 'controls': [], 'errors': []}
    try:
        positive_bytes = (args.passed_replay / 'summary.json').read_bytes()
        positive = audit.load_json(positive_bytes)
        audit.require(positive['auditStatus'] == 'passed' and positive['mode'] == 'full-retained-files'
                      and positive['dosExecutionObservations'] == 364
                      and positive['verifier'] == audit.identity(Path(__file__).with_name('replay-full-retained.py').read_bytes()),
                      'actual completed current retained replay')
        result['source'] = positive['source']
        metadata = audit.load_json((args.evidence_dir / 'retention.json').read_bytes())
        inventory, original, binding = replay.original_metadata(args.evidence_dir, metadata, positive['source'])
        result['controls'].append({'control': 'actual-full-retained-positive', 'passed': True,
                                   'receipt': audit.identity(positive_bytes), 'dosExecutionObservations': 364})
        retained_record = metadata['retainedInventory']
        selected = {row['path'] for row in audit.load_json(gzip.decompress((args.evidence_dir / retained_record['path']).read_bytes()))['files']}
        omitted = sorted(name for name in inventory if name not in selected and not name.endswith('/qualification.json'))
        audit.require(omitted, 'an actually omitted original member is available for the inventory control')
        removed = omitted[0]
        changed = copy.deepcopy(metadata)
        copied = args.output / 'repaired-inventory-loss'
        copied.mkdir()
        record = changed['originalAudit']
        (copied / record['path']).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(args.evidence_dir / record['path'], copied / record['path'])
        original_record = changed['originalInventory']
        decoded = audit.load_json(gzip.decompress((args.evidence_dir / original_record['path']).read_bytes()))
        decoded['files'] = [row for row in decoded['files'] if row['path'] != removed]
        decoded_bytes = audit.canonical(decoded) + b'\n'
        compressed = gzip.compress(decoded_bytes, mtime=0)
        original_record.update(audit.identity(compressed), decodedBytes=len(decoded_bytes), decodedSha256=audit.digest(decoded_bytes))
        (copied / original_record['path']).parent.mkdir(parents=True, exist_ok=True)
        (copied / original_record['path']).write_bytes(compressed)
        (copied / 'retention.json').write_text(json.dumps(changed, indent=2) + '\n')
        rejected, error = False, None
        try:
            replay.original_metadata(copied, changed, positive['source'])
        except ValueError as observed:
            error = str(observed)
            rejected = error == 'complete original inventory independently bound by passed original audit'
        audit.require(rejected, 'repaired inventory deletion must fail the original-audit binding')
        result['controls'].append({'control': 'omitted-original-member-removed-from-full-inventory', 'passed': True,
                                   'removedMember': removed, 'memberWasOutsideSelectedArchive': True,
                                   'compressedAndDecodedInventoryHashesRepaired': True, 'rejected': True, 'error': error})
        missing = 'wasm/em-library-reproducibility/rebuild/outputs-after-attempt.tar.gz'
        required = {row['path'] for row in audit.load_json((args.passed_replay / 'required-original-members.json').read_bytes())['files']}
        audit.require(missing in required and missing in selected, 'required original EM input was used by the passing replay')
        class MissingMemberReader(replay.OriginalMemberReader):
            def namelist(self):
                return [name for name in super().namelist() if name != missing]
            def getinfo(self, name):
                if name == missing:
                    raise FileNotFoundError('required original member unavailable: ' + name)
                return super().getinfo(name)
            def read(self, name):
                if name == missing:
                    raise FileNotFoundError('required original member unavailable: ' + name)
                return super().read(name)
        reader = MissingMemberReader(args.passed_replay / 'extracted', inventory)
        rejected, error = False, None
        try:
            replay.retained_package_audit(reader, args.repo.resolve(), positive['source'], args.output / 'missing-required-em-archive')
        except FileNotFoundError as observed:
            error = str(observed)
            rejected = error == 'required original member unavailable: ' + missing
        audit.require(rejected, 'missing raw EM archive must prevent retained package/EM audit success')
        result['controls'].append({'control': 'required-raw-em-archive-unavailable', 'passed': True, 'member': missing,
                                   'originalBytesPreserved': True, 'controlledReaderHidesOnlyThisMember': True,
                                   'rejected': True, 'error': error})
        result['status'] = 'passed'
    except Exception as error:
        result['errors'].append(str(error))
    (args.output / 'summary.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
