#!/usr/bin/env python3
"""Replay native-qualified CP/M programs inside Node and real browser workers.

The oracle must first pass scripts/test-wasm.py for exactly the same package.
All native artifact bytes and independent output expectations are checked again.
Hand-authored 8080 controls cover raw console bytes, disk records, isolation,
nonzero exit, resource limits and worker cancellation through the public API.
"""

import argparse
import asyncio
import base64
from functools import partial
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import threading
import time
from urllib.parse import unquote, urlsplit

from brickwright_provenance import BUILD_PRODUCTS, inventory_hash, sha256, source_metadata


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/wasm"
SOURCE_EXCLUDED = BUILD_PRODUCTS + ("bdos.img",)
HARNESS = ("scripts/test-wasm-cpm.py", "tests/wasm/cpm-contract.mjs", "tests/wasm/cpm-node.mjs")
LANGUAGES = ("c", "pascal", "modula2", "basic", "fortran", "occam")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def b64(value):
    return base64.b64encode(value).decode("ascii")


def unb64(value):
    return base64.b64decode(value, validate=True)


def package_inventory(package):
    files = []
    for path in sorted(package.rglob("*")):
        require(not path.is_symlink(), "package contains a symlink: " + str(path))
        if path.is_file():
            files.append({"path": path.relative_to(package).as_posix(),
                          "bytes": path.stat().st_size, "sha256": sha256(path)})
    require(files, "empty package")
    return {"sha256": inventory_hash(files), "files": files}


def source_identity(source):
    return {"repository": source["repository"], "revision": source["revision"],
            "sourceTreeSha256": source["sha256"], "dirty": source["dirty"],
            "changedPaths": source["changedPaths"], "sourceFileCount": len(source["files"])}


