#!/usr/bin/env python3
"""Compare two independently audited c97d283d package builds, without normalization."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile

REVISION = "c97d283d8df9c5500991f0750dde1b30de3207ed"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def read_zip(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)), "duplicate ZIP entries")
        require(all(name and name not in {".", ".."} and "/" not in name
                    and "\\" not in name for name in names), "non-flat ZIP entries")
        require(archive.testzip() is None, "ZIP CRC mismatch")
        return {name: archive.read(name) for name in names}


def read_package(data):
    files = read_zip(data)
    manifest = json.loads(files["manifest.json"])
    source = manifest["source"]
    require(source["revision"] == REVISION and source["dirty"] is False
            and source["changedPaths"] == [], "source revision/dirty mismatch")
    entries = manifest["files"]
    require(len(entries) == len({row["path"] for row in entries}), "duplicate manifest entries")
    require(set(files) == {"manifest.json", *(row["path"] for row in entries)},
            "package/manifest membership mismatch")
    for row in entries:
        require(identity(files[row["path"]]) == {key: row[key] for key in ("bytes", "sha256")},
                "manifest file bytes mismatch: " + row["path"])
    fs = json.loads(files[manifest["filesystem"]])
    payloads = {}
    for row in fs["files"]:
        require(row["path"] not in payloads, "duplicate filesystem payload")
        payloads[row["path"]] = base64.b64decode(row["data"], validate=True)
    inventory = manifest["filesystemInventory"]
    require(len(inventory) == len(payloads) == manifest["filesystemFileCount"],
            "payload count mismatch")
    require({row["path"]: {key: row[key] for key in ("bytes", "sha256")} for row in inventory}
            == {name: identity(value) for name, value in payloads.items()},
            "payload inventory mismatch")
    return files, manifest, payloads


def compare_bytes(left, right):
    shared = set(left) & set(right)
    changed = sorted(name for name in shared if left[name] != right[name])
    return {
        "mainOnly": sorted(set(left) - set(right)),
        "consumerOnly": sorted(set(right) - set(left)),
        "identicalFiles": len(shared) - len(changed),
        "differentFiles": [{"path": name, "main": identity(left[name]),
                            "consumer": identity(right[name])} for name in changed],
    }


def json_differences(left, right, path=""):
    if type(left) is not type(right):
        return [{"path": path, "main": left, "consumer": right}]
    if isinstance(left, dict):
        differences = []
        for key in sorted(set(left) | set(right)):
            child = path + "/" + key.replace("~", "~0").replace("/", "~1")
            if key not in left or key not in right:
                differences.append({"path": child, "main": left.get(key),
                                    "consumer": right.get(key), "missingField": True})
            else:
                differences.extend(json_differences(left[key], right[key], child))
        return differences
    if isinstance(left, list):
        if len(left) != len(right):
            return [{"path": path, "main": left, "consumer": right}]
        return [difference for index, (a, b) in enumerate(zip(left, right))
                for difference in json_differences(a, b, path + "/" + str(index))]
    return [] if left == right else [{"path": path, "main": left, "consumer": right}]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--main-package", type=Path, required=True)
    parser.add_argument("--main-audit", type=Path, required=True)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--consumer-artifact", type=Path)
    inputs.add_argument("--consumer-package", type=Path)
    parser.add_argument("--consumer-audit", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--preserve-consumer-package", type=Path)
    args = parser.parse_args()
    main_audit_bytes = args.main_audit.read_bytes()
    consumer_audit_bytes = args.consumer_audit.read_bytes()
    main_audit = json.loads(main_audit_bytes)
    consumer_audit = json.loads(consumer_audit_bytes)
    require(main_audit["status"] == consumer_audit["status"] == "passed", "audit did not pass")
    require(main_audit["expectedRevision"] == consumer_audit["sourceRevision"] == REVISION,
            "audit source mismatch")
    main_bytes = args.main_package.read_bytes()
    require(identity(main_bytes) == main_audit["fullPackage"]["archive"], "main package identity mismatch")
    if args.consumer_artifact:
        outer_bytes = args.consumer_artifact.read_bytes()
        require(identity(outer_bytes) == {"bytes": consumer_audit["outerBytes"],
                                         "sha256": consumer_audit["outerSha256"]},
                "consumer artifact identity mismatch")
        outer = read_zip(outer_bytes)
        require(set(outer) == {"ack-wasm.zip", "manifest.json", "build-receipt.json", "SHA256SUMS"},
                "consumer artifact membership differs")
        consumer_bytes = outer["ack-wasm.zip"]
    else:
        outer = None
        consumer_bytes = args.consumer_package.read_bytes()
    require(identity(consumer_bytes) == {"bytes": consumer_audit["packageBytes"],
                                        "sha256": consumer_audit["packageSha256"]},
            "consumer package identity mismatch")
    main_files, main_manifest, main_payloads = read_package(main_bytes)
    consumer_files, consumer_manifest, consumer_payloads = read_package(consumer_bytes)
    require(main_manifest["source"] == consumer_manifest["source"] == main_audit["sourceIdentity"],
            "source inventories differ")
    require(main_manifest["source"]["sourceTreeSha256"] == consumer_audit["sourceInventorySha256"],
            "consumer source inventory differs")
    if outer:
        require(outer["manifest.json"] == consumer_files["manifest.json"], "consumer outer manifest differs")
        receipt = json.loads(outer["build-receipt.json"])
        require({key: receipt["archive"][key] for key in ("bytes", "sha256")} == identity(consumer_bytes)
                and receipt["manifestSha256"] == identity(consumer_files["manifest.json"])["sha256"]
                and receipt["source"] == consumer_manifest["source"], "consumer build receipt differs")
    files = compare_bytes(main_files, consumer_files)
    payloads = compare_bytes(main_payloads, consumer_payloads)
    differences = json_differences(main_manifest, consumer_manifest)
    known_provenance = {"/native/ackSha256", "/native/emuSha256", "/native/toolchainSha256"}
    for row in differences:
        parts = row["path"].split("/")
        row["classification"] = "provenance" if (
            not row.get("missingField") and (row["path"] in known_provenance or
            len(parts) == 4 and parts[1] == "filesystemInventory" and parts[2].isdigit()
            and parts[3] == "nativeSha256")) else "other"
    payload_files_equal = (not files["mainOnly"] and not files["consumerOnly"]
                           and all(row["path"] == "manifest.json" for row in files["differentFiles"]))
    all_payloads_equal = not payloads["mainOnly"] and not payloads["consumerOnly"] and not payloads["differentFiles"]
    report = {
        "schemaVersion": 1,
        "status": "compared",
        "sourceRevision": REVISION,
        "source": main_manifest["source"],
        "inputs": {
            "main": {"audit": identity(main_audit_bytes), "runId": main_audit["runId"],
                     "jobId": main_audit["jobId"], "artifactId": main_audit["artifactId"],
                     "artifact": main_audit["artifact"], "package": identity(main_bytes)},
            "consumer": {"audit": identity(consumer_audit_bytes), "runId": consumer_audit["workflow"],
                         "jobId": consumer_audit["job"], "artifactId": consumer_audit["artifact"],
                         "artifact": {"bytes": consumer_audit["outerBytes"], "sha256": consumer_audit["outerSha256"]},
                         "package": identity(consumer_bytes)},
        },
        "packageArchivesByteIdentical": main_bytes == consumer_bytes,
        "packageFiles": files,
        "decodedFilesystemPayloads": payloads,
        "manifestDifferences": differences,
        "allNonManifestPackageFilesByteIdentical": payload_files_equal,
        "allDecodedFilesystemPayloadsByteIdentical": all_payloads_equal,
        "manifestDifferencesOnlyKnownProvenance": all(row["classification"] == "provenance" for row in differences),
        "limits": ["Compares retained outputs of two independent builds at this exact source revision; does not run either build again.",
                   "This pair alone does not establish cross-host or general reproducibility.",
                   "No ZIP, file or decoded filesystem payload bytes are normalized by this comparison."],
    }
    if args.preserve_consumer_package:
        args.preserve_consumer_package.write_bytes(consumer_bytes)
        report["preservedConsumerPackage"] = {"path": args.preserve_consumer_package.name, **identity(consumer_bytes)}
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: report[key] for key in ["status", "packageArchivesByteIdentical", "allNonManifestPackageFilesByteIdentical",
                                                    "allDecodedFilesystemPayloadsByteIdentical", "manifestDifferencesOnlyKnownProvenance"]}, indent=2))


if __name__ == "__main__":
    main()
