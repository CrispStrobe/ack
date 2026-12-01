#!/usr/bin/env python3
"""Exercise a real ACK editor page, worker cancellation, and downloaded bytes."""

import argparse
import asyncio
from functools import partial
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import version
import json
from pathlib import Path
import re
import threading
import time
from urllib.parse import unquote, urlsplit

from brickwright_provenance import BUILD_PRODUCTS, inventory_hash, sha256, source_metadata


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "wasm"
PAGE = "/demos/ack/editor/index.html"
SCRIPT = "/demos/ack/editor/embedding.mjs"
PACKAGE = "/demos/ack/assets/compiler/"
LANGUAGES = ("c", "pascal", "modula2", "basic", "fortran", "occam")
SOURCE_EXCLUDED = BUILD_PRODUCTS + ("bdos.img",)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def package_inventory(package):
    files = []
    for path in sorted(package.rglob("*")):
        require(not path.is_symlink(), "package contains a symlink: " + str(path))
        if path.is_file():
            files.append({"path": path.relative_to(package).as_posix(),
                          "bytes": path.stat().st_size, "sha256": sha256(path)})
    require(files, "empty compiler package")
    return {"sha256": inventory_hash(files), "files": files}


def source_identity(source):
    return {"repository": source["repository"], "revision": source["revision"],
            "sourceTreeSha256": source["sha256"], "dirty": source["dirty"],
            "changedPaths": source["changedPaths"], "sourceFileCount": len(source["files"])}


def read_oracles(args, inventory):
    report = json.loads(args.oracle_report.read_text())
    require(report.get("status") == "passed", "the native/API qualification must pass first")
    require(report.get("package") == inventory, "package differs from the qualified native/API package")
    manifest = json.loads((args.package / "manifest.json").read_text())
    require(report.get("buildManifest") == manifest, "package manifest differs from the oracle report")
    qualified_source = report["compilerSource"]
    for field, recorded_field in (("repository", "repository"), ("revision", "revision"),
                                  ("sourceTreeSha256", "sha256"), ("dirty", "dirty"),
                                  ("changedPaths", "changedPaths")):
        require(manifest["source"][field] == qualified_source[recorded_field],
                "package source identity differs from native qualification: " + field)
    require(manifest.get("sourceExcludedPaths") == list(SOURCE_EXCLUDED)
            and qualified_source.get("excludedPaths") == list(SOURCE_EXCLUDED),
            "source inventory exclusions differ from native qualification")
    expected_native = {"ackSha256": report["nativeAck"]["sha256"],
                       "emuSha256": report["runner"]["sha256"],
                       "toolchainSha256": report["nativeToolchain"]["sha256"],
                       "toolchainFileCount": report["nativeToolchain"]["fileCount"]}
    require(manifest.get("native") == expected_native, "native oracle identity differs from the package build")
    expected_inventory = [entry for entry in inventory["files"] if entry["path"] != "manifest.json"]
    require(manifest.get("files") == expected_inventory, "package files differ from their manifest")
    inputs = json.loads(args.cases.read_text())
    require(isinstance(inputs, list), "cases.json must contain a fixture list")
    selected = {}
    for fixture in inputs:
        language = fixture.get("language", "c")
        if language in LANGUAGES and language not in selected and len(fixture["files"]) == 1:
            if len(fixture["entrypoints"]) == 1 and fixture["entrypoints"][0] in fixture["files"]:
                selected[language] = fixture
    require(set(selected) == set(LANGUAGES), "one single-source fixture is required for each CP/M language")
    references = {}
    for language in LANGUAGES:
        fixture = selected[language]
        require(re.fullmatch(r"[A-Za-z0-9_.-]+", fixture["id"]), "unsafe fixture id")
        cells = [cell for cell in report["nativeCells"]
                 if cell["id"] == fixture["id"] and cell["optimize"] == 0]
        require(len(cells) == 1, "missing or duplicate native oracle: " + fixture["id"])
        cell = cells[0]
        require(cell.get("language", "c") == language, "native oracle language mismatch")
        require(cell["compile"]["exitCode"] == 0 and not cell["compile"]["timedOut"],
                "native oracle compilation did not succeed")
        require(cell["run"]["status"] == "passed", "native oracle was not output checked")
        require(cell["run"]["expectedOutput"] == fixture["expectedOutput"], "native expected output changed")
        require(cell["run"]["exitCode"] == 0 and not cell["run"]["timedOut"]
                and cell["run"]["stdout"].replace("\r\n", "\n") == fixture["expectedOutput"]
                and cell["run"]["stderr"] == "", "native execution record does not support its pass status")
        records = [record for record in report["fixtures"] if record["id"] == fixture["id"]]
        require(len(records) == 1, "missing or duplicate qualified fixture identity")
        recorded = records[0]
        require(recorded["entrypoints"] == fixture["entrypoints"], "fixture entrypoints changed")
        require(recorded["expectedOutput"] == fixture["expectedOutput"], "qualified fixture output changed")
        hashes = {name: hashlib.sha256(text.encode()).hexdigest() for name, text in fixture["files"].items()}
        require(recorded["files"] == hashes, "fixture source changed after native qualification")
        artifact = (args.oracle_report.parent / cell["artifact"]["path"]).resolve()
        require(artifact.is_relative_to(args.oracle_report.parent), "native oracle path escapes its output directory")
        require(artifact.is_file() and artifact.stat().st_size == cell["artifact"]["bytes"],
                "native oracle is absent or its size changed")
        require(sha256(artifact) == cell["artifact"]["sha256"], "native oracle bytes changed")
        references[language] = {"fixture": fixture, "bytes": artifact.read_bytes(), "nativeCell": cell}
    return references, manifest


