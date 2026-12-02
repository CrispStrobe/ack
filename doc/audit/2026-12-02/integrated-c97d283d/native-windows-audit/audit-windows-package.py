#!/usr/bin/env python3
"""Verify the retained Windows installer artifact without executing its bytes."""

import argparse
import datetime
import hashlib
import json
from pathlib import Path, PurePosixPath
import stat
import subprocess
import tarfile
import zipfile


HERE = Path(__file__).resolve().parent
COMPILER = "c97d283d8df9c5500991f0750dde1b30de3207ed"
HEAD = "55ef2c5f753db1713ffcad83e774e95ad441ab99"
CHECKOUT = "403974c55c23b173d8b841c66f9feb2c19b7f76c"
TREE = "7cdb41576d8e5f09378a41414cf19604cb3de59e"
ARTIFACT_ID = 15587936345
ARTIFACT_BYTES = 3297332
ARTIFACT_SHA = "47e9f0d12bd00b33397c4a7533af19602a812ff9783378b1128e739aad4aa0b0"
DOCUMENTS = {"PLAN.md", "README.md", "doc/README.md", "doc/WASM-DELIVERY-2026-12-02.md"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def safe_name(name):
    p = PurePosixPath(name)
    return (bool(name) and not p.is_absolute() and p.as_posix() == name
            and all(x not in ("", ".", "..") for x in p.parts)
            and "\\" not in name and ":" not in name and "\0" not in name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact", required=True, type=Path)
    parser.add_argument("--repository", required=True, type=Path)
    parser.add_argument("--metadata", type=Path, default=HERE / "metadata.tar.gz")
    parser.add_argument("--metadata-inventory", type=Path, default=HERE / "metadata-inventory.json")
    parser.add_argument("--output", type=Path, default=HERE)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    def git(*words):
        return subprocess.check_output(["git", "-C", str(args.repository), *words])

    def tree(revision):
        return {p.decode(): metadata.decode() for metadata, p in
                (record.split(b"\t", 1) for record in
                 git("ls-tree", "-rz", "--full-tree", revision).split(b"\0") if record)}

    inventory = json.loads(args.metadata_inventory.read_text())
    metadata_data = args.metadata.read_bytes()
    require(len(metadata_data) == inventory["bytes"] and sha(metadata_data) == inventory["sha256"],
            "metadata bundle digest/size")
    metadata_bytes = {}
    with tarfile.open(args.metadata, "r:gz") as archive:
        for member in archive:
            require(member.isfile() and safe_name(member.name), "unsafe metadata member")
            require(member.name not in metadata_bytes, "duplicate metadata member")
            metadata_bytes[member.name] = archive.extractfile(member).read()
    expected_inventory = {row["path"]: row for row in inventory["files"]}
    require(set(expected_inventory) == set(metadata_bytes), "metadata inventory membership")
    for name, data in metadata_bytes.items():
        require(expected_inventory[name]["bytes"] == len(data), "metadata size: " + name)
        require(expected_inventory[name]["sha256"] == sha(data), "metadata digest: " + name)
    meta = {name: json.loads(data) for name, data in metadata_bytes.items()}
    for record in meta["capture.json"]["records"]:
        data = metadata_bytes[record["file"]]
        require(record["bytes"] == len(data) and record["sha256"] == sha(data), "capture binding")

    run = meta["cross-host-run.json"]
    require(run["id"] == 46843274823 and run["head_sha"] == HEAD, "cross-host run identity")
    require(run["event"] == "pull_request", "cross-host event")
    jobs = meta["cross-host-jobs.json"]["jobs"]
    windows = next(j for j in jobs if j["id"] == 143329041395)
    require(windows["head_sha"] == HEAD and windows["conclusion"] == "success", "Windows job")
    require(all(s["conclusion"] == "success" for s in windows["steps"]), "Windows steps")
    artifact = next(a for a in meta["cross-host-artifacts.json"]["artifacts"] if a["id"] == ARTIFACT_ID)
    require(artifact["workflow_run"]["id"] == run["id"] and artifact["workflow_run"]["head_sha"] == HEAD,
            "artifact workflow binding")
    require(artifact["digest"] == "sha256:" + ARTIFACT_SHA
            and artifact["size_in_bytes"] == ARTIFACT_BYTES, "artifact API digest/size")

    compiler, head = tree(COMPILER), tree(HEAD)
    changes = sorted(p for p in set(compiler) | set(head) if compiler.get(p) != head.get(p))
    require(set(changes) == DOCUMENTS, "unexpected compiler/content change")
    require(git("rev-parse", HEAD + "^{tree}").decode().strip() == TREE, "local head tree")
    synthetic = meta["synthetic-commit.json"]
    require(synthetic["sha"] == CHECKOUT and synthetic["tree"]["sha"] == TREE, "synthetic tree")
    require([p["sha"] for p in synthetic["parents"]] == [COMPILER, HEAD], "synthetic parents")
    require(meta["head-commit.json"]["sha"] == HEAD
            and meta["head-commit.json"]["tree"]["sha"] == TREE, "head source binding")
    require(meta["compiler-commit.json"]["sha"] == COMPILER
            and meta["compiler-commit.json"]["tree"]["sha"] == git("rev-parse", COMPILER + "^{tree}").decode().strip(),
            "compiler source binding")
    pull = meta["pull-request.json"]
    require(pull["number"] == 113 and pull["head"]["sha"] == HEAD
            and pull["base"]["sha"] == COMPILER and pull["merge_commit_sha"] == CHECKOUT,
            "recorded PR source binding")

    data = args.artifact.read_bytes()
    require(len(data) == ARTIFACT_BYTES and sha(data) == ARTIFACT_SHA, "download bytes")
    stem = "ack-" + CHECKOUT + "-windows-x86_64"
    expected = {stem + "-setup.exe", stem + ".manifest.json", stem + ".sha256"}
    files = {}
    with zipfile.ZipFile(args.artifact) as archive:
        infos = archive.infolist()
        require(len(infos) == 3 and {i.filename for i in infos} == expected, "ZIP membership")
        require(archive.testzip() is None, "ZIP CRC")
        for info in infos:
            require(safe_name(info.filename) and stat.S_ISREG(info.external_attr >> 16), "unsafe ZIP entry")
            require(not (info.flag_bits & 1) and info.file_size < 10 * 1024 * 1024, "unsafe ZIP properties")
            files[info.filename] = archive.read(info)
    checksums = files[stem + ".sha256"].decode().splitlines()
    require(checksums == [sha(files[name]) + "  " + name
                         for name in (stem + "-setup.exe", stem + ".manifest.json")], "nested checksums")
    manifest = json.loads(files[stem + ".manifest.json"])
    expected_manifest = {
        "schemaVersion": 1,
        "repository": "https://github.com/CrispStrobe/ack",
        "revision": CHECKOUT,
        "sourceTree": TREE,
        "sourceCommitTime": manifest["sourceCommitTime"],
        "host": "windows-x86_64",
        "version": CHECKOUT,
        "sourceUrl": "https://github.com/CrispStrobe/ack/tree/" + CHECKOUT,
        "qualification": "See the workflows for this exact revision; installed targets are not all execution-qualified.",
        "artifact": {"filename": stem + "-setup.exe", "bytes": len(files[stem + "-setup.exe"]),
                     "sha256": sha(files[stem + "-setup.exe"])},
    }
    require(manifest == expected_manifest, "package manifest")
    require(datetime.datetime.fromisoformat(manifest["sourceCommitTime"]) ==
            datetime.datetime.fromisoformat(synthetic["committer"]["date"].replace("Z", "+00:00")),
            "manifest commit time")
    (args.output / "package.manifest.json").write_bytes(files[stem + ".manifest.json"])
    (args.output / "package.sha256").write_bytes(files[stem + ".sha256"])

    def brief(job):
        return {key: job.get(key) for key in ("id", "name", "head_sha", "status", "conclusion",
                                             "started_at", "completed_at", "runner_id", "runner_name", "html_url")} | {
            "steps": len(job["steps"]),
            "successfulSteps": sum(s["conclusion"] == "success" for s in job["steps"]),
        }

    report = {
        "status": "passed",
        "scope": "Installer package integrity and source identity; no Windows binaries executed or installed",
        "metadataCapture": meta["capture.json"],
        "artifact": {"id": ARTIFACT_ID, "bytes": len(data), "sha256": sha(data)},
        "installer": manifest["artifact"],
        "archiveFiles": [{"path": name, "bytes": len(value), "sha256": sha(value)} for name, value in sorted(files.items())],
        "source": {"checkout": CHECKOUT, "tree": TREE, "prHead": HEAD, "compilerRevision": COMPILER,
                   "compilerTree": meta["compiler-commit.json"]["tree"]["sha"],
                   "trackedLeaves": len(head), "changedDocumentation": changes,
                   "unchangedLeaves": sum(head.get(p) == value for p, value in compiler.items()),
                   "syntheticTreeEqualsPrHead": True},
        "crossHostJobs": [brief(job) for job in jobs],
        "mainReleaseJobs": [brief(job) for job in meta["main-release-jobs.json"]["jobs"]],
        "macosAnnotations": meta["cross-host-macos-annotations.json"],
        "mainReleaseWindowsAnnotations": meta["main-release-windows-annotations.json"],
        "limits": [
            "The artifact contains an installer, manifest and checksums, not an extracted installed-file tree.",
            "No installer payload/installed-file hashes, Windows installation or relocation run was performed.",
            "Compiler-source identity follows the exact Git tree comparison; binaries were not independently rebuilt.",
            "API conclusions and step statuses are retained observations, not a local replay of Windows test execution.",
            "Queued jobs and deliberately skipped duplicate jobs are not counted as passes.",
            "The separate main release Windows job retains its own source and status.",
        ],
    }
    (args.output / "audit.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"status": report["status"], "source": report["source"],
                      "installer": report["installer"], "crossHostJobs": report["crossHostJobs"],
                      "mainReleaseJobs": report["mainReleaseJobs"]}, indent=2))


if __name__ == "__main__":
    main()
