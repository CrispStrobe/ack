#!/usr/bin/env python3
"""Independently audit source-bound DOS86/DOS386 matrix and retained guest bytes.

Local mode checks explicitly selected matrix directories and a matching package,
build receipt and native staging. Full mode requires an independently identified
Actions ZIP and all three full browser reports, then replays the established
package/EM-regeneration audit. Neither mode imports the production DOS evaluator.
Only the unchanged, source-pinned fixture constructors are executed.
"""
import argparse
import ast
import base64
import collections
import gzip
import hashlib
import importlib.util
import io
import json
import math
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile
import types
import zipfile

BASE_AUDITOR = 'doc/audit/2026-12-02/runtime-archive-order/verify_artifact.py'
DEFAULT_BASELINE = '5c3d21e91a821032a0a7f1e466c75d4f1248a9a7'
DOS_TARGETS = ('msdos86', 'msdos386')
DOS_COUNTS = {'msdos86': 24, 'msdos386': 28}
EXCLUDED_TARGETS = {'minix68k', 'osx386', 'osxppc', 'pdpv7', 'rpi'}
CONFIGURATION = (b'[sdl]\nfullscreen=false\noutput=surface\n[cpu]\ncore=normal\ncycles=max\n'
                 b'[mixer]\nnosound=true\n[midi]\nmididevice=none\n'
                 b'[dos]\nxms=true\nems=true\numb=true\n')
DOS_BATCH = b'@echo off\r\nRUNNER.COM\r\nexit\r\n'
DPMI_BATCH = (b'@echo off\r\nCWSDPMI -p -s- > DPMIOUT.TXT\r\n'
              b'if errorlevel 1 goto dpmi_failed\r\n'
              b'DPMIPRB.COM\r\nif errorlevel 1 goto dpmi_failed\r\n'
              b'echo READY>DPMIOK.TXT\r\nRUNNER.COM\r\ngoto done\r\n'
              b':dpmi_failed\r\necho FAILED>DPMIFAIL.TXT\r\n:done\r\nexit\r\n')
COMMON_FILES = {'RESULT.BIN', 'RUN.BAT', 'RUNNER.COM', 'STDERR.TXT', 'STDOUT.TXT',
                'dosbox.conf', 'host-process.json', 'host-stderr.bin', 'host-stdout.bin'}
DPMI_FILES = {'CWSDPMI.EXE', 'DPMIPRB.COM', 'DPMI.BIN', 'DPMIOK.TXT', 'DPMIOUT.TXT'}
SOURCE_PATHS = {'scripts/dos_execution.py', 'scripts/test-wasm-targets.py',
                'tests/occam/dos-runner.s', 'tests/wasm/dos-dpmi-probe.s',
                'tests/occam/dos-test-dependencies.json', 'scripts/fetch-dos-test-deps.py',
                'tests/wasm/target-contract.mjs', 'tests/wasm/target-node.mjs',
                'tests/wasm/dos-execution.py', 'tests/wasm/dos386-control.s'}


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def identity(data):
    return {'bytes': len(data), 'sha256': digest(data)}


def verify(data, expected, label):
    require(identity(data) == {key: expected[key] for key in ('bytes', 'sha256')}, label + ': byte identity')


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def load_json(data):
    def unique(pairs):
        value = {}
        for key, entry in pairs:
            require(key not in value, 'duplicate JSON key: ' + key)
            value[key] = entry
        return value
    return json.loads(data, object_pairs_hook=unique)


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args], timeout=60)


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def source_file(repo, revision, path):
    return git(repo, 'show', revision + ':' + path)


def literal_assignment(source, name):
    values = [node.value for node in ast.parse(source).body if isinstance(node, ast.Assign)
              and any(isinstance(target, ast.Name) and target.id == name for target in node.targets)]
    require(len(values) == 1, 'one source-pinned assignment required: ' + name)
    return ast.literal_eval(values[0])


def function_text(source, name):
    parsed = ast.parse(source)
    nodes = [node for node in parsed.body if isinstance(node, ast.FunctionDef) and node.name == name]
    require(len(nodes) == 1, 'one source-pinned fixture constructor required: ' + name)
    node = nodes[0]
    return '\n'.join(source.decode().splitlines()[node.lineno - 1:node.end_lineno])