def verify_unchanged(args, report, references):
    """Reject changed inputs or retained artifacts before recording success."""
    require(package_inventory(args.package) == report["package"], "compiler package changed during UI qualification")
    require(sha256(args.oracle_report) == report["nativeQualification"]["sha256"]
            and sha256(args.cases) == report["cases"]["sha256"],
            "oracle or fixtures changed during UI qualification")
    require(all(sha256(ROOT / path) == digest for path, digest in report["harness"].items()),
            "editor harness changed during UI qualification")
    require(source_identity(source_metadata(ROOT, excluded_paths=SOURCE_EXCLUDED)) == report["compilerSource"],
            "compiler source differs from its qualified package identity")
    for reference in references.values():
        artifact = (args.oracle_report.parent / reference["nativeCell"]["artifact"]["path"]).resolve()
        require(artifact.is_relative_to(args.oracle_report.parent), "native reference path escaped its output directory")
        require(artifact.read_bytes() == reference["bytes"], "native reference changed during UI qualification")
    for cell in report["downloads"]:
        artifact = args.output / cell["artifact"]["path"]
        require(artifact.stat().st_size == cell["artifact"]["bytes"]
                and sha256(artifact) == cell["artifact"]["sha256"]
                and artifact.read_bytes() == references[cell["language"]]["bytes"],
                "retained download changed during UI qualification: " + cell["name"])


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map,
                      ".mjs": "text/javascript", ".wasm": "application/wasm"}

    def __init__(self, *args, package, **kwargs):
        self.package = package
        super().__init__(*args, **kwargs)

    def translate_path(self, path):
        decoded = unquote(urlsplit(path).path)
        if decoded == PAGE:
            return str(FIXTURES / "embedding.html")
        if decoded == SCRIPT:
            return str(FIXTURES / "embedding.mjs")
        if decoded.startswith(PACKAGE):
            target = (self.package / decoded[len(PACKAGE):]).resolve()
            if target.is_relative_to(self.package):
                return str(target)
        return str(self.package.parent / "embedding-not-found")

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        # Hold a real worker asset request so clicking Cancel is deterministic
        # even when the compiler is faster than browser automation. The core
        # API suite separately tests cancellation after a compiler stage starts.
        if path == PACKAGE + "manifest.json" and not self.server.manifest_gate.is_set():
            self.server.manifest_requested.set()
            self.server.manifest_gate.wait(timeout=10)
        try:
            super().do_GET()
        except (BrokenPipeError, ConnectionResetError):
            pass  # Terminating a worker cancels its outstanding asset request.

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass


