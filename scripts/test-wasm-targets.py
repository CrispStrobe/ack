#!/usr/bin/env python3
"""Compare every advertised Wasm language x target cell with native ACK.

Two fixtures per language and both advertised optimization levels must compile
and produce identical bytes. Execution is a separate measurement using available
native runners. Integer profiles use the canonical self-checking fixtures and
can execute under the explicitly supplied CPU runner. The original CP/M suite supplies broader API and application controls.
"""
import argparse
import asyncio
import base64
from functools import partial
import hashlib
from http.server import ThreadingHTTPServer
import importlib.util
from importlib.metadata import version
import json
import math
import os
from pathlib import Path
import platform
import re
import runpy
import shutil
import sys
import struct
import threading
from types import SimpleNamespace

from brickwright_provenance import inventory_hash, sha256, source_metadata, staged_inventory
from target_data_model import validate_data_model, verify_data_model
from dos_execution import (prepare_dos_runner, execute_dos_artifact,
                           verify_dos_runner, verify_dos_execution)

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / 'tests/wasm'
SPEC = importlib.util.spec_from_file_location('ack_wasm_base', ROOT / 'scripts/test-wasm.py')
BASE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BASE)
LANGUAGES = ('c', 'pascal', 'modula2', 'basic', 'fortran', 'occam', 'algol68')
HARNESS = ('scripts/test-wasm-targets.py', 'scripts/dos_execution.py',
           'tests/occam/dos-runner.s', 'tests/wasm/dos-dpmi-probe.s',
           'tests/wasm/target-contract.mjs', 'tests/wasm/target-node.mjs')
MINIX_PROFILE = 'm68000-soft-float-v1'
MINIX_HARNESS = ('scripts/test-minix68k-pilot.py', 'tests/minix68k/pilot-controls.c')
EM_IMAGE_MODELS = {'em22': (2, 2), 'em24': (2, 4), 'em44': (4, 4), 'emvm': (2, 2)}
# ELF e_machine and EI_DATA values for the maintained Linux output profiles.
LINUX_ELF_HEADERS = {'linux386': (3, 'little'), 'linux68000': (4, 'big'),
                     'linux68k': (4, 'big'), 'linuxmips': (8, 'little'),
                     'linuxppc': (20, 'big')}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def fixtures():
    chosen = {'hello', 'integers', 'pascal-hello', 'pascal-integers',
              'modula2-hello', 'modula2-integers', 'basic-hello', 'basic-integers',
              'fortran-hello', 'fortran-integers'}
    result = [fixture for fixture in BASE.cases() if fixture['id'] in chosen]
    require(len(result) == 10, 'review the two maintained console fixtures per language')
    for fixture in result:
        fixture['profile'] = 'console'
        if fixture['id'] == 'integers':
            # CP/M's original unsigned-int wrap oracle assumes a 16-bit int.
            # An explicit unsigned-short conversion preserves it on both ACK
            # integer-width models without target-dependent expected text.
            original = fixture['files']['main.c']
            before = 'name, sum, product, wrap + 1U);'
            after = 'name, sum, product, (unsigned int)(unsigned short)(wrap + 1U));'
            require(original.count(before) == 1, 'portable C adaptation no longer applies uniquely')
            fixture['files']['main.c'] = original.replace(before, after)
            fixture['derivation'] = {'path': 'tests/wasm/integers.c',
                'sourceSha256': hashlib.sha256(original.encode()).hexdigest(),
                'replacement': {'before': before, 'after': after}}
    for language, extension, names in (
            ('c', 'c', ('arithmetic', 'arrays')),
            ('pascal', 'p', ('arithmetic', 'arrays')),
            ('modula2', 'mod', ('arithmetic', 'arrays')),
            ('basic', 'bas', ('arithmetic', 'branches')),
            ('fortran', 'f', ('core', 'arrays'))):
        for name in names:
            path = (ROOT / 'tests/fortran' / ('integer-' + name + '.f') if language == 'fortran'
                    else ROOT / 'tests/smallboard-runtime' / (language + '-' + name + '.' + extension))
            entrypoint = 'main.' + extension
            result.append({'id': language + '-integer-' + name, 'language': language,
                'profile': 'integer', 'files': {entrypoint: path.read_text()},
                'entrypoints': [entrypoint], 'expectedOutput': '',
                'source': {'path': path.relative_to(ROOT).as_posix(), 'sha256': sha256(path)},
                'scope': 'Self-checking integer, array and control-flow program; no ordinary console output. '
                         'The small-board runtime gate separately checks deliberate failing controls.'})
    for name, expected in (('hello', 'ACK\n'), ('channels', '100000\nABCD\n')):
        path = ROOT / 'tests/occam' / (name + '.ocm')
        result.append({'id': 'occam-' + name, 'language': 'occam', 'profile': 'console',
            'files': {'main.ocm': path.read_text()}, 'entrypoints': ['main.ocm'],
            'expectedOutput': expected,
            'source': {'path': path.relative_to(ROOT).as_posix(), 'sha256': sha256(path)},
            'scope': 'Restored Occam frontend and target-specific coroutine runtime; channels fixture '
                     'checks arithmetic, nested PAR, replicated ALT and byte/word channel transfers.'})
    for name, source in (('arithmetic', 'integers.ocm'), ('arrays', 'arrays.ocm')):
        path = ROOT / 'tests/occam-i51' / source
        result.append({'id': 'occam-integer-' + name, 'language': 'occam', 'profile': 'integer',
            'files': {'main.ocm': path.read_text()}, 'entrypoints': ['main.ocm'], 'expectedOutput': '',
            'source': {'path': path.relative_to(ROOT).as_posix(), 'sha256': sha256(path)},
            'scope': 'Checked integer/array program in the measured three-console-channel i51 profile; '
                     'exact CPU exit status and deliberate failing expectations are qualified separately.'})
    for name, entrypoint, expected in (
            ('hello', 'main.8', 'ACK Algol 68\n'),
            ('runtime', 'main.a68', 'Algol 68 runtime: 18 checks, 0 failures\n')):
        path = ROOT / 'tests/a68-bootstrap' / (name + '.8')
        result.append({'id': 'algol68-' + name, 'language': 'algol68', 'profile': 'console',
            'files': {entrypoint: path.read_text()}, 'entrypoints': [entrypoint],
            'expectedOutput': 'STARTING ...\n' + expected
                + '\n ... AND YET ANOTHER ALGOL68 PROGRAM RUNS TO COMPLETION\n',
            'source': {'path': path.relative_to(ROOT).as_posix(), 'sha256': sha256(path)},
            'scope': 'Real Algol 68S compiler image and runtime, including arrays, recursive procedures, '
                     'strings, integer arithmetic and binary64 operations. Both native source suffixes are checked.'})
    return result


