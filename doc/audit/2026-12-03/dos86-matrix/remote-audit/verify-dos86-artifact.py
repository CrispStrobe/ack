#!/usr/bin/env python3
"""Independently audit the source-bound full WASM artifact and retained DOS bytes.

This supplements the established package and matrix-membership verifiers. It
does not execute the production DOS result evaluator or re-run the compiler.
All three full browser reports are required; a partial archive cannot pass.
"""
import argparse
import ast
import collections
import hashlib
import importlib.util
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import zipfile

BASE = 'doc/audit/2026-12-02/runtime-archive-order/verify_artifact.py'
MEMBERSHIP = ('doc/audit/2026-12-02/runtime-archive-order/'
              'integrated-main-4c9ee7a2/wasm/verify-matrix-membership.py')
BASELINE = '4c9ee7a2d19df66f12568a034bdc3f3c14e91806'
CONFIG_NAMES = {'RESULT.BIN', 'RUN.BAT', 'RUNNER.COM', 'STDERR.TXT', 'STDOUT.TXT',
                'TEST.COM', 'dosbox.conf', 'host-process.json', 'host-stderr.bin', 'host-stdout.bin'}


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def identity(data):
    return {'bytes': len(data), 'sha256': digest(data)}


def verify(data, record, label):
    require(identity(data) == {key: record[key] for key in ('bytes', 'sha256')}, label + ': byte identity')


def load_json(data):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, 'duplicate JSON key: ' + key)
            result[key] = value
        return result
    return json.loads(data, object_pairs_hook=unique)


def git(repo, revision, path):
    return subprocess.check_output(['git', '-C', str(repo), 'show', revision + ':' + path], timeout=30)


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def prepare_helpers(repo, revision, output):
    """Only add the new import input and remove obsolete explanatory prose."""
    old = git(repo, revision, BASE)
    phrase = b'184 execution cells per full-matrix host remain explicitly not run.'
    require(old.count(phrase) == 1, 'review the prior verifier before adapting its stale count')
    adapted = old.replace(phrase, b'Execution exclusions are measured in each matrix summary.')
    (output / 'base-artifact-verifier.py').write_bytes(adapted)
    membership = git(repo, revision, MEMBERSHIP)
    needle = b"'scripts/test-wasm.py', 'scripts/test-wasm-targets.py'}"
    require(membership.count(needle) == 1, 'review the pinned source snapshot import inventory')
    newer = membership.replace(needle, b"'scripts/test-wasm.py', 'scripts/test-wasm-targets.py', 'scripts/dos_execution.py'}")
    (output / 'matrix-membership.py').write_bytes(newer)
    (output / 'original-matrix-membership.py').write_bytes(membership)
    return {'package': {'source': BASE, 'original': identity(old), 'adapted': identity(adapted),
                        'change': 'Replace one obsolete explanatory count; no qualification check changed.'},
            'membership': {'source': MEMBERSHIP, 'original': identity(membership), 'adapted': identity(newer),
                           'change': 'Include scripts/dos_execution.py in the pinned import snapshot.'}}


def expectations(helper, repo, revision):
    # Each source snapshot must import its own modules, never those of a prior snapshot.
    names = ('brickwright_provenance', 'dos_execution')
    previous = {name: sys.modules.pop(name, None) for name in names}
    try:
        return helper.source_expectations(repo, revision)
    finally:
        for name in names:
            sys.modules.pop(name, None)
            if previous[name] is not None:
                sys.modules[name] = previous[name]


def configuration(source):
    values = [node.value for node in ast.parse(source).body if isinstance(node, ast.Assign)
              and any(isinstance(target, ast.Name) and target.id == 'CONFIGURATION' for target in node.targets)]
    require(len(values) == 1, 'one source-pinned DOS configuration required')
    result = ast.literal_eval(values[0])
    require(isinstance(result, str), 'literal DOS configuration required')
    return result.encode()


def key(cell):
    return tuple(cell[name] for name in ('target', 'language', 'profile', 'id', 'optimize'))


def read(z, name):
    info = z.getinfo(name)
    require(not info.is_dir() and info.file_size <= 64 * 1024 * 1024, 'bounded file: ' + name)
    mode = stat.S_IFMT(info.external_attr >> 16)
    require(mode in (0, stat.S_IFREG), 'regular retained file: ' + name)
    return z.read(name)


