#!/usr/bin/env python3
"""Qualify the packaged ACK editor after a disconnected browser restart.

The HTTP origin serves no-store responses and is shut down before the second
browser process starts. A fresh page must obtain both its shell and all six CP/M
compiler frontends from the validated service-worker cache. Downloaded COM
bytes are compared with the independently output-checked native/API oracles,
then executed through the packaged Run control while the origin stays down.
"""

import argparse
import asyncio
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
from importlib.metadata import version
import json
from pathlib import Path
import re
import socket
import tempfile
import threading
import time
from urllib.parse import unquote, urlsplit

from brickwright_provenance import sha256


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "/apps/ack/compiler/"
PAGE = PACKAGE + "index.html"
SENTINEL_CACHE = "unrelated-application-qualification"
SENTINEL_PATH = "/unrelated-application.txt"
SENTINEL_TEXT = "An unrelated application owns this cache."
CORRUPTED_ASSET = "stage-pc.wasm"

# The editor and offline gates use the same source/package/oracle validation.
# Importing the CLI module does not run its main function or browser suite.
_spec = importlib.util.spec_from_file_location("ack_embedding_oracles", ROOT / "scripts/test-wasm-embedding.py")
embedding = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(embedding)
LANGUAGES = embedding.LANGUAGES
require = embedding.require


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map,
                      ".mjs": "text/javascript", ".js": "text/javascript",
                      ".wasm": "application/wasm"}

    def __init__(self, *args, package, **kwargs):
        self.package = package
        super().__init__(*args, **kwargs)

    def translate_path(self, path):
        decoded = unquote(urlsplit(path).path)
        if decoded.startswith(PACKAGE):
            target = (self.package / decoded[len(PACKAGE):]).resolve()
            if target.is_relative_to(self.package):
                return str(target)
        return str(self.package.parent / "offline-qualification-not-found")

    def do_GET(self):
        request = {"path": self.path, "method": "GET", "mode": self.server.fault_mode,
                   "phase": self.server.phase}
        self.server.requests.append(request)
        path = urlsplit(self.path).path
        if path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        if path == PACKAGE + CORRUPTED_ASSET and self.server.fault_mode:
            data = (self.package / CORRUPTED_ASSET).read_bytes()
            require(len(data) > 64, "the fault-control Wasm asset is unexpectedly short")
            self.send_response(200)
            self.send_header("Content-Type", "application/wasm")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if self.server.fault_mode == "interrupted-body":
                # A true truncated HTTP response, not an injected JavaScript
                # rejection. The declared Content-Length remains the full size.
                self.wfile.write(data[:64])
                self.wfile.flush()
                self.close_connection = True
            elif self.server.fault_mode == "corrupt-body":
                changed = bytearray(data)
                changed[-1] ^= 1
                self.wfile.write(changed)
            else:
                raise RuntimeError("unknown installation fault mode")
            request["faultInjected"] = True
            return
        try:
            super().do_GET()
        except (BrokenPipeError, ConnectionResetError):
            pass  # Browser/worker cancellation can close an in-flight request.

    def do_POST(self):
        self.server.requests.append({"path": self.path, "method": "POST", "phase": self.server.phase})
        self.send_error(405)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass


async def cache_inventory(page, origin):
    return await page.evaluate("""async ({origin}) => {
        const inventory = [];
        for (const name of (await caches.keys()).sort()) {
            const cache = await caches.open(name);
            const entries = [];
            for (const request of await cache.keys()) {
                const response = await cache.match(request);
                const bytes = await response.arrayBuffer();
                const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
                entries.push({path: request.url.startsWith(origin + '/')
                    ? request.url.slice(origin.length) : request.url,
                    bytes: bytes.byteLength,
                    sha256: [...digest].map(byte => byte.toString(16).padStart(2, '0')).join('')});
            }
            entries.sort((a, b) => a.path.localeCompare(b.path));
            inventory.push({name, entries});
        }
        return inventory;
    }""", {"origin": origin})


async def offline_status(page):
    return await page.evaluate("""async () => {
        const {getOfflineCompilerStatus} = await import('./offline.mjs');
        return getOfflineCompilerStatus({baseURL: new URL('./', location.href)});
    }""")


