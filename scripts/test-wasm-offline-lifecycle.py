#!/usr/bin/env python3
"""Qualify offline cache repair and updates without modifying the input package.

Package A must already have matching native/API qualification. HTTP-only test
variants exercise a broken worker deployment and a valid package B whose sole
asset change is a harmless editor comment. Neither variant rewrites the source
package or claims to qualify another compiler build.
"""

import argparse
import asyncio
from functools import partial
import hashlib
from http.server import ThreadingHTTPServer
import importlib.util
from importlib.metadata import version
import json
from pathlib import Path
import re
import threading
from urllib.parse import urlsplit

from brickwright_provenance import sha256


ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("ack_offline_gate", ROOT / "scripts/test-wasm-offline.py")
offline = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(offline)
embedding = offline.embedding
require = offline.require
PACKAGE, PAGE = offline.PACKAGE, offline.PAGE
HANDOFF = "/offline-lifecycle-handoff"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def variants(package, inventory):
    editor = (package / "editor.mjs").read_bytes() + b"\n/* Synthetic offline lifecycle package B. */\n"
    manifest = json.loads((package / "manifest.json").read_bytes())
    for entry in manifest["files"]:
        if entry["path"] == "editor.mjs":
            entry.update(bytes=len(editor), sha256=digest(editor))
    manifest_bytes = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    overlay = {"editor.mjs": editor, "manifest.json": manifest_bytes}
    files = [{**entry, **({"bytes": len(overlay[entry["path"]]),
                          "sha256": digest(overlay[entry["path"]])}
                         if entry["path"] in overlay else {})}
             for entry in inventory["files"]]
    return overlay, {"files": files, "sha256": embedding.inventory_hash(files)}


class Handler(offline.Handler):
    def do_GET(self):
        path = urlsplit(self.path).path
        name = path[len(PACKAGE):] if path.startswith(PACKAGE) else None
        body, content_type = None, "text/javascript"
        if path == HANDOFF:
            body, content_type = b"<!doctype html><title>Offline lifecycle handoff</title>", "text/html"
        elif self.server.phase == "broken-worker-update" and name == "offline-worker.js":
            body = (self.package / name).read_bytes() + b"\n/* Deliberately inconsistent worker deployment. */\n"
        elif self.server.phase == "package-b-update" and name in self.server.overlay:
            body = self.server.overlay[name]
            if name == "manifest.json":
                content_type = "application/json"
        if body is None:
            return super().do_GET()
        self.server.requests.append({"path": self.path, "method": "GET",
                                     "phase": self.server.phase, "fixtureOverlay": True,
                                     "bytes": len(body), "sha256": digest(body)})
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


