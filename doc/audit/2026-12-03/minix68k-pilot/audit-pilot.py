#!/usr/bin/env python3
"""Independently audit retained MINIX68K C-pilot observations; never execute them.

Only Python's standard library and read-only Git object access are used. The
production runner, harness and their success predicates are never imported.
"""
import argparse
import ast
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import struct
import subprocess
import tarfile


EXPECTED = {'hello': b'ACK wasm C/CPM\n',
            'integers': b'CP/M sum=21 factorial=720 wrap=0\n'}
BASE, SECOND = 0x10000, 0x30000
BUDGET, OUTPUT_LIMIT = 10000000, 1048576
SOURCE_EXCLUSIONS = ['.obj', '.ninja_log', 'compile_commands.json']
# The original local and hosted captures used this exact, pre-probe harness.
LEGACY_HARNESS_BLOB = 'ff869728de42ec2872cc0a115c75b99c79465985'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True,
                                    separators=(',', ':')).encode()).hexdigest()


def no_duplicates(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, 'duplicate JSON member: ' + key)
        value[key] = item
    return value


def decode(raw):
    return json.loads(raw, object_pairs_hook=no_duplicates,
                      parse_constant=lambda value: (_ for _ in ()).throw(
                          ValueError('non-finite JSON value: ' + value)))


def safe_relative(value):
    require(isinstance(value, str), 'relative path must be a string')
    path = PurePosixPath(value)
    require(value and not path.is_absolute() and '..' not in path.parts
            and path.as_posix() == value, 'unsafe retained path: ' + value)
    return path


