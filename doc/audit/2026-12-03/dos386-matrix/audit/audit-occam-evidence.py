#!/usr/bin/env python3
"""Recompute the separate 64-case Occam DOS result from retained raw files.

A failed attempt remains failed. The expected qualification status is explicit;
successful verification of a failed receipt is not a successful execution gate.
Only literal source-pinned case data is read; the production gate is not run.
"""
import argparse
import ast
import importlib.util
import json
from pathlib import Path, PurePosixPath

SPEC = importlib.util.spec_from_file_location('independent_occam_dos_bytes', Path(__file__).with_name('verify-dos-artifact.py'))
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


def literal_cases(source):
    values = [node.value for node in ast.parse(source).body if isinstance(node, ast.Assign)
              and any(isinstance(target, ast.Name) and target.id == 'CASES' for target in node.targets)]
    audit.require(len(values) == 1, 'one source-pinned Occam case list')
    def value(node):
        if isinstance(node, ast.Constant):
            audit.require(node.value is None or type(node.value) in (str, bytes, int), 'literal Occam case value')
            return node.value
        if isinstance(node, (ast.List, ast.Tuple)):
            entries = [value(entry) for entry in node.elts]
            return entries if isinstance(node, ast.List) else tuple(entries)
        if isinstance(node, ast.BinOp):
            left, right = value(node.left), value(node.right)
            if isinstance(node.op, ast.Add):
                audit.require(type(left) == type(right) and isinstance(left, (str, bytes)), 'literal string concatenation')
                return left + right
            if isinstance(node.op, ast.Mult):
                audit.require(isinstance(left, (str, bytes)) and type(right) is int and 0 <= right <= 65536, 'bounded literal string repeat')
                return left * right
        raise ValueError('unsupported nonliteral Occam case expression')
    return value(values[0])


