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
import struct
import subprocess

from i51_image import converter_limits, hex_image, linked_image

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
    inputs = [Path(__file__), ROOT / 'scripts/i51_image.py',
              ROOT / 'h/out.h', ROOT / 'util/amisc/aslod.c']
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