def read_oracles(args, inventory):
    report = json.loads(args.oracle_report.read_text())
    manifest = json.loads((args.package / "manifest.json").read_text())
    require(report.get("status") == "passed", "native/API qualification must pass first")
    require(report.get("package") == inventory, "package differs from native/API qualification")
    require(report.get("buildManifest") == manifest, "manifest differs from native/API qualification")
    require(manifest.get("source") == source_identity(source_metadata(ROOT, excluded_paths=SOURCE_EXCLUDED)),
            "package source differs from the tested checkout")
    require(manifest.get("files") == [item for item in inventory["files"] if item["path"] != "manifest.json"],
            "package assets differ from manifest")
    require(manifest.get("sourceExcludedPaths") == list(SOURCE_EXCLUDED), "source exclusions differ")
    require(manifest.get("runner", {}).get("module") == "cpmemu.mjs"
            and manifest["runner"].get("wasm") == "cpmemu.wasm", "package does not advertise the expected runner")
    native_identity = {"ackSha256": report["nativeAck"]["sha256"], "emuSha256": report["runner"]["sha256"],
                       "toolchainSha256": report["nativeToolchain"]["sha256"],
                       "toolchainFileCount": report["nativeToolchain"]["fileCount"]}
    require(manifest.get("native") == native_identity, "native oracle tool identity differs from package")
    require(args.emu.is_file() and os.access(args.emu, os.X_OK)
            and sha256(args.emu) == native_identity["emuSha256"], "native emulator missing or changed")
    require(sha256(args.cases) == report["hostedCaseInput"]["sha256"], "native fixture input changed")

    # Obtain the established independent expectations from their maintained
    # source, rather than accepting an arbitrary set of successful receipts.
    spec = importlib.util.spec_from_file_location("ack_wasm_oracle", ROOT / "scripts/test-wasm.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fixtures = module.cases()
    require(json.loads(args.cases.read_text()) == fixtures, "native cases differ from current fixtures")
    expectations = {}
    for fixture in fixtures + [module.changed_case()]:
        for optimize in ([0] if fixture["id"] == "changed-source" else [0, 1]):
            expectations[(fixture["id"], optimize)] = fixture
    require(len(expectations) == 37, "review the expected 37-cell native qualification scope")
    cells, seen, artifacts = [], set(), []
    for cell in report["nativeCells"]:
        key = (cell["id"], cell["optimize"])
        require(key in expectations and key not in seen, "unexpected or duplicate native cell: " + repr(key))
        seen.add(key)
        fixture = expectations[key]
        require(cell["language"] == fixture["language"], "native language mismatch")
        require(cell["compile"]["exitCode"] == 0 and not cell["compile"]["timedOut"], "native compile did not pass")
        run = cell["run"]
        require(run["status"] == "passed" and run["exitCode"] == 0 and not run["timedOut"]
                and run["stderr"] == "" and run["expectedOutput"] == fixture["expectedOutput"]
                and run["stdout"].replace("\r\n", "\n") == fixture["expectedOutput"],
                "native execution does not establish independently expected output")
        records = [record for record in report["fixtures"] if record["id"] == fixture["id"]]
        hashes = {name: hashlib.sha256(text.encode()).hexdigest() for name, text in fixture["files"].items()}
        require(len(records) == 1 and records[0]["files"] == hashes
                and records[0]["entrypoints"] == fixture["entrypoints"]
                and records[0]["expectedOutput"] == fixture["expectedOutput"], "native fixture source changed")
        recorded = cell["artifact"]
        path = (args.oracle_report.parent / recorded["path"]).resolve()
        require(path.is_relative_to(args.oracle_report.parent) and path.is_file() and not path.is_symlink(),
                "invalid retained native artifact: " + str(path))
        require(path.stat().st_size == recorded["bytes"] and sha256(path) == recorded["sha256"],
                "retained native artifact changed: " + str(path))
        data = path.read_bytes()
        cells.append({"id": key[0], "optimize": key[1], "language": fixture["language"],
                      "artifactBase64": b64(data), "artifactSha256": recorded["sha256"],
                      "stdoutBase64": b64(run["stdout"].encode()), "expectedOutput": fixture["expectedOutput"]})
        artifacts.append((path, data))
    require(seen == set(expectations), "native qualification omitted required cells")
    return manifest, cells, artifacts


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".mjs": "text/javascript", ".wasm": "application/wasm"}

    def __init__(self, *args, package, case_file, **kwargs):
        self.package, self.case_file = package, case_file
        super().__init__(*args, **kwargs)

    def translate_path(self, path):
        parts = urlsplit(path)
        decoded = unquote(parts.path)
        if parts.query:
            return str(self.case_file.parent / "not-found")
        if decoded == "/cases.json":
            return str(self.case_file)
        for prefix, root in (("/package/", self.package), ("/tests/", FIXTURES)):
            if decoded.startswith(prefix):
                target = (root / decoded[len(prefix):]).resolve()
                if target.is_relative_to(root):
                    return str(target)
        return str(self.case_file.parent / "not-found")

    def do_GET(self):
        if self.path == "/":
            data = b"<!doctype html><meta charset=utf-8><title>ACK CP/M worker qualification</title>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            super().do_GET()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass


