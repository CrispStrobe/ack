#!/usr/bin/env python3
"""Check i51 link-time RAM boundaries against the linked startup contract.

The real ACK driver links a minimal C program with measured DATA/BSS padding.
The converter limit in every installed platform description must equal the
linked .stacktop minus .minstack, not a duplicated board-size constant. At and
below that boundary the driver and converter must emit exactly the independently
decoded TEXT/ROM/DATA bytes; one byte above it must fail without an output file.
These are link/conversion checks, not CPU execution or arbitrary stack proofs.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
TARGETS = ('stc12', 'stc15', 'stc89', 'stc15w', 'mcs51')
LAYOUTS = ('bss-only', 'data-heavy', 'split-data-bss')
MAIN = b'int main(void) { return 0; }\n'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory(directory):
    return {str(p.relative_to(directory)): sha(p)
            for p in sorted(directory.rglob('*')) if p.is_file()}


def digest(values):
    return hashlib.sha256(json.dumps(
        values, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def source_identity():
    return {
        'revision': subprocess.check_output(
            ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True, timeout=30).strip(),
        'status': subprocess.check_output(
            ['git', 'status', '--porcelain'], cwd=ROOT, text=True, timeout=30),
    }


def converter_limits(path):
    """Read the actual cv block; its values are checked against linked symbols."""
    match = re.search(r'^name cv\s*\n(.*?)^end\s*$', path.read_text(), re.M | re.S)
    if not match:
        raise ValueError('platform description has no cv block')
    lines = [line.split('#', 1)[0].strip() for line in match[1].splitlines()]
    arguments = [line[5:] for line in lines if line.startswith('args ')]
    if len(arguments) != 1:
        raise ValueError('expected one converter argument list')
    words = shlex.split(arguments[0])
    result = {}
    for option, name in (('-m', 'ram'), ('-l', 'rom')):
        positions = [i for i, word in enumerate(words) if word == option]
        if len(positions) == 1 and positions[0] + 1 < len(words):
            result[name] = int(words[positions[0] + 1], 0)
        else:
            result[name] = None
    result['arguments'] = words
    return result


def linked_image(path):
    """Decode the documented h/out.h disk format, independently of aslod."""
    raw = path.read_bytes()
    header = struct.unpack_from('<6H2I', raw)
    magic, stamp, flags, count, relocations, _, _, _ = header
    if magic != 0x0202 or stamp != 0 or flags & 4 or relocations or count not in (4, 5, 7):
        raise ValueError('expected a fully linked ACK object with four/five/seven sections')
    sections = []
    for index in range(count):
        values = struct.unpack_from('<5I', raw, 20 + 20 * index)
        section = dict(zip(('base', 'size', 'fileOffset', 'fileLength', 'alignment'), values))
        if (section['fileLength'] > section['size'] or
                section['fileOffset'] + section['fileLength'] > len(raw) or
                section['alignment'] < 1):
            raise ValueError('invalid linked section bounds')
        sections.append(section)
    text, rom, data, bss = sections[:4]
    if bss['fileLength'] or bss['base'] != data['base'] + data['size']:
        raise ValueError('expected adjacent DATA and uninitialized BSS')
    if text['base'] != 0 or rom['base'] < text['size']:
        raise ValueError('expected i51 code starting at zero, followed by ROM')
    if count >= 5 and (sections[4]['base'] != bss['base'] + bss['size'] or
                       sections[4]['size'] != 0):
        raise ValueError('end section does not agree with the BSS boundary')
    # seven: variables in idata (mach/i51/README section 2), initialised
    # (their values follow DATA's in the image), then cleared
    parts = [(text, rom['base']), (rom, rom['size']), (data, data['size'])]
    if count == 7:
        idata, ibss = sections[5:7]
        if ibss['fileLength'] or ibss['base'] != idata['base'] + idata['size']:
            raise ValueError('expected adjacent IDATA and uninitialized IBSS')
        parts.append((idata, idata['size']))
    image = bytearray()
    for section, size in parts:
        offset, length = section['fileOffset'], section['fileLength']
        image.extend(raw[offset:offset + length])
        image.extend(bytes(size - length))
    return sections, bytes(image)


def hex_image(path):
    image = bytearray()
    ended = False
    for line in path.read_text().splitlines():
        if not line.startswith(':') or ended:
            raise ValueError('invalid or trailing Intel HEX record')
        record = bytes.fromhex(line[1:])
        if len(record) < 5 or len(record) != record[0] + 5 or sum(record) % 256:
            raise ValueError('invalid Intel HEX length/checksum')
        if record[3] == 1:
            if record != bytes.fromhex('00000001ff'):
                raise ValueError('invalid Intel HEX end record')
            ended = True
        elif record[3] == 0:
            if int.from_bytes(record[1:3], 'big') != len(image):
                raise ValueError('noncontiguous Intel HEX image')
            image.extend(record[4:-1])
        else:
            raise ValueError('unexpected Intel HEX record type')
    if not ended:
        raise ValueError('missing Intel HEX end record')
    return bytes(image)


def padding_source(data, bss):
    source = '.sect .text\n.sect .rom\n.sect .data\n'
    if data:
        source += '.data1 0xa5\n'
        if data > 1:
            source += f'.space {data - 1}\n'
    source += '.sect .bss\n'
    if bss:
        source += f'.space {bss}\n'
    return source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=Path('.obj/i51-memory-limits'))
    args = parser.parse_args()
    staging, output = args.staging.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    ack, anm, aslod = (staging / 'bin' / name for name in ('ack', 'anm', 'aslod'))
    env = os.environ | {'ACKDIR': str(staging)}
    inputs = [Path(__file__), ROOT / 'h/out.h', ROOT / 'util/amisc/aslod.c']
    inputs += [ROOT / 'plat' / target / name for target in TARGETS for name in ('descr', 'boot.s')]
    source_inputs = {str(p.relative_to(ROOT)): sha(p) for p in inputs}
    installed = inventory(staging)
    identity = source_identity()
    report = {
        'schemaVersion': 1,
        'scope': 'Native ACK driver and converter RAM-boundary checks; no CPU or physical-board claim',
        'sourceRevision': identity['revision'], 'sourceStatus': identity['status'],
        'sourceInputSha256': source_inputs, 'mainSourceSha256': hashlib.sha256(MAIN).hexdigest(),
        'stagingSha256': installed, 'stagingInventorySha256': digest(installed),
        'targets': [], 'cases': [], 'passed': False,
    }

    def save():
        (output / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')

    def run(command, directory, label, owner):
        command = [str(word) for word in command]
        try:
            result = subprocess.run(command, cwd=directory, env=env,
                                    capture_output=True, timeout=60)
        except subprocess.TimeoutExpired as error:
            stdout, stderr = error.stdout or b'', error.stderr or b''
            (directory / (label + '.stdout')).write_bytes(stdout)
            (directory / (label + '.stderr')).write_bytes(stderr)
            owner[label] = {'command': command, 'timedOut': True,
                            'stdout': stdout.decode(errors='replace'),
                            'stderr': stderr.decode(errors='replace')}
            raise
        (directory / (label + '.stdout')).write_bytes(result.stdout)
        (directory / (label + '.stderr')).write_bytes(result.stderr)
        owner[label] = {'command': command, 'exitCode': result.returncode,
                        'stdout': result.stdout.decode(errors='replace'),
                        'stderr': result.stderr.decode(errors='replace')}
        return result

    def require_success(result):
        if result.returncode:
            raise ValueError('required build or symbol inspection failed')

    def check_conversion(result, image, expected, accepted, end, limit):
        if accepted:
            return (result.returncode == 0 and image.is_file() and
                    hex_image(image) == expected)
        diagnostic = f'data and bss end at 0x{end:x}; the limit is 0x{limit:x} (RAM below the stack).'
        return (result.returncode != 0 and diagnostic.encode() in result.stderr and
                not image.exists() and result.stdout == b'')

    save()
    for target in TARGETS:
        baseline = output / target / 'baseline'
        baseline.mkdir(parents=True, exist_ok=True)
        (baseline / 'main.c').write_bytes(MAIN)
        baseline_image = baseline / 'program.out'
        baseline_image.unlink(missing_ok=True)
        descriptor = staging / 'share/ack/descr' / target
        target_row = {'target': target, 'passed': False}
        report['targets'].append(target_row)
        try:
            require_success(run([ack, '-m' + target, '-O0', '-c.out', '-o',
                                 baseline_image.name, 'main.c'], baseline, 'link', target_row))
            symbol_result = run([anm, baseline_image.name], baseline, 'symbols', target_row)
            require_success(symbol_result)
            symbols = {}
            for line in symbol_result.stdout.decode().splitlines():
                fields = line.split()
                if len(fields) == 4 and fields[3] in ('.stacktop', '.minstack', '.isrtop', 'endbss'):
                    if fields[3] in symbols:
                        raise ValueError('duplicate startup boundary symbol')
                    symbols[fields[3]] = int(fields[0], 16)
            if set(symbols) != {'.stacktop', '.minstack', '.isrtop', 'endbss'}:
                raise ValueError('linked startup boundary symbols missing')
            limit = symbols['.stacktop'] - symbols['.minstack']
            sections, _ = linked_image(baseline_image)
            baseline_end = sections[3]['base'] + sections[3]['size']
            if baseline_end != symbols['endbss'] or not 0 < baseline_end < limit:
                raise ValueError('baseline BSS boundary inconsistent with startup symbols')
            limits = converter_limits(descriptor)
            matches_source = sha(descriptor) == source_inputs[f'plat/{target}/descr']
            target_row.update(linkedSymbols=symbols, expectedRamLimit=limit,
                              converterLimits=limits, baselineSections=sections,
                              baselineArtifactSha256=sha(baseline_image),
                              installedDescriptorSha256=sha(descriptor),
                              descriptorMatchesSource=matches_source,
                              passed=limits['ram'] == limit and matches_source)
            if limits['rom'] is None:
                raise ValueError('installed descriptor has no ROM size limit')
            for layout in LAYOUTS:
                for delta, boundary in ((-1, 'below'), (0, 'at'), (1, 'above')):
                    directory = output / target / f'{layout}-{boundary}'
                    directory.mkdir(exist_ok=True)
                    (directory / 'main.c').write_bytes(MAIN)
                    total = limit + delta - baseline_end
                    data = 0 if layout == 'bss-only' else total if layout == 'data-heavy' else total // 2
                    bss = total - data
                    padding = directory / 'padding.s'
                    padding.write_text(padding_source(data, bss))
                    row = {'name': f'{target}-{layout}-{boundary}', 'target': target,
                           'layout': layout, 'boundary': boundary, 'expectedEnd': limit + delta,
                           'expectedRamLimit': limit, 'expectedAccepted': delta <= 0,
                           'dataPaddingBytes': data, 'bssPaddingBytes': bss,
                           'paddingSourceSha256': sha(padding), 'passed': False}
                    report['cases'].append(row)
                    try:
                        linked = directory / 'program.out'
                        linked.unlink(missing_ok=True)
                        require_success(run([ack, '-m' + target, '-O0', '-c.out', '-o',
                                             linked.name, 'main.c', padding.name], directory, 'link', row))
                        sections, expected = linked_image(linked)
                        end = sections[3]['base'] + sections[3]['size']
                        row.update(sections=sections, actualEnd=end, linkedArtifactSha256=sha(linked),
                                   expectedImageBytes=len(expected),
                                   expectedImageSha256=hashlib.sha256(expected).hexdigest())
                        if end != limit + delta:
                            raise ValueError('linked padding did not reach the independently selected boundary')
                        driver_image, direct_image = directory / 'driver.ihx', directory / 'direct.ihx'
                        driver_image.unlink(missing_ok=True)
                        direct_image.unlink(missing_ok=True)
                        driver = run([ack, '-m' + target, '-O0', '-o', driver_image.name,
                                      'main.c', padding.name], directory, 'driver', row)
                        direct = run([aslod, '-r', '-x', '-l', limits['rom'], '-m', limit,
                                      linked.name, direct_image.name], directory, 'converter', row)
                        for label, result, image in (('driver', driver, driver_image),
                                                     ('converter', direct, direct_image)):
                            row[label]['passed'] = check_conversion(
                                result, image, expected, delta <= 0, end, limit)
                            row[label]['outputExists'] = image.exists()
                            if image.is_file():
                                row[label]['artifactSha256'] = sha(image)
                        row['passed'] = row['driver']['passed'] and row['converter']['passed']
                    except (OSError, ValueError, struct.error, subprocess.TimeoutExpired) as error:
                        row['error'] = str(error)
                    print(row['name'], 'passed' if row['passed'] else 'FAILED', flush=True)
                    save()
        except (OSError, ValueError, struct.error, subprocess.TimeoutExpired) as error:
            target_row.update(error=str(error), passed=False)
        print(target + '-descriptor', 'passed' if target_row['passed'] else 'FAILED', flush=True)
        save()
    installed_after = inventory(staging)
    source_after = {str(p.relative_to(ROOT)): sha(p) for p in inputs}
    report.update(stagingInventoryAfterSha256=digest(installed_after),
                  stagingUnchanged=installed == installed_after,
                  sourceInputsUnchanged=source_inputs == source_after,
                  sourceIdentityAfter=source_identity())
    report['passed'] = (len(report['cases']) == len(TARGETS) * len(LAYOUTS) * 3 and
                        all(row['passed'] for row in report['targets'] + report['cases']) and
                        report['stagingUnchanged'] and report['sourceInputsUnchanged'])
    save()
    print(f"{sum(row['passed'] for row in report['cases'])}/{len(report['cases'])} boundary cases; "
          f"{sum(row['passed'] for row in report['targets'])}/{len(TARGETS)} descriptor contracts; "
          + ('PASS' if report['passed'] else 'FAIL'), flush=True)
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
