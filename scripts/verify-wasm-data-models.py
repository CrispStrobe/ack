#!/usr/bin/env python3
"""Verify declared layouts against current source and decoded package bytes."""

import argparse
import base64
import hashlib
import json
from pathlib import Path

from target_data_model import verify_data_model

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical_entries(entries):
    require(isinstance(entries, list), "package omits filesystem entries")
    seen = set()
    for entry in entries:
        require(isinstance(entry, dict), "invalid filesystem entry")
        path = entry.get("path")
        require(isinstance(path, str) and path.startswith("/ack/")
                and all(part not in ("", ".", "..") for part in path.split("/")[1:])
                and "\\" not in path and "\0" not in path,
                "noncanonical filesystem path")
        require(path not in seen, "duplicate filesystem path: " + path)
        seen.add(path)


def verify_package_models(package, root=ROOT):
    manifest_path = package / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    require(type(manifest.get("schemaVersion")) is int and manifest["schemaVersion"] == 1,
            "unsupported package manifest")
    caps = manifest.get("capabilities", {})
    require(type(caps.get("dataModelSchemaVersion")) is int
            and caps["dataModelSchemaVersion"] == 1, "package must declare data model schema 1")
    targets = caps.get("targets")
    details = caps.get("targetDetails")
    require(isinstance(targets, list) and targets and all(isinstance(t, str) for t in targets)
            and len(targets) == len(set(targets)), "invalid package target IDs")
    require(isinstance(details, dict) and set(details) == set(targets), "incomplete package target details")
    inventory = manifest.get("filesystemInventory")
    canonical_entries(inventory)
    require(manifest.get("filesystem") == "filesystem.json", "unsupported package filesystem path")
    fs_path = package / "filesystem.json"
    filesystem = json.loads(fs_path.read_text())
    require(type(filesystem.get("schemaVersion")) is int and filesystem["schemaVersion"] == 1,
            "unsupported package filesystem")
    canonical_entries(filesystem.get("files"))
    verified = {}
    for target in targets:
        require(isinstance(details[target], dict), "invalid target detail")
        model = details[target].get("dataModel")
        verify_data_model(root, target, model)
        for field, virtual in (("descriptor", "/ack/share/ack/descr/" + target),
                               ("frontend", "/ack/share/ack/descr/fe")):
            source = model[field]
            entries = [item for item in inventory if isinstance(item, dict) and item.get("path") == virtual]
            payloads = [item for item in filesystem["files"] if isinstance(item, dict) and item.get("path") == virtual]
            require(len(entries) == len(payloads) == 1, "missing or duplicate descriptor: " + virtual)
            encoded = payloads[0].get("data")
            require(isinstance(encoded, str), "invalid encoded descriptor: " + virtual)
            data = base64.b64decode(encoded, validate=True)
            digest = hashlib.sha256(data).hexdigest()
            require(data == (root / source["path"]).read_bytes(), "decoded descriptor differs from source: " + virtual)
            entry = entries[0]
            require(digest == source["sha256"] == entry.get("sha256") == entry.get("nativeSha256")
                    and type(entry.get("bytes")) is int and entry["bytes"] == len(data),
                    "descriptor inventory or source digest mismatch: " + virtual)
            verified[virtual] = {"sourcePath": source["path"], "bytes": len(data), "sha256": digest}
    return {"schemaVersion": 1, "status": "passed", "targets": targets,
            "scope": "Declared layouts and descriptor bytes; not compiler execution or type semantics.",
            "manifestSha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
            "filesystemSha256": hashlib.sha256(fs_path.read_bytes()).hexdigest(),
            "descriptors": verified}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    # A rejected package must not leave a receipt from an earlier success.
    if args.output:
        args.output.unlink(missing_ok=True)
    try:
        report = verify_package_models(args.package.resolve())
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.error(str(error))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(f"Package data models: {len(report['targets'])} targets, {len(report['descriptors'])} source-matched descriptors")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
