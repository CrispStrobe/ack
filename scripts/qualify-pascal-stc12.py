#!/usr/bin/env python3
"""Compare standalone CrispLib Pascal on an extracted SDK and a released ACK Wasm package."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from i51_image import converter_limits, hex_image, linked_image

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / 'tests/wasm/pascal-stc12.mjs'
EDITOR = ROOT / 'tests/wasm/pascal/crc-editor.p'
CRISP = 'c01a533da25b42ab70c35d2cbcabfff32e487dd2'
MANIFEST = '42a4ba3ef12b632c840bc08c2f99b9ac31d9339059883d356071fe07a6a59c28'
RUNNER = {
    'emu8051.js': '99d371302bac871c8b269d503635bcf9a245a8892f7c4da6677595ed9e21f64b',
    'emu8051.wasm': '013f7498fee877751be39ebe82129609916b1a57d39660905794bd392a3b0c7f',
}
BUDGET = 10_000_000


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def preflight(args):
    require(args.runner.is_file() and os.access(args.runner, os.X_OK),
            'missing or non-executable native emu8051 runner')
    for name, digest in RUNNER.items():
        path = args.emulator / 'build' / name
        require(path.is_file() and sha(path.read_bytes()) == digest,
                f'missing or mismatched emulator asset {name}')
    raw = (args.package / 'manifest.json').read_bytes()
    require(sha(raw) == args.manifest_sha256, 'unexpected Wasm package manifest')
    manifest = json.loads(raw)
    names = {entry['path'] for entry in manifest['files']}
    installed = {str(p.relative_to(args.package)) for p in args.package.rglob('*') if p.is_file()}
    require(len(names) == len(manifest['files']) and installed == names | {'manifest.json'},
            'package file set differs from manifest')
    require(not manifest['source']['dirty'], 'expected a clean release build')
    for entry in manifest['files']:
        data = (args.package / entry['path']).read_bytes()
        require(len(data) == entry['bytes'] and sha(data) == entry['sha256'],
                f"package mismatch for {entry['path']}")
    sdk = json.loads((args.staging / 'SOURCE.json').read_bytes())
    descriptor = args.staging / 'share/ack/descr/stc12'
    model = manifest['capabilities']['targetDetails']['stc12']['dataModel']
    require(model['descriptor']['sha256'] == sha(descriptor.read_bytes()),
            'SDK and package disagree on the STC12 descriptor')
    limits = converter_limits(descriptor)
    require(limits['rom'] == 61440 and limits['ram'] == 800, 'unexpected STC12 limits')
    return manifest['source'], {k: sdk[k] for k in ('revision', 'version', 'host')}, limits


def layout(directory, sdk, limits):
    sections, image = linked_image(directory / 'program.out')
    require(image == hex_image(directory / 'program.ihx') and 0 < len(image) <= limits['rom'],
            'linked flash contents or size mismatch')
    listing = subprocess.check_output([sdk / 'bin/anm', 'program.out'], cwd=directory,
                                      text=True, timeout=30)
    names = {'.stacktop', '.minstack', '.stkgap', '.isrtop', '.halt', 'endbss', 'endibss'}
    symbols = {}
    for line in listing.splitlines():
        fields = line.split()
        if len(fields) == 4 and fields[-1] in names:
            require(fields[-1] not in symbols, 'duplicate startup symbol ' + fields[-1])
            symbols[fields[-1]] = int(fields[0], 16)
    require(symbols.keys() == names and len(sections) == 7, 'missing startup layout')
    for name, section in [('endbss', sections[3]), ('endibss', sections[6])]:
        require(symbols[name] == section['base'] + section['size'], f'inconsistent {name}')
    top = symbols['.stacktop']
    require(symbols['endbss'] <= limits['ram'] == top - symbols['.minstack'] and
            symbols['.isrtop'] == 1024 and top == 928 and symbols['.stkgap'] == 32 and
            0 < symbols['endibss'] <= 128, 'unexpected stack or static data bounds')
    return dict(symbols=symbols, flashBytes=len(image), flashSha256=sha(image),
                initialMainStackSpace=top - symbols['endbss'],
                interruptStackBytes=symbols['.isrtop'] - top,
                hardwareStackBytes=256 - symbols['endibss'])


def native(args, directory, limits, level, uart, status):
    env = os.environ | {'ACKDIR': str(args.staging)}
    command = [args.staging / 'bin/ack', '-mstc12', f'-O{level}', '-DCRISP_PASCAL_ONLY']
    for options in (['main.p', '-o', 'program.ihx'], ['-c.out', '-o', 'program.out', 'main.p']):
        subprocess.run(command + options, cwd=directory, env=env, check=True, timeout=60)
    memory = layout(directory, args.staging, limits)

    def simulate(budget):
        return subprocess.run([args.runner, '-p', '0', '-c', '-P', 'profile.log',
                               '-n', str(budget), 'program.ihx'], cwd=directory,
                              input=b'', capture_output=True, timeout=30)

    short = simulate(1)
    require(short.returncode == 2 and not short.stdout and b'cycle budget exhausted' in short.stderr,
            'short run should exhaust its budget before UART output')
    result = simulate(BUDGET)
    cycles = re.fullmatch(rb'cycles (\d+)\n', result.stderr)
    require(result.returncode == 0 and result.stdout == uart + bytes([status]) and cycles,
            f'{directory.name} unexpected native result {result.stdout!r} {result.stderr!r}')
    hex_file = (directory / 'program.ihx').read_bytes()
    return dict(name=directory.name, optimize=level, mainSha256=sha((directory / 'main.p').read_bytes()),
                hexSha256=sha(hex_file), hexBytes=len(hex_file), uartHex=result.stdout.hex(),
                guestStatus=status, cycles=int(cycles[1]), memory=memory)


def qualify(args, work):
    source, sdk, limits = preflight(args)

    def upstream(path):
        return subprocess.check_output(['git', '-C', args.crisplib, 'show', f'{CRISP}:{path}'],
                                       timeout=30)

    includes = {name: upstream('pascal/core/' + name) for name in ('crc16-type.p.inc', 'crc16.p.inc')}
    editor = EDITOR.read_bytes()
    fixtures = [
        ('upstream', upstream('tests/ack/check.p'), b'CRC16 OK\n', 0),
        ('editor', editor, b'10673\n', 0),
        ('edited', editor.replace(b'123456789', b'123456788'), b'14736\n', 0),
        ('halt', editor.replace(b'\nend.', b';\n  halt(7)\nend.'), b'10673\n', 7),
    ]
    runs = []
    for level in (0, 1):
        for name, program, uart, status in fixtures:
            directory = work / f'{name}-O{level}'
            directory.mkdir()
            for filename, data in {'main.p': program, **includes}.items():
                (directory / filename).write_bytes(data)
            runs.append(native(args, directory, limits, level, uart, status))
    replay = subprocess.check_output(
        ['node', WORKER, args.package, args.emulator / 'build'], cwd=work, text=True,
        input=json.dumps(dict(runs=runs, budget=BUDGET)), timeout=240)
    inputs = [Path(__file__), ROOT / 'scripts/i51_image.py', WORKER, EDITOR,
              ROOT / 'scripts/stc12-run/emu8051-run.c',
              ROOT / 'scripts/stc12-run/emscripten/emscripten.h']
    installed = {str(p.relative_to(args.staging)): sha(p.read_bytes())
                 for p in sorted(args.staging.rglob('*')) if p.is_file()}
    return dict(schemaVersion=1, target='STC12C5A60S2', provider='CRISP_PASCAL_ONLY',
                packageSource=source, manifestSha256=args.manifest_sha256, sdkSource=sdk,
                stagingInventorySha256=sha(json.dumps(installed, sort_keys=True, separators=(',', ':')).encode()),
                runnerSha256=sha(args.runner.read_bytes()), wasmRunnerSha256=RUNNER,
                sourceSha256={str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in inputs},
                crispLibRevision=CRISP, includeSha256={k: sha(v) for k, v in includes.items()},
                converterLimits=limits, cycleBudget=BUDGET, **json.loads(replay))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('package', 'staging', 'crisplib', 'emulator', 'runner'):
        parser.add_argument('--' + name, type=lambda s: Path(s).resolve(), required=True)
    parser.add_argument('--manifest-sha256', default=MANIFEST)
    parser.add_argument('--output', type=Path, default=Path('.obj/pascal-stc12.json'))
    args = parser.parse_args()
    try:
        with TemporaryDirectory(prefix='ack-pascal-stc12-') as tmp:
            report = qualify(args, Path(tmp))
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        parser.exit(1, f'STC12 Pascal qualification failed: {error}\n')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print(f"{len(report['runs'])} STC12 Pascal comparisons passed, saved {args.output}")


if __name__ == '__main__':
    main()
