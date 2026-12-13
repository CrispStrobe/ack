#!/usr/bin/env python3
"""Compare C, Pascal and Modula-2 on native and packaged wasm32 ACK at every EM44 and CP/M stage."""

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

from brickwright_provenance import inventory_hash, staged_inventory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FIXTURES = {'c': 'mul.c', 'pascal': 'mul.p', 'modula2': 'mul.mod'}
FRONTENDS = {
    'c': ['lib/ack/cpp.ansi', 'lib/ack/em_cemcom.ansi'],
    'pascal': ['lib/ack/em_pc'],
    'modula2': ['lib/ack/em_m2'],
}
TOOLS = ['bin/ack', 'lib/ack/em_opt', 'lib/ack/em_ass']
EGO = ['lib/ack/em_ego', 'lib/ack/em_opt2'] + [
    'lib/ack/ego/' + name for name in ('bo', 'ca', 'cf', 'cj', 'cs', 'ic', 'il', 'lv', 'ra', 'sp', 'sr', 'ud')
]
TARGETS = ('em44', 'cpm')
CPM = ['lib/ack/cpm/as', 'lib/ack/cpm/ncg', 'lib/ack/cpm/top', 'lib/ack/em_led', 'bin/aslod']
BROWSERS = ['chromium', 'firefox', 'webkit']
RUNTIME_PATHS = {
    f'share/ack/{target}/{name}'
    for target, extras in (
        ('em44', ('c-ansi.m', 'pascal.m', 'modula2.m')),
        ('cpm', ('boot.o', 'c-ansi.o', 'pascal.o', 'modula2.o', 'libem.a')),
    )
    for name in ('libc.a', 'libend.a', 'libsys.a', 'libpascal.a', 'libmodula2.a', *extras)
}


def expected(language, target):
    # Only the C fixture returns the sum. CP/M reports normal CCP termination.
    return dict(exitCode=126 if language == 'c' and target == 'em44' else 0,
                stdoutHex='3132360d0a' if target == 'cpm' else '3132360a', stderrHex='')


def fixture(language):
    return ROOT / 'tests/ego' / FIXTURES[language]


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, HERE / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Share the archive policy and the byte-level first-difference oracle with the library suite.
canonical_archive = load_script('build-wasm').canonical_archive
compare = load_script('test-em-library-reproducibility').compare
package_inventory = load_script('test-wasm').package_inventory


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')


def unique_fields(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError(f'duplicate JSON field: {key}')
        fields[key] = value
    return fields


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique_fields)


def same_json(left, right):
    # Python equates False, 0 and 0.0 even inside nested lists and dictionaries.
    return (json.dumps(left, sort_keys=True, allow_nan=False)
            == json.dumps(right, sort_keys=True, allow_nan=False))


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()


def source_tree(revision):
    # UCRT64 has passed HEAD^{tree} to Git as HEAD^tree. Ask for the
    # commit's tree directly, as in test-mips-table-reproducibility.py.
    tree = git('show', '-s', '--format=%T', revision)
    if not re.fullmatch('[0-9a-f]{40}', tree):
        raise ValueError('expected one source tree')
    return tree