async def browser_suite(args, case_file):
    from playwright.async_api import async_playwright

    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, package=args.package, case_file=case_file))
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = "http://127.0.0.1:" + str(server.server_port)
    observation = {"requests": [], "blobModuleImports": [], "externalRequests": [],
                   "console": [], "pageErrors": [], "workers": []}
    try:
        async with async_playwright() as playwright:
            options = {"headless": True}
            if args.executable:
                options["executable_path"] = str(args.executable)
            browser = await getattr(playwright, args.browser).launch(**options)
            try:
                context = await browser.new_context()
                page = await context.new_page()
                page.on("console", lambda message: observation["console"].append({"type": message.type, "text": message.text}))
                page.on("pageerror", lambda error: observation["pageErrors"].append(str(error)))
                page.on("worker", lambda worker: observation["workers"].append(worker.url))

                async def only_local(route):
                    url = route.request.url
                    if url.startswith("blob:" + origin + "/"):
                        # The runner imports its SHA-256-verified ES module
                        # bytes through an origin-bound Blob URL. WebKit routes
                        # that local import; it is not an external HTTP fetch.
                        observation["blobModuleImports"].append(url)
                        await route.continue_()
                    elif not url.startswith(origin + "/"):
                        observation["externalRequests"].append(url)
                        await route.abort()
                    else:
                        observation["requests"].append({"url": url[len(origin):], "method": route.request.method})
                        await route.continue_()

                await context.route("**/*", only_local)
                await page.goto(origin + "/")
                result = await asyncio.wait_for(page.evaluate("""async () => {
                    const {createCpmRunner} = await import('/package/cpm.mjs');
                    const {qualifyCpm} = await import('/tests/cpm-contract.mjs');
                    const cases = await (await fetch('/cases.json')).json();
                    let ticks = 0;
                    const timer = setInterval(() => ticks++, 10);
                    try {
                        const report = await qualifyCpm(createCpmRunner, cases, location.origin + '/package/');
                        report.mainThreadTimerTicks = ticks;
                        return report;
                    } finally { clearInterval(timer); }
                }"""), timeout=args.timeout)
                result["engine"] = {"name": args.browser, "version": browser.version,
                                    "playwrightVersion": version("playwright")}
                result["observations"] = observation
                require(not observation["externalRequests"], "browser attempted external requests")
                require(not observation["pageErrors"], "browser raised page errors")
                require(result["mainThreadTimerTicks"] > 0, "main-thread responsiveness was not observed")
                require(len(observation["workers"]) >= len(result["cells"])
                        and all(url == origin + "/package/cpm-worker.mjs" for url in observation["workers"]),
                        "execution did not use dedicated CP/M module workers")
                await context.close()
                return result
            finally:
                await browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        write_json(args.output / (args.browser + "-observations.json"), observation)


def verify_engine(name, result, cases, output):
    require(result.get("status") == "passed", name + " contract failed: " + json.dumps(result.get("error")))
    expected = {(item["id"], item["optimize"]): item for item in cases}
    seen = set()
    for cell in result["cells"]:
        key = (cell["id"], cell["optimize"])
        require(key in expected and key not in seen, name + " unexpected or duplicate cell")
        seen.add(key)
        oracle = expected[key]
        require(cell["language"] == oracle["language"] and cell["status"] == "passed", name + " cell not passed")
        require(cell["exitCode"] == 0 and unb64(cell["stdoutBase64"]) == unb64(oracle["stdoutBase64"])
                and unb64(cell["stderrBase64"]) == b"" and cell["files"] == {}, name + " output differs from oracle")
        require(isinstance(cell["steps"], int) and 0 < cell["steps"] <= 50000000, "unbounded instruction count")
        retain_output(output / name / (key[0] + "-O" + str(key[1])), cell)
    require(seen == set(expected), name + " omitted required native cells")
    controls = result.get("controls", [])
    require(len(controls) == 64 and len({item["name"] for item in controls}) == 64,
            name + " omitted or duplicated API controls: " + str(len(controls)))
    require(all(item.get("status") == "passed" for item in controls), name + " contains a failed control")
    for control in controls:
        if "result" in control:
            retain_output(output / name / control["name"], control["result"])
        if "input" in control:
            require(control["result"]["stdoutBase64"] == control["expectedStdoutBase64"]
                    and control["result"]["exitCode"] == control["expectedExitCode"]
                    and control["result"]["files"] == control["expectedFiles"], name + " independent control mismatch")
    return result


def retain_output(prefix, result):
    prefix.parent.mkdir(parents=True, exist_ok=True)
    files = []
    for stream in ("stdout", "stderr"):
        path = prefix.with_name(prefix.name + "." + stream + ".bin")
        data = unb64(result[stream + "Base64"])
        path.write_bytes(data)
        files.append({"path": str(path), "bytes": len(data), "sha256": sha256(path)})
    for name, encoded in result.get("files", {}).items():
        require(re.fullmatch(r"[a-z0-9_-]{1,8}(?:\.[a-z0-9_-]{1,3})?", name), "unsafe returned filename")
        path = prefix.with_name(prefix.name + ".files") / name
        path.parent.mkdir(exist_ok=True)
        data = unb64(encoded)
        path.write_bytes(data)
        files.append({"path": str(path), "bytes": len(data), "sha256": sha256(path)})
    result["retainedOutput"] = files


