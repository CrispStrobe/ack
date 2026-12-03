#!/usr/bin/env python3
"""Build the declared MINIX68K runner and run its source-bound C pilot on Linux.

CI uses the freshly built .obj/staging compiler. A supplied authenticated
compiler receipt may instead select an earlier package; that package keeps
its original source identity. The optional native runner is always built
from this clean checkout through plat/minix68k/emu/build.py.
"""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
from importlib.metadata import PackageNotFoundError, version
import io
import json
import os
from pathlib import Path
import platform
import shutil
import signal
import subprocess
import sys
import tarfile
import time

from brickwright_provenance import BUILD_PRODUCTS, source_metadata, staged_inventory

ROOT = Path(__file__).resolve().parents[1]

# The build package bootstrap avoids importing the unrelated top-level
# build.py. Only the declared optional runner target is loaded. It still
# resolves and builds the unchanged Musashi generator/support dependencies.
GENERATE_RUNNER_GRAPH = r'''
import runpy
import sys
import types
from pathlib import Path
root = Path.cwd()
output = Path(sys.argv[1])
package = types.ModuleType("build")
package.__path__ = [str(root / "build")]
sys.modules["build"] = package
values = {
    "AB_SANDBOX": "no", "OSX": "no", "HOSTCC": "cc",
    "HOSTCFLAGS": "-O1 -g -fno-strict-aliasing -Werror=implicit-function-declaration",
    "HOSTAR": "ar", "HOSTLDFLAGS": "-g", "SHELL": "/bin/sh",
    "PYTHON": sys.executable, "CP": "cp",
}
sys.argv = ["build/ab.py", "-o", str(output)]
for key, value in values.items():
    sys.argv += ["-D", key + "=" + value]
sys.argv += ["plat/minix68k/emu/build.py"]
runpy.run_path(str(root / "build/ab.py"), run_name="__main__")
'''


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def identity(path):
    raw = Path(path).read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + '\n')


def record(path, output):
    return {'path': Path(path).relative_to(output).as_posix(), **identity(path)}