def validate_capabilities(capabilities):
    require(isinstance(capabilities, dict), 'invalid package capabilities')
    global_languages = capabilities.get('languages')
    require(isinstance(global_languages, list) and global_languages
            and all(isinstance(item, str) and item in LANGUAGES for item in global_languages)
            and global_languages == [item for item in LANGUAGES if item in global_languages],
            'package languages must be a nonempty canonical subset')
    targets = capabilities.get('targets')
    require(isinstance(targets, list) and targets
            and all(isinstance(item, str) and re.fullmatch(r'[a-z][a-z0-9]*', item) for item in targets)
            and len(set(targets)) == len(targets), 'invalid target catalog')
    details = capabilities.get('targetDetails')
    require(isinstance(details, dict) and set(details) == set(targets), 'targetDetails must exactly cover targets')
    has_models = 'dataModelSchemaVersion' in capabilities
    require(not has_models or type(capabilities['dataModelSchemaVersion']) is int
            and capabilities['dataModelSchemaVersion'] == 1, 'unsupported declared data model schema')
    observed_languages = set()
    for target in targets:
        detail = details[target]
        require(isinstance(detail, dict), target + ': invalid target details')
        require(('dataModel' in detail) == has_models, target + ': missing or mixed declared data models')
        if has_models:
            validate_data_model(detail['dataModel'], target)
        languages = detail.get('languages')
        require(isinstance(languages, list) and languages
                and all(isinstance(item, str) and item in global_languages for item in languages)
                and languages == [item for item in global_languages if item in languages],
                target + ': languages must be a nonempty canonical subset of package languages')
        observed_languages.update(languages)
        require(detail.get('optimization') == [0, 1], target + ': review optimization coverage')
        extension = detail.get('extension')
        require(isinstance(extension, str) and re.fullmatch(r'\.[a-z0-9]+', extension),
                target + ': invalid extension')
        require(type(detail.get('maxArtifactBytes')) is int and detail['maxArtifactBytes'] > 0,
                target + ': missing artifact limit')
        require(isinstance(detail.get('stages'), list) and detail['stages'], target + ': missing stage closure')
        if 'algolRuntimeProfile' in detail:
            require(target == 'minix68k' and 'algol68' in languages
                    and detail['algolRuntimeProfile'] == MINIX_PROFILE,
                    target + ': invalid Algol runtime profile')
        profiles = detail.get('languageProfiles', {})
        require(isinstance(profiles, dict) and set(profiles) <= set(languages), target + ': invalid profiles')
        for language, profile in profiles.items():
            require(profile == 'console' or (language in ('c', 'pascal', 'modula2', 'basic', 'fortran', 'occam') and profile == 'integer'),
                    target + ': no maintained fixtures for language profile')
    require(observed_languages == set(global_languages),
            'package language catalog must equal the union of advertised target languages')


def cell_key(cell):
    return cell['target'], cell['language'], cell['id'], cell['optimize']


def cell_directory(args, host, cell):
    return args.output / host / cell['target'] / (cell['id'] + '-O' + str(cell['optimize']))


def artifact_record(path, args):
    return {'path': path.relative_to(args.output).as_posix(), 'bytes': path.stat().st_size, 'sha256': sha256(path)}


def linked_image_header(target, artifact):
    if target not in EM_IMAGE_MODELS and target not in LINUX_ELF_HEADERS:
        return {'status': 'not-checked', 'reason': 'no independent linked-image header check for this target'}
    with artifact.open('rb') as stream:
        header = stream.read(52)
    if target in EM_IMAGE_MODELS:
        word, pointer = EM_IMAGE_MODELS[target]
        details = {'format': 'EM load image', 'version': 3, 'wordBytes': word, 'pointerBytes': pointer}
        # Skip the flags field. Check the unresolved-reference count, version,
        # model and complete fixed header independently of the compiler report.
        valid = (len(header) >= 16 + 8 * pointer and header[:2] == b'\xad\x0e'
                 and header[4:12] == bytes((0, 0, 3, 0, word, 0, pointer, 0)))
    else:
        machine, byte_order = LINUX_ELF_HEADERS[target]
        data_encoding = 1 if byte_order == 'little' else 2
        details = {'format': 'ELF32', 'machine': machine, 'byteOrder': byte_order, 'type': 'ET_EXEC'}
        valid = (len(header) == 52 and header[:7] == b'\x7fELF\x01' + bytes((data_encoding, 1))
                 and int.from_bytes(header[16:18], byte_order) == 2
                 and int.from_bytes(header[18:20], byte_order) == machine
                 and int.from_bytes(header[20:24], byte_order) == 1
                 and int.from_bytes(header[40:42], byte_order) == 52)
    if valid:
        return {'status': 'passed', **details}
    return {'status': 'failed', 'expected': details, 'observedHeaderHex': header.hex()}


def qualify_linked_output(cell, artifact, fixture, runner, args):
    cell['linkedImage'] = linked_image_header(cell['target'], artifact)
    if cell['linkedImage']['status'] == 'failed':
        cell['execution'] = {'status': 'not-run', 'reason': 'linked image header check failed'}
    else:
        cell['execution'] = execute_artifact(artifact, fixture, runner, args, cell)


