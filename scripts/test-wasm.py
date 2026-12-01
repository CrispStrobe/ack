#!/usr/bin/env python3
"""Qualify six ACK languages in Wasm with native byte and CP/M output oracles."""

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
import platform
import shutil
import subprocess
import sys
import threading
import time
from urllib.parse import unquote, urlsplit

from brickwright_provenance import BUILD_PRODUCTS, inventory_hash, sha256, source_metadata, staged_inventory


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "wasm"
SOURCE_EXCLUDED = BUILD_PRODUCTS + ("bdos.img",)
LANGUAGES = ["c", "pascal", "modula2", "basic", "fortran", "occam"]


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def cases():
    fixtures = [
        {"id": "hello", "language": "c", "files": {"main.c": (FIXTURES / "hello.c").read_text()},
         "entrypoints": ["main.c"], "expectedOutput": "ACK wasm C/CPM\n"},
        {"id": "integers", "language": "c", "files": {"main.c": (FIXTURES / "integers.c").read_text()},
         "entrypoints": ["main.c"], "expectedOutput": "CP/M sum=21 factorial=720 wrap=0\n"},
        {"id": "multiple", "language": "c", "files": {
            path.relative_to(FIXTURES / "multiple").as_posix(): path.read_text()
            for path in sorted((FIXTURES / "multiple").rglob("*")) if path.is_file()},
         "entrypoints": ["main.c", "lib/value.c"], "expectedOutput": "multiple files: 22\n"},
        {"id": "source-path", "language": "c", "files": {
            path.relative_to(FIXTURES / "source-path").as_posix(): path.read_text()
            for path in sorted((FIXTURES / "source-path").rglob("*")) if path.is_file()},
         "entrypoints": ["nested/main.c"],
         "expectedOutput": "source=nested/main.c\nheader=nested/identity.h\n"},
    ]
    for language, basename, entrypoint, expected in [
        ("pascal", "hello.p", "main.p", "ACK wasm Pascal/CPM\n"),
        ("pascal", "integers.p", "main.p", "Pascal sum=127 factorial=720\n"),
        ("pascal", "sets.pas", "main.pas", "Pascal sets and .pas ok\n"),
        ("modula2", "hello.mod", "main.mod", "ACK wasm Modula-2/CPM\n"),
        ("modula2", "integers.mod", "main.mod", "Modula-2 sum=127 factorial=720\n"),
        ("basic", "hello.bas", "main.bas", "ACK wasm BASIC/CPM\n"),
        ("basic", "integers.bas", "main.bas", "BASIC sum= 91 factorial= 720 \n"),
        ("basic", "strings.bas", "main.bas", "ACK wasm BASIC strings ok\n"),
        ("basic", "syntax.bas", "main.bas", "ACK BASIC syntax and EOF ok\n"),
    ]:
        fixtures.append({"id": language + "-" + Path(basename).stem,
                         "language": language,
                         "files": {entrypoint: (FIXTURES / language / basename).read_text()},
                         "entrypoints": [entrypoint], "expectedOutput": expected})
    module_root = FIXTURES / "modula2/multiple"
    fixtures.append({"id": "modula2-multiple", "language": "modula2",
                     "files": {path.name: path.read_text() for path in sorted(module_root.iterdir())
                               if path.is_file()},
                     "entrypoints": ["Values.mod", "main.mod"],
                     "expectedOutput": "Modula-2 modules=23\n"})
    for name, expected in [('hello', 'ACK wasm Fortran\n'),
                           ('integers', 'Fortran sum=  91 product= 720\n')]:
        files = {'main.f': (FIXTURES / 'fortran' / (name + '.f')).read_text()}
        entrypoints = ['main.f']
        if name == 'integers':
            for auxiliary in ('square.f', 'values.inc'):
                files[auxiliary] = (FIXTURES / 'fortran' / auxiliary).read_text()
            entrypoints.append('square.f')
        fixtures.append({'id': 'fortran-' + name, 'language': 'fortran', 'files': files,
                         'entrypoints': entrypoints, 'expectedOutput': expected})
    for name, expected in [('hello', 'ACK\n'), ('channels', '100000\nABCD\n')]:
        fixtures.append({'id': 'occam-' + name, 'language': 'occam',
                         'files': {'main.ocm': (ROOT / 'tests/occam' / (name + '.ocm')).read_text()},
                         'entrypoints': ['main.ocm'], 'expectedOutput': expected})
    return fixtures


def changed_case():
    return {"id": "changed-source", "language": "c", "files": {
        "main.c": '#include <stdio.h>\nint main(void) { puts("ACK fresh instance"); return 0; }\n'},
        "entrypoints": ["main.c"], "expectedOutput": "ACK fresh instance\n"}


