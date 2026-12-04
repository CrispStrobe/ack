"""Qualify a focused public EM runner package in Node and three browser engines.

Use --source for an ACK checkout, --stage for the freshly built em_int Emscripten
stage and --inputs for the native images. check.mjs and this file live together.
Chromium, Firefox and WebKit executable overrides are optional.
"""
import argparse
import functools
import hashlib
import http.server
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading

from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
for flag in ('source', 'stage', 'inputs', 'output'):
    parser.add_argument('--' + flag, type=Path, required=True)
for name in ('chromium', 'firefox', 'webkit'):
    parser.add_argument('--' + name)
args = parser.parse_args()
digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
engines = ('chromium', 'firefox', 'webkit')
report = {'source': subprocess.check_output(['git', '-C', args.source, 'rev-parse', 'HEAD'], text=True).strip(),
          'engines': {}}

class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    for filename in ('em.mjs', 'em-runtime.mjs', 'em-worker.mjs', 'cpm-runtime.mjs', 'cpm.mjs'):
        shutil.copyfile(args.source / 'wasm' / filename, root / filename)
    shutil.copyfile(Path(__file__).with_name('check.mjs'), root / 'check.mjs')
    for filename in ('straight.out', 'resume-trap.out', 'trap22.out', 'status152.out'):
        shutil.copyfile(args.inputs / filename, root / filename)
    assets = []
    for name in ('stage-em-int.mjs', 'stage-em-int.wasm'):
        p = root / name
        shutil.copyfile(args.stage / name, p)
        assets.append({'path': name, 'bytes': p.stat().st_size, 'sha256': digest(p)})
    pkg = {'schemaVersion': 1, 'stages': {'/ack/lib/ack/em_int': {'module': assets[0]['path'], 'wasm': assets[1]['path']}},
           'files': assets, 'source': {'revision': report['source']}}
    (root / 'manifest.json').write_text(json.dumps(pkg))
    report['files'] = {p.name: digest(p) for p in sorted(root.iterdir())}
    code = """import {readFile} from 'node:fs/promises';
import {qualify} from './check.mjs';
console.log(JSON.stringify(await qualify(readFile)));"""
    output = subprocess.check_output(['node', '--input-type=module', '-e', code], cwd=root, text=True)
    report['engines']['node'] = {'version': subprocess.check_output(['node', '-v'], text=True).strip(),
                                  'checks': json.loads(output)}
    (root / 'index.html').write_text('<!doctype html><title>ACK runner qualification</title>')
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(QuietHandler, directory=tmp))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            for name in engines:
                try:
                    browser = getattr(pw, name).launch(executable_path=getattr(args, name))
                    try:
                        page = browser.new_page()
                        page.goto('http://127.0.0.1:%d/' % server.server_port)
                        rows = page.evaluate("""async () => {
                            const {qualify} = await import('./check.mjs');
                            return await qualify(async path => new Uint8Array(await (await fetch(path)).arrayBuffer()));
                        }""")
                        assert rows == report['engines']['node']['checks']
                        report['engines'][name] = {'version': browser.version, 'checks': rows}
                    finally:
                        browser.close()
                except Exception as e:
                    report['engines'][name] = {'error': str(e)}
                print(name, 'pass' if 'checks' in report['engines'][name] else 'failed', flush=True)
                args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
    finally:
        server.shutdown()
        server.server_close()
if any('checks' not in result for result in report['engines'].values()):
    raise SystemExit(1)
