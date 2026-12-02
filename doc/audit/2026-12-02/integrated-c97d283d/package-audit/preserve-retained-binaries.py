#!/usr/bin/env python3
"""Preserve every audited executable/log and its retained native fixture inputs."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import tarfile
import zipfile

def sha256(data):
    return hashlib.sha256(data).hexdigest()


def inventory_hash(rows):
    return sha256(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode())


def require(condition, label):
    if not condition:
        raise RuntimeError(label)


def safe(path):
    p = PurePosixPath(path)
    return not p.is_absolute() and ".." not in p.parts and str(p) == path and "\\" not in path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--evidence-dir", type=Path, default=Path(__file__).parent)
    parser.add_argument("--output", type=Path, default=Path(__file__).parent)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    report = json.loads((args.evidence_dir / "report.json").read_text())
    require(report["status"] == "passed" and report["expectedRevision"] == args.revision, "wrong prior audit")
    require(report["artifact"] == report["expectedArtifact"], "prior audit did not bind expected artifact metadata")
    data = args.artifact.read_bytes()
    require({"bytes": len(data), "sha256": sha256(data)} == report["artifact"], "wrong original artifact")
    del data
    all_rows = []
    for filename, record in (
            ("retained-matrix-artifact-inventory.json.gz", report["exhaustiveMatrixArtifacts"]),
            ("additional-artifact-inventory.json.gz", report["additionalArtifactInventory"])):
        with gzip.open(args.evidence_dir / filename, "rb") as f:
            raw = f.read()
        require(len(raw) == record["bytes"] and sha256(raw) == record["sha256"], "changed audited inventory")
        all_rows.extend(json.loads(raw))
    files = {}
    references = len(all_rows)

    with zipfile.ZipFile(args.artifact) as original:
        for row in all_rows:
            path = row["archivePath"]
            require(safe(path), "unsafe original evidence path")
            data = original.read(path)
            require(len(data) == row["bytes"] and sha256(data) == row["sha256"], "changed audited bytes")
            entry = {"path": path, "bytes": len(data), "sha256": sha256(data), "scope": "audited-artifact-or-log"}
            require(path not in files or files[path] == entry, "contradictory duplicate reference")
            files[path] = entry
        artifact_paths = len(files)

        # Preserve the input bytes independently checked by audit.py as well.
        for matrix in report["matrixArtifactAudit"]:
            receipt = matrix["path"]
            root = receipt.removesuffix("qualification.json")
            qualification = json.loads(original.read(receipt))
            fixtures = {f["id"]: f for f in qualification["fixtures"]}
            for cell in qualification["nativeCells"]:
                parent = root + cell["artifact"]["path"].rsplit("/", 1)[0] + "/"
                for name, digest in fixtures[cell["id"]]["files"].items():
                    path = parent + name
                    data = original.read(path)
                    require(safe(path) and sha256(data) == digest, "changed retained matrix input")
                    files[path] = {"path": path, "bytes": len(data), "sha256": digest, "scope": "native-fixture-input"}
        public = json.loads(original.read("wasm/check/qualification.json"))
        fixtures = {f["id"]: f for f in public["fixtures"]}
        for cell in public["nativeCells"]:
            parent = "wasm/check/" + cell["artifact"]["path"].rsplit("/", 1)[0] + "/"
            for name, digest in fixtures[cell["id"]]["files"].items():
                path = parent + name
                data = original.read(path)
                require(safe(path) and sha256(data) == digest, "changed retained public input")
                files[path] = {"path": path, "bytes": len(data), "sha256": digest, "scope": "native-fixture-input"}

        rows = sorted(files.values(), key=lambda row: row["path"])
        inventory = {
            "schemaVersion": 1,
            "source": args.revision,
            "artifactId": report["artifactId"],
            "originalArtifactSha256": report["artifact"]["sha256"],
            "auditedArtifactReferences": references,
            "auditedArtifactPaths": artifact_paths,
            "nativeFixtureInputPaths": len(rows) - artifact_paths,
            "fileCount": len(rows),
            "expandedBytes": sum(r["bytes"] for r in rows),
            "inventorySha256": inventory_hash(rows),
            "files": rows,
        }
        bundle = args.output / "retained-binaries.tar.xz"
        with tarfile.open(bundle, "w:xz") as tar:
            # Keep every original path as an ordinary file. Adjacent equal
            # contents let xz avoid duplicating native/hosted executable bytes.
            for row in sorted(rows, key=lambda row: (row["sha256"], row["path"])):
                data = original.read(row["path"])
                info = tarfile.TarInfo(row["path"])
                info.mode = 0o644
                info.size = len(data)
                info.mtime = 0
                tar.addfile(info, io.BytesIO(data))
            data = json.dumps(inventory, sort_keys=True, indent=2).encode() + b"\n"
            info = tarfile.TarInfo("inventory.json")
            info.mode = 0o644
            info.size = len(data)
            info.mtime = 0
            tar.addfile(info, io.BytesIO(data))

    # Read every written member back; never infer preservation from tar success.
    seen = set()
    with tarfile.open(bundle, "r|xz") as tar:
        for member in tar:
            require(member.isfile() and safe(member.name) and member.name not in seen, "unsafe or duplicate saved member")
            seen.add(member.name)
            data = tar.extractfile(member).read()
            if member.name == "inventory.json":
                require(json.loads(data) == inventory, "saved inventory differs")
            else:
                require(member.name in files, "unexpected saved member")
                row = files[member.name]
                require(len(data) == row["bytes"] and sha256(data) == row["sha256"], "saved member readback differs")
    require(seen == set(files) | {"inventory.json"}, "saved member omitted")
    bundle_bytes = bundle.read_bytes()
    summary = {
        "status": "passed",
        "source": args.revision,
        "path": bundle.name,
        "bytes": len(bundle_bytes),
        "sha256": sha256(bundle_bytes),
        "fileCount": len(rows),
        "expandedBytes": inventory["expandedBytes"],
        "inventorySha256": inventory["inventorySha256"],
        "auditedArtifactReferences": references,
        "auditedArtifactPaths": artifact_paths,
        "nativeFixtureInputPaths": len(rows) - artifact_paths,
        "allMembersReadbackVerified": True,
        "regularFilesOnly": True,
        "underFiveMiB": len(bundle_bytes) < 5 * 1024 * 1024,
        "limits": ["Preserves executable and log bytes audited in report.json; this is not new execution.",
                   "Original Wasm compiler distribution binaries and absent native compiler executables are not included.",
                   "Use raw-receipts.tar.xz for original qualification reports and expected output/exit records."],
    }
    (args.output / "retained-binaries-inventory.json").write_text(json.dumps(inventory, sort_keys=True, indent=2) + "\n")
    (args.output / "retained-binaries-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
