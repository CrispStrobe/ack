#!/usr/bin/env python3
"""Measure one released ACK EM44 package and replay the CrispLib SDK in a disconnected browser."""
import argparse
import base64
import hashlib
import json
import os
import subprocess
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from zipfile import ZipFile

from playwright.sync_api import sync_playwright


NOTICES = {
    "8080-NOTICE.txt", "ACK-Copyright.txt", "Emscripten-LICENSE.txt", "Fortran-NOTICE.txt",
    "compiler-rt-LICENSE.txt", "libcxxabi-LICENSE.txt", "libunwind-LICENSE.txt", "musl-COPYRIGHT.txt",
}
SDK_SHA256 = "e7a027cb7e31ebad43a652f61d7553931f0dfe8ddde744fb866934ad4bb833d8"
STUB = """procedure clcrcstep(var hi, lo: integer; octet: integer; var status: integer);
begin status := 0 end;
procedure clcrcblock(var hi, lo: integer; var bytes: clcrcdata; length: integer; var status: integer);
begin status := 0 end;
"""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def package_inventory(args, directory):
    archive_digest = sha(args.package.read_bytes())
    require(archive_digest == args.sha256, "release archive SHA-256 mismatch")
    with ZipFile(args.package) as archive:
        manifest_data = archive.read("manifest.json")
        manifest = json.loads(manifest_data)
        require(manifest["source"]["revision"] == args.revision and not manifest["source"]["dirty"],
                "unexpected package source")
        records = {item["path"]: item for item in manifest["files"]}
        names = archive.namelist()
        require(len(names) == len(set(names)) and set(names) == set(records) | {"manifest.json"},
                "archive and manifest file sets differ")
        require(NOTICES <= set(records), "missing dependency notice")
        for name in names:
            require(Path(name).name == name and name not in (".", ".."), "invalid archive path")
            data = archive.read(name)
            if name in records:
                item = records[name]
                require((len(data), sha(data)) == (item["bytes"], item["sha256"]), "bad asset: " + name)
            (directory / name).write_bytes(data)
        virtual = {item["path"]: item for item in manifest["filesystemInventory"]}
        filesystem = json.loads(archive.read(manifest["filesystem"]))["files"]
        require(len(filesystem) == len(virtual) == manifest["filesystemFileCount"]
                and {item["path"] for item in filesystem} == set(virtual), "virtual filesystem differs from manifest")
        for item in filesystem:
            data = base64.b64decode(item["data"], validate=True)
            expected = virtual[item["path"]]
            require((len(data), sha(data)) == (expected["bytes"], expected["sha256"]), "bad virtual file: " + item["path"])
        raw = sum(item.file_size for item in archive.infolist())
    return manifest, {
        "revision": args.revision, "zipBytes": args.package.stat().st_size, "zipSha256": archive_digest,
        "uncompressedBytes": raw, "filesIncludingManifest": len(names), "virtualFiles": len(virtual),
        "manifestSha256": sha(manifest_data),
        "notices": [records[name] for name in sorted(NOTICES)],
    }


def sources(sdk_zip):
    require(sha(sdk_zip.read_bytes()) == SDK_SHA256, "unexpected CrispLib SDK archive")
    with ZipFile(sdk_zip) as sdk:
        source = sdk.read("checksum.p").decode()
        body = sdk.read("pascal/core/crc16.p.inc").decode().rstrip("\n")
        meta = json.loads(sdk.read("abi/pascal/crc16-em44.json"))
        require(sha(source.encode()) == meta["sourceSha256"], "SDK source differs from ABI record")
        require(source.count(body) == source.count("123456789") == 1, "unexpected editable source")
    return {
        "minimal": ("program minimal(output); begin end.\n", ""),
        "stub": (source.replace(body, STUB), "65535\n"),
        "original": (source, "10673\n"),
        "edited": (source.replace("123456789", "123456788"), "14736\n"),
    }