def audit_occam(reader, prefix, repo, revision, provisioning_bytes, native, native_files, expected_status):
    script = audit.source_file(repo, revision, 'scripts/test-occam-dos.py')
    audit.require(script == audit.source_file(repo, audit.DEFAULT_BASELINE, 'scripts/test-occam-dos.py'), 'unchanged legacy Occam gate')
    cases = literal_cases(script)
    audit.require(len(cases) == 14, '14 source-pinned ordinary Occam fixtures')
    protocol_source = audit.source_file(repo, revision, 'tests/occam/dos-protocol.c')
    negative_line = next(i for i, line in enumerate(protocol_source.decode().splitlines(), 1) if 'check(sizeof(chan) == 1)' in line)
    cases += [('dos-protocol', 'tests/occam/dos-protocol.c', None, b'dos-occam protocol passed\n'),
              ('dos-protocol-bad-oracle', 'tests/occam/dos-protocol.c', None,
               ('dos-occam protocol FAILED\ncheck at line %d\n' % negative_line).encode())]
    report_bytes = audit.read(reader, audit.located(prefix, 'qualification.json'))
    report = audit.load_json(report_bytes)
    audit.require(report['sourceRevision'] == revision and report['status'] == expected_status, 'separate Occam source/expected status')
    audit.require(report['configuration'].encode() == audit.CONFIGURATION
                  and audit.read(reader, audit.located(prefix, 'dosbox.conf')) == audit.CONFIGURATION, 'Occam configuration bytes')
    for path, value in report['sourceSha256'].items():
        audit.require(audit.digest(audit.source_file(repo, revision, path)) == value, 'pinned Occam input: ' + path)
    audit.require({'scripts/test-occam-dos.py', 'tests/occam/dos-runner.s', 'tests/occam/dos-protocol.c'}
                  <= set(report['sourceSha256']), 'Occam gate input membership')
    provision = audit.load_json(provisioning_bytes)
    audit.require(report['dependencies'] == {'dosbox': provision['dosboxSha256'], 'cwsdpmi': provision['cwsdpmiSha256']}, 'Occam dependency identities')
    audit.require(report['inputStagingSha256']['bin/ack'] == native['ackSha256'], 'Occam native compiler identity')
    for row in native_files:
        audit.require(report['inputStagingSha256'].get(row['path']) == row['sha256'], 'Occam staged tool/runtime identity: ' + row['path'])
    targets = ['msdos86', 'msdos386']
    expected_cells = [(target, name, opt) for target in targets for opt in (0, 1) for name, *_ in cases]
    audit.require([(row['target'], row['case'], row['optimization']) for row in report['cells']] == expected_cells, 'complete ordered 64-case Occam membership')
    launchers = {}
    audit.require([row['target'] for row in report['launchers']] == targets, 'both Occam launchers')
    for row in report['launchers']:
        target = row['target']
        data = audit.read(reader, audit.located(prefix, target + '/RUNNER.COM'))
        audit.require(audit.identity(data) == {'bytes': row['artifactBytes'], 'sha256': row['artifactSha256']}, 'Occam launcher artifact')
        compiled = row['compile']
        audit.require(compiled['exitCode'] == 0 and compiled['timedOut'] is False, 'Occam launcher compilation')
        command = compiled['command']
        audit.require(command[1:3] == ['-mmsdos86', '-o'] and command[-1].endswith('/tests/occam/dos-runner.s'), 'Occam launcher source/target')
        audit.require(('-DTARGET386=1' in command) == (target == 'msdos386'), 'Occam protected launcher selection')
        launchers[target] = data
    case_map = {name: (source, data, expected) for name, source, data, expected in cases}
    observed = []
    for row in report['cells']:
        target, name, opt = row['target'], row['case'], row['optimization']
        source, stdin, expected = case_map[name]
        stem = target + '/' + name + '-O' + str(opt)
        lead = audit.located(prefix, stem) + '/'
        file_names = [name[len(lead):] for name in reader.namelist() if name.startswith(lead) and not name.endswith('/')]
        audit.require(len(file_names) == len(set(file_names)) and len({name.upper() for name in file_names}) == len(file_names), 'unique Occam DOS filenames')
        files = {name: audit.read(reader, lead + name) for name in file_names}
        program_name = 'TEST.EXE' if target == 'msdos386' else 'TEST.COM'
        audit.require(audit.identity(files[program_name]) == {'bytes': row['artifactBytes'], 'sha256': row['artifactSha256']}, 'actual Occam executable bytes')
        audit.require(row['compile']['exitCode'] == 0 and row['compile']['timedOut'] is False, 'Occam compilation pass')
        command = row['compile']['command']
        audit.require(command[1:4] == ['-m' + target, '-O' + str(opt), '-o']
                      and command[4].endswith('/' + stem + '/' + program_name)
                      and any(arg.endswith('/' + source) for arg in command), 'Occam compile source/target/optimization')
        audit.require(('-DEXPECT_BAD_LAYOUT=1' in command) == (name == 'dos-protocol-bad-oracle'), 'Occam deliberate bad oracle selection')
        expected_batch = b'@echo off\r\n' + (b'CWSDPMI -p -s-\r\n' if target == 'msdos386' else b'') + b'RUNNER.COM\r\nexit\r\n'
        audit.require(files['RUN.BAT'] == expected_batch and files['RUNNER.COM'] == launchers[target], 'actual Occam batch/launcher copies')
        if target == 'msdos386':
            audit.require(audit.digest(files['CWSDPMI.EXE']) == provision['cwsdpmiSha256'], 'Occam actual CWSDPMI copy')
        if stdin is not None:
            audit.require(files['STDIN.BIN'] == stdin, 'source-pinned Occam stdin bytes')
        else:
            audit.require('STDIN.BIN' not in files, 'unexpected Occam redirected input')
        actual, errors, status = files.get('STDOUT.TXT'), files.get('STDERR.TXT'), files.get('RESULT.BIN')
        audit.require(row['stdoutHex'] == (None if actual is None else actual.hex())
                      and row['stderrHex'] == (None if errors is None else errors.hex())
                      and row['dosResultHex'] == (None if status is None else status.hex()), 'actual/recorded Occam guest bytes')
        diagnostic = {'bounds': b'array bound error', 'deadlock': b'DEADLOCK'}.get(name)
        negative = name == 'dos-protocol-bad-oracle'
        expected_exit = 134 if diagnostic is not None else (1 if negative else 0)
        expected_output = expected.replace(b'\n', b'\r\n')
        audit.require(row['expectedStdoutHex'] == expected_output.hex() and row['expectedDosExit'] == expected_exit
                      and row['expectedNonzero'] == (negative or diagnostic is not None)
                      and row['negativeControl'] == negative, 'independent Occam exit/output expectations')
        if diagnostic is not None:
            audit.require(row['expectedDiagnostic'] == diagnostic.decode(), 'independent Occam runtime diagnostic')
        process = row['runner']
        directory = str(PurePosixPath(command[4]).parent)
        config_path = str(PurePosixPath(command[4]).parents[2] / 'dosbox.conf')
        audit.require(process['command'][1:] == ['-fastlaunch', '-conf', config_path,
                      '-c', 'mount c ' + directory, '-c', 'c:', '-c', 'RUN.BAT'], 'Occam execution command')
        passed = (process['exitCode'] == 0 and process['timedOut'] is False and status == bytes((expected_exit, 0))
                  and actual == expected_output and errors is not None
                  and (errors == b'' if diagnostic is None else diagnostic in errors))
        if name == 'dos-protocol':
            expected_files = {'BYTES.BIN': b'\0\xffA\n\x1a\rZ', 'TEXT.TXT': b'a\r\nb\r\nc'}
            passed = passed and all(files.get(path) == data for path, data in expected_files.items())
            audit.require(row['createdFiles'] == {path: files[path].hex() for path in expected_files if path in files}, 'actual Occam created-file receipt')
        audit.require(row['passed'] is bool(passed), 'recomputed Occam case classification')
        observed.append({'target': target, 'case': name, 'optimization': opt, 'qualified': bool(passed),
                         'artifact': audit.identity(files[program_name]), 'dosResultHex': None if status is None else status.hex(),
                         'stdoutHex': None if actual is None else actual.hex(), 'stderrHex': None if errors is None else errors.hex(),
                         'hostTimedOut': process['timedOut'], 'hostExitCode': process['exitCode']})
    actual_status = 'passed' if all(row['qualified'] for row in observed) else 'failed'
    audit.require(actual_status == report['status'] == expected_status, 'recomputed separate Occam qualification status')
    return {'auditStatus': 'passed', 'qualificationStatus': actual_status, 'source': revision,
            'receipt': audit.located(prefix, 'qualification.json'), 'receiptIdentity': audit.identity(report_bytes),
            'actualCases': len(observed), 'actualPasses': sum(row['qualified'] for row in observed),
            'cases': observed, 'limits': ['Recorded failures remain execution failures; verifying their bytes does not qualify them.',
                                        'Retained-byte checks, with no new compilation or DOS execution.',
                                        'The existing Occam harness has its own execution contract; it does not retroactively receive the new DPMI-startup proof.']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--occam', required=True, type=Path)
    parser.add_argument('--expect-status', choices=('passed', 'failed'), required=True)
    parser.add_argument('--matrix', required=True, type=Path)
    parser.add_argument('--dependency-receipt', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    audit.require(not args.output.exists(), 'fresh Occam audit output required')
    args.output.mkdir(parents=True)
    result = {'auditStatus': 'failed', 'qualificationStatus': args.expect_status, 'source': args.revision, 'errors': []}
    try:
        matrix = audit.load_json((args.matrix / 'qualification.json').read_bytes())
        audit.require(matrix['status'] == 'passed' and matrix['compilerSource']['revision'] == args.revision, 'matching matrix native identity')
        result.update(audit_occam(audit.DirectoryArchive(args.occam), '', args.repo, args.revision,
                                 args.dependency_receipt.read_bytes(), matrix['nativeIdentity'], matrix['nativeToolchain']['files'], args.expect_status))
    except Exception as error:
        result['errors'].append(str(error))
    (args.output / 'summary.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({key: result.get(key) for key in ('auditStatus', 'qualificationStatus', 'source', 'actualCases', 'actualPasses', 'errors')}, indent=2))
    return 0 if result['auditStatus'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