async def qualify(args, references, inventory, report):
    from playwright.async_api import async_playwright, expect

    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, package=args.package))
    server.daemon_threads = True
    server.manifest_gate = threading.Event()
    server.manifest_gate.set()
    server.manifest_requested = threading.Event()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = "http://127.0.0.1:" + str(server.server_port)
    allowed = {PAGE, SCRIPT, "/favicon.ico"} | {PACKAGE + item["path"] for item in inventory["files"]}
    requests = report["network"]["requests"]
    forbidden = report["network"]["forbiddenRequests"]
    workers = report["workers"]["urls"]
    page_errors = report["pageErrors"]

    try:
        async with async_playwright() as playwright:
            launch = {"headless": True}
            if args.browser_executable:
                launch["executable_path"] = str(args.browser_executable)
            browser = await getattr(playwright, args.browser).launch(**launch)
            try:
                report["engine"] = {"name": args.browser, "version": browser.version,
                                    "playwrightVersion": version("playwright")}
                context = await browser.new_context(accept_downloads=True)
                context.set_default_timeout(args.timeout * 1000)
                page = await context.new_page()
                page.on("pageerror", lambda error: page_errors.append(str(error)))
                page.on("console", lambda event: report["console"].append({"type": event.type, "text": event.text}))
                page.on("worker", lambda worker: workers.append(worker.url.removeprefix(origin)))

                async def local_assets_only(route):
                    request = route.request
                    url = urlsplit(request.url)
                    body = request.post_data
                    record = {"url": request.url.removeprefix(origin), "method": request.method,
                              "hasBody": body is not None}
                    if request.url.startswith("blob:" + origin + "/"):
                        await route.continue_()
                    elif (request.url.startswith(origin + "/") and url.path in allowed
                          and not url.query and request.method == "GET" and body is None):
                        requests.append(record)
                        await route.continue_()
                    else:
                        forbidden.append(record)
                        await route.abort()

                await context.route("**/*", local_assets_only)
                await page.goto(origin + PAGE)
                app = page.locator("#app")
                await expect(app).to_have_attribute("data-phase", "idle")
                require(not await page.locator("#download").is_visible(), "new page exposed a stale download")

                async def fill(language, source_text=None):
                    fixture = references[language]["fixture"]
                    entrypoint = fixture["entrypoints"][0]
                    await page.locator("#language").select_option(language)
                    await page.locator("#filename").fill(entrypoint)
                    await page.locator("#source").fill(fixture["files"][entrypoint] if source_text is None else source_text)
                    require(not await page.locator("#download").is_visible(), "editing did not invalidate the previous download")
                    return fixture

                async def compile_download(language, label):
                    fixture = await fill(language)
                    await page.locator("#compile").click()
                    # Compilation uses --timeout; cancellation below retains its five-second bound.
                    await expect(app).to_have_attribute("data-phase", "succeeded", timeout=args.timeout * 1000)
                    await expect(app).to_have_attribute("data-result-language", language)
                    await expect(page.locator("#compile")).to_be_enabled()
                    await expect(page.locator("#cancel")).to_be_disabled()
                    require(await page.locator("#source").input_value() == fixture["files"][fixture["entrypoints"][0]],
                            "compilation changed the editor source")
                    require(await page.locator("#progress").inner_text(), "no compiler stage progress reached the editor")
                    async with page.expect_download() as download_event:
                        await page.locator("#download").click()
                    download = await download_event.value
                    require(download.suggested_filename == "program.com", "download filename changed")
                    destination = args.output / (label + ".com")
                    await download.save_as(destination)
                    actual = destination.read_bytes()
                    require(actual == references[language]["bytes"], "download differs from native: " + label)
                    require(int(await app.get_attribute("data-result-bytes")) == len(actual), "displayed artifact size is incorrect")
                    cell = {"name": label, "status": "passed", "language": language,
                            "fixture": fixture["id"], "optimize": 0,
                            "artifact": {"path": destination.name, "bytes": len(actual), "sha256": sha256(destination)},
                            "nativeArtifact": references[language]["nativeCell"]["artifact"],
                            "nativeByteIdentity": True, "downloadFilename": download.suggested_filename,
                            "diagnostics": await page.locator("#diagnostics").inner_text()}
                    report["downloads"].append(cell)
                    print(args.browser + " UI " + label + ": downloaded native-identical bytes", flush=True)

                for language in LANGUAGES:
                    await compile_download(language, language + "-editor")

                await fill("c")
                server.manifest_requested.clear()
                server.manifest_gate.clear()
                try:
                    await page.locator("#compile").click()
                    await expect(app).to_have_attribute("data-phase", "running")
                    await expect(page.locator("#compile")).to_be_disabled()
                    await expect(page.locator("#source")).to_be_disabled()
                    reached = await asyncio.to_thread(server.manifest_requested.wait, min(8, args.timeout))
                    require(reached, "cancellation never reached the worker's manifest load")
                    started = time.monotonic()
                    await page.locator("#cancel").click()
                    await expect(app).to_have_attribute("data-phase", "cancelled")
                    await expect(app).to_have_attribute("data-error-code", "ABORTED")
                    duration = (time.monotonic() - started) * 1000
                    require(duration < 5000, "Cancel did not stop the request within five seconds")
                    require(not await page.locator("#download").is_visible(), "cancelled job exposed a download")
                    report["controls"].append({"name": "cancel-during-worker-load", "status": "passed",
                                               "durationMs": round(duration, 3)})
                finally:
                    server.manifest_gate.set()
                await compile_download("c", "recovery-after-cancellation")

                diagnostic_source = '#error EMBEDDING_DIAGNOSTIC_<img src=ack-injected onerror=globalThis.__ackInjected=1>\n'
                await fill("c", diagnostic_source)
                await page.locator("#compile").click()
                await expect(app).to_have_attribute("data-phase", "failed", timeout=args.timeout * 1000)
                await expect(app).to_have_attribute("data-error-code", "COMPILE_FAILED")
                text = await page.locator("#diagnostics").inner_text()
                require("EMBEDDING_DIAGNOSTIC_<img" in text, "compiler diagnostic marker was not rendered literally")
                require(await page.locator("#diagnostics img").count() == 0, "diagnostic text was interpreted as HTML")
                require(await page.evaluate("globalThis.__ackInjected === undefined"), "diagnostic markup executed")
                require(not await page.locator("#download").is_visible(), "failed job exposed a stale download")
                report["controls"].append({"name": "compiler-diagnostics-as-text", "status": "passed", "diagnostics": text})
                await compile_download("pascal", "recovery-after-diagnostics")

                await page.reload()
                await expect(app).to_have_attribute("data-phase", "idle")
                require(await page.locator("#language").input_value() == "c", "reloaded page retained prior editor state")
                require(not await page.locator("#download").is_visible(), "reloaded page retained a stale Blob link")
                await compile_download("c", "reloaded-page")
                report["controls"].append({"name": "reload-and-compile", "status": "passed"})

                require(not forbidden, "page requested something other than local static assets: " + repr(forbidden))
                require(not page_errors, "page raised an unhandled error: " + repr(page_errors))
                require(len(workers) >= len(LANGUAGES) + 5 and all(url == PACKAGE + "worker.mjs" for url in workers),
                        "editor jobs did not use isolated workers from the nested package path")
                require(any(item["url"].endswith(".wasm") for item in requests), "no compiler Wasm assets were requested")
                report["workers"]["count"] = len(workers)
                report["controls"].append({"name": "nested-local-static-assets", "status": "passed"})
                await context.close()
            finally:
                await browser.close()
    finally:
        server.manifest_gate.set()
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, default=ROOT / ".obj/wasm/package")
    parser.add_argument("--cases", type=Path, default=ROOT / ".obj/wasm/check/cases.json")
    parser.add_argument("--oracle-report", type=Path, default=ROOT / ".obj/wasm/check/qualification.json")
    parser.add_argument("--output", type=Path, help="default: .obj/wasm/embedding/<browser>")
    parser.add_argument("--browser", choices=("chromium", "firefox", "webkit"), default="chromium")
    parser.add_argument("--browser-executable", type=Path, help="optional executable for the selected engine")
    parser.add_argument("--timeout", type=float, default=30, help="timeout for each UI operation, in seconds")
    args = parser.parse_args()
    if not 0 < args.timeout <= 300:
        parser.error("--timeout must be positive and no greater than 300 seconds")
    if args.output is None:
        args.output = ROOT / ".obj/wasm/embedding" / args.browser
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
              "pagePath": PAGE, "packagePath": PACKAGE, "downloads": [], "controls": [],
              "network": {"policy": "GET requests for local static assets only; no source upload",
                          "requests": [], "forbiddenRequests": [], "offlineModeTested": False},
              "workers": {"count": 0, "urls": []}, "console": [], "pageErrors": [],
              "limitations": ["Single-source editor fixtures; the API suite separately covers multiple files",
                              "Generated CP/M programs are not executed in the browser",
                              "No service worker or disconnected/offline cache qualification",
                              "Desktop automation engines; mobile devices and embedded webviews untested"]}
    report_path.unlink(missing_ok=True)
    try:
        inventory = package_inventory(args.package)
        oracle_hash = sha256(args.oracle_report)
        cases_hash = sha256(args.cases)
        references, manifest = read_oracles(args, inventory)
        harness = {str(path.relative_to(ROOT)): sha256(path) for path in
                   (Path(__file__).resolve(), FIXTURES / "embedding.html", FIXTURES / "embedding.mjs")}
        report.update(package=inventory, compilerSource=manifest["source"], harness=harness,
                      nativeQualification={"path": str(args.oracle_report), "sha256": oracle_hash},
                      cases={"path": str(args.cases), "sha256": cases_hash})
        verify_unchanged(args, report, references)
        asyncio.run(qualify(args, references, inventory, report))
        verify_unchanged(args, report, references)
        report["status"] = "passed"
    except Exception as error:
        report["status"] = "failed"
        report["error"] = str(error)
        raise
    finally:
        report_path.write_text(json.dumps(report, indent=2) + "\n")
    print("Embedding qualification: " + str(report_path))


if __name__ == "__main__":
    main()