def runner_catalog(args, targets):
    catalog = {target: {'status': 'unavailable', 'reason': 'no execution runner qualified by this harness'}
               for target in targets}
    if args.minix68k_emu:
        require('minix68k' in catalog and args.minix68k_emu.is_file()
                and os.access(args.minix68k_emu, os.X_OK), 'requested MINIX68K runner or target missing')
        catalog['minix68k'] = {'status': 'available', 'kind': 'minix68k-application',
                             'command': [str(args.minix68k_emu)], 'sha256': sha256(args.minix68k_emu)}
    if args.dosbox and 'msdos86' in catalog:
        catalog['msdos86'] = prepare_dos_runner(
            args.native_ack, args.dosbox, args.dosbox_flavor,
            args.output / 'dos-runner', args.timeout, args.dos_dependency_receipt)
    if args.cwsdpmi and 'msdos386' in catalog:
        catalog['msdos386'] = prepare_dos_runner(
            args.native_ack, args.dosbox, args.dosbox_flavor,
            args.output / 'dos386-runner', args.timeout, args.dos_dependency_receipt,
            target='msdos386', cwsdpmi=args.cwsdpmi)
    if 'cpm' in catalog:
        require(args.emu.is_file() and os.access(args.emu, os.X_OK), 'required native CP/M runner missing')
        catalog['cpm'] = {'status': 'available', 'kind': '8080-cpm', 'command': [str(args.emu)],
                          'sha256': sha256(args.emu), 'normalizeCRLF': True}
    if args.pc86_emu and 'pc86' in catalog:
        require(args.pc86_emu.is_file() and os.access(args.pc86_emu, os.X_OK), 'requested pc86 BIOS runner missing')
        catalog['pc86'] = {'status': 'available', 'kind': 'pc86-bios',
            'command': [str(args.pc86_emu)], 'sha256': sha256(args.pc86_emu),
            'normalizeCRLF': False, 'normalizeLFCR': True, 'pc86BootLoop': True,
            'guestExitStatusUnavailable': True,
            'adapterSha256': sha256(ROOT / 'scripts/test-occam-bare-platforms.py')}
    if args.eater65c02_board and 'eater65c02' in catalog:
        board = args.eater65c02_board.resolve()
        machine = board / 'src/m6502-machine.js'
        require(machine.is_file(), 'requested Eater 65C02 board source missing')
        adapter = ROOT / 'plat/eater65c02/tools/run-rom.mjs'
        node = shutil.which(args.node)
        require(node is not None, 'requested Eater 65C02 runner needs Node')
        catalog['eater65c02'] = {'status': 'available', 'kind': 'eater65c02-via',
            'command': [node, str(adapter), '--bw-board', str(board), '--quiet'],
            'sha256': sha256(Path(node)), 'adapterSha256': sha256(adapter),
            'boardSource': staged_inventory(board / 'src'),
            'normalizeCRLF': True, 'guestExitStatusUnavailable': True}
    if args.z80_emu and 'z80bench' in catalog:
        require(args.z80_emu.is_file() and os.access(args.z80_emu, os.X_OK), 'requested z80bench CPU runner missing')
        catalog['z80bench'] = {'status': 'available', 'kind': '8080-z80bench',
            'command': [str(args.z80_emu), '-i', '0', '-n', '100000000'],
            'sha256': sha256(args.z80_emu), 'normalizeCRLF': False,
            'guestExitStatusUnavailable': True}
    if args.z80native_python and 'z80native' in catalog:
        python = args.z80native_python.absolute()
        require(python.is_file() and os.access(python, os.X_OK), 'requested Z80 Python interpreter missing')
        runner = ROOT / 'scripts/z80native-run.py'
        version_probe = BASE.command([str(python), '-c',
            'import z80; from importlib.metadata import version; print(version("z80"))'], ROOT, 10)
        require(version_probe['exitCode'] == 0 and not version_probe['timedOut'],
                'requested Python interpreter cannot import the z80 package')
        catalog['z80native'] = {'status': 'available', 'kind': 'z80native-port0',
            'command': [str(python), str(runner), '-q'], 'sha256': sha256(python),
            'scriptSha256': sha256(runner), 'z80Version': version_probe['stdout'].strip(),
            'normalizeCRLF': False, 'guestExitStatusUnavailable': True}
    for target, name in [('linux386', 'qemu-i386'), ('linux68k', 'qemu-m68k'),
                         ('linux68000', 'qemu-m68k'),
                         ('linuxmips', 'qemu-mipsel'), ('linuxppc', 'qemu-ppc')]:
        if target not in catalog:
            continue
        executable = shutil.which(name)
        if executable:
            path = Path(executable).resolve()
            observed = BASE.command([str(path), '--version'], ROOT, 10)
            cpu_args = ['-cpu', 'm68000'] if target == 'linux68000' else []
            catalog[target] = {'status': 'available', 'kind': name, 'command': [str(path), *cpu_args],
                'sha256': sha256(path), 'version': observed, 'normalizeCRLF': False}
        elif target == 'linux386' and platform.system() == 'Linux' and platform.machine() in ('x86_64', 'i386', 'i686'):
            catalog[target] = {'status': 'available', 'kind': 'native-linux-i386', 'command': [],
                'host': platform.platform(), 'normalizeCRLF': False}
        else:
            catalog[target] = {'status': 'unavailable', 'reason': name + ' is not installed'}
    if args.emvm:
        require(args.emvm.is_file() and os.access(args.emvm, os.X_OK), 'requested EM runner missing')
        for target in ('em22', 'emvm'):
            if target in catalog:
                catalog[target] = {'status': 'available', 'kind': 'ack-emvm', 'command': [str(args.emvm)],
                    'sha256': sha256(args.emvm), 'normalizeCRLF': False}
    if args.em_int and any(target in catalog for target in ('em22', 'em24', 'em44')):
        require(args.em_int.is_file() and os.access(args.em_int, os.X_OK), 'requested checked EM interpreter missing')
        for target in ('em22', 'em24', 'em44'):
            if target in catalog:
                catalog[target] = {'status': 'available', 'kind': 'ack-em-interpreter', 'command': [str(args.em_int)],
                    'sha256': sha256(args.em_int), 'normalizeCRLF': False, 'diagnosticLog': 'int.mess'}
    if args.emvm_host and 'emvm' in catalog:
        require(args.emvm_host.is_file() and os.access(args.emvm_host, os.X_OK),
                'requested EM host with real I/O missing')
        catalog['emvm'] = {'status': 'available', 'kind': 'ack-emvm-host',
            'command': [str(args.emvm_host)], 'sha256': sha256(args.emvm_host),
            'normalizeCRLF': False}
    if args.i51_emu:
        require(args.i51_emu.is_file() and os.access(args.i51_emu, os.X_OK), 'requested i51 runner missing')
        for target, part in (('mcs51', 2), ('stc12', 0), ('stc15', 1), ('stc89', 2), ('stc15w', 3)):
            if target in catalog:
                catalog[target] = {'status': 'available', 'kind': 'emu8051-stc',
                    'command': [str(args.i51_emu), '-p', str(part), '-n', '100000000'],
                    'sha256': sha256(args.i51_emu), 'normalizeCRLF': False,
                    'exitStatusByte': True,
                    'cpuModel': '8052-compatible core' if target == 'mcs51' else target}
    return catalog


