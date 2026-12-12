#!/usr/bin/env python3
"""Compare the C driver on native and packaged wasm32 ACK at every EM44 and CP/M stage."""

import argparse
import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FIXTURE = ROOT / 'tests/ego/mul.c'
# CP/M returns to the CCP. Its emulator reports normal termination, not main's value.
EXPECTED = {
    'em44': dict(exitCode=126, stdoutHex='3132360a', stderrHex=''),
    'cpm': dict(exitCode=0, stdoutHex='3132360d0a', stderrHex=''),
}
TOOLS = ['bin/ack', 'lib/ack/cpp.ansi', 'lib/ack/em_cemcom.ansi', 'lib/ack/em_opt', 'lib/ack/em_ass']
CPM = ['lib/ack/cpm/as', 'lib/ack/cpm/ncg', 'lib/ack/cpm/top', 'lib/ack/em_led', 'bin/aslod']


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, HERE / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Share the archive policy and the byte-level first-difference oracle with the library suite.
canonical_archive = load_script('build-wasm').canonical_archive
compare = load_script('test-em-library-reproducibility').compare


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')


def read(path):
    return json.loads(path.read_bytes())


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()


def source_tree(revision):
    # UCRT64 has passed HEAD^{tree} to Git as HEAD^tree. Ask for the
    # commit's tree directly, as in test-mips-table-reproducibility.py.
    tree = git('show', '-s', '--format=%T', revision)
    if not re.fullmatch('[0-9a-f]{40}', tree):
        raise ValueError('expected one source tree')
    return tree


def provenance(stage, manifest):
    source = manifest['source']
    revision = source['revision']
    if source['dirty'] or not re.fullmatch('[0-9a-f]{40}', revision):
        raise ValueError('expected a clean, revision-bound Wasm package')
    tree = source_tree(revision)
    # Release SDKs carry SOURCE.json. CI builds the staging tree in this checkout.
    if (stage / 'SOURCE.json').exists():
        native = read(stage / 'SOURCE.json')
        if (not re.fullmatch('[0-9a-f]{40}', native['revision'])
                or native['repository'] != source['repository'] or native['sourceTree'] != tree
                or source_tree(native['revision']) != tree):
            raise ValueError('native SDK and Wasm source trees differ')
    else:
        native = dict(revision=git('rev-parse', 'HEAD'), sourceTree=source_tree('HEAD'))
        if native['revision'] != revision or git('status', '--porcelain', '--untracked-files=no'):
            raise ValueError('use fresh CI staging at the clean Wasm revision or an SDK with SOURCE.json')
    return dict(native=native, wasm=source, tree=tree)


def prepare(stage, package, root, report):
    """Use native programs, with exactly the headers, descriptors and libraries in Wasm."""
    manifest = read(package / 'manifest.json')
    report['source'] = provenance(stage, manifest)
    report['manifestSha256'] = sha((package / 'manifest.json').read_bytes())
    for entry in manifest['files']:
        name = entry['path']
        if Path(name).name != name or sha((package / name).read_bytes()) != entry['sha256']:
            raise ValueError('changed package file: ' + name)
    if manifest['filesystem'] != 'filesystem.json':
        raise ValueError('unexpected package filesystem')
    for rel in TOOLS + ([] if os.name == 'nt' else CPM):
        name = rel + ('.exe' if os.name == 'nt' else '')
        dst = root / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(stage / name, dst)
        report['tools'][name] = sha(dst.read_bytes())
    for entry in read(package / 'filesystem.json')['files']:
        path = PurePosixPath(entry['path'])
        if not path.is_relative_to('/ack/share/ack'):
            continue
        rel = path.relative_to('/ack')
        if '..' in rel.parts or '\\' in str(rel) or ':' in str(rel):
            raise ValueError('unexpected package path: ' + str(rel))
        if rel.parts[2] not in ('em', 'include', 'em44', 'cpm', 'descr'):
            continue
        data = base64.b64decode(entry['data'], validate=True)
        dst = root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        with dst.open('xb') as stream:
            stream.write(data)
        if rel.name in ('c-ansi.m', 'c-ansi.o', 'boot.o', 'libem.a', 'libc.a', 'libend.a', 'libsys.a'):
            original = stage / rel
            item = report['runtime'][str(rel)] = dict(sharedSha256=sha(data))
            if original.is_file():
                raw = original.read_bytes()
                canon = canonical_archive(raw) if rel.suffix == '.a' else raw
                item.update(nativeSha256=sha(raw), nativeCanonicalSha256=sha(canon),
                            nativeMatchesShared=canon == data)


def stages(target, level):
    if target == 'em44':
        return ['k', 'm'] if level else ['k']
    return ['k', 'm', 's'] + (['so'] if level else []) + ['o', 'out']


def compare_row(row, directories, names):
    errors = []
    baseline = directories[0]
    for directory in directories[1:]:
        first = None
        for name in names:
            left, right = baseline / name, directory / name
            check = compare(name, left, right)
            if 'error' in check:
                # A missing peer must not erase the surviving file's hash.
                for side, path in [('left', left), ('right', right)]:
                    if path.is_file():
                        data = path.read_bytes()
                        check[side + 'Bytes'] = len(data)
                        check[side + 'Sha256'] = sha(data)
            if not check['equal'] and first is None:
                first = name
                errors.append(f'{directory.parent.name}/{directory.name}: {name} differs from {baseline.name}')
            check.update(left=baseline.name, right=directory.name)
            row['comparisons'].append(check)
        row['firstDifference'][directory.name] = first
    return errors


