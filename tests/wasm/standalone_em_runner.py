#!/usr/bin/env python3
"""Verify a standalone runner ZIP against its parent and execute it after relocation."""
import argparse
import base64
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import selectors
import shutil
import signal
import subprocess
import tarfile
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic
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


def native_deadline(argv, cwd, env):
    ready = b"ready\n"
    mode = argv[-1]
    with subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
        try:
            prefix = bytearray()
            deadline = monotonic() + 10
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                while len(prefix) < len(ready):
                    check(selector.select(max(0, deadline - monotonic())), f"native {mode} guest never became ready")
                    part = os.read(process.stdout.fileno(), len(ready) - len(prefix))
                    check(part, f"native {mode} guest closed stdout before the readiness marker")
                    prefix.extend(part)
            check(prefix == ready, f"native {mode} guest emitted an unexpected readiness marker")
            try:
                process.wait(timeout=0.1)
            except subprocess.TimeoutExpired:
                pass
            else:
                raise ValueError(f"native {mode} guest exited before the deadline")
        finally:
            if process.poll() is None:
                process.kill()
            tail, stderr = process.communicate(timeout=10)
        check(process.returncode == -signal.SIGKILL and not tail and not stderr,
              f"native {mode} guest failed to stop cleanly at the process deadline")
    return {"readyHex": ready.hex(), "termination": "SIGKILL"}


def native_input_controls(binary, image):
    ready = b"ready\n"
    argv = [binary, "-n100000", image.name, "read-byte"]
    cwd = image.parent
    env = {"LANG": "C", "PATH": "/"}
    blocked = native_deadline(argv, cwd, env)

    for stdin, stdout, status in ((b"\xff", ready + b"\xff", 0), (b"", ready, 4)):
        recovered = subprocess.run(argv, cwd=cwd, env=env, input=stdin, capture_output=True, timeout=10)
        check((recovered.returncode, recovered.stdout, recovered.stderr) == (status, stdout, b""),
              "native read after cancellation disagrees with the buffered input or EOF oracle")
    return {**blocked, "instructionLimit": 100000,
            "bufferedInputExit": 0, "eofExit": 4}


def native_file_controls(binary, image, work):
    ready = b"ready\n"
    results = {}

    def execute(name, mode=None, fill=False):
        directory = work / name
        directory.mkdir()
        (directory / "program.out").write_bytes(image.read_bytes())
        if fill:
            for index in range(128):
                (directory / f"input-{index}.bin").touch()
        process = subprocess.run([binary, "--file-limits", "-n100000", "program.out",
                                  *([mode] if mode else [])],
                                 cwd=directory, env={"LANG": "C", "PATH": "/"},
                                 input=b"", capture_output=True, timeout=30)
        check(file_sha256(directory / "program.out") == file_sha256(image),
              "file quota run changed its load image")
        files = {path.name: path for path in directory.iterdir() if path.name != "program.out"}
        return process, files

    for mode, code, surviving in (
        ("file-count", b"FILE_LIMIT", {f"input-{i}.bin": 0 for i in range(128)}),
        ("file-overflow", b"FILE_LIMIT", {"large.bin": 0}),
        ("file-unlinked", b"FILE_LIMIT", {"remaining.bin": 0}),
        ("file-image", b"FILE_PATH", {}),
    ):
        result, files = execute("quota-" + mode, mode, mode == "file-count")
        check(result.returncode == -signal.SIGXCPU and result.stdout == ready
              and b": " + code + b": " in result.stderr,
              f"{mode}: wrong native file quota stop ({result.returncode}, {result.stderr!r})")
        check({name: path.stat().st_size for name, path in files.items()} == surviving,
              f"{mode}: rejected growth changed the surviving files")
        recovered, fresh = execute("quota-recovery-" + mode)
        check((recovered.returncode, recovered.stdout, recovered.stderr, fresh) == (0, ready, b"", {}),
              f"{mode}: file quota affected a fresh native run")
        results[mode] = {"code": code.decode(), "readyHex": ready.hex(), "freshRun": True}

    half = 3 * 1024 * 1024
    for mode, expected in (
        ("file-overwrite", {"large.bin": b"B" + bytes(5 * 1024 * 1024 - 4098) + b"A"}),
        ("file-released", {"remaining.bin": bytes(half - 1) + b"C"}),
        ("file-truncated", {"large.bin": b"", "remaining.bin": bytes(half - 1) + b"C"}),
    ):
        result, files = execute("quota-" + mode, mode)
        check((result.returncode, result.stdout, result.stderr) == (0, ready + b"done\n", b""),
              f"{mode}: native quota rejected valid storage reuse")
        check({name: path.read_bytes() for name, path in files.items()} == expected,
              f"{mode}: native quota changed exact guest bytes")
        results[mode] = {name: {"bytes": len(data), "sha256": digest(data)}
                         for name, data in expected.items()}
    return results


