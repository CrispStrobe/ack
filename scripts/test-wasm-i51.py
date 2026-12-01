#!/usr/bin/env python3
"""Qualify the legacy i51 API against the canonical package, without rebuilding it.

All six original targets and four original languages must produce native-identical
images at O0/O1 using the canonical, capacity-qualified fixture profiles. Separate
positive header/defines cases and failure/lifecycle controls run on each host.
Matching compiler rejections never count as a successful comparison.
"""
import argparse
import asyncio
import base64
from functools import partial
from http.server import ThreadingHTTPServer
import importlib.util
from importlib.metadata import version
import json
import math
import os
from pathlib import Path
import platform
import re
import select
import shutil
import socket
import sys
import threading
import time
from urllib.parse import urlsplit

from brickwright_provenance import sha256, source_metadata, staged_inventory

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('ack_wasm_matrix', ROOT / 'scripts/test-wasm-targets.py')
MATRIX = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MATRIX)
BASE = MATRIX.BASE
TARGETS = ('stc12', 'stc15', 'stc15w', 'stc89', 'mcs51', 'z80bench')
LANGUAGES = ('c', 'pascal', 'modula2', 'basic')
HARNESS = ('scripts/test-wasm-i51.py', 'scripts/test-wasm-targets.py', 'scripts/test-wasm.py',
           'tests/wasm/i51-hash.mjs', 'tests/wasm/i51-browser.mjs', 'tests/wasm/i51-contract.mjs',
           'tests/wasm/i51-defines.c', 'mach/i51/examples/blink.c')
REQUIRED_CONTROLS = {
    'advertised-compatibility-targets', 'wrong-native-oracle', 'invalid-source',
    'legacy-default-options', 'boolean-optimization', 'source-byte-snapshot', 'define-snapshot',
    'recovery-after-source-error', 'defines-array', 'defines-foreign-prototype',
    'define-name-invalid', 'define-name-option', 'define-name-too-long', 'define-object',
    'define-array', 'define-function', 'define-symbol', 'define-bigint', 'define-nan',
    'define-infinity', 'define-newline', 'define-tab', 'define-del', 'define-non-ascii',
    'define-value-too-long', 'define-count-limit', 'define-total-limit',
    'recovery-after-invalid-defines', 'already-aborted', 'active-cancellation',
    'recovery-after-cancellation', 'busy-client', 'recovery-after-busy', 'deadline',
    'recovery-after-timeout', 'dispose-active-worker', 'disposed-client',
    'independent-client-after-dispose',
    'one-shot-source-snapshot', 'one-shot-define-snapshot', 'one-shot-malformed-defines',
    'one-shot-accessor-define', 'one-shot-already-aborted', 'one-shot-manifest-cancellation',
    'one-shot-manifest-deadline', 'one-shot-recovery',
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


class ManifestHoldHandler(BASE.HarnessHandler):
    """Hold an actual HTTP manifest response until release or peer disconnect.

    Normal package requests still use the existing bounded local-file server.
    The control route lets both hosts prove that initialization cancellation
    aborts the real fetch before any compiler stage can be dispatched.
    """
    def do_GET(self):
        match = re.fullmatch(r'/held-manifest/([a-z0-9-]{1,80})/(manifest\.json|state|release)',
                             urlsplit(self.path).path)
        if not match:
            return super().do_GET()
        token, operation = match.groups()
        with self.server.hold_lock:
            hold = self.server.holds.setdefault(token, {'event': threading.Event(),
                'requests': 0, 'closed': 0, 'released': False, 'expired': False})
            if operation == 'release':
                hold['released'] = True
                hold['event'].set()
            if operation != 'manifest.json':
                payload = json.dumps({key: value for key, value in hold.items() if key != 'event'}).encode()
            else:
                hold['requests'] += 1
        if operation == 'manifest.json':
            deadline = time.monotonic() + 10
            while not hold['event'].wait(0.01):
                try:
                    ready, _, _ = select.select([self.connection], [], [], 0)
                    if ready and not self.connection.recv(1, socket.MSG_PEEK):
                        with self.server.hold_lock:
                            hold['closed'] += 1
                        self.close_connection = True
                        return
                except (ConnectionError, OSError):
                    with self.server.hold_lock:
                        hold['closed'] += 1
                    self.close_connection = True
                    return
                if time.monotonic() >= deadline:
                    with self.server.hold_lock:
                        hold['expired'] = True
                    self.close_connection = True
                    return
            payload = (self.package / 'manifest.json').read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        try:
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError):
            pass


