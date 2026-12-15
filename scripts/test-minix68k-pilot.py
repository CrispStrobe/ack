#!/usr/bin/env python3
"""Qualify the native MINIX68K C, binary64 or Algol software pilot.

The default mode checks the canonical hello and integers programs and
the guest and loader controls. The binary64 mode checks arithmetic and
comparison at two relocated bases. Both retain compiler, runner and
harness provenance and validate exact guest output and status.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import signal
import struct
import subprocess
import sys
import time

from brickwright_provenance import inventory_hash, source_metadata, staged_inventory

PILOT_SCHEMA_VERSION = 2
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASE = 0x10000
SECOND_BASE = 0x30000
EXPECTED = {'hello': b'ACK wasm C/CPM\n',
            'integers': b'CP/M sum=21 factorial=720 wrap=0\n'}
BINARY64_OPS = ('adf', 'sbf', 'mlf', 'dvf', 'ngf', 'cmf')
BINARY64_HELPERS = {f'.{name}8' for name in BINARY64_OPS}
ALGOL_HELPERS = BINARY64_HELPERS | {'.cif8', '.cfi', '.fef8'}
FP_KERNELS = ('extend', 'compact', 'nrm_ext', 'shifter', 'zrf4', 'zrf8',
              'add_ext', 'sub_ext', 'sft_ext', 'adder', 'mul_ext', 'div_ext', 'cmf8')
ALGOL_FP_KERNELS = ('cfi', 'fef8')
FP_ROOT = ROOT / 'mach/proto/fp'
FP_BYTE_ORDER = ROOT / 'mach/m68k2/libfp'


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def identity(path):
    raw = Path(path).read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + '\n')


def terminate_requested(signum, frame):
    # The outer build gate grants a short SIGTERM cleanup period before its
    # hard timeout. Raising here runs command()'s finally block and stops the
    # active child session rather than leaving it behind after our exit.
    raise RuntimeError('pilot interrupted by signal ' + str(signum))


def recorded(path, root):
    return {'path': Path(path).relative_to(root).as_posix(), **identity(path)}


def command(argv, directory, timeout, stem, environment=None):
    """Retain raw output, bound wall time, and stop surviving descendants."""
    stdout = directory / (stem + '.stdout')
    stderr = directory / (stem + '.stderr')
    start = time.monotonic()
    result = {'command': [str(item) for item in argv], 'timeoutSeconds': timeout,
              'timedOut': False, 'exitCode': None}
    with stdout.open('xb') as out, stderr.open('xb') as err:
        process = subprocess.Popen(argv, cwd=directory, env=environment,
                                   stdout=out, stderr=err, start_new_session=True)
        try:
            try:
                result['exitCode'] = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                result['timedOut'] = True
        finally:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            result['exitCode'] = process.wait()
    result['seconds'] = time.monotonic() - start
    result['stdout'] = {'path': stdout.name, **identity(stdout)}
    result['stderr'] = {'path': stderr.name, **identity(stderr)}
    write_json(directory / (stem + '.json'), result)
    return result


def canonical_fixtures():
    # Use the maintained fixture constructor, including its deliberate
    # unsigned-short adaptation; keep the two independent literal oracles.
    spec = importlib.util.spec_from_file_location('minix_pilot_catalog', ROOT / 'scripts/test-wasm-targets.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fixtures = {row['id']: row for row in module.fixtures()
                if row['language'] == 'c' and row['id'] in EXPECTED}
    require(set(fixtures) == set(EXPECTED), 'exactly the existing two C fixtures are required')
    for name, row in fixtures.items():
        require(row['expectedOutput'].encode() == EXPECTED[name], 'canonical output changed: ' + name)
        require(row['entrypoints'] == ['main.c'] and set(row['files']) == {'main.c'},
                'review changed canonical C fixture shape: ' + name)
    return fixtures


def source_paths():
    fixed = ['scripts/test-minix68k-pilot.py', 'scripts/check-minix68k-pilot.py',
             'scripts/test-wasm-targets.py',
             'scripts/test-wasm.py', 'scripts/brickwright_provenance.py',
             'tests/wasm/hello.c', 'tests/wasm/integers.c',
             'plat/minix68k/boot.s', 'plat/minix68k/build.py',
             'plat/minix68k/cv/cv.c', 'plat/minix/include/minix/type.h',
             'plat/minix68k/libsys/_stsndrec.s', 'plat/minix68k/libsys/_write.c',
             'plat/minix68k/libsys/_brk.c', 'plat/minix68k/libsys/_exit.c',
             'plat/linux68k/emu/build.py', 'plat/linux68k/emu/m68kconf.h']
    for directory in ['tests/minix68k', 'plat/minix68k/emu',
                      'plat/linux68k/emu/musashi']:
        fixed.extend(path.relative_to(ROOT).as_posix()
                     for path in (ROOT / directory).rglob('*')
                     if path.is_file() and '__pycache__' not in path.parts)
    fixed.extend(path.relative_to(ROOT).as_posix() for path in FP_ROOT.glob('*.h'))
    fixed.extend(f'mach/proto/fp/{name}.c' for name in (*FP_KERNELS, *ALGOL_FP_KERNELS))
    fixed.extend(['mach/proto/fp/fptrp.e', 'mach/m68k2/libfp/byte_order.h',
                  'mach/m68k2/libem/fp68881.s', 'tests/a68-bootstrap/hello.8',
                  'tests/a68-bootstrap/runtime.8'])
    return sorted(set(fixed))


def compiler_identity(args):
    receipt_path = args.compiler_receipt or args.staging / 'share/ack/brickwright-build.json'
    require(receipt_path.is_file(), 'a source-bound compiler build receipt is required')
    raw = receipt_path.read_bytes()
    receipt = json.loads(raw)
    require(receipt.get('schemaVersion') == 1, 'unsupported compiler build receipt')
    source = receipt.get('source') or {
        'revision': receipt.get('revision'), 'dirty': receipt.get('dirty'),
        'sha256': receipt.get('sourceTreeSha256'),
        'fileCount': receipt.get('sourceFileCount')}
    require(re.fullmatch(r'[0-9a-f]{40}', source.get('revision', '')) is not None,
            'compiler receipt must identify a full source revision')
    require(source.get('dirty') is False, 'compiler qualification requires clean source')
    actual = staged_inventory(args.staging)
    require(actual == receipt.get('toolchain'), 'actual native staging differs from compiler receipt')
    ack = args.staging / 'bin/ack'
    require(ack.is_file() and os.access(ack, os.X_OK), 'native ACK driver must be executable')
    if 'ackSha256' in receipt:
        require(identity(ack)['sha256'] == receipt['ackSha256'], 'native driver differs from compiler receipt')
    copied = args.output / 'compiler-build.json'
    copied.write_bytes(raw)
    return {'source': source, 'receipt': recorded(copied, args.output),
            'driver': {'path': str(ack), **identity(ack)}, 'toolchain': actual}


def build_program(args, directory, files, optimize=0, defines=()):
    directory.mkdir()
    for name, data in files.items():
        require(Path(name).name == name, 'pilot fixture path must be a basename')
        (directory / name).write_bytes(data.encode() if isinstance(data, str) else data)
    artifact = directory / 'program.out'
    argv = [str(args.staging / 'bin/ack'), '-mminix68k', '-O' + str(optimize),
            *defines, '-o', artifact.name, 'main.c']
    observation = command(argv, directory, args.timeout, 'compile',
                          dict(os.environ, ACKDIR=str(args.staging)))
    require(not observation['timedOut'] and observation['exitCode'] == 0
            and artifact.is_file() and artifact.stat().st_size > 32,
            'native compilation failed: ' + directory.name)
    return artifact, observation


def optimization_probe(args, directory, optimize):
    """Stop at readable EM, where the MINIX driver can omit its optimizer."""
    em = directory / 'optimization.e'
    argv = [args.staging / 'bin/ack', '-v', '-mminix68k', '-O' + str(optimize),
            '-c.e', '-o', em.name, 'main.c']
    observed = command(argv, directory, args.timeout, 'optimization',
                       dict(os.environ, ACKDIR=str(args.staging)))
    require(not observed['timedOut'] and observed['exitCode'] == 0 and em.is_file(),
            'readable EM probe failed: ' + directory.name)
    stdout = (directory / 'optimization.stdout').read_bytes()
    stderr = (directory / 'optimization.stderr').read_bytes()
    require(bool(stdout) != bool(stderr), 'expected one verbose driver stream: ' + directory.name)
    stages = [line.split()[0].decode('ascii') for line in (stdout or stderr).splitlines() if line.split()]
    expected = ['cpp', 'cem'] + (['opt'] if optimize else []) + ['decode']
    require(stages == expected,
            f'{directory.name}: expected driver stages {expected}, observed {stages}')
    require(em.stat().st_size > 0, 'empty readable EM output: ' + directory.name)
    return {'command': observed, 'stages': stages, 'artifact': recorded(em, args.output)}


def execute(args, artifact, directory, *, base=DEFAULT_BASE,
            max_instructions=None, max_output_bytes=None):
    directory.mkdir()
    exact = artifact.read_bytes()
    copied = directory / 'program.out'
    copied.write_bytes(exact)
    result_path = directory / 'result.json'
    budget = args.max_instructions if max_instructions is None else max_instructions
    output_limit = args.max_output_bytes if max_output_bytes is None else max_output_bytes
    argv = [str(args.runner), '--result', str(result_path), '--max-instructions',
            str(budget), '--max-output-bytes', str(output_limit),
            '--load-base', str(base), str(copied)]
    observation = command(argv, directory, args.timeout, 'execution')
    row = {'artifact': recorded(copied, args.output),
           'command': observation, 'result': None,
           'configuration': {'loadBase': base, 'maxInstructions': budget,
                             'maxOutputBytes': output_limit}}
    if result_path.is_file():
        require(result_path.stat().st_size <= 16384, 'runner result exceeds its bounded schema')
        row['result'] = json.loads(result_path.read_bytes())
        row['resultFile'] = recorded(result_path, args.output)
    require(copied.read_bytes() == exact and artifact.read_bytes() == exact,
            'runner changed executable bytes')
    out = (directory / 'execution.stdout').read_bytes()
    err = (directory / 'execution.stderr').read_bytes()
    row['stdout'] = recorded(directory / 'execution.stdout', args.output)
    row['stderr'] = recorded(directory / 'execution.stderr', args.output)
    row['stdoutHex'], row['stderrHex'] = out.hex(), err.hex()
    write_json(directory / 'observation.json', row)
    return row


def well_formed(observation):
    result = observation['result']
    config = observation['configuration']
    command_result = observation['command']
    if (command_result['timedOut'] or not isinstance(result, dict)
            or result.get('schemaVersion') != 1 or result.get('cpu') != 'm68000'
            or type(result.get('instructions')) is not int
            or not 0 <= result['instructions'] <= config['maxInstructions'] + 1
            or result.get('maxInstructions') != config['maxInstructions']
            or result.get('maxOutputBytes') != config['maxOutputBytes']
            or result.get('stdoutBytes') != observation['stdout']['bytes']
            or result.get('stderrBytes') != observation['stderr']['bytes']
            or result['stdoutBytes'] + result['stderrBytes'] > config['maxOutputBytes']
            or not isinstance(result.get('loader'), dict)
            or result['loader'].get('loadBase') != config['loadBase']):
        return False
    if result.get('status') == 'exited':
        guest_exit = result.get('guestExit')
        return (type(guest_exit) is int and -32768 <= guest_exit <= 32767
                and result.get('error') is None
                and command_result['exitCode'] == (0 if guest_exit == 0 else 1)
                and result['instructions'] > 0)
    if result.get('status') == 'error':
        error = result.get('error')
        return (result.get('guestExit') is None and command_result['exitCode'] == 2
                and isinstance(error, dict) and isinstance(error.get('code'), str)
                and isinstance(error.get('message'), str) and bool(error['message']))
    return False


def successful(observation, expected):
    return (well_formed(observation) and observation['result']['status'] == 'exited'
            and observation['result']['guestExit'] == 0
            and observation['stdoutHex'] == expected.hex() and observation['stderrHex'] == '')


def required_error(observation, code, stdout=b'', instructions=True):
    require(well_formed(observation), 'malformed runner error observation')
    result = observation['result']
    require(result['status'] == 'error' and result['error']['code'] == code,
            'expected runner error ' + code + ', observed ' + str(result.get('error')))
    require(observation['stdoutHex'] == stdout.hex() and observation['stderrHex'] == '',
            'runner rejection must retain exactly the expected guest output')
    require((result['instructions'] > 0) if instructions else (result['instructions'] == 0),
            'rejection happened in the wrong execution phase')
    require(not successful(observation, stdout), 'runner error incorrectly accepted as guest success')


def direct_exit_image():
    """Independent 68000 instruction bytes, not generated by the loader.

    moveq #3,d0; moveq #0,d1; lea message.l,a0; trap #0; bra.s -2; nop.
    The absolute LEA operand at text offset 6 needs one relocation. Message
    type EXIT=1 and zero status occupy independent 16-bit fields. Keeping
    this minimal image fixed isolates loader/IPC controls from C compilation.
    """
    text = bytes.fromhex('7003720041f9000000104e4060fe4e71')
    message = struct.pack('>13H', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    header = struct.pack('>8I', 0x04100301, 32, len(text), len(message), 0, 0, 65536, 0)
    return header + text + message + bytes.fromhex('0000000600')


def modified_word(image, offset, value):
    result = bytearray(image)
    struct.pack_into('>I', result, offset, value)
    return bytes(result)


def loader_controls(args, report, checkpoint):
    base = direct_exit_image()
    fixtures = args.output / 'loader-images'
    fixtures.mkdir()
    positive = fixtures / 'exit-zero.out'
    positive.write_bytes(base)
    for address in (DEFAULT_BASE, SECOND_BASE):
        name = 'direct-relocation-' + hex(address)
        observation = execute(args, positive, args.output / name, base=address)
        require(successful(observation, b''), 'independent relocated exit program did not pass')
        result = observation['result']
        require(result['loader']['relocations'] == 1 and result['loader']['entryPoint'] == address,
                'independent fixture must relocate exactly its absolute message operand')
        report['controls'].append({'id': name, 'status': 'passed',
                                   'expectedGuestExit': 0, 'observation': observation})
        checkpoint()
    stream = 32 + 16 + 26
    extended = modified_word(base[:stream] + bytes(256), 12, 26 + 256)
    mutants = [
        ('short-header', base[:31], 'HEADER'),
        ('bad-magic', modified_word(base, 0, 0x04100300), 'HEADER'),
        ('wrong-header-size', modified_word(base, 4, 36), 'HEADER'),
        ('text-size-overflow', modified_word(base, 8, 0xfffffff0), 'HEADER'),
        ('segments-exceed-allocation', modified_word(base, 16, 65536), 'HEADER'),
        ('truncated-initialized-segment', base[:stream - 1], 'HEADER'),
        ('unterminated-relocation', base[:-1], 'RELOCATION'),
        ('unfinished-relocation-extension', extended + bytes.fromhex('000000060100'), 'RELOCATION'),
        ('odd-relocation', modified_word(base, stream, 7), 'RELOCATION'),
        ('relocation-crosses-payload', modified_word(base, stream, 40), 'RELOCATION'),
        ('relocated-pointer-outside-allocation', modified_word(base, 38, 0xfffffff0), 'RELOCATION'),
        ('trailing-relocation-byte', base + b'\x00', 'RELOCATION'),
    ]
    for name, data, error in mutants:
        path = fixtures / (name + '.out')
        path.write_bytes(data)
        observation = execute(args, path, args.output / name)
        required_error(observation, error, instructions=False)
        report['controls'].append({'id': name, 'status': 'passed', 'expectedError': error,
                                   'observation': observation})
        checkpoint()
    # This is an actual trap #1 instruction, not a forged result JSON.
    trap = fixtures / 'unsupported-trap.out'
    trap.write_bytes(struct.pack('>8I', 0x04100301, 32, 2, 0, 0, 0, 65536, 0)
                     + bytes.fromhex('4e41') + bytes(4))
    observation = execute(args, trap, args.output / 'unsupported-trap')
    required_error(observation, 'UNSUPPORTED_TRAP')
    report['controls'].append({'id': 'unsupported-trap', 'status': 'passed',
                               'expectedError': 'UNSUPPORTED_TRAP', 'observation': observation})
    checkpoint()
    stopped = fixtures / 'stopped-cpu.out'
    stopped.write_bytes(struct.pack('>8I', 0x04100301, 32, 4, 0, 0, 0, 65536, 0)
                        + bytes.fromhex('4e722700') + bytes(4))
    observation = execute(args, stopped, args.output / 'stopped-cpu')
    required_error(observation, 'CPU_STOPPED')
    report['controls'].append({'id': 'stopped-cpu', 'status': 'passed',
                               'expectedError': 'CPU_STOPPED', 'observation': observation})
    checkpoint()
    # MOVE.L abs.l,D0 requests all four bytes in one memory callback. The
    # first address is valid in the first case, but the complete span is not.
    # Reading the reserved trap vector as data must not invoke a syscall.
    for name, address in [('cross-allocation-long-read', DEFAULT_BASE + 65536 - 2),
                          ('reserved-trap-vector-read', 0x80)]:
        path = fixtures / (name + '.out')
        path.write_bytes(struct.pack('>8I', 0x04100301, 32, 6, 0, 0, 0, 65536, 0)
                         + bytes.fromhex('2039') + struct.pack('>I', address) + bytes(4))
        observation = execute(args, path, args.output / name)
        required_error(observation, 'MEMORY')
        require(observation['result']['error'].get('address') == address,
                name + ': rejection must identify the exact requested memory span')
        report['controls'].append({'id': name, 'status': 'passed',
                                   'expectedError': 'MEMORY', 'observation': observation})
        checkpoint()
    # SEND and RECEIVE are deliberately unavailable; never silently treat
    # them as the supported synchronous BOTH operation.
    for value, name in [(1, 'unsupported-send'), (2, 'unsupported-receive')]:
        image = bytearray(base)
        image[33] = value
        path = fixtures / (name + '.out')
        path.write_bytes(image)
        observation = execute(args, path, args.output / name)
        required_error(observation, 'UNSUPPORTED_IPC')
        report['controls'].append({'id': name, 'status': 'passed',
                                   'expectedError': 'UNSUPPORTED_IPC', 'observation': observation})
        checkpoint()


def guest_controls(args, report, checkpoint):
    source = (ROOT / 'tests/minix68k/pilot-controls.c').read_text()
    controls = [('success', 0, b'OK\n', b'', 0, None),
                ('nonzero-exit', 1, b'OK\n', b'', 7, None),
                ('wrong-output', 2, b'WRONG\n', b'', 0, None),
                ('stderr', 3, b'OK\n', b'ERR\n', 0, None),
                ('instruction-limit', 4, b'LOOP\n', b'', None, 'INSTRUCTION_LIMIT'),
                ('invalid-memory-span', 5, b'', b'', None, 'MEMORY'),
                ('unsupported-syscall', 6, b'', b'', None, 'UNSUPPORTED_SYSCALL')]
    positive = None
    for name, number, stdout, stderr, guest_exit, error in controls:
        artifact, compiled = build_program(args, args.output / ('control-' + name),
            {'main.c': source}, defines=['-DCONTROL_KIND=' + str(number)])
        observation = execute(args, artifact, args.output / ('run-' + name),
                              max_instructions=10000 if error == 'INSTRUCTION_LIMIT' else None)
        require(well_formed(observation), name + ': malformed actual guest result')
        if error:
            required_error(observation, error, stdout)
        else:
            require(observation['result']['status'] == 'exited'
                    and observation['result']['guestExit'] == guest_exit
                    and observation['stdoutHex'] == stdout.hex()
                    and observation['stderrHex'] == stderr.hex(),
                    name + ': actual guest behavior differed from independent control')
        require(successful(observation, b'OK\n') == (name == 'success'),
                name + ': strict application oracle accepted or rejected incorrectly')
        report['controls'].append({'id': name, 'status': 'passed',
                                   'expectedGuestExit': guest_exit, 'expectedError': error,
                                   'expectedStdoutHex': stdout.hex(), 'expectedStderrHex': stderr.hex(),
                                   'compile': compiled, 'observation': observation})
        if name == 'success':
            positive = artifact
        checkpoint()
    observation = execute(args, positive, args.output / 'output-limit', max_output_bytes=2)
    required_error(observation, 'OUTPUT_LIMIT')
    report['controls'].append({'id': 'output-limit', 'status': 'passed',
                               'expectedError': 'OUTPUT_LIMIT', 'observation': observation})
    checkpoint()


def binary64_overlay(args):
    directory = args.output / 'binary64-software'
    directory.mkdir()
    fixtures = ROOT / 'tests/minix68k'
    sources = [fixtures / 'binary64-em.s', fixtures / 'binary64-bridge.c',
               *(FP_ROOT / f'{name}.c' for name in FP_KERNELS), FP_ROOT / 'fptrp.e']
    if args.algol_software:
        sources.extend([fixtures / 'binary64-algol-em.s', fixtures / 'binary64-algol.c',
                        *(FP_ROOT / f'{name}.c' for name in ALGOL_FP_KERNELS)])
    driver = args.staging / 'bin/ack'
    environment = dict(os.environ, ACKDIR=str(args.staging))
    objects, builds = [], []
    for source in sources:
        obj = directory / (source.stem + '.o')
        argv = [driver, '-mminix68k', '-O0', f'-I{FP_ROOT}', f'-I{FP_BYTE_ORDER}',
                '-DEM_WSIZE=2', '-DEM_PSIZE=4', '-c', '-o', obj, source]
        observation = command(argv, directory, args.timeout, 'compile-' + source.stem, environment)
        require(observation['exitCode'] == 0 and not observation['timedOut'] and obj.is_file(),
                'software binary64 object build failed: ' + source.name)
        objects.append(obj)
        builds.append({'source': source.relative_to(ROOT).as_posix(), 'compile': observation,
                       'object': recorded(obj, args.output)})
    return objects, builds


def link_binary64_overlay(args, directory, source, optimize, objects, *, entry='main.c', reserve=()):
    directory.mkdir()
    (directory / entry).write_bytes(source)
    linked = directory / 'linked.out'
    artifact = directory / 'program.out'
    environment = dict(os.environ, ACKDIR=str(args.staging))
    compile_result = command([args.staging / 'bin/ack', '-mminix68k', f'-O{optimize}',
                              '-c.out', '-o', linked, entry, *objects],
                             directory, args.timeout, 'compile', environment)
    require(compile_result['exitCode'] == 0 and not compile_result['timedOut'] and linked.is_file(),
            'software binary64 link failed: ' + directory.name)
    symbols = command([args.staging / 'bin/anm', linked], directory, args.timeout, 'symbols')
    require(symbols['exitCode'] == 0 and not symbols['timedOut'], 'cannot inspect linked binary64 symbols')
    symbol_table = (directory / 'symbols.stdout').read_text()
    # All hardware float entry points reside in one archive member. The exact
    # subset proves the member stayed out of this link.
    float_symbols = set(re.findall(r'^\s*[0-9a-f]+\s+0\s+E\s+(\.(?:[a-z]{3}[48]|cf[iu]))$',
                                   symbol_table, re.M))
    hardware_helpers = {f'.{name}{width}' for name in (*BINARY64_OPS, 'fif', 'fef', 'cif', 'cuf', 'cff')
                        for width in (4, 8)} | {'.cfi', '.cfu'}
    selected = float_symbols & hardware_helpers
    require(selected == (ALGOL_HELPERS if args.algol_software else BINARY64_HELPERS),
            'unexpected floating-point helpers in the software binary64 link')
    converted = command([args.staging / 'lib/ack/minix68k/cv', *reserve, linked, artifact],
                        directory, args.timeout, 'convert')
    require(converted['exitCode'] == 0 and not converted['timedOut'] and artifact.is_file(),
            'software binary64 conversion failed: ' + directory.name)
    return artifact, compile_result, {'linked': recorded(linked, args.output), 'symbols': symbols,
                                     'floatHelpers': sorted(selected), 'convert': converted}


def binary64_cells(args, report, checkpoint):
    path = ROOT / 'tests/minix68k/binary64.c'
    source = path.read_bytes()
    # IEEE binary64 words in wire order for -3.5, -9.5, -19.5, -6.5 / 3, 6.5,
    # followed by the less, greater and equal flag byte (0b101).
    expected = bytes.fromhex(
        'c00c000000000000 c023000000000000 c033800000000000 '
        'c001555555555555 401a000000000000 05'
    )
    wrong = expected[:31] + bytes([expected[31] ^ 1]) + expected[32:]
    report['fixtures'] = [{'id': 'binary64', 'source': {
        'path': path.relative_to(ROOT).as_posix(), **identity(path)}}]
    checkpoint()
    objects = []
    if args.software_binary64:
        objects, report['softwareBinary64Objects'] = binary64_overlay(args)
        checkpoint()
    for optimize in (0, 1):
        name = f'binary64-O{optimize}'
        directory = args.output / name
        overlay = None
        if objects:
            artifact, compiled, overlay = link_binary64_overlay(args, directory, source, optimize, objects)
        else:
            artifact, compiled = build_program(args, directory, {'main.c': source}, optimize)
        probe = optimization_probe(args, artifact.parent, optimize)
        readable = (artifact.parent / 'optimization.e').read_bytes()
        operations = sorted({match.decode('ascii') for match in
                             re.findall(rb'^[ \t]*(adf|sbf|mlf|dvf|ngf|cmf)[ \t]+8\b', readable, re.M)})
        for base in (DEFAULT_BASE, SECOND_BASE):
            observation = execute(args, artifact, args.output / f'{name}-{base:x}-run', base=base)
            result = observation['result']
            matched = successful(observation, expected)
            relocated = matched and result['loader'].get('relocations', 0) > 0
            status = 'passed' if relocated and len(operations) == 6 else 'failed'
            report['cells'].append({
                'id': 'binary64', 'language': 'c', 'target': 'minix68k', 'optimize': optimize,
                'status': status, 'compile': compiled, 'optimizationProbe': probe,
                'binary64Operations': operations, 'expectedStdoutHex': expected.hex(),
                'softwareBinary64Link': overlay, 'observation': observation,
            })
            checkpoint()
    first = report['cells'][0]
    control_passed = first['status'] == 'passed' and not successful(first['observation'], wrong)
    report['controls'].append({'id': 'wrong-binary64-oracle',
                               'status': 'passed' if control_passed else 'failed',
                               'cell': {'optimize': first['optimize'], 'loadBase': DEFAULT_BASE},
                               'expectedStdoutHex': wrong.hex()})
    checkpoint()


def algol_software_cells(args, report, checkpoint):
    prefix = b'STARTING ...\n'
    suffix = b'\n ... AND YET ANOTHER ALGOL68 PROGRAM RUNS TO COMPLETION\n'
    runtime = ROOT / 'tests/a68-bootstrap/runtime.8'
    runtime_expected = prefix + b'Algol 68 runtime: 18 checks, 0 failures\n' + suffix
    cases = (
        ('algol68-hello', ROOT / 'tests/a68-bootstrap/hello.8', 'main.8',
         prefix + b'ACK Algol 68\n' + suffix),
        ('algol68-runtime', runtime, 'main.a68', runtime_expected),
        ('binary64-conversions', ROOT / 'tests/minix68k/binary64-conversions.c', 'main.c', bytes.fromhex(
            'c0e0000000000000 c0f0001000000000 fffd fffeffff '
            'bfe0000000000000 fffe 0000000000000000 0000')),
    )
    report['fixtures'] = [{'id': name, 'source': {'path': source.relative_to(ROOT).as_posix(), **identity(source)}}
                          for name, source, _, _ in cases]
    objects, report['softwareBinary64Objects'] = binary64_overlay(args)
    checkpoint()
    for name, source, entry, expected in cases:
        language = 'c' if entry == 'main.c' else 'algol68'
        reserve = ('=16384',) if language == 'algol68' else ()
        for optimize in (0, 1):
            directory = args.output / f'{name}-O{optimize}'
            artifact, compiled, link = link_binary64_overlay(
                args, directory, source.read_bytes(), optimize, objects, entry=entry, reserve=reserve)
            for base in (DEFAULT_BASE, SECOND_BASE):
                observation = execute(args, artifact, args.output / f'{directory.name}-{base:x}-run', base=base)
                matched = successful(observation, expected)
                relocated = matched and observation['result']['loader'].get('relocations', 0) > 0
                report['cells'].append({'id': name, 'language': language, 'target': 'minix68k',
                                        'optimize': optimize, 'status': 'passed' if relocated else 'failed',
                                        'compile': compiled, 'softwareBinary64Link': link,
                                        'expectedStdoutHex': expected.hex(), 'observation': observation})
                checkpoint()
    exact = runtime.read_bytes()
    require(exact.count(b'CHECK(SUM = 91);') == 1, 'runtime arithmetic control fixture changed')
    altered = exact.replace(b'CHECK(SUM = 91);', b'CHECK(SUM = 92);')
    artifact, compiled, link = link_binary64_overlay(args, args.output / 'algol68-wrong-sum', altered, 0,
                                                    objects, entry='main.a68', reserve=('=16384',))
    observation = execute(args, artifact, args.output / 'algol68-wrong-sum-run')
    expected_wrong = prefix + b'Failed check 1\nAlgol 68 runtime: 18 checks, 1 failures\n' + suffix
    rejected = successful(observation, expected_wrong) and not successful(observation, runtime_expected)
    report['controls'].append({'id': 'wrong-algol68-sum', 'status': 'passed' if rejected else 'failed',
                               'compile': compiled, 'softwareBinary64Link': link, 'observation': observation,
                               'expectedStdoutHex': expected_wrong.hex()})
    checkpoint()


def canonical_cells(args, report, checkpoint):
    fixtures = canonical_fixtures()
    report['fixtures'] = list(fixtures.values())
    for name in EXPECTED:
        for optimize in (0, 1):
            artifact, compiled = build_program(args, args.output / (name + '-O' + str(optimize)),
                                               fixtures[name]['files'], optimize)
            probe = optimization_probe(args, artifact.parent, optimize)
            observation = execute(args, artifact, args.output / (name + '-O' + str(optimize) + '-run'))
            require(successful(observation, EXPECTED[name]), name + ': checked target execution failed')
            require(observation['result']['loader']['relocations'] > 0,
                    name + ': expected a relocated real target executable')
            report['cells'].append({'id': name, 'language': 'c', 'target': 'minix68k',
                'optimize': optimize, 'status': 'passed', 'compile': compiled, 'optimizationProbe': probe,
                'expectedStdoutHex': EXPECTED[name].hex(), 'observation': observation})
            checkpoint()
    # Reuse the exact canonical executable at a second nonzero base. This
    # verifies actual absolute addressing, not just a reported relocation.
    canonical = args.output / 'hello-O0/program.out'
    observation = execute(args, canonical, args.output / 'canonical-second-base', base=SECOND_BASE)
    require(successful(observation, EXPECTED['hello']), 'canonical program failed at second nonzero base')
    first = report['cells'][0]['observation']['result']['loader']
    second = observation['result']['loader']
    require(first['relocations'] == second['relocations'] > 0
            and second['entryPoint'] - first['entryPoint'] == SECOND_BASE - DEFAULT_BASE
            and second['initialBreak'] - first['initialBreak'] == SECOND_BASE - DEFAULT_BASE,
            'same canonical program must retain relocation count and shifted addresses')
    report['controls'].append({'id': 'canonical-second-base', 'status': 'passed', 'observation': observation})
    checkpoint()
    guest_controls(args, report, checkpoint)
    loader_controls(args, report, checkpoint)
    initializer_source = (ROOT / 'tests/minix68k/long-initializers.c').read_bytes()
    initializer, compiled = build_program(args, args.output / 'long-initializers',
                                          {'main.c': initializer_source})
    observation = execute(args, initializer, args.output / 'run-long-initializers')
    expected = bytes.fromhex('8000000012345678ffffffff80000000')
    report['longInitializers'] = {'compile': compiled, 'observation': observation,
                                  'expectedStdoutHex': expected.hex()}
    require(successful(observation, expected), 'm68k2 static 32-bit initializers differ from expected bytes')
    checkpoint()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', required=True, type=Path)
    parser.add_argument('--runner', required=True, type=Path)
    parser.add_argument('--compiler-receipt', type=Path)
    parser.add_argument('--runner-build-receipt', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--binary64', action='store_true',
                       help='run only the binary64 arithmetic and comparison qualification')
    modes.add_argument('--algol-software', action='store_true',
                       help='run the Algol fixtures and binary64 conversion probe with the software helpers')
    parser.add_argument('--software-binary64', action='store_true',
                        help='link the binary64 fixture with the experimental base-68000 helpers')
    parser.add_argument('--timeout', type=float, default=30)
    parser.add_argument('--max-instructions', type=int, default=10000000)
    parser.add_argument('--max-output-bytes', type=int, default=1048576)
    args = parser.parse_args()
    if args.software_binary64 and not args.binary64:
        parser.error('--software-binary64 requires --binary64')
    if os.name != 'posix':
        parser.error('this native pilot harness requires POSIX process-group bounds')
    if not 0 < args.timeout <= 60 or not 10000 <= args.max_instructions <= 100000000:
        parser.error('use wall timeout (0,60] seconds and instruction budget [10000,100000000]')
    if not 64 <= args.max_output_bytes <= 1048576:
        parser.error('use an output limit between 64 and 1048576 bytes')
    for key in ('staging', 'runner', 'compiler_receipt', 'runner_build_receipt', 'output'):
        if getattr(args, key):
            setattr(args, key, getattr(args, key).resolve())
    if args.output.exists():
        parser.error('a fresh output directory is required; existing evidence is never overwritten')
    if args.output == args.staging or args.staging in args.output.parents:
        parser.error('output must be outside native staging')
    args.output.mkdir(parents=True)
    scope = 'Four existing native C cells in the bounded MINIX68K application-ABI pilot'
    if args.binary64:
        scope = 'Native MINIX68K binary64 arithmetic and comparison'
    if args.algol_software:
        scope = 'Native MINIX68K Algol execution and binary64 conversion through a software overlay'
    report = {'schemaVersion': PILOT_SCHEMA_VERSION, 'status': 'failed', 'scope': scope,
              'startedAtUtc': datetime.now(timezone.utc).isoformat(),
              'host': {'system': platform.platform(), 'python': sys.version},
              'cells': [], 'controls': [], 'errors': [],
              'limits': ['No complete MINIX operating system or hardware qualification.',
                         'The remaining 28-cell hosted MINIX matrix is not promoted.',
                         'No Node/browser compiler or browser-side MINIX execution is run by this harness.',
                         'Only synchronous BOTH IPC with WRITE, BRK and EXIT belongs to the pilot ABI.']}
    checkpoint = lambda: write_json(args.output / 'qualification.json', report)
    checkpoint()
    signal.signal(signal.SIGTERM, terminate_requested)
    try:
        require(args.runner.is_file() and os.access(args.runner, os.X_OK), 'runner must be executable')
        paths = source_paths()
        source = source_metadata(ROOT, selected_paths=paths)
        report['harnessSource'] = source
        report['compiler'] = compiler_identity(args)
        report['runner'] = {'path': str(args.runner), **identity(args.runner)}
        if args.runner_build_receipt:
            receipt = json.loads(args.runner_build_receipt.read_bytes())
            require(receipt.get('schemaVersion') == 1, 'unsupported runner build receipt')
            require({key: receipt.get('artifact', {}).get(key) for key in ('bytes', 'sha256')}
                    == identity(args.runner), 'runner differs from its build receipt')
            built = receipt.get('source')
            require(isinstance(built, dict) and built.get('dirty') is False
                    and source['dirty'] is False
                    and built.get('revision') == source['revision'],
                    'runner qualification requires the same clean build and harness revision')
            files = built.get('files')
            require(isinstance(files, list) and files
                    and all(isinstance(row, dict) and isinstance(row.get('path'), str) for row in files),
                    'runner build receipt must retain its complete source inventory')
            indexed = {row['path']: row for row in files}
            require(len(indexed) == len(files) and inventory_hash(files) == built.get('sha256'),
                    'runner build source inventory is duplicated or has a mismatched digest')
            require(all(indexed.get(row['path']) == row and row.get('type') != 'missing'
                        for row in source['files']),
                    'current runner/harness/fixture source differs from the runner build receipt')
            copied = args.output / 'runner-build.json'
            copied.write_bytes(args.runner_build_receipt.read_bytes())
            report['runner']['buildReceipt'] = recorded(copied, args.output)
            report['runner']['buildSource'] = {key: built[key] for key in ('revision', 'dirty', 'sha256')}
            report['runner']['buildSource']['fileCount'] = len(files)
            report['runner']['buildSource']['currentSelectedEntriesVerified'] = len(source['files'])
        else:
            report['runner']['buildSource'] = None
            report['limits'].append('Runner bytes and current source are recorded separately; no runner build receipt was supplied.')
        if args.algol_software:
            algol_software_cells(args, report, checkpoint)
        elif args.binary64:
            binary64_cells(args, report, checkpoint)
        else:
            canonical_cells(args, report, checkpoint)
        require(staged_inventory(args.staging) == report['compiler']['toolchain'],
                'native staging changed during pilot qualification')
        require(identity(args.runner) == {key: report['runner'][key] for key in ('bytes', 'sha256')},
                'runner bytes changed during pilot qualification')
        after = source_metadata(ROOT, selected_paths=paths)
        require((source['revision'], source['sha256']) == (after['revision'], after['sha256']),
                'selected runner/harness/fixture source changed during qualification')
        report['summary'] = {'nativeCells': len(report['cells']),
                             'checkedExecutions': len(report['cells']),
                             'independentControls': len(report['controls'])}
        expected_controls = 1 if args.binary64 or args.algol_software else 29
        expected_cells = 12 if args.algol_software else 4
        require(report['summary'] == {'nativeCells': expected_cells, 'checkedExecutions': expected_cells,
                                      'independentControls': expected_controls},
                'pilot/control membership changed; review the explicit scope')
        if args.binary64 or args.algol_software:
            require(all(row['status'] == 'passed' for row in report['cells'] + report['controls']),
                    'software or binary64 qualification failed; see retained cell and control results')
        report['status'] = 'passed'
    except Exception as error:
        report['errors'].append(str(error))
    report['completedAtUtc'] = datetime.now(timezone.utc).isoformat()
    checkpoint()
    print(json.dumps({key: report.get(key) for key in ('status', 'summary', 'errors')}, indent=2))
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
