#!/usr/bin/env python3
"""Deeply verify the actual DOS86/DOS386 positive and rejection controls.

This checks retained bytes and independently specified expected results. It does
not import the production evaluator or run a DOS program. The legacy Occam gate
is separate; its failed attempts cannot be promoted by these control results.
"""
import argparse
import importlib.util
import json
from pathlib import Path, PurePosixPath
import struct


HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location('independent_dos_audit', HERE / 'verify-dos-artifact.py')
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)

VARIANTS = [
    ('success', None, 'OK \n', b'\x00\x00', b'OK \r\n', b''),
    ('guest-exit-one', 'GUEST_EXIT_ONE', 'OK \n', b'\x01\x00', b'OK \r\n', b''),
    ('wrong-output', 'GUEST_WRONG_OUTPUT', 'OK \n', b'\x00\x00', b'WRONG\r\n', b''),
    ('missing-space', 'GUEST_MISSING_SPACE', 'OK \n', b'\x00\x00', b'OK\r\n', b''),
    ('guest-stderr', 'GUEST_STDERR', '', b'\x00\x00', b'', b'ERR\r\n'),
    ('guest-timeout', 'GUEST_TIMEOUT', '', None, b'LOOP\r\n', b''),
]


def inventory(reader, prefix, report):
    expected = report['retainedFiles']
    lead = prefix + '/' if prefix else ''
    names = {name[len(lead):] for name in reader.namelist() if name.startswith(lead) and not name.endswith('/')}
    audit.require(names == set(expected) | {'qualification.json'}, 'exact real-control retained membership')
    for path, record in expected.items():
        audit.verify(audit.read(reader, lead + path), record, 'actual retained control file: ' + path)
    return {'files': len(expected), 'bytes': sum(row['bytes'] for row in expected.values()),
            'inventorySha256': audit.digest(audit.canonical(expected))}


def source_binding(report, sources, revision, expected_paths):
    audit.require(report['status'] == 'passed' and report['sourceRevision'] == revision
                  and report['sourceUnchanged'] is True, 'real-control source/status')
    audit.require(set(report['sourceSha256']) == set(expected_paths), 'real-control source membership')
    for path, value in report['sourceSha256'].items():
        audit.require(audit.digest(sources[path]) == value, 'pinned real-control source: ' + path)