def minix_controls(args, report, checkpoint):
    pilot = args.minix_pilot
    pilot_args = args.minix_args
    controls = {'controls': []}
    directory = args.output / 'minix68k-controls'
    report['minix68kControls'] = {'path': directory.name, 'controls': controls['controls']}
    directory.mkdir()
    control_args = SimpleNamespace(**(vars(pilot_args) | {'output': directory}))
    pilot['guest_controls'](control_args, controls, checkpoint)
    pilot['loader_controls'](control_args, controls, checkpoint)
    require(len(controls['controls']) == 28, 'incomplete MINIX68K negative or positive controls')


def execute_artifact(artifact, fixture, runner, args, cell):
    if fixture['expectedOutput'] is None:
        return {'status': 'not-run', 'reason': fixture['executionLimitation']}
    if runner['status'] != 'available':
        return {'status': 'not-run', 'reason': runner['reason']}
    if runner.get('profile') and fixture['profile'] != runner['profile']:
        return {'status': 'not-run', 'reason': 'This CPU gate qualifies the integer profile; console/runtime suites are separate.'}
    if (runner.get('guestExitStatusUnavailable') and fixture['expectedOutput'] == ''
            and fixture['id'] not in ('fortran-integer-core', 'fortran-integer-arrays')):
        return {'status': 'not-run', 'reason': 'This bare-metal runner has no guest exit status; '
                'the no-output fixture lacks an independently checked failure diagnostic.'}
    if runner['kind'] == 'minix68k-application':
        execute = args.minix_pilot['execute']
        successful = args.minix_pilot['successful']
        expected = fixture['expectedOutput'].encode()
        observation = execute(args.minix_args, artifact, artifact.parent / 'minix68k-execution')
        passed = successful(observation, expected)
        result = {'runner': runner['kind'], 'expectedOutput': fixture['expectedOutput'],
                  'observation': observation}
        if cell.get('runtimeProfile') == MINIX_PROFILE:
            with artifact.open('rb') as program:
                header = program.read(32)
            reserve = None
            if len(header) == 32:
                _, _, text, data, bss, _, allocation, _ = struct.unpack('>8I', header)
                reserve = allocation - text - data - bss
            relocated = execute(args.minix_args, artifact, artifact.parent / 'minix68k-relocated',
                                base=args.minix_pilot['SECOND_BASE'])
            passed = passed and reserve == 16384 and successful(relocated, expected)
            result.update(stackAndHeapBytes=reserve, relocatedObservation=relocated)
        result['status'] = 'passed' if passed else 'failed'
        return result
    if runner['kind'] in ('dos86', 'dos386'):
        return execute_dos_artifact(artifact, fixture['expectedOutput'], runner,
                                    artifact.parent / 'dos-execution', args.timeout)
    artifact.chmod(artifact.stat().st_mode | 0o100)
    command = [*runner['command'], str(artifact)]
    diagnostic_log = artifact.parent / runner['diagnosticLog'] if runner.get('diagnosticLog') else None
    if diagnostic_log:
        diagnostic_log.unlink(missing_ok=True)
    try:
        if runner.get('pc86BootLoop'):
            spec = importlib.util.spec_from_file_location('ack_pc86_probe', ROOT / 'scripts/test-occam-bare-platforms.py')
            probe = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(probe)
            observation = probe.run_pc(command, artifact.parent, os.environ, b'', timeout=args.timeout)
            result = {'command': command, 'timeoutSeconds': args.timeout,
                'exitCode': observation['exitCode'], 'timedOut': observation['timedOut'],
                'stdout': bytes.fromhex(observation['stdoutHex']).decode('utf-8', 'replace'),
                'stderr': bytes.fromhex(observation['stderrHex']).decode('utf-8', 'replace'),
                'guestStdout': bytes.fromhex(observation['bodyHex'] or '').decode('utf-8', 'replace'),
                'bootObservation': observation,
                'expectedTermination': 'observed boot terminal loop; host emulator then terminated'}
            normal_termination = (observation['reachedBootTerminalLoop']
                                  and observation['bodyHex'] is not None
                                  and observation['inputFlagsBefore'] == observation['inputFlagsAfter'])
        else:
            result = BASE.command(command, artifact.parent, args.timeout)
            normal_termination = result['exitCode'] == 0
    except OSError as error:
        return {'status': 'failed', 'command': command, 'error': str(error), 'runner': runner['kind']}
    expected = fixture['expectedOutput'] + ('\0' if runner.get('exitStatusByte') else '')
    result.update(expectedOutput=expected, expectedExitCode=None if runner.get('pc86BootLoop') else 0,
                  runner=runner['kind'], guestExitStatusAvailable=not runner.get('guestExitStatusUnavailable', False))
    actual = result.get('guestStdout', result['stdout'])
    if runner['normalizeCRLF']:
        actual = actual.replace('\r\n', '\n')
    if runner.get('normalizeLFCR'):
        actual = actual.replace('\n\r', '\n')
    result['normalizedOutput'] = actual
    result['status'] = 'passed' if (not result['timedOut'] and normal_termination
        and actual == expected and result['stderr'] == '') else 'failed'
    if diagnostic_log:
        if diagnostic_log.is_file():
            result['interpreterLog'] = artifact_record(diagnostic_log, args)
            text = diagnostic_log.read_text(errors='replace')
            result['interpreterWarnings'] = [int(value) for value in re.findall(r'^\(Warning (\d+),', text, re.MULTILINE)]
            result['interpreterTrapWarnings'] = text.count('(Warning): Trap occurred')
        else:
            result['status'] = 'failed'
            result['error'] = 'checked EM interpreter did not retain its diagnostic log'
    return result