def start_harness(args, input_file):
    server = ThreadingHTTPServer(('127.0.0.1', 0),
        partial(ManifestHoldHandler, package=args.package, case_file=input_file))
    server.daemon_threads = True
    server.holds, server.hold_lock = {}, threading.Lock()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread, 'http://127.0.0.1:' + str(server.server_port)


def stop_harness(server, thread):
    with server.hold_lock:
        for hold in server.holds.values():
            hold['event'].set()
    server.shutdown()
    server.server_close()
    thread.join(timeout=5)


def make_cells(capabilities):
    fixtures = MATRIX.fixtures()
    cells = []

    def add(target, language, optimize, name, kind, source, filename, defines=None, **extra):
        extension = capabilities['targetDetails'][target]['extension']
        request = {'platform': target, 'language': language, 'source': source,
                   'filename': filename, 'optimize': optimize}
        if defines is not None:
            request['defines'] = defines
        cells.append({'id': '/'.join((target, language, name, 'O' + str(optimize))), 'kind': kind,
                      'request': request, 'filename': Path(filename).stem + extension, **extra})

    for target in TARGETS:
        require(target in capabilities['targets'], 'original target omitted: ' + target)
        detail = capabilities['targetDetails'][target]
        require(detail['optimization'] == [0, 1], 'both optimization levels are required: ' + target)
        for language in LANGUAGES:
            require(language in detail['languages'], target + ': original language omitted: ' + language)
            profile = detail.get('languageProfiles', {}).get(language, 'console')
            selected = [fixture for fixture in fixtures if fixture['language'] == language and fixture['profile'] == profile]
            require(len(selected) == 2, 'missing two canonical profile fixtures: ' + target + '/' + language)
            for fixture in selected:
                require(len(fixture['files']) == len(fixture['entrypoints']) == 1,
                        'single-source adapter cannot represent this canonical fixture')
                filename = fixture['entrypoints'][0]
                for optimize in (0, 1):
                    add(target, language, optimize, fixture['id'], 'matrix', fixture['files'][filename],
                        filename, profile=profile)
    require(len(cells) == 96, 'the original six-target/four-language matrix must contain 96 cells')
    blink = (ROOT / 'mach/i51/examples/blink.c').read_text()
    for target in TARGETS[:-1]:
        for optimize in (0, 1):
            add(target, 'c', optimize, 'header-blink', 'blink', blink, 'blink.c', {'DELAY': 1, 'BLINKS': 2})
    defines_source = (ROOT / 'tests/wasm/i51-defines.c').read_text()
    for target in ('mcs51', 'z80bench'):
        for optimize in (0, 1):
            for value in (37, 38):
                defines = {'VALUE': value if value == 37 else str(value), 'ZERO': 0, 'ENABLED': True,
                           'NOVAL': None, 'UNDEFINED': None, 'OFF': False, 'EMPTY': '',
                           'LABEL': '"ACK"', 'EXPRESSION': '(3 + 4)'}
                add(target, 'c', optimize, 'defines-' + str(value), 'defines', defines_source, 'define.c',
                    defines, undefinedDefine=True, nullPrototypeDefines=optimize == 1)
    require(len(cells) == 114 and len({cell['id'] for cell in cells}) == 114, 'unexpected compatibility fixture count')
    return cells


