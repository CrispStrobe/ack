#!/usr/bin/env python3
"""Challenge the independent DOS auditor with repaired copies of real evidence.

Requires a real passing 52-cell local report. Original evidence is read only.
Each corruption repairs the corresponding file digest and receipt fields so
acceptance cannot rely on stale hashes alone. These are auditor controls, not
additional compiler or DOS executions.
"""
import argparse
import copy
import importlib.util
import json
from pathlib import Path, PurePosixPath
import subprocess


def load_auditor():
    path = Path(__file__).with_name('verify-dos-artifact.py')
    spec = importlib.util.spec_from_file_location('independent_dos_auditor', path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value, path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--matrix', required=True, type=Path)
    parser.add_argument('--hosts', nargs='+', default=['node'])
    parser.add_argument('--dependency-receipt', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    audit, audit_path = load_auditor()
    args.repo, args.matrix, args.output = args.repo.resolve(), args.matrix.resolve(), args.output.resolve()
    audit.require(not args.output.exists(), 'fresh control output required')
    args.output.mkdir(parents=True)
    expected = audit.source_expectations(args.repo, args.revision, audit.DEFAULT_BASELINE)
    sources = {path: audit.source_file(args.repo, args.revision, path) for path in audit.SOURCE_PATHS}
    tree = audit.git(args.repo, 'rev-parse', args.revision + '^{tree}').decode().strip()
    reader = audit.DirectoryArchive(args.matrix)
    original = {name: audit.read(reader, name) for name in reader.namelist()}
    provisioning = args.dependency_receipt.read_bytes()
    original_report = audit.load_json(original['qualification.json'])
    manifest = copy.deepcopy(original_report['buildManifest'])
    controls = [('positive', None), ('guest-exit-one-dos86', 'msdos86'),
                ('guest-exit-one-dos386', 'msdos386'), ('wrong-stdout', 'msdos386'),
                ('absent-dpmi-proof', 'msdos386'), ('no-32bit-dpmi-host', 'msdos386'),
                ('wrong-startup-marker', 'msdos386'), ('absent-cell', 'msdos386'),
                ('cwsdpmi-copy-mismatch', 'msdos386')]
    results = []
    for name, target in controls:
        entries = dict(original)
        report = audit.load_json(entries['qualification.json'])
        changes = []
        if target is not None:
            cell = next(row for row in report['nativeCells'] if row['target'] == target)
            execution = cell['execution']
            cell_prefix = str(PurePosixPath(cell['artifact']['path']).parent)
            guest_prefix = cell_prefix + '/dos-execution/'
            def replace(filename, data):
                path = guest_prefix + filename
                before = entries[path]
                if data is None:
                    del entries[path]
                    execution['files'].pop(filename)
                else:
                    entries[path] = data
                    execution['files'][filename] = audit.identity(data)
                    if filename in execution['inputFiles']:
                        execution['inputFiles'][filename].update(audit.identity(data))
                changes.append({'path': path, 'before': audit.identity(before),
                                'after': None if data is None else audit.identity(data),
                                'replacementHex': None if data is None or len(data) > 256 else data.hex(),
                                'fileDigestRepaired': True})
            if name.startswith('guest-exit-one'):
                replace('RESULT.BIN', b'\x01\x00')
                execution['dosResultHex'] = '0100'
            elif name == 'wrong-stdout':
                data = b'WRONG OUTPUT\r\n'
                replace('STDOUT.TXT', data)
                execution.update(stdoutHex=data.hex(), stdout=data.decode(), normalizedOutput=data.replace(b'\r\n', b'\n').decode())
            elif name == 'absent-dpmi-proof':
                replace('DPMI.BIN', None)
                execution['dpmiStartup']['probeHex'] = None
            elif name == 'no-32bit-dpmi-host':
                replace('DPMI.BIN', b'\x00\x00\x00\x00')
                execution['dpmiStartup']['probeHex'] = '00000000'
            elif name == 'wrong-startup-marker':
                replace('DPMIOK.TXT', b'FAILED\r\n')
                execution['dpmiStartup']['markerHex'] = b'FAILED\r\n'.hex()
            elif name == 'cwsdpmi-copy-mismatch':
                data = entries[guest_prefix + 'CWSDPMI.EXE'] + b'\x00'
                replace('CWSDPMI.EXE', data)
                execution['cwsdpmiSha256'] = audit.digest(data)
            elif name == 'absent-cell':
                report['nativeCells'].remove(cell)
                report['summary']['native']['cells'] -= 1
                report['summary']['native']['compiled'] -= 1
                report['summary']['native']['executionsPassed'] -= 1
                changes.append({'removedCell': list(audit.key(cell)), 'summaryCountsRepaired': True})
            if name != 'absent-cell':
                encoded = (json.dumps(execution, indent=2) + '\n').encode()
                entries[guest_prefix + 'execution.json'] = encoded
                entries[cell_prefix + '/execution.json'] = encoded
        entries['qualification.json'] = (json.dumps(report, indent=2) + '\n').encode()
        error, observed = None, None
        try:
            result = audit.audit_matrix(audit.MemoryArchive(entries), '', report, expected, sources,
                                        args.revision, tree, provisioning, report['requestedTargets'], args.hosts, manifest)
            observed = {host: len(rows) for host, rows in result['groups'].items()}
        except Exception as exc:
            error = str(exc)
        rejected = error is not None
        passed = rejected == (name != 'positive')
        results.append({'control': name, 'passed': passed, 'rejected': rejected,
                        'error': error, 'observedDosExecutions': observed, 'mutations': changes,
                        'mutatedReceipt': audit.identity(entries['qualification.json'])})
        print(name + ': ' + ('passed' if passed else 'FAILED') + ' ' + (error or str(observed)), flush=True)
    summary = {'status': 'passed' if all(row['passed'] for row in results) else 'failed',
               'source': args.revision, 'matrix': str(args.matrix), 'hosts': args.hosts,
               'scope': 'Independent auditor controls over copied real local DOS86/DOS386 evidence; no new compiler/DOS execution.',
               'originalInventory': {'files': len(original), 'bytes': sum(len(data) for data in original.values()),
                                     'sha256': audit.digest(audit.canonical({path: audit.identity(data) for path, data in original.items()}))},
               'auditScript': audit.identity(audit_path.read_bytes()),
               'controlScript': audit.identity(Path(__file__).read_bytes()), 'controls': results}
    (args.output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    return 0 if summary['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