def command(command_line, cwd, timeout, env=None):
    start = time.monotonic()
    result = {"command": [str(part) for part in command_line], "timeoutSeconds": timeout}
    try:
        process = subprocess.run(command_line, cwd=cwd, env=env, capture_output=True, timeout=timeout)
        result.update(exitCode=process.returncode, timedOut=False,
                      stdout=process.stdout.decode("utf-8", "replace"),
                      stderr=process.stderr.decode("utf-8", "replace"))
    except subprocess.TimeoutExpired as error:
        result.update(exitCode=None, timedOut=True,
                      stdout=(error.stdout or b"").decode("utf-8", "replace"),
                      stderr=(error.stderr or b"").decode("utf-8", "replace"))
    result["durationMs"] = round((time.monotonic() - start) * 1000, 3)
    return result


def require_success(result, label):
    if result["timedOut"] or result["exitCode"] != 0:
        raise RuntimeError(label + ": " + json.dumps(result))


def package_inventory(package):
    files = []
    for path in sorted(package.rglob("*")):
        if path.is_symlink():
            raise ValueError("Wasm package unexpectedly contains a symlink: " + str(path))
        if path.is_file():
            files.append({"path": path.relative_to(package).as_posix(),
                          "bytes": path.stat().st_size, "sha256": sha256(path)})
    if not files:
        raise ValueError("Wasm package is empty")
    return {"sha256": inventory_hash(files), "files": files}


def validate_provenance(manifest, source, inventory, native):
    expected_source = {"repository": source["repository"], "revision": source["revision"],
                       "sourceTreeSha256": source["sha256"], "dirty": source["dirty"],
                       "changedPaths": source["changedPaths"], "sourceFileCount": len(source["files"])}
    if manifest.get("source") != expected_source:
        raise RuntimeError("stale package: manifest source identity does not match the tested checkout")
    if manifest.get("sourceExcludedPaths") != list(SOURCE_EXCLUDED):
        raise RuntimeError("package source identity uses different source exclusions")
    expected_files = [entry for entry in inventory["files"] if entry["path"] != "manifest.json"]
    if manifest.get("files") != expected_files:
        raise RuntimeError("modified package: manifest inventory does not match the tested bytes")
    if manifest.get("native") != native:
        raise RuntimeError("stale native oracle: native tool identities do not match the package build")


def run_artifact(emu, artifact, expected, timeout):
    result = command([str(emu), str(artifact)], artifact.parent, timeout)
    result["expectedOutput"] = expected
    result["expectedExitCode"] = 0
    # CP/M console newlines are CRLF; no other bytes or whitespace are ignored.
    result["normalizedOutput"] = result["stdout"].replace("\r\n", "\n")
    result["status"] = ("passed" if not result["timedOut"] and result["exitCode"] == 0
                        and result["normalizedOutput"] == expected and result["stderr"] == ""
                        else "failed")
    if result["status"] != "passed":
        raise RuntimeError("CP/M runtime oracle failed: " + json.dumps(result))
    return result


def native_oracles(args, fixtures, report):
    oracle = {}
    for fixture in fixtures + [changed_case()]:
        for optimize in ([0] if fixture["id"] == "changed-source" else [0, 1]):
            cell_dir = args.output / "native" / (fixture["id"] + "-O" + str(optimize))
            cell_dir.mkdir(parents=True, exist_ok=True)
            for name, content in fixture["files"].items():
                destination = cell_dir / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_text(content)
            artifact = cell_dir / "program.com"
            artifact.unlink(missing_ok=True)
            args_list = [str(args.native_ack), "-mcpm", "-O" + str(optimize),
                         "-o", "program.com", *fixture["entrypoints"]]
            environment = dict(os.environ, ACKDIR=str(args.native_ack.parent.parent))
            compiled = command(args_list, cell_dir, args.timeout, environment)
            write_json(cell_dir / "compile.json", compiled)
            require_success(compiled, "native " + fixture["id"])
            if not artifact.is_file() or not artifact.stat().st_size:
                raise RuntimeError("native compiler returned no artifact")
            executed = run_artifact(args.emu, artifact, fixture["expectedOutput"], args.timeout)
            write_json(cell_dir / "execution.json", executed)
            cell = {"id": fixture["id"], "language": fixture["language"], "optimize": optimize,
                    "compile": compiled, "run": executed, "artifact": {
                        "path": artifact.relative_to(args.output).as_posix(),
                        "bytes": artifact.stat().st_size, "sha256": sha256(artifact)}}
            report["nativeCells"].append(cell)
            oracle[(fixture["id"], optimize)] = (artifact.read_bytes(), fixture["expectedOutput"])
            print("native " + fixture["id"] + " -O" + str(optimize) + ": output checked", flush=True)
    return oracle