def command(argv, cwd, timeout, directory, name):
    """Stop the command's process group before hashing retained output."""
    stdout = directory / (name + '.stdout')
    stderr = directory / (name + '.stderr')
    result = {'command': [str(item) for item in argv], 'workingDirectory': str(cwd),
              'timeoutSeconds': timeout, 'startedAtUtc': datetime.now(timezone.utc).isoformat(),
              'timedOut': False, 'exitCode': None, 'spawnError': None,
              'cleanupGraceSeconds': 5}
    started = time.monotonic()
    with stdout.open('xb') as out, stderr.open('xb') as err:
        try:
            process = subprocess.Popen(argv, cwd=cwd, stdout=out, stderr=err,
                                       start_new_session=True)
        except OSError as error:
            result['spawnError'] = str(error)
        else:
            try:
                try:
                    result['exitCode'] = process.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    result['timedOut'] = True
            finally:
                # The pilot has individually bounded commands in their own
                # sessions. Give its signal handler time to kill its active
                # child group before stopping the outer group forcibly.
                if process.poll() is None:
                    try:
                        os.killpg(process.pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        pass
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                result['exitCode'] = process.wait()
    result['seconds'] = time.monotonic() - started
    result['completedAtUtc'] = datetime.now(timezone.utc).isoformat()
    result['stdout'] = {'path': stdout.name, **identity(stdout)}
    result['stderr'] = {'path': stderr.name, **identity(stderr)}
    result['status'] = ('passed' if not result['timedOut'] and result['spawnError'] is None
                        and result['exitCode'] == 0 else 'failed')
    write_json(directory / (name + '.json'), result)
    return result


def current_source():
    return source_metadata(ROOT, excluded_paths=BUILD_PRODUCTS)


def check_source(before, phase, output):
    after = current_source()
    write_json(output / ('source-' + phase + '.json'), after)
    require(after['dirty'] is False, 'source became dirty during ' + phase)
    require((before['revision'], before['sha256']) == (after['revision'], after['sha256']),
            'source changed during ' + phase + '; repeat from a clean saved checkpoint')
    return {'phase': phase, 'status': 'passed', 'revision': after['revision'],
            'sha256': after['sha256'], 'fileCount': len(after['files'])}


def host_tools(output):
    observations = {'python': {'path': sys.executable, 'version': sys.version,
                              'binary': identity(Path(sys.executable).resolve())},
                    'platform': platform.platform(), 'packages': {}, 'tools': {}}
    for package in ('libconf', 'ninja'):
        try:
            observations['packages'][package] = version(package)
        except PackageNotFoundError:
            observations['packages'][package] = None
    for name in ('cc', 'ar', 'ninja', 'make'):
        executable = shutil.which(name)
        require(executable is not None, 'missing host build tool: ' + name)
        observed = command([executable, '--version'], ROOT, 10, output, 'version-' + name)
        require(observed['status'] == 'passed', 'cannot identify host build tool: ' + name)
        observations['tools'][name] = {'path': executable,
            'binary': identity(Path(executable).resolve()), 'versionCommand': observed}
    return observations


def generated_files(build):
    result = []
    for path in sorted(build.rglob('*')):
        if path.is_file() and (path.suffix in ('.ninja', '.c', '.h')
                               or path.name in ('m68kmake', 'compile_commands.json')):
            result.append({'path': path.relative_to(build).as_posix(), **identity(path)})
    require(any(row['path'] == 'build.ninja' for row in result), 'runner build graph is missing')
    require(any(row['path'].endswith('/m68kops.c') for row in result),
            'declared runner rule did not retain the generated CPU engine')
    return result


def retain_compiler_staging(staging, toolchain, output):
    """Retain verified file bytes and modes in a separately identified archive."""
    require(staged_inventory(staging) == toolchain, 'compiler staging differs before retention')
    destination = output / 'compiler-staging.tar.gz'
    rows = sorted(toolchain['files'], key=lambda row: row['path'])
    with destination.open('xb') as raw:
        with gzip.GzipFile(filename='', fileobj=raw, mode='wb', mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode='w', format=tarfile.PAX_FORMAT) as archive:
                for row in rows:
                    relative = Path(row['path'])
                    require(not relative.is_absolute() and '..' not in relative.parts
                            and row.get('type') == 'file', 'compiler retention accepts only regular relative files')
                    path = staging / relative
                    require(not path.is_symlink() and path.is_file(), 'compiler staging member changed type')
                    data = path.read_bytes()
                    require(len(data) == row['bytes']
                            and hashlib.sha256(data).hexdigest() == row['sha256'],
                            'compiler staging bytes changed while retaining ' + row['path'])
                    member = tarfile.TarInfo(row['path'])
                    member.size = len(data)
                    member.mode = row['mode']
                    member.uid = member.gid = member.mtime = 0
                    member.uname = member.gname = ''
                    archive.addfile(member, io.BytesIO(data))
    require(staged_inventory(staging) == toolchain, 'compiler staging changed during retention')
    return {**record(destination, output), 'files': len(rows),
            'toolchainSha256': toolchain['sha256'],
            'identityScope': 'New retained staging archive; not the original package or Actions ZIP.',
            'metadata': 'Exact relative file names, bytes and permission modes; archive ownership and times normalized.'}


def terminate_requested(signum, frame):
    raise RuntimeError('qualification interrupted by signal ' + str(signum))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--compiler-receipt', type=Path)
    parser.add_argument('--jobs', type=int, default=2)
    args = parser.parse_args()
    if not sys.platform.startswith('linux'):
        parser.error('this build gate requires Linux process-state/cleanup qualification')
    if not 1 <= args.jobs <= 8:
        parser.error('--jobs must be between 1 and 8')
    args.staging, args.output = args.staging.resolve(), args.output.resolve()
    if args.compiler_receipt:
        args.compiler_receipt = args.compiler_receipt.resolve()
    elif args.staging != ROOT / '.obj/staging':
        parser.error('fresh native build mode requires --staging .obj/staging; use a receipt for another compiler')
    if args.output.exists():
        parser.error('a fresh output directory is required; existing evidence is not overwritten')
    if args.output == args.staging or args.staging in args.output.parents:
        parser.error('output must be outside native staging')
    if (args.output == ROOT or (ROOT in args.output.parents
            and ROOT / '.obj' not in args.output.parents)):
        parser.error('output inside this checkout must be under the ignored .obj directory')
    args.output.mkdir(parents=True)
    logs = args.output / 'commands'
    logs.mkdir()
    summary = {'schemaVersion': 1, 'status': 'failed',
               'scope': 'Declared native MINIX68K runner build and four-cell C pilot',
               'startedAtUtc': datetime.now(timezone.utc).isoformat(),
               'commands': [], 'sourceChecks': [], 'errors': [],
               'limits': ['No complete 28-cell MINIX matrix, browser-side execution or hardware qualification.',
                          'Compiler and runner source identities are recorded separately.',
                          'The optional runner reuses Musashi and the existing separate SoftFloat 2b notice.']}
    checkpoint = lambda: write_json(args.output / 'summary.json', summary)
    checkpoint()
    signal.signal(signal.SIGTERM, terminate_requested)
    try:
        source = current_source()
        write_json(args.output / 'source-before.json', source)
        summary['source'] = {key: source[key] for key in ('repository', 'revision', 'dirty', 'sha256')}
        summary['source']['fileCount'] = len(source['files'])
        require(source['dirty'] is False, 'save a clean source checkpoint before running this qualification gate')
        tools = host_tools(logs)
        summary['hostTools'] = tools
        checkpoint()
        cleanup_check = command([sys.executable, str(ROOT / 'tests/minix68k/process-cleanup.py'),
                                 '--output', str(args.output / 'process-cleanup')],
                                ROOT, 5, logs, 'process-cleanup')
        summary['commands'].append(cleanup_check)
        checkpoint()
        require(cleanup_check['status'] == 'passed', 'nested process cleanup regression failed')
        cleanup_report = args.output / 'process-cleanup/summary.json'
        require(json.loads(cleanup_report.read_bytes()).get('status') == 'passed',
                'process cleanup regression did not retain a passing report')
        summary['processCleanup'] = record(cleanup_report, args.output)
        checkpoint()

        if args.compiler_receipt:
            require(args.compiler_receipt.is_file(), 'provided compiler receipt does not exist')
            compiler_receipt = args.output / 'compiler-build.json'
            original_receipt = args.compiler_receipt.read_bytes()
            compiler_receipt.write_bytes(original_receipt)
            supplied = json.loads(original_receipt)
            require(supplied.get('schemaVersion') == 1, 'unsupported compiler receipt schema')
            compiler_source = supplied.get('source') or {
                'revision': supplied.get('revision'), 'dirty': supplied.get('dirty'),
                'sha256': supplied.get('sourceTreeSha256')}
            summary['compiler'] = {'mode': 'provided-source-bound-receipt', 'source': compiler_source,
                                   'receipt': record(compiler_receipt, args.output)}
            toolchain = supplied.get('toolchain')
        else:
            observed = command(['make', 'AB_SANDBOX=no', 'NINJA=ninja -j' + str(args.jobs), '+compiler'],
                               ROOT, 1800, logs, 'build-compiler')
            summary['commands'].append(observed)
            checkpoint()
            require(observed['status'] == 'passed', 'native compiler build failed; see retained command output')
            summary['sourceChecks'].append(check_source(source, 'after-compiler', args.output))
            ack = args.staging / 'bin/ack'
            require(ack.is_file() and os.access(ack, os.X_OK), 'compiler build did not provide an executable native driver')
            compiler_receipt = args.output / 'compiler-build.json'
            receipt = {'schemaVersion': 1, 'source': source, 'command': observed,
                       'ackSha256': identity(ack)['sha256'], 'toolchain': staged_inventory(args.staging),
                       'provenanceKind': 'source-invariant-native-make-build'}
            write_json(compiler_receipt, receipt)
            toolchain = receipt['toolchain']
            summary['compiler'] = {'mode': 'source-invariant-native-make-build',
                                   'source': summary['source'],
                                   'receipt': record(compiler_receipt, args.output)}
        checkpoint()
        require(isinstance(toolchain, dict) and isinstance(toolchain.get('files'), list),
                'compiler receipt must include its actual staging inventory')
        summary['compilerStagingArchive'] = retain_compiler_staging(args.staging, toolchain, args.output)
        summary['sourceChecks'].append(check_source(source, 'after-staging-retention', args.output))
        checkpoint()

        build = args.output / 'runner-build'
        build.mkdir()
        generator = command([sys.executable, '-c', GENERATE_RUNNER_GRAPH, str(build)],
                            ROOT, 120, logs, 'generate-runner-graph')
        summary['commands'].append(generator)
        checkpoint()
        require(generator['status'] == 'passed', 'declared runner build-graph generation failed')
        compiled = command(['ninja', '-j' + str(args.jobs), '-f', str(build / 'build.ninja'),
                            'plat/minix68k/emu/+emu'], ROOT, 120, logs, 'build-runner')
        summary['commands'].append(compiled)
        checkpoint()
        require(compiled['status'] == 'passed', 'declared runner build failed')
        runner = build / 'plat/minix68k/emu/+emu/emu'
        require(runner.is_file() and os.access(runner, os.X_OK), 'declared build did not produce the native runner')
        summary['sourceChecks'].append(check_source(source, 'after-runner', args.output))
        receipt = {'schemaVersion': 1, 'source': source, 'artifact': identity(runner),
                   'commands': [generator, compiled], 'hostTools': tools,
                   'generatedBuildFiles': generated_files(build),
                   'buildRule': 'plat/minix68k/emu/build.py',
                   'target': 'plat/minix68k/emu/+emu'}
        runner_receipt = args.output / 'runner-build.json'
        write_json(runner_receipt, receipt)
        summary['runner'] = {'artifact': record(runner, args.output),
                             'buildReceipt': record(runner_receipt, args.output)}
        checkpoint()

        observed = command([sys.executable, str(ROOT / 'scripts/test-minix68k-pilot.py'),
                            '--staging', str(args.staging), '--compiler-receipt', str(compiler_receipt),
                            '--runner', str(runner), '--runner-build-receipt', str(runner_receipt),
                            '--output', str(args.output / 'pilot')], ROOT, 120, logs, 'pilot')
        summary['commands'].append(observed)
        checkpoint()
        require(observed['status'] == 'passed', 'MINIX68K C pilot failed; see retained pilot observations')
        report_path = args.output / 'pilot/qualification.json'
        pilot = json.loads(report_path.read_bytes())
        require(pilot.get('status') == 'passed' and pilot.get('summary', {}).get('nativeCells') == 4,
                'pilot did not retain the required four-case passing report')
        summary['pilot'] = {'report': record(report_path, args.output), 'summary': pilot['summary'],
                            'compilerSource': pilot['compiler']['source'],
                            'runnerSource': pilot['runner']['buildSource']}
        summary['sourceChecks'].append(check_source(source, 'after-pilot', args.output))
        require(identity(runner) == receipt['artifact'], 'runner changed after its qualified build')
        require(record(runner_receipt, args.output) == summary['runner']['buildReceipt'],
                'runner build receipt changed during qualification')
        require(record(compiler_receipt, args.output) == summary['compiler']['receipt'],
                'compiler build receipt changed during qualification')
        summary['status'] = 'passed'
    except Exception as error:
        summary['errors'].append(str(error))
    summary['completedAtUtc'] = datetime.now(timezone.utc).isoformat()
    checkpoint()
    print(json.dumps({key: summary.get(key) for key in ('status', 'source', 'pilot', 'errors')}, indent=2))
    return 0 if summary['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