def provenance(stage, manifest, language):
    source = manifest['source']
    revision = source['revision']
    if source['dirty'] is not False or not re.fullmatch('[0-9a-f]{40}', revision):
        raise ValueError('expected a clean, revision-bound Wasm package')
    tree = source_tree(revision)
    path = fixture(language)
    record = revision + ':' + path.relative_to(ROOT).as_posix()
    if git('rev-parse', record) != git('hash-object', str(path)):
        raise ValueError('fixture differs from the compiler source revision')
    # Release SDKs carry SOURCE.json. The Wasm manifest identifies its
    # own Linux build by content, even in a checkout with newer tests.
    if (stage / 'SOURCE.json').exists():
        native = read(stage / 'SOURCE.json')
        if (not re.fullmatch('[0-9a-f]{40}', native['revision'])
                or native['repository'] != source['repository'] or native['sourceTree'] != tree
                or source_tree(native['revision']) != tree):
            raise ValueError('native SDK and Wasm source trees differ')
    elif platform.system() == 'Linux':
        inventory = staged_inventory(stage)
        if (inventory['sha256'] != manifest['native']['toolchainSha256']
                or not same_json(inventory['fileCount'], manifest['native']['toolchainFileCount'])):
            raise ValueError('Linux staging differs from the Wasm packager toolchain')
        native = dict(revision=revision, sourceTree=tree, toolchainSha256=inventory['sha256'],
                      toolchainFiles=inventory['files'])
    else:
        # The macOS and Windows jobs compile their own host programs.
        native = dict(revision=git('rev-parse', 'HEAD'), sourceTree=source_tree('HEAD'))
        if native['revision'] != revision or git('status', '--porcelain', '--untracked-files=no'):
            raise ValueError('use fresh CI staging at the clean Wasm revision or an SDK with SOURCE.json')
    return dict(native=native, wasm=source, tree=tree)


def native_tools(language, ego, cpm):
    return TOOLS + FRONTENDS[language] + (CPM if cpm else []) + (EGO if ego else [])


def package_inputs(package, manifest):
    """Verify both the outer files and the entries used by the virtual compiler."""
    # Windows Path ordering folds case, while the package is produced on Linux.
    files = [f for f in package_inventory(package)['files'] if f['path'] != 'manifest.json']
    if not same_json(sorted(files, key=lambda f: f['path']), manifest['files']):
        raise ValueError('Wasm package inventory differs from the manifest')
    if manifest['filesystem'] != 'filesystem.json':
        raise ValueError('unexpected package filesystem')
    filesystem = read(package / 'filesystem.json')
    rows = filesystem['files']
    inventory = manifest['filesystemInventory']
    if (not same_json(manifest['schemaVersion'], 1) or not same_json(filesystem['schemaVersion'], 1)
            or not isinstance(rows, list)
            or not isinstance(inventory, list) or len(rows) != len(inventory)
            or not same_json(len(rows), manifest['filesystemFileCount'])):
        raise ValueError('inconsistent package filesystem schema or file count')
    pending = {item['path']: item for item in inventory}
    if len(pending) != len(inventory):
        raise ValueError('duplicate package inventory path')
    inputs = {}
    for row in rows:
        name = row['path']
        path = PurePosixPath(name)
        item = pending.pop(name, None)
        if (item is None or not name.startswith('/ack/') or str(path) != name
                or '..' in path.parts or '\\' in name or ':' in name):
            raise ValueError(f'unexpected or duplicate package path: {name}')
        data = base64.b64decode(row['data'], validate=True)
        digest = sha(data)
        if not same_json(item['bytes'], len(data)) or item['sha256'] != digest:
            raise ValueError(f'package bytes differ from inventory: {name}')
        # build-wasm normalizes only archive member metadata.
        if path.suffix == '.a':
            try:
                canonical = canonical_archive(data)
            except RuntimeError as exc:
                raise ValueError(f'invalid packaged archive: {name}') from exc
            if canonical != data:
                raise ValueError(f'noncanonical packaged archive: {name}')
        elif item['nativeSha256'] != digest:
            raise ValueError(f'non-archive differs from native input: {name}')
        inputs[path] = data
    return inputs


def prepare(stage, package, root, report):
    """Use native programs, with exactly the headers, descriptors and libraries in Wasm."""
    manifest = read(package / 'manifest.json')
    language = report['language']
    report['source'] = provenance(stage, manifest, language)
    report['manifestSha256'] = sha((package / 'manifest.json').read_bytes())
    inputs = package_inputs(package, manifest)
    for rel in native_tools(language, report['nativeEgo'], os.name != 'nt'):
        name = rel + ('.exe' if os.name == 'nt' else '')
        dst = root / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(stage / name, dst)
        report['tools'][name] = sha(dst.read_bytes())
    for path, data in inputs.items():
        if not path.is_relative_to('/ack/share/ack') or len(path.parts) < 5:
            continue
        rel = path.relative_to('/ack')
        if rel.parts[2] not in ('em', 'include', 'em44', 'cpm', 'descr', 'ego'):
            continue
        dst = root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        with dst.open('xb') as stream:
            stream.write(data)
        if str(rel) in RUNTIME_PATHS:
            original = stage / rel
            item = report['runtime'][str(rel)] = dict(sharedSha256=sha(data))
            if original.is_file():
                raw = original.read_bytes()
                canon = canonical_archive(raw) if rel.suffix == '.a' else raw
                item.update(nativeSha256=sha(raw), nativeCanonicalSha256=sha(canon),
                            nativeMatchesShared=canon == data)


