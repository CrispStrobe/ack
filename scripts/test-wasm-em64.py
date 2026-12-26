#!/usr/bin/env python3
"""Replay native EM64 value fixtures through the public Node/browser runner.

EM22 and EM44 execute in fresh workers. EM24 is verified as an explicit public
API refusal, not counted as Wasm execution. Native EM24 is qualified separately.
The Python Playwright dependency is shared with the existing Wasm workflow.
"""

import argparse
import asyncio
import base64
from functools import partial
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
import subprocess
import threading
from urllib.parse import unquote, urlsplit

from brickwright_provenance import BUILD_PRODUCTS, source_metadata

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / "tests/wasm/em64-values.mjs"
FATAL_DIAGNOSTICS = {"Illegal odd or zero argument", "Illegal instruction", "Divide by 0", "Integer overflow", "Conversion error"}
FRA_WARNING = b"Returned function result may be garbled"
FLOAT_WARNING = b"Local float expected"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def expected_core_dump(item):
    # These fixtures intentionally reach fatal(), which writes int.core.
    # This is an explicit fixture contract, not permission to ignore files
    # whenever a program fails or emits a warning.
    expected = (item["expectStatus"] == 1 and not item["expectStderrEmpty"]
                and item.get("expectStderrIncludes") in FATAL_DIAGNOSTICS)
    require(item["expectStderrEmpty"] or expected, "unclassified diagnostic fixture")
    return expected


def expected_ignore_mask(item):
    mask = item.get("expectIgnoreMask", 0)
    require(type(mask) is int and 0 <= mask <= 0xffff, "invalid expected ignore mask")
    return mask


def result_area_contract(item, fatal):
    """Successful diagnostic cases expose warnings, fatal refusals expose registers."""
    expected = {}
    if "expectFraWarning" in item:
        require(not fatal and type(item["expectFraWarning"]) is bool, "invalid FRA warning contract")
        expected["expectFraWarning"] = item["expectFraWarning"]
    if "expectFloatWarning" in item:
        require(not fatal and type(item["expectFloatWarning"]) is bool, "invalid floating warning contract")
        expected["expectFloatWarning"] = item["expectFloatWarning"]
    if "expectFraDefined" in item:
        require(fatal and type(item["expectFraDefined"]) is bool, "invalid FRA state contract")
        expected["expectFraDefined"] = item["expectFraDefined"]
    for key, limit in (("expectFraSize", 8), ("expectStackBytes", 0xffffffff)):
        if key in item:
            require(fatal and type(item[key]) is int and 0 <= item[key] <= limit, "invalid " + key)
            expected[key] = item[key]
    return expected


def file_contract(item, oracles):
    expected = {}
    for key in ("inputFilesHex", "expectFilesHex"):
        if key not in item:
            continue
        files = item[key]
        require(isinstance(files, dict) and all(
            re.fullmatch(r"[a-z][a-z0-9-]*\.bin", name)
            and isinstance(value, str) and re.fullmatch(r"(?:[0-9a-f]{2})*", value)
            for name, value in files.items()), "invalid guest byte-file contract")
        expected[key] = files
    if "result.bin" in expected.get("expectFilesHex", {}):
        rows = oracles.get(item["model"] + "-binary-files")
        require(isinstance(rows, list) and rows, "missing EM64 record oracle")
        # Carry decimal strings through JSON. The native fixture independently
        # calculates the output bytes with Python integers.
        expected["inputRecords"] = [{"kind": row["kind"], "decimal": row["decimal"]} for row in rows]
        expected["resultRecords"] = [
            {"kind": row["kind"], "decimal": str(int.from_bytes(
                bytes.fromhex(row["outputHex"]), "little", signed=row["kind"] == "I"))}
            for row in rows]
        require("".join(row["inputHex"] for row in rows) == expected["inputFilesHex"]["records.bin"]
                and "".join(row["outputHex"] for row in rows) == expected["expectFilesHex"]["result.bin"],
                "EM64 record oracle differs from guest file contract")
    return expected


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def source_identity():
    value = source_metadata(ROOT, excluded_paths=BUILD_PRODUCTS + ("bdos.img",))
    return {"repository": value["repository"], "revision": value["revision"],
            "sourceTreeSha256": value["sha256"], "dirty": value["dirty"],
            "changedPaths": value["changedPaths"], "sourceFileCount": len(value["files"])}


