#!/usr/bin/env python3
"""Recheck the Linux reference or a native consumer of that reference."""
import argparse
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('repro', HERE / 'test-host-repro.py')
repro = importlib.util.module_from_spec(spec)
spec.loader.exec_module(repro)
LINUX = 'linux-x86_64'
CONSUMERS = ('darwin-arm64', 'darwin-x86_64', 'windows-x86_64')
HOSTS = (LINUX, *CONSUMERS)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def check_linux(root, language, manifest, digest, images, results):
    data = repro.read(root / 'summary.json')
    check(data['language'] == language and data['nativeEgo'] is True
          and data['manifestSha256'] == digest and re.fullmatch('[0-9a-f]{40}', data['source']['tree']),
          f'{root}: wrong language, coverage, package or source tree')
    # Rebuild every comparison and validate the exact build names, file lists
    # and guest results before using them to locate the images in this copy.
    repro.verify_reference(root, data, data, ci_manifest=manifest)
    count = 0
    for cell in data['cells']:
        target = cell['target']
        folder = root / f"{target}-O{cell['optimize']}"
        count += len(cell['comparisons'])
        for build in cell['executions']:
            image = folder / build / cell['files'][-1]
            images.append(dict(target=target, path=str(image.resolve())))
            results.append(repro.expected(language, target))
    return count, data


def check_language(root, reference, language, host, manifest, digest, images, results):
    data = repro.read(root / 'summary.json')
    original = reference / 'summary.json'
    linux = repro.read(original)
    windows = host == 'windows-x86_64'
    excluded = {'cpm': 'Stock Windows omits the CP/M backend (build.py)'} if windows else {}
    check(repro.host_id(data['host'], data['arch']) == host and data['status'] == 'passed'
          and data['errors'] == [] and data['browsers'] == {} and data['unsupported'] == excluded
          and data['language'] == linux['language'] == language and data['nativeEgo'] is True
          and repro.same_json(data['schemaVersion'], 1), f'{root}: wrong host or coverage')
    check(data['linuxReferenceSha256'] == repro.sha(original.read_bytes())
          and data['manifestSha256'] == digest
          and data['source']['native']['revision'] == manifest['source']['revision']
          and data['source']['native']['sourceTree'] == linux['source']['tree']
          and re.fullmatch('[0-9a-f]{40}', linux['source']['tree']),
          f'{root}: different reference, package or source')
    repro.verify_reference(reference, linux, data, ci_manifest=manifest)
    suffix = '.exe' if windows else ''
    tools = {name + suffix for name in repro.native_tools(language, True, not windows)}
    check(set(data['tools']) == tools and all(re.fullmatch('[a-f0-9]{64}', v)
          for v in data['tools'].values()), f'{root}: incomplete compiler inventory')
    check(set(data['runtime']) == repro.RUNTIME_PATHS, f'{root}: unexpected runtime inventory')

    count = 0
    pending = {(target, level) for target in repro.TARGETS if target not in excluded
               for level in repro.levels(True)}
    for cell in data['cells']:
        target, level = cell['target'], cell['optimize']
        check(type(level) is int and (target, level) in pending, f'{root}: unexpected or repeated cell')
        pending.remove((target, level))
        folder = root / f'{target}-O{level}'
        builds = ['native-1', 'native-2']
        if level < 2:
            builds.extend(['node-1', 'node-2'])
        builds.append('linux-reference')
        dirs = [folder / build for build in builds]
        names = ['mul.' + stage for stage in repro.stages(target, level)]
        names.append('program.out' if target == 'em44' else 'program.com')
        # The imported directory contains outputs only. Never trust the absolute
        # image paths recorded on the original runner.
        for name in names:
            check((dirs[-1] / name).read_bytes() ==
                  (reference / folder.name / 'native-1' / name).read_bytes(),
                  f'{folder}: imported Linux {name} differs')
        for directory in dirs[:-1]:
            check(repro.sha((directory / repro.FIXTURES[language]).read_bytes()) == data['sourceSha256'],
                  f'{directory}: changed fixture')
        expected = repro.expected(language, target)
        rebuilt = dict(target=target, optimize=level, files=names, comparisons=[], firstDifference={},
                       executions={build: expected for build in builds})
        errors = repro.compare_row(rebuilt, dirs, names)
        check(not errors and repro.same_json(cell, rebuilt), f'{folder}: incomplete or altered replay')
        count += len(rebuilt['comparisons'])
        for directory in dirs:
            images.append(dict(target=target, path=str((directory / names[-1]).resolve())))
            results.append(expected)
    check(not pending, f'{root}: missing cells {sorted(pending)}')
    return count, data, linux