def define_arguments(defines):
    result = []
    for name, value in defines.items():
        if value is None or value is True:
            result.append('-D' + name)
        else:
            literal = 'false' if value is False else str(value)
            result.append('-D' + name + '=' + literal)
    return result


def native_compile(args, cell, negative=False):
    request = cell['request']
    directory = args.output / 'native' / cell['id']
    directory.mkdir(parents=True, exist_ok=True)
    (directory / request['filename']).write_text(request['source'])
    artifact = directory / cell['filename']
    command = [str(args.staging / 'bin/ack'), '-m' + request['platform'], '-O' + str(request['optimize']),
               *define_arguments(request.get('defines', {})), request['filename'], '-o', artifact.name]
    compiled = BASE.command(command, directory, args.timeout, dict(os.environ, ACKDIR=str(args.staging)))
    BASE.write_json(directory / 'compile.json', compiled)
    row = {'id': cell['id'], 'kind': cell['kind'], 'status': 'failed', 'compile': compiled,
           'source': {'path': str((directory / request['filename']).relative_to(args.output)),
                      'sha256': sha256(directory / request['filename'])}}
    if negative:
        require(not compiled['timedOut'] and compiled['exitCode'] not in (0, None) and not artifact.exists(),
                'invalid native source was not rejected cleanly: ' + json.dumps(compiled))
        require('line 1:' in compiled['stderr'], 'invalid native source lacks its located diagnostic')
        row['status'] = 'passed'
    else:
        require(not compiled['timedOut'] and compiled['exitCode'] == 0 and artifact.is_file(),
                'required native positive failed: ' + cell['id'] + ': ' + json.dumps(compiled))
        data = artifact.read_bytes()
        limit = args.capabilities['targetDetails'][request['platform']]['maxArtifactBytes']
        require(0 < len(data) <= limit, 'invalid native artifact length: ' + cell['id'])
        cell['artifactBase64'] = base64.b64encode(data).decode('ascii')
        row.update(status='passed', artifact={'path': str(artifact.relative_to(args.output)),
                   'bytes': len(data), 'sha256': sha256(artifact)})
    print('native ' + cell['id'] + ': ' + row['status'], flush=True)
    return row