def native_controls(args, result):
    receipts = []
    for control in result["controls"]:
        if "input" not in control:
            continue
        directory = args.output / "native-controls" / control["name"]
        directory.mkdir(parents=True, exist_ok=True)
        for path in directory.iterdir():
            require(path.is_file() and not path.is_symlink(), "unexpected native control directory contents")
            path.unlink()
        supplied = control["input"]
        artifact = directory / "program.com"
        artifact.write_bytes(unb64(supplied["artifactBase64"]))
        for name, encoded in supplied["files"].items():
            require(re.fullmatch(r"[A-Za-z0-9_-]{1,8}(?:\.[A-Za-z0-9_-]{1,3})?", name), "unsafe control filename")
            (directory / name.lower()).write_bytes(unb64(encoded))
        started = time.monotonic()
        process = subprocess.run([str(args.emu), "--", str(artifact), *supplied["args"]], cwd=directory,
                                 input=unb64(supplied["stdinBase64"]), capture_output=True, timeout=10)
        files = {path.name: b64(path.read_bytes()) for path in directory.iterdir() if path != artifact}
        receipt = {"name": control["name"], "artifactSha256": sha256(artifact),
                   "exitCode": process.returncode, "stdoutBase64": b64(process.stdout),
                   "stderrBase64": b64(process.stderr), "files": files,
                   "durationMs": round((time.monotonic() - started) * 1000, 3), "status": "failed"}
        require(process.returncode == control["expectedExitCode"]
                and b64(process.stdout) == control["expectedStdoutBase64"] and process.stderr == b""
                and files == control["expectedFiles"], "native hand-authored control failed: " + json.dumps(receipt))
        receipt["status"] = "passed"
        receipts.append(receipt)
    return receipts


