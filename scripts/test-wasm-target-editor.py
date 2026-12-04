#!/usr/bin/env python3
"""Qualify target selection and real editor downloads against native matrix bytes."""
import argparse
import asyncio
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
from importlib.metadata import version
import json
import math
from pathlib import Path
import threading
from urllib.parse import unquote, urlsplit

from brickwright_provenance import sha256, source_metadata

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('ack_editor_base', ROOT / 'scripts/test-wasm-embedding.py')
BASE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BASE)
PACKAGE = '/compiler/'
PREFERRED = ('cpm', 'em22', 'em44', 'linux386', 'linuxppc', 'msdos86', 'rpi', 'stc89', 'stc15w')
STARTERS = {'c': 'hello', 'pascal': 'pascal-hello',
            'modula2': 'modula2-hello', 'basic': 'basic-hello', 'fortran': 'fortran-hello',
            'occam': 'occam-hello', 'algol68': 'algol68-hello'}
PROFILE_STARTERS = {(language, 'integer'): language + '-integer-' + ('core' if language == 'fortran' else 'arithmetic')
                    for language in ('c', 'pascal', 'modula2', 'basic', 'fortran', 'occam')}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def write_json(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + '\n')


def read_references(args, report):
    oracle = json.loads(args.oracle_report.read_text())
    inputs = json.loads(args.cases.read_text())
    inventory = BASE.package_inventory(args.package)
    manifest = json.loads((args.package / 'manifest.json').read_text())
    require(oracle.get('status') == 'passed', 'target matrix qualification must pass first')
    require(oracle.get('package') == inventory and oracle.get('buildManifest') == manifest,
            'editor package differs from the qualified matrix package')
    require(manifest.get('files') == [item for item in inventory['files'] if item['path'] != 'manifest.json'],
            'package inventory differs from manifest')
    source = BASE.source_identity(source_metadata(ROOT, excluded_paths=BASE.SOURCE_EXCLUDED))
    require(source == manifest['source'], 'current source differs from package provenance')
    recorded_input = oracle['hostedCaseInput']
    require(args.cases == (args.oracle_report.parent / recorded_input['path']).resolve()
            and args.cases.stat().st_size == recorded_input['bytes']
            and sha256(args.cases) == recorded_input['sha256'], 'matrix fixture input changed')
    caps = manifest['capabilities']
    require(inputs['capabilities'] == caps, 'fixture capabilities differ from package')
    targets = args.targets or [target for target in PREFERRED if target in caps['targets']]
    if not targets:
        targets = [caps['targets'][0]]
    require(len(set(targets)) == len(targets) and set(targets) <= set(caps['targets']),
            'requested editor targets must be distinct advertised IDs')
    fixture_by_id = {fixture['id']: fixture for fixture in inputs['fixtures']}
    references = {}
    for target in targets:
        detail = caps['targetDetails'][target]
        for language in detail['languages']:
            profile = detail.get('languageProfiles', {}).get(language, 'console')
            fixture_id = PROFILE_STARTERS.get((language, profile), STARTERS[language])
            fixture = fixture_by_id[fixture_id]
            require(len(fixture['files']) == len(fixture['entrypoints']) == 1,
                    'editor reference must be a single source')
            cells = [cell for cell in oracle['nativeCells'] if cell['target'] == target
                     and cell['language'] == language and cell['id'] == fixture_id and cell['optimize'] == 0]
            require(len(cells) == 1, 'missing or duplicated native editor reference')
            cell = cells[0]
            require(cell['compile']['status'] == 'passed' and cell['compile']['exitCode'] == 0
                    and not cell['compile']['timedOut'], 'native editor reference did not compile')
            artifact = args.oracle_report.parent / cell['artifact']['path']
            require(not artifact.is_symlink(), 'native reference must not be a symlink')
            artifact = artifact.resolve()
            require(artifact.is_relative_to(args.oracle_report.parent) and artifact.is_file()
                    and artifact.stat().st_size == cell['artifact']['bytes']
                    and sha256(artifact) == cell['artifact']['sha256'], 'native reference bytes changed')
            references[(target, language)] = {'fixture': fixture, 'cell': cell,
                'path': artifact, 'bytes': artifact.read_bytes()}
    report.update(package=inventory, compilerSource=source, capabilities=caps, selectedTargets=targets,
        nativeQualification={'path': str(args.oracle_report), 'sha256': sha256(args.oracle_report)},
        cases={'path': str(args.cases), 'sha256': sha256(args.cases)},
        harness={name: sha256(ROOT / name) for name in
                 ('scripts/test-wasm-target-editor.py', 'scripts/test-wasm-embedding.py')})
    return references


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map,
                      '.mjs': 'text/javascript', '.wasm': 'application/wasm'}

    def __init__(self, *args, package, **kwargs):
        self.package = package
        super().__init__(*args, **kwargs)

    def translate_path(self, path):
        decoded = unquote(urlsplit(path).path)
        if decoded.startswith(PACKAGE):
            target = (self.package / decoded[len(PACKAGE):]).resolve()
            if target.is_relative_to(self.package):
                return str(target)
        return str(self.package.parent / 'target-editor-not-found')

    def do_GET(self):
        if urlsplit(self.path).path == '/favicon.ico':
            self.send_response(204)
            self.end_headers()
            return
        try:
            super().do_GET()
        except (BrokenPipeError, ConnectionResetError):
            pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def log_message(self, *args):
        pass


