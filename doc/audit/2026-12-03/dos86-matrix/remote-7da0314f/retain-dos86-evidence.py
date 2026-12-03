#!/usr/bin/env python3
"""Retain source-bound DOS86 and compiler evidence from an intact CI artifact.

No original member is rewritten. The tar contains only original ZIP members;
inventories and the retention receipt are separate files. This is a byte
preservation operation, not a compiler or execution qualification.
"""
import argparse
import collections
import hashlib
import json
import lzma
from pathlib import Path, PurePosixPath
import re
import stat
import tarfile
import zipfile


MIPS = "wasm-mips-only/.obj/wasm/"
PACKAGES = {"wasm/ack-wasm.zip", MIPS + "ack-wasm.zip"}
MANIFESTS = {"wasm/package/manifest.json", MIPS + "package/manifest.json"}
REQUIRED = PACKAGES | MANIFESTS | {
    "wasm/build-receipt.json", MIPS + "build-receipt.json",
    "wasm/dos-test-deps/provisioning.json",
    "wasm/dos-execution-controls/qualification.json",
    "wasm/occam-dos/qualification.json",
    "wasm/em-library-reproducibility/rebuild/summary.json",
    "wasm/em-library-reproducibility/rebuild/plan.json",
    "wasm/em-library-reproducibility/rebuild/rebuild.log",
    "wasm/em-library-reproducibility/rebuild/rebuild-preview.log",
    MIPS + "targets-node/qualification.json",
    *("wasm/targets/" + browser + "/qualification.json"
      for browser in ("chromium", "firefox", "webkit")),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def record(path):
    return {"bytes": path.stat().st_size, "sha256": sha(path)}


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def category(name):
    if name.startswith("wasm/targets/"):
        return "complete-full-matrices"
    if name.startswith(MIPS + "targets-node/"):
        return "complete-isolated-mips-matrix"
    if name.startswith("wasm/dos-execution-controls/"):
        return "complete-dos-rejection-controls"
    if name.startswith("wasm/occam-dos/"):
        return "complete-occam-dos-suite"
    if name in PACKAGES:
        return "compiler-distribution-zip"
    if name in MANIFESTS:
        return "compiler-manifest"
    if name.endswith("/build-receipt.json"):
        return "compiler-build-receipt"
    if name == "wasm/dos-test-deps/provisioning.json":
        return "dos-dependency-provisioning"
    if name.startswith("wasm/em-library-reproducibility/") and PurePosixPath(name).suffix in {
            ".json", ".log", ".txt", ".sha256", ".sha512"}:
        return "em-regeneration-receipts-and-logs"
    if name.endswith("/qualification.json"):
        return "other-qualification-receipt"
    if name.endswith("wasm-build.log"):
        return "compiler-build-log"
    return None


def read_members(archive):
    infos = archive.infolist()
    require(len(infos) < 100000, "outer ZIP has excessive member count")
    require(len({info.filename for info in infos}) == len(infos), "duplicate outer ZIP members")
    require(sum(info.file_size for info in infos) < 4 * 1024 ** 3,
            "outer ZIP has excessive uncompressed size")
    files, directories = {}, []
    for info in infos:
        name = info.filename
        path = PurePosixPath(name)
        require(name and not path.is_absolute() and ".." not in path.parts
                and "\\" not in name and path.as_posix() == name.rstrip("/"),
                "unsafe ZIP member path: " + name)
        kind = stat.S_IFMT(info.external_attr >> 16)
        require(kind in (0, stat.S_IFREG, stat.S_IFDIR), "non-regular ZIP member: " + name)
        if info.is_dir():
            require(kind in (0, stat.S_IFDIR), "inconsistent ZIP directory: " + name)
            directories.append(name)
        else:
            require(kind in (0, stat.S_IFREG), "inconsistent ZIP file: " + name)
            files[name] = info
    require(REQUIRED <= set(files), "required evidence files missing: " + repr(sorted(REQUIRED - set(files))))
    return files, directories


class HashingReader:
    def __init__(self, stream):
        self.stream = stream
        self.digest = hashlib.sha256()
        self.bytes = 0

    def read(self, size=-1):
        data = self.stream.read(size)
        self.digest.update(data)
        self.bytes += len(data)
        return data


def preserve(archive, infos, destination):
    retained = []
    with lzma.LZMAFile(destination, "wb", preset=6) as compressed, \
            tarfile.open(fileobj=compressed, mode="w|", format=tarfile.PAX_FORMAT) as output:
        for name in sorted(infos):
            reason = category(name)
            if reason is None:
                continue
            original = infos[name]
            member = tarfile.TarInfo(name)
            member.size = original.file_size
            member.mtime = 0
            member.mode = 0o644
            member.uid = member.gid = 0
            member.uname = member.gname = ""
            with archive.open(original) as stream:
                hashed = HashingReader(stream)
                output.addfile(member, hashed)
                require(hashed.bytes == original.file_size and not stream.read(1),
                        "ZIP stream length mismatch: " + name)
            retained.append({"path": name, "bytes": hashed.bytes,
                             "sha256": hashed.digest.hexdigest(), "category": reason})
    return retained


def verify_retention(original, destination, retained):
    """Independently reopen both containers and compare every member byte."""
    expected = {row["path"]: row for row in retained}
    observed = []
    with tarfile.open(destination, "r|xz") as archive:
        for member in archive:
            name = member.name
            require(name in expected and name not in observed, "unexpected/repeated retained member: " + name)
            require(member.isfile() and member.size == expected[name]["bytes"], "retained type/size mismatch: " + name)
            require((member.mode, member.uid, member.gid, member.mtime, member.uname, member.gname)
                    == (0o644, 0, 0, 0, "", ""), "noncanonical retained metadata: " + name)
            checksum = hashlib.sha256()
            count = 0
            with archive.extractfile(member) as saved, original.open(name) as source:
                while True:
                    actual = saved.read(1024 * 1024)
                    reference = source.read(1024 * 1024)
                    require(actual == reference, "retained bytes differ from original ZIP: " + name)
                    if not actual:
                        break
                    checksum.update(actual)
                    count += len(actual)
            require(count == expected[name]["bytes"] and checksum.hexdigest() == expected[name]["sha256"],
                    "independent retained identity mismatch: " + name)
            observed.append(name)
    require(observed == sorted(expected), "retained member order or completeness mismatch")
    return {"status": "passed", "membersComparedDirectly": len(observed),
            "bytesComparedDirectly": sum(row["bytes"] for row in retained)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact", required=True, type=Path)
    parser.add_argument("--artifact-id", required=True, type=int)
    parser.add_argument("--workflow-run", required=True, type=int)
    parser.add_argument("--source", required=True)
    parser.add_argument("--artifact-sha256", required=True)
    parser.add_argument("--artifact-bytes", required=True, type=int)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    require(re.fullmatch(r"[0-9a-f]{40}", args.source), "full source SHA required")
    require(re.fullmatch(r"[0-9a-f]{64}", args.artifact_sha256), "external artifact digest required")
    require(args.artifact_id > 0 and args.workflow_run > 0 and args.artifact_bytes > 0,
            "positive original artifact identity required")
    args.artifact = args.artifact.resolve(strict=True)
    args.output = args.output.resolve()
    require(not args.output.exists(), "use a fresh retention directory")
    args.output.mkdir(parents=True)
    summary = {"schemaVersion": 1, "status": "failed", "source": args.source,
               "workflowRun": args.workflow_run,
               "originalArtifact": {"id": args.artifact_id, "bytes": args.artifact_bytes,
                                    "sha256": args.artifact_sha256},
               "utility": record(Path(__file__)), "errors": []}
    try:
        require(record(args.artifact) == {"bytes": args.artifact_bytes, "sha256": args.artifact_sha256},
                "original ZIP does not match external artifact identity")
        with zipfile.ZipFile(args.artifact) as original:
            files, directories = read_members(original)
            for name in MANIFESTS:
                manifest = json.loads(original.read(name))
                require(manifest["source"]["revision"] == args.source and manifest["source"]["dirty"] is False,
                        "compiler manifest source mismatch: " + name)
            archive = args.output / "retained-evidence.tar.xz"
            retained = preserve(original, files, archive)
            verified = verify_retention(original, archive, retained)
            omitted = [{"path": name, "bytes": info.file_size, "zipCompressedBytes": info.compress_size,
                        "zipCrc32": f"{info.CRC:08x}"}
                       for name, info in sorted(files.items()) if category(name) is None]
            require(len(retained) + len(omitted) == len(files), "retained/omitted partition mismatch")
            require(all(category(name) is not None for name in REQUIRED), "required file was not selected")
            write_json(args.output / "retained-files.json", {"files": retained})
            write_json(args.output / "omitted-files.json", {"files": omitted, "directoryEntries": directories})
            counts = collections.Counter(row["category"] for row in retained)
            sizes = collections.Counter()
            for row in retained:
                sizes[row["category"]] += row["bytes"]
            summary.update(
                archive=record(archive),
                retainedInventory=record(args.output / "retained-files.json"),
                omittedInventory=record(args.output / "omitted-files.json"),
                selection={name: {"files": counts[name], "bytes": sizes[name]} for name in sorted(counts)},
                originalFiles=len(files), originalUncompressedBytes=sum(info.file_size for info in files.values()),
                retainedFiles=len(retained), retainedUncompressedBytes=sum(row["bytes"] for row in retained),
                omittedFiles=len(omitted), omittedUncompressedBytes=sum(row["bytes"] for row in omitted),
                omittedDirectoryEntries=len(directories), verification=verified,
                canonicalMetadata={"format": "pax", "compression": "xz", "preset": 6,
                                   "sort": "lexicographic original member path", "fileMode": "0644",
                                   "uid": 0, "gid": 0, "mtime": 0, "uname": "", "gname": ""},
                limits=["This verifies byte preservation only; independent compiler/execution qualification remains in its audit.",
                        "The original outer ZIP is retained separately in scratch and is not included in this archive.",
                        "All full and isolated MIPS matrix directories, all DOS controls and Occam DOS outputs are retained.",
                        "The two original compiler ZIPs retain their complete distribution contents; duplicate extracted package files and the legacy ZIP alias may be omitted.",
                        "All qualification and build receipts are retained; other runtime suites' raw executables/logs may be omitted as individually inventoried.",
                        "EM regeneration receipts/logs are retained; raw before/after rebuild archives may be omitted.",
                        "External DOSBox/CWSDPMI/shared-library binaries remain outside the compiler distributions; provisioning records are retained.",
                        "Tar metadata is canonicalized; original file content and archive member paths are unchanged."])
            require(archive.stat().st_size < 100_000_000, "retention archive exceeds the conservative Git file limit")
            require(record(args.artifact) == {"bytes": args.artifact_bytes, "sha256": args.artifact_sha256},
                    "original ZIP changed during retention")
            summary["status"] = "passed"
    except Exception as error:
        summary["errors"].append(f"{type(error).__name__}: {error}")
    write_json(args.output / "retention.json", summary)
    print(json.dumps({key: summary.get(key) for key in ("status", "source", "originalArtifact", "archive",
                                                     "retainedFiles", "omittedFiles", "verification", "errors")}, indent=2))
    return 0 if summary["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