def control_files(reader, prefix, name, row, runner, program, launcher, probe, fake=False):
    lead = audit.located(prefix, name) + '/'
    execution = row['execution']
    names = [path[len(lead):] for path in reader.namelist() if path.startswith(lead) and not path.endswith('/')]
    audit.require(len(names) == len(set(names)) and len({path.upper() for path in names}) == len(names), 'unique real-control filenames')
    audit.require('execution.json' in names, 'real-control execution receipt retained')
    files = {path: audit.read(reader, lead + path) for path in names if path != 'execution.json'}
    audit.require({path: audit.identity(data) for path, data in files.items()} == execution['files'], 'actual control execution inventory')
    audit.require(audit.load_json(audit.read(reader, lead + 'execution.json')) == execution, 'retained/embedded control execution')
    protected = execution['target'] == 'msdos386'
    program_name = 'TEST.EXE' if protected else 'TEST.COM'
    audit.require(execution['runner'] == ('dos386' if protected else 'dos86'), 'control runner target')
    audit.require(files[program_name] == program and files['RUNNER.COM'] == launcher
                  and files['dosbox.conf'] == audit.CONFIGURATION
                  and files['RUN.BAT'] == (audit.DPMI_BATCH if protected else audit.DOS_BATCH), 'actual control program/launcher/configuration/batch')
    audit.verify(program, execution['artifact'], 'original control executable')
    process = audit.load_json(files['host-process.json'])
    audit.require(process == execution['runnerProcess'], 'control host-process receipt')
    audit.require(files['host-stdout.bin'] == bytes.fromhex(process['stdoutHex'])
                  and files['host-stderr.bin'] == bytes.fromhex(process['stderrHex']), 'control host log bytes')
    audit.require(process['exitCode'] == execution['exitCode'] and process['timedOut'] == execution['timedOut'], 'control host status agreement')
    actual_dir = PurePosixPath(execution['inputFiles']['RUN.BAT']['path']).parent
    inputs = {program_name, 'RUNNER.COM', 'dosbox.conf', 'RUN.BAT'}
    if protected:
        inputs |= {'CWSDPMI.EXE', 'DPMIPRB.COM'}
    audit.require(set(execution['inputFiles']) == inputs, 'control input membership')
    for path in inputs:
        audit.require(execution['inputFiles'][path] == dict(audit.identity(files[path]), path=str(actual_dir / path)), 'control input-copy identity')
    command = [*runner['command'], '-fastlaunch', '-conf', str(actual_dir / 'dosbox.conf'),
               '-c', 'mount c "' + str(actual_dir) + '"', '-c', 'c:', '-c', 'RUN.BAT']
    audit.require(process['command'] == execution['command'] == command, 'control DOS launch command')
    audit.require(process['timeoutSeconds'] == execution['timeoutSeconds'] > 0, 'control execution bound')
    audit.require(execution['launcherSha256'] == audit.digest(launcher)
                  and execution['configurationSha256'] == audit.digest(audit.CONFIGURATION)
                  and execution['emulatorSha256'] == runner['sha256'], 'control execution dependency identities')
    if protected:
        audit.require(files['DPMIPRB.COM'] == probe and execution['dpmiProbeSha256'] == audit.digest(probe), 'control DPMI probe copy')
        audit.verify(files['CWSDPMI.EXE'], runner['immutableFiles']['cwsdpmi'], 'control CWSDPMI copy')
        audit.require(execution['cwsdpmiSha256'] == audit.digest(files['CWSDPMI.EXE']), 'control CWSDPMI identity')
        actual = {'markerHex': files['DPMIOK.TXT'].hex() if 'DPMIOK.TXT' in files else None,
                  'probeHex': files['DPMI.BIN'].hex() if 'DPMI.BIN' in files else None,
                  'stdoutHex': files['DPMIOUT.TXT'].hex() if 'DPMIOUT.TXT' in files else None,
                  'failureMarkerPresent': 'DPMIFAIL.TXT' in files}
        audit.require(execution['dpmiStartup'] == actual, 'actual/recorded control DPMI startup')
        if not fake:
            audit.require(files['DPMIOK.TXT'] == b'READY\r\n' and 'DPMIFAIL.TXT' not in files
                          and len(files['DPMI.BIN']) == 4 and files['DPMI.BIN'][:2] == b'\x00\x00'
                          and int.from_bytes(files['DPMI.BIN'][2:], 'little') & 1, 'real control installed 32-bit DPMI host')
    return files, execution, process


