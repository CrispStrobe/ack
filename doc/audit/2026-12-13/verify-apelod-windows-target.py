#!/usr/bin/env python3
"""Verify the original native Windows PE32 observations for PR #359."""

import argparse
import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

REV = "720a039eedeb062d4ffa9d570bc9e973cda91be8"
TREE = "aaa144e84518bcb991c2d6fdb934cbe548d176fe"
CHECKOUT = "5ed1f9d9d198e6f91f1e7df930e996a2db2fb0bc"
RUN = 49139960811


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--repo", required=True, type=Path)
parser.add_argument("--work", required=True, type=Path)
a = parser.parse_args()
root, work = a.repo.resolve(), a.work.resolve()


def source(path):
    return subprocess.check_output(["git", "show", REV + ":" + path], cwd=root)


metadata = load(work / "github-metadata.json")
workflow, jobs, info = metadata["workflow"], metadata["jobs"], metadata["artifact"]
assert workflow["id"] == RUN and workflow["head_sha"] == REV
assert workflow["event"] == "pull_request"
job = next(j for j in jobs if j["name"] == "windows-targets")
assert job["run_id"] == RUN
if "head_sha" in job:
    assert job["head_sha"] in (REV, CHECKOUT)
assert job["status"] == "completed" and job["conclusion"] == "success"
assert any(s["name"] == "Check PE32 imports and run the win32 images natively"
           and s["conclusion"] == "success" for s in job["steps"])
for revision in (REV, CHECKOUT):
    assert subprocess.check_output(["git", "rev-parse", revision + "^{tree}"],
                                   cwd=root, text=True).strip() == TREE
assert info["workflow_run"]["id"] == RUN
assert info["workflow_run"]["head_sha"] == REV and not info["expired"]
assert info["name"] == "ack-target-matrix-windows-" + CHECKOUT
payload = (work / "windows.zip").read_bytes()
assert len(payload) == info["size_in_bytes"]
assert "sha256:" + sha(payload) == info["digest"]
out = work / "windows"
out.mkdir(exist_ok=True)
with zipfile.ZipFile(work / "windows.zip") as archive:
    names = archive.namelist()
    assert len(set(names)) == len(names) and archive.testzip() is None
    assert all(not Path(n).is_absolute() and ".." not in Path(n).parts for n in names)
    archive.extractall(out)
    assert all(n.endswith("/") or archive.read(n) == (out / n).read_bytes() for n in names)
    expected_files = {n for n in names if not n.endswith("/")}
    extracted_files = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()}
    assert extracted_files == expected_files, "unexpected stale extracted files"

source_paths = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", REV,
                                       "tests/win32"], cwd=root, text=True).splitlines()
fixtures = [p for p in source_paths if p.startswith("tests/win32/programs/")
            and Path(p).suffix in (".c", ".p", ".mod")]
assert len(fixtures) == 13
cases = []
for fixture in sorted(fixtures):
    name = Path(fixture).stem
    record = {"name": name, "fixture": fixture, "fixtureSha256": sha(source(fixture))}
    for extension, default in (("out", None), ("err", b""), ("status", b"0\n")):
        expected_path = "tests/win32/expected/" + name + "." + extension
        expected = source(expected_path) if expected_path in source_paths else default
        assert expected is not None, expected_path
        reference = (out / "reference" / (name + "." + extension)).read_bytes()
        actual = (out / "win32" / (name + "." + extension)).read_bytes()
        assert reference == expected == actual, (name, extension)
        record[extension] = {"sha256": sha(actual), "bytes": len(actual),
                             "text": actual.decode("utf-8"), "matchesRecordedReference": True}
    executable = (out / "win32" / (name + ".exe")).read_bytes()
    record["pe32"] = {"sha256": sha(executable), "bytes": len(executable)}
    cases.append(record)

checker = work / "pe-extent.py"
checker.write_bytes(source("tests/win32/pe-extent.py"))
images = sorted((out / "win32").glob("*.exe"))
assert len(images) == 13
process = subprocess.run([sys.executable, str(checker), *map(str, images)],
                         capture_output=True, text=True, timeout=30)
assert process.returncode == 0, process.stderr
receipt = {
    "schema": "ack.apelod.native-windows.v1",
    "verifiedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "status": "passed",
    "source": {"revision": REV, "syntheticCheckout": CHECKOUT, "identicalTree": TREE,
               "converterSha256": sha(source("util/amisc/apelod.c")),
               "structuralCheckerSha256": sha(checker.read_bytes()),
               "targetWorkflowSha256": sha(source(".github/workflows/target-matrix.yml"))},
    "workflow": {k: workflow[k] for k in ("id", "name", "head_sha", "head_branch", "event",
                                          "status", "conclusion", "html_url")},
    "nativeWindowsJob": job,
    "artifact": {"id": info["id"], "name": info["name"], "bytes": len(payload), "sha256": sha(payload)},
    "allArtifactBytesVerified": True,
    "count": len(cases), "cases": cases,
    "localStructuralReplay": {"returncode": process.returncode, "stdout": process.stdout,
                              "stderr": process.stderr},
    "verifierSha256": sha(Path(__file__).read_bytes()),
    "scope": "Original hosted Windows execution, with independently checked outputs, exit codes, "
             "artifact bytes and source identity. The local replay checks PE structure only. "
             "This does not qualify PE32+ output or the frozen 31da8062 SDK archives.",
}
output = work / "apelod-windows-target.json"
output.write_text(json.dumps(receipt, indent=2) + "\n")
print(json.dumps({"status": receipt["status"], "nativePrograms": len(cases), "report": str(output)}))
