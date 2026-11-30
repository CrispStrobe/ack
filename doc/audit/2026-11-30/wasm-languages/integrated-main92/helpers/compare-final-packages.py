#!/usr/bin/env python3
"""Compare the extracted four-language CP/M packages without changing either.

This is a qualification-session helper, not a release/build input. It checks all
34 non-manifest distribution files and all 68 decoded target payloads. Manifest
differences are allowed only for explicit host-build provenance after checking
the associated package bytes and fixed compiler identity. ZIP hashes are merely
recorded: this comparison does not assert ZIP reproducibility.
"""

import argparse
import base64
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys


ASSET_COUNT = 34
TARGET_COUNT = 68
HASH = re.compile(r"[0-9a-f]{64}")
REVISION = re.compile(r"[0-9a-f]{40}")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_entries(entries, label):
    require(isinstance(entries, list), label + " must be a list")
    result = {}
    for entry in entries:
        require(isinstance(entry, dict), label + " entry must be an object")
        path = entry.get("path")
        require(isinstance(path, str), label + " entry must have a path")
        require(path not in result, label + " has duplicate path " + path)
        result[path] = entry
    return result


def load_package(directory, revision):
    directory = directory.resolve(strict=True)
    entries = list(directory.iterdir())
    require(all(p.is_file() and not p.is_symlink() for p in entries),
            "package must contain only flat regular files")
    data = {p.name: p.read_bytes() for p in entries}
    require("manifest.json" in data, "manifest.json is absent")
    manifest_bytes = data.pop("manifest.json")
    manifest = json.loads(manifest_bytes)
    require(manifest.get("schemaVersion") == 1, "unsupported manifest schema")
    require(len(data) == ASSET_COUNT, f"expected {ASSET_COUNT} distribution files, got {len(data)}")
    inventory = unique_entries(manifest.get("files"), "manifest.files")
    require(set(inventory) == set(data), "manifest.files differs from actual directory inventory")
    for name, contents in data.items():
        require(inventory[name].get("bytes") == len(contents), "asset byte count mismatch: " + name)
        require(inventory[name].get("sha256") == digest(contents), "asset hash mismatch: " + name)

    source = manifest.get("source", {})
    require(isinstance(source.get("revision"), str) and REVISION.fullmatch(source["revision"]),
            "source revision must be an immutable full commit ID")
    require(source.get("dirty") is False and source.get("changedPaths") == [],
            "package was not built from a clean source tree")
    require(HASH.fullmatch(source.get("sourceTreeSha256", "")), "invalid source tree digest")
    if revision:
        require(source["revision"] == revision, "package source revision differs from requested candidate")

    toolchain = manifest.get("toolchain", {})
    version = toolchain.get("emscriptenVersion", "")
    compiler = toolchain.get("compilerSourceRevision", "")
    require(isinstance(version, str) and re.fullmatch(r"\d+\.\d+\.\d+", version),
            "invalid pinned Emscripten version")
    require(REVISION.fullmatch(compiler), "invalid pinned compiler source revision")
    require(REVISION.fullmatch(toolchain.get("expectedReleaseArchiveId", "")),
            "invalid expected SDK release archive ID")
    require(re.fullmatch(r"emcc \(Emscripten gcc/clang-like replacement \+ linker emulating GNU ld\) "
                        + re.escape(version) + r"(?:-git)? \(" + re.escape(compiler) + r"\)",
                        toolchain.get("emcc", "")),
            "compiler banner does not match the manifest's pinned version and source revision")
    for field in ("ackSha256", "emuSha256", "toolchainSha256"):
        require(HASH.fullmatch(manifest.get("native", {}).get(field, "")),
                "invalid native provenance hash: " + field)

    fs_name = manifest.get("filesystem")
    require(isinstance(fs_name, str) and fs_name in data, "filesystem is not a packaged file")
    filesystem = json.loads(data[fs_name])
    require(filesystem.get("schemaVersion") == 1, "unsupported target filesystem schema")
    encoded = unique_entries(filesystem.get("files"), "filesystem.files")
    fs_inventory = unique_entries(manifest.get("filesystemInventory"), "manifest.filesystemInventory")
    require(len(encoded) == TARGET_COUNT, f"expected {TARGET_COUNT} target files, got {len(encoded)}")
    require(manifest.get("filesystemFileCount") == TARGET_COUNT, "manifest target file count differs")
    require(set(encoded) == set(fs_inventory), "manifest target inventory differs from filesystem")
    payload = {}
    for name, entry in encoded.items():
        path = PurePosixPath(name)
        require(name.startswith("/ack/") and path.as_posix() == name
                and ".." not in path.parts and "\\" not in name and "\0" not in name,
                "noncanonical target path: " + name)
        require(isinstance(entry.get("data"), str), "target payload is not base64 text: " + name)
        contents = base64.b64decode(entry["data"], validate=True)
        metadata = fs_inventory[name]
        require(metadata.get("bytes") == len(contents), "target byte count mismatch: " + name)
        require(metadata.get("sha256") == digest(contents), "target hash mismatch: " + name)
        require(HASH.fullmatch(metadata.get("nativeSha256", "")), "invalid native target hash: " + name)
        if not name.endswith(".a"):
            require(metadata["nativeSha256"] == metadata["sha256"],
                    "non-archive payload was unexpectedly transformed: " + name)
        payload[name] = contents
    return {"directory": str(directory), "manifest": manifest,
            "manifestBytes": manifest_bytes, "assets": data, "payload": payload}