def native_oracles(args, cells, fixture_by_id, runners, report, checkpoint):
    for cell in cells:
        fixture = fixture_by_id[cell['id']]
        directory = cell_directory(args, 'native', cell)
        directory.mkdir(parents=True, exist_ok=True)
        for name, content in fixture['files'].items():
            path = directory / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        artifact = directory / cell['filename']
        artifact.unlink(missing_ok=True)
        flags = ['-soft-float'] if cell.get('runtimeProfile') == MINIX_PROFILE else []
        command = [str(args.native_ack), '-m' + cell['target'], '-O' + str(cell['optimize']),
                   *flags, '-o', artifact.name, *fixture['entrypoints']]
        compiled = BASE.command(command, directory, args.timeout,
                                dict(os.environ, ACKDIR=str(args.native_ack.parent.parent)))
        compiled['status'] = 'passed' if (not compiled['timedOut'] and compiled['exitCode'] == 0
            and artifact.is_file() and 0 < artifact.stat().st_size <= cell['maxArtifactBytes']) else 'failed'
        row = {**cell, 'compile': compiled}
        BASE.write_json(directory / 'compile.json', compiled)
        if compiled['status'] == 'passed':
            row['artifact'] = artifact_record(artifact, args)
            qualify_linked_output(row, artifact, fixture, runners[cell['target']], args)
        else:
            row['execution'] = {'status': 'not-run', 'reason': 'native compilation failed'}
        BASE.write_json(directory / 'execution.json', row['execution'])
        report['nativeCells'].append(row)
        checkpoint()
        print('native ' + '/'.join(map(str, cell_key(cell))) + ': compile=' + compiled['status']
              + ', execution=' + row['execution']['status'], flush=True)


async def browser_suite(args, input_file, expected_cells):
    from playwright.async_api import async_playwright
    server = ThreadingHTTPServer(('127.0.0.1', 0),
        partial(BASE.HarnessHandler, package=args.package, case_file=input_file))
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = 'http://127.0.0.1:' + str(server.server_port)
    observation = {'requests': [], 'externalRequests': [], 'pageErrors': [], 'console': [], 'workers': []}
    raw_path = args.output / (args.browser + '-raw.json')
    try:
        async with async_playwright() as playwright:
            options = {'headless': True}
            if args.executable:
                options['executable_path'] = str(args.executable)
            browser = await getattr(playwright, args.browser).launch(**options)
            try:
                context = await browser.new_context()
                page = await context.new_page()
                page.on('console', lambda message: observation['console'].append({'type': message.type, 'text': message.text}))
                page.on('pageerror', lambda error: observation['pageErrors'].append(str(error)))
                page.on('worker', lambda worker: observation['workers'].append(worker.url))

                async def local_only(route):
                    url = route.request.url
                    if not url.startswith(origin + '/'):
                        observation['externalRequests'].append(url)
                        await route.abort()
                    else:
                        observation['requests'].append({'url': url[len(origin):], 'method': route.request.method})
                        await route.continue_()

                async def checkpoint(_source, progress):
                    BASE.write_json(raw_path, progress)

                await page.expose_binding('saveTargetProgress', checkpoint)
                await context.route('**/*', local_only)
                await page.goto(origin + '/')
                result = await asyncio.wait_for(page.evaluate('''async () => {
                    const {createCompiler, getCompilerCapabilities} = await import('/package/ack.mjs');
                    const {qualifyTargets} = await import('/tests/target-contract.mjs');
                    const input = await (await fetch('/cases.json')).json();
                    let ticks = 0;
                    const timer = setInterval(() => ticks++, 10);
                    try {
                        const result = await qualifyTargets(createCompiler, getCompilerCapabilities, input,
                            location.origin + '/package/', report => {
                                if (report.cells.length % 8 === 0) return window.saveTargetProgress(report);
                            });
                        result.mainThreadTimerTicks = ticks;
                        return result;
                    } finally { clearInterval(timer); }
                }'''), timeout=max(120, args.timeout * expected_cells + 60))
                result['engine'] = {'name': args.browser, 'version': browser.version,
                                    'playwrightVersion': version('playwright')}
                # Preserve the completed compiler receipt even if an observation
                # invariant fails. The last periodic checkpoint may still say
                # "running" and omit the final worker failures.
                result['observation'] = observation
                BASE.write_json(raw_path, result)
                require(not observation['externalRequests'], 'browser attempted external requests')
                require(not observation['pageErrors'], 'browser recorded page errors')
                require(len(observation['workers']) == expected_cells and
                    all(url == origin + '/package/worker.mjs' for url in observation['workers']),
                    'browser did not start one dedicated compiler worker per cell: '
                    + str(len(observation['workers'])) + ' observed, '
                    + str(expected_cells) + ' required')
                require(result['mainThreadTimerTicks'] > 0, 'browser responsiveness was not observed')
                await context.close()
                return result
            finally:
                await browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        BASE.write_json(args.output / (args.browser + '-observation.json'), observation)


