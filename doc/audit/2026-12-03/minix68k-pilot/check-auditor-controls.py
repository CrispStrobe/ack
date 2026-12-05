#!/usr/bin/env python3
"""Challenge the retained-evidence auditor without changing original files."""
import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace


def encoded(value):
    return (json.dumps(value, indent=2) + '\n').encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--auditor', required=True, type=Path)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--evidence-dir', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit('preserve existing control output')
    spec = importlib.util.spec_from_file_location('independent_minix_audit', args.auditor)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    original_reader = module.Audit.raw
    original_inventory = module.Audit.source_inventory
    shared = {}
    def cached_inventory(self, revision):
        if revision not in shared:
            shared[revision] = original_inventory(self, revision)
        return shared[revision]
    module.Audit.source_inventory = cached_inventory
    call = SimpleNamespace(repo=args.repo, revision=args.revision, evidence_dir=args.evidence_dir)
    baseline = module.audit(call)
    controls = [{'id': 'unchanged-complete-evidence', 'passed': baseline['status'] == 'passed',
                 'source': baseline['source'], 'observations': baseline['actualExecutionObservations']}]
    original_qualification = (args.evidence_dir / 'pilot/qualification.json').read_bytes()
    original_summary = (args.evidence_dir / 'summary.json').read_bytes()
    source_original = (args.evidence_dir / 'source-before.json').read_bytes()

    def challenge(name, replacements, missing, expected_error):
        def altered_reader(self, relative):
            if relative in missing:
                raise ValueError('required original file absent: ' + relative)
            if relative in replacements:
                raw = replacements[relative]
                self.used[relative] = {'path': relative, **module.digest(raw)}
                return raw
            return original_reader(self, relative)
        module.Audit.raw = altered_reader
        try:
            module.audit(call)
        except Exception as error:
            message = str(error)
            passed = expected_error in message
        else:
            passed, message = False, 'unexpectedly accepted mutated evidence'
        finally:
            module.Audit.raw = original_reader
        controls.append({'id': name, 'passed': passed, 'rejected': message != 'unexpectedly accepted mutated evidence',
                         'error': message, 'expectedError': expected_error,
                         'modifiedReads': sorted(replacements), 'missingReads': sorted(missing),
                         'mode': 'in-memory reader substitution; original files unchanged'})

    def repaired_observation(change):
        qualification = json.loads(original_qualification)
        summary = json.loads(original_summary)
        row = qualification['cells'][0]['observation']
        replacements = {}
        change(row, replacements)
        result_path = 'pilot/' + row['resultFile']['path']
        replacements[result_path] = encoded(row['result'])
        row['resultFile'].update(module.digest(replacements[result_path]))
        directory = 'pilot/hello-O0-run/'
        replacements[directory + 'execution.json'] = encoded(row['command'])
        replacements[directory + 'observation.json'] = encoded(row)
        replacements['pilot/qualification.json'] = encoded(qualification)
        summary['pilot']['report'].update(module.digest(replacements['pilot/qualification.json']))
        replacements['summary.json'] = encoded(summary)
        return replacements

    def bad_status(row, replacements):
        row['result']['guestExit'] = 7
        row['command']['exitCode'] = 1
    challenge('repaired-hash-nonzero-guest-exit', repaired_observation(bad_status), set(),
              'unexpected command exit, timeout or spawn failure')

    def bad_status_with_successful_host(row, replacements):
        row['result']['guestExit'] = 7
    challenge('repaired-hash-nonzero-guest-despite-host-zero',
              repaired_observation(bad_status_with_successful_host), set(),
              'missing actual guest exit or wrong guest status')

    def bad_output(row, replacements):
        changed = b'ACK wasm C/CPM?\n'
        replacements['pilot/hello-O0-run/execution.stdout'] = changed
        row['stdout'].update(module.digest(changed))
        row['command']['stdout'].update(module.digest(changed))
        row['stdoutHex'] = changed.hex()
        row['result']['stdoutBytes'] = len(changed)
    challenge('repaired-hash-wrong-guest-output', repaired_observation(bad_output), set(),
              'raw guest output differs from independent expectation')
    challenge('required-raw-stderr-unavailable', {}, {'pilot/hello-O0-run/execution.stderr'},
              'required original file absent')

    source = json.loads(source_original)
    source['files'][0]['sha256'] = '0' * 64
    source['sha256'] = module.canonical(source['files'])
    challenge('repaired-hash-source-inventory-tamper', {'source-before.json': encoded(source)}, set(),
              'source inventory differs from pinned Git')

    qualification = json.loads(original_qualification)
    qualification['controls'] = qualification['controls'][:-1]
    summary = json.loads(original_summary)
    changed = encoded(qualification)
    summary['pilot']['report'].update(module.digest(changed))
    challenge('repaired-hash-control-omission', {'pilot/qualification.json': changed,
                                             'summary.json': encoded(summary)}, set(),
              'missing/duplicate/extra independent controls')

    for path, original in [('pilot/qualification.json', original_qualification),
                           ('summary.json', original_summary), ('source-before.json', source_original)]:
        if (args.evidence_dir / path).read_bytes() != original:
            raise RuntimeError('original evidence was modified: ' + path)
    result = {'schemaVersion': 1, 'status': 'passed' if all(row['passed'] for row in controls) else 'failed',
              'auditor': module.digest(args.auditor.read_bytes()),
              'controller': module.digest(Path(__file__).read_bytes()),
              'scope': 'Independent auditor rejection controls, with no source/evidence edits or guest execution.',
              'controls': controls, 'errors': [] if all(row['passed'] for row in controls) else ['control failure']}
    args.output.write_bytes(encoded(result))
    print(json.dumps(result, indent=2))
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