def compare_contents(left, right):
    files = []
    for path in sorted(set(left) | set(right)):
        a, b = left.get(path), right.get(path)
        files.append({"path": path, "identical": a is not None and b is not None and a == b,
                      "local": None if a is None else {"bytes": len(a), "sha256": digest(a)},
                      "ci": None if b is None else {"bytes": len(b), "sha256": digest(b)}})
    return {"localCount": len(left), "ciCount": len(right),
            "identicalCount": sum(f["identical"] for f in files),
            "allBytesIdentical": all(f["identical"] for f in files), "files": files}


def differences(left, right, path=()):
    if isinstance(left, dict) and isinstance(right, dict):
        for key in sorted(set(left) | set(right)):
            if key not in left or key not in right:
                yield path + (key,), left.get(key), right.get(key)
            else:
                yield from differences(left[key], right[key], path + (key,))
    elif isinstance(left, list) and isinstance(right, list) and len(left) == len(right):
        for i, (a, b) in enumerate(zip(left, right)):
            yield from differences(a, b, path + (i,))
    elif type(left) is not type(right) or left != right:
        yield path, left, right


def classify_manifest_difference(path, left, right):
    if len(path) == 2 and path[0] == "native" and path[1] in (
            "ackSha256", "emuSha256", "toolchainSha256"):
        return True, "Host-native build provenance; these native binaries/inventory are not distributed assets."
    if path == ("toolchain", "emcc"):
        a, b = left["manifest"]["toolchain"], right["manifest"]["toolchain"]
        pins = ("emscriptenVersion", "compilerSourceRevision", "expectedReleaseArchiveId")
        if all(a[k] == b[k] for k in pins):
            return True, "Compiler banner spelling differs; both banners validate against identical version, source revision and release pin."
    if len(path) == 3 and path[0] == "filesystemInventory" and path[2] == "nativeSha256":
        a = left["manifest"]["filesystemInventory"][path[1]]
        b = right["manifest"]["filesystemInventory"][path[1]]
        if a["path"] == b["path"] and a["path"].endswith(".a"):
            name = a["path"]
            if left["payload"][name] == right["payload"][name]:
                return True, ("Raw native archive provenance differs while the packaged canonical archive is byte-identical. "
                              "The builder normalizes member metadata only; raw native archive bytes were not compared here.")
    return False, "Difference is outside the allowed host-build provenance fields."


def file_identity(path):
    data = path.read_bytes()
    return {"path": str(path.resolve()), "bytes": len(data), "sha256": digest(data)}