def validate_engine(name, engine, expected, fixture_by_id, runners, args):
    require(engine.get('status') in ('passed', 'failed'), name + ': incomplete matrix receipt')
    require(engine['status'] == ('passed' if all(cell.get('status') == 'passed'
            for cell in engine['cells']) else 'failed'), name + ': inconsistent matrix status')
    native = {cell_key(cell): cell for cell in expected}
    seen = set()
    for cell in engine['cells']:
        key = cell_key(cell)
        require(key in native and key not in seen, name + ': unexpected or duplicate cell ' + repr(key))
        seen.add(key)
        reference = native[key]
        require(cell.get('profile') == reference['profile']
                and cell.get('runtimeProfile') == reference.get('runtimeProfile'),
                name + ': wrong qualification profile')
        directory = cell_directory(args, name, cell)
        directory.mkdir(parents=True, exist_ok=True)
        if cell.get('status') != 'passed':
            cell['byteComparison'] = {'status': 'not-run', 'reason': 'hosted compilation failed'}
            cell['execution'] = {'status': 'not-run', 'reason': 'hosted compilation failed'}
            BASE.write_json(directory / 'compile.json', cell)
            continue
        require(cell.get('filename') == reference['filename'], name + ': wrong artifact filename')
        data = base64.b64decode(cell.pop('artifactBase64'), validate=True)
        require(0 < len(data) <= reference['maxArtifactBytes'], name + ': invalid artifact size')
        artifact = directory / cell['filename']
        artifact.write_bytes(data)
        cell['artifact'] = artifact_record(artifact, args)
        if reference['compile']['status'] != 'passed':
            cell['byteComparison'] = {'status': 'not-run', 'reason': 'native compilation failed'}
        else:
            original = (args.output / reference['artifact']['path']).read_bytes()
            cell['byteComparison'] = {'status': 'passed' if data == original else 'failed',
                                      'nativeSha256': reference['artifact']['sha256']}
        qualify_linked_output(cell, artifact, fixture_by_id[cell['id']], runners[cell['target']], args)
        BASE.write_json(directory / 'compile.json', {key: value for key, value in cell.items() if key != 'execution'})
        BASE.write_json(directory / 'execution.json', cell['execution'])
        print(name + ' ' + '/'.join(map(str, key)) + ': bytes=' + cell['byteComparison']['status']
              + ', execution=' + cell['execution']['status'], flush=True)
    require(seen == set(native), name + ': omitted required matrix cells')
    return engine