def native_oracles(sdk, work, cases):
    driver = sdk / "bin/ack"
    interpreter = sdk / "lib/ack/em_int"
    options = dict(cwd=work, env={**os.environ, "ACKDIR": str(sdk)}, capture_output=True, check=True, timeout=30)
    arguments = ["-mem44", "-O1", "main.p", "-o", "program.out"]
    rows = {}
    for name, (source, expected) in cases.items():
        (work / "main.p").write_text(source, encoding="utf-8")
        subprocess.run([driver, *arguments], **options)
        artifact = (work / "program.out").read_bytes()
        run = subprocess.run([interpreter, "program.out"], **options)
        require((run.stdout.decode(), run.stderr) == (expected, b""), "native output mismatch: " + name)
        rows[name] = {"sourceSha256": sha(source.encode()), "artifactSha256": sha(artifact),
                      "bytes": len(artifact), "stdout": expected, "stderr": "", "exitCode": run.returncode}
    return rows, {"driverSha256": sha(driver.read_bytes()), "runnerSha256": sha(interpreter.read_bytes()),
                  "arguments": arguments}


class Handler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass


INSTALL = """async () => {
    const {installOfflineCompiler} = await import('./offline.mjs');
    try {return await installOfflineCompiler({baseURL: new URL('./', location.href)});}
    catch (error) {return {code: error.code, message: error.message};}
}"""

RUN = """async cases => {
    const baseURL = new URL('./', location.href);
    const {createCompiler} = await import('./ack.mjs');
    const {createEmRunner} = await import('./em.mjs');
    const compiler = createCompiler({baseURL}), runner = createEmRunner({baseURL});
    const rows = {};
    try {
        for (const [name, source] of Object.entries(cases)) {
            const build = await compiler.compile({language: 'pascal', target: 'em44', optimize: 1,
                entrypoints: ['main.p'], output: 'program.out', files: {'main.p': source}});
            const run = await runner.run({artifact: build.artifact});
            const hash = await crypto.subtle.digest('SHA-256', build.artifact);
            rows[name] = {artifactSha256: Array.from(new Uint8Array(hash), x => x.toString(16).padStart(2, '0')).join(''),
                bytes: build.artifact.byteLength, stdout: new TextDecoder().decode(run.stdout),
                stderr: new TextDecoder().decode(run.stderr), exitCode: run.exitCode, model: run.model,
                stages: build.stages.map(s => s.program), link: build.stages.at(-1).args,
                runner: run.runner};
        }
        return rows;
    } finally { compiler.dispose(); runner.dispose(); }
}"""