def read_inputs(args):
    retained = {}

    def read(path):
        data = path.read_bytes()
        retained[path] = sha256(data)
        return data

    native = json.loads(read(args.native_report))
    require(native.get("status") == "passed", "native EM64 qualification must pass first")
    manifest_bytes = read(args.package / "manifest.json")
    manifest = json.loads(manifest_bytes)
    require(manifest.get("source") == source_identity(), "package source differs from current checkout")
    native_source = native.get("sourceCheckout", {})
    expected_source = manifest["source"]
    require(all(native_source.get(key) == expected_source.get(key)
                for key in ("repository", "revision", "dirty", "changedPaths"))
            and native_source.get("sha256") == expected_source.get("sourceTreeSha256")
            and native_source.get("excludedPaths") == manifest.get("sourceExcludedPaths"),
            "native report source differs from the package")
    require(native.get("sourceAtEnd") == native_source, "native qualification source was not stable")
    stage = manifest.get("stages", {}).get("/ack/lib/ack/em_int")
    require(isinstance(stage, dict), "package does not contain em_int")
    assets = {}
    for name in ("em.mjs", "em-runtime.mjs", "em-worker.mjs", "cpm-runtime.mjs", stage.get("module"), stage.get("wasm")):
        require(isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", name), "invalid runner asset name")
        entries = [item for item in manifest.get("files", []) if item.get("path") == name]
        require(len(entries) == 1, "runner asset missing or duplicated: " + name)
        data = read(args.package / name)
        require(len(data) == entries[0]["bytes"] and sha256(data) == entries[0]["sha256"], "runner asset changed: " + name)
        assets[name] = entries[0]
    package_identity = {"manifestSha256": sha256(manifest_bytes), "source": manifest["source"],
                        "runner": {"moduleSha256": assets[stage["module"]]["sha256"],
                                   "wasmSha256": assets[stage["wasm"]]["sha256"]}}
    fixtures = native.get("runtimeCases")
    require(isinstance(fixtures, list) and fixtures, "missing native runtimeCases")
    cases, names = [], set()
    for item in fixtures:
        require(isinstance(item.get("name"), str) and item["name"] and item["name"] not in names, "invalid/duplicate case name")
        names.add(item["name"])
        require(item.get("model") in ("em22", "em24", "em44")
                and type(item.get("expectStatus")) is int
                and type(item.get("expectStderrEmpty")) is bool
                and isinstance(item.get("expectStdoutHex"), str)
                and re.fullmatch(r"(?:[0-9a-f]{2})*", item["expectStdoutHex"]), "invalid expected result")
        require(isinstance(item.get("image"), str) and not Path(item["image"]).is_absolute(), "invalid retained image path")
        path = (args.native_report.parent / item["image"]).resolve()
        require(path.is_relative_to(args.native_report.parent) and path.is_file(), "image escapes native report directory")
        data = read(path)
        require(item.get("imageSha256") == sha256(data), "retained image differs from the native execution receipt")
        require(16 <= len(data) <= 16 * 1024 * 1024 and data[:2] == b"\xad\x0e", "not an EM load image")
        require(item["model"] == "em%d%d" % (int.from_bytes(data[8:10], "little"), int.from_bytes(data[10:12], "little")),
                "image header differs from declared model")
        case = {key: item[key] for key in ("name", "model", "expectStatus", "expectStdoutHex", "expectStderrEmpty")}
        if "expectStderrIncludes" in item:
            require(isinstance(item["expectStderrIncludes"], str) and item["expectStderrIncludes"], "invalid expected diagnostic")
            case["expectStderrIncludes"] = item["expectStderrIncludes"]
        case["expectCoreDump"] = expected_core_dump(item)
        case["expectIgnoreMask"] = expected_ignore_mask(item)
        case.update(result_area_contract(item, case["expectCoreDump"]))
        case.update(file_contract(item, native.get("oracles", {})))
        case.update(artifactSha256=sha256(data), artifactBase64=base64.b64encode(data).decode("ascii"))
        cases.append(case)
    read(HARNESS)
    read(Path(__file__).resolve())
    return {"package": package_identity, "cases": cases}, retained


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".mjs": "text/javascript", ".wasm": "application/wasm"}

    def __init__(self, *args, package, case_file, **kwargs):
        self.package, self.case_file = package, case_file
        super().__init__(*args, **kwargs)

    def translate_path(self, path):
        parts = urlsplit(path)
        decoded = unquote(parts.path)
        if not parts.query and decoded == "/cases.json":
            return str(self.case_file)
        if not parts.query and decoded == "/harness.mjs":
            return str(HARNESS)
        if not parts.query and decoded.startswith("/package/"):
            target = (self.package / decoded[len("/package/"):]).resolve()
            if target.is_relative_to(self.package):
                return str(target)
        return str(self.case_file.parent / "not-found")

    def do_GET(self):
        if self.path == "/":
            data = b"<!doctype html><meta charset=utf-8><title>EM64 runner qualification</title>"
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
    observation = {"requests": [], "externalRequests": [], "workers": [], "pageErrors": []}
    try:
        async with async_playwright() as playwright:
            executable = os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH") if args.browser == "chromium" else None
            browser = await getattr(playwright, args.browser).launch(headless=True, executable_path=executable)
            try:
                context = await browser.new_context()
                page = await context.new_page()
                page.on("worker", lambda worker: observation["workers"].append(worker.url))
                page.on("pageerror", lambda error: observation["pageErrors"].append(str(error)))

                async def only_local(route):
                    url = route.request.url
                    if url.startswith(origin + "/") or url.startswith("blob:" + origin + "/"):
                        observation["requests"].append(url)
                        await route.continue_()
                    else:
                        observation["externalRequests"].append(url)
                        await route.abort()

                await context.route("**/*", only_local)
                await page.goto(origin + "/")
                result = await asyncio.wait_for(page.evaluate("""async () => {
                    const em = await import('/package/em.mjs');
                    const {qualifyEm64} = await import('/harness.mjs');
                    const payload = await (await fetch('/cases.json')).json();
                    let ticks = 0;
                    const timer = setInterval(() => ticks++, 10);
                    try {
                        const result = await qualifyEm64(em, payload, location.origin + '/package/');
                        result.mainThreadTimerTicks = ticks;
                        return result;
                    } finally { clearInterval(timer); }
                }"""), timeout=args.timeout)
                result["engine"] = {"name": args.browser, "version": browser.version,
                                    "playwrightVersion": version("playwright")}
                result["observations"] = observation
                require(not observation["externalRequests"] and not observation["pageErrors"], "browser attempted external requests or raised page errors")
                require(result.get("mainThreadTimerTicks", 0) > 0, "main-thread responsiveness not observed")
                executed = sum(row.get("executed", False) for row in result.get("cases", []))
                require(len(observation["workers"]) >= executed
                        and all(url == origin + "/package/em-worker.mjs" for url in observation["workers"]),
                        "execution did not use the public EM dedicated worker")
                await context.close()
                return result
            finally:
                await browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        write_json(args.output / (args.browser + "-observations.json"), observation)