class HarnessHandler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map,
                      ".mjs": "text/javascript", ".wasm": "application/wasm"}

    def __init__(self, *args, package, case_file, **kwargs):
        self.package = package
        self.case_file = case_file
        super().__init__(*args, **kwargs)

    def translate_path(self, path):
        decoded = unquote(urlsplit(path).path)
        if decoded == "/cases.json":
            return str(self.case_file)
        for prefix, root in (("/package/", self.package), ("/tests/", FIXTURES)):
            if decoded.startswith(prefix):
                destination = (root / decoded[len(prefix):]).resolve()
                if destination.is_relative_to(root):
                    return str(destination)
        return str(self.case_file.parent / "not-found")

    def do_GET(self):
        if self.path == "/":
            payload = b"<!doctype html><meta charset=utf-8><title>ACK Wasm qualification</title>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        else:
            super().do_GET()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass


async def browser_suite(args, case_file):
    from playwright.async_api import async_playwright

    handler = partial(HarnessHandler, package=args.package, case_file=case_file)
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = "http://127.0.0.1:" + str(server.server_port)
    requests = []
    external = []
    console = []
    workers = []
    try:
        async with async_playwright() as playwright:
            options = {"headless": True}
            if args.chromium:
                options["executable_path"] = str(args.chromium)
            browser = await playwright.chromium.launch(**options)
            try:
                context = await browser.new_context()
                page = await context.new_page()
                page.on("console", lambda message: console.append({"type": message.type, "text": message.text}))
                page.on("pageerror", lambda error: console.append({"type": "pageerror", "text": str(error)}))
                page.on("worker", lambda worker: workers.append(worker.url))

                async def local_assets_only(route):
                    url = route.request.url
                    if not url.startswith(origin + "/"):
                        external.append(url)
                        await route.abort()
                    else:
                        requests.append({"url": url[len(origin):], "method": route.request.method})
                        await route.continue_()

                await context.route("**/*", local_assets_only)
                await page.goto(origin + "/")
                report = await asyncio.wait_for(page.evaluate("""async () => {
                    const {createCompiler} = await import('/package/ack.mjs');
                    const {qualify} = await import('/tests/contract.mjs');
                    const fixtures = await (await fetch('/cases.json')).json();
                    let ticks = 0;
                    const timer = setInterval(() => ticks++, 10);
                    try {
                        const result = await qualify(createCompiler, fixtures, location.origin + '/package/');
                        result.mainThreadTimerTicks = ticks;
                        return result;
                    } finally { clearInterval(timer); }
                }"""), timeout=max(120, args.timeout * 30))
                if external:
                    raise RuntimeError("browser attempted an external request: " + repr(external))
                if report["mainThreadTimerTicks"] < 1:
                    raise RuntimeError("browser main-thread responsiveness was not observed")
                if not workers or any(url != origin + "/package/worker.mjs" for url in workers):
                    raise RuntimeError("browser compilation did not use the expected dedicated module workers")
                report["engine"] = {"name": "chromium", "version": browser.version,
                                    "playwrightVersion": version("playwright")}
                report["network"] = {"policy": "only local static assets", "requests": requests,
                                     "externalRequests": external, "offlineModeTested": False}
                report["console"] = console
                report["workers"] = {"count": len(workers), "urls": [url[len(origin):] for url in workers]}
                await context.close()
                return report
            finally:
                await browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        write_json(args.output / "browser-console.json", console)


def validate_engine(name, engine, oracle, args):
    seen = set()
    languages = {fixture["id"]: fixture["language"] for fixture in cases() + [changed_case()]}
    for cell in engine["cells"]:
        key = (cell["id"], cell["optimize"])
        if key not in oracle or key in seen:
            raise RuntimeError(name + " returned an unexpected or duplicate cell: " + repr(key))
        if cell.get("language") != languages[cell["id"]]:
            raise RuntimeError(name + " returned an incorrect source language: " + repr(key))
        seen.add(key)
        reference, expected = oracle[key]
        data = base64.b64decode(cell.pop("artifactBase64"), validate=True)
        output = args.output / name / (cell["id"] + "-O" + str(cell["optimize"]) + ".com")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)
        cell["artifact"] = {"path": output.relative_to(args.output).as_posix(),
                            "bytes": len(data), "sha256": sha256(output)}
        cell["nativeByteIdentity"] = data == reference
        if data != reference:
            raise RuntimeError(name + " output differs from native: " + repr(key))
        cell["run"] = run_artifact(args.emu, output, expected, args.timeout)
        print(name + " " + cell["id"] + " -O" + str(cell["optimize"]) +
              ": native bytes and output checked", flush=True)
    if seen != set(oracle):
        raise RuntimeError(name + " omitted required fixture cells")
    return engine