def run_native(cmd, directory, environment, row):
    """Keep partial results even when the first reference build stops early."""
    result = None
    try:
        result = subprocess.run(cmd, cwd=directory, env=environment, capture_output=True,
                                check=True, timeout=60)
        if result.stdout or result.stderr:
            raise RuntimeError(f'{directory}: unexpected output {result.stdout!r} {result.stderr!r}')
    except (OSError, subprocess.SubprocessError, RuntimeError) as error:
        outcome = result if result is not None else error
        evidence = dict(build=directory.name, command=list(map(str, cmd)),
                        exitCode=getattr(outcome, 'returncode', None), files={})
        for stream in ('stdout', 'stderr'):
            evidence[stream + 'Hex'] = (getattr(outcome, stream, None) or b'').hex()
        for name in row['files']:
            path = directory / name
            if path.is_file():
                data = path.read_bytes()
                evidence['files'][name] = dict(bytes=len(data), sha256=sha(data))
            else:
                evidence.setdefault('firstMissing', name)
        row['nativeFailure'] = evidence
        raise


def qualify(package, sdk, out, report, args):
    plans = {host: [] for host in ['node', *args.browser]}
    images, cases = [], []
    if args.reference:
        receipt = args.reference / 'summary.json'
        reference = read(receipt)
        if (reference['status'] != 'passed' or reference['host'] != 'Linux'
                or reference['manifestSha256'] != report['manifestSha256']
                or reference['sourceSha256'] != report['sourceSha256']):
            raise ValueError('expected a passing Linux reference for the identical package and fixture')
        report['linuxReferenceSha256'] = sha(receipt.read_bytes())
    environment = os.environ | {'ACKDIR': sdk.as_posix()}
    ack = sdk / ('bin/ack.exe' if os.name == 'nt' else 'bin/ack')
    for target in EXPECTED:
        if os.name == 'nt' and target == 'cpm':
            report['unsupported'][target] = 'Stock Windows omits the CP/M backend (build.py)'
            continue
        for level in (0, 1):
            stops = stages(target, level)
            output = 'program.out' if target == 'em44' else 'program.com'
            names = ['mul.' + s for s in stops] + [output]
            row = dict(target=target, optimize=level, files=names, comparisons=[],
                       firstDifference={}, executions={})
            report['cells'].append(row)
            dirs = []
            for host in ['native', *plans]:
                for rep in (1, 2):
                    directory = out / f'{target}-O{level}' / f'{host}-{rep}'
                    directory.mkdir(parents=True)
                    dirs.append(directory)
                    shutil.copyfile(FIXTURE, directory / 'mul.c')
                    if host == 'native':
                        cmd = [ack, '-m' + target, '-O' + str(level), '-t', 'mul.c', '-o', output]
                        run_native(cmd, directory, environment, row)
                    else:
                        plans[host].append(dict(target=target, optimize=level, directory=str(directory),
                                                stops=stops, output=output))
                    images.append(dict(target=target, path=str(directory / output)))
            if args.reference:
                ref = dirs[0].parent / 'linux-reference'
                ref.mkdir()
                for name in names:
                    shutil.copyfile(args.reference / ref.parent.name / 'native-1' / name, ref / name)
                dirs.append(ref)
                images.append(dict(target=target, path=str(ref / output)))
            cases.append((row, dirs, names))

    def node(script, inputs):
        path = out / (script + '.json')
        write(path, inputs)
        return subprocess.check_output(['node', HERE / (script + '.mjs'), package, path], timeout=240)

    try:
        node('host-repro-build', plans.pop('node'))
        for browser, plan in plans.items():
            from host_repro_browser import build
            report['browsers'][browser] = build(package, browser, plan, args.executables.get(browser))
    finally:
        for row, dirs, names in cases:
            report['errors'].extend(compare_row(row, dirs, names))
    # Even a broken executable should leave an intact first-divergence receipt.
    write(out / 'summary.json', report)
    results = json.loads(node('host-repro-run', images))
    if len(results) != len(images):
        raise ValueError('missing execution result')
    for image, result in zip(images, results):
        directory = Path(image['path']).parent
        row = next(r for r, dirs, _ in cases if directory in dirs)
        row['executions'][directory.name] = result
        if result != EXPECTED[row['target']]:
            report['errors'].append(f'{directory}: unexpected execution {result}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--reference', type=Path, help='also compare the saved Linux native files')
    parser.add_argument('--browser', action='append', default=[], choices=['chromium', 'firefox', 'webkit'])
    parser.add_argument('--executable', action='append', default=[], metavar='ENGINE=PATH',
                        help='override the Playwright executable for one of the selected engines')
    args = parser.parse_args()
    args.executables = {}
    for item in args.executable:
        key, _, value = item.partition('=')
        if key not in args.browser or not value or key in args.executables:
            parser.error('use --executable ENGINE=PATH once per selected browser')
        args.executables[key] = str(Path(value).resolve())
    if len(set(args.browser)) != len(args.browser):
        parser.error('select each browser only once')
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    report = dict(schemaVersion=1, status='failed', host=platform.system(), arch=platform.machine(),
                  node=subprocess.check_output(['node', '-v'], text=True).strip(),
                  sourceSha256=sha(FIXTURE.read_bytes()), tools={}, runtime={}, cells=[], browsers={},
                  unsupported={}, errors=[])
    try:
        with tempfile.TemporaryDirectory() as tmp:
            sdk = Path(tmp)
            prepare(args.staging.resolve(), args.package.resolve(), sdk, report)
            qualify(args.package.resolve(), sdk, out, report, args)
        if not report['errors']:
            report['status'] = 'passed'
    except Exception as exc:
        report['errors'].append(str(exc))
        raise
    finally:
        write(out / 'summary.json', report)
    if report['errors']:
        raise SystemExit('\n'.join(report['errors']))
    print(f"{len(report['cells'])} cells passed, two builds per host, exact bytes, output and status")


if __name__ == '__main__':
    main()