class Audit:
    def __init__(self, repo, revision, evidence):
        self.repo, self.revision, self.root = repo, revision, evidence
        self.used, self.git_cache = {}, {}
        self.commands, self.observations = [], []

    def raw(self, relative):
        path = self.root.joinpath(*safe_relative(relative).parts)
        require(path.is_file() and not path.is_symlink(), 'required original file absent: ' + relative)
        require(self.root in path.resolve().parents, 'retained path escapes evidence: ' + relative)
        raw = path.read_bytes()
        self.used[relative] = {'path': relative, **digest(raw)}
        return raw

    def obj(self, relative):
        return decode(self.raw(relative))

    def record(self, record, prefix='', expected=None):
        require(isinstance(record, dict), 'missing retained file record')
        relative = record.get('path')
        if expected is not None:
            require(relative == expected, 'unexpected retained file path: ' + str(relative))
        safe_relative(relative)
        raw = self.raw(prefix + relative)
        require({key: record.get(key) for key in ('bytes', 'sha256')} == digest(raw),
                'changed or truncated retained file: ' + prefix + relative)
        return raw

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.repo), *args])

    def source_inventory(self, revision):
        require(re.fullmatch('[0-9a-f]{40}', revision or '') is not None,
                'source revision must be a complete Git object ID')
        if revision in self.git_cache:
            return self.git_cache[revision]
        tree = self.git('ls-tree', '-r', '-z', revision).split(b'\0')
        entries = []
        process = subprocess.Popen(['git', '-C', str(self.repo), 'cat-file', '--batch'],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        try:
            for line in tree:
                if not line:
                    continue
                meta, name = line.split(b'\t', 1)
                mode, kind, oid = meta.split()
                require(kind == b'blob', 'unsupported source entry: ' + repr(line))
                path = name.decode()
                safe_relative(path)
                process.stdin.write(oid + b'\n')
                process.stdin.flush()
                header = process.stdout.readline().split()
                require(len(header) == 3 and header[0] == oid and header[1] == b'blob',
                        'Git returned an unexpected source object')
                size = int(header[2])
                raw = process.stdout.read(size)
                require(len(raw) == size and process.stdout.read(1) == b'\n', 'truncated Git blob')
                if mode == b'120000':
                    row = {'path': path, 'mode': 511, 'type': 'symlink', 'target': raw.decode()}
                else:
                    require(mode in (b'100644', b'100755'), 'unexpected source mode')
                    row = {'path': path, 'mode': 493 if mode == b'100755' else 420,
                           'type': 'file', **digest(raw)}
                entries.append(row)
            process.stdin.close()
            require(process.wait(timeout=30) == 0, 'Git source inventory failed')
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
        entries.sort(key=lambda row: row['path'])
        self.git_cache[revision] = entries
        return entries

    def source(self, source, revision, selected=False):
        require(isinstance(source, dict) and source.get('revision') == revision
                and source.get('dirty') is False, 'source is dirty, missing or has the wrong revision')
        require(source.get('changedPaths', []) == [], 'source has recorded changed paths')
        full = self.source_inventory(revision)
        rows = source.get('files')
        if selected:
            require(isinstance(rows, list) and rows, 'selected source inventory absent')
            by_path = {row['path']: row for row in full}
            names = [row['path'] for row in rows]
            require(names == sorted(set(names)), 'duplicate or unordered selected source inventory')
            expected = [by_path.get(name) for name in names]
        else:
            exclusions = source.get('excludedPaths', [])
            require(exclusions in ([], SOURCE_EXCLUSIONS), 'unreviewed source inventory exclusions')
            expected = [row for row in full if not any(row['path'] == excluded
                         or row['path'].startswith(excluded + '/') for excluded in exclusions)]
        if rows is not None:
            require(rows == expected and None not in expected, 'source inventory differs from pinned Git')
        require(source.get('sha256') == canonical(expected), 'source inventory digest differs from pinned Git')
        if 'fileCount' in source:
            require(source['fileCount'] == len(expected), 'source inventory count differs')
        return {'revision': revision, 'files': len(expected), 'sha256': canonical(expected)}

    def command(self, value, directory, stem, argv=None, exit_code=0, wrapper=False):
        require(value == self.obj(directory + stem + '.json'), 'command JSON differs from containing receipt')
        require(value.get('timedOut') is False and type(value.get('exitCode')) is int
                and value['exitCode'] == exit_code and value.get('spawnError') is None,
                'unexpected command exit, timeout or spawn failure: ' + directory + stem)
        require(isinstance(value.get('seconds'), (int, float)) and math.isfinite(value['seconds'])
                and value['seconds'] >= 0, 'invalid command duration')
        timeout = value.get('timeoutSeconds')
        require(isinstance(timeout, (int, float)) and math.isfinite(timeout) and 0 < timeout <= 1800,
                'invalid command wall bound')
        if wrapper:
            require(value.get('status') == 'passed', 'wrapper command did not pass')
        if argv is not None:
            require(value.get('command') == argv, 'command arguments differ: ' + directory + stem)
        raw = [self.record(value.get(stream), directory, stem + '.' + stream)
               for stream in ('stdout', 'stderr')]
        self.commands.append({'record': directory + stem + '.json', 'command': value['command'],
                              'exitCode': exit_code, 'stdout': digest(raw[0]), 'stderr': digest(raw[1])})
        return raw

    def compilation(self, row, name, source, optimize=0, define=None):
        directory = 'pilot/' + name + '/'
        require(self.raw(directory + 'main.c') == source, 'compiled source differs from pinned fixture')
        args = [self.driver, '-mminix68k', '-O' + str(optimize)]
        if define is not None:
            args.append('-DCONTROL_KIND=' + str(define))
        args += ['-o', 'program.out', 'main.c']
        out, err = self.command(row, directory, 'compile', args)
        require(out == b'' and err == b'', 'native compiler diagnostic unexpectedly present')
        program = self.raw(directory + 'program.out')
        require(len(program) > 32, 'compiled target artifact missing or truncated')
        return program

    def optimization_probe(self, probe, name, optimize):
        directory = 'pilot/' + name + '/'
        require(isinstance(probe, dict) and set(probe) == {'command', 'artifact', 'stages'},
                'missing or malformed optimizer probe: ' + name)
        args = [self.driver, '-v', '-mminix68k', '-O' + str(optimize),
                '-c.e', '-o', 'optimization.e', 'main.c']
        out, err = self.command(probe['command'], directory, 'optimization', args)
        # util/ack/util.c selects stdout in a DEBUG build and stderr otherwise.
        require(bool(out) != bool(err), 'unexpected compiler probe output streams: ' + name)
        lines = (out or err).splitlines()
        fields = [line.split() for line in lines]
        require(all(len(parts) == 2 for parts in fields),
                'unexpected verbose stage record: ' + name)
        stages = [parts[0].decode('ascii') for parts in fields]
        expected = ['cpp', 'cem'] + (['opt'] if optimize else []) + ['decode']
        require(stages == expected and probe['stages'] == stages,
                'optimizer probe does not match the requested level: ' + name)
        em = self.record(probe['artifact'], 'pilot/', name + '/optimization.e')
        require(em.strip() and b'\0' not in em, 'missing or non-text probe output: ' + name)

    def execution(self, row, name, program, output=b'', stderr=b'', guest=0,
                  error=None, phase='guest', base=BASE, budget=BUDGET, output_limit=OUTPUT_LIMIT):
        directory = 'pilot/' + name + '/'
        require(self.obj(directory + 'observation.json') == row, 'observation JSON differs from qualification')
        require(self.record(row.get('artifact'), 'pilot/', name + '/program.out') == program,
                'executed program differs from its compiled/independent input')
        config = {'loadBase': base, 'maxInstructions': budget, 'maxOutputBytes': output_limit}
        require(row.get('configuration') == config, 'execution bounds/base changed')
        original_dir = str(self.original_root / 'pilot' / name)
        argv = [self.runner, '--result', original_dir + '/result.json', '--max-instructions',
                str(budget), '--max-output-bytes', str(output_limit), '--load-base', str(base),
                original_dir + '/program.out']
        host_exit = 2 if error else (0 if guest == 0 else 1)
        out, err = self.command(row['command'], directory, 'execution', argv, host_exit)
        require(row['command']['timeoutSeconds'] == 30, 'pilot wall timeout differs from reviewed bound')
        require(out == output and err == stderr, 'raw guest output differs from independent expectation')
        for field, raw in [('stdout', out), ('stderr', err)]:
            require(self.record(row[field], 'pilot/', name + '/execution.' + field) == raw,
                    'output receipt disagrees')
            require(row.get(field + 'Hex') == raw.hex(), 'output hex disagrees with raw bytes')
        raw_result = self.record(row.get('resultFile'), 'pilot/', name + '/result.json')
        require(len(raw_result) <= 16384, 'runner result exceeds bounded schema')
        result = decode(raw_result)
        require(result == row.get('result'), 'raw runner result differs from observation')
        require(set(result) == {'schemaVersion', 'cpu', 'status', 'guestExit', 'instructions',
                'maxInstructions', 'maxOutputBytes', 'stdoutBytes', 'stderrBytes', 'loader', 'error'},
                'runner result schema changed')
        require(type(result['schemaVersion']) is int and result['schemaVersion'] == 1
                and result['cpu'] == 'm68000', 'runner identity/schema mismatch')
        for key in ('instructions', 'maxInstructions', 'maxOutputBytes', 'stdoutBytes', 'stderrBytes'):
            require(type(result[key]) is int and result[key] >= 0, 'noninteger runner count: ' + key)
        require(result['maxInstructions'] == budget and result['maxOutputBytes'] == output_limit
                and result['stdoutBytes'] == len(out) and result['stderrBytes'] == len(err)
                and len(out) + len(err) <= output_limit, 'runner budget/output count mismatch')
        count = result['instructions']
        require((0 < count <= budget) if phase == 'guest' else count == 0,
                'unexpected instruction count or rejection phase')
        if error:
            require(result['status'] == 'error' and result['guestExit'] is None
                    and isinstance(result['error'], dict) and result['error'].get('code') == error
                    and isinstance(result['error'].get('message'), str) and result['error']['message'],
                    'unexpected runner error or forged guest success')
            if error == 'INSTRUCTION_LIMIT':
                require(count == budget, 'instruction control did not reach the exact budget')
        else:
            require(result['status'] == 'exited' and type(result['guestExit']) is int
                    and result['guestExit'] == guest and result['error'] is None,
                    'missing actual guest exit or wrong guest status')
        loader = result['loader']
        require(isinstance(loader, dict) and loader.get('loadBase') == base,
                'missing loader identity or wrong base')
        if phase == 'guest':
            self.loaded_image(program, loader, base)
        if name == 'cross-allocation-long-read':
            require(result['error'].get('address') == BASE + 65536 - 2, 'wrong memory rejection address')
        if name == 'reserved-trap-vector-read':
            require(result['error'].get('address') == 0x80, 'wrong reserved-vector rejection address')
        self.observations.append({'id': name, 'artifact': digest(program), 'guestExit': guest if not error else None,
            'error': error, 'instructions': count, 'stdout': digest(out), 'stderr': digest(err), 'loadBase': base})
        return result

    def loaded_image(self, program, loader, base):
        require(len(program) >= 36, 'truncated loadable program')
        magic, header, text, data, bss, entry, total, symbols = struct.unpack('>8I', program[:32])
        require((magic, header, entry, symbols) == (0x04100301, 32, 0, 0), 'changed target executable format')
        start = 32 + text + data
        require(start + 4 <= len(program), 'missing relocation header')
        offset = struct.unpack('>I', program[start:start + 4])[0]
        position, count, pending = start + 4, 0, False
        while offset:
            require(offset % 2 == 0 and offset + 4 <= text + data, 'invalid relocation span')
            pointer = struct.unpack('>I', program[32 + offset:36 + offset])[0]
            require(pointer < total, 'invalid relocation pointer')
            count += 1
            while True:
                require(position < len(program), 'unterminated relocation bytes')
                delta = program[position]
                position += 1
                if delta == 1:
                    offset += 254
                    pending = True
                    continue
                require(not pending or delta != 0, 'unfinished relocation extension')
                pending = False
                if delta == 0:
                    offset = 0
                else:
                    require(delta % 2 == 0, 'odd relocation increment')
                    offset += delta
                break
        require(position == len(program), 'unexpected executable trailing data')
        expected = {'loadBase': base, 'entryPoint': base, 'textBytes': text, 'dataBytes': data,
            'bssBytes': bss, 'totalBytes': total, 'relocations': count,
            'initialStackPointer': base + total - 32, 'initialBreak': base + text + data + bss}
        require(set(loader) == set(expected) | {'finalBreak'}
                and all(loader.get(key) == value for key, value in expected.items()),
                'reported loader fields differ from original executable')
        require(type(loader['finalBreak']) is int and expected['initialBreak'] <= loader['finalBreak']
                <= base + total - 4096, 'invalid final heap break')


def independent_images():
    header = lambda text, data=0: struct.pack('>8I', 0x04100301, 32, text, data, 0, 0, 65536, 0)
    base = header(16, 26) + bytes.fromhex('7003720041f9000000104e4060fe4e71')
    base += struct.pack('>13H', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0) + bytes.fromhex('0000000600')
    def word(raw, offset, value):
        return raw[:offset] + struct.pack('>I', value) + raw[offset + 4:]
    extended = word(base[:74] + bytes(256), 12, 282)
    images = {
        'short-header': (base[:31], 'HEADER'),
        'bad-magic': (word(base, 0, 0x04100300), 'HEADER'),
        'wrong-header-size': (word(base, 4, 36), 'HEADER'),
        'text-size-overflow': (word(base, 8, 0xfffffff0), 'HEADER'),
        'segments-exceed-allocation': (word(base, 16, 65536), 'HEADER'),
        'truncated-initialized-segment': (base[:73], 'HEADER'),
        'unterminated-relocation': (base[:-1], 'RELOCATION'),
        'unfinished-relocation-extension': (extended + bytes.fromhex('000000060100'), 'RELOCATION'),
        'odd-relocation': (word(base, 74, 7), 'RELOCATION'),
        'relocation-crosses-payload': (word(base, 74, 40), 'RELOCATION'),
        'relocated-pointer-outside-allocation': (word(base, 38, 0xfffffff0), 'RELOCATION'),
        'trailing-relocation-byte': (base + bytes(1), 'RELOCATION'),
        'unsupported-trap': (header(2) + bytes.fromhex('4e41') + bytes(4), 'UNSUPPORTED_TRAP'),
        'stopped-cpu': (header(4) + bytes.fromhex('4e722700') + bytes(4), 'CPU_STOPPED'),
        'cross-allocation-long-read': (header(6) + bytes.fromhex('2039')
                                     + struct.pack('>I', BASE + 65536 - 2) + bytes(4), 'MEMORY'),
        'reserved-trap-vector-read': (header(6) + bytes.fromhex('203900000080') + bytes(4), 'MEMORY'),
        'unsupported-send': (base[:33] + bytes([1]) + base[34:], 'UNSUPPORTED_IPC'),
        'unsupported-receive': (base[:33] + bytes([2]) + base[34:], 'UNSUPPORTED_IPC'),
    }
    return base, images


def audit(args):
    check = Audit(args.repo.resolve(), args.revision, args.evidence_dir.resolve())
    summary = check.obj('summary.json')
    pilot = check.obj('pilot/qualification.json')
    require(summary.get('schemaVersion') == 1 and summary.get('status') == 'passed'
            and summary.get('errors') == [], 'wrapper qualification did not pass')
    source = check.obj('source-before.json')
    source_checked = check.source(source, args.revision)
    harness_ref = args.revision + ':scripts/test-minix68k-pilot.py'
    harness_blob = check.git('rev-parse', harness_ref).decode('ascii').strip()
    if harness_blob == LEGACY_HARNESS_BLOB:
        pilot_schema = 1
    else:
        harness = ast.parse(check.git('show', harness_ref))
        versions = [ast.literal_eval(node.value) for node in harness.body
                    if isinstance(node, ast.Assign) and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Name)
                    and node.targets[0].id == 'PILOT_SCHEMA_VERSION']
        require(versions == [2], 'unsupported source-pinned pilot schema')
        pilot_schema = 2
    require(type(pilot.get('schemaVersion')) is int and pilot['schemaVersion'] == pilot_schema
            and pilot.get('status') == 'passed' and pilot.get('errors') == [],
            'pilot qualification or source-pinned schema differs')
    require(summary['source'] == {key: source[key] for key in ('repository', 'revision', 'dirty', 'sha256')}
            | {'fileCount': len(source['files'])}, 'wrapper source summary differs')
    fresh_compiler = summary['compiler']['mode'] == 'source-invariant-native-make-build'
    phases = ['after-staging-retention', 'after-runner', 'after-pilot']
    if fresh_compiler:
        phases.insert(0, 'after-compiler')
    require([row['phase'] for row in summary['sourceChecks']] == phases, 'source check membership changed')
    for row, phase in zip(summary['sourceChecks'], phases):
        require(check.obj('source-' + phase + '.json') == source, 'source changed at ' + phase)
        require(row == {'phase': phase, 'status': 'passed', 'revision': args.revision,
                        'sha256': source['sha256'], 'fileCount': len(source['files'])},
                'source check summary mismatch')
    check.source(pilot['harnessSource'], args.revision, selected=True)
    required_source = {'scripts/test-minix68k-pilot.py', 'scripts/check-minix68k-pilot.py',
                       'scripts/test-wasm-targets.py', 'tests/wasm/hello.c', 'tests/wasm/integers.c',
                       'tests/minix68k/pilot-controls.c', 'plat/minix68k/emu/runner.c'}
    require(required_source <= {row['path'] for row in pilot['harnessSource']['files']},
            'required runner/harness/fixture source absent from selected receipt')

    runner_raw = check.record(summary['runner']['artifact'])
    runner_receipt_raw = check.record(summary['runner']['buildReceipt'], expected='runner-build.json')
    require(runner_receipt_raw == check.record(pilot['runner']['buildReceipt'], 'pilot/', 'runner-build.json'),
            'pilot and wrapper runner receipts differ')
    runner_receipt = decode(runner_receipt_raw)
    require(runner_receipt.get('schemaVersion') == 1 and runner_receipt['source'] == source
            and runner_receipt['artifact'] == digest(runner_raw)
            and runner_receipt['buildRule'] == 'plat/minix68k/emu/build.py'
            and runner_receipt['target'] == 'plat/minix68k/emu/+emu', 'runner build provenance mismatch')
    require({key: pilot['runner'][key] for key in ('bytes', 'sha256')} == digest(runner_raw),
            'executed runner differs from retained build artifact')
    require(pilot['runner']['buildSource'] == {'revision': args.revision, 'dirty': False,
            'sha256': source['sha256'], 'fileCount': len(source['files']),
            'currentSelectedEntriesVerified': len(pilot['harnessSource']['files'])},
            'runner source pointer differs')
    check.runner = pilot['runner']['path']
    runner_relative = PurePosixPath(summary['runner']['artifact']['path'])
    require(tuple(Path(check.runner).parts[-len(runner_relative.parts):]) == runner_relative.parts,
            'original runner path does not match retained artifact')
    check.original_root = Path(check.runner).parents[len(runner_relative.parts) - 1]
    for row in runner_receipt['generatedBuildFiles']:
        check.record(row, 'runner-build/')
    require({'build.ninja'} <= {row['path'] for row in runner_receipt['generatedBuildFiles']}
            and any(row['path'].endswith('/m68kops.c') for row in runner_receipt['generatedBuildFiles']),
            'required generated build inputs absent')

    compiler_raw = check.record(summary['compiler']['receipt'], expected='compiler-build.json')
    require(compiler_raw == check.record(pilot['compiler']['receipt'], 'pilot/', 'compiler-build.json'),
            'pilot and wrapper compiler receipts differ')
    compiler = decode(compiler_raw)
    require(compiler.get('schemaVersion') == 1, 'unsupported compiler receipt')
    compiler_source = compiler.get('source') or {
        'revision': compiler.get('revision'), 'dirty': compiler.get('dirty'),
        'sha256': compiler.get('sourceTreeSha256'), 'fileCount': compiler.get('sourceFileCount')}
    compiler_checked = check.source(compiler_source, compiler_source.get('revision'))
    require(pilot['compiler']['source'] == compiler_source, 'compiler source identity silently changed')
    toolchain = compiler['toolchain']
    require(pilot['compiler']['toolchain'] == toolchain and toolchain['fileCount'] == len(toolchain['files'])
            and toolchain['sha256'] == canonical(toolchain['files']), 'compiler toolchain inventory mismatch')
    archive_record = summary.get('compilerStagingArchive')
    require(isinstance(archive_record, dict), 'portable compiler staging archive is required')
    check.record(archive_record)
    require(archive_record['files'] == toolchain['fileCount']
            and archive_record['toolchainSha256'] == toolchain['sha256'], 'compiler staging archive pointer mismatch')
    inventory = {row['path']: row for row in toolchain['files']}
    require(len(inventory) == len(toolchain['files']), 'duplicate staged compiler entries')
    members = {}
    with tarfile.open(check.root / archive_record['path'], 'r:gz') as archive:
        for member in archive:
            safe_relative(member.name)
            require(member.isfile() and member.name not in members, 'nonregular/duplicate compiler archive member')
            raw = archive.extractfile(member).read()
            members[member.name] = {'path': member.name, 'mode': member.mode,
                                    'type': 'file', **digest(raw)}
    require(members == inventory, 'retained compiler bytes/modes/membership differ from original receipt')
    check.driver = pilot['compiler']['driver']['path']
    require({key: pilot['compiler']['driver'][key] for key in ('bytes', 'sha256')}
            == {key: members['bin/ack'][key] for key in ('bytes', 'sha256')}, 'compiler driver identity mismatch')
    if 'ackSha256' in compiler:
        require(compiler['ackSha256'] == members['bin/ack']['sha256'], 'compiler driver receipt mismatch')

    tools = summary['hostTools']
    require(runner_receipt['hostTools'] == tools, 'runner host-tool receipt differs')
    for name in ('cc', 'ar', 'ninja', 'make'):
        row = tools['tools'][name]
        check.command(row['versionCommand'], 'commands/', 'version-' + name,
                      [row['path'], '--version'], wrapper=True)
    commands = summary['commands']
    require(len(commands) == (5 if fresh_compiler else 4), 'wrapper command membership mismatch')
    if fresh_compiler:
        require(commands[1]['command'][0] == 'make', 'missing fresh native build command')
        check.command(commands[1], 'commands/', 'build-compiler', wrapper=True)
    generation, build, run = commands[-3:]
    wrapper_source = check.git('show', args.revision + ':scripts/check-minix68k-pilot.py').decode()
    assignments = {node.targets[0].id: ast.literal_eval(node.value)
                   for node in ast.parse(wrapper_source).body if isinstance(node, ast.Assign)
                   and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                   and node.targets[0].id == 'GENERATE_RUNNER_GRAPH'}
    python = tools['python']['path']
    check.command(generation, 'commands/', 'generate-runner-graph',
                  [python, '-c', assignments['GENERATE_RUNNER_GRAPH'], str(check.original_root / 'runner-build')], wrapper=True)
    require(len(build['command']) == 5 and build['command'][0] == 'ninja'
            and re.fullmatch('-j[1-8]', build['command'][1]) is not None,
            'unexpected runner build command')
    check.command(build, 'commands/', 'build-runner', ['ninja', build['command'][1], '-f',
        str(check.original_root / 'runner-build/build.ninja'), 'plat/minix68k/emu/+emu'], wrapper=True)
    require(runner_receipt['commands'] == [generation, build], 'runner command receipts differ')
    original_repo = generation['workingDirectory']
    require(all(row.get('workingDirectory') == original_repo for row in commands), 'wrapper working directory changed')
    cleanup_stdout, cleanup_stderr = check.command(commands[0], 'commands/', 'process-cleanup',
        [python, original_repo + '/tests/minix68k/process-cleanup.py', '--output',
         str(check.original_root / 'process-cleanup')], wrapper=True)
    cleanup = decode(check.record(summary['processCleanup'], expected='process-cleanup/summary.json'))
    require(cleanup == decode(cleanup_stdout) and cleanup_stderr == b''
            and cleanup.get('schemaVersion') == 1 and cleanup.get('status') == 'passed'
            and cleanup.get('errors') == [], 'process cleanup report/output mismatch')
    require([row['id'] for row in cleanup['controls']] == ['old-kill-only', 'nested-graceful-cleanup'],
            'process cleanup control membership changed')
    for row in cleanup['controls']:
        name = row['id']
        prefix = 'process-cleanup/' + name + '/'
        require(row['status'] == 'passed' and row['command']['timedOut'] is True,
                'process cleanup control did not exercise timeout')
        process_ids = check.obj(prefix + 'processes.json')
        require(type(process_ids['child']) is int and process_ids['child'] > 0
                and type(process_ids['grandchild']) is int and process_ids['grandchild'] > 0
                and process_ids['group'] == process_ids['child']
                and process_ids['child'] != process_ids['grandchild'], 'invalid retained process group identity')
        writes = check.raw(prefix + 'writes.log')
        require(writes and writes == b'late write\n' * (len(writes) // 11), 'unexpected child writer payload')
        require(row['bytesAtFailureCapture'] > 0 and row['bytesAfterObservation'] <= len(writes),
                'process cleanup capture has missing retained writes')
        check.raw(prefix + 'nested-compiler.stdout')
        check.raw(prefix + 'nested-compiler.stderr')
        for stream in ('stdout', 'stderr'):
            actual = check.raw(prefix + 'outer.' + stream)
            if name == 'nested-graceful-cleanup':
                require(check.record(row['command'][stream], prefix, 'outer.' + stream) == actual,
                        'fixed cleanup command log mismatch')
        if name == 'old-kill-only':
            require(row['detectedLeak'] is True and row['bytesAtFailureCapture'] < row['bytesAfterObservation']
                    and row['command']['exitCode'] == -9
                    and any(value not in ('absent', 'Z', 'X') for value in row['statesAfterObservation'].values()),
                    'historical control does not demonstrate the expected leak')
        else:
            require(row['detectedLeak'] is False and row['bytesAtFailureCapture'] == row['bytesAfterObservation'] == len(writes)
                    and all(value in ('absent', 'Z', 'X') for value in row['statesAfterObservation'].values())
                    and row['command'] == check.obj(prefix + 'outer.json')
                    and row['command']['cleanupGraceSeconds'] == 5
                    and row['command']['spawnError'] is None and row['command']['status'] == 'failed',
                    'fixed cleanup did not retain bounded termination with no late writes')
    check.command(run, 'commands/', 'pilot', [python, original_repo + '/scripts/test-minix68k-pilot.py',
        '--staging', str(Path(check.driver).parent.parent), '--compiler-receipt', str(check.original_root / 'compiler-build.json'),
        '--runner', check.runner, '--runner-build-receipt', str(check.original_root / 'runner-build.json'),
        '--output', str(check.original_root / 'pilot')], wrapper=True)
    check.record(summary['pilot']['report'], expected='pilot/qualification.json')
    counts = {'nativeCells': 4, 'checkedExecutions': 4, 'independentControls': 29}
    require(pilot['summary'] == summary['pilot']['summary'] == counts, 'pilot totals differ from fixed scope')
    require(summary['pilot']['compilerSource'] == pilot['compiler']['source']
            and summary['pilot']['runnerSource'] == pilot['runner']['buildSource'], 'wrapper pilot source pointer differs')

    fixture_source = {name: check.git('show', args.revision + ':tests/wasm/' + name + '.c')
                      for name in EXPECTED}
    before = b'name, sum, product, wrap + 1U);'
    after = b'name, sum, product, (unsigned int)(unsigned short)(wrap + 1U));'
    require(fixture_source['integers'].count(before) == 1, 'portable fixture transformation is no longer unique')
    original_integers = fixture_source['integers']
    fixture_source['integers'] = original_integers.replace(before, after)
    fixtures = {row['id']: row for row in pilot['fixtures']}
    require(len(pilot['fixtures']) == 2 and set(fixtures) == set(EXPECTED), 'fixture membership changed')
    for name in EXPECTED:
        expected = {'id': name, 'language': 'c', 'files': {'main.c': fixture_source[name].decode()},
                    'entrypoints': ['main.c'], 'expectedOutput': EXPECTED[name].decode(), 'profile': 'console'}
        if name == 'integers':
            expected['derivation'] = {'path': 'tests/wasm/integers.c', 'sourceSha256': digest(original_integers)['sha256'],
                'replacement': {'before': before.decode(), 'after': after.decode()}}
        require(fixtures[name] == expected, 'fixture source/oracle changed: ' + name)
    cells = {(row['id'], row['optimize']): row for row in pilot['cells']}
    require(len(pilot['cells']) == 4 and set(cells) == {(name, opt) for name in EXPECTED for opt in (0, 1)},
            'missing/duplicate/extra native pilot cells')
    programs = {}
    for (name, opt), row in cells.items():
        require(row['language'] == 'c' and row['target'] == 'minix68k' and row['status'] == 'passed'
                and row['expectedStdoutHex'] == EXPECTED[name].hex(), 'native cell metadata changed')
        key = name + '-O' + str(opt)
        programs[key] = check.compilation(row['compile'], key, fixture_source[name], opt)
        if pilot_schema == 2:
            check.optimization_probe(row.get('optimizationProbe'), key, opt)
        else:
            require('optimizationProbe' not in row, 'unexpected probe in a legacy cell')
        result = check.execution(row['observation'], key + '-run', programs[key], EXPECTED[name])
        require(result['loader']['relocations'] > 0, 'canonical guest did not exercise relocation')

    controls = {row['id']: row for row in pilot['controls']}
    direct, images = independent_images()
    guest_controls = [('success', b'OK\n', b'', 0, None), ('nonzero-exit', b'OK\n', b'', 7, None),
        ('wrong-output', b'WRONG\n', b'', 0, None), ('stderr', b'OK\n', b'ERR\n', 0, None),
        ('instruction-limit', b'LOOP\n', b'', None, 'INSTRUCTION_LIMIT'),
        ('invalid-memory-span', b'', b'', None, 'MEMORY'),
        ('unsupported-syscall', b'', b'', None, 'UNSUPPORTED_SYSCALL')]
    names = set(images) | {row[0] for row in guest_controls} | {
        'canonical-second-base', 'output-limit', 'direct-relocation-0x10000', 'direct-relocation-0x30000'}
    require(len(pilot['controls']) == 29 and len(controls) == 29 and set(controls) == names,
            'missing/duplicate/extra independent controls')
    require(all(row.get('status') == 'passed' for row in controls.values()), 'control did not pass')
    check.execution(controls['canonical-second-base']['observation'], 'canonical-second-base',
                    programs['hello-O0'], EXPECTED['hello'], base=SECOND)
    c_source = check.git('show', args.revision + ':tests/minix68k/pilot-controls.c')
    positive = None
    for number, (name, out, err, guest, error) in enumerate(guest_controls):
        row = controls[name]
        require({key: row.get(key) for key in ('expectedGuestExit', 'expectedError', 'expectedStdoutHex', 'expectedStderrHex')}
                == {'expectedGuestExit': guest, 'expectedError': error, 'expectedStdoutHex': out.hex(),
                    'expectedStderrHex': err.hex()}, 'control expectations changed: ' + name)
        program = check.compilation(row['compile'], 'control-' + name, c_source, define=number)
        check.execution(row['observation'], 'run-' + name, program, out, err, guest, error,
                        budget=10000 if name == 'instruction-limit' else BUDGET)
        if name == 'success':
            positive = program
    require(controls['output-limit']['expectedError'] == 'OUTPUT_LIMIT', 'output-limit expectation changed')
    check.execution(controls['output-limit']['observation'], 'output-limit', positive,
                    error='OUTPUT_LIMIT', output_limit=2)
    require(check.raw('pilot/loader-images/exit-zero.out') == direct, 'independent direct image changed')
    for base in (BASE, SECOND):
        name = 'direct-relocation-' + hex(base)
        require(controls[name]['expectedGuestExit'] == 0, 'independent direct exit oracle changed')
        result = check.execution(controls[name]['observation'], name, direct, base=base)
        require(result['loader']['relocations'] == 1, 'direct image must exercise one relocation')
    for name, (program, error) in images.items():
        require(check.raw('pilot/loader-images/' + name + '.out') == program,
                'independently specified malformed/CPU image changed: ' + name)
        require(controls[name]['expectedError'] == error, 'control error oracle changed')
        phase = 'loader' if error in ('HEADER', 'RELOCATION') else 'guest'
        check.execution(controls[name]['observation'], name, program, error=error, phase=phase)
    require(len(check.observations) == 33, 'raw execution observation count changed')
    files = sorted(check.used.values(), key=lambda row: row['path'])
    return {'schemaVersion': 1, 'status': 'passed', 'source': source_checked,
        'compilerSource': compiler_checked, 'compilerStagedFiles': len(members),
        'compilerStagingArchive': archive_record, 'runner': digest(runner_raw),
        'summary': counts, 'actualExecutionObservations': len(check.observations),
        'pilotSchemaVersion': pilot_schema, 'verifiedOptimizationProbes': 4 if pilot_schema == 2 else 0,
        'processCleanup': {'controls': 2, 'historicalLeakObserved': True, 'fixedDescendantsTerminated': True},
        'commands': check.commands, 'executions': check.observations,
        'requiredOriginalFiles': {'count': len(files), 'sha256': canonical(files), 'files': files},
        'auditor': digest(Path(__file__).read_bytes()), 'errors': [],
        'limits': [
            'Retained-byte/source audit only; no new compiler, CPU or browser execution.',
            'Four native C cells and 29 controls; no 28-cell MINIX matrix, operating-system or hardware claim.',
            'Compiler package source and clean runner/harness source retain distinct identities.',
            'The compiler staging archive is a separately identified copy, not the original package or Actions ZIP.',
            'Recorded host build-tool identities/version output are preserved; their binaries are not retained or independently rebuilt.',
            'Independent fixed controls and original output bytes are checked; a result receipt is not a CPU instruction trace.',
            'Git inventories are checked against pinned objects, independent of the current working tree.'
        ]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--evidence-dir', required=True, type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    try:
        result = audit(args)
    except Exception as error:
        result = {'schemaVersion': 1, 'status': 'failed', 'revision': args.revision,
                  'errors': [type(error).__name__ + ': ' + str(error)],
                  'auditor': digest(Path(__file__).read_bytes())}
    if args.output:
        require(not args.output.exists(), 'audit output already exists; preserve the earlier observation')
        args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({key: result[key] for key in ('status', 'source', 'compilerSource', 'summary',
                      'actualExecutionObservations', 'errors') if key in result}, indent=2))
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