def browser_replay(directory, profile, executable, cases):
    options = {"executable_path": executable, "headless": True}
    with sync_playwright() as playwright:
        with ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=directory)) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            url = f"http://127.0.0.1:{server.server_port}/index.html"
            try:
                # A distinct browser profile must reject an incomplete installation before any good cache exists.
                asset = directory / "stage-em-int.wasm"
                withheld = directory.parent / asset.name
                asset.rename(withheld)
                try:
                    with playwright.chromium.launch(**options) as browser:
                        page = browser.new_page()
                        page.goto(url)
                        refusal = page.evaluate(INSTALL)
                        require(refusal.get("code") == "OFFLINE_INSTALL_FAILED"
                                and asset.name in refusal["message"], "missing runner must refuse installation")
                finally:
                    withheld.rename(asset)
                context = playwright.chromium.launch_persistent_context(profile, **options)
                try:
                    page = context.new_page()
                    page.goto(url)
                    require(not page.evaluate("caches.keys()"), "expected empty package cache")
                    installed = page.evaluate(INSTALL)
                    require(installed.get("state") == "ready", f"release did not install: {installed}")
                finally:
                    context.close()
            finally:
                server.shutdown()
                thread.join()
        # The listener and installing browser process have both exited. Only the persisted package is available.
        context = playwright.chromium.launch_persistent_context(profile, **options)
        try:
            context.set_offline(True)
            page = context.new_page()
            page.goto(url)
            require(page.evaluate("!!navigator.serviceWorker.controller"), "offline page has no controller")
            require(page.evaluate("fetch('./absent-control').then(r => !r.ok, () => true)"),
                    "uncached offline control unexpectedly succeeded")
            rows = page.evaluate(RUN, {name: source for name, (source, _) in cases.items()})
            session = context.new_cdp_session(page)
            try:
                version = session.send("Browser.getVersion")["product"].split("/", 1)[1]
            finally:
                session.detach()
            host = {"engine": "Chromium", "version": version,
                    "freshCacheAtInstall": True, "processRestartedWithListenerClosed": True,
                    "offlineAtExecution": True, "missingRunnerRefusal": refusal}
        finally:
            context.close()
    return rows, host


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path, help="released ack-wasm.zip")
    parser.add_argument("sdk", type=Path, help="matching extracted native ACK SDK root")
    parser.add_argument("crisplib", type=Path, help="standalone CrispLib EM44 SDK zip")
    parser.add_argument("output", type=Path)
    parser.add_argument("--sha256", required=True, help="published ACK archive digest")
    parser.add_argument("--revision", required=True, help="full expected ACK source revision")
    parser.add_argument("--executable", help="installed Chromium executable")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="ack-em44-size-") as temporary:
        work = Path(temporary)
        directory = work / "package"
        directory.mkdir()
        manifest, package = package_inventory(args, directory)
        cases = sources(args.crisplib)
        native, reference = native_oracles(args.sdk.resolve(), work, cases)
        browser, host = browser_replay(directory, work / "profile", args.executable, cases)
    for name, row in native.items():
        replay = browser[name]
        require(all(replay[key] == row[key] for key in ("artifactSha256", "bytes", "stdout", "stderr", "exitCode"))
                and replay["model"] == "em44", "browser and native disagree: " + name)
    record = browser["original"]
    payload = {item["path"]: item for item in manifest["files"]}
    system = {item["path"]: item for item in manifest["filesystemInventory"]}
    used = set(record["stages"]) | {"/ack/lib/ack/em_int"}
    stage_files = {manifest["stages"][stage][kind] for stage in used for kind in ("module", "wasm")}
    interpreter = manifest["stages"]["/ack/lib/ack/em_int"]
    require(record["runner"] == {kind + "Sha256": payload[interpreter[kind]]["sha256"]
                                 for kind in ("module", "wasm")}, "unexpected full EM interpreter")
    runner_bytes = sum(payload[interpreter[kind]]["bytes"] for kind in ("module", "wasm"))
    public_assets = {"ack.mjs", "worker.mjs", "runtime.mjs", "em.mjs", "em-worker.mjs", "em-runtime.mjs",
                     "ack-driver.mjs", "ack-driver.wasm", "filesystem.json",
                     "index.html", "editor.mjs", "offline.mjs", "offline-worker.js"}
    require(all(arg in system for arg in record["link"] if arg.startswith("/ack/")), "unmeasured link input")
    report = {"schemaVersion": 1, "target": "em44", "provider": "standalone-pascal", "package": package,
              "crisplibSdk": {"bytes": args.crisplib.stat().st_size, "sha256": SDK_SHA256}, "native": reference,
              "browser": host, "compileAndRun": native, "requestStages": record["stages"],
              "packageFiles": [payload[name] for name in sorted(public_assets | stage_files)],
              "linkArguments": record["link"], "linkedInputs": [system[arg] for arg in record["link"] if arg in system],
              "fullInterpreterSha256": record["runner"], "fullInterpreterModuleAndWasmBytes": runner_bytes,
              "providerDeltaVersusStubBytes": native["original"]["bytes"] - native["stub"]["bytes"]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Verified {len(native)} native and offline EM44 runs; report: {args.output}")


if __name__ == "__main__":
    main()
