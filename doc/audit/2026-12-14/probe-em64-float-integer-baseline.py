#!/usr/bin/env python3
"""Observe predecessor CFI/CFU without requiring undefined host casts.

Retain source, compact and image hashes, raw process output and original
installed tool fingerprints. Hash and remove interpreter cores before saving.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import platform
import struct
import subprocess

MODELS = {'em22': (2, 2), 'em24': (2, 4), 'em44': (4, 4)}
ROUTES = ('plain', 'em_opt', 'em_opt2')

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

def require(condition, message):
    if not condition:
        raise ValueError(message)

def raw(label, value, width):
    octets = (value % (1 << (8 * width))).to_bytes(width, 'little')
    return label + '\n rom ' + ','.join('%dU1' % b for b in octets) + '\n'

def floating(value, width):
    octets = struct.pack('<f' if width == 4 else '<d', value)
    observed = Fraction.from_float(struct.unpack('<f' if width == 4 else '<d', octets)[0])
    return int.from_bytes(octets, 'little'), observed

def cases(model):
    word, _ = MODELS[model]
    result = []
    for op in ('cfi', 'cfu'):
        for src in (4, 8):
            for name, value in (('positive-zero', 0.0), ('negative-zero', -0.0),
                                ('positive-half', 0.5), ('negative-half', -0.5),
                                ('positive-three-quarters', 0.75), ('negative-three-quarters', -0.75),
                                ('integer', 12345.0), ('fractional', 12345.75)):
                result.append((op, name, src, word, src, word, value, 'checked', False))
            for mode in ('checked', 'masked', 'unchecked', 'handler'):
                values = (('positive-max-fraction', 32767.5), ('negative-max-fraction', -32767.5),
                          ('negative-min-fraction', -32768.5)) if op == 'cfi' else (
                          ('unsigned-max-fraction', 65535.5),)
                for name, value in values:
                    result.append((op, name, src, 2, src, 2, value, mode, False))
            result.append((op, 'wide-destination-refusal', src, 8, src, 8, 42.75, 'checked', False))
            alias = 3 if src == 4 else 7
            result.append((op, 'aliased-width', alias, 14, src, 4, 42.75, 'checked', True))
        for mode in ('checked', 'masked', 'unchecked', 'handler'):
            values = (('positive-long-max-fraction', 2147483647.5),
                      ('negative-long-min-fraction', -2147483648.5)) if op == 'cfi' else (
                      ('unsigned-long-max-fraction', 4294967295.5),)
            for name, value in values:
                result.append((op, name, 8, 4, 8, 4, value, mode, False))
    return result

def program(model, case, literal):
    word, pointer = MODELS[model]
    op, name, src, dst, storage, result_width, value, mode, alias = case
    bits, rational = floating(value, storage)
    truncated = int(rational)
    require(-(1 << 63) <= truncated < (1 << 63) if op == 'cfi'
            else 0 <= truncated < (1 << 64), 'probe would rely on an out-of-range host cast')
    illegal = dst == 8 or dst == 2 and word == 4
    bound = 1 << (8 * result_width - 1)
    old_overflow = op == 'cfi' and (rational <= -bound - 1 or rational > bound - 1)
    trapped = old_overflow and mode in ('checked', 'handler')
    expected_kind = 'EILLINS' if illegal else 'ECONV' if trapped and mode != 'handler' else 'bytes-match'
    declarations = raw('value', bits, storage) + raw('answer', truncated, result_width)
    declarations += f'srcsize\n con {src}\ndstsize\n con {dst}\ncaught\n con 0\n'
    body = ' loc 1024\n sim\n' if mode == 'masked' else ''
    if mode == 'handler' and not illegal:
        body += f' lpi $handler\n sig\n asp {pointer}\n'
    body += f' loc 1234\n lae value\n loi {storage}\n'
    body += (f' loc {src}\n loc {dst}\n' if literal else ' loe srcsize\n loe dstsize\n') + f' {op}\n'
    if not illegal and not (trapped and mode == 'handler'):
        body += f' lae answer\n loi {result_width}\n cms {result_width}\n zne *1\n'
    if not illegal:
        body += f' loc 1234\n cmi {word}\n zne *1\n'
    if mode == 'handler' and not illegal:
        body += f' loe caught\n loc {int(trapped)}\n bne *1\n'
    tail = ' loc 0\n loc 1\n mon\n1\n loc 41\n loc 1\n mon\n end 0\n'
    helper = (' pro $handler,0\n lol 0\n loc 10\n bne *2\n ine caught\n rtt\n'
              '2\n loc 42\n loc 1\n mon\n end 0\n') if mode == 'handler' else ''
    source = f' mes 2,{word},{pointer}\n exp $_m_a_i_n\n' + declarations + ' pro $_m_a_i_n,0\n' + body + tail + helper
    metadata = {'operation': op, 'fixture': name, 'sourceWidth': src, 'destinationWidth': dst,
                'actualOperandWidth': storage, 'legacyResultWidth': result_width,
                'operandHex': bits.to_bytes(storage, 'little').hex(),
                'exactNumerator': str(rational.numerator), 'exactDenominator': str(rational.denominator),
                'truncatedInteger': str(truncated),
                'expectedHex': (truncated % (1 << (8 * result_width))).to_bytes(result_width, 'little').hex(),
                'mode': mode, 'sizes': 'literal' if literal else 'runtime', 'legacyWidthAlias': alias,
                'expectation': expected_kind, 'expectedHandlerCalls': int(trapped) if mode == 'handler' and not illegal else None}
    return source, metadata

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--staging', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=True)
    require(not (root / 'observations.json').exists(), 'use a fresh output directory')
    tools = {name: args.staging.resolve() / 'lib/ack' / name
             for name in ('em_encode', 'em_decode', 'em_ass', 'em_opt', 'em_opt2', 'em_int')}
    fingerprints = {name: digest(path) for name, path in tools.items()}
    manifest_path = args.staging.resolve() / 'SOURCE.json'
    manifest = json.loads(manifest_path.read_text())
    for name, value in fingerprints.items():
        require(value == manifest['linuxRuntime']['sha256']['lib/ack/' + name], 'SDK fingerprint mismatch: ' + name)
    report = {'schemaVersion': 1, 'status': 'running',
              'scope': 'Original installed CFI/CFU observations; no undefined host casts used as required results',
              'observedAt': datetime.now(timezone.utc).isoformat(),
              'host': {'system': platform.system(), 'machine': platform.machine(), 'pointerBytes': struct.calcsize('P')},
              'source': {k: manifest[k] for k in ('repository', 'revision', 'sourceTree', 'host')},
              'manifestSha256': digest(manifest_path), 'scriptSha256': digest(Path(__file__)),
              'toolSha256': fingerprints, 'observations': [], 'commands': []}
    def run(name, cwd, *args, check=True):
        proc = subprocess.run([tools[name], *args], cwd=cwd, timeout=20, capture_output=True)
        report['commands'].append({'tool': name, 'args': list(args), 'cwd': cwd.relative_to(root).as_posix(),
                                   'status': proc.returncode, 'stdoutSha256': sha256(proc.stdout).hexdigest(),
                                   'stderr': proc.stderr.decode('utf-8', 'replace')})
        if check:
            require(proc.returncode == 0, f'{name} failed: {proc.stderr!r}')
        return proc
    try:
        for model in MODELS:
            for index, case in enumerate(cases(model)):
                for literal in (False, True):
                    source, metadata = program(model, case, literal)
                    base = f'{model}-{index:02d}-{metadata["operation"]}-{metadata["fixture"]}-{metadata["sizes"]}'
                    work = root / 'fixtures' / base
                    work.mkdir(parents=True)
                    (work / 'case.e').write_text(source)
                    run('em_encode', work, 'case.e', 'case.k')
                    for route in ROUTES:
                        compact = 'case.k'
                        if route != 'plain':
                            compact = route + '.m'
                            (work / compact).write_bytes(run(route, work, 'case.k').stdout)
                        decoded = run('em_decode', work, compact).stdout.decode()
                        count = sum(line.strip() == case[0] for line in decoded.splitlines())
                        require(count == 1, f'{base}: {route} changed CFI/CFU instruction count')
                        image = route + '.out'
                        run('em_ass', work, '-sx', '--t' if case[7] == 'unchecked' else '-+t', '-o', image, compact)
                        proc = run('em_int', work, '-n1000000', image, check=False)
                        observed = 'EILLINS' if proc.returncode == 1 and b'Illegal instruction' in proc.stderr else (
                                   'ECONV' if proc.returncode == 1 and b'Conversion error' in proc.stderr else (
                                   'bytes-match' if proc.returncode == 0 and not proc.stderr else 'unexpected'))
                        entry = {'model': model, 'route': route, **metadata, 'result': observed,
                                 'processStatus': proc.returncode, 'stdout': proc.stdout.decode('utf-8', 'replace'),
                                 'stderr': proc.stderr.decode('utf-8', 'replace'), 'decodedConversionCount': count,
                                 'fixturePath': work.relative_to(root).as_posix(),
                                 'sourceSha256': digest(work / 'case.e'), 'encodedSha256': digest(work / 'case.k'),
                                 'compactSha256': digest(work / compact), 'imageSha256': digest(work / image)}
                        core = work / 'int.core'
                        if core.exists():
                            entry['removedCore'] = {'bytes': core.stat().st_size, 'sha256': digest(core), 'removed': True}
                            core.unlink()
                        messages = work / 'int.mess'
                        if messages.exists():
                            entry['messages'] = messages.read_text(errors='replace')
                            messages.unlink()
                        report['observations'].append(entry)
                        require(observed == metadata['expectation'], f'{base} {route}: {observed}, expected {metadata["expectation"]}; {proc.stderr!r}')
        require(fingerprints == {name: digest(path) for name, path in tools.items()}, 'SDK tools changed')
        report['status'] = 'passed'
    except Exception as error:
        report.update(status='failed', error=str(error))
    report['counts'] = dict(Counter(item['result'] for item in report['observations']))
    (root / 'observations.json').write_text(json.dumps(report, indent=2) + '\n')
    print(report['status'], len(report['observations']), report['counts'])
    if 'error' in report:
        print(report['error'])
    return int(report['status'] != 'passed')

if __name__ == '__main__':
    raise SystemExit(main())