def summarize(report):
    groups = {'native': report['nativeCells']}
    groups.update({name: engine['cells'] for name, engine in report['engines'].items()})
    result = {}
    for name, cells in groups.items():
        result[name] = {'cells': len(cells),
            'compiled': sum((cell.get('compile', {}).get('status') if name == 'native'
                else cell.get('status')) == 'passed' for cell in cells),
            'nativeByteMatches': sum(cell.get('byteComparison', {}).get('status') == 'passed' for cell in cells),
            'linkedImagesChecked': sum(cell.get('linkedImage', {}).get('status') in ('passed', 'failed') for cell in cells),
            'linkedImagesFailed': sum(cell.get('linkedImage', {}).get('status') == 'failed' for cell in cells),
            'executionsPassed': sum(cell['execution']['status'] == 'passed' for cell in cells),
            'executionsFailed': sum(cell['execution']['status'] == 'failed' for cell in cells),
            'executionsNotRun': sum(cell['execution']['status'] == 'not-run' for cell in cells)}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, default=ROOT / '.obj/wasm/package')
    parser.add_argument('--native-ack', type=Path, default=ROOT / '.obj/wasm/native/staging/bin/ack')
    parser.add_argument('--emu', type=Path, default=ROOT / '.obj/wasm/native/plat/cpm/emu/+emu/emu')
    parser.add_argument('--minix68k-emu', type=Path,
                        help='require all MINIX68K guest executions with the source-matched native runner')
    parser.add_argument('--pc86-emu', type=Path, help='require pc86 BIOS execution and exact boot terminal-loop observation')
    parser.add_argument('--eater65c02-board', type=Path,
                        help='require Eater 65C02 ROM execution through the bw-board VIA console')
    parser.add_argument('--z80-emu', type=Path, help='require z80bench CPU execution with its real port-latch contract')
    parser.add_argument('--z80native-python', type=Path,
                        help='require execution on a Z80 core using this Python interpreter with z80 installed')
    parser.add_argument('--dosbox', type=Path, help='require msdos86 execution with DOS guest status and exact output; add --cwsdpmi for msdos386')
    parser.add_argument('--dosbox-flavor', choices=('dosbox', 'dosbox-x'), default='dosbox-x')
    parser.add_argument('--cwsdpmi', type=Path,
                        help='require msdos386 execution with checked DPMI startup; requires --dosbox')
    parser.add_argument('--dos-dependency-receipt', type=Path,
                        help='pinned DOS test provisioning receipt; requires --dosbox')
    parser.add_argument('--emvm', type=Path, help='also require execution of em22/emvm with this native EM runner')
    parser.add_argument('--em-int', type=Path, help='require em22/em24/em44 execution with the full checked EM interpreter')
    parser.add_argument('--emvm-host', type=Path, help='execute emvm including Occam with the compact host and real I/O')
    parser.add_argument('--i51-emu', type=Path, help='require all advertised fixture profiles on mcs51 and four STC parts')
    parser.add_argument('--output', type=Path, default=ROOT / '.obj/wasm/targets-check')
    parser.add_argument('--targets', nargs='+', help='explicitly scoped subset; default checks every advertised target')
    parser.add_argument('--node', default='node')
    parser.add_argument('--browser', choices=('chromium', 'firefox', 'webkit'), help='also require this browser engine')
    parser.add_argument('--skip-node', action='store_true', help='browser-only host comparison; requires --browser')
    parser.add_argument('--executable', type=Path, help='browser executable override for Playwright')
    parser.add_argument('--timeout', type=float, default=30, help='per-compile and per-execution seconds')
    args = parser.parse_args()
    if args.skip_node and not args.browser:
        parser.error('--skip-node requires a selected browser host')
    if args.dos_dependency_receipt and not args.dosbox:
        parser.error('--dos-dependency-receipt requires --dosbox')
    if args.cwsdpmi and not args.dosbox:
        parser.error('--cwsdpmi requires --dosbox')
    if not math.isfinite(args.timeout) or not 0 < args.timeout <= 300:
        parser.error('--timeout must be finite and between 0 and 300 seconds')
    for attribute in ('package', 'native_ack', 'emu', 'output', 'minix68k_emu', 'emvm', 'em_int', 'emvm_host', 'i51_emu', 'executable', 'pc86_emu', 'z80_emu', 'dosbox', 'cwsdpmi', 'dos_dependency_receipt'):
        if getattr(args, attribute) is not None:
            setattr(args, attribute, getattr(args, attribute).resolve())
    if not args.native_ack.is_file() or not os.access(args.native_ack, os.X_OK):
        parser.error('native ACK executable is missing')
    if not shutil.which(args.node):
        parser.error('Node executable unavailable')
    args.output.mkdir(parents=True, exist_ok=True)
    temporary = args.output / 'tmp'
    temporary.mkdir(exist_ok=True)
    os.environ['TMPDIR'] = str(temporary)
    receipt = args.output / 'qualification.json'
    report = {'schemaVersion': 1, 'status': 'running', 'nativeCells': [], 'engines': {},
        'requestedHosts': ([] if args.skip_node else ['node']) + ([args.browser] if args.browser else []),
        'limitations': ['Fixed fixtures, not language-wide conformance.',
            'An execution pass requires an available runner and an exact checked result; other cells establish compilation and byte identity only.',
            'Hosted artifacts execute in native runners, not in the browser.',
            'Desktop browser qualification does not establish mobile or embedded-webview support.']}
    checkpoint = lambda: BASE.write_json(receipt, report)
    checkpoint()
    try:
        source = source_metadata(ROOT, excluded_paths=BASE.SOURCE_EXCLUDED)
        inventory = BASE.package_inventory(args.package)
        manifest = json.loads((args.package / 'manifest.json').read_text())
        staged = staged_inventory(args.native_ack.parent.parent)
        native_identity = {'ackSha256': sha256(args.native_ack), 'emuSha256': sha256(args.emu),
            'toolchainSha256': staged['sha256'], 'toolchainFileCount': staged['fileCount']}
        BASE.validate_provenance(manifest, source, inventory, native_identity)
        capabilities = manifest['capabilities']
        validate_capabilities(capabilities)
        if 'dataModelSchemaVersion' in capabilities:
            for name, detail in capabilities['targetDetails'].items():
                verify_data_model(ROOT, name, detail['dataModel'])
        targets = args.targets or capabilities['targets']
        require(len(set(targets)) == len(targets) and set(targets) <= set(capabilities['targets']),
                'requested targets must be distinct advertised target IDs')
        if args.minix68k_emu:
            require('minix68k' in targets
                    and capabilities['targetDetails']['minix68k'].get('algolRuntimeProfile') == MINIX_PROFILE,
                    'MINIX68K execution requires the declared software floating-point profile')
            require(args.minix68k_emu.is_file()
                    and manifest.get('nativeMinix68kRunnerSha256') == sha256(args.minix68k_emu),
                    'MINIX68K runner differs from the compiler package build')
            args.minix_pilot = runpy.run_path(str(ROOT / MINIX_HARNESS[0]))
            args.minix_args = SimpleNamespace(runner=args.minix68k_emu, output=args.output,
                staging=args.native_ack.parent.parent, timeout=args.timeout,
                max_instructions=10000000, max_output_bytes=1048576)
        inputs = fixtures()
        fixture_by_id = {fixture['id']: fixture for fixture in inputs}
        cells = []
        for target in targets:
            detail = capabilities['targetDetails'][target]
            for language in detail['languages']:
                profile = detail.get('languageProfiles', {}).get(language, 'console')
                selected = [fixture for fixture in inputs if fixture['language'] == language
                            and fixture['profile'] == profile]
                require(len(selected) == 2, 'missing scalar and console/machine fixtures')
                for fixture in selected:
                    for optimize in detail['optimization']:
                        cells.append({'target': target, 'language': language, 'profile': profile,
                            'id': fixture['id'], 'optimize': optimize,
                            'filename': 'program' + detail['extension'],
                            'maxArtifactBytes': detail['maxArtifactBytes'],
                            **({'runtimeProfile': detail['algolRuntimeProfile']}
                               if language == 'algol68' and 'algolRuntimeProfile' in detail else {})})
        if args.minix68k_emu:
            require(sum(cell['target'] == 'minix68k' for cell in cells) == 28
                    and sum(cell.get('runtimeProfile') == MINIX_PROFILE for cell in cells) == 4,
                    'expected 28 canonical MINIX68K cells including four software-profile cells')
        runners = runner_catalog(args, targets)
        input_file = args.output / 'cases.json'
        BASE.write_json(input_file, {'capabilities': capabilities, 'targets': targets,
            'fixtures': inputs, 'cells': cells, 'timeoutMs': round(args.timeout * 1000)})
        input_identity = artifact_record(input_file, args)
        report.update(compilerSource={key: value for key, value in source.items() if key != 'files'},
            package=inventory, buildManifest=manifest, nativeToolchain=staged, nativeIdentity=native_identity,
            host={'system': platform.platform(), 'python': sys.version}, runners=runners,
            requestedTargets=targets, allAdvertisedTargets=set(targets) == set(capabilities['targets']),
            expectedCells=len(cells), fixtures=[{**{key: value for key, value in fixture.items() if key != 'files'},
                'files': {name: hashlib.sha256(text.encode()).hexdigest() for name, text in fixture['files'].items()}}
                for fixture in inputs], hostedCaseInput=input_identity,
            harness={name: sha256(ROOT / name) for name in
                     HARNESS + (MINIX_HARNESS if args.minix68k_emu else ())}, timeoutSeconds=args.timeout,
            unsupportedLanguages={target: capabilities['targetDetails'][target].get('unsupportedLanguages', {})
                                  for target in capabilities['targets']})
        if args.minix68k_emu:
            minix_controls(args, report, checkpoint)
        native_oracles(args, cells, fixture_by_id, runners, report, checkpoint)
        if not args.skip_node:
            raw_file = args.output / 'node-raw.json'
            raw_file.unlink(missing_ok=True)
            process = BASE.command([args.node, str(FIXTURES / 'target-node.mjs'), str(args.package),
                str(input_file), str(raw_file)], ROOT, max(120, args.timeout * len(cells) + 60))
            BASE.write_json(args.output / 'node-process.json', process)
            require(not process['timedOut'] and process['exitCode'] in (0, 1) and raw_file.is_file(),
                    'Node target matrix process did not complete: ' + json.dumps(process))
            raw_node = json.loads(raw_file.read_text())
            require(raw_node.get('status') in ('passed', 'failed'), 'Node matrix receipt is incomplete')
            require(process['exitCode'] == (0 if raw_node['status'] == 'passed' else 1),
                    'Node exit status disagrees with its matrix receipt')
            report['engines']['node'] = validate_engine('node', raw_node,
                report['nativeCells'], fixture_by_id, runners, args)
            checkpoint()
        if args.browser:
            report['engines'][args.browser] = validate_engine(args.browser,
                asyncio.run(browser_suite(args, input_file, len(cells))),
                report['nativeCells'], fixture_by_id, runners, args)
        require(set(report['engines']) == set(report['requestedHosts']), 'required host comparison was omitted')
        report['summary'] = summarize(report)
        require(source_metadata(ROOT, excluded_paths=BASE.SOURCE_EXCLUDED) == source, 'source changed during qualification')
        require(BASE.package_inventory(args.package) == inventory, 'package changed during qualification')
        require(staged_inventory(args.native_ack.parent.parent) == staged, 'native staging changed during qualification')
        require(sha256(args.emu) == native_identity['emuSha256'], 'CP/M runner changed during qualification')
        require(artifact_record(input_file, args) == input_identity, 'fixture input changed during qualification')
        for runner in runners.values():
            if runner.get('kind') in ('dos86', 'dos386'):
                verify_dos_runner(runner)
            if runner.get('kind') == 'eater65c02-via':
                require(sha256(Path(runner['command'][1])) == runner['adapterSha256'],
                        'Eater 65C02 adapter changed during qualification')
                require(staged_inventory(args.eater65c02_board.resolve() / 'src') == runner['boardSource'],
                        'Eater 65C02 board source changed during qualification')
            if 'sha256' in runner:
                require(sha256(Path(runner['command'][0])) == runner['sha256'], 'execution runner changed during qualification')
            if runner.get('kind') == 'z80native-port0':
                require(sha256(Path(runner['command'][1])) == runner['scriptSha256'],
                        'Z80 runner script changed during qualification')
        retained = []
        for group in [report['nativeCells'], *(engine['cells'] for engine in report['engines'].values())]:
            for cell in group:
                if 'artifact' in cell:
                    actual = artifact_record(args.output / cell['artifact']['path'], args)
                    require(actual == cell['artifact'], 'retained artifact changed during qualification')
                    if cell['execution'].get('runner') in ('dos86', 'dos386') and cell['execution']['status'] == 'passed':
                        verify_dos_execution(cell['execution'],
                            (args.output / cell['artifact']['path']).parent / 'dos-execution')
                    retained.append(actual)
        report['retainedArtifacts'] = {'fileCount': len(retained),
            'sha256': inventory_hash(sorted(retained, key=lambda item: item['path']))}
        failures = []
        for name, summary in report['summary'].items():
            if summary['compiled'] != len(cells) or summary['linkedImagesFailed'] or summary['executionsFailed'] or (
                    name != 'native' and summary['nativeByteMatches'] != len(cells)):
                failures.append(name)
        for target, requested, field in (
                ('minix68k', args.minix68k_emu, 'requiredMinix68kExecutions'),
                ('msdos86', args.dosbox, 'requiredDos86Executions'),
                ('msdos386', args.cwsdpmi, 'requiredDos386Executions'),
                ('eater65c02', args.eater65c02_board, 'requiredEater65C02Executions'),
                ('z80native', args.z80native_python, 'requiredZ80NativeExecutions')):
            if not requested or target not in targets:
                continue
            required_executions = sum(cell['target'] == target for cell in cells)
            groups = {'native': report['nativeCells'],
                      **{name: engine['cells'] for name, engine in report['engines'].items()}}
            report[field] = required_executions
            for name, group in groups.items():
                executed_cases = [cell for cell in group if cell['target'] == target
                                and cell['execution']['status'] == 'passed']
                require(len(executed_cases) == required_executions,
                        name + ': a required ' + target + ' execution failed or was omitted')
        require(not failures, 'failed compilation, byte comparison or execution cells: ' + ', '.join(failures))
        report['status'] = 'passed'
    except Exception as error:
        report.update(status='failed', error=str(error))
        raise
    finally:
        checkpoint()
    print('Wasm language/target qualification: ' + str(receipt))


if __name__ == '__main__':
    main()