def levels(ego):
    return range(5 if ego else 2)


def stages(target, level):
    result = ['k']
    if level or target == 'cpm':
        result.append('m')
    if level >= 2:
        result.extend(['gk', 'g'])
    if target == 'cpm':
        result.extend(['s'] + (['so'] if level else []) + ['o', 'out'])
    return result


def host_id(system, machine):
    arch = {'amd64': 'x86_64', 'aarch64': 'arm64'}.get(machine.lower(), machine.lower())
    return system.lower() + '-' + arch


def verify_linux_runtime(reference, current, manifest, digests):
    """Bind the saved Linux runtime to its staging files and the shared package."""
    runtime = reference.get('runtime')
    if not isinstance(runtime, dict) or set(runtime) != RUNTIME_PATHS:
        raise ValueError('missing or unexpected Linux runtime inputs')
    pending = RUNTIME_PATHS.copy()
    for entry in manifest['filesystemInventory']:
        path = entry['path']
        if not path.startswith('/ack/'):
            raise ValueError(f'unexpected package path: {path}')
        rel = path.removeprefix('/ack/')
        if rel not in digests or digests[rel] != entry['nativeSha256']:
            raise ValueError(f'package input disagrees with Linux staging: {rel}')
        if rel not in RUNTIME_PATHS:
            continue
        raw, shared = entry['nativeSha256'], entry['sha256']
        # Only the packager's Linux build must canonicalize to the shared
        # bytes. Other hosts can lack the original libraries altogether.
        item = runtime[rel]
        expected_item = dict(nativeSha256=raw, sharedSha256=shared,
                             nativeCanonicalSha256=shared, nativeMatchesShared=True)
        if (rel not in pending
                or current['runtime'].get(rel, {}).get('sharedSha256') != shared
                or not same_json(item, expected_item)):
            raise ValueError(f'inconsistent Linux runtime input: {rel}')
        pending.remove(rel)
    if pending:
        raise ValueError(f'missing package runtime inputs: {sorted(pending)}')


