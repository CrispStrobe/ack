#!/usr/bin/env python3
"""Independently audit source-pinned native Linux artifacts and CI receipts.

The identity JSON supplies GitHub artifact sizes/digests/IDs and the expected
source/tree/run/job from independently fetched metadata, never from the package.
"""
import argparse
import hashlib
import io
import json
import re
import stat
from pathlib import Path, PurePosixPath
import subprocess
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--repo", type=Path, default=ROOT.parent / "ack",
                    help="ACK Git checkout containing the source commit")
parser.add_argument("--artifacts", type=Path, default=ROOT,
                    help="directory containing the two downloaded artifact ZIPs")
parser.add_argument("--output", type=Path, default=ROOT,
                    help="directory for the audit, inventory and retained summaries")
parser.add_argument("--identity", required=True, type=Path,
                    help="independently fetched source, run/job and two artifact identities")
args = parser.parse_args()
REPO = args.repo.resolve()
ARTIFACTS = args.artifacts.resolve()
OUTPUT = args.output.resolve()
OUTPUT.mkdir(parents=True, exist_ok=True)
identity = json.loads(args.identity.read_text())
REV, TREE = identity["revision"], identity["tree"]
assert re.fullmatch(r"[0-9a-f]{40}", REV) and re.fullmatch(r"[0-9a-f]{40}", TREE)
for key in ("workflowRunId", "linuxJobId"):
    assert type(identity[key]) is int and identity[key] > 0
for key in ("package", "receipts"):
    entry = identity[key]
    assert Path(entry["file"]).name == entry["file"] and entry["file"] not in (".", "..")
    assert re.fullmatch(r"[0-9a-f]{64}", entry["sha256"])
    assert type(entry["bytes"]) is int and entry["bytes"] > 0
    assert type(entry["artifactId"]) is int and entry["artifactId"] > 0
sha = lambda b: hashlib.sha256(b).hexdigest()

def archive(name, size, digest):
    data = (ARTIFACTS / name).read_bytes()
    assert len(data) == size
    assert sha(data) == digest
    z = zipfile.ZipFile(io.BytesIO(data))
    assert z.testzip() is None
    assert len(z.namelist()) == len(set(z.namelist()))
    return z

package = archive(identity["package"]["file"], identity["package"]["bytes"], identity["package"]["sha256"])
receipts = archive(identity["receipts"]["file"], identity["receipts"]["bytes"], identity["receipts"]["sha256"])
assert subprocess.check_output(["git", "-C", str(REPO), "rev-parse", REV + "^{tree}"], text=True).strip() == TREE
stem = "ack-" + REV + "-linux-x86_64"
expected_names = {stem + ".manifest.json", stem + ".sha256", stem + ".tar.gz"}
assert set(package.namelist()) == expected_names, "exact package ZIP membership"
assert all(not i.is_dir() and stat.S_IFMT(i.external_attr >> 16) in (0, stat.S_IFREG)
           for i in package.infolist()), "regular package ZIP members"
manifest_bytes = package.read(stem + ".manifest.json")
manifest = json.loads(manifest_bytes)
assert manifest["revision"] == REV and manifest["sourceTree"] == TREE
assert manifest["host"] == "linux-x86_64"
assert manifest["schemaVersion"] == 1 and manifest["repository"] == "https://github.com/CrispStrobe/ack"
assert manifest["version"] == REV and manifest["sourceUrl"] == "https://github.com/CrispStrobe/ack/tree/" + REV
assert manifest["sourceCommitTime"] == subprocess.check_output(
    ["git", "-C", str(REPO), "show", "-s", "--format=%cI", REV], text=True).strip()
checked = set()
for line in package.read(stem + ".sha256").decode().splitlines():
    digest, filename = line.split("  ", 1)
    assert re.fullmatch(r"[0-9a-f]{64}", digest), "checksum digest syntax"
    assert filename in {stem + ".manifest.json", stem + ".tar.gz"} and filename not in checked, "checksum membership"
    assert sha(package.read(filename)) == digest, "checksum value"
    checked.add(filename)
assert checked == {stem + ".manifest.json", stem + ".tar.gz"}, "complete checksum file"
assert manifest["artifact"]["filename"] == stem + ".tar.gz"
tar_bytes = package.read(stem + ".tar.gz")
assert len(tar_bytes) == manifest["artifact"]["bytes"]
assert sha(tar_bytes) == manifest["artifact"]["sha256"]
with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:gz") as tar:
    members = tar.getmembers()
    assert len(members) == len({m.name for m in members})
    assert all(not PurePosixPath(m.name).is_absolute() and ".." not in PurePosixPath(m.name).parts for m in members)
    source = json.load(tar.extractfile("ack/SOURCE.json"))
    assert source == {k:v for k,v in manifest.items() if k != "artifact"}
    assert tar.getmember("ack/bin/ack").mode & 0o111
    copyright_bytes = subprocess.check_output(["git", "-C", str(REPO), "show", REV + ":Copyright"])
    assert tar.extractfile("ack/share/doc/ack/Copyright").read() == copyright_bytes
    notice = tar.extractfile("ack/share/doc/ack/SOURCE.txt").read().decode()
    assert REV in notice and TREE in notice
    file_inventory = [{"path":m.name, "bytes":m.size, "mode":oct(m.mode),
                       "sha256":sha(tar.extractfile(m).read())}
                      for m in members if m.isfile()]
    file_hashes = {m["path"]:m["sha256"] for m in file_inventory}
    installation_entries = []
    for member in sorted(members, key=lambda m:PurePosixPath(m.name.removeprefix("ack/"))):
        relative = member.name.removeprefix("ack/")
        if member.issym():
            installation_entries.append([relative,"symlink",member.linkname])
        elif member.isfile():
            installation_entries.append([relative,member.mode & 0o777,file_hashes[member.name]])
    installation_identity = {"fileCount":len(installation_entries),
                             "sha256":sha(json.dumps(installation_entries,separators=(",",":")).encode())}