def verify_retained_artifacts(report, output, expected_cells):
    """Bind the final receipt to the executable bytes still on disk."""
    groups = {"native": report["nativeCells"]}
    groups.update({name: engine["cells"] for name, engine in report["engines"].items()
                   if "cells" in engine})
    inventory = []
    seen = set()
    for name, cells in groups.items():
        if len(cells) != expected_cells:
            raise RuntimeError(name + " retained an incorrect artifact count")
        for cell in cells:
            recorded = cell["artifact"]
            path = output / recorded["path"]
            if recorded["path"] in seen or not path.is_file() or path.is_symlink():
                raise RuntimeError("missing or duplicate retained artifact: " + str(path))
            seen.add(recorded["path"])
            actual = {"path": recorded["path"], "bytes": path.stat().st_size, "sha256": sha256(path)}
            if actual != recorded:
                raise RuntimeError("compiled artifact changed during qualification: " + str(path))
            inventory.append(actual)
    return {"fileCount": len(inventory), "sha256": inventory_hash(sorted(inventory, key=lambda item: item["path"]))}


def negative_oracles(oracle, args):
    """Prove the output and byte-equality gates reject deliberately bad controls."""
    controls = []
    reference, expected = oracle[("hello", 0)]
    native_image = args.output / "native/hello-O0/program.com"
    try:
        run_artifact(args.emu, native_image, expected + "WRONG EXPECTATION\n", args.timeout)
    except RuntimeError as error:
        controls.append({"name": "incorrect-expected-output", "status": "rejected-as-required",
                         "failure": str(error)})
    else:
        raise RuntimeError("runtime output gate accepted an incorrect expectation")
    changed = bytearray(reference)
    changed[-1] ^= 1
    bad = {"cells": [{"id": "hello", "language": "c", "optimize": 0,
                      "artifactBase64": base64.b64encode(changed).decode()}]}
    try:
        validate_engine("negative-artifact-control", bad, oracle, args)
    except RuntimeError as error:
        if "output differs from native" not in str(error):
            raise
        controls.append({"name": "modified-artifact", "status": "rejected-as-required",
                         "referenceSha256": hashlib.sha256(reference).hexdigest(),
                         "modifiedSha256": hashlib.sha256(changed).hexdigest(),
                         "failure": str(error)})
    else:
        raise RuntimeError("artifact equality gate accepted modified bytes")
    write_json(args.output / "negative-controls.json", controls)
    return controls


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, default=ROOT / ".obj/wasm/package")
    parser.add_argument("--native-ack", type=Path, default=ROOT / ".obj/wasm/native/staging/bin/ack")
    parser.add_argument("--emu", type=Path, default=ROOT / ".obj/wasm/native/plat/cpm/emu/+emu/emu")
    parser.add_argument("--output", type=Path, default=ROOT / ".obj/wasm/check")
    parser.add_argument("--node", default="node")
    parser.add_argument("--browser", action="store_true", help="require real headless Chromium qualification")
    parser.add_argument("--chromium", type=Path, help="use a specified Chromium executable with Playwright")
    parser.add_argument("--timeout", type=float, default=30)
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    for attribute in ("package", "native_ack", "emu", "output"):
        setattr(args, attribute, getattr(args, attribute).resolve())
    if args.chromium:
        args.chromium = args.chromium.resolve()
    for executable in (args.native_ack, args.emu):
        if not executable.is_file() or not os.access(executable, os.X_OK):
            parser.error("required executable missing: " + str(executable))
    if not shutil.which(args.node):
        parser.error("Node executable unavailable: " + args.node)
    if not (args.package / "ack.mjs").is_file():
        parser.error("Wasm package has no ack.mjs")
    args.output.mkdir(parents=True, exist_ok=True)
    temporary = args.output / "tmp"
    temporary.mkdir(exist_ok=True)
    os.environ["TMPDIR"] = str(temporary)
    qualification_path = args.output / "qualification.json"
    qualification_path.unlink(missing_ok=True)
    inputs = cases()
    case_file = args.output / "cases.json"
    write_json(case_file, inputs)
    case_identity = {"path": case_file.relative_to(args.output).as_posix(),
                     "bytes": case_file.stat().st_size, "sha256": sha256(case_file)}
    initial_source = source_metadata(ROOT, excluded_paths=SOURCE_EXCLUDED)
    initial_package = package_inventory(args.package)
    manifest = json.loads((args.package / "manifest.json").read_text())
    native_inventory = staged_inventory(args.native_ack.parent.parent)
    native_identity = {"ackSha256": sha256(args.native_ack), "emuSha256": sha256(args.emu),
                       "toolchainSha256": native_inventory["sha256"],
                       "toolchainFileCount": native_inventory["fileCount"]}
    report = {"schemaVersion": 2, "status": "running", "languages": LANGUAGES,
              "target": "cpm", "format": "COM", "optimizations": [0, 1],
              "compilerSource": {key: value for key, value in initial_source.items() if key != "files"},
              "hostedCaseInput": case_identity,
              "package": initial_package, "fixtures": [{"id": fixture["id"], "language": fixture["language"],
                  "entrypoints": fixture["entrypoints"], "expectedOutput": fixture["expectedOutput"],
                  "files": {name: hashlib.sha256(text.encode()).hexdigest()
                            for name, text in fixture["files"].items()}} for fixture in inputs + [changed_case()]],
              "nativeAck": {"path": str(args.native_ack), "sha256": sha256(args.native_ack)},
              "nativeToolchain": native_inventory,
              "buildManifest": manifest,
              "runner": {"path": str(args.emu), "sha256": sha256(args.emu)},
              "host": {"system": platform.platform(), "python": sys.version},
              "nativeCells": [], "engines": {},
              "limits": {"executionTimeoutSeconds": args.timeout,
                         "workerTimeoutMs": 30000, "timedCancellationUpperBoundMs": 10000},
              "limitations": ["C, Pascal, Modula-2 and ACK BASIC integer/string console fixtures; no language-wide conformance claim",
                              "CP/M floating-point execution is outside the qualified subset",
                              "Node and Chromium only; other browsers and mobile webviews untested",
                              "All assets served locally; disconnected/offline cache operation untested",
                              "Target programs execute in the native CP/M emulator, not in the browser"]}
    try:
        validate_provenance(manifest, initial_source, initial_package, native_identity)
        if manifest.get("capabilities", {}).get("targetDetails", {}).get("cpm", {}).get("languages") != LANGUAGES:
            raise RuntimeError("CP/M must advertise exactly the six qualified language routes")
        oracle = native_oracles(args, inputs, report)
        report["oracleControls"] = negative_oracles(oracle, args)
        node_file = args.output / "node-raw.json"
        node_file.unlink(missing_ok=True)
        result = command([args.node, str(FIXTURES / "node.mjs"), str(args.package),
                          str(case_file), str(node_file)], ROOT, max(120, args.timeout * 30))
        write_json(args.output / "node-process.json", result)
        require_success(result, "Node Wasm suite")
        report["engines"]["node"] = validate_engine("node", json.loads(node_file.read_text()), oracle, args)
        if args.browser:
            report["engines"]["chromium"] = validate_engine("chromium",
                asyncio.run(browser_suite(args, case_file)), oracle, args)
        else:
            report["engines"]["chromium"] = {"status": "not-run"}
        final_source = source_metadata(ROOT, excluded_paths=SOURCE_EXCLUDED)
        if (initial_source["revision"], initial_source["sha256"]) != (final_source["revision"], final_source["sha256"]):
            raise RuntimeError("compiler source changed during qualification")
        if package_inventory(args.package) != initial_package:
            raise RuntimeError("Wasm package changed during qualification")
        if staged_inventory(args.native_ack.parent.parent) != native_inventory:
            raise RuntimeError("native toolchain changed during qualification")
        if sha256(args.native_ack) != report["nativeAck"]["sha256"] or sha256(args.emu) != report["runner"]["sha256"]:
            raise RuntimeError("native oracle tools changed during qualification")
        if not case_file.is_file() or case_file.is_symlink() or (
                case_file.stat().st_size, sha256(case_file)) != (case_identity["bytes"], case_identity["sha256"]):
            raise RuntimeError("hosted fixture input changed during qualification")
        report["retainedArtifacts"] = verify_retained_artifacts(report, args.output, len(oracle))
        report["status"] = "passed"
    except Exception as error:
        report["status"] = "failed"
        report["error"] = str(error)
        raise
    finally:
        write_json(qualification_path, report)
    print("Wasm qualification: " + str(qualification_path))


if __name__ == "__main__":
    main()
