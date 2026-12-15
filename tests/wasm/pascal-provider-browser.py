#!/usr/bin/env python3
"""Replay the native/Node provider receipt in Chromium's public module workers."""
import argparse
import hashlib
import json
import subprocess
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


class PackageHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        if self.server.withhold_runner and urlsplit(self.path).path == "/stage-em-int.wasm":
            self.server.runner_withheld.set()
            self.send_error(404)
            return
        super().do_GET()


@contextmanager
def serve(package):
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(PackageHandler, directory=package)) as server:
        server.withhold_runner = False
        server.runner_withheld = Event()
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            yield server, f"http://127.0.0.1:{server.server_port}/index.html"
        finally:
            server.shutdown()
            thread.join()


INSTALL = """async () => {
    const {installOfflineCompiler} = await import('/offline.mjs');
    try { return await installOfflineCompiler(); }
    catch (error) { return {code: error.code, message: error.message}; }
}"""


@contextmanager
def browser_page(args):
    with sync_playwright() as playwright, TemporaryDirectory(prefix="ack-provider-browser-") as profile:
        chromium = playwright.chromium
        options = {"executable_path": args.executable}
        with serve(args.package) as (server, url):
            with chromium.launch(**options) as browser:
                page = browser.new_page()
                if not args.offline:
                    page.goto(url)
                    yield page, {"version": browser.version}
                    return
                server.withhold_runner = True
                page.goto(url)
                refusal = page.evaluate(INSTALL)
                assert refusal["code"] == "OFFLINE_INSTALL_FAILED", refusal
                # The worker's optional progress message can arrive after
                # Chromium has already reported the worker as redundant.
                assert server.runner_withheld.is_set(), "the install did not request the withheld runner"
                assert page.evaluate("caches.keys()") == [], "a failed install left offline cache entries"
                assert page.evaluate("""async () => {
                    const registration = await navigator.serviceWorker.getRegistration();
                    return !registration?.active && !registration?.waiting;
                }"""), "a failed install left an active or waiting worker"
                server.withhold_runner = False
            with chromium.launch_persistent_context(profile, **options) as context:
                page = context.new_page()
                page.goto(url)
                assert page.evaluate("caches.keys()") == []
                installed = page.evaluate(INSTALL)
                assert installed["state"] == "ready", installed
        # Reopen the persisted profile after the original browser and HTTP server exit.
        with chromium.launch_persistent_context(profile, **options) as context:
            context.set_offline(True)
            page = context.new_page()
            page.goto(url)
            assert page.evaluate("Boolean(navigator.serviceWorker.controller)")
            assert page.evaluate("fetch('/uncached-provider-control').then(r => !r.ok, () => true)")
            session = context.new_cdp_session(page)
            try:
                version = session.send("Browser.getVersion")["product"].split("/", 1)[1]
            finally:
                session.detach()
            yield page, {"version": version, "freshCacheAtInstall": True, "offlineAfterRestart": True,
                         "missingRunnerRefusal": refusal, "runnerRequestWithheld": True,
                         "noCacheOrWorkerAfterRefusal": True}


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("package", type=Path)
parser.add_argument("crisplib", type=Path)
parser.add_argument("receipt", type=Path)
parser.add_argument("output", type=Path)
parser.add_argument("--executable", help="Use an installed Chromium binary")
parser.add_argument("--offline", action="store_true", help="Reopen the verified package offline after a cold install")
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
    files["main.p"] = reference["mainSources"][record["sourceSha256"]]
    assert hashlib.sha256(files["main.p"].encode()).hexdigest() == record["sourceSha256"]
    options = {"pascalProvider": reference["provider"]} if record["mixed"] else {"defines": {"CRISP_PASCAL_ONLY": None}}
    inputs.append({**reference["options"], **options, "files": files})

with browser_page(args) as (page, host):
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
for row, expected in zip(rows, reference["runs"], strict=True):
    assert row == {"imageSha256": expected["imageSha256"], "bytes": expected["bytes"],
                   "model": reference["options"]["target"],
                   "manifestSha256": package_hash, "exitCode": 0, "stdout": expected["stdout"], "stderr": ""}, row
    row["name"] = expected["name"]
args.output.parent.mkdir(exist_ok=True, parents=True)
args.output.write_text(json.dumps({"host": "Chromium", **host, "runs": rows}, indent=2) + "\n")
print("Chromium compiled, linked and executed both providers and the edited Pascal main")
