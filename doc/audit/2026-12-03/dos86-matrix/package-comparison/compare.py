#!/usr/bin/env python3
"""Compare newly retained full package bytes to the qualified prior manifest.

The previous package was independently audited at 4c9ee7a2; this comparison
uses its authenticated retained SHA-256 inventory, not a new download of its
195 MB outer artifact. The new package's actual bytes are rehashed here.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile
import zipfile

OLD = "4c9ee7a2d19df66f12568a034bdc3f3c14e91806"
NEW = "7da0314f44e7902cfb914c183a2befd2158b3475"
RECEIPTS = "doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/wasm/completed-main"
HARNESS_CHANGES = {".github/workflows/wasm.yml", "scripts/dos_execution.py",
                   "scripts/test-wasm-targets.py", "tests/wasm/dos-execution.py"}


def require(value, message):
    if not value:
        raise RuntimeError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def identity(data):
    return {"bytes": len(data), "sha256": sha(data)}


def indexed(rows):
    require(len({row["path"] for row in rows}) == len(rows), "duplicate inventory path")
    return {row["path"]: {key: value for key, value in row.items() if key != "path"} for row in rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--new-package", type=Path, required=True)
    parser.add_argument("--new-audit", type=Path,
                        help="independent full-source/execution audit summary; package-audit/summary.json must accompany it")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    output = (args.output or root / ".obj/dos86-package-comparison").resolve()
    output.mkdir(parents=True, exist_ok=True)
    report = {"schemaVersion": 1, "status": "running", "previousSource": OLD, "newSource": NEW,
        "verifierSha256": sha(Path(__file__).read_bytes()),
        "limits": ["Old package identities come from its previously audited retained manifest; no previous executable bytes were downloaded again.",
                   "Actual new ZIP entries and decoded payloads are rehashed and compared to that authenticated inventory.",
                   "This is a package identity comparison, not new native-host qualification or cross-host build reproducibility.",
                   "Source, native build provenance and original archive metadata keep their separate identities."]}
    try:
        prior_root = root / RECEIPTS
        index = json.loads((prior_root / "retained-receipts.json").read_text())
        tar_path = prior_root / "retained-receipts.tar.xz"
        tar_bytes = tar_path.read_bytes()
        require(identity(tar_bytes) == {key: index[key] for key in ("bytes", "sha256")}, "previous retained archive differs")
        report["previousRetainedArchive"] = {"path": RECEIPTS + "/retained-receipts.tar.xz", **identity(tar_bytes)}
        previous = {}
        with tarfile.open(tar_path) as archive:
            require(len(archive.getnames()) == len(set(archive.getnames())), "duplicate previous receipt member")
            for name in ("full-manifest.json", "full-build-receipt.json"):
                data = archive.extractfile(name).read()
                require(identity(data) == index["members"][name], "previous retained member differs: " + name)
                (output / ("previous-" + name)).write_bytes(data)
                previous[name] = json.loads(data)
        old = previous["full-manifest.json"]
        build = previous["full-build-receipt.json"]
        old_raw = (output / "previous-full-manifest.json").read_bytes()
        require(old["source"]["revision"] == OLD and old["source"]["dirty"] is False
                and build["source"] == old["source"] and build["manifestSha256"] == sha(old_raw), "previous source/receipt mismatch")
        require(len(old["files"]) == 145 and len(old["filesystemInventory"]) == 551, "previous package scope differs")
        previous_summary = json.loads((prior_root / "summary.json").read_text())
        require(previous_summary["source"] == OLD and previous_summary["packages"]["full"]["manifest"] == identity(old_raw),
                "previous audit/source binding differs")
        old_zip = {key: build["archive"][key] for key in ("bytes", "sha256")}
        require(old_zip == previous_summary["packages"]["full"]["archive"], "previous ZIP receipt/audit mismatch")
        report["previousPackage"] = {**old_zip, "workflowRun": previous_summary["workflowRun"],
                                     "outerArtifact": previous_summary["artifact"]}
        report["previousManifest"] = {"path": "previous-full-manifest.json", **identity(old_raw), "source": old["source"]}
        new_raw = args.new_package.read_bytes()
        report["newPackage"] = {"path": str(args.new_package.resolve()), **identity(new_raw)}
        with zipfile.ZipFile(args.new_package) as archive:
            names = archive.namelist()
            require(len(names) == len(set(names)), "duplicate new ZIP member")
            require(archive.testzip() is None, "new ZIP CRC failure")
            manifest_bytes = archive.read("manifest.json")
            new = json.loads(manifest_bytes)
            (output / "new-full-manifest.json").write_bytes(manifest_bytes)
            require(new["source"]["revision"] == NEW and new["source"]["dirty"] is False
                    and new["source"]["changedPaths"] == [], "new package source boundary differs")
            report["newManifest"] = {"path": "new-full-manifest.json", **identity(manifest_bytes), "source": new["source"]}
            report["manifestBytesIdentical"] = old_raw == manifest_bytes
            report["zipIdentityMatchesPreviousReceipt"] = identity(new_raw) == old_zip
            if args.new_audit:
                report["newIndependentAudits"] = {}
                for label, path in (("execution", args.new_audit),
                                    ("package", args.new_audit.parent / "package-audit/summary.json")):
                    audit_bytes = path.read_bytes()
                    audit = json.loads(audit_bytes)
                    require(audit["status"] == "passed" and audit["source"] == NEW,
                            "new independent audit source/status mismatch")
                    report["newIndependentAudits"][label] = {
                        "path": str(path.resolve()), **identity(audit_bytes),
                        "source": audit["source"], "workflowRun": audit["workflowRun"],
                        "outerArtifact": audit["artifact"]}
                    if label == "package":
                        require(audit["packages"]["full"]["archive"] == identity(new_raw)
                                and audit["packages"]["full"]["manifest"] == identity(manifest_bytes)
                                and audit["packages"]["full"]["source"] == new["source"],
                                "independent new package audit identifies different bytes/source")
            require(set(names) == {"manifest.json", *(row["path"] for row in new["files"])}, "new ZIP membership differs from manifest")
            actual_files = {name: identity(archive.read(name)) for name in names if name != "manifest.json"}
            require(actual_files == indexed(new["files"]), "new actual asset bytes differ from new inventory")
            prior_files = indexed(old["files"])
            file_changes = {name: {"previous": prior_files.get(name), "new": actual_files.get(name)}
                            for name in sorted(set(prior_files) | set(actual_files)) if prior_files.get(name) != actual_files.get(name)}
            report["assetComparison"] = {"previousCount": len(prior_files), "newCount": len(actual_files),
                "identicalCount": sum(prior_files.get(name) == value for name, value in actual_files.items()), "differences": file_changes}
            payloads = json.loads(archive.read(new["filesystem"]))["files"]
            require(len({row["path"] for row in payloads}) == len(payloads), "duplicate decoded payload")
            actual_payloads = {row["path"]: identity(base64.b64decode(row["data"], validate=True)) for row in payloads}
            projected = lambda manifest: {row["path"]: {key: row[key] for key in ("bytes", "sha256")}
                                          for row in manifest["filesystemInventory"]}
            require(actual_payloads == projected(new), "new decoded payload differs from new manifest")
            prior_payloads = projected(old)
            payload_changes = {name: {"previous": prior_payloads.get(name), "new": actual_payloads.get(name)}
                for name in sorted(set(prior_payloads) | set(actual_payloads)) if prior_payloads.get(name) != actual_payloads.get(name)}
            archives = [name for name in actual_payloads if name.endswith(".a")]
            report["payloadComparison"] = {"previousCount": len(prior_payloads), "newCount": len(actual_payloads),
                "identicalCount": sum(prior_payloads.get(name) == value for name, value in actual_payloads.items()),
                "archives": len(archives), "identicalArchives": sum(name not in payload_changes for name in archives),
                "differences": payload_changes}
            functional_keys = set(old) | set(new)
            functional_keys -= {"source", "native", "filesystemInventory"}
            report["functionalManifestDifferences"] = [key for key in sorted(functional_keys) if old.get(key) != new.get(key)]
            old_native = {row["path"]: row["nativeSha256"] for row in old["filesystemInventory"]}
            new_native = {row["path"]: row["nativeSha256"] for row in new["filesystemInventory"]}
            report["nativePayloadHashDifferences"] = [{"path": name, "previous": old_native.get(name), "new": new_native.get(name)}
                for name in sorted(set(old_native) | set(new_native)) if old_native.get(name) != new_native.get(name)]
            report["nativeArchiveProvenanceComparison"] = {
                "changedRawArchiveHashes": sum(row["path"].endswith(".a") for row in report["nativePayloadHashDifferences"]),
                "changedOtherRawPayloadHashes": [row["path"] for row in report["nativePayloadHashDifferences"] if not row["path"].endswith(".a")],
                "scope": "Raw native hashes are retained manifest provenance; complete normalized archive hashes are checked separately. Old raw native archives were not downloaded again; no raw-header byte comparison or native-host qualification is claimed."}
            report["nativeProvenance"] = {"previous": old["native"], "new": new["native"]}
            changes = subprocess.check_output(["git", "-C", str(root), "diff", "--name-only", OLD, NEW], text=True).splitlines()
            non_docs = [name for name in changes if not name.startswith("doc/") and name not in ("PLAN.md", "README.md")]
            require(set(non_docs) == HARNESS_CHANGES, "source changes exceed reviewed DOS harness scope")
            report["sourceChanges"] = {"documentationPaths": len(changes) - len(non_docs),
                                      "harnessPaths": non_docs, "compilerRuntimeChanges": []}
            require(not file_changes and not payload_changes and not report["functionalManifestDifferences"],
                    "package identities changed beyond recorded provenance")
            require(len(actual_files) == 145 and len(actual_payloads) == 551 and len(archives) == 218, "new full package scope differs")
        report["status"] = "passed"
    except Exception as error:
        report.update(status="failed", error=str(error))
        raise
    finally:
        (output / "comparison.json").write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps({key: value for key, value in report.items() if key != "nativePayloadHashDifferences"}, indent=2))


if __name__ == "__main__":
    main()
