#!/usr/bin/env python3
"""Replay with the published Cowgol ZIP, ACK compiler ZIP and standalone runners."""
import argparse
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
from tempfile import TemporaryDirectory
from threading import Thread
from zipfile import ZipFile
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
COWGOL = "5ce58e2fdeb5c579fc8ee22c49e64ffa4df7f361"
ACK = "175292eb74e96315c3a1f4ee286c06c382ccd584"

def digest(data): return sha256(data).hexdigest()

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ["cowgol", "compiler", "native-runner", "wasm-runner"]:
        cli.add_argument("--" + name, type=Path, required=True)
    args = cli.parse_args()
    if not __debug__:
        raise RuntimeError("Use normal Python (this evidence script checks assertions).")
    expected = (ROOT / "edges.good").read_bytes()
    report = {"cowgolFixtureRevision": COWGOL, "ackSourceRevision": ACK, "hosts": {}}
    paths = vars(args)
    report["archives"] = {k: digest(p.read_bytes()) for k, p in paths.items()}
    # Git blob f4232b46623275ff845ffc7687d7a7d9bc62daeb on the fixture revision.
    assert report["archives"]["cowgol"] == "246c191388a895826580f00549da50f4b551021d26ff756e2996034842114e76"
    pinned_sources = {'edges.test.cow': '7302cee88702493e0d6863f45f72c9ce7c5befd381d16b9adeb5453dafc32b71', 'tests/_framework.coh': '93fb57a6a0f060682fc656be1c66249c96c8ddc2dc7ed779b886481aebd05e6a', 'edges.good': '2e173fd709a1c0978d5490db08d089c5b36ba50f51f84f93480a6359aefc5b2e'}
    for name, sha in pinned_sources.items():
        assert digest((ROOT / name).read_bytes()) == sha
    with TemporaryDirectory(prefix="cowgol-ack-") as tmp:
        tmp = Path(tmp)
        web = tmp / "site"
        for path, subdir in [(args.cowgol, tmp / "cowgol"), (args.compiler, tmp / "ack"), (args.wasm_runner, web / "runner")]:
            with ZipFile(path) as z: z.extractall(subdir)
        cow = json.loads((tmp / "cowgol/manifest.json").read_bytes())
        assert cow["sourceCommit"] == "a5d3f6013aa7fe2cfa1761563de622dad2ce7fa1" and cow["sourceDirty"] is False
        for row in cow["files"]:
            data = (tmp / "cowgol" / row["path"]).read_bytes()
            assert len(data) == row["size"] and digest(data) == row["sha256"]
        report["cowgolCompilerSource"] = cow["sourceCommit"]
        runner = json.loads((web / "runner/manifest.json").read_bytes())
        ack = json.loads((tmp / "ack/manifest.json").read_bytes())
        assert runner["source"] == ack["source"] and ack["source"]["revision"] == ACK
        assert runner["parentArchiveSha256"] == report["archives"]["compiler"]
        with tarfile.open(args.native_runner) as t:
            spec = json.load(t.extractfile("ack-em-runner/RUNNER.json"))
            assert spec["revision"] == ACK and spec["host"] == "linux-x86_64"
            binary = tmp / "em_int"
            binary.write_bytes(t.extractfile("ack-em-runner/bin/em_int").read())
            assert digest(binary.read_bytes()) == spec["files"]["bin/em_int"]["sha256"]
            binary.chmod(0o755)
        def node(mode):
            return json.loads(subprocess.check_output(["node", ROOT / "consumer.mjs", mode, str(tmp), str(ROOT)], timeout=90))
        report["compilerStages"] = node("compile")
        image = ROOT / "edges.em44.out"
        em = ROOT / "edges.e"
        assert em.read_bytes().startswith(b" mes 2,4,4\n")
        assert image.read_bytes()[:2] == b"\xad\x0e" and image.read_bytes()[6:12] == bytes([3,0,4,0,4,0])
        report["files"] = {str(p.relative_to(ROOT)): {"bytes": p.stat().st_size, "sha256": digest(p.read_bytes())}
                           for p in (ROOT / "edges.test.cow", ROOT / "tests/_framework.coh", ROOT / "edges.good", em, image)}
        shutil.rmtree(tmp / "cowgol")
        shutil.rmtree(tmp / "ack")
        guest = tmp / "guest"
        guest.mkdir()
        n = subprocess.run([binary, image], cwd=guest, env={"LANG": "C"}, capture_output=True, timeout=20)
        assert n.returncode == 0 and n.stdout == expected and n.stderr == b""
        assert sorted(p.name for p in guest.iterdir()) == ["int.mess"]
        report["hosts"]["linux-x86_64"] = {"exitCode": n.returncode, "stdout":n.stdout.decode(), "stderr":"", "files":[]}
        report["hosts"]["node"] = node("run")
        shutil.copy(ROOT / "consumer.mjs", web)
        shutil.copy(image, web)
        (web / "index.html").write_text("<!doctype html><title>Cowgol EM44</title>")
        handler = partial(SimpleHTTPRequestHandler, directory=str(web))
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as p:
                for name in ("chromium", "firefox", "webkit"):
                    browser = getattr(p, name).launch()
                    page = browser.new_page()
                    page.goto("http://127.0.0.1:%s/" % server.server_port)
                    res = page.evaluate("""async () => {
                        const {run} = await import('/consumer.mjs');
                        const image = new Uint8Array(await (await fetch('/edges.em44.out')).arrayBuffer());
                        return await run(location.origin+'/runner/em.mjs', image);
                    }""")
                    res["engine"] = browser.version
                    report["hosts"][name] = res
                    browser.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
        for host, item in report["hosts"].items():
            assert item["exitCode"] == 0 and item["stdout"].encode() == expected and item["stderr"] == "" and item["files"] == []
            if host != "linux-x86_64":
                assert item["model"] == "em44" and item["source"] == ack["source"]
                assert item["manifestSha256"] == digest((web/"runner/manifest.json").read_bytes())
        report["status"] = "passed"
        (ROOT / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
        print("Cowgol to standalone ACK EM44:", ", ".join(report["hosts"]))

if __name__ == "__main__":
    main()
