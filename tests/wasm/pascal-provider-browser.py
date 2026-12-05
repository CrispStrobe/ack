#!/usr/bin/env python3
"""Replay the native/Node provider receipt in Chromium's public module workers."""
import argparse
import hashlib
import json
import subprocess
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright


class PackageHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("package", type=Path)
parser.add_argument("crisplib", type=Path)
parser.add_argument("receipt", type=Path)
parser.add_argument("output", type=Path)
parser.add_argument("--executable", help="Use an installed Chromium binary")
args = parser.parse_args()
reference = json.loads(args.receipt.read_text())
package_hash = hashlib.sha256((args.package / "manifest.json").read_bytes()).hexdigest()
assert package_hash == reference["manifestSha256"]
inputs = []
for record in reference["runs"]:
    files = {}
    for name in record["inputFiles"]:
        item = reference["files"][name]
        data = subprocess.check_output(["git", "-C", str(args.crisplib), "show",
                                        reference["crispLibRevision"] + ":" + item["path"]])
        assert hashlib.sha256(data).hexdigest() == item["sha256"]
        files[name] = data.decode()
    if record["name"] == "edited-c89":
        files["main.p"] = files["main.p"].replace("expect(41, 177, 0)", "expect(41, 176, 0)")
    assert hashlib.sha256(files["main.p"].encode()).hexdigest() == record["sourceSha256"]
    options = ({"defines": {"CRISP_PASCAL_ONLY": None}} if record["name"] == "standalone"
               else {"pascalProvider": reference["provider"]})
    inputs.append({**reference["options"], **options, "files": files})

with ThreadingHTTPServer(("127.0.0.1", 0), partial(PackageHandler, directory=args.package)) as server:
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=args.executable)
            page = browser.new_page()
            page.goto(f"http://127.0.0.1:{server.server_port}/")
            rows = page.evaluate("""async requests => {
                const baseURL = new URL('/', location.href);
                const {createCompiler} = await import('/ack.mjs');
                const {createEmRunner} = await import('/em.mjs');
                const compiler = createCompiler({baseURL, timeoutMs: 90000});
                const runner = createEmRunner({baseURL});
                const rows = [];
                try {
                    for (const request of requests) {
                        const {artifact} = await compiler.compile(request);
                        const run = await runner.run({artifact});
                        const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', artifact));
                        rows.push({imageSha256: Array.from(digest, b => b.toString(16).padStart(2, '0')).join(''),
                            bytes: artifact.length, model: run.model, manifestSha256: run.manifestSha256,
                            exitCode: run.exitCode, stdout: new TextDecoder().decode(run.stdout),
                            stderr: new TextDecoder().decode(run.stderr)});
                    }
                    return rows;
                } finally { compiler.dispose(); runner.dispose(); }
            }""", inputs)
            browser_version = browser.version
            browser.close()
    finally:
        server.shutdown()
for row, expected in zip(rows, reference["runs"], strict=True):
    assert row == {"imageSha256": expected["imageSha256"], "bytes": expected["bytes"], "model": "em44",
                   "manifestSha256": package_hash, "exitCode": 0, "stdout": expected["stdout"], "stderr": ""}, row
    row["name"] = expected["name"]
args.output.parent.mkdir(exist_ok=True, parents=True)
args.output.write_text(json.dumps({"host": "Chromium", "version": browser_version, "runs": rows}, indent=2) + "\n")
print("Chromium compiled, linked and executed both providers and the edited Pascal main")