async def qualify(args, references, report):
    from playwright.async_api import async_playwright, expect
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Handler, package=args.package))
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = 'http://127.0.0.1:' + str(server.server_port)
    observation = {'requests': [], 'forbiddenRequests': [], 'pageErrors': [], 'console': []}
    allowed = {PACKAGE + item['path'] for item in report['package']['files']} | {'/favicon.ico'}
    try:
        async with async_playwright() as playwright:
            browser = await getattr(playwright, args.browser).launch(headless=True)
            try:
                context = await browser.new_context(accept_downloads=True)
                context.set_default_timeout(args.timeout * 1000)
                page = await context.new_page()
                page.on('pageerror', lambda error: observation['pageErrors'].append(str(error)))
                page.on('console', lambda message: observation['console'].append(
                    {'type': message.type, 'text': message.text}))

                async def local_only(route):
                    request = route.request
                    url = urlsplit(request.url)
                    if request.url.startswith('blob:' + origin + '/'):
                        await route.continue_()
                    elif request.url.startswith(origin + '/') and url.path in allowed \
                            and not url.query and request.method == 'GET' and request.post_data is None:
                        observation['requests'].append(url.path)
                        await route.continue_()
                    else:
                        observation['forbiddenRequests'].append(request.url)
                        await route.abort()

                await context.route('**/*', local_only)
                await page.goto(origin + PACKAGE + 'index.html')
                app = page.locator('#app')
                await expect(app).to_have_attribute('data-phase', 'idle')
                caps = report['capabilities']
                offered = await page.locator('#target option').evaluate_all('(options) => options.map(o => o.value)')
                require(offered == caps['targets'], 'editor does not offer exactly the advertised targets')
                for target in caps['targets']:
                    await page.locator('#target').select_option(target)
                    disabled = await page.locator('#language option').evaluate_all(
                        '(options) => Object.fromEntries(options.map(o => [o.value, o.disabled]))')
                    require(set(disabled) == set(STARTERS), 'editor language choices changed')
                    expected = {language: language not in caps['targetDetails'][target]['languages']
                                for language in STARTERS}
                    require(disabled == expected, target + ': editor language choices differ from manifest')
                report['controls'].append({'name': 'all-advertised-target-language-choices', 'status': 'passed',
                    'targets': len(caps['targets'])})

                async def compile_download(target, language, label, fill=True):
                    reference = references[(target, language)]
                    fixture = reference['fixture']
                    await page.locator('#target').select_option(target)
                    await page.locator('#language').select_option(language)
                    if fill:
                        entrypoint = fixture['entrypoints'][0]
                        await page.locator('#filename').fill(entrypoint)
                        await page.locator('#source').fill(fixture['files'][entrypoint])
                    await expect(page.locator('#compile')).to_be_enabled()
                    require(not await page.locator('#download').is_visible(), 'stale artifact survived target/source selection')
                    await page.locator('#compile').click()
                    await expect(app).to_have_attribute('data-phase', 'succeeded', timeout=args.timeout * 1000)
                    await expect(app).to_have_attribute('data-result-target', target)
                    await expect(app).to_have_attribute('data-result-language', language)
                    runner = caps['targetDetails'][target]['runner']
                    if runner in ('cpm', 'em'):
                        await expect(page.locator('#run')).to_be_enabled()
                    else:
                        await expect(page.locator('#run')).to_be_disabled()
                    async with page.expect_download() as downloaded:
                        await page.locator('#download').click()
                    download = await downloaded.value
                    require(download.suggested_filename == reference['cell']['filename'], 'wrong target download filename')
                    destination = args.output / (label + caps['targetDetails'][target]['extension'])
                    await download.save_as(destination)
                    require(destination.read_bytes() == reference['bytes'], label + ': editor download differs from native')
                    report['downloads'].append({'name': label, 'target': target, 'language': language,
                        'fixture': fixture['id'], 'optimize': 0, 'nativeByteIdentity': True,
                        'nativeArtifact': reference['cell']['artifact'],
                        'artifact': {'path': destination.name, 'bytes': destination.stat().st_size,
                                     'sha256': sha256(destination)}})
                    if runner == 'em' and language == 'c' and fixture['id'] == 'hello':
                        await page.locator('#run').click()
                        await expect(app).to_have_attribute('data-run-phase', 'succeeded', timeout=args.timeout * 1000)
                        await expect(app).to_have_attribute('data-run-exit-code', '0')
                        require(await page.locator('#stdout').text_content() == fixture['expectedOutput']
                                and await page.locator('#stderr').text_content() == '',
                                target + ': full EM editor console differs from fixture')
                        await expect(page.locator('#download')).to_be_visible()
                        report['controls'].append({'name': 'full-em-editor-run', 'target': target,
                            'language': language, 'fixture': fixture['id'], 'exitCode': 0,
                            'stdout': fixture['expectedOutput'], 'stderr': '', 'artifactSha256': sha256(destination)})
                    write_json(args.output / 'qualification.json', report)
                    print(args.browser + ' target editor ' + label + ': native-identical download', flush=True)

                for target, language in references:
                    await compile_download(target, language, target + '-' + language)
                # Cancel a running image, then run the very same download with fresh stdin.
                em_target = next((target for target in ('em44', 'em22') if (target, 'c') in references
                                  and caps['targetDetails'][target]['runner'] == 'em'), None)
                if em_target:
                    await page.locator('#target').select_option(em_target)
                    await page.locator('#language').select_option('c')
                    await page.locator('#filename').fill('main.c')
                    await page.locator('#source').fill(
                        "#include <stdio.h>\nint main(void) { if (getchar() == 'L') for (;;) {} "
                        "puts(\"restarted\"); return 7; }\n")
                    await page.locator('#compile').click()
                    await expect(app).to_have_attribute('data-phase', 'succeeded', timeout=args.timeout * 1000)
                    image_url = await page.locator('#download').get_attribute('href')
                    await page.locator('#stdin').fill('L')
                    await page.locator('#run').click()
                    await expect(app).to_have_attribute('data-run-phase', 'running')
                    await page.locator('#cancel').click()
                    await expect(app).to_have_attribute('data-run-phase', 'cancelled')
                    await expect(app).to_have_attribute('data-run-error-code', 'ABORTED')
                    require(await page.locator('#download').get_attribute('href') == image_url,
                            'cancellation discarded the editor artifact')
                    await page.locator('#stdin').fill('X')
                    await page.locator('#run').click()
                    await expect(app).to_have_attribute('data-run-exit-code', '7', timeout=args.timeout * 1000)
                    require(await page.locator('#stdout').text_content() == 'restarted\n'
                            and await page.locator('#stderr').text_content() == '',
                            'EM editor restart output changed')
                    report['controls'].append({'name': 'full-em-cancel-restart', 'target': em_target,
                        'exitCode': 7, 'stdout': 'restarted\n', 'stderr': ''})
                # Unsupported target/language selection must retain the user's
                # text and filename and must not silently choose another language.
                limitation = next(((target, language) for target in report['selectedTargets']
                    for language in caps['languages']
                    if language not in caps['targetDetails'][target]['languages']), None)
                if limitation:
                    target, unsupported = limitation
                    full = next(item for item in caps['targets']
                                if unsupported in caps['targetDetails'][item]['languages'])
                    await page.locator('#target').select_option(full)
                    await page.locator('#language').select_option(unsupported)
                    retained = 'Keep this user source unchanged.'
                    await page.locator('#filename').fill('keep-source.txt')
                    await page.locator('#source').fill(retained)
                    await page.locator('#target').select_option(target)
                    require(await page.locator('#source').input_value() == retained
                            and await page.locator('#filename').input_value() == 'keep-source.txt'
                            and await page.locator('#language').input_value() == unsupported,
                            'unsupported target selection replaced user input')
                    await expect(page.locator('#compile')).to_be_disabled()
                    await expect(page.locator('#example')).to_be_disabled()
                    require(not await page.locator('#download').is_visible(), 'target change retained stale artifact')
                    report['controls'].append({'name': 'unsupported-target-preserves-source', 'status': 'passed',
                        'target': target, 'language': unsupported})
                constrained_profiles = [(target, language) for target in report['selectedTargets']
                    for language, profile in caps['targetDetails'][target].get('languageProfiles', {}).items()
                    if profile == 'integer']
                for constrained, language in constrained_profiles:
                    await page.locator('#target').select_option(constrained)
                    await page.locator('#language').select_option(language)
                    await page.locator('#source').fill('temporary user draft')
                    await page.locator('#example').click()
                    reference = references[(constrained, language)]
                    entrypoint = reference['fixture']['entrypoints'][0]
                    require(await page.locator('#source').input_value() == reference['fixture']['files'][entrypoint],
                            'constrained target starter differs from the measured integer fixture')
                    require('without console output' in (await page.locator('#target-help').inner_text()),
                            'constrained starter limitation is not visible')
                    await compile_download(constrained, language, constrained + '-' + language + '-integer-starter', fill=False)
                    report['controls'].append({'name': 'constrained-integer-starter', 'status': 'passed',
                        'target': constrained, 'language': language})
                report['engine'] = {'name': args.browser, 'version': browser.version,
                                    'playwrightVersion': version('playwright')}
                require(not observation['forbiddenRequests'], 'editor attempted forbidden requests')
                require(not observation['pageErrors'], 'editor recorded page errors')
                await context.close()
            finally:
                await browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        report['observation'] = observation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, default=ROOT / '.obj/wasm/package')
    parser.add_argument('--cases', type=Path, default=ROOT / '.obj/wasm/targets-check/cases.json')
    parser.add_argument('--oracle-report', type=Path, default=ROOT / '.obj/wasm/targets-check/qualification.json')
    parser.add_argument('--browser', choices=('chromium', 'firefox', 'webkit'), default='chromium')
    parser.add_argument('--targets', nargs='+')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--timeout', type=float, default=30)
    args = parser.parse_args()
    if not math.isfinite(args.timeout) or not 0 < args.timeout <= 300:
        parser.error('--timeout must be finite and between 0 and 300 seconds')
    if args.output is None:
        args.output = ROOT / '.obj/wasm/target-editor' / args.browser
    for name in ('package', 'cases', 'oracle_report', 'output'):
        setattr(args, name, getattr(args, name).resolve())
    if args.output.is_relative_to(args.package):
        parser.error('--output must be separate from the compiler package')
    if args.output / 'qualification.json' in (args.oracle_report, args.cases):
        parser.error('--output must not overwrite the native oracle or cases')
    args.output.mkdir(parents=True, exist_ok=True)
    report = {'schemaVersion': 1, 'status': 'running', 'downloads': [], 'controls': [],
              'limitations': ['Editor downloads compare fixed native-compiled fixtures.',
                  'The C hello fixture executes in the editor on selected EM22/EM44 targets. Other cells check Run availability.',
                  'Desktop browsers do not establish mobile or embedded-webview support.']}
    receipt = args.output / 'qualification.json'
    write_json(receipt, report)
    try:
        references = read_references(args, report)
        asyncio.run(qualify(args, references, report))
        require(BASE.package_inventory(args.package) == report['package'], 'package changed during editor qualification')
        require(sha256(args.oracle_report) == report['nativeQualification']['sha256']
                and sha256(args.cases) == report['cases']['sha256'], 'native oracle inputs changed')
        require(BASE.source_identity(source_metadata(ROOT, excluded_paths=BASE.SOURCE_EXCLUDED))
                == report['compilerSource'], 'source changed during editor qualification')
        require(all(sha256(ROOT / path) == digest for path, digest in report['harness'].items()),
                'editor harness changed during qualification')
        for reference in references.values():
            require(not reference['path'].is_symlink()
                    and reference['path'].read_bytes() == reference['bytes'], 'native reference changed')
        for cell in report['downloads']:
            artifact = args.output / cell['artifact']['path']
            require(artifact.stat().st_size == cell['artifact']['bytes']
                    and sha256(artifact) == cell['artifact']['sha256']
                    and artifact.read_bytes() == references[(cell['target'], cell['language'])]['bytes'],
                    'retained editor download changed')
        report['status'] = 'passed'
    except Exception as error:
        report.update(status='failed', error=str(error))
        raise
    finally:
        write_json(receipt, report)
    print('Wasm target editor qualification: ' + str(receipt))


if __name__ == '__main__':
    main()