def check_receipt(root, report, required=False):
    # CI reruns every image, even if the present invocation only checks files.
    receipt = root / 'audit.json'
    if receipt.exists():
        expected = dict(report, rerun=report['executionRecords'])
        check(repro.same_json(repro.read(receipt), expected),
              f'{receipt}: saved CI audit disagrees with the replay')
    elif required:
        raise ValueError(f'{receipt}: missing required CI audit')


def audit(root, reference, package, host, revision, rerun=False, require_audit=False):
    check((host == LINUX) == (reference is None),
          'supply --reference only for macOS and Windows, where it is required')
    manifest = repro.read(package / 'manifest.json')
    digest = repro.sha((package / 'manifest.json').read_bytes())
    check(host in HOSTS and re.fullmatch('[0-9a-f]{40}', revision) and
          manifest['source']['revision'] == revision and manifest['source']['dirty'] is False,
          'expected a clean package from the specified revision')
    repro.package_inputs(package, manifest)
    images, results, tools, summaries = [], [], {}, {}
    count = 0
    reference_comparisons = reference_executions = 0
    identity = None
    for language in repro.FIXTURES:
        directory = root / language
        if host == LINUX:
            n, data = check_linux(directory, language, manifest, digest, images, results)
        else:
            n, data, linux = check_language(directory, reference / language, language, host,
                                            manifest, digest, images, results)
            # verify_reference already reconstructed all the Linux cells,
            # including the CP/M builds omitted from Windows.
            for cell in linux['cells']:
                reference_comparisons += len(cell['comparisons'])
                reference_executions += len(cell['executions'])
        count += n
        if identity is None:
            identity = (data['source']['tree'], data['runtime'])
        check(repro.same_json(identity, (data['source']['tree'], data['runtime'])),
              f'{language}: inconsistent source tree or runtime')
        for name, value in data['tools'].items():
            check(tools.setdefault(name, value) == value, f'{language}: inconsistent {name}')
        summary = repro.sha((directory / 'summary.json').read_bytes())
        summaries[language] = (dict(linux=summary) if host == LINUX else
                               dict(linux=data['linuxReferenceSha256'], native=summary))
    report = dict(host=host, revision=revision, manifestSha256=digest, summarySha256=summaries,
                  comparisons=count, executionRecords=len(results))
    check_receipt(root, report, require_audit)
    if reference is not None:
        linux_summaries = {lang: dict(linux=item['linux']) for lang, item in summaries.items()}
        check_receipt(reference, dict(report, host=LINUX, summarySha256=linux_summaries,
                                      comparisons=reference_comparisons,
                                      executionRecords=reference_executions))
    if rerun:
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / 'images.json'
            repro.write(plan, images)
            raw = subprocess.check_output(['node', HERE / 'host-repro-run.mjs', package, plan], timeout=240)
            check(repro.same_json(json.loads(raw, object_pairs_hook=repro.unique_fields), results),
                  'rerun disagrees with the recorded output or status')
    return dict(report, rerun=len(results) if rerun else 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, help='host-repro directory or extracted native CI artifact')
    parser.add_argument('--reference', type=Path, help='Linux host-repro directory for a native consumer')
    parser.add_argument('--package', required=True, type=Path, help='extracted Linux ack-wasm.zip')
    parser.add_argument('--host', choices=HOSTS, required=True)
    parser.add_argument('--revision', required=True, help='expected workflow checkout SHA')
    parser.add_argument('--require-audit', action='store_true',
                        help='reject older archives without audit.json (always checked when present)')
    parser.add_argument('--rerun', action='store_true', help='also run the images with the trusted package in Node')
    try:
        print(json.dumps(audit(**vars(parser.parse_args())), indent=2))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as exc:
        raise SystemExit(f'host replay failed: {exc}') from exc


if __name__ == '__main__':
    main()