def read_receipt(path, package):
    receipt = json.loads(path.read_text())
    require(receipt.get("source") == package["manifest"]["source"],
            "build receipt source differs from its package")
    require(receipt.get("manifestSha256") == digest(package["manifestBytes"]),
            "build receipt does not identify its package manifest")
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", type=Path, required=True, help="extracted local package directory")
    parser.add_argument("--ci", type=Path, required=True, help="extracted CI package directory")
    parser.add_argument("--revision", required=True, help="expected immutable source commit")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--local-receipt", type=Path)
    parser.add_argument("--ci-receipt", type=Path)
    parser.add_argument("--local-zip", type=Path)
    parser.add_argument("--ci-zip", type=Path)
    args = parser.parse_args()
    if not REVISION.fullmatch(args.revision):
        parser.error("--revision requires a full lowercase 40-digit commit ID")
    report = {"schemaVersion": 1, "requestedRevision": args.revision,
              "scope": "Exact extracted assets and decoded target payloads; provenance attribution only for manifest differences.",
              "zipReproducibilityClaimed": False, "errors": []}
    packages = {}
    for label in ("local", "ci"):
        try:
            package = load_package(getattr(args, label), args.revision)
            packages[label] = package
            report[label] = {"directory": package["directory"],
                             "source": package["manifest"]["source"],
                             "manifestSha256": digest(package["manifestBytes"]),
                             "toolchain": package["manifest"]["toolchain"],
                             "native": package["manifest"]["native"]}
        except (OSError, ValueError, TypeError, KeyError) as error:
            report["errors"].append(f"{label}: {error}")
    if len(packages) == 2:
        left, right = packages["local"], packages["ci"]
        report["distribution"] = compare_contents(left["assets"], right["assets"])
        report["targetPayload"] = compare_contents(left["payload"], right["payload"])
        manifest_differences = []
        for path, a, b in differences(left["manifest"], right["manifest"]):
            allowed, reason = classify_manifest_difference(path, left, right)
            manifest_differences.append({"path": list(path), "local": a, "ci": b,
                                         "allowedProvenanceDifference": allowed, "reason": reason})
        report["manifest"] = {"bytesIdentical": left["manifestBytes"] == right["manifestBytes"],
                              "allDifferencesAttributed": all(d["allowedProvenanceDifference"] for d in manifest_differences),
                              "differences": manifest_differences}
        if not report["distribution"]["allBytesIdentical"]:
            report["errors"].append("One or more non-manifest distribution files differ.")
        if not report["targetPayload"]["allBytesIdentical"]:
            report["errors"].append("One or more decoded target payload files differ.")
        if not report["manifest"]["allDifferencesAttributed"]:
            report["errors"].append("One or more manifest differences are not host-build provenance.")

    receipts = {}
    for label in ("local", "ci"):
        package = packages.get(label)
        receipt_path = getattr(args, label + "_receipt")
        archive_path = getattr(args, label + "_zip")
        try:
            if receipt_path and package:
                receipts[label] = read_receipt(receipt_path, package)
                report[label]["receipt"] = file_identity(receipt_path)
                report[label]["nativeBuildTools"] = receipts[label].get("nativeBuildTools")
            if archive_path:
                report.setdefault(label, {})["zipIdentityOnly"] = file_identity(archive_path)
                if label in receipts:
                    expected = receipts[label].get("archive", {})
                    actual = report[label]["zipIdentityOnly"]
                    require(expected.get("sha256") == actual["sha256"] and expected.get("bytes") == actual["bytes"],
                            "ZIP does not match its build receipt")
        except (OSError, ValueError, TypeError, KeyError) as error:
            report["errors"].append(f"{label} provenance: {error}")
    if len(receipts) == 2:
        report["nativeBuildToolDifferences"] = [{"path": list(path), "local": a, "ci": b}
            for path, a, b in differences(receipts["local"].get("nativeBuildTools"),
                                           receipts["ci"].get("nativeBuildTools"))]
    report["passed"] = len(packages) == 2 and not report["errors"]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"passed": report["passed"], "revision": args.revision,
                      "distributionIdentical": report.get("distribution", {}).get("identicalCount"),
                      "targetPayloadIdentical": report.get("targetPayload", {}).get("identicalCount"),
                      "manifestDifferenceCount": len(report.get("manifest", {}).get("differences", [])),
                      "errors": report["errors"], "report": str(args.output)}, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