def source_expectations(repo, revision, baseline):
    """Use Git fixtures and literal catalog, never import the production gate."""
    base_script = source_file(repo, revision, 'scripts/test-wasm.py')
    matrix_script = source_file(repo, revision, 'scripts/test-wasm-targets.py')
    require(function_text(base_script, 'cases') == function_text(source_file(repo, baseline, 'scripts/test-wasm.py'), 'cases'),
            'cases() constructor changed from delivered baseline')
    require(function_text(matrix_script, 'fixtures') == function_text(source_file(repo, baseline, 'scripts/test-wasm-targets.py'), 'fixtures'),
            'fixtures() constructor changed from delivered baseline')
    catalog_bytes = source_file(repo, revision, 'wasm/targets.json')
    require(catalog_bytes == source_file(repo, baseline, 'wasm/targets.json'), 'target catalog changed from delivered baseline')
    catalog = load_json(catalog_bytes)
    require(catalog['schemaVersion'] == 1 and catalog['defaultTarget'] == 'cpm', 'catalog schema')
    targets = {name: catalog['targets'][name] for name in sorted(catalog['targets'])}
    entries = []
    maintained = set()
    prefixes = ('tests/wasm/', 'tests/smallboard-runtime/', 'tests/fortran/', 'tests/occam/',
                'tests/occam-i51/', 'tests/a68-bootstrap/')
    for row in git(repo, 'ls-tree', '-r', '-z', revision).split(b'\0'):
        if not row:
            continue
        metadata, raw_path = row.split(b'\t', 1)
        mode, kind, oid = metadata.decode().split()
        path = raw_path.decode()
        if re.fullmatch(r'plat/[^/]+/build.py', path):
            maintained.add(path.split('/')[1])
        if path.startswith(prefixes):
            require(kind == 'blob' and mode in ('100644', '100755'), 'regular fixture snapshot input')
            entries.append((path, oid))
    require(set(targets) == maintained and len(targets) == 23, 'complete maintained platform catalog')
    with tempfile.TemporaryDirectory(prefix='ack-pinned-dos-fixtures-') as name:
        root = Path(name)
        records = {}
        process = subprocess.Popen(['git', '-C', str(repo), 'cat-file', '--batch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        try:
            for path, oid in entries:
                process.stdin.write((oid + '\n').encode()); process.stdin.flush()
                header = process.stdout.readline().split()
                require(header[:2] == [oid.encode(), b'blob'], 'snapshot object identity')
                data = process.stdout.read(int(header[2]))
                require(process.stdout.read(1) == b'\n', 'snapshot object framing')
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                records[path] = identity(data)
        finally:
            process.stdin.close(); process.wait(timeout=30)
        observed = set()
        original_read_text, original_read_bytes = Path.read_text, Path.read_bytes
        def note(path):
            relative = path.resolve().relative_to(root).as_posix()
            observed.add(relative)
        def read_text(path, *args, **kwargs):
            note(path); return original_read_text(path, *args, **kwargs)
        def read_bytes(path):
            note(path); return original_read_bytes(path)
        namespace = {'ROOT': root, 'FIXTURES': root / 'tests/wasm', 'Path': Path,
                     'hashlib': hashlib, 'sha256': lambda path: digest(path.read_bytes()), 'require': require}
        try:
            Path.read_text, Path.read_bytes = read_text, read_bytes
            exec(compile(function_text(base_script, 'cases'), '<pinned cases>', 'exec'), namespace)
            namespace['BASE'] = types.SimpleNamespace(cases=namespace['cases'])
            exec(compile(function_text(matrix_script, 'fixtures'), '<pinned fixtures>', 'exec'), namespace)
            fixtures = namespace['fixtures']()
        finally:
            Path.read_text, Path.read_bytes = original_read_text, original_read_bytes
        for path in observed:
            require(identity(source_file(repo, baseline, path)) == records[path], 'fixture input changed: ' + path)
    require(len({row['id'] for row in fixtures}) == len(fixtures), 'unique fixture identities')
    cells = []
    for target, detail in targets.items():
        require(detail['optimization'] == [0, 1], 'both pinned optimization levels')
        for language in detail['languages']:
            profile = detail.get('languageProfiles', {}).get(language, 'console')
            selected = [row for row in fixtures if (row['language'], row['profile']) == (language, profile)]
            require(len(selected) == 2, 'two fixtures per language/profile')
            for fixture in selected:
                for optimize in detail['optimization']:
                    cells.append({'target': target, 'language': language, 'profile': profile,
                                  'id': fixture['id'], 'optimize': optimize,
                                  'filename': 'program' + detail['extension'], 'maxArtifactBytes': detail['maxArtifactBytes']})
    require(len(cells) == 592, 'complete unchanged 592-cell catalog')
    require({target: sum(cell['target'] == target for cell in cells) for target in DOS_TARGETS} == DOS_COUNTS,
            '24 DOS86 and 28 DOS386 cells required')
    return {'targets': targets, 'fixtures': fixtures, 'cells': cells,
            'fixtureInputs': {path: records[path] for path in sorted(observed)},
            'constructorsUnchanged': True, 'baseline': baseline,
            'catalog': identity(catalog_bytes)}


def safe_path(name):
    require(isinstance(name, str) and name and not name.startswith('/') and '\\' not in name
            and all(part not in ('', '.', '..') for part in name.split('/')), 'unsafe retained path: ' + str(name))


class DirectoryArchive:
    """The same byte reader for an explicitly selected local matrix directory."""
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.names = []
        for path in sorted(self.root.rglob('*')):
            require(not path.is_symlink(), 'retained directory contains symlink: ' + str(path))
            if path.is_file():
                self.names.append(path.relative_to(self.root).as_posix())
            else:
                require(path.is_dir(), 'retained directory has nonregular entry')
    def namelist(self):
        return self.names
    def getinfo(self, name):
        safe_path(name)
        require(name in self.names, 'missing retained file: ' + name)
        path = self.root / name
        require(path.is_file() and not path.is_symlink(), 'retained file replaced: ' + name)
        return types.SimpleNamespace(is_dir=lambda: False, file_size=path.stat().st_size, external_attr=stat.S_IFREG << 16)
    def read(self, name):
        self.getinfo(name)
        return (self.root / name).read_bytes()


class MemoryArchive:
    """Controlled copies of real evidence for independent auditor regressions."""
    def __init__(self, files):
        self.files = files
    def namelist(self):
        return list(self.files)
    def getinfo(self, name):
        safe_path(name)
        data = self.files[name]
        return types.SimpleNamespace(is_dir=lambda: False, file_size=len(data), external_attr=stat.S_IFREG << 16)
    def read(self, name):
        return self.files[name]


def read(archive, name):
    safe_path(name)
    info = archive.getinfo(name)
    require(not info.is_dir() and info.file_size <= 96 * 1024 * 1024, 'bounded retained file: ' + name)
    require(stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG), 'regular retained file: ' + name)
    return archive.read(name)


def located(prefix, name):
    return prefix + '/' + name if prefix else name


def process_ok(process, label):
    require(process['exitCode'] == 0 and process['timedOut'] is False and not process.get('error'), label + ': bounded process success')
    require(type(process['timeoutSeconds']) in (int, float) and math.isfinite(process['timeoutSeconds'])
            and process['timeoutSeconds'] > 0, label + ': positive finite timeout')


def key(cell):
    return tuple(cell[name] for name in ('target', 'language', 'profile', 'id', 'optimize'))


def verify_provisioning(provisioning_bytes, sources):
    provisioning = load_json(provisioning_bytes)
    manifest = load_json(sources['tests/occam/dos-test-dependencies.json'])
    require(provisioning['manifestSha256'] == digest(sources['tests/occam/dos-test-dependencies.json']), 'source-pinned DOS dependency manifest')
    archives = {row['url'].rsplit('/', 1)[-1]: row['SHA256'] for row in manifest['debianPackages']}
    archives[manifest['cwsdpmi']['url'].rsplit('/', 1)[-1]] = manifest['cwsdpmi']['sha256']
    require(provisioning['archives'] == archives, 'source-pinned external archive identities')
    require(provisioning['headlessDosProbe'] == {'exitCode': 0, 'outputHex': b'DOS-DEPENDENCIES-OK\r\n'.hex()}, 'dependency headless probe')
    for field in ('dosboxSha256', 'cwsdpmiSha256'):
        require(re.fullmatch(r'[0-9a-f]{64}', provisioning[field]), 'dependency digest: ' + field)
    return provisioning


def audit_runner(archive, prefix, report, target, sources, revision, tree, provisioning_bytes, preparation=None):
    runner = report['runners'][target]
    protected = target == 'msdos386'
    kind, program = ('dos386', 'TEST.EXE') if protected else ('dos86', 'TEST.COM')
    preparation = preparation or ('dos386-runner' if protected else 'dos-runner')
    require(runner['status'] == 'available' and runner['kind'] == kind and runner['target'] == target
            and runner['programName'] == program and runner['flavor'] == 'dosbox-x', target + ': qualified DOSBox-X runner')
    require(runner['sourceRevision'] == revision and runner['sourceTree'] == tree, target + ': runner Git source identity')
    require(load_json(read(archive, located(prefix, preparation + '/preparation.json'))) == runner, target + ': retained preparation')
    immutable = runner['immutableFiles']
    source_keys = {'adapter': 'scripts/dos_execution.py', 'launcherSource': 'tests/occam/dos-runner.s',
                   'dependencyManifest': 'tests/occam/dos-test-dependencies.json', 'dependencyFetcher': 'scripts/fetch-dos-test-deps.py'}
    if protected:
        source_keys['dpmiProbeSource'] = 'tests/wasm/dos-dpmi-probe.s'
    for name, path in source_keys.items():
        verify(sources[path], immutable[name], 'runner ' + name)
        require(immutable[name]['path'].endswith('/' + path), 'runner source filename: ' + name)
    provisioning = verify_provisioning(provisioning_bytes, sources)
    verify(provisioning_bytes, immutable['dependencyReceipt'], 'retained provisioning bytes')
    require(runner['dependencyReceipt'] == provisioning, 'runner provisioning receipt')
    require(immutable['compiler']['sha256'] == report['nativeIdentity']['ackSha256'], 'launcher compiler identity')
    require(immutable['emulator']['sha256'] == runner['sha256'] == provisioning['dosboxSha256'], 'emulator identity')
    require(runner['command'] == [immutable['emulator']['path']], 'emulator command identity')
    require(runner['normalizeCRLF'] is True and runner['guestExitStatusUnavailable'] is False, 'runner guest-status contract')
    version = runner['version']
    require(version['command'] == [immutable['emulator']['path'], '-version']
            and version['exitCode'] == provisioning['versionExitCode'] and version['timedOut'] is False
            and not version.get('error'), 'emulator version observation')
    require((bytes.fromhex(version['stdoutHex']) + bytes.fromhex(version['stderrHex'])).decode() == provisioning['version'],
            'emulator version/provisioning agreement')
    require(set(runner['dependencyFiles']) == set(provisioning['hostSharedLibrarySha256']), 'shared library membership')
    for name, record in runner['dependencyFiles'].items():
        require(record['sha256'] == provisioning['hostSharedLibrarySha256'][name], 'shared-library receipt: ' + name)
    require(literal_assignment(sources['scripts/dos_execution.py'], 'CONFIGURATION').encode() == CONFIGURATION,
            'reviewed DOS configuration is unchanged')
    require(read(archive, located(prefix, preparation + '/dosbox.conf')) == CONFIGURATION == runner['configuration'].encode(),
            'retained/source configuration agreement')
    verify(CONFIGURATION, immutable['configuration'], 'configuration identity')
    launcher = read(archive, located(prefix, preparation + '/RUNNER.COM'))
    verify(launcher, immutable['launcher'], 'launcher bytes')
    command = [immutable['compiler']['path'], '-mmsdos86', '-o', immutable['launcher']['path']]
    if protected:
        command.append('-DTARGET386=1')
    command.append(immutable['launcherSource']['path'])
    process_ok(runner['compileLauncher'], 'launcher compilation')
    require(runner['compileLauncher']['command'] == command, 'launcher compilation command')
    result = {'runner': runner, 'launcher': launcher, 'programName': program,
              'matrixDirectory': PurePosixPath(immutable['configuration']['path']).parent.parent}
    if protected:
        require(immutable['cwsdpmi']['sha256'] == provisioning['cwsdpmiSha256'], 'CWSDPMI/provisioning identity')
        probe = read(archive, located(prefix, preparation + '/DPMIPRB.COM'))
        verify(probe, immutable['dpmiProbe'], 'DPMI probe bytes')
        process_ok(runner['compileDpmiProbe'], 'DPMI probe compilation')
        require(runner['compileDpmiProbe']['command'] == [immutable['compiler']['path'], '-mmsdos86', '-o',
                immutable['dpmiProbe']['path'], immutable['dpmiProbeSource']['path']], 'DPMI probe compilation command')
        result['dpmiProbe'] = probe
    return result


def audit_dos_cell(archive, prefix, row, expected_output, prepared, report):
    target, execution = row['target'], row['execution']
    protected = target == 'msdos386'
    runner, launcher = prepared['runner'], prepared['launcher']
    immutable, program_name = runner['immutableFiles'], prepared['programName']
    artifact_path = row['artifact']['path']
    program = read(archive, located(prefix, artifact_path))
    verify(program, row['artifact'], 'matrix executable bytes')
    relative_cell = str(PurePosixPath(artifact_path).parent)
    guest_prefix = located(prefix, relative_cell + '/dos-execution') + '/'
    require(load_json(read(archive, guest_prefix + 'execution.json')) == execution, 'retained DOS execution receipt')
    require(load_json(read(archive, located(prefix, relative_cell + '/execution.json'))) == execution, 'matrix cell execution receipt')
    names = [name[len(guest_prefix):] for name in archive.namelist() if name.startswith(guest_prefix) and not name.endswith('/')]
    expected_names = COMMON_FILES | {program_name} | (DPMI_FILES if protected else set())
    require(set(names) == expected_names | {'execution.json'} and len(names) == len(set(names)), 'exact DOS file membership')
    require(len({name.upper() for name in names}) == len(names), 'unambiguous DOS case aliases')
    files = {name: read(archive, guest_prefix + name) for name in expected_names}
    require({name: identity(data) for name, data in files.items()} == execution['files'], 'retained DOS file inventory')
    require(files['RESULT.BIN'] == b'\x00\x00', 'actual DOS termination word')
    expected = expected_output.encode()
    require(files['STDOUT.TXT'].replace(b'\r\n', b'\n') == expected, 'actual exact source-pinned stdout')
    require(files['STDERR.TXT'] == b'', 'actual empty DOS stderr')
    require(files[program_name] == program and files['RUNNER.COM'] == launcher and files['dosbox.conf'] == CONFIGURATION,
            'unchanged program/launcher/configuration copies')
    require(files['RUN.BAT'] == (DPMI_BATCH if protected else DOS_BATCH), 'independent launcher batch contract')
    process = load_json(files['host-process.json'])
    require(process == execution['runnerProcess'], 'retained host process receipt')
    process_ok(process, 'DOS host execution')
    require(files['host-stdout.bin'] == bytes.fromhex(process['stdoutHex'])
            and files['host-stderr.bin'] == bytes.fromhex(process['stderrHex']), 'host raw output logs')
    require(execution['status'] == 'passed' and execution['errors'] == [] and execution['exitCode'] == 0
            and execution['timedOut'] is False and execution['runner'] == runner['kind']
            and execution['target'] == target, 'execution receipt success and target')
    require(execution['dosResultHex'] == execution['expectedDosResultHex'] == '0000', 'recorded guest result')
    require(execution['stdoutHex'] == files['STDOUT.TXT'].hex() and execution['stderrHex'] == ''
            and execution['stdout'] == files['STDOUT.TXT'].decode() and execution['stderr'] == '', 'recorded guest output')
    require(execution['expectedOutput'].encode() == execution['normalizedOutput'].encode() == expected
            and execution['expectedOutputHex'] == expected.hex(), 'source-pinned output receipt')
    require(execution['normalization'] == 'CRLF to LF only' and execution['guestExitStatusAvailable'] is True
            and execution['expectedExitCode'] == 0, 'strict guest contract')
    require(execution['launcherSha256'] == digest(launcher) and execution['configurationSha256'] == digest(CONFIGURATION)
            and execution['emulatorSha256'] == runner['sha256'], 'execution dependency identity')
    matrix_directory = prepared['matrixDirectory']
    require(execution['artifact'] == dict(row['artifact'], path=str(matrix_directory / artifact_path)), 'executed original identity')
    execution_directory = matrix_directory / relative_cell / 'dos-execution'
    input_names = {program_name, 'RUNNER.COM', 'dosbox.conf', 'RUN.BAT'}
    if protected:
        input_names |= {'CWSDPMI.EXE', 'DPMIPRB.COM'}
    require(set(execution['inputFiles']) == input_names, 'complete DOS input-copy membership')
    for name in input_names:
        require(execution['inputFiles'][name] == dict(identity(files[name]), path=str(execution_directory / name)), 'input copy identity')
    command = [*runner['command'], '-fastlaunch', '-conf', str(execution_directory / 'dosbox.conf'),
               '-c', 'mount c "' + str(execution_directory) + '"', '-c', 'c:', '-c', 'RUN.BAT']
    require(process['command'] == execution['command'] == command, 'actual DOS launch command')
    require(process['timeoutSeconds'] == execution['timeoutSeconds'] == report['timeoutSeconds'], 'bounded execution setting')
    if protected:
        verify(files['CWSDPMI.EXE'], immutable['cwsdpmi'], 'actual CWSDPMI executable copy')
        require(files['DPMIPRB.COM'] == prepared['dpmiProbe'], 'actual DPMI probe copy')
        require(execution['cwsdpmiSha256'] == digest(files['CWSDPMI.EXE'])
                and execution['dpmiProbeSha256'] == digest(files['DPMIPRB.COM']), 'execution DPMI dependency identity')
        require(files['DPMIOK.TXT'] == b'READY\r\n' and 'DPMIFAIL.TXT' not in files, 'actual DPMI startup marker')
        probe = files['DPMI.BIN']
        require(len(probe) == 4 and probe[:2] == b'\x00\x00' and int.from_bytes(probe[2:], 'little') & 1,
                'actual installed 32-bit DPMI host proof')
        require(execution['dpmiStartup'] == {'markerHex': files['DPMIOK.TXT'].hex(), 'probeHex': probe.hex(),
                'stdoutHex': files['DPMIOUT.TXT'].hex(), 'failureMarkerPresent': False}, 'recorded DPMI startup proof')
    return {'cell': list(key(row)), 'artifact': identity(program), 'stdout': identity(files['STDOUT.TXT']),
            'dosResultHex': '0000', 'retainedFiles': len(files),
            'dpmiProbeHex': files['DPMI.BIN'].hex() if protected else None,
            'executionReceiptSha256': digest(read(archive, guest_prefix + 'execution.json'))}


def audit_matrix(archive, prefix, report, expected, sources, revision, tree, provisioning_bytes,
                 targets, hosts, manifest, manifest_info=None):
    require(set(DOS_TARGETS) <= set(targets), 'both DOS targets required in this scoped audit')
    require(report['status'] == 'passed', 'matrix report status')
    require(report['compilerSource']['revision'] == revision and report['compilerSource']['dirty'] is False
            and report['compilerSource']['changedPaths'] == [], 'clean matrix compiler source')
    require(report['buildManifest'] == manifest and manifest['source']['revision'] == revision
            and manifest['source']['sourceTreeSha256'] == report['compilerSource']['sha256'], 'actual package/source identity')
    require(report['nativeIdentity'] == manifest['native'], 'native build identity')
    native_files = report['nativeToolchain']['files']
    require(report['nativeToolchain']['sha256'] == digest(canonical(native_files)) == manifest['native']['toolchainSha256']
            and report['nativeToolchain']['fileCount'] == len(native_files) == manifest['native']['toolchainFileCount'],
            'complete matrix native staging inventory identity')
    if manifest_info is not None:
        package_files = sorted([*manifest['files'], {'path': 'manifest.json', **manifest_info}], key=lambda row: row['path'])
        require(report['package'] == {'sha256': digest(canonical(package_files)), 'files': package_files},
                'matrix package inventory matches actual package bytes')
    harness = literal_assignment(sources['scripts/test-wasm-targets.py'], 'HARNESS')
    require(set(harness) <= set(sources), 'known pinned harness source inventory')
    require(report['harness'] == {path: digest(sources[path]) for path in harness}, 'complete source-pinned harness identities')
    selected = [row for target in targets for row in expected['cells'] if row['target'] == target]
    cases_bytes = read(archive, located(prefix, 'cases.json'))
    cases = load_json(cases_bytes)
    require(cases['targets'] == targets and cases['cells'] == selected and cases['fixtures'] == expected['fixtures'],
            'complete ordered source-derived matrix/fixture membership')
    require(cases['capabilities'] == manifest['capabilities'], 'package/cases capabilities')
    verify(cases_bytes, report['hostedCaseInput'], 'source-derived case file receipt')
    require(report['requestedTargets'] == targets and report['expectedCells'] == len(selected), 'explicit target/cell selection')
    require(report['allAdvertisedTargets'] == (set(targets) == set(manifest['capabilities']['targets'])), 'advertised target selection scope')
    require(set(report['engines']) == set(hosts) == set(report['requestedHosts']), 'required hosted engines')
    require(report['requiredDos86Executions'] == 24 and report['requiredDos386Executions'] == 28, 'mandatory DOS execution counts')
    expected_fixtures = [dict(row, files={name: digest(text.encode()) for name, text in row['files'].items()}) for row in expected['fixtures']]
    require(report['fixtures'] == expected_fixtures, 'source-pinned fixture hashes and output literals')
    fixture_map = {row['id']: row for row in expected['fixtures']}
    for target in manifest['capabilities']['targets']:
        require(target in expected['targets'], 'package target in pinned catalog')
        for field, value in expected['targets'][target].items():
            require(manifest['capabilities']['targetDetails'][target].get(field) == value, 'source-pinned capability: ' + target + '/' + field)
    prepared = {target: audit_runner(archive, prefix, report, target, sources, revision, tree, provisioning_bytes) for target in DOS_TARGETS}
    groups = {'native': report['nativeCells'], **{host: report['engines'][host]['cells'] for host in hosts}}
    native_bytes, audited = {}, {}
    for host, rows in groups.items():
        require(len(rows) == len(selected) and [{name: row.get(name) for name in cell} for row, cell in zip(rows, selected)] == selected,
                host + ': complete actual cell membership/order')
        records, status_counts = [], collections.Counter()
        raw_cells = None
        if host != 'native':
            raw = load_json(read(archive, located(prefix, host + '-raw.json')))
            require(raw['status'] == 'passed' and [key(row) for row in raw['cells']] == [key(row) for row in rows], 'raw hosted matrix membership')
            raw_cells = {key(row): row for row in raw['cells']}
        for row in rows:
            cell_key = key(row)
            artifact_path = host + '/' + row['target'] + '/' + row['id'] + '-O' + str(row['optimize']) + '/' + row['filename']
            require(row['artifact']['path'] == artifact_path, 'unique cell artifact path')
            program = read(archive, located(prefix, artifact_path))
            verify(program, row['artifact'], 'actual matrix artifact')
            require(0 < len(program) <= row['maxArtifactBytes'], 'artifact size bound')
            if host == 'native':
                require(row['compile']['status'] == 'passed' and row['compile']['exitCode'] == 0
                        and row['compile']['timedOut'] is False, 'native compilation pass')
                native_bytes[cell_key] = program
            else:
                require(row['status'] == 'passed' and all(stage['exitCode'] == 0 for stage in row['stages']), 'hosted compilation pass')
                require(program == native_bytes[cell_key], 'actual hosted/native byte comparison')
                require(base64.b64decode(raw_cells[cell_key]['artifactBase64'], validate=True) == program, 'actual raw hosted artifact bytes')
                require(row['byteComparison']['status'] == 'passed' and row['byteComparison']['nativeSha256'] == digest(program), 'recorded native comparison')
            execution = row['execution']
            status_counts[execution['status']] += 1
            if row['target'] in DOS_TARGETS:
                records.append(audit_dos_cell(archive, prefix, row, fixture_map[row['id']]['expectedOutput'], prepared[row['target']], report))
            elif row['target'] in EXCLUDED_TARGETS:
                require(execution['status'] == 'not-run', 'unchanged explicit execution exclusion')
            else:
                output = fixture_map[row['id']]['expectedOutput'] + ('\0' if row['target'] in ('mcs51', 'stc12', 'stc15', 'stc15w', 'stc89') else '')
                require(execution['status'] == 'passed' and execution['expectedOutput'] == execution['normalizedOutput'] == output
                        and execution['timedOut'] is False and execution['stderr'] == '', 'other target source-derived execution receipt')
        require(collections.Counter(row['cell'][0] for row in records) == DOS_COUNTS, 'all required DOS executions present')
        expected_not_run = sum(row['target'] in EXCLUDED_TARGETS for row in selected)
        require(status_counts == collections.Counter({'passed': len(selected) - expected_not_run, 'not-run': expected_not_run}),
                'measured matrix execution counts')
        observed = report['summary'][host]
        require(observed['cells'] == observed['compiled'] == len(selected) and observed['executionsFailed'] == 0
                and observed['executionsPassed'] == len(selected) - expected_not_run
                and observed['executionsNotRun'] == expected_not_run
                and observed['nativeByteMatches'] == (0 if host == 'native' else len(selected)), 'matrix summary counts')
        audited[host] = records
    return {'report': located(prefix, 'qualification.json'), 'cellsPerHost': len(selected),
            'groups': audited, 'fullMatrixSummary': report['summary'],
            'runnerIdentities': {target: {'launcher': identity(prepared[target]['launcher']),
                                        'emulatorSha256': prepared[target]['runner']['sha256'],
                                        'cwsdpmiSha256': prepared[target]['runner']['immutableFiles'].get('cwsdpmi', {}).get('sha256')}
                                 for target in DOS_TARGETS},
            'nativeDosBytes': {cell: data for cell, data in native_bytes.items() if cell[0] in DOS_TARGETS}}


def prepare_base_auditor(repo, revision, output):
    original = source_file(repo, revision, BASE_AUDITOR)
    old = b'184 execution cells per full-matrix host remain explicitly not run.'
    require(original.count(old) == 1, 'review original auditor before adapting obsolete explanatory prose')
    adapted = original.replace(old, b'Execution exclusions are independently measured in each matrix summary.')
    path = output / 'base-artifact-verifier.py'
    path.write_bytes(adapted)
    return path, {'path': BASE_AUDITOR, 'original': identity(original), 'adapted': identity(adapted),
                  'change': 'Replace one obsolete explanatory count; no qualification check changed.'}


def local_package(repo, revision, expected, args, helper):
    package_bytes = args.package.read_bytes()
    build = load_json(args.build_receipt.read_bytes())
    verify(package_bytes, build['archive'], 'local package archive')
    helper.REPO = repo
    with zipfile.ZipFile(io.BytesIO(package_bytes)) as archive:
        require(len(archive.namelist()) == len(set(archive.namelist())) and archive.testzip() is None, 'package membership/CRC')
        manifest_bytes = archive.read('manifest.json')
        manifest = load_json(manifest_bytes)
        require(manifest['source'] == build['source'] and build['manifestSha256'] == digest(manifest_bytes), 'build receipt/package source')
        require(manifest['source']['revision'] == revision and manifest['source']['dirty'] is False
                and manifest['source']['changedPaths'] == [], 'clean package source')
        require(manifest['sourceExcludedPaths'] == ['.obj', '.ninja_log', 'compile_commands.json', 'bdos.img'], 'reviewed source exclusions')
        source, _ = helper.source_inventory(manifest['sourceExcludedPaths'], revision)
        require(source['files'] == manifest['source']['sourceFileCount'] and source['sha256'] == manifest['source']['sourceTreeSha256'],
                'independent full Git source inventory')
        require(set(archive.namelist()) == {'manifest.json', *(row['path'] for row in manifest['files'])}, 'package declared membership')
        for row in manifest['files']:
            safe_path(row['path']); verify(archive.read(row['path']), row, 'actual package asset')
        files = []
        staging = args.staging.resolve()
        for path in sorted(staging.rglob('*')):
            require(not path.is_symlink(), 'unexpected native staging symlink')
            if path.is_file():
                relative = path.relative_to(staging).as_posix()
                if relative != 'share/ack/brickwright-build.json':
                    files.append({'path': relative, 'mode': stat.S_IMODE(path.stat().st_mode), 'type': 'file', **identity(path.read_bytes())})
            else:
                require(path.is_dir(), 'nonregular native staging entry')
        native = {'ackSha256': digest((staging / 'bin/ack').read_bytes()), 'emuSha256': digest(args.cpm_emulator.read_bytes()),
                  'toolchainSha256': digest(canonical(files)), 'toolchainFileCount': len(files)}
        require(native == manifest['native'], 'actual native staging inventory')
        payloads = load_json(archive.read(manifest['filesystem']))['files']
        require(len(payloads) == len({row['path'] for row in payloads}) == manifest['filesystemFileCount'], 'unique complete filesystem payloads')
        observed, archives = [], 0
        for row in payloads:
            require(row['path'].startswith('/ack/'), 'payload virtual root')
            relative = row['path'].removeprefix('/ack/'); safe_path(relative)
            raw = (staging / relative).read_bytes()
            actual = base64.b64decode(row['data'], validate=True)
            if relative.endswith('.a'):
                normalized = helper.normalize(raw); helper.archive_members(actual, canonical=True); archives += 1
            else:
                normalized = raw
            require(actual == normalized, 'payload/actual native staging bytes: ' + relative)
            observed.append({'path': row['path'], **identity(actual), 'nativeSha256': digest(raw)})
        require(observed == manifest['filesystemInventory'], 'decoded payload inventory')
    require(set(DOS_TARGETS) <= set(manifest['capabilities']['targets']) <= set(expected['targets']), 'local package target scope')
    return manifest, {'archive': identity(package_bytes), 'manifest': identity(manifest_bytes), 'files': len(manifest['files']) + 1,
                      'payloads': len(observed), 'normalizedArchives': archives, 'sourceInventory': source, 'native': native}


def inventory_original_members(archive, output):
    """Bind every actual original ZIP file to the completed full audit."""
    entries = []
    directories = 0
    for member in sorted(archive.infolist(), key=lambda row: row.filename):
        if member.is_dir():
            directories += 1
            continue
        hasher, size = hashlib.sha256(), 0
        with archive.open(member) as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                hasher.update(block)
                size += len(block)
        require(size == member.file_size, 'actual original ZIP member length')
        entries.append({'path': member.filename, 'bytes': size, 'sha256': hasher.hexdigest()})
    decoded = canonical({'schemaVersion': 1, 'files': entries}) + b'\n'
    compressed = gzip.compress(decoded, mtime=0)
    (output / 'original-files.json.gz').write_bytes(compressed)
    return {'path': 'original-files.json.gz', **identity(compressed),
            'decodedBytes': len(decoded), 'decodedSha256': digest(decoded),
            'fileCount': len(entries), 'fileBytes': sum(row['bytes'] for row in entries),
            'directoryEntries': directories, 'canonicalEntriesSha256': digest(canonical(entries))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--baseline', default=DEFAULT_BASELINE)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--artifact', type=Path)
    parser.add_argument('--artifact-sha256')
    parser.add_argument('--artifact-bytes', type=int)
    parser.add_argument('--artifact-id', type=int)
    parser.add_argument('--workflow-run', type=int)
    parser.add_argument('--local-matrix', action='append', metavar='HOSTS=DIRECTORY',
                        help='explicit hosted engines, e.g. node=DIR or node,chromium=DIR; native is always required')
    parser.add_argument('--package', type=Path)
    parser.add_argument('--build-receipt', type=Path)
    parser.add_argument('--staging', type=Path)
    parser.add_argument('--cpm-emulator', type=Path)
    parser.add_argument('--dependency-receipt', type=Path)
    parser.add_argument('--controls', type=Path, help='local real-control directory; full artifact mode always audits its controls')
    parser.add_argument('--occam-evidence', action='append', metavar='STATUS=DIRECTORY',
                        help='separate local Occam attempt with explicit expected passed/failed status')
    args = parser.parse_args()
    if not all(re.fullmatch(r'[0-9a-f]{40}', value) for value in (args.revision, args.baseline)):
        parser.error('full source and baseline Git revisions required')
    if bool(args.artifact) == bool(args.local_matrix):
        parser.error('choose exactly one of --artifact or --local-matrix')
    if args.artifact and (not args.artifact_sha256 or not re.fullmatch(r'[0-9a-f]{64}', args.artifact_sha256)
                         or any(value is None or value <= 0 for value in (args.artifact_bytes, args.artifact_id, args.workflow_run))):
        parser.error('full mode requires all independently obtained artifact identity options')
    if args.local_matrix and not all((args.package, args.build_receipt, args.staging, args.cpm_emulator, args.dependency_receipt)):
        parser.error('local mode requires package, build receipt, staging, CP/M emulator and DOS dependency receipt')
    args.repo, args.output = args.repo.resolve(), args.output.resolve()
    require(not args.output.exists(), 'fresh audit output required')
    args.output.mkdir(parents=True)
    summary = {'status': 'failed', 'source': args.revision, 'baselineFixtureSource': args.baseline,
               'mode': 'full-artifact' if args.artifact else 'local-scoped-matrices',
               'verifier': identity(Path(__file__).read_bytes()), 'errors': []}
    try:
        expected = source_expectations(args.repo, args.revision, args.baseline)
        sources = {path: source_file(args.repo, args.revision, path) for path in SOURCE_PATHS}
        tree = git(args.repo, 'rev-parse', args.revision + '^{tree}').decode().strip()
        summary['sourceFiles'] = {path: identity(data) for path, data in sources.items()}
        summary['fixtureInputs'] = expected['fixtureInputs']
        summary['unchangedConstructorsAndCatalog'] = True
        helper_path, summary['packageVerifierAdaptation'] = prepare_base_auditor(args.repo, args.revision, args.output)
        results, reference = [], None
        def add_result(result):
            nonlocal reference
            native = result.pop('nativeDosBytes')
            require(reference is None or native == reference, 'identical native DOS bytes across repeated matrices')
            reference = native
            results.append(result)
        if args.artifact:
            raw = args.artifact.read_bytes()
            require(identity(raw) == {'bytes': args.artifact_bytes, 'sha256': args.artifact_sha256}, 'outer artifact identity from independent metadata')
            summary['artifact'] = {'id': args.artifact_id, **identity(raw)}
            summary['workflowRun'] = args.workflow_run
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                names = archive.namelist()
                require(len(names) < 100000 and len(names) == len(set(names)), 'bounded unique outer artifact membership')
                for name in names:
                    if not name.endswith('/'):
                        safe_path(name)
                require(sum(row.file_size for row in archive.infolist()) < 4 * 1024 ** 3 and archive.testzip() is None, 'bounded artifact content/CRC')
                summary['originalFileInventory'] = inventory_original_members(archive, args.output)
                manifest_bytes = read(archive, 'wasm/package/manifest.json')
                manifest = load_json(manifest_bytes)
                provisioning = read(archive, 'wasm/dos-test-deps/provisioning.json')
                for browser, hosts in [('chromium', ['node', 'chromium']), ('firefox', ['firefox']), ('webkit', ['webkit'])]:
                    prefix = 'wasm/targets/' + browser
                    report = load_json(read(archive, prefix + '/qualification.json'))
                    add_result(audit_matrix(archive, prefix, report, expected, sources, args.revision, tree,
                                           provisioning, list(expected['targets']), hosts, manifest, identity(manifest_bytes)))
                real_helper = module(Path(__file__).with_name('audit-real-controls.py'), 'dos386_real_control_audit')
                summary['realControls'] = real_helper.audit_controls(
                    archive, 'wasm/dos-execution-controls', sources, args.revision, tree, provisioning, manifest['native'])
                occam_helper = module(Path(__file__).with_name('audit-occam-evidence.py'), 'dos386_occam_evidence_audit')
                summary['separateOccamEvidence'] = [occam_helper.audit_occam(
                    archive, 'wasm/occam-dos', args.repo, args.revision, provisioning,
                    manifest['native'], report['nativeToolchain']['files'], 'passed')]
            command = [sys.executable, str(helper_path), '--repo', str(args.repo), '--revision', args.revision,
                       '--artifact', str(args.artifact.resolve()), '--artifact-sha256', args.artifact_sha256,
                       '--artifact-bytes', str(args.artifact_bytes), '--artifact-id', str(args.artifact_id),
                       '--workflow-run', str(args.workflow_run), '--output', str(args.output / 'package-audit')]
            with (args.output / 'package-audit.log').open('w') as stream:
                completed = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, timeout=600)
            require(completed.returncode == 0, 'complete package/EM-regeneration audit; see package-audit.log')
            summary['packageAudit'] = load_json((args.output / 'package-audit/summary.json').read_bytes())
            require(summary['packageAudit']['status'] == 'passed', 'established package audit completion')
        else:
            helper = module(helper_path, 'dos386_independent_package_auditor')
            manifest, summary['packageAudit'] = local_package(args.repo, args.revision, expected, args, helper)
            provisioning = args.dependency_receipt.read_bytes()
            require(len(args.local_matrix) == len(set(args.local_matrix)), 'duplicate local matrix selection')
            for selection in args.local_matrix:
                host_string, directory = selection.split('=', 1)
                hosts = host_string.split(',')
                require(hosts and len(hosts) == len(set(hosts)) and set(hosts) <= {'node', 'chromium', 'firefox', 'webkit'}, 'explicit supported hosted engines')
                archive = DirectoryArchive(directory)
                report = load_json(read(archive, 'qualification.json'))
                require(len(report['requestedTargets']) == 2 and set(report['requestedTargets']) == set(DOS_TARGETS),
                        'local scope is exactly both DOS targets')
                add_result(audit_matrix(archive, '', report, expected, sources, args.revision, tree,
                                       provisioning, report['requestedTargets'], hosts, manifest, summary['packageAudit']['manifest']))
                results[-1]['directory'] = str(Path(directory).resolve())
            if args.controls:
                real_helper = module(Path(__file__).with_name('audit-real-controls.py'), 'dos386_real_control_audit')
                summary['realControls'] = real_helper.audit_controls(
                    DirectoryArchive(args.controls), '', sources, args.revision, tree, provisioning, manifest['native'])
            if args.occam_evidence:
                occam_helper = module(Path(__file__).with_name('audit-occam-evidence.py'), 'dos386_occam_evidence_audit')
                summary['separateOccamEvidence'] = []
                for selection in args.occam_evidence:
                    expected_status, directory = selection.split('=', 1)
                    require(expected_status in ('passed', 'failed'), 'explicit Occam attempt status')
                    observed = occam_helper.audit_occam(DirectoryArchive(directory), '', args.repo, args.revision, provisioning,
                                                       manifest['native'], report['nativeToolchain']['files'], expected_status)
                    observed['directory'] = str(Path(directory).resolve())
                    summary['separateOccamEvidence'].append(observed)
        summary['matrices'] = results
        summary['dosExecutionObservations'] = sum(len(rows) for result in results for rows in result['groups'].values())
        summary['distinctDosCellsPerHost'] = DOS_COUNTS
        summary['status'] = 'passed'
        summary['limits'] = ['Retained-byte audit; no new compiler, emulator or browser executions.',
                             'Only unchanged pinned fixture constructors execute; production result evaluators are not imported.',
                             'Emulator/shared-library identities are checked against source-bound receipts; external binaries are absent from full artifacts.',
                             'Deep guest-file checks cover DOS86/DOS386; other target receipts and full-package/EM audits keep their separate scope.',
                             'Legacy Occam attempts retain their own qualificationStatus; auditing a failed attempt never turns its executions into passes.',
                             'Browser-produced DOS artifacts run in native DOSBox; this is not browser-side DOS execution or physical hardware qualification.']
    except Exception as error:
        summary['errors'].append(str(error))
    (args.output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps({key: summary.get(key) for key in ('status', 'source', 'mode', 'dosExecutionObservations', 'errors')}, indent=2))
    return 0 if summary['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