async def qualify(args, references, inventory, report):
    from playwright.async_api import async_playwright, expect

    overlay, inventory_b = variants(args.package, inventory)
    version_a = sha256(args.package / "manifest.json")
    version_b = digest(overlay["manifest.json"])
    require(version_a != version_b, "synthetic package B did not change manifest identity")
    report["variants"] = {"a": {"manifestSha256": version_a, "package": inventory},
                          "b": {"manifestSha256": version_b, "package": inventory_b,
                                "changes": "HTTP-only editor comment and its manifest entry; compiler assets unchanged"}}
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, package=args.package))
    server.daemon_threads = True
    server.fault_mode = None
    server.phase = "package-a-install"
    server.overlay = overlay
    server.requests = report["serverRequests"]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = "http://127.0.0.1:" + str(server.server_port)
    report["origin"] = origin

    async def install(page, state):
        states = (state,) if isinstance(state, str) else tuple(state)
        await page.locator("#offline-save").click()
        await expect(page.locator("#app")).to_have_attribute(
            "data-offline", re.compile("^(?:" + "|".join(map(re.escape, states)) + ")$"),
            timeout=args.install_timeout * 1000)
        result = await asyncio.wait_for(offline.offline_status(page), args.install_timeout + 5)
        require(result.get("state") in states, "unexpected offline installation state: " + repr(result))
        return result

    async def compile_c(page, label):
        fixture = references["c"]["fixture"]
        result = await asyncio.wait_for(page.evaluate("""async fixture => {
            const {createCompiler} = await import('./ack.mjs');
            const compiler = createCompiler({baseURL: new URL('./', location.href)});
            try {
                const result = await compiler.compile({language: 'c', files: fixture.files,
                    entrypoints: fixture.entrypoints, output: 'program.com', optimize: 0});
                return {language: result.language, artifact: [...result.artifact]};
            } finally { compiler.dispose(); }
        }""", fixture), args.timeout)
        data = bytes(result["artifact"])
        require(result["language"] == "c" and data == references["c"]["bytes"],
                "lifecycle compilation differs from the native oracle: " + label)
        artifact = args.output / (label + ".com")
        artifact.write_bytes(data)
        report["downloads"].append({"name": label, "status": "passed", "language": "c",
                                    "fixture": fixture["id"], "optimize": 0,
                                    "artifact": {"path": artifact.name, "bytes": len(data), "sha256": digest(data)},
                                    "nativeByteIdentity": True, "transport": "compiler API byte array"})

    try:
        async with async_playwright() as playwright:
            launch = {"headless": True}
            if args.browser_executable:
                launch["executable_path"] = str(args.browser_executable)
            browser = await getattr(playwright, args.browser).launch(**launch)
            try:
                report["engine"] = {"name": args.browser, "version": browser.version,
                                    "playwrightVersion": version("playwright")}
                context = await browser.new_context()
                context.set_default_timeout(args.timeout * 1000)
                context.on("page", lambda page: page.on("pageerror", lambda error: report["pageErrors"].append(str(error))))
                page = await context.new_page()
                await page.goto(origin + PAGE)
                await expect(page.locator("#app")).to_have_attribute("data-offline", "available")
                await page.evaluate("""async ({name, path, value}) => {
                    await (await caches.open(name)).put(new URL(path, location.origin), new Response(value));
                }""", {"name": offline.SENTINEL_CACHE, "path": offline.SENTINEL_PATH,
                        "value": offline.SENTINEL_TEXT})
                initial = await offline.cache_inventory(page, origin)
                require(len(initial) == 1 and initial[0]["name"] == offline.SENTINEL_CACHE,
                        "lifecycle gate did not start with an isolated cache inventory")
                sentinel = initial[0]
                await install(page, "ready")
                await page.reload()
                await expect(page.locator("#app")).to_have_attribute("data-offline-version", version_a)
                require(await page.evaluate("new URL(navigator.serviceWorker.controller.scriptURL).searchParams.get('version')")
                        == version_a, "package A did not control the reloaded page")
                baseline = await offline.cache_inventory(page, origin)
                cache_a = offline.check_cache_inventory(baseline, inventory, sentinel)

                # Browser update() can detect new worker bytes under an unchanged
                # version URL during a partial deployment. Its failed install
                # must not delete the complete cache used by the active worker.
                server.phase = "broken-worker-update"
                request_offset = len(server.requests)
                outcome = await asyncio.wait_for(page.evaluate("""async timeout => {
                    const registration = await navigator.serviceWorker.getRegistration();
                    const previous = registration.active;
                    return new Promise((resolve, reject) => {
                        let candidate;
                        const timer = setTimeout(() => finish(new Error('worker update did not finish')), timeout);
                        const finish = (error, result) => {
                            clearTimeout(timer);
                            registration.removeEventListener('updatefound', observe);
                            candidate?.removeEventListener('statechange', changed);
                            if (error) reject(error); else resolve(result);
                        };
                        const changed = () => {
                            if (['redundant', 'activated', 'installed'].includes(candidate.state))
                                finish(null, {state: candidate.state, scriptURL: candidate.scriptURL,
                                    previousStillActive: registration.active === previous});
                        };
                        const observe = () => {
                            if (candidate || !registration.installing) return;
                            candidate = registration.installing;
                            candidate.addEventListener('statechange', changed);
                            changed();
                        };
                        registration.addEventListener('updatefound', observe);
                        registration.update().then(observe, error => finish(error));
                    });
                }""", args.install_timeout * 1000), args.install_timeout + 5)
                require(outcome["state"] == "redundant" and outcome["previousStillActive"],
                        "inconsistent worker deployment did not fail while retaining the old active worker")
                require(any(request.get("fixtureOverlay") and request["path"] == PACKAGE + "offline-worker.js"
                            for request in server.requests[request_offset:]),
                        "failed update did not exercise worker self-hash validation")
                require((await offline.offline_status(page)).get("state") == "ready",
                        "failed same-version worker update destroyed the active package")
                require(await offline.cache_inventory(page, origin) == baseline,
                        "failed worker update changed the active or unrelated cache")
                report["controls"].append({"name": "failed-same-version-update-preserves-active-cache",
                                            "status": "passed", "workerOutcome": outcome})

                server.phase = "package-a-repair"
                removed = await page.evaluate("""async ({cache, asset}) =>
                    (await caches.open(cache)).delete(new URL(asset, location.href))""",
                    {"cache": cache_a, "asset": offline.CORRUPTED_ASSET})
                require(removed, "repair control did not remove its cached compiler asset")
                damaged = await offline.offline_status(page)
                require(damaged.get("state") == "failed", "missing asset was incorrectly reported ready")
                # Firefox may retain a same-version waiting replacement after
                # reverting the deliberately inconsistent worker response. Its
                # complete A cache is usable by the current A controller too.
                repaired = await install(page, ("ready", "update-ready"))
                require(repaired.get("manifestSha256") == version_a,
                        "same-version repair unexpectedly changed package identity")
                repaired_workers = await page.evaluate("""async () => {
                    const registration = await navigator.serviceWorker.getRegistration();
                    const versionOf = worker => worker
                        ? new URL(worker.scriptURL).searchParams.get('version') : null;
                    return {activeVersion: versionOf(registration.active),
                        waitingVersion: versionOf(registration.waiting),
                        controllerVersion: versionOf(navigator.serviceWorker.controller)};
                }""")
                require(repaired_workers["activeVersion"] == version_a
                        and repaired_workers["controllerVersion"] == version_a
                        and repaired_workers["waitingVersion"] in (None, version_a),
                        "repair changed the active, waiting, or controlling package identity")
                if repaired["state"] == "update-ready":
                    require(repaired_workers["waitingVersion"] == version_a,
                            "repair reported a waiting update without a matching A worker")
                require(await offline.cache_inventory(page, origin) == baseline,
                        "same-version repair did not restore the exact baseline cache")
                report["controls"].append({"name": "missing-active-asset-repaired", "status": "passed",
                                            "asset": offline.CORRUPTED_ASSET, "damagedStatus": damaged,
                                            "repairedStatus": repaired, "workerIdentities": repaired_workers})

                server.phase = "package-b-update"
                waiting = await install(page, "update-ready")
                require(waiting.get("manifestSha256") == version_b, "saved update has the wrong identity")
                require(await page.evaluate("new URL(navigator.serviceWorker.controller.scriptURL).searchParams.get('version')")
                        == version_a, "waiting update replaced the existing page's controller")
                visible_manifest = await page.evaluate("async () => await (await fetch('./manifest.json')).text()")
                require(digest(visible_manifest.encode()) == version_a,
                        "existing page fetched manifest B before natural activation")
                coexist = await offline.cache_inventory(page, origin)
                require([cache for cache in coexist if cache["name"] in (cache_a, offline.SENTINEL_CACHE)] == baseline,
                        "preparing B changed A or an unrelated cache")
                pending = [cache for cache in coexist if cache["name"] not in (cache_a, offline.SENTINEL_CACHE)]
                require(len(pending) == 1 and pending[0]["name"] == cache_a[:-64] + version_b,
                        "waiting update did not create exactly one versioned cache")
                offline.check_cache_inventory([sentinel, pending[0]], inventory_b, sentinel)
                await compile_c(page, "a-while-update-waits")

                # The handoff page shares the origin but is outside the worker's
                # scope. It can observe natural activation without keeping A alive.
                handoff = await context.new_page()
                await handoff.goto(origin + HANDOFF)
                await page.close()
                await handoff.wait_for_function("""async ({scope, version}) => {
                    const registration = await navigator.serviceWorker.getRegistration(scope);
                    return !registration?.waiting && registration?.active?.state === 'activated'
                        && new URL(registration.active.scriptURL).searchParams.get('version') === version;
                }""", arg={"scope": origin + PACKAGE, "version": version_b},
                    timeout=args.install_timeout * 1000)
                await handoff.goto(origin + PAGE)
                await expect(handoff.locator("#app")).to_have_attribute("data-offline", "ready")
                await expect(handoff.locator("#app")).to_have_attribute("data-offline-version", version_b)
                activated = await offline.cache_inventory(handoff, origin)
                offline.check_cache_inventory(activated, inventory_b, sentinel)
                require(not any(cache["name"] == cache_a for cache in activated),
                        "natural activation did not remove the obsolete own cache")
                await compile_c(handoff, "b-after-natural-activation")
                require(await offline.cache_inventory(handoff, origin) == activated,
                        "compilation mutated the retained compiler package")
                require(not report["pageErrors"], "lifecycle checks raised unhandled page errors")
                report["controls"].append({"name": "update-waits-and-activates-naturally",
                                            "status": "passed", "waiting": waiting,
                                            "oldCacheRemoved": True, "unrelatedCachePreserved": True})
                report["cacheInventories"] = {"baselineA": baseline, "waitingAandB": coexist,
                                              "activatedB": activated}
            finally:
                await browser.close()
    finally:
        await asyncio.to_thread(server.shutdown)
        server.server_close()
        thread.join(timeout=5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, default=ROOT / ".obj/wasm/package")
    parser.add_argument("--cases", type=Path, default=ROOT / ".obj/wasm/check/cases.json")
    parser.add_argument("--oracle-report", type=Path, default=ROOT / ".obj/wasm/check/qualification.json")
    parser.add_argument("--output", type=Path, help="default: .obj/wasm/offline-lifecycle/<browser>")
    parser.add_argument("--browser", choices=("chromium", "firefox", "webkit"), default="chromium")
    parser.add_argument("--browser-executable", type=Path)
    parser.add_argument("--timeout", type=float, default=30)
    parser.add_argument("--install-timeout", type=float, default=120)
    args = parser.parse_args()
    if not 0 < args.timeout <= 300 or not 0 < args.install_timeout <= 300:
        parser.error("timeouts must be positive and no greater than 300 seconds")
    if args.output is None:
        args.output = ROOT / ".obj/wasm/offline-lifecycle" / args.browser
    for attribute in ("package", "cases", "oracle_report", "output"):
        setattr(args, attribute, getattr(args, attribute).resolve())
    if args.browser_executable:
        args.browser_executable = args.browser_executable.resolve()
    report_path = args.output / "qualification.json"
    if report_path in (args.oracle_report, args.cases) or args.output.is_relative_to(args.package):
        parser.error("--output must be separate from the oracle report, cases and compiler package")
    args.output.mkdir(parents=True, exist_ok=True)
    report_path.unlink(missing_ok=True)
    report = {"schemaVersion": 1, "status": "running", "controls": [], "downloads": [],
              "serverRequests": [], "pageErrors": [],
              "limitations": ["Synthetic HTTP-only deployment variants; the input package remains immutable",
                              "Lifecycle tests keep the origin online; the separate offline gate proves cold disconnected startup",
                              "C at -O0 checks version continuity; the main API/offline gates qualify all five CP/M languages"]}
    try:
        inventory = embedding.package_inventory(args.package)
        references, manifest = embedding.read_oracles(args, inventory)
        harness_paths = [Path(__file__).resolve(), ROOT / "scripts/test-wasm-offline.py",
                         ROOT / "scripts/test-wasm-embedding.py", ROOT / "scripts/brickwright_provenance.py"]
        report.update(package=inventory, compilerSource=manifest["source"],
                      harness={str(path.relative_to(ROOT)): sha256(path) for path in harness_paths},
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
    print("Offline lifecycle qualification: " + str(report_path))


if __name__ == "__main__":
    main()