def audit_dos_report(z, prefix, report, expected, source_files, revision, tree, provisioning):
    """Audit one full report, or a separately labelled local 24-cell control input."""
    cells = [cell for cell in expected['cells'] if cell['target'] == 'msdos86']
    require(len(cells) == 24 and len({key(cell) for cell in cells}) == 24, 'exact 24 pinned DOS86 cells')
    fixture_map = {row['id']: row for row in expected['fixtures']}
    require(report['status'] == 'passed', prefix + ': report did not pass')
    require(report['compilerSource']['revision'] == revision and report['compilerSource']['dirty'] is False
            and report['compilerSource']['changedPaths'] == [], prefix + ': clean compiler source')
    require(report['buildManifest']['source']['revision'] == revision
            and report['buildManifest']['source']['sourceTreeSha256'] == report['compilerSource']['sha256'],
            prefix + ': package/source identity')
    require(report['nativeIdentity'] == report['buildManifest']['native'], prefix + ': native build identity')
    for path, recorded_hash in report['harness'].items():
        require(path in source_files and digest(source_files[path]) == recorded_hash, 'pinned harness: ' + path)
    require({'scripts/test-wasm-targets.py', 'scripts/dos_execution.py', 'tests/occam/dos-runner.s'}
            <= set(report['harness']), 'DOS harness identities omitted')
    runner = report['runners']['msdos86']
    require(runner['status'] == 'available' and runner['kind'] == 'dos86' and runner['flavor'] == 'dosbox-x',
            'qualified DOSBox-X runner required')
    require(runner['sourceRevision'] == revision and runner['sourceTree'] == tree, 'runner source Git identity')
    require(load_json(read(z, prefix + '/dos-runner/preparation.json')) == runner, 'runner preparation receipt')
    immutable = runner['immutableFiles']
    for name, path in [('adapter', 'scripts/dos_execution.py'), ('launcherSource', 'tests/occam/dos-runner.s'),
                       ('dependencyManifest', 'tests/occam/dos-test-dependencies.json'),
                       ('dependencyFetcher', 'scripts/fetch-dos-test-deps.py')]:
        verify(source_files[path], immutable[name], 'runner ' + name)
        require(immutable[name]['path'].endswith('/' + path), 'runner source filename: ' + name)
    require(immutable['compiler']['sha256'] == report['nativeIdentity']['ackSha256'], 'launcher compiler identity')
    require(immutable['emulator']['sha256'] == runner['sha256'] == provisioning['dosboxSha256'], 'emulator identity')
    require(runner['command'] == [immutable['emulator']['path']], 'emulator command identity')
    version = runner['version']
    require(version['command'] == [immutable['emulator']['path'], '-version']
            and version['exitCode'] == provisioning['versionExitCode'] and version['timedOut'] is False
            and not version.get('error'), 'emulator version observation')
    require((bytes.fromhex(version['stdoutHex']) + bytes.fromhex(version['stderrHex'])).decode()
            == provisioning['version'], 'emulator version/provisioning agreement')
    require(runner['dependencyReceipt'] == provisioning, 'runner provisioning receipt')
    verify(read(z, 'wasm/dos-test-deps/provisioning.json'), immutable['dependencyReceipt'], 'retained provisioning')
    require(set(runner['dependencyFiles']) == set(provisioning['hostSharedLibrarySha256']), 'shared library membership')
    for name, record in runner['dependencyFiles'].items():
        require(record['sha256'] == provisioning['hostSharedLibrarySha256'][name], 'shared library receipt: ' + name)
    config = configuration(source_files['scripts/dos_execution.py'])
    require(read(z, prefix + '/dos-runner/dosbox.conf') == config == runner['configuration'].encode(), 'pinned configuration')
    verify(config, immutable['configuration'], 'configuration identity')
    launcher = read(z, prefix + '/dos-runner/RUNNER.COM')
    verify(launcher, immutable['launcher'], 'launcher bytes')
    compiled = runner['compileLauncher']
    require(compiled['exitCode'] == 0 and compiled['timedOut'] is False and not compiled.get('error'), 'launcher build')
    require(compiled['command'] == [immutable['compiler']['path'], '-mmsdos86', '-o',
                                   immutable['launcher']['path'], immutable['launcherSource']['path']], 'launcher build command')
    matrix_directory = PurePosixPath(immutable['configuration']['path']).parent.parent
    groups = {'native': report['nativeCells'], **{host: row['cells'] for host, row in report['engines'].items()}}
    expected_hosts = {'native', 'node', 'chromium'} if prefix.endswith('/chromium') else {'native', prefix.rsplit('/', 1)[-1]}
    require(set(groups) == expected_hosts, 'required report hosts')
    native_bytes, audited = {}, {}
    for host, rows in groups.items():
        selected = [row for row in rows if row['target'] == 'msdos86']
        require([key(row) for row in selected] == [key(cell) for cell in cells], host + ': DOS86 membership/order')
        records = []
        for row in selected:
            cell_key = key(row)
            artifact_path = row['artifact']['path']
            expected_path = host + '/msdos86/' + row['id'] + '-O' + str(row['optimize']) + '/program.com'
            require(artifact_path == expected_path, 'unique cell artifact path')
            program = read(z, prefix + '/' + artifact_path)
            verify(program, row['artifact'], 'matrix COM bytes')
            if host == 'native':
                native_bytes[cell_key] = program
            else:
                require(program == native_bytes[cell_key], 'actual hosted/native COM comparison')
            execution = row['execution']
            guest_prefix = prefix + '/' + str(PurePosixPath(artifact_path).parent) + '/dos-execution/'
            require(load_json(read(z, guest_prefix + 'execution.json')) == execution, 'embedded/retained execution receipt')
            require(load_json(read(z, prefix + '/' + str(PurePosixPath(artifact_path).parent) + '/execution.json')) == execution,
                    'matrix cell execution receipt')
            names = [name[len(guest_prefix):] for name in z.namelist() if name.startswith(guest_prefix) and not name.endswith('/')]
            require(set(names) == CONFIG_NAMES | {'execution.json'} and len(names) == len(set(names)), 'exact DOS file membership')
            require(len({name.upper() for name in names}) == len(names), 'no DOS case aliases')
            files = {name: read(z, guest_prefix + name) for name in names if name != 'execution.json'}
            require({name: identity(data) for name, data in files.items()} == execution['files'], 'retained DOS file inventory')
            expected_output = fixture_map[row['id']]['expectedOutput'].encode()
            require(files['RESULT.BIN'] == b'\x00\x00', 'actual DOS termination word')
            require(files['STDOUT.TXT'].replace(b'\r\n', b'\n') == expected_output, 'actual exact source-pinned stdout')
            require(files['STDERR.TXT'] == b'', 'actual empty DOS stderr')
            require(files['TEST.COM'] == program and files['RUNNER.COM'] == launcher and files['dosbox.conf'] == config,
                    'unchanged program/launcher/configuration copies')
            require(files['RUN.BAT'] == b'@echo off\r\nRUNNER.COM\r\nexit\r\n', 'launcher batch contract')
            process = load_json(files['host-process.json'])
            require(process == execution['runnerProcess'], 'retained host process receipt')
            require(process['exitCode'] == 0 and process['timedOut'] is False and not process.get('error'), 'bounded successful host')
            require(files['host-stdout.bin'] == bytes.fromhex(process['stdoutHex'])
                    and files['host-stderr.bin'] == bytes.fromhex(process['stderrHex']), 'host raw output logs')
            require(execution['status'] == 'passed' and execution['errors'] == []
                    and execution['exitCode'] == 0 and execution['timedOut'] is False, 'execution receipt success')
            require(execution['dosResultHex'] == execution['expectedDosResultHex'] == '0000', 'recorded guest result')
            require(execution['stdoutHex'] == files['STDOUT.TXT'].hex() and execution['stderrHex'] == '', 'recorded guest output')
            require(execution['expectedOutput'].encode() == execution['normalizedOutput'].encode() == expected_output
                    and execution['expectedOutputHex'] == expected_output.hex(), 'source-pinned output receipt')
            require(execution['normalization'] == 'CRLF to LF only' and execution['guestExitStatusAvailable'] is True
                    and execution['expectedExitCode'] == 0, 'strict guest contract')
            require(execution['launcherSha256'] == digest(launcher) and execution['configurationSha256'] == digest(config)
                    and execution['emulatorSha256'] == runner['sha256'], 'execution dependency identity')
            require(execution['artifact'] == dict(row['artifact'], path=str(matrix_directory / artifact_path)), 'executed original identity')
            execution_directory = matrix_directory / PurePosixPath(artifact_path).parent / 'dos-execution'
            for name in ('TEST.COM', 'RUNNER.COM', 'dosbox.conf', 'RUN.BAT'):
                require(execution['inputFiles'][name] == dict(identity(files[name]), path=str(execution_directory / name)), 'input copy identity')
            command = [*runner['command'], '-fastlaunch', '-conf', str(execution_directory / 'dosbox.conf'),
                       '-c', 'mount c "' + str(execution_directory) + '"', '-c', 'c:', '-c', 'RUN.BAT']
            require(process['command'] == execution['command'] == command, 'actual DOS launch command')
            require(process['timeoutSeconds'] == execution['timeoutSeconds'] == report['timeoutSeconds'], 'bounded execution setting')
            records.append({'cell': list(cell_key), 'artifact': identity(program), 'stdout': identity(files['STDOUT.TXT']),
                            'dosResultHex': '0000', 'retainedFiles': len(files), 'executionReceiptSha256': digest(read(z, guest_prefix + 'execution.json'))})
        audited[host] = records
    return {'report': prefix + '/qualification.json', 'groups': audited, 'launcher': identity(launcher),
            'configuration': identity(config), 'emulatorSha256': runner['sha256'], 'nativeBytes': native_bytes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--baseline', default=BASELINE)
    parser.add_argument('--artifact', required=True, type=Path)
    parser.add_argument('--artifact-sha256', required=True)
    parser.add_argument('--artifact-bytes', required=True, type=int)
    parser.add_argument('--artifact-id', required=True, type=int)
    parser.add_argument('--workflow-run', required=True, type=int)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    require(all(re.fullmatch(r'[0-9a-f]{40}', value) for value in (args.revision, args.baseline)), 'full Git revisions required')
    require(re.fullmatch(r'[0-9a-f]{64}', args.artifact_sha256), 'external artifact SHA256 required')
    require(args.artifact_bytes > 0 and args.artifact_id > 0 and args.workflow_run > 0, 'positive artifact identity fields')
    args.repo, args.artifact, args.output = args.repo.resolve(), args.artifact.resolve(), args.output.resolve()
    require(not args.output.exists(), 'use a fresh audit output directory')
    args.output.mkdir(parents=True)
    summary = {'status': 'failed', 'source': args.revision, 'baselineFixtureSource': args.baseline,
               'artifact': {'id': args.artifact_id, 'bytes': args.artifact_bytes, 'sha256': args.artifact_sha256},
               'workflowRun': args.workflow_run, 'errors': []}
    try:
        with args.artifact.open('rb') as stream:
            actual_hash = hashlib.file_digest(stream, 'sha256').hexdigest()
        require(args.artifact.stat().st_size == args.artifact_bytes and actual_hash == args.artifact_sha256, 'outer ZIP identity from external metadata')
        adaptations = prepare_helpers(args.repo, args.revision, args.output)
        summary['verifierAdaptations'] = adaptations
        member_helper = module(args.output / 'matrix-membership.py', 'dos_audit_membership')
        previous_helper = module(args.output / 'original-matrix-membership.py', 'dos_audit_original_membership')
        expected = expectations(member_helper, args.repo, args.revision)
        baseline = expectations(previous_helper, args.repo, args.baseline)
        require(expected['fixtures'] == baseline['fixtures'], 'unchanged fixture source bytes and output literals')
        require(expected['cells'] == baseline['cells'] and len(expected['cells']) == 592, 'unchanged 592 matrix identities')
        summary['unchangedFixtureInputs'] = {name: row for name, row in expected['inputs'].items() if name.startswith('tests/')}
        source_paths = {'scripts/dos_execution.py', 'scripts/test-wasm-targets.py', 'tests/occam/dos-runner.s',
                        'tests/occam/dos-test-dependencies.json', 'scripts/fetch-dos-test-deps.py',
                        'tests/wasm/target-contract.mjs', 'tests/wasm/target-node.mjs'}
        source_files = {name: git(args.repo, args.revision, name) for name in source_paths}
        tree = subprocess.check_output(['git', '-C', str(args.repo), 'rev-parse', args.revision + '^{tree}'], text=True, timeout=30).strip()
        summary['sourceFiles'] = {name: identity(data) for name, data in source_files.items()}
        with zipfile.ZipFile(args.artifact) as z:
            names = z.namelist()
            require(len(names) < 100000 and len(names) == len(set(names)), 'bounded unique outer ZIP membership')
            require(sum(row.file_size for row in z.infolist()) < 4 * 1024 ** 3, 'bounded uncompressed artifact')
            require(all(not name.startswith('/') and '..' not in PurePosixPath(name).parts and '\\' not in name for name in names), 'safe ZIP member paths')
            require(z.testzip() is None, 'outer ZIP CRCs')
            provisioning = load_json(read(z, 'wasm/dos-test-deps/provisioning.json'))
            manifest = load_json(source_files['tests/occam/dos-test-dependencies.json'])
            require(provisioning['manifestSha256'] == digest(source_files['tests/occam/dos-test-dependencies.json']), 'source-pinned DOS dependency manifest')
            archives = {row['url'].rsplit('/', 1)[-1]: row['SHA256'] for row in manifest['debianPackages']}
            archives[manifest['cwsdpmi']['url'].rsplit('/', 1)[-1]] = manifest['cwsdpmi']['sha256']
            require(provisioning['archives'] == archives, 'source-pinned external archive identities')
            require(provisioning['headlessDosProbe'] == {'exitCode': 0, 'outputHex': b'DOS-DEPENDENCIES-OK\r\n'.hex()}, 'dependency headless probe')
            results, reference = [], None
            for browser in ('chromium', 'firefox', 'webkit'):
                prefix = 'wasm/targets/' + browser
                report = load_json(read(z, prefix + '/qualification.json'))
                require(report['buildManifest'] == load_json(read(z, 'wasm/package/manifest.json')),
                        'matrix/native identities bound to actual retained package manifest')
                result = audit_dos_report(z, prefix, report, expected, source_files, args.revision, tree, provisioning)
                native_bytes = result.pop('nativeBytes')
                require(reference is None or native_bytes == reference, 'native DOS bytes across repeated matrices')
                reference = native_bytes
                for host, rows in {'native': report['nativeCells'], **{host: row['cells'] for host, row in report['engines'].items()}}.items():
                    counts = collections.Counter(row['execution']['status'] for row in rows)
                    require(len(rows) == 592 and counts == {'passed': 432, 'not-run': 160}, 'observed full matrix execution totals')
                    observed = report['summary'][host]
                    require(observed['cells'] == observed['compiled'] == 592 and observed['executionsPassed'] == 432
                            and observed['executionsNotRun'] == 160 and observed['executionsFailed'] == 0, 'full summary totals')
                    require(observed['nativeByteMatches'] == (0 if host == 'native' else 592), 'full comparison counts')
                result['fullMatrixSummary'] = report['summary']
                results.append(result)
            summary['dos86Matrices'] = results
        summary['membership'] = member_helper.verify_reports(args.artifact, args.revision, expected)
        command = [sys.executable, str(args.output / 'base-artifact-verifier.py'), '--repo', str(args.repo),
                   '--artifact', str(args.artifact), '--output', str(args.output / 'package-audit'), '--revision', args.revision,
                   '--artifact-sha256', args.artifact_sha256, '--artifact-bytes', str(args.artifact_bytes),
                   '--artifact-id', str(args.artifact_id), '--workflow-run', str(args.workflow_run)]
        with (args.output / 'package-audit.log').open('w') as log:
            completed = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, timeout=600)
        require(completed.returncode == 0, 'established full package/retained-artifact audit failed; see package-audit.log')
        summary['packageAudit'] = load_json((args.output / 'package-audit/summary.json').read_bytes())
        require(summary['packageAudit']['status'] == 'passed', 'completed package audit required')
        summary['status'] = 'passed'
        summary['limits'] = ['Retained-byte audit; no new compiler, emulator or browser executions.',
                             'Fixture bytes/output literals checked against pinned Git; not language-wide conformance.',
                             'External emulator/shared-library hashes recorded in source-bound receipts; those external binaries are not retained in the artifact.',
                             '160 cells per full host remain explicitly unexecuted; no DOS386 promotion.',
                             'Compiler output produced in browsers executes in native DOSBox; this is not browser-side DOS execution.']
    except Exception as error:
        summary['errors'].append(str(error))
    (args.output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps({key: summary.get(key) for key in ('status', 'source', 'artifact', 'errors')}, indent=2))
    return 0 if summary['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
