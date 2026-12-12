"""Build the HP-7 stage matrix in a fresh Playwright engine on loopback."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map,
                      '.mjs': 'text/javascript', '.wasm': 'application/wasm'}

    def do_GET(self):
        # Serve an empty page directly. Playwright request interception
        # disables the HTTP cache even for the repeated Wasm downloads.
        if self.path == '/':
            self.send_response(200)
            self.send_header('Content-Type', 'text/html')
            self.end_headers()
            self.wfile.write(b'<!doctype html>')
        else:
            super().do_GET()

    def translate_path(self, path):
        if path == '/host-repro-stages.mjs':
            return str(Path(__file__).with_name('host-repro-stages.mjs'))
        return super().translate_path(path)

    def log_message(self, *args):
        pass


def run_repeats(plan, launch):
    # A crash must fail the matrix without suppressing later independent
    # builds. Do not retry the broken repeat or discard its diagnostics.
    versions, errors = set(), []
    for row in plan:
        try:
            versions.add(launch(row))
        except Exception as exc:
            directory = Path(row['directory'])
            errors.append(f'{directory.parent.name}/{directory.name}: {exc}')
    if errors:
        raise RuntimeError('\n'.join(errors))
    if len(versions) != 1:
        raise ValueError('expected one browser version for all builds')
    return versions.pop()


def build(package, browser, plan, executable=None):
    from playwright.sync_api import sync_playwright

    handler = partial(Handler, directory=str(package.resolve()))
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        origin = f'http://127.0.0.1:{server.server_port}/'
        try:
            with sync_playwright() as playwright:
                # Browser processes can retain heaps between contexts.
                # Keep each replay independent, even on small CI runners.
                def launch(row):
                    engine = getattr(playwright, browser).launch(headless=True, executable_path=executable)
                    try:
                        version = engine.version
                        page = engine.new_page()
                        page.goto(origin)
                        directory = Path(row['directory'])
                        source = list((directory / row['fixture']).read_bytes())
                        files, failures = page.evaluate('''async ([row, bytes]) => {
                            const {buildStages} = await import('/host-repro-stages.mjs');
                            const {artifacts, failures} = await buildStages(location.href, row, Uint8Array.from(bytes));
                            return [Object.fromEntries(Object.entries(artifacts).map(([name, data]) =>
                                [name, Array.from(data)])), failures];
                        }''', [{k: v for k, v in row.items() if k != 'directory'}, source])
                        if failures:
                            (directory / 'wasm-failures.json').write_text(json.dumps(failures), encoding='utf-8')
                        for name in [row['output'], *('mul.' + s for s in row['stops'])]:
                            if name in files:
                                (directory / name).write_bytes(bytes(files[name]))
                        page.close()
                        return version
                    finally:
                        engine.close()

                return run_repeats(plan, launch)
        finally:
            server.shutdown()
            thread.join()