def audit_controls(reader, prefix, sources, revision, tree, provisioning, native_identity):
    top = audit.load_json(audit.read(reader, audit.located(prefix, 'qualification.json')))
    source_binding(top, sources, revision, {'tests/wasm/dos-execution.py', 'scripts/dos_execution.py', 'tests/occam/dos-runner.s'})
    audit.require(top['sourceStatus'] == '' and top['unitControls'] == {'groups': 32, 'passed': True}, 'clean source and protocol controls')
    audit.require(top['dos386'] == {'receipt': 'dos386/qualification.json', 'status': 'passed', 'cells': 9, 'passed': 9}, 'nested protected control scope')
    result = {'source': revision, 'status': 'passed', 'unitProtocolGroups': 32,
              'inventory': inventory(reader, prefix, top), 'targets': {}}
    for target, subprefix in [('msdos86', prefix), ('msdos386', audit.located(prefix, 'dos386'))]:
        protected = target == 'msdos386'
        report = audit.load_json(audit.read(reader, audit.located(subprefix, 'qualification.json')))
        if protected:
            source_binding(report, sources, revision, {'tests/wasm/dos386-control.s', 'tests/wasm/dos-dpmi-probe.s',
                                                      'scripts/dos_execution.py', 'tests/wasm/dos-execution.py'})
        expected_names = [row[0] for row in VARIANTS] + (['dpmi-startup-exit-one', 'dpmi-startup-no-host'] if protected else []) + ['stale-success-directory']
        audit.require([row['case'] for row in report['cells']] == expected_names, 'complete ordered real-control cases')
        prepared = audit.audit_runner(reader, subprefix, {'runners': {target: report['runner']}, 'nativeIdentity': native_identity},
                                      target, sources, revision, tree, provisioning, preparation='preparation')
        runner, launcher, probe = report['runner'], prepared['launcher'], prepared.get('dpmiProbe')
        records = []
        for name, define, expected, status, stdout, stderr in VARIANTS:
            row = next(item for item in report['cells'] if item['case'] == name)
            extension = '.exe' if protected else '.com'
            program = audit.read(reader, audit.located(subprefix, 'inputs/' + name + extension))
            audit.require(row['inputSha256'] == audit.digest(program) and row['expectedOutput'] == expected
                          and row['expectedAcceptance'] == (name == 'success'), 'independent control input/expected contract')
            if protected:
                audit.require(row['inputBytes'] == len(program), 'protected control artifact length')
                audit.process_ok(row['compile'], 'protected control compilation')
                expected_command = [runner['immutableFiles']['compiler']['path'], '-mmsdos386', '-.c', '-o', row['execution']['artifact']['path']]
                if define:
                    expected_command.append('-D' + define + '=1')
                source_suffix = '/tests/wasm/dos386-control.s'
                audit.require(row['compile']['command'][:-1] == expected_command and row['compile']['command'][-1].endswith(source_suffix), 'source-pinned assembly control command')
            else:
                if name == 'guest-timeout':
                    specified = bytes.fromhex('bb0100ba1301b90600b440cd21b43ecd21ebfe') + b'LOOP\r\n'
                else:
                    payload, handle = (stderr, 2) if name == 'guest-stderr' else (stdout, 1)
                    code = (b'\xbb' + struct.pack('<H', handle) + b'\xba\x12\x01\xb9' + struct.pack('<H', len(payload))
                            + b'\xb4\x40\xcd\x21\xb8' + bytes((1 if name == 'guest-exit-one' else 0, 0x4c)) + b'\xcd\x21')
                    specified = code + payload
                audit.require(program == specified and row['inputHex'] == specified.hex(), 'independently specified real-mode machine code')
            files, execution, process = control_files(reader, subprefix, name, row, runner, program, launcher, probe)
            audit.require(files['STDOUT.TXT'] == stdout and files['STDERR.TXT'] == stderr, 'actual control output/diagnostic bytes')
            audit.require(execution['stdoutHex'] == stdout.hex() and execution['stderrHex'] == stderr.hex()
                          and execution['expectedOutput'] == expected and execution['normalizedOutput'] == stdout.replace(b'\r\n', b'\n').decode(), 'recorded actual control output')
            audit.require(execution['status'] == ('passed' if name == 'success' else 'failed'), 'actual control classification')
            if status is None:
                audit.require('RESULT.BIN' not in files and execution['dosResultHex'] is None
                              and process['timedOut'] is True and process['exitCode'] != 0, 'durable guest loop marker and actual bounded timeout')
            else:
                audit.process_ok(process, 'non-timeout control host')
                audit.require(files['RESULT.BIN'] == status and execution['dosResultHex'] == status.hex(), 'actual control termination bytes')
            audit.require(row['passed'] is True and all(row['checks'].values()), 'control aggregate matches verified bytes')
            audit.require(not execution['errors'] if name == 'success' else bool(execution['errors']), 'control rejection reasons')
            records.append({'case': name, 'status': 'verified', 'artifact': audit.identity(program),
                            'dosResultHex': None if status is None else status.hex(), 'stdoutHex': stdout.hex(),
                            'stderrHex': stderr.hex(), 'hostTimedOut': process['timedOut'],
                            'dpmiProbeHex': files['DPMI.BIN'].hex() if protected else None})
        if protected:
            guest = audit.read(reader, audit.located(subprefix, 'inputs/success.exe'))
            for name, exit_code in [('dpmi-startup-exit-one', 1), ('dpmi-startup-no-host', 0)]:
                row = next(item for item in report['cells'] if item['case'] == name)
                fake_runner = row['runner']
                substitute = bytes.fromhex('4d5a25000100000002000001ffff000000100000000000001c00000000000000') + b'\xb8' + bytes((exit_code, 0x4c)) + b'\xcd\x21'
                audit.require(audit.read(reader, audit.located(subprefix, 'inputs/' + name + '.exe')) == substitute
                              and row['substituteHex'] == substitute.hex(), 'independent failing/no-op MZ installer')
                prep = audit.located(subprefix, name + '-preparation/')
                audit.require(audit.load_json(audit.read(reader, prep + 'preparation.json')) == fake_runner, 'retained substituted runner')
                audit.require(fake_runner['sourceRevision'] == revision and fake_runner['sourceTree'] == tree
                              and fake_runner['kind'] == 'dos386' and fake_runner['target'] == 'msdos386'
                              and fake_runner['programName'] == 'TEST.EXE' and fake_runner['sha256'] == runner['sha256'], 'substituted runner source/emulator')
                audit.require('dependencyReceipt' not in fake_runner and fake_runner['dependencyFiles'] == {}, 'substitution has no false provisioner identity')
                audit.verify(substitute, fake_runner['immutableFiles']['cwsdpmi'], 'substitute identity')
                for label in ('compiler', 'emulator', 'launcherSource', 'adapter', 'dpmiProbeSource'):
                    audit.require(fake_runner['immutableFiles'][label] == runner['immutableFiles'][label], 'unchanged substituted runner input: ' + label)
                for label, filename, data in [('configuration', 'dosbox.conf', audit.CONFIGURATION),
                                              ('launcher', 'RUNNER.COM', launcher), ('dpmiProbe', 'DPMIPRB.COM', probe)]:
                    audit.require(audit.read(reader, prep + filename) == data, 'substitution preserves compiled launcher/probe/configuration')
                    audit.verify(data, fake_runner['immutableFiles'][label], 'substitution input identity')
                for field in ('compileLauncher', 'compileDpmiProbe'):
                    audit.process_ok(fake_runner[field], 'substituted runner compilation')
                files, execution, process = control_files(reader, subprefix, name, row, fake_runner, guest, launcher, probe, fake=True)
                audit.process_ok(process, 'rejected DPMI startup host')
                audit.require(files['CWSDPMI.EXE'] == substitute and files['DPMIFAIL.TXT'] == b'FAILED\r\n'
                              and 'DPMIOK.TXT' not in files and 'RESULT.BIN' not in files
                              and 'STDOUT.TXT' not in files and 'STDERR.TXT' not in files, 'failed startup does not launch guest')
                if exit_code:
                    audit.require('DPMI.BIN' not in files, 'installer exit one prevents probe invocation')
                else:
                    audit.require(files['DPMI.BIN'] == b'\x87\x16\x00\x00', 'actual no-host INT 2Fh probe bytes')
                audit.require(execution['status'] == 'failed' and execution['errors'] and row['passed'] is True
                              and all(row['checks'].values()), 'startup rejection classification')
                records.append({'case': name, 'status': 'verified', 'substitute': audit.identity(substitute),
                                'guestNotLaunched': True, 'probeHex': files.get('DPMI.BIN', b'').hex()})
        stale = report['cells'][-1]
        audit.require(stale['execution']['status'] == 'failed' and stale['execution']['errors']
                      and 'command' not in stale['execution'] and 'runnerProcess' not in stale['execution']
                      and stale['passed'] is True and all(stale['checks'].values()), 'stale-directory refusal before launch')
        records.append({'case': 'stale-success-directory', 'status': 'verified', 'notLaunched': True,
                        'preservationEvidence': 'Original successful execution inventory still matches every retained success file.'})
        result['targets'][target] = {'cases': records, 'inventory': inventory(reader, subprefix, report)}
    result['verifiedRealControlCases'] = sum(len(row['cases']) for row in result['targets'].values())
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--controls', required=True, type=Path)
    parser.add_argument('--matrix', required=True, type=Path)
    parser.add_argument('--dependency-receipt', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    audit.require(not args.output.exists(), 'fresh control audit output required')
    args.output.mkdir(parents=True)
    report = {'source': args.revision, 'status': 'failed', 'errors': [],
              'verifier': audit.identity(Path(__file__).read_bytes())}
    try:
        sources = {path: audit.source_file(args.repo, args.revision, path) for path in audit.SOURCE_PATHS}
        tree = audit.git(args.repo, 'rev-parse', args.revision + '^{tree}').decode().strip()
        matrix = audit.load_json((args.matrix / 'qualification.json').read_bytes())
        audit.require(matrix['status'] == 'passed' and matrix['compilerSource']['revision'] == args.revision, 'matching matrix native identity')
        report['controls'] = audit_controls(audit.DirectoryArchive(args.controls), '', sources, args.revision, tree,
                                           args.dependency_receipt.read_bytes(), matrix['nativeIdentity'])
        report['status'] = 'passed'
        report['limits'] = ['Retained-byte audit, not new guest executions.',
                            '32 protocol groups retain their test receipt; all 16 real positive/rejection cases receive independent raw-byte checks.',
                            'The legacy Occam gate, including any failed attempts, remains a separate qualification.']
    except Exception as error:
        report['errors'].append(str(error))
    (args.output / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ('status', 'source', 'errors')}, indent=2))
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
