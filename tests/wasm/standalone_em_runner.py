#!/usr/bin/env python3
"""Verify a standalone runner ZIP against its parent and execute it after relocation."""
import argparse
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from zipfile import ZipFile

HARNESS = Path(__file__).resolve().with_name("standalone-em-runner.mjs")
ASSETS = {
    "em.mjs", "em-runtime.mjs", "em-worker.mjs", "cpm-runtime.mjs", "cpm.mjs",
    "stage-em-int.mjs", "stage-em-int.wasm", "ACK-Copyright.txt", "Emscripten-LICENSE.txt",
    "musl-COPYRIGHT.txt", "compiler-rt-LICENSE.txt", "libunwind-LICENSE.txt", "libcxxabi-LICENSE.txt",
}
HOSTS = ("node", "chromium", "firefox", "webkit")
WEB_PATH = "app/v1/em/"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def file_sha256(path):
    value = sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def verify_archive(archive, parent):
    names = [*ASSETS, "manifest.json"]
    check(sorted(archive.namelist()) == sorted(names), "unexpected, duplicate or missing runner ZIP entry")
    parent_names = parent.namelist()
    check(all(Path(name).name == name and "\\" not in name and name not in (".", "..")
              for name in parent_names) and len(parent_names) == len(set(parent_names)),
          "expected distinct, flat compiler ZIP entries")
    raw = archive.read("manifest.json")
    origin_raw = parent.read("manifest.json")
    manifest = json.loads(raw)
    origin = json.loads(origin_raw)
    check(manifest["kind"] == "ack-full-em-runner-wasm" and manifest["schemaVersion"] == 1,
          "unexpected package format")
    check(manifest["source"] == origin["source"] and manifest["toolchain"] == origin["toolchain"]
          and manifest["parentManifestSha256"] == digest(origin_raw)
          and manifest["parentArchiveSha256"] == file_sha256(parent.filename), "incorrect parent identity")
    stage = {"module": "stage-em-int.mjs", "wasm": "stage-em-int.wasm"}
    check(manifest["stages"] == {"/ack/lib/ack/em_int": stage}
          and origin["stages"]["/ack/lib/ack/em_int"] == stage, "unexpected linked interpreter")
    spec = {"apiVersion": 1, "runtimeVersion": 1, "imageVersion": 3, "models": ["em22", "em44"],
            "entrypoint": "em.mjs", "factory": "createEmRunner", "profileVersion": 1,
            "instructionBudget": {"option": "instructionLimit", "error": "INSTRUCTION_LIMIT"}}
    check(all(manifest["runner"].get(key) == value for key, value in spec.items()), "wrong runner interface")
    rows = manifest["files"]
    check(sorted(row["path"] for row in rows) == sorted(ASSETS), "unexpected runner file inventory")
    for row in rows:
        name = row["path"]
        data = archive.read(name)
        declared = {"path": name, "bytes": len(data), "sha256": digest(data)}
        check(row == declared and [r for r in origin["files"] if r["path"] == name] == [declared]
              and data == parent.read(name), "changed or misdeclared retained asset " + name)
    return {"manifestSha256": digest(raw), "source": origin["source"],
            "parentArchiveSha256": manifest["parentArchiveSha256"], "parentManifestSha256": digest(origin_raw),
            "moduleSha256": digest(archive.read(stage["module"])), "wasmSha256": digest(archive.read(stage["wasm"]))}


def node(*args):
    proc = subprocess.run(["node", str(HARNESS), *args], capture_output=True, text=True, timeout=180)
    if proc.returncode:
        raise RuntimeError("Node failed: " + proc.stdout[-4096:] + proc.stderr[-4096:])
    return proc.stdout


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".mjs": "text/javascript", ".wasm": "application/wasm"}

    def log_message(self, *args):
        pass


def browser_run(name, web_root, payload):
    from playwright.sync_api import sync_playwright
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(web_root)))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = f"http://127.0.0.1:{server.server_port}/"
    try:
        with sync_playwright() as playwright:
            browser = getattr(playwright, name).launch()
            context = browser.new_context()
            page = context.new_page()
            errors, workers, external = [], [], []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("worker", lambda worker: workers.append(worker.url))

            def route_request(route):
                if route.request.url.startswith((origin, "blob:" + origin)):
                    route.continue_()
                else:
                    external.append(route.request.url)
                    route.abort()

            context.route("**/*", route_request)
            page.goto(origin)
            result = page.evaluate("""async ([base, payload]) => {
                const {qualify} = await import('/harness.mjs');
                return await qualify(base, payload);
            }""", [origin + WEB_PATH, payload])
            check(not errors and not external, f"{name} page errors {errors}, external requests {external}")
            # Two initial guest executions, one deterministic stop, two post-stop executions.
            check(workers == [origin + WEB_PATH + "em-worker.mjs"] * 5, f"unexpected workers in {name}: {workers}")
            result.update(version=browser.version, dedicatedWorkers=len(workers), externalRequests=external)
            context.close()
            browser.close()
            return result
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--parent", required=True, type=Path, help="Compiler package that supplied the interpreter")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--host", choices=HOSTS, action="append", help="Select individual hosts for partial runs")
    args = parser.parse_args()
    hosts = args.host or HOSTS
    check(len(set(hosts)) == len(hosts), "duplicate host")
    args.output.mkdir(parents=True, exist_ok=True)
    report = {"schemaVersion": 1, "status": "failed", "requestedHosts": hosts, "engines": {}}
    try:
        with TemporaryDirectory(prefix="ack-standalone-runner-") as temp:
            root = Path(temp)
            web = root / "site"
            relocated = web / WEB_PATH
            relocated.parent.mkdir(parents=True)
            with ZipFile(args.archive) as runner, ZipFile(args.parent) as parent:
                identity = verify_archive(runner, parent)
                runner.extractall(root / "unpacked")
                parent.extractall(root / "compiler")
            (root / "unpacked").rename(relocated)
            shutil.copyfile(HARNESS, web / "harness.mjs")
            (web / "index.html").write_text("<!doctype html><title>EM runner qualification</title>")
            case_path = root / "fixtures.json"
            node("fixtures", root / "compiler", case_path)
            shutil.rmtree(root / "compiler")
            cases = json.loads(case_path.read_text())
            check([c["model"] for c in cases] == ["em22", "em44"], "missing fixture")
            payload = {**identity, "cases": cases}
            payload_path = root / "payload.json"
            write_json(payload_path, payload)
            report.update(package=identity, archiveSha256=file_sha256(args.archive),
                          cases=[{key: value for key, value in c.items() if key != "image"} for c in cases])
            for host in hosts:
                if host == "node":
                    result = json.loads(node("run", relocated, payload_path))
                else:
                    result = browser_run(host, web, payload)
                report["engines"][host] = result
                print(f"{host} {result['version']}: EM22, EM44, admission, instruction stop and fresh recovery passed",
                      flush=True)
            report["status"] = "passed"
    except Exception as error:
        report["error"] = str(error)
        raise
    finally:
        write_json(args.output / "qualification.json", report)


if __name__ == "__main__":
    main()