async def browser_suite(args, input_file, expected_cells):
    from playwright.async_api import async_playwright
    server, thread, origin = start_harness(args, input_file)
    observation = {'requests': [], 'externalRequests': [], 'pageErrors': [], 'console': [], 'workers': []}
    raw_path = args.output / (args.browser + '-raw.json')
    try:
        async with async_playwright() as playwright:
            options = {'headless': True}
            if args.executable:
                options['executable_path'] = str(args.executable)
            browser = await getattr(playwright, args.browser).launch(**options)
            try:
                context = await browser.new_context()
                page = await context.new_page()
                page.on('console', lambda message: observation['console'].append({'type': message.type, 'text': message.text}))
                page.on('pageerror', lambda error: observation['pageErrors'].append(str(error)))
                page.on('worker', lambda worker: observation['workers'].append(worker.url))

                async def local_only(route):
                    url = route.request.url
                    if not url.startswith(origin + '/'):
                        observation['externalRequests'].append(url)
                        await route.abort()
                    else:
                        observation['requests'].append({'url': url[len(origin):], 'method': route.request.method})
                        await route.continue_()

                async def checkpoint(_source, progress):
                    BASE.write_json(raw_path, progress)

                await page.expose_binding('saveI51Progress', checkpoint)
                await context.route('**/*', local_only)
                await page.goto(origin + '/')
                result = await asyncio.wait_for(page.evaluate('''async () => {
                    const {runI51Browser} = await import('/tests/i51-browser.mjs');
                    return runI51Browser();
                }'''), timeout=max(120, args.timeout * (expected_cells + 20) + 60))
                result['engine'] = {'name': args.browser, 'version': browser.version,
                                    'playwrightVersion': version('playwright')}
                result['observation'] = observation
                BASE.write_json(raw_path, result)
                require(not observation['externalRequests'], 'browser attempted external requests')
                require(not observation['pageErrors'], 'browser recorded page errors')
                # The 1 ms deadline and immediate cancellation of the BUSY
                # control can terminate a real Worker before Playwright emits
                # its worker event. Every other job completes or reaches a
                # reported stage, so those observations remain mandatory.
                result['workerObservation'] = {'observed': len(observation['workers']),
                    'minimum': result['expectedWorkers'] - 2, 'maximum': result['expectedWorkers'],
                    'earlyTerminationCases': ['deadline', 'busy-client']}
                require(result['expectedWorkers'] - 2 <= len(observation['workers']) <= result['expectedWorkers'] and
                        all(url == origin + '/package/worker.mjs' for url in observation['workers']),
                        'browser did not observe the required canonical compiler workers: observed ' +
                        str(len(observation['workers'])) + ', expected ' + str(result['expectedWorkers']))
                require(result['mainThreadTimerTicks'] > 0, 'browser responsiveness was not observed')
                result['browserFlows'] = []
                await page.goto(origin + '/package/i51.html')
                await page.wait_for_function("typeof window.ackCompile === 'function'", timeout=args.timeout * 1000)
                for entry in ('runI51Demo', 'runI51LegacyWorker'):
                    flow = await asyncio.wait_for(page.evaluate('''async entry => {
                        const module = await import('/tests/i51-browser.mjs');
                        try { return await module[entry](); }
                        catch (error) { return {id: entry === 'runI51Demo' ? 'demo-compile' : 'legacy-worker-compile',
                            status: 'failed', error: {name: error.name, message: error.message, code: error.code}}; }
                    }''', entry), timeout=args.timeout + 10)
                    result['browserFlows'].append(flow)
                if any(flow['status'] != 'passed' for flow in result['browserFlows']):
                    result['status'] = 'failed'
                BASE.write_json(raw_path, result)
                require(not observation['externalRequests'], 'browser flow attempted external requests')
                require(not observation['pageErrors'], 'browser flow recorded page errors')
                require(origin + '/package/i51-worker.mjs' in observation['workers'],
                        'packaged legacy worker was not observed')
                await context.close()
                return result
            finally:
                await browser.close()
    finally:
        stop_harness(server, thread)
        BASE.write_json(args.output / (args.browser + '-observation.json'), observation)


