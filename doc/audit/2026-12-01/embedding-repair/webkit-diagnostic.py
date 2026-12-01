#!/usr/bin/env python3
"""Read-only reproduction: honor the existing 30s harness budget for assertions."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import traceback

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / '.obj/wasm/final/diagnostics/embedding-webkit-expect30'
OUT.mkdir(parents=True, exist_ok=False)
sys.path.insert(0, str(ROOT / 'scripts'))
from playwright.async_api import Browser, expect
expect.set_options(timeout=30000)
original_close = Browser.close
observations = []

async def capture_close(browser, *args, **kwargs):
    for context in browser.contexts:
        for page in context.pages:
            entry = {'url': page.url}
            try:
                entry['page'] = await page.evaluate('''() => ({
                    phase: document.querySelector('#app')?.dataset.phase,
                    selectedLanguage: document.querySelector('#language')?.value,
                    languageOptions: [...document.querySelectorAll('#language option')].map(o => ({value:o.value,text:o.textContent})),
                    status: document.querySelector('#status')?.textContent,
                    progress: document.querySelector('#progress')?.textContent,
                    diagnostics: document.querySelector('#diagnostics')?.textContent,
                    resultBytes: document.querySelector('#app')?.dataset.resultBytes,
                })''')
                entry['screenshot'] = 'observed-page-' + str(len(observations)) + '.png'
                await page.screenshot(path=str(OUT / entry['screenshot']), full_page=True, timeout=5000)
            except Exception as error:
                entry['captureError'] = str(error)
            observations.append(entry)
    return await original_close(browser, *args, **kwargs)

Browser.close = capture_close
files = ['scripts/test-wasm-embedding.py', 'tests/wasm/embedding.html', 'tests/wasm/embedding.mjs',
         '.obj/wasm/extracted/manifest.json']
def hashes():
    return {name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in files}
before = hashes()
receipt = {'scope':'Diagnostic-only assertion timeout override to the existing CLI/context budget. Original harness, fixture and immutable compiler package remain unchanged.',
           'assertionTimeoutOverrideMs':30000, 'sourceHead':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
           'inputSha256':before}
spec = importlib.util.spec_from_file_location('embedding_readonly_diagnostic', ROOT/'scripts/test-wasm-embedding.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
sys.argv = [str(ROOT/'scripts/test-wasm-embedding.py'), '--package', str(ROOT/'.obj/wasm/extracted'),
            '--browser','webkit','--cases',str(ROOT/'.obj/wasm/final/check/cases.json'),
            '--oracle-report',str(ROOT/'.obj/wasm/final/check/qualification.json'), '--output',str(OUT)]
receipt['command'] = sys.argv
status = 0
try:
    module.main()
except BaseException as error:
    status = 1
    receipt['error'] = {'name':type(error).__name__,'message':str(error)}
    traceback.print_exc()
finally:
    receipt['exitCode'] = status
    receipt['observations'] = observations
    receipt['finalInputSha256'] = hashes()
    receipt['inputsUnchanged'] = before == receipt['finalInputSha256']
    (OUT/'diagnostic-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
sys.exit(status)
