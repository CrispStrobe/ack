#!/usr/bin/env python3
"""Independently audit the saved c97d283d Linux package and relocation receipts.

This verifies downloaded bytes and recorded observations. It does not rebuild
the compiler or repeat the recorded target executions.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import tarfile
import zipfile

REVISION = "c97d283d8df9c5500991f0750dde1b30de3207ed"
ARTIFACTS = {
    "ack-linux-c97d283d.zip": (16061292, "0d55f88c392996336e8f887e87286776fb8e38c492e6e5208b475d8891c7d3b9"),
    "ack-linux-relocation-c97d283d.zip": (18408, "bf93ee84254986abbabd642d914080e91fdc7f163a5b10eba19a4867bdd50bb4"),
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def json_file(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n")


def safe_name(name):
    path = PurePosixPath(name)
    require(name and not path.is_absolute() and ".." not in path.parts
            and str(path) == name.rstrip("/"), "unsafe archive name: " + name)
    return path


def read_zip(path, expected):
    raw = path.read_bytes()
    require((len(raw), digest(raw)) == expected, "outer artifact identity differs: " + path.name)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        require(len(infos) == len({info.filename for info in infos}), "duplicate ZIP entries")
        require(archive.testzip() is None, "ZIP CRC differs")
        for info in infos:
            safe_name(info.filename)
            require(not info.is_dir() and stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG),
                    "unexpected ZIP entry type")
        return {info.filename: archive.read(info) for info in infos}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--downloads", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--output", type=Path, help="fresh report directory; defaults to this script's directory")
    args = parser.parse_args()
    evidence = (args.output or Path(__file__).resolve().parent).resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    scratch = args.scratch.resolve()
    scratch.mkdir(parents=True, exist_ok=True)
    installation = scratch / "extracted" / "ack"
    require(not installation.exists(), "use a fresh extraction directory")

    def git(*argv):
        return subprocess.check_output(["git", "-C", str(args.repository), *argv], timeout=30)

    source_tree = git("rev-parse", REVISION + "^{tree}").decode().strip()
    commit_time = git("show", "-s", "--format=%cI", REVISION).decode().strip()
    epoch = int(git("show", "-s", "--format=%ct", REVISION))
    source_entries = git("ls-tree", "-rz", REVISION).split(b"\0")
    source_by_blob = {}
    for raw in source_entries:
        if not raw:
            continue
        metadata, name = raw.split(b"\t", 1)
        mode, kind, oid = metadata.split()
        if kind == b"blob":
            source_by_blob.setdefault(oid.decode(), []).append(name.decode())

    package_files = read_zip(args.downloads / "ack-linux-c97d283d.zip", ARTIFACTS["ack-linux-c97d283d.zip"])
    stem = "ack-" + REVISION + "-linux-x86_64"
    require(set(package_files) == {stem + suffix for suffix in (".tar.gz", ".manifest.json", ".sha256")},
            "unexpected native artifact membership")
    manifest_raw = package_files[stem + ".manifest.json"]
    manifest = json.loads(manifest_raw)
    archive_raw = package_files[stem + ".tar.gz"]
    checksums = {name: checksum for checksum, name in
                 (line.split("  ", 1) for line in package_files[stem + ".sha256"].decode().splitlines())}
    require(checksums == {stem + ".tar.gz": digest(archive_raw), stem + ".manifest.json": digest(manifest_raw)},
            "nested checksums differ")
    require(manifest["revision"] == REVISION and manifest["sourceTree"] == source_tree
            and manifest["sourceCommitTime"] == commit_time and manifest["version"] == REVISION
            and manifest["host"] == "linux-x86_64", "manifest source/host identity differs")
    require(manifest["artifact"] == {"filename": stem + ".tar.gz", "bytes": len(archive_raw),
                                    "sha256": digest(archive_raw)}, "archive manifest differs")
    (evidence / "package.manifest.json").write_bytes(manifest_raw)
    (evidence / "package.sha256").write_bytes(package_files[stem + ".sha256"])

    inventory = []
    with tarfile.open(fileobj=io.BytesIO(archive_raw), mode="r:gz") as archive:
        members = archive.getmembers()
        require(len(members) == len({member.name for member in members}), "duplicate tar names")
        for member in members:
            path = safe_name(member.name)
            require(path.parts[0] == "ack" and (member.isfile() or member.isdir()), "unsafe tar entry")
            require(member.uid == member.gid == 0 and member.uname == member.gname == "root"
                    and member.mtime == epoch and member.mode & ~0o777 == 0, "tar metadata differs")
            target = scratch / "extracted" / path
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
                target.chmod(member.mode)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            contents = archive.extractfile(member).read()
            require(len(contents) == member.size, "tar size differs")
            target.write_bytes(contents)
            target.chmod(member.mode)
            require(target.read_bytes() == contents, "extracted bytes differ")
            blob = hashlib.sha1(b"blob " + str(len(contents)).encode() + b"\0" + contents).hexdigest()
            inventory.append({"path": str(path.relative_to("ack")), "bytes": len(contents),
                              "mode": member.mode, "sha256": digest(contents), "gitBlob": blob,
                              "identicalSourcePaths": source_by_blob.get(blob, [])})
    inventory.sort(key=lambda entry: entry["path"])
    embedded = json.loads((installation / "SOURCE.json").read_bytes())
    require(embedded == {key: value for key, value in manifest.items() if key != "artifact"},
            "embedded source manifest differs")
    require((installation / "share/doc/ack/Copyright").read_bytes() == git("show", REVISION + ":Copyright"),
            "packaged Copyright differs from pinned source")
    notice = ("Amsterdam Compiler Kit - CrispStrobe fork\n"
              "Source and full historical notices: https://github.com/CrispStrobe/ack/tree/" + REVISION + "\n"
              "Git revision: " + REVISION + "\nGit tree: " + source_tree + "\n"
              "See SOURCE.json for package source identity and workflow qualification.\n").encode()
    require((installation / "share/doc/ack/SOURCE.txt").read_bytes() == notice, "source notice differs")
    descriptors = []
    for path in sorted((installation / "share/ack/descr").iterdir()):
        source = "lib/descr/fe" if path.name == "fe" else "plat/" + path.name + "/descr"
        require(path.read_bytes() == git("show", REVISION + ":" + source),
                "installed descriptor differs: " + path.name)
        descriptors.append(path.name)
    installation_entries = [[row["path"], row["mode"], row["sha256"]] for row in inventory]
    installation_hash = digest(json.dumps(installation_entries, separators=(",", ":")).encode())
    json_file(evidence / "installation-inventory.json", inventory)

    receipts = read_zip(args.downloads / "ack-linux-relocation-c97d283d.zip",
                        ARTIFACTS["ack-linux-relocation-c97d283d.zip"])
    for name, contents in receipts.items():
        destination = evidence / "relocation-receipts" / name
        destination.parent.mkdir(exist_ok=True)
        destination.write_bytes(contents)
    summary = json.loads(receipts["summary.json"])
    require((summary["revision"], summary["sourceTree"], summary["archiveSha256"], summary["manifestSha256"])
            == (REVISION, source_tree, digest(archive_raw), digest(manifest_raw)), "relocation package binding differs")
    require(summary["compilerInstallation"] == {"fileCount": len(inventory), "sha256": installation_hash},
            "recorded installation differs from independently extracted bytes/modes")
    require(summary["success"] is True and summary["stagingHidden"] is True and summary["stagingRestored"] is True,
            "relocation workflow did not record success")
    original = PurePosixPath(summary["workspace"])
    require(original.is_absolute() and ".." not in original.parts, "invalid original workspace")
    for suffix in ("c", "p", "mod", "bas"):
        require(summary["sources"][suffix] == {"path": str(original / "work" / ("smoke." + suffix)),
                "sha256": digest(git("show", REVISION + ":examples/brickwright/smoke." + suffix))},
                "relocation fixture does not match pinned source")
    expected = {(target, suffix, opt) for target in ("linux386", "linux68k", "msdos86", "cpm")
                for suffix in ("c", "p", "mod", "bas") for opt in ("default", "O6")}
    observed = set()
    executed = 0
    for row in summary["checks"]:
        target, suffix = row["platform"], row["languageSuffix"]
        flags = row["optimization"]
        require(flags in ([], ["-O6"]), "unexpected optimization")
        opt = "O6" if flags else "default"
        require((target, suffix, opt) not in observed, "duplicate relocation row")
        observed.add((target, suffix, opt))
        name = target + "-" + suffix + "-" + opt
        binary = str(original / "work" / name)
        compiled = json.loads(receipts[name + "-compile.json"])
        command = [str(original / "ack/bin/ack"), "-m" + target] + (["-ansi"] if suffix == "c" else [])
        command += flags + ["-o", binary, str(original / "work" / ("smoke." + suffix))]
        require(compiled["command"] == command and compiled["returncode"] == 0
                and compiled["timedOut"] is False and row["compileReturncode"] == 0
                and row["success"] is True and row["binaryPath"] == binary
                and re.fullmatch(r"[0-9a-f]{64}", row["binarySha256"]), "invalid compile observation")
        if target in ("linux386", "linux68k"):
            ran = json.loads(receipts[name + "-execute.json"])
            require(ran["command"] == [summary["runners"][target]["executable"], binary]
                    and ran["returncode"] == 0 and ran["timedOut"] is False
                    and ran["stdout"] == "ACK smoke ok\n" and ran["stderr"] == ""
                    and row["stage"] == "executed-output-checked" and row["executionReturncode"] == 0
                    and row["actualStdout"] == row["expectedStdout"] == "ACK smoke ok\n"
                    and row["actualStderr"] == "", "invalid target execution observation")
            executed += 1
        else:
            require(row["stage"] == "linked" and "executionReturncode" not in row, "false execution claim")
    require(observed == expected, "relocation matrix membership differs")
    report = {
        "status": "passed", "sourceRevision": REVISION, "sourceTree": source_tree,
        "artifacts": {name: {"bytes": values[0], "sha256": values[1]} for name, values in ARTIFACTS.items()},
        "nativeWorkflow": 46841265434, "nativeArtifact": 15584448112, "relocationArtifact": 15583744174,
        "archive": manifest["artifact"], "manifestSha256": digest(manifest_raw),
        "outerPackageEntries": len(package_files), "tarEntries": len(members), "regularFiles": len(inventory),
        "directories": len(members) - len(inventory), "linksOrSpecialFiles": 0,
        "installationSha256": installation_hash,
        "sourceIdenticalFiles": sum(bool(row["identicalSourcePaths"]) for row in inventory),
        "sourceDescriptorMatches": descriptors,
        "relocationRecordedLinks": len(observed), "relocationRecordedCheckedExecutions": executed,
        "limits": ["Compiled package bytes are bound to the exact downloaded artifact and recorded source, not an independent compiler rebuild.",
                   "Relocation program binaries and original QEMU executable bytes are absent from its artifact; their recorded hashes cannot be independently rehashed.",
                   "Staging-hidden/restored status is a recorded observation, not repeated locally.",
                   "Recorded relocation executions were checked, not rerun by this audit."]}
    json_file(evidence / "package-audit.json", report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