def verify_reference(root, reference, current, *, ci_manifest=None):
    """Reconstruct every original Linux comparison before importing any image."""
    # Earlier schema-1 C reports predate the language field.
    language = current.get('language', 'c')
    ego = current.get('nativeEgo', False)
    if not isinstance(ego, bool) or reference.get('nativeEgo', False) is not ego:
        raise ValueError('different native optimizer coverage')
    if (language not in FIXTURES or reference.get('language', 'c') != language
            or not same_json(reference['schemaVersion'], 1) or reference['status'] != 'passed'
            or reference['errors'] != [] or reference['unsupported'] != {}
            or host_id(reference['host'], reference['arch']) != 'linux-x86_64'
            or reference['manifestSha256'] != current['manifestSha256']
            or reference['sourceSha256'] != current['sourceSha256']
            or reference['sourceSha256'] != sha(fixture(language).read_bytes())
            or reference['source']['tree'] != current['source']['tree']
            or reference['source']['native']['sourceTree'] != current['source']['tree']
            or not same_json(reference['source']['wasm'], current['source']['wasm'])):
        raise ValueError('expected a passing Linux x86-64 reference for the same compiler and fixture')
    browsers = reference['browsers']
    if not set(browsers) <= set(BROWSERS) or not all(browsers.values()):
        raise ValueError('invalid Linux reference browsers')
    # A developer may replay just Node or a released SDK from an equivalent
    # tree. The native CI jobs need the packager's own complete Linux run.
    if ci_manifest is not None:
        native = reference['source']['native']
        tools = reference.get('tools', {})
        if set(browsers) != set(BROWSERS) or not all(
                isinstance(v, str) and v.strip() for v in browsers.values()):
            raise ValueError('CI reference requires Chromium, Firefox and WebKit')
        files = native.get('toolchainFiles', [])
        package = ci_manifest['native']
        if (not isinstance(files, list) or not same_json(len(files), package['toolchainFileCount'])
                or inventory_hash(files) != package['toolchainSha256']):
            raise ValueError('missing or changed Linux staging inventory')
        digests = {entry['path']: entry['sha256'] for entry in files}
        if (not same_json(reference['source']['wasm'], ci_manifest['source'])
                or native.get('revision') != ci_manifest['source']['revision']
                or native.get('toolchainSha256') != package['toolchainSha256']
                or tools.get('bin/ack') != package['ackSha256']
                or set(tools) != set(native_tools(language, ego, True))
                or any(digests.get(path) != digest for path, digest in tools.items())):
            raise ValueError('CI reference does not identify the packaged Linux compiler')
        verify_linux_runtime(reference, current, ci_manifest, digests)
    pending = {(target, level) for target in TARGETS for level in levels(ego)}
    for cell in reference['cells']:
        target, level = cell['target'], cell['optimize']
        if type(level) is not int or (target, level) not in pending:
            raise ValueError('unexpected or duplicate Linux reference cell')
        pending.remove((target, level))
        location = root / f'{target}-O{level}'
        hosts = ['native', 'node', *browsers] if level < 2 else ['native']
        builds = [f'{host}-{rep}' for host in hosts for rep in (1, 2)]
        dirs = [location / build for build in builds]
        names = ['mul.' + s for s in stages(target, level)]
        names.append('program.out' if target == 'em44' else 'program.com')
        executions = {build: expected(language, target) for build in builds}
        if (cell['files'] != names or cell.get('untested', []) != []
                or cell.get('wasmFailures', {}) != {} or 'nativeFailure' in cell
                or not same_json(cell['executions'], executions)):
            raise ValueError(f'{location}: incomplete files or execution results')
        for directory in dirs:
            if sha((directory / FIXTURES[language]).read_bytes()) != current['sourceSha256']:
                raise ValueError(f'{directory}: changed Linux fixture')
        rebuilt = dict(comparisons=[], firstDifference={})
        errors = compare_row(rebuilt, dirs, names)
        if errors:
            raise ValueError('Linux reference changed: ' + errors[0])
        if any(not same_json(cell[key], value) for key, value in rebuilt.items()):
            raise ValueError(f'{location}: Linux comparisons disagree with retained files')
    if pending:
        raise ValueError(f'incomplete Linux reference, missing {sorted(pending)}')