def check_cache_inventory(actual, inventory, sentinel):
    require([cache for cache in actual if cache["name"] == SENTINEL_CACHE] == [sentinel],
            "offline installation changed an unrelated application's cache")
    own = [cache for cache in actual if cache["name"] != SENTINEL_CACHE]
    require(len(own) == 1, "a completed installation must have one complete package cache")
    expected = [{**entry, "path": PACKAGE + entry["path"]} for entry in inventory["files"]]
    require(sorted(own[0]["entries"], key=lambda item: item["path"])
            == sorted(expected, key=lambda item: item["path"]),
            "offline cache differs from the qualified package or contains extra data")
    return own[0]["name"]


async def qualify(args, references, inventory, report):
    from playwright.async_api import async_playwright, expect

    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, package=args.package))
    server.daemon_threads = True
    server.fault_mode = None
    server.phase = "online-install"
    server.requests = report["network"]["serverRequests"]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    server_open = True
    origin = "http://127.0.0.1:" + str(server.server_port)
    report["network"]["origin"] = origin
    allowed_paths = {"/favicon.ico", "/uncached-offline-control"} | {
        PACKAGE + item["path"] for item in inventory["files"]}
    required_assets = {"index.html", "editor.mjs", "offline.mjs", "offline-worker.js", CORRUPTED_ASSET,
                       "cpm.mjs", "cpm-runtime.mjs", "cpm-worker.mjs", "cpmemu.mjs", "cpmemu.wasm"}
    require(required_assets <= {entry["path"] for entry in inventory["files"]},
            "package is missing the offline editor/runtime assets")
    phase = "online-install"

    def allowed_request(request):
        parsed = urlsplit(request.url)
        allowed_query = (not parsed.query
            or (parsed.path == PACKAGE + "manifest.json" and parsed.query == "ack-offline-refresh=1")
            or (parsed.path == PACKAGE + "offline-worker.js"
                and re.fullmatch(r"version=[0-9a-f]{64}", parsed.query)))
        return (request.url.startswith(origin + "/") and parsed.path in allowed_paths
                and allowed_query and request.method == "GET" and request.post_data is None)

    async def attach(context):
        context.set_default_timeout(args.timeout * 1000)

        def record_request(request):
            if request.url.startswith("blob:" + origin + "/"):
                return
            record = {"url": request.url.removeprefix(origin), "method": request.method,
                      "hasBody": request.post_data is not None, "phase": phase}
            report["network"]["browserRequests"].append(record)
            if not allowed_request(request):
                report["network"]["forbiddenRequests"].append(record)

        async def local_only(route):
            request = route.request
            if (request.url.startswith("blob:" + origin + "/")
                    or allowed_request(request)):
                await route.continue_()
            else:
                await route.abort()

        context.on("request", record_request)
        # Routing also disables the normal HTTP cache. Service-worker requests
        # are additionally observed at the origin, since Playwright does not
        # expose them consistently across engines.
        await context.route("**/*", local_only)

        def attach_page(page):
            page.on("pageerror", lambda error: report["pageErrors"].append({"phase": phase, "error": str(error)}))
            page.on("console", lambda event: report["console"].append(
                {"phase": phase, "type": event.type, "text": event.text}))
            page.on("worker", lambda worker: report["workers"]["urls"].append(
                {"phase": phase, "url": worker.url.removeprefix(origin)}))

        context.on("page", attach_page)
        for page in context.pages:
            attach_page(page)

    async def compile_download(page, language, label):
        fixture = references[language]["fixture"]
        entrypoint = fixture["entrypoints"][0]
        app = page.locator("#app")
        await page.locator("#language").select_option(language)
        await page.locator("#filename").fill(entrypoint)
        await page.locator("#source").fill(fixture["files"][entrypoint])
        require(not await page.locator("#download").is_visible(), "editing exposed a stale download")
        await expect(page.locator("#run")).to_be_disabled()
        await expect(app).to_have_attribute("data-run-phase", "idle")
        require(await page.locator("#stdout").text_content() == ""
                and await page.locator("#stderr").text_content() == "",
                "editing retained stale program output")
        await page.locator("#compile").click()
        await expect(app).to_have_attribute("data-phase", "succeeded")
        await expect(app).to_have_attribute("data-result-language", language)
        await expect(page.locator("#compile")).to_be_enabled()
        await expect(page.locator("#cancel")).to_be_disabled()
        require(await page.locator("#source").input_value() == fixture["files"][entrypoint],
                "offline compilation changed the editor source")
        require(await page.locator("#progress").inner_text(), "offline stage progress did not reach the editor")
        async with page.expect_download() as download_event:
            await page.locator("#download").click()
        download = await download_event.value
        require(download.suggested_filename == "program.com", "download filename changed")
        destination = args.output / (label + ".com")
        await download.save_as(destination)
        actual = destination.read_bytes()
        require(actual == references[language]["bytes"], "offline download differs from native: " + label)
        require(int(await app.get_attribute("data-result-bytes")) == len(actual), "displayed artifact size is incorrect")
        report["downloads"].append({"name": label, "status": "passed", "language": language,
            "fixture": fixture["id"], "optimize": 0, "phase": phase,
            "artifact": {"path": destination.name, "bytes": len(actual), "sha256": sha256(destination)},
            "nativeArtifact": references[language]["nativeCell"]["artifact"],
            "nativeByteIdentity": True, "downloadFilename": download.suggested_filename,
            "diagnostics": await page.locator("#diagnostics").inner_text()})
        # Run the same artifact through the real editor, with no HTTP origin or
        # previously warmed runner instance. Keep downloads and executions as
        # separate evidence: byte identity alone is not browser execution.
        await expect(page.locator("#run")).to_be_enabled()
        await page.locator("#stdin").fill("")
        artifact_url = await page.locator("#download").get_attribute("href")
        started = time.monotonic()
        await page.locator("#run").click()
        await expect(app).to_have_attribute("data-run-phase", "succeeded")
        await expect(app).to_have_attribute("data-run-exit-code", "0")
        await expect(app).to_have_attribute("data-phase", "succeeded")
        output = await page.locator("#stdout").text_content()
        error_output = await page.locator("#stderr").text_content()
        steps = int(await app.get_attribute("data-run-steps"))
        require(output.replace("\r\n", "\n") == fixture["expectedOutput"],
                "offline program output differs from the native oracle: " + label)
        require(error_output == "", "offline program emitted unexpected stderr: " + label)
        require(steps > 0, "offline runner did not report executed instructions: " + label)
        require(await app.get_attribute("data-run-error-code") is None,
                "successful offline execution retained a runner error")
        require(await page.locator("#source").input_value() == fixture["files"][entrypoint]
                and await page.locator("#filename").input_value() == entrypoint,
                "offline execution changed the editor source or filename")
        require(await page.locator("#download").is_visible()
                and await page.locator("#download").get_attribute("href") == artifact_url,
                "offline execution invalidated the compiled download")
        await expect(page.locator("#compile")).to_be_enabled()
        await expect(page.locator("#run")).to_be_enabled()
        await expect(page.locator("#cancel")).to_be_disabled()
        report["executions"].append({"name": label, "status": "passed", "language": language,
            "fixture": fixture["id"], "optimize": 0, "phase": phase, "cpu": "8080", "target": "cpm",
            "artifactSha256": sha256(destination), "exitCode": 0, "stdout": output,
            "stderr": error_output, "expectedOutput": fixture["expectedOutput"], "steps": steps,
            "durationMs": round((time.monotonic() - started) * 1000, 3),
            "sourceRetained": True, "downloadRetained": True})
        print(args.browser + " offline " + label
              + ": downloaded native-identical bytes and executed with expected output", flush=True)

    try:
        with tempfile.TemporaryDirectory(prefix="ack-offline-" + args.browser + "-") as profile:
            async with async_playwright() as playwright:
                browser_type = getattr(playwright, args.browser)
                launch = {"headless": True, "accept_downloads": True}
                if args.browser_executable:
                    launch["executable_path"] = str(args.browser_executable)
                context = await browser_type.launch_persistent_context(profile, **launch)
                try:
                    report["engine"] = {"name": args.browser, "version": context.browser.version,
                                        "playwrightVersion": version("playwright")}
                    await attach(context)
                    page = context.pages[0] if context.pages else await context.new_page()
                    await page.goto(origin + PAGE)
                    app = page.locator("#app")
                    await expect(app).to_have_attribute("data-phase", "idle")
                    await expect(app).to_have_attribute("data-offline", "available")
                    await page.evaluate("""async ({name, path, value}) => {
                        const cache = await caches.open(name);
                        await cache.put(new URL(path, location.origin), new Response(value));
                    }""", {"name": SENTINEL_CACHE, "path": SENTINEL_PATH, "value": SENTINEL_TEXT})
                    initial_caches = await cache_inventory(page, origin)
                    require(len(initial_caches) == 1 and initial_caches[0]["name"] == SENTINEL_CACHE,
                            "offline gate did not start with an isolated browser profile")
                    sentinel = initial_caches[0]

                    # Both transport interruption and equal-length corruption
                    # must fail before any complete cache can be advertised.
                    for fault in ("interrupted-body", "corrupt-body"):
                        server.fault_mode = fault
                        request_offset = len(server.requests)
                        await page.locator("#offline-save").click()
                        await expect(app).to_have_attribute("data-offline", "failed",
                                                          timeout=args.install_timeout * 1000)
                        await expect(page.locator("#offline-save")).to_be_enabled()
                        status = await offline_status(page)
                        require(status.get("state") not in ("ready", "update-ready"),
                                fault + " left an apparently ready offline package")
                        require(any(request.get("faultInjected") and request["mode"] == fault
                                    for request in server.requests[request_offset:]),
                                "installation failure did not exercise the intended HTTP fault: " + fault)
                        after_failure = await cache_inventory(page, origin)
                        require(after_failure == initial_caches, "failed installation left partial or changed caches")
                        report["controls"].append({"name": "reject-" + fault, "status": "passed",
                            "asset": CORRUPTED_ASSET, "offlineStatus": status,
                            "displayedError": await page.locator("#offline-status").inner_text()})

                    server.fault_mode = None
                    await page.locator("#offline-save").click()
                    await expect(app).to_have_attribute("data-offline", "ready",
                                                      timeout=args.install_timeout * 1000)
                    status = await offline_status(page)
                    report["cache"] = {"readiness": status}
                    installed = await cache_inventory(page, origin)
                    report["cache"]["installed"] = installed
                    require(status.get("state") == "ready",
                            "successful installation did not report ready: " + json.dumps(status, sort_keys=True))
                    require(status.get("manifestSha256") == sha256(args.package / "manifest.json"),
                            "offline readiness identifies a different package manifest")
                    require(status.get("scope") == origin + PACKAGE, "service worker controls the wrong scope")
                    cache_name = check_cache_inventory(installed, inventory, sentinel)
                    report["cache"].update(name=cache_name, unrelatedCachePreserved=True)
                    report["controls"].append({"name": "complete-install-after-failures", "status": "passed"})
                    # No compilation has yet occurred: the cold test cannot be
                    # satisfied by a warm compiler instance or a previous job.
                    require(not report["workers"]["urls"], "installation unexpectedly started a compiler worker")
                finally:
                    await context.close()  # Terminates the first browser process.

                # Closing the actual listener makes the offline gate independent
                # of Playwright's emulation and the browser HTTP-cache policy.
                await asyncio.to_thread(server.shutdown)
                server.server_close()
                thread.join(timeout=5)
                server_open = False
                require(not thread.is_alive(), "HTTP origin did not stop")
                request_count = len(server.requests)
                probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                try:
                    probe.settimeout(2)
                    port_result = probe.connect_ex(("127.0.0.1", server.server_port))
                finally:
                    probe.close()
                require(port_result != 0, "HTTP origin still accepts connections after shutdown")
                report["network"]["listenerClosed"] = True
                report["network"]["closedListenerConnectResult"] = port_result
                phase = "offline-after-browser-restart"
                # The origin is physically stopped. Do not additionally enable
                # Playwright's offline emulation: WebKit can reject navigation
                # before its persisted service worker runs under that setting.
                # TCP refusal and the uncached-page control below independently
                # establish that these are cached responses, not network data.
                context = await browser_type.launch_persistent_context(profile, **launch)
                try:
                    require(context.browser.version == report["engine"]["version"],
                            "browser engine changed between installation and offline restart")
                    await attach(context)
                    page = context.pages[0] if context.pages else await context.new_page()
                    await page.goto(origin + PAGE)
                    app = page.locator("#app")
                    await expect(app).to_have_attribute("data-phase", "idle")
                    await expect(app).to_have_attribute("data-offline", "ready",
                                                      timeout=args.install_timeout * 1000)
                    require(not await page.locator("#download").is_visible(), "restarted page exposed a stale download")
                    report["network"]["offlineModeTested"] = True
                    report["network"]["browserProcessRestarted"] = True
                    report["controls"].append({"name": "cold-offline-page-startup", "status": "passed"})

                    control_page = await context.new_page()
                    try:
                        try:
                            await control_page.goto(origin + "/uncached-offline-control", timeout=5000)
                        except Exception as error:
                            report["controls"].append({"name": "uncached-page-unavailable", "status": "passed",
                                                       "observedError": str(error)})
                        else:
                            raise RuntimeError("an uncached page loaded from the stopped HTTP origin")
                    finally:
                        await control_page.close()

                    for language in LANGUAGES:
                        await compile_download(page, language, language + "-cold-offline")

                    # Cancel through the actual UI after the C frontend's start
                    # event, which avoids a race against its normal short run.
                    fixture = references["c"]["fixture"]
                    await page.locator("#language").select_option("c")
                    await page.locator("#filename").fill(fixture["entrypoints"][0])
                    await page.locator("#source").fill(fixture["files"][fixture["entrypoints"][0]])
                    await page.evaluate("""() => {
                        globalThis.__ackOfflineCancelled = false;
                        const progress = document.querySelector('#progress');
                        const observer = new MutationObserver(() => {
                            if (progress.textContent === 'start: /ack/lib/ack/em_cemcom.ansi') {
                                observer.disconnect();
                                globalThis.__ackOfflineCancelled = true;
                                document.querySelector('#cancel').click();
                            }
                        });
                        observer.observe(progress, {childList: true, characterData: true, subtree: true});
                    }""")
                    started = time.monotonic()
                    await page.locator("#compile").click()
                    await expect(app).to_have_attribute("data-phase", "cancelled")
                    await expect(app).to_have_attribute("data-error-code", "ABORTED")
                    require(await page.evaluate("globalThis.__ackOfflineCancelled === true"),
                            "offline cancellation did not reach the C frontend")
                    require(not await page.locator("#download").is_visible(), "cancelled offline job exposed a download")
                    report["controls"].append({"name": "offline-frontend-cancellation", "status": "passed",
                                               "durationMs": round((time.monotonic() - started) * 1000, 3)})
                    await compile_download(page, "c", "offline-recovery-after-cancellation")

                    invalid = '#error OFFLINE_DIAGNOSTIC_<img src=ack-injected onerror=globalThis.__ackInjected=1>\n'
                    await page.locator("#source").fill(invalid)
                    await page.locator("#compile").click()
                    await expect(app).to_have_attribute("data-phase", "failed")
                    await expect(app).to_have_attribute("data-error-code", "COMPILE_FAILED")
                    diagnostics = await page.locator("#diagnostics").inner_text()
                    require("OFFLINE_DIAGNOSTIC_<img" in diagnostics, "offline compiler diagnostic was not shown literally")
                    require(await page.locator("#diagnostics img").count() == 0
                            and await page.evaluate("globalThis.__ackInjected === undefined"),
                            "offline diagnostic text was interpreted as executable markup")
                    require(not await page.locator("#download").is_visible(), "failed offline job exposed a stale download")
                    report["controls"].append({"name": "offline-diagnostics-as-text", "status": "passed",
                                               "diagnostics": diagnostics})
                    await compile_download(page, "pascal", "offline-recovery-after-diagnostics")

                    await page.reload()
                    await expect(app).to_have_attribute("data-phase", "idle")
                    await expect(app).to_have_attribute("data-offline", "ready")
                    require(not await page.locator("#download").is_visible(), "offline reload retained a stale Blob link")
                    await compile_download(page, "modula2", "offline-reloaded-page")
                    report["controls"].append({"name": "offline-reload-and-compile", "status": "passed"})

                    final_caches = await cache_inventory(page, origin)
                    check_cache_inventory(final_caches, inventory, sentinel)
                    require(final_caches == installed, "compiling, executing or reloading changed the cached compiler package")
                    report["cache"]["afterCompilation"] = final_caches
                    report["controls"].append({"name": "source-and-results-not-cached", "status": "passed"})
                    require(len(server.requests) == request_count, "offline phase reached the stopped HTTP origin")
                    report["network"]["serverRequestsAfterShutdown"] = len(server.requests) - request_count
                    require(not report["network"]["forbiddenRequests"], "browser requested non-package data or uploaded input")
                    require(not report["pageErrors"], "offline editor raised an unhandled JavaScript error")
                    require(len(report["executions"]) == len(report["downloads"]) == len(LANGUAGES) + 3,
                            "offline gate must execute every language example and the three recovery downloads")
                    workers = report["workers"]["urls"]
                    compiler_workers = [item for item in workers if item["url"] == PACKAGE + "worker.mjs"]
                    runner_workers = [item for item in workers if item["url"] == PACKAGE + "cpm-worker.mjs"]
                    require(len(compiler_workers) >= len(LANGUAGES) + 5 and len(runner_workers) >= len(LANGUAGES) + 3
                            and len(compiler_workers) + len(runner_workers) == len(workers)
                            and all(item["phase"] == phase for item in workers),
                            "offline jobs did not use isolated workers from the nested package path")
                    report["workers"]["count"] = len(workers)
                    report["workers"]["compilerCount"] = len(compiler_workers)
                    report["workers"]["runnerCount"] = len(runner_workers)
                finally:
                    await context.close()
    finally:
        if server_open:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, default=ROOT / ".obj/wasm/package")
    parser.add_argument("--cases", type=Path, default=ROOT / ".obj/wasm/check/cases.json")
    parser.add_argument("--oracle-report", type=Path, default=ROOT / ".obj/wasm/check/qualification.json")
    parser.add_argument("--output", type=Path, help="default: .obj/wasm/offline/<browser>")
    parser.add_argument("--browser", choices=("chromium", "firefox", "webkit"), default="chromium")
    parser.add_argument("--browser-executable", type=Path)
    parser.add_argument("--timeout", type=float, default=30, help="timeout per UI operation, in seconds")
    parser.add_argument("--install-timeout", type=float, default=120, help="timeout per cache installation, in seconds")
    args = parser.parse_args()
    if not 0 < args.timeout <= 300 or not 0 < args.install_timeout <= 300:
        parser.error("timeouts must be positive and no greater than 300 seconds")
    if args.output is None:
        args.output = ROOT / ".obj/wasm/offline" / args.browser
    for attribute in ("package", "cases", "oracle_report", "output"):
        setattr(args, attribute, getattr(args, attribute).resolve())
    if args.browser_executable:
        args.browser_executable = args.browser_executable.resolve()
    report_path = args.output / "qualification.json"
    if report_path in (args.oracle_report, args.cases) or args.output.is_relative_to(args.package):
        parser.error("--output must be separate from the oracle report, cases and compiler package")
    args.output.mkdir(parents=True, exist_ok=True)
    report = {"schemaVersion": 1, "status": "running", "target": "cpm", "format": "COM",
              "engine": {"name": args.browser}, "languages": list(LANGUAGES), "optimization": 0,
              "pagePath": PAGE, "packagePath": PACKAGE, "downloads": [], "executions": [], "controls": [],
              "network": {"policy": "Only local GET requests; HTTP no-store; stopped origin and fresh browser",
                          "offlineEnforcement": "Closed HTTP listener, refused TCP probe, failed uncached navigation, blocked external requests",
                          "playwrightOfflineEmulation": False,
                          "browserRequests": [], "serverRequests": [], "forbiddenRequests": [],
                          "offlineModeTested": False, "listenerClosed": False, "browserProcessRestarted": False},
              "workers": {"count": 0, "urls": []}, "console": [], "pageErrors": [],
              "limitations": ["One single-source fixture per CP/M language at -O0; the API gate separately covers multiple files and -O1",
                              "Browser CP/M runs check UTF-8 console text with CRLF normalization; raw-byte API controls are separate",
                              "A desktop automation engine; mobile devices and embedded webviews untested",
                              "Storage eviction by the browser/OS and real device power loss are not simulated"]}
    report_path.unlink(missing_ok=True)
    try:
        inventory = embedding.package_inventory(args.package)
        references, manifest = embedding.read_oracles(args, inventory)
        harness_paths = [Path(__file__).resolve(), ROOT / "scripts/test-wasm-embedding.py",
                         ROOT / "scripts/brickwright_provenance.py"]
        harness = {str(path.relative_to(ROOT)): sha256(path) for path in harness_paths}
        report.update(package=inventory, compilerSource=manifest["source"], harness=harness,
                      nativeQualification={"path": str(args.oracle_report), "sha256": sha256(args.oracle_report)},
                      cases={"path": str(args.cases), "sha256": sha256(args.cases)})
        embedding.verify_unchanged(args, report, references)
        asyncio.run(qualify(args, references, inventory, report))
        embedding.verify_unchanged(args, report, references)
        report["status"] = "passed"
    except Exception as error:
        report["status"] = "failed"
        report["error"] = str(error)
        raise
    finally:
        report_path.write_text(json.dumps(report, indent=2) + "\n")
    print("Offline qualification: " + str(report_path))


if __name__ == "__main__":
    main()