def validate_engine(name, raw, cells, args):
    require(raw.get('status') in ('passed', 'failed'), name + ': incomplete receipt')
    expected = {cell['id']: cell for cell in cells}
    rows = raw.get('cells', [])
    require(len(rows) == len(expected) and {row['id'] for row in rows} == set(expected),
            name + ': required positive cells were omitted or duplicated')
    controls = raw.get('controls', [])
    require(len({row['id'] for row in controls}) == len(controls) and
            {row['id'] for row in controls} == REQUIRED_CONTROLS, name + ': required controls were omitted/duplicated')
    flows = raw.get('browserFlows', [])
    if name != 'node':
        require(len(flows) == 2 and {flow['id'] for flow in flows} == {'demo-compile', 'legacy-worker-compile'},
                name + ': packaged demo/legacy-worker check was omitted')
    failures = []
    for row in rows + controls + flows:
        if row.get('status') != 'passed':
            failures.append(row['id'])
            continue
        if 'artifactBase64' in row:
            oracle = expected.get(row.get('oracleId'))
            require(oracle is not None, name + ': unknown native oracle')
            data = base64.b64decode(row['artifactBase64'], validate=True)
            require(data == base64.b64decode(oracle['artifactBase64'], validate=True) and
                    len(data) == row['bytes'] and row['filename'] == oracle['filename'],
                    name + ': retained artifact differs from native: ' + row['id'])
            destination = args.output / name / row['id'] / row['filename']
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
            row['artifact'] = {'path': str(destination.relative_to(args.output)), 'bytes': len(data),
                               'sha256': sha256(destination)}
            del row['artifactBase64']
        elif row in rows or row in flows:
            raise RuntimeError(name + ': successful positive omitted its image: ' + row['id'])
    require(raw['status'] == ('failed' if failures else 'passed'), name + ': status disagrees with cells/controls')
    raw['failedCases'] = failures
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, default=ROOT / '.obj/wasm/package')
    parser.add_argument('--staging', type=Path, default=ROOT / '.obj/wasm/native/staging')
    parser.add_argument('--output', type=Path, default=ROOT / '.obj/wasm/i51-compat-check')
    parser.add_argument('--browser', choices=('chromium', 'firefox', 'webkit'))
    parser.add_argument('--skip-node', action='store_true')
    parser.add_argument('--executable', type=Path, help='browser executable override for Playwright')
    parser.add_argument('--node', default='node')
    parser.add_argument('--timeout', type=float, default=30, help='bounded seconds per compilation')
    args = parser.parse_args()
    if args.skip_node and not args.browser:
        parser.error('--skip-node requires --browser')
    if not math.isfinite(args.timeout) or not 0 < args.timeout <= 300:
        parser.error('--timeout must be finite and between 0 and 300 seconds')
    for name in ('package', 'staging', 'output', 'executable'):
        if getattr(args, name) is not None:
            setattr(args, name, getattr(args, name).resolve())
    if args.output == ROOT or args.output.is_relative_to(args.package) or args.output.is_relative_to(args.staging):
        parser.error('output must be separate from source, package and native staging')
    if args.output.is_relative_to(ROOT) and not args.output.is_relative_to(ROOT / '.obj'):
        parser.error('output inside this checkout must be under .obj to avoid changing compiler source identity')
    if args.output.exists() and any(args.output.iterdir()):
        parser.error('output must be new or empty so stale evidence cannot be reused')
    if not (args.staging / 'bin/ack').is_file() or not os.access(args.staging / 'bin/ack', os.X_OK):
        parser.error('native ACK executable is missing')
    if not args.skip_node and not shutil.which(args.node):
        parser.error('Node executable unavailable')
    args.output.mkdir(parents=True, exist_ok=True)
    temporary = args.output / 'tmp'; temporary.mkdir()
    os.environ['TMPDIR'] = str(temporary)
    report = {'schemaVersion': 1, 'status': 'running', 'nativeCells': [], 'engines': {},
              'requestedHosts': ([] if args.skip_node else ['node']) + ([args.browser] if args.browser else []),
              'requestedTargets': TARGETS, 'requestedLanguages': LANGUAGES,
              'expectedMatrixCells': 96, 'expectedPositiveCells': 114,
              'scope': 'Fixed compatibility API fixtures, native-byte identity, bounded failures and lifecycle behavior. '
                       'CPU execution and physical hardware are not established by this API gate.',
              'host': {'system': platform.platform(), 'python': sys.version}}
    receipt = args.output / 'qualification.json'
    save = lambda: BASE.write_json(receipt, report)
    save()
    try:
        source = source_metadata(ROOT, excluded_paths=BASE.SOURCE_EXCLUDED)
        inventory = BASE.package_inventory(args.package)
        staged = staged_inventory(args.staging)
        manifest = json.loads((args.package / 'manifest.json').read_text())
        expected_source = {'repository': source['repository'], 'revision': source['revision'],
                           'sourceTreeSha256': source['sha256'], 'dirty': source['dirty'],
                           'changedPaths': source['changedPaths'], 'sourceFileCount': len(source['files'])}
        require(manifest.get('source') == expected_source and
                manifest.get('sourceExcludedPaths') == list(BASE.SOURCE_EXCLUDED),
                'stale package: manifest source identity differs from tested checkout')
        require(manifest.get('files') == [entry for entry in inventory['files'] if entry['path'] != 'manifest.json'],
                'modified package: inventory differs from manifest')
        native_identity = {'ackSha256': sha256(args.staging / 'bin/ack'),
                           'toolchainSha256': staged['sha256'], 'toolchainFileCount': staged['fileCount']}
        require(all(manifest.get('native', {}).get(key) == value for key, value in native_identity.items()),
                'stale native oracle: compiler/staging identity differs from canonical build')
        args.capabilities = manifest['capabilities']
        cells = make_cells(args.capabilities)
        report.update(compilerSource={key: value for key, value in source.items() if key != 'files'},
                      package=inventory, buildManifest=manifest, nativeToolchain=staged,
                      verifiedNativeIdentity=native_identity, harness={name: sha256(ROOT / name) for name in HARNESS})
        for cell in cells:
            report['nativeCells'].append(native_compile(args, cell))
            save()
        for target in ('mcs51', 'z80bench'):
            for optimize in (0, 1):
                variants = [cell['artifactBase64'] for cell in cells if cell['kind'] == 'defines' and
                            cell['request']['platform'] == target and cell['request']['optimize'] == optimize]
                require(len(set(variants)) == 2, 'different semantic define values did not change native bytes')
        invalid = {'id': 'invalid-source', 'kind': 'negative', 'filename': 'broken.ihx', 'request': {
            'platform': 'mcs51', 'language': 'c', 'filename': 'broken.c', 'optimize': 0,
            'source': 'int main(void) { int value = ; return value; }\n'}}
        report['nativeInvalidSource'] = native_compile(args, invalid, negative=True)
        invalid['exitCode'] = report['nativeInvalidSource']['compile']['exitCode']
        inputs = {'capabilities': args.capabilities, 'manifestSource': manifest['source'],
                  'targets': TARGETS, 'languages': LANGUAGES, 'cells': cells, 'invalidSource': invalid,
                  'timeoutMs': round(args.timeout * 1000)}
        input_file = args.output / 'cases.json'; BASE.write_json(input_file, inputs)
        input_hash = sha256(input_file)
        report['caseInput'] = {'path': input_file.name, 'sha256': input_hash}
        save()
        if not args.skip_node:
            raw_file = args.output / 'node-raw.json'
            server, thread, origin = start_harness(args, input_file)
            try:
                process = BASE.command([args.node, str(ROOT / 'tests/wasm/i51-hash.mjs'), str(args.package),
                                        str(input_file), str(raw_file), origin], ROOT,
                                       max(120, args.timeout * (len(cells) + 20) + 60))
            finally:
                stop_harness(server, thread)
            BASE.write_json(args.output / 'node-process.json', process)
            require(not process['timedOut'] and process['exitCode'] in (0, 1) and raw_file.is_file(),
                    'Node compatibility gate did not complete: ' + json.dumps(process))
            raw = json.loads(raw_file.read_text())
            require(process['exitCode'] == (0 if raw.get('status') == 'passed' else 1),
                    'Node exit status disagrees with receipt')
            report['engines']['node'] = validate_engine('node', raw, cells, args)
            save()
        if args.browser:
            report['engines'][args.browser] = validate_engine(args.browser,
                asyncio.run(browser_suite(args, input_file, len(cells))), cells, args)
            save()
        require(set(report['engines']) == set(report['requestedHosts']), 'required host was omitted')
        require(source_metadata(ROOT, excluded_paths=BASE.SOURCE_EXCLUDED) == source, 'source changed during qualification')
        require(BASE.package_inventory(args.package) == inventory, 'package changed during qualification')
        require(staged_inventory(args.staging) == staged, 'native staging changed during qualification')
        require(sha256(input_file) == input_hash, 'native oracle input changed during qualification')
        report['unchanged'] = {'source': True, 'package': True, 'nativeStaging': True, 'caseInput': True}
        require(all(engine['status'] == 'passed' for engine in report['engines'].values()),
                'one or more required compatibility cells/controls failed')
        report['status'] = 'passed'
    except Exception as error:
        report['status'] = 'failed'
        report['error'] = str(error)
    finally:
        save()
    print(report['status'] + ': ' + str(receipt))
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    sys.exit(main())
