#!/usr/bin/env python3
"""Replay the published rc.3 MINIX68K browser builds and run their exact bytes."""

import argparse
import asyncio
import base64
import hashlib
import json
from pathlib import Path
import runpy
import sys
import tempfile
from types import SimpleNamespace
import zipfile

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'scripts'))
matrix = runpy.run_path(str(ROOT / 'scripts/test-wasm-targets.py'))
require, sha256 = matrix['require'], matrix['sha256']
write_json = matrix['BASE'].write_json
REVISION = '792d96093bec11f3f653daad558c48d932a9a160'
ARCHIVE = '4aca88f560014c66711e9e4c13996b343d8d9052ac63c1af89d2994bf50b0349'
REFERENCE = ROOT / 'doc/audit/2026-12-20/minix68k-rc3.json'


def reference():
    require(sha256(REFERENCE) == '031df637f1553a1e2ec84c80cefe00573722bd4b98c9d164f45ab3f3cd4f466b',
            'changed native reference')
    data = json.loads(REFERENCE.read_bytes())
    rows = {(c['language'], c['fixture'], c['optimization']): c for c in data['cells']}
    require(data['sourceRevision'] == REVISION and len(rows) == 28, 'wrong reference matrix')
    return rows


def compile_browser(args):
    require(sha256(args.archive) == ARCHIVE, 'expected the published rc.3 Wasm ZIP')
    with tempfile.TemporaryDirectory() as tmp:
        args.package = Path(tmp).resolve()
        with zipfile.ZipFile(args.archive) as archive:
            archive.extractall(tmp)
        manifest = json.loads((args.package / 'manifest.json').read_bytes())
        capabilities = manifest['capabilities']
        detail = capabilities['targetDetails']['minix68k']
        require(manifest['source']['revision'] == REVISION and
                detail['algolRuntimeProfile'] == matrix['MINIX_PROFILE'], 'wrong compiler profile')
        fixtures = {f['id']: f for f in matrix['fixtures']()}
        cells = []
        for (language, name, opt), row in reference().items():
            fixture = fixtures[name]
            require(fixture['language'] == language and fixture['profile'] == row['profile']
                    and fixture['expectedOutput'] == row['output'], 'changed fixture ' + name)
            cell = dict(target='minix68k', language=language, id=name, optimize=opt,
                        profile=row['profile'], filename='program' + detail['extension'],
                        maxArtifactBytes=detail['maxArtifactBytes'])
            if language == 'algol68':
                cell['runtimeProfile'] = detail['algolRuntimeProfile']
            cells.append(cell)
        inputs = args.output / 'cases.json'
        write_json(inputs, dict(capabilities=capabilities, targets=['minix68k'], cells=cells,
                                fixtures=list(fixtures.values()), timeoutMs=args.timeout * 1000))
        result = asyncio.run(matrix['browser_suite'](args, inputs, len(cells)))
        for cell, expected in zip(result['cells'], cells, strict=True):
            require(cell['status'] == 'passed' and all(cell[k] == v for k, v in expected.items()),
                    f"failed or mismatched compile {expected}: {cell.get('error')}")
        bundle = dict(archiveSha256=ARCHIVE, engine=result['engine'], inputSha256=sha256(inputs),
                      rawSha256=sha256(args.output / (args.browser + '-raw.json')),
                      images=[c['artifactBase64'] for c in result['cells']])
        checked_images(bundle)
        write_json(args.output / 'bundle.json', bundle)
        print(result['engine'], len(cells), 'compiled images match the native reference')


def checked_images(bundle):
    require(bundle['archiveSha256'] == ARCHIVE, 'unexpected compiler archive')
    images = []
    for row, encoded in zip(reference().values(), bundle['images'], strict=True):
        image = base64.b64decode(encoded, validate=True)
        require(len(image) == row['imageBytes'] and hashlib.sha256(image).hexdigest() == row['imageSha256'],
                f"wrong image for {row['fixture']} -O{row['optimization']}")
        images.append((row, image))
    return images


def execute(args):
    bundle = json.loads(args.bundle.read_bytes())
    args.minix_pilot = runpy.run_path(str(ROOT / 'scripts/test-minix68k-pilot.py'))
    args.minix_args = SimpleNamespace(runner=args.runner.resolve(), output=args.output, timeout=args.timeout,
                                      max_instructions=10000000, max_output_bytes=1048576)
    runner = dict(kind='minix68k-application', status='available')
    runs = []
    report = dict(engine=bundle['engine'], bundleSha256=sha256(args.bundle),
                  runnerSha256=sha256(args.runner), runs=runs)
    for row, image in checked_images(bundle):
        name = f"{row['fixture']}-O{row['optimization']}"
        directory = args.output / name
        directory.mkdir()
        artifact = directory / 'program.out'
        artifact.write_bytes(image)
        cell = {'runtimeProfile': matrix['MINIX_PROFILE']} if row['language'] == 'algol68' else {}
        result = matrix['execute_artifact'](artifact, {'expectedOutput': row['output']}, runner, args, cell)
        write_json(directory / 'execution.json', result)
        require(result['status'] == 'passed', name + ' guest failure')
        for key in ('observation', 'relocatedObservation'):
            if key in result:
                obs = result[key]
                runs.append(dict(case=name, imageSha256=obs['artifact']['sha256'],
                                 base=obs['configuration']['loadBase'], instructions=obs['result']['instructions'],
                                 guestExit=obs['result']['guestExit'], stdoutSha256=obs['stdout']['sha256'],
                                 stderrSha256=obs['stderr']['sha256']))
    require(len(runs) == 32 and sha256(args.runner) == report['runnerSha256'], 'incomplete or changed runner')
    write_json(args.output / 'report.json', report)
    print(bundle['engine'], len(runs), 'guest executions passed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--timeout', type=int, default=60)
    commands = parser.add_subparsers(dest='command', required=True)
    build = commands.add_parser('compile')
    build.add_argument('--archive', type=Path, required=True)
    build.add_argument('--browser', choices=('firefox', 'webkit'), required=True)
    build.set_defaults(executable=None)
    run = commands.add_parser('execute')
    run.add_argument('--bundle', type=Path, required=True)
    run.add_argument('--runner', type=Path, required=True)
    args = parser.parse_args()
    args.output = args.output.resolve()
    args.output.mkdir(parents=True)
    (compile_browser if args.command == 'compile' else execute)(args)


if __name__ == '__main__':
    main()