def oracle_negative_controls(cases):
    # Check the same comparator used above rejects a success-shaped wrong result,
    # before any API/browser work can be recorded as qualified.
    fixture = cases[0]
    fake = {"status": "passed", "cells": [{"id": fixture["id"], "language": fixture["language"],
            "optimize": fixture["optimize"], "status": "passed", "exitCode": 0,
            "stdoutBase64": b64(b"wrong output"), "stderrBase64": "", "files": {}, "steps": 1}], "controls": []}
    try:
        verify_engine("negative", fake, cases, Path("unused"))
    except RuntimeError as error:
        require("output differs from oracle" in str(error), "negative control failed for the wrong reason")
        return [{"name": "wrong-output-with-zero-exit", "status": "rejected-as-required", "error": str(error)}]
    raise RuntimeError("output oracle accepted wrong bytes with a zero exit status")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, default=ROOT / ".obj/wasm/extracted")
    parser.add_argument("--cases", type=Path, default=ROOT / ".obj/wasm/check/cases.json")
    parser.add_argument("--oracle-report", type=Path, default=ROOT / ".obj/wasm/check/qualification.json")
    parser.add_argument("--emu", type=Path, default=ROOT / ".obj/wasm/native/plat/cpm/emu/+emu/emu")
    parser.add_argument("--output", type=Path, default=ROOT / ".obj/wasm/cpm-runner")
    parser.add_argument("--node", default="node")
    parser.add_argument("--browser", choices=("chromium", "firefox", "webkit"))
    parser.add_argument("--skip-node", action="store_true", help="Run only the explicitly requested browser engine")
    parser.add_argument("--executable", type=Path, help="Use an explicit executable for the selected browser")
    parser.add_argument("--timeout", type=float, default=240, help="Bound each complete host suite in seconds")
    args = parser.parse_args()
    require(args.timeout > 0 and args.timeout <= 1200, "suite timeout must be positive and at most 1200 seconds")
    require(not args.skip_node or args.browser, "--skip-node requires --browser")
    for key in ("package", "cases", "oracle_report", "emu", "output"):
        setattr(args, key, getattr(args, key).resolve())
    require(not args.output.is_relative_to(args.package), "qualification output must be outside the package")
    args.output.mkdir(parents=True, exist_ok=True)
    report_path = args.output / "qualification.json"
    report_path.unlink(missing_ok=True)
    report = {"schemaVersion": 1, "status": "running", "scope": "8080 CP/M worker execution",
              "host": {"platform": platform.platform(), "python": sys.version}, "engines": {},
              "limitations": ["8080 subset of CP/M, not a Z80 or complete CP/M machine",
                              "Fixed six-language console fixtures do not establish language-wide correctness",
                              "Buffered input, ephemeral files and explicit limits; no interactive terminal or persistent disk",
                              "Desktop Playwright engines do not qualify mobile devices or embedded webviews"]}
    try:
        inventory = package_inventory(args.package)
        manifest, cases, artifacts = read_oracles(args, inventory)
        report.update(package=inventory, compilerSource=manifest["source"], manifestSha256=sha256(args.package / "manifest.json"),
                      nativeQualification={"path": str(args.oracle_report), "sha256": sha256(args.oracle_report)},
                      cases={"path": str(args.cases), "sha256": sha256(args.cases)},
                      nativeEmulator={"path": str(args.emu), "sha256": sha256(args.emu)},
                      harness={name: sha256(ROOT / name) for name in HARNESS})
        report["oracleControls"] = oracle_negative_controls(cases)
        case_file = args.output / "runner-cases.json"
        write_json(case_file, cases)
        report["runnerCasesSha256"] = sha256(case_file)
        if not args.skip_node:
            require(shutil.which(args.node), "Node executable is unavailable")
            node_file = args.output / "node-raw.json"
            node_file.unlink(missing_ok=True)
            process = subprocess.run([args.node, str(FIXTURES / "cpm-node.mjs"), str(args.package), str(case_file), str(node_file)],
                                     cwd=ROOT, capture_output=True, timeout=args.timeout)
            write_json(args.output / "node-process.json", {"exitCode": process.returncode,
                       "stdout": process.stdout.decode(errors="replace"), "stderr": process.stderr.decode(errors="replace")})
            if node_file.is_file():
                report["engines"]["node"] = json.loads(node_file.read_text())
            require(process.returncode == 0 and node_file.is_file(), "Node contract failed: " + str(report["engines"].get("node", process.stderr.decode(errors="replace"))))
            verify_engine("node", report["engines"]["node"], cases, args.output)
        if args.browser:
            result = asyncio.run(browser_suite(args, case_file))
            report["engines"][args.browser] = result
            write_json(args.output / (args.browser + "-raw.json"), result)
            verify_engine(args.browser, result, cases, args.output)
        first_engine = next(iter(report["engines"].values()))
        report["nativeControlComparisons"] = native_controls(args, first_engine)
        require(package_inventory(args.package) == inventory, "package changed during qualification")
        require(source_identity(source_metadata(ROOT, excluded_paths=SOURCE_EXCLUDED)) == manifest["source"],
                "source changed during qualification")
        require(sha256(args.oracle_report) == report["nativeQualification"]["sha256"]
                and sha256(args.cases) == report["cases"]["sha256"]
                and sha256(args.emu) == report["nativeEmulator"]["sha256"]
                and sha256(case_file) == report["runnerCasesSha256"], "qualification inputs changed")
        require(all(sha256(ROOT / name) == digest for name, digest in report["harness"].items()), "harness changed")
        require(all(path.read_bytes() == data for path, data in artifacts), "native artifacts changed")
        controls_per_host = {len(engine["controls"]) for engine in report["engines"].values()}
        require(len(controls_per_host) == 1, "hosts disagree on validated API control count")
        report["summary"] = {"hosts": len(report["engines"]), "nativeCasesPerHost": len(cases),
                             "controlsPerHost": next(iter(controls_per_host)),
                             "nativeControlComparisons": len(report["nativeControlComparisons"])}
        report["status"] = "passed"
    except Exception as error:
        report["status"] = "failed"
        report["error"] = {"name": type(error).__name__, "message": str(error)}
        raise
    finally:
        write_json(report_path, report)
    print("CP/M worker qualification: " + str(report_path))


if __name__ == "__main__":
    main()