def verify_result(result, payload):
    require(result.get("status") == "passed", "runner contract failed: " + json.dumps(result.get("error")))
    records = result.get("cases", [])
    expected = {item["name"]: item for item in payload["cases"]}
    require(len(records) == len(expected) and {row["name"] for row in records} == set(expected), "missing or duplicate host cases")
    for row in records:
        fixture = expected[row["name"]]
        require(row["model"] == fixture["model"] and row["artifactSha256"] == fixture["artifactSha256"], "host case identity changed")
        if fixture["model"] == "em24":
            require(row["status"] == "refused-as-required" and row.get("executed") is False
                    and row.get("code") == "UNSUPPORTED_OPTION", "EM24 was not an explicit API refusal")
        else:
            require(row["status"] == "passed" and row.get("executed") is True
                    and row["exitCode"] == fixture["expectStatus"] and row["stdoutHex"] == fixture["expectStdoutHex"]
                    and (not row["stderrHex"] if fixture["expectStderrEmpty"] else bool(row["stderrHex"])), "host result differs from independent expectation")
            require(row["runner"] == payload["package"]["runner"]
                    and row["manifestSha256"] == payload["package"]["manifestSha256"], "host runner identity changed")
            if "expectStderrIncludes" in fixture:
                require(fixture["expectStderrIncludes"] in bytes.fromhex(row["stderrHex"]).decode(errors="replace"),
                        "host diagnostic differs from the independent expectation")
            if "expectFraWarning" in fixture:
                require((FRA_WARNING in bytes.fromhex(row["messagesHex"])) == fixture["expectFraWarning"],
                        "host FRA warning differs from the independent expectation")
            if "expectFloatWarning" in fixture:
                require((FLOAT_WARNING in bytes.fromhex(row["messagesHex"])) == fixture["expectFloatWarning"],
                        "host floating warning differs from the independent expectation")
            require(row.get("resultRecords") == fixture.get("resultRecords"),
                    "host EM64 decimal records differ from the native oracle")
            files = row.get("filesHex")
            require(isinstance(files, dict), "missing returned-file evidence")
            files = dict(files)
            if fixture["expectCoreDump"]:
                core = files.pop("int.core", None)
                require(isinstance(core, str) and re.fullmatch(r"(?:[0-9a-f]{2})+", core),
                        "missing or invalid returned core evidence")
            require(files == fixture.get("expectFilesHex", {}),
                    "missing, changed or unexpected returned guest file")
    controls = result.get("controls", [])
    expected_controls = {"oracle-rejects-wrong-status-and-bytes",
                         "oracle-rejects-missing-corrupt-or-extra-core-and-wrong-trap",
                         "oracle-rejects-wrong-ignore-mask", "fresh-state-after-interpreter-refusal",
                         "fresh-files-and-repeat-on-one-runner"}
    if any("inputFilesHex" in fixture for fixture in payload["cases"]):
        expected_controls.update(("oracle-rejects-corrupt-binary-files", "fresh-binary-files-on-one-runner"))
    require({row["name"] for row in controls} == expected_controls and len(controls) == len(expected_controls)
            and all(row["status"] == "passed" for row in controls), "missing/failed freshness or negative controls")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--native-report", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--browser", choices=("chromium", "firefox", "webkit"))
    parser.add_argument("--skip-node", action="store_true")
    parser.add_argument("--node", default="node")
    parser.add_argument("--timeout", type=float, default=600)
    args = parser.parse_args()
    require(0 < args.timeout <= 1800 and (not args.skip_node or args.browser), "invalid timeout or skip-node without browser")
    for key in ("package", "native_report", "output"):
        setattr(args, key, getattr(args, key).resolve())
    require(not args.output.is_relative_to(args.package)
            and args.output / "qualification.json" != args.native_report, "output would overwrite qualification inputs")
    args.output.mkdir(parents=True, exist_ok=True)
    report = {"schemaVersion": 1, "status": "failed", "engines": {},
              "scope": "public EM22/EM44 worker execution; EM24 remains explicitly unexecuted"}
    try:
        payload, retained = read_inputs(args)
        report["inputs"] = {str(path): digest for path, digest in retained.items()}
        report["package"] = payload["package"]
        case_file = args.output / "runner-cases.json"
        write_json(case_file, payload)
        if not args.skip_node:
            node_file = args.output / "node-raw.json"
            node_file.unlink(missing_ok=True)
            process = subprocess.run([args.node, str(HARNESS), str(args.package), str(case_file), str(node_file)],
                                     capture_output=True, timeout=args.timeout)
            write_json(args.output / "node-process.json", {"status": process.returncode,
                       "stdout": process.stdout.decode(errors="replace"), "stderr": process.stderr.decode(errors="replace")})
            if node_file.is_file():
                report["engines"]["node"] = json.loads(node_file.read_text())
            require(process.returncode == 0 and node_file.is_file(), "Node runner failed: " + process.stderr.decode(errors="replace"))
            verify_result(report["engines"]["node"], payload)
        if args.browser:
            result = asyncio.run(browser_suite(args, case_file))
            report["engines"][args.browser] = result
            write_json(args.output / (args.browser + "-raw.json"), result)
            verify_result(result, payload)
        require(all(sha256(path.read_bytes()) == digest for path, digest in retained.items()), "qualification inputs changed during execution")
        require(payload["package"]["source"] == source_identity(), "source changed during execution")
        report["summary"] = {name: result["summary"] for name, result in report["engines"].items()}
        report["status"] = "passed"
    except Exception as error:
        report["error"] = {"name": type(error).__name__, "message": str(error)}
        raise
    finally:
        write_json(args.output / "qualification.json", report)
    print("EM64 Node/browser qualification: " + str(args.output / "qualification.json"))


if __name__ == "__main__":
    main()