summary_bytes = receipts.read("summary.json")
summary = json.loads(summary_bytes)
assert summary["revision"] == REV and summary["sourceTree"] == TREE
assert summary["archiveSha256"] == sha(tar_bytes)
assert summary["manifestSha256"] == sha(manifest_bytes)
assert summary["stagingHidden"] is True and summary["stagingRestored"] is True
assert summary["success"] is True
assert summary["compilerInstallation"] == installation_identity
for suffix in ("c","p","mod","bas"):
    fixture = subprocess.check_output(["git", "-C", str(REPO), "show",
                                       REV + ":examples/brickwright/smoke." + suffix])
    assert sha(fixture) == summary["sources"][suffix]["sha256"]
expected = {(p,l,tuple(o)) for p in ("linux386","linux68k","msdos86","cpm")
            for l in ("c","p","mod","bas") for o in ([],["-O6"])}
actual = {(c["platform"],c["languageSuffix"],tuple(c["optimization"])) for c in summary["checks"]}
assert len(summary["checks"]) == len(actual) == 32 and actual == expected
executed = 0
for check in summary["checks"]:
    key = f'{check["platform"]}-{check["languageSuffix"]}-' + ("O6" if check["optimization"] else "default")
    compile_receipt = json.loads(receipts.read(key + "-compile.json"))
    assert compile_receipt["returncode"] == check["compileReturncode"] == 0
    assert compile_receipt["timedOut"] is False and compile_receipt["timeoutSeconds"] == 60
    assert check["success"] is True
    if check["platform"] in ("linux386","linux68k"):
        execute_receipt = json.loads(receipts.read(key + "-execute.json"))
        assert check["stage"] == "executed-output-checked"
        assert execute_receipt["returncode"] == check["executionReturncode"] == 0
        assert execute_receipt["timedOut"] is False and execute_receipt["timeoutSeconds"] == 30
        assert execute_receipt["stdout"] == check["actualStdout"] == check["expectedStdout"] == "ACK smoke ok\n"
        assert execute_receipt["stderr"] == check["actualStderr"] == ""
        executed += 1
    else:
        assert check["stage"] == "linked"
assert executed == 16
result = {
    "schema_version":1, "status":"passed", "source_commit":REV, "source_tree":TREE,
    "workflow_run_id":identity["workflowRunId"], "linux_job_id":identity["linuxJobId"],
    "package_artifact":{"id":identity["package"]["artifactId"],"bytes":identity["package"]["bytes"],"sha256":identity["package"]["sha256"],"zip_entries":len(package.namelist()),"crc":"passed","exact_membership":True,"complete_checksum_file":True},
    "receipt_artifact":{"id":identity["receipts"]["artifactId"],"bytes":identity["receipts"]["bytes"],"sha256":identity["receipts"]["sha256"],"zip_entries":len(receipts.namelist()),"crc":"passed"},
    "manifest_sha256":sha(manifest_bytes), "archive":manifest["artifact"],
    "tar_members":len(members), "regular_files_hashed":len(file_inventory),
    "installation_identity_verified":installation_identity, "fixture_git_hashes_verified":4,
    "source_and_license_notices":"verified against exact Git commit and external manifest",
    "receipt_checks":{"unique_compilations":32,"expected_output_executions":executed,"explicit_link_only":16,"raw_command_receipts_verified":48,"staging_hidden":True,"staging_restored":True},
    "scope":"Independent downloaded-package and retained-CI-receipt audit. This does not constitute a fresh compiler or emulator execution. The relocation artifact contains receipt hashes but does not retain the 32 compiled executable files, so their binary hashes were not independently rehashed here."
}
(OUTPUT / "linux-package-audit.json").write_text(json.dumps(result,indent=2)+"\n")
(OUTPUT / "linux-package-members.json").write_text(json.dumps(file_inventory,indent=2)+"\n")
(OUTPUT / "linux-package-manifest.json").write_bytes(manifest_bytes)
(OUTPUT / "linux-relocation-summary.json").write_bytes(summary_bytes)
print(json.dumps(result,indent=2))