def native_run(archive, work, payload):
    """Execute the very same linked bytes using the standalone Linux tarball."""
    with tarfile.open(archive, "r:gz") as product:
        root = "ack-em-runner/"
        spec = json.load(product.extractfile(root + "RUNNER.json"))
        source = json.load(product.extractfile(root + "SOURCE.json"))
        wasm_source = payload["source"]
        check(wasm_source["dirty"] is False and all(spec[k] == source[k] == wasm_source[k]
              for k in ("repository", "revision")), "native and Wasm runners require the same clean source revision")
        check(spec["host"] == source["host"] == "linux-x86_64" and source["sourceTree"] == spec["sourceTree"]
              and spec["runner"]["entrypoint"] == "bin/em_int", "unexpected native runner metadata")
        member = product.getmember(root + "bin/em_int")
        check(member.isfile(), "native interpreter is not a regular file")
        binary = work / "em_int"
        binary.write_bytes(product.extractfile(member).read())
        binary.chmod(0o755)
    binary_sha = file_sha256(binary)
    check(binary_sha == spec["files"]["bin/em_int"]["sha256"], "changed native interpreter")
    report = {"revision": source["revision"], "sourceTree": source["sourceTree"], "archiveSha256": file_sha256(archive),
              "interpreterSha256": binary_sha, "runs": []}
    for case in payload["cases"]:
        directory = work / ("native-" + case["id"])
        directory.mkdir()
        image = directory / "program.out"
        image.write_bytes(base64.b64decode(case["image"], validate=True))
        check(file_sha256(image) == case["imageSha256"], "fixture image digest mismatch")
        def execute(options):
            return subprocess.run([binary, *options, image.name, *case["args"]], cwd=directory,
                                  env={"LANG": "C", "PATH": "/"}, capture_output=True, input=b"", timeout=30)
        clock_options = [f"-T{case['clockMs']}"] if "clockMs" in case else []
        result = execute(clock_options)
        check((result.returncode, result.stdout, result.stderr) == (case["exitCode"], case["stdout"].encode(), b""),
              f"native {case['id']}: {result.returncode}, {result.stdout!r}, {result.stderr!r}")
        files = {p.name: p.read_bytes().hex() for p in directory.iterdir() if p.name not in ("program.out", "int.mess")}
        check(files == case["filesHex"], f"incorrect {case['id']} native file output")
        report["runs"].append({"id": case["id"], "model": case["model"], "imageSha256": case["imageSha256"],
                               "exitCode": result.returncode, "stdout": result.stdout.decode(), "stderr": "",
                               "files": list(files), "filesHex": files})
        if case["id"] == "em44":
            stop = execute(["-n1"])
            match = re.search(rb"instruction limit of 1 exceeded \(1 executed, next EM PC (\d+)\)\n$", stop.stderr)
            check(stop.returncode == -signal.SIGXCPU and match and not stop.stdout, "incorrect native stop context")
            report["instructionStop"] = {"instructionsExecuted": 1, "nextPC": int(match[1]), "signal": "SIGXCPU"}
        if case["id"] == "stream-io":
            report["spinDeadline"] = native_deadline([binary, image.name, "spin"], directory,
                                                    {"LANG": "C", "PATH": "/"})
            report["blockedInput"] = native_input_controls(binary, image)
            report["fileStorage"] = native_file_controls(binary, image, work)
    return report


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
            # The stream fixture adds eight console runs, four file refusals
            # and their four recovery runs, and three allowed file operations.
            stream_runs = (8 + 4 * 2 + 3) if any(item["id"] == "stream-io" for item in payload["cases"]) else 0
            expected_workers = len(payload["cases"]) + 3 + stream_runs
            check(workers == [origin + WEB_PATH + "em-worker.mjs"] * expected_workers, f"unexpected workers in {name}: {workers}")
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
    parser.add_argument("--native-archive", type=Path, help="Linux standalone runner for same-image and C host-I/O comparison")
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
            node("fixtures-with-host-io" if args.native_archive else "fixtures", root / "compiler", case_path)
            shutil.rmtree(root / "compiler")
            cases = json.loads(case_path.read_text())
            ids = ["em22", "em44"]
            if args.native_archive:
                ids.extend(["host-io", "stream-io", "fixed-clock-em22", "fixed-clock-em44"])
            check([c["id"] for c in cases] == ids, "missing fixture")
            payload = {**identity, "cases": cases}
            payload_path = root / "payload.json"
            write_json(payload_path, payload)
            report.update(package=identity, archiveSha256=file_sha256(args.archive),
                          cases=[{key: value for key, value in c.items() if key != "image"} for c in cases])
            if args.native_archive:
                report["native"] = native_run(args.native_archive, root, payload)
            for host in hosts:
                if host == "node":
                    result = json.loads(node("run", relocated, payload_path))
                else:
                    result = browser_run(host, web, payload)
                if args.native_archive:
                    check(result["runs"][:len(cases)] == report["native"]["runs"], f"{host}: native/hosted results differ")
                    native_stop = report["native"]["instructionStop"]
                    stop = next(row for row in result["controls"] if row["name"] == "instruction-limit")
                    check(all(stop[k] == native_stop[k] for k in ("instructionsExecuted", "nextPC")),
                          f"{host}: native/hosted stop contexts differ")
                    live = next(row for row in result["controls"] if row["name"] == "live-stdout")
                    native_deadline_result = report["native"]["spinDeadline"]
                    native_input = report["native"]["blockedInput"]
                    check(live["hostDeadline"]["readyHex"] == native_deadline_result["readyHex"],
                          f"{host}: native/hosted guest output before the deadline differs")
                    check(all(live[key] == native_input[key] for key in ("bufferedInputExit", "eofExit")),
                          f"{host}: native/hosted guest status after a fresh start differs")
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
