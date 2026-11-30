#!/usr/bin/env python3
"""Verify the retained component evidence without claiming current-source CI."""
import collections
import gzip
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
index = json.loads((HERE / "index.json").read_text())
sha = lambda data: hashlib.sha256(data).hexdigest()
receipts = {}
for name, record in index["receipts"].items():
    packed = (HERE / name).read_bytes()
    assert sha(packed) == record["sha256"], name
    data = gzip.decompress(packed)
    assert sha(data) == record["uncompressedSha256"], name
    receipts[name] = json.loads(data)
for name, digest in index["runtimeSourceSha256"].items():
    data = subprocess.check_output(["git", "show",
        index["publishedRuntimeAndFixtureSource"] + ":" + name], cwd=ROOT)
    assert sha(data) == digest, name
runtime = receipts["runtime-execution.json.gz"]
assert runtime["status"] == "passed" and len(runtime["cells"]) == 80
assert dict(collections.Counter(c["target"] for c in runtime["cells"])) == index["runtimeExecution"]["byTarget"]
for cell in runtime["cells"]:
    assert cell["passed"] and cell["compile"]["exitCode"] == 0
    assert cell["run"]["exitCode"] == 0 and not cell["run"]["timedOut"]
    stdout = bytes.fromhex(cell["run"]["stdoutHex"])
    if cell["target"] == "cpm":
        stdout = stdout.replace(b"\r\n", b"\n")
    assert stdout.hex() == cell["expectedStdoutHex"]
    assert cell["run"]["stderrHex"] == cell["expectedStderrHex"]
artifacts = receipts["integer-artifacts.json.gz"]
assert len(artifacts) == 42 and all(c["compile_rc"] == 0 for c in artifacts)
assert len({c["plat"] for c in artifacts}) == 21
builds = receipts["runtime-build-survey.json.gz"]
assert len(builds) == 21 and all(c["passed"] == c["total"] == 146 for c in builds)
print("Fortran native evidence verified: 80 execution cells, 42 final artifacts, 21 runtime builds")
