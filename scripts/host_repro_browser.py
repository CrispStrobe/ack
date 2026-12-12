"""Build the HP-7 stage matrix in a fresh Playwright engine on loopback."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map,
                      '.mjs': 'text/javascript', '.wasm': 'application/wasm'}

    def translate_path(self, path):
        if path == '/host-repro-stages.mjs':
            return str(Path(__file__).with_name('host-repro-stages.mjs'))
        return super().translate_path(path)

    def log_message(self, *args):
        pass


def build(package, browser, plan, executable=None):
    from playwright.sync_api import sync_playwright

    handler = partial(Handler, directory=str(package.resolve()))
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        origin = f'http://127.0.0.1:{server.server_port}/'
        try:
            with sync_playwright() as playwright:
                engine = getattr(playwright, browser).launch(headless=True, executable_path=executable)
                try:
                    # Each repeat gets a separate context. Release every compiler's
                    # Wasm memories and filesystem before loading the next case.
                    for row in plan:
                        page = engine.new_page()
                        page.route(origin, lambda route: route.fulfill(content_type='text/html', body='<!doctype html>'))
                        page.goto(origin)
                        directory = Path(row['directory'])
                        source = list((directory / 'mul.c').read_bytes())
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
                    return engine.version
                finally:
                    engine.close()
        finally:
            server.shutdown()
            thread.join()
