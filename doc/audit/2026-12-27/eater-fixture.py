#!/usr/bin/env python3
"""Recreate the recorded test-only rc.9 package in a fresh directory."""
import argparse
import base64
import hashlib
import json
from pathlib import Path


def checked(data, digest, name):
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"{name} differs from the Eater replay")
    return data


def encode(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("brickwright", type=Path)
    parser.add_argument("sdk", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    base = args.brickwright / "overlay/scratch-gui/static/ack-wasm-cpm"
    receipt = json.loads(Path(__file__).with_name("eater-code.json").read_bytes())["code"]
    change = receipt["testOnlyRuntimeOverride"]
    manifest = json.loads(checked((base / "manifest.json").read_bytes(),
                                  change["baseManifestSha256"], "base manifest"))
    startup = args.sdk / "share/ack/eater65c02/c-ansi.o"
    replacement = checked(startup.read_bytes(), change["after"], startup)

    # Keep the original compiler revision and identify the runtime separately.
    manifest["testOnlyRuntimeOverride"] = change
    args.output.mkdir()
    for item in manifest["files"]:
        path = item["path"]
        data = checked((base / path).read_bytes(), item["sha256"], path)
        if path == manifest["filesystem"]:
            fs = json.loads(data)
            entry, = (e for e in fs["files"] if e["path"] == change["path"])
            info, = (e for e in manifest["filesystemInventory"] if e["path"] == change["path"])
            checked(base64.b64decode(entry["data"], validate=True), change["before"], change["path"])
            entry["data"] = base64.b64encode(replacement).decode("ascii")
            info.update(sha256=change["after"], nativeSha256=change["after"])
            data = encode(fs)
            item.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        (args.output / path).write_bytes(data)
    result = checked(encode(manifest), receipt["manifestSha256"], "test manifest")
    (args.output / "manifest.json").write_bytes(result)


if __name__ == "__main__":
    main()
