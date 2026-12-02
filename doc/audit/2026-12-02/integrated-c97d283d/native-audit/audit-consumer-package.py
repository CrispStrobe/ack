#!/usr/bin/env python3
"""Verify the externally built c97d283d consumer package before scoped use.

This checks package identity and source provenance, not its browser behavior.
"""
import argparse
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import stat
import subprocess
import tarfile
import zipfile

REVISION = "c97d283d8df9c5500991f0750dde1b30de3207ed"
OUTER_SHA256 = "4f9b0323306d11880e5359f2a7504c4f143ad287f33b033411ae59839f6f4412"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def inventory_hash(rows):
    return sha(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode())


def unpack(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        require(len(entries) == len({row.filename for row in entries}) and archive.testzip() is None,
                "duplicate ZIP entries or invalid CRC")
        for row in entries:
            path = PurePosixPath(row.filename)
            require(not path.is_absolute() and ".." not in path.parts and "\\" not in row.filename
                    and str(path) == row.filename and not row.is_dir()
                    and stat.S_IFMT(row.external_attr >> 16) in (0, stat.S_IFREG), "unsafe ZIP entry")
        return {row.filename: archive.read(row) for row in entries}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--output", type=Path, help="fresh report directory; defaults to this script's directory")
    args = parser.parse_args()
    evidence = (args.output or Path(__file__).resolve().parent).resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    outer_raw = args.artifact.read_bytes()
    require(len(outer_raw) == 11761539 and sha(outer_raw) == OUTER_SHA256, "outer artifact identity differs")
    outer = unpack(outer_raw)
    require(set(outer) == {"ack-wasm.zip", "manifest.json", "build-receipt.json", "SHA256SUMS"},
            "outer artifact membership differs")
    expected_hashes = {name: checksum for checksum, name in
                       (line.split("  ", 1) for line in outer["SHA256SUMS"].decode().splitlines())}
    require(expected_hashes == {name: sha(outer[name]) for name in ("ack-wasm.zip", "manifest.json", "build-receipt.json")},
            "outer declared checksums differ")
    files = unpack(outer["ack-wasm.zip"])
    require(files["manifest.json"] == outer["manifest.json"], "outer and embedded manifests differ")
    manifest = json.loads(files["manifest.json"])
    receipt = json.loads(outer["build-receipt.json"])
    require(receipt["manifestSha256"] == sha(files["manifest.json"])
            and receipt["archive"]["sha256"] == sha(outer["ack-wasm.zip"])
            and receipt["archive"]["bytes"] == len(outer["ack-wasm.zip"]), "build receipt archive binding differs")
    require(receipt["source"] == manifest["source"] and manifest["source"]["revision"] == REVISION
            and manifest["source"]["dirty"] is False and manifest["source"]["changedPaths"] == [],
            "package source identity differs")
    listed = manifest["files"]
    require(len(listed) == len({row["path"] for row in listed})
            and {row["path"] for row in listed} | {"manifest.json"} == set(files), "manifest membership differs")
    for row in listed:
        contents = files[row["path"]]
        require(len(contents) == row["bytes"] and sha(contents) == row["sha256"], "package file hash differs")
    filesystem = json.loads(files[manifest["filesystem"]])["files"]
    payload_inventory = manifest["filesystemInventory"]
    require(len(filesystem) == len(payload_inventory) == manifest["filesystemFileCount"]
            and len({row["path"] for row in filesystem}) == len(filesystem), "payload membership differs")
    payloads = {row["path"]: base64.b64decode(row["data"], validate=True) for row in filesystem}
    require(set(payloads) == {row["path"] for row in payload_inventory}, "payload inventory names differ")
    for row in payload_inventory:
        require(len(payloads[row["path"]]) == row["bytes"] and sha(payloads[row["path"]]) == row["sha256"],
                "decoded payload bytes differ")

    source_inventory = []
    process = subprocess.Popen(["git", "-C", str(args.repository), "-c", "tar.umask=0022", "archive", "--format=tar", REVISION],
                               stdout=subprocess.PIPE)
    with tarfile.open(fileobj=process.stdout, mode="r|") as archive:
        for member in archive:
            if member.isdir():
                continue
            require(not any(member.name == name or member.name.startswith(name + "/") for name in manifest["sourceExcludedPaths"]),
                    "unexpected excluded source path")
            if member.issym():
                row = {"path": member.name, "mode": 0o777, "type": "symlink", "target": member.linkname}
            else:
                require(member.isfile(), "unsupported source inventory member")
                data = archive.extractfile(member).read()
                row = {"path": member.name, "mode": member.mode, "type": "file", "bytes": len(data), "sha256": sha(data)}
            source_inventory.append(row)
    require(process.wait(timeout=30) == 0, "pinned source archive failed")
    source_inventory.sort(key=lambda row: row["path"])
    require(len(source_inventory) == manifest["source"]["sourceFileCount"]
            and inventory_hash(source_inventory) == manifest["source"]["sourceTreeSha256"], "independent source inventory differs")
    source_rows = {row["path"]: row for row in source_inventory}
    assets = {name: "wasm/" + name for name in (
        "ack.mjs", "runtime.mjs", "worker.mjs", "offline.mjs", "cpm.mjs", "cpm-worker.mjs", "cpm-runtime.mjs",
        "offline-worker.js", "index.html", "editor.mjs")}
    assets.update({"ack-i51.mjs": "wasm/i51/ack-i51.mjs", "i51-worker.mjs": "wasm/i51/worker.mjs",
                   "i51.html": "wasm/i51/index.html", "i51-blink.c": "mach/i51/examples/blink.c",
                   "ACK-Copyright.txt": "Copyright", "Fortran-NOTICE.txt": "lang/fortran/comp/Notice"})
    for name, source in assets.items():
        if name == "ack-i51.mjs":
            data = subprocess.check_output(["git", "-C", str(args.repository), "show", REVISION + ":" + source], timeout=30)
            require(data.count(b"from '../ack.mjs'") == 1, "adapter relocation import changed")
            require(files[name] == data.replace(b"from '../ack.mjs'", b"from './ack.mjs'"), "relocated adapter differs")
        else:
            require(sha(files[name]) == source_rows[source]["sha256"], "copied package asset differs from pinned source: " + name)
    for source in ("lang/fortran/lib/libF77/Notice", "lang/fortran/lib/libI77/Notice"):
        require(source_rows[source]["sha256"] == sha(files["Fortran-NOTICE.txt"]), "Fortran runtime notice differs")
    for path, contents in payloads.items():
        if path.startswith("/ack/share/ack/descr/"):
            name = PurePosixPath(path).name
            source = "lib/descr/fe" if name == "fe" else "plat/" + name + "/descr"
            require(sha(contents) == source_rows[source]["sha256"], "packaged descriptor differs from pinned source")
    require(not args.destination.exists(), "use a fresh package destination")
    args.destination.mkdir(parents=True)
    for name, contents in files.items():
        path = args.destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(contents)
        require(path.read_bytes() == contents, "extracted package bytes differ")
    for name in ("manifest.json", "build-receipt.json", "SHA256SUMS"):
        (evidence / ("consumer-" + name)).write_bytes(outer[name])
    with gzip.GzipFile(filename=str(evidence / "consumer-source-inventory.json.gz"), mode="wb", mtime=0) as stream:
        stream.write(json.dumps(source_inventory, sort_keys=True, indent=2).encode() + b"\n")
    result = {"status": "passed", "sourceRevision": REVISION,
              "sourceTree": subprocess.check_output(["git", "-C", str(args.repository), "rev-parse", REVISION + "^{tree}"], text=True).strip(),
              "workflow": 46842715018, "job": 143327111978, "artifact": 15586025654,
              "outerBytes": len(outer_raw), "outerSha256": OUTER_SHA256,
              "packageBytes": len(outer["ack-wasm.zip"]), "packageSha256": sha(outer["ack-wasm.zip"]),
              "manifestSha256": sha(files["manifest.json"]), "packageFiles": len(files),
              "decodedPayloads": len(payloads), "sourceFiles": len(source_inventory),
              "sourceInventorySha256": inventory_hash(source_inventory), "copiedSourceAssetsChecked": len(assets),
              "adapterImportRelocationsChecked": 1,
              "scope": "Independent package/source audit of an externally dispatched consumer build; no browser qualification or publication action by this audit"}
    (evidence / "consumer-package-audit.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