def compare_row(row, directories, names, failed_hosts=()):
    errors = []
    baseline = directories[0]
    for directory in directories[1:]:
        failure = directory / 'wasm-failures.json'
        # A browser that never launched cannot establish an EM difference.
        # Preserve comparisons for any repeats it finished before stopping.
        if (directory.name.rpartition('-')[0] in failed_hosts and not failure.exists()
                and not any((directory / name).is_file() for name in names)):
            row.setdefault('untested', []).append(directory.name)
            continue
        if failure.is_file():
            failures = read(failure)
            row.setdefault('wasmFailures', {})[directory.name] = failures
            # A diagnostic or a different stage trace can leave matching bytes.
            for item in failures:
                errors.append(f"{directory.parent.name}/{directory.name}: {item['file']}: {item['message']}")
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
    language = args.language
    plans = {host: [] for host in ['node', *args.browser]}
    images, cases = [], []
    if args.reference:
        receipt = args.reference / 'summary.json'
        reference = read(receipt)
        report['linuxReferenceSha256'] = sha(receipt.read_bytes())
        verify_reference(args.reference, reference, report,
                         ci_manifest=read(package / 'manifest.json') if args.require_ci_reference else None)
    environment = os.environ | {'ACKDIR': sdk.as_posix()}
    ack = sdk / ('bin/ack.exe' if os.name == 'nt' else 'bin/ack')
    for target in TARGETS:
        if os.name == 'nt' and target == 'cpm':
            report['unsupported'][target] = 'Stock Windows omits the CP/M backend (build.py)'
            continue
        for level in levels(args.native_ego):
            stops = stages(target, level)
            output = 'program.out' if target == 'em44' else 'program.com'
            names = ['mul.' + s for s in stops] + [output]
            row = dict(target=target, optimize=level, files=names, comparisons=[],
                       firstDifference={}, executions={})
            report['cells'].append(row)
            dirs = []
            # The packaged compiler supports levels 0 and 1 only. Its runners
            # can still execute native EGO output from every compiler host.
            hosts = ['native', *plans] if level < 2 else ['native']
            for host in hosts:
                for rep in (1, 2):
                    directory = out / f'{target}-O{level}' / f'{host}-{rep}'
                    directory.mkdir(parents=True)
                    dirs.append(directory)
                    shutil.copyfile(fixture(language), directory / FIXTURES[language])
                    if host == 'native':
                        cmd = [ack, '-m' + target, '-O' + str(level), '-t', FIXTURES[language], '-o', output]
                        run_native(cmd, directory, environment, row)
                    else:
                        plans[host].append(dict(language=language, fixture=FIXTURES[language],
                                                target=target, optimize=level, directory=str(directory),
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

    failed_hosts = set()
    for host, plan in plans.items():
        try:
            if host == 'node':
                node('host-repro-build', plan)
            else:
                from host_repro_browser import build
                report['browsers'][host] = build(package, host, plan, args.executables.get(host))
        except Exception as exc:
            failed_hosts.add(host)
            report['errors'].append(f'{host}: {exc}')
    for row, dirs, names in cases:
        report['errors'].extend(compare_row(row, dirs, names, failed_hosts))
    # Even a broken executable should leave an intact first-divergence receipt.
    write(out / 'summary.json', report)
    # A missing image already failed compare_row. Still execute the others.
    images = [image for image in images if Path(image['path']).is_file()]
    results = json.loads(node('host-repro-run', images), object_pairs_hook=unique_fields)
    if len(results) != len(images):
        raise ValueError('missing execution result')
    for image, result in zip(images, results):
        directory = Path(image['path']).parent
        row = next(r for r, dirs, _ in cases if directory in dirs)
        row['executions'][directory.name] = result
        if not same_json(result, expected(language, row['target'])):
            report['errors'].append(f'{directory}: unexpected execution {result}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--language', choices=FIXTURES, default='c')
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--native-ego', action='store_true',
                        help='also compare native -O2 through -O4, including both EGO intermediates')
    parser.add_argument('--reference', type=Path, help='also compare the saved Linux native files')
    parser.add_argument('--require-ci-reference', action='store_true',
                        help='require the full three-browser reference from the Linux package build')
    parser.add_argument('--browser', action='append', default=[], choices=BROWSERS)
    parser.add_argument('--expect-host', help='require the requested OS and architecture, e.g. darwin-arm64')
    parser.add_argument('--executable', action='append', default=[], metavar='ENGINE=PATH',
                        help='override the Playwright executable for one of the selected engines')
    args = parser.parse_args()
    if args.require_ci_reference and not args.reference:
        parser.error('--require-ci-reference needs --reference')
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
                  language=args.language, nativeEgo=args.native_ego, sourceSha256=sha(fixture(args.language).read_bytes()),
                  tools={}, runtime={}, cells=[], browsers={},
                  unsupported={}, errors=[])
    try:
        actual = host_id(report['host'], report['arch'])
        if args.expect_host and args.expect_host != actual:
            raise ValueError(f'expected {args.expect_host}, running on {actual}')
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
    print(f"{args.language}: {len(report['cells'])} cells passed, two builds per supported host, exact bytes, output and status")


if __name__ == '__main__':
    main()
