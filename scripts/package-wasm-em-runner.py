#!/usr/bin/env python3
"""Extract the versioned, standalone full EM runner from a built ACK Wasm SDK."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import tempfile
import zipfile


INTERPRETER = "/ack/lib/ack/em_int"
STAGE = {"module": "stage-em-int.mjs", "wasm": "stage-em-int.wasm"}
# Preserve the exact v1 adapter shipped by a previously published SDK.
# Unknown variants still require explicit review before repackaging.
PREVIOUS_V1_ADAPTERS = {
    "4c0189652c30ac610dfd5e04156720e639a44ad5f053b6a17e670bba39356927",  # session capabilities before clock discovery
    "9545ff9815e7bf15743679dfe83624ee3f5d795fe4b8ef578650080610711161",  # before session capabilities
    "694d5adb904f546c2f9667b061f9ef63619f5ce2e3111197a65a7e507c1debe7",  # before shared request validation
    "392a276c04c21d82384322411116da73bfca27bd1a96fcbc0dc2763d4abbc7f3",  # before EM64 file helpers (rc.3)
    "46c009ae16b1168320156676dd82cda35d8c51d348a27f3d0aaa4f38a2b312d3",  # before EM22 arguments (dca0891d1)
}
# em-runtime imports asset helpers from cpm-runtime, which imports cpm.mjs.
# The CP/M emulator binary, compiler stages and virtual SDK are independent.
ASSETS = {
    "em.mjs", "em-worker.mjs", "em-runtime.mjs", "cpm-runtime.mjs", "cpm.mjs",
    *STAGE.values(),
    "ACK-Copyright.txt", "Emscripten-LICENSE.txt", "musl-COPYRIGHT.txt",
    "compiler-rt-LICENSE.txt", "libunwind-LICENSE.txt", "libcxxabi-LICENSE.txt",
}
SHA256 = re.compile(r"[a-f0-9]{64}")
MEMBER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")


def digest_stream(stream):
    digest = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(block)
    return digest.hexdigest()


def verified_payload(archive):
    names = archive.namelist()
    if len(names) != len(set(names)) or any(not MEMBER.fullmatch(name) for name in names):
        raise ValueError("SDK ZIP members must have unique flat names")
    manifest_bytes = archive.read("manifest.json")
    parent = json.loads(manifest_bytes)
    if parent.get("schemaVersion") != 1 or parent.get("stages", {}).get(INTERPRETER) != STAGE:
        raise ValueError("SDK manifest must supply the full EM interpreter stage")
    source = parent.get("source", {})
    if (not re.fullmatch(r"[a-f0-9]{40}", source.get("revision", ""))
            or not SHA256.fullmatch(source.get("sourceTreeSha256", ""))):
        raise ValueError("SDK manifest lacks a source revision or tree digest")
    if (source.get("repository") != "https://github.com/CrispStrobe/ack"
            or source.get("dirty") is not False or source.get("changedPaths") != []):
        raise ValueError("standalone distribution requires a clean CrispStrobe/ack source receipt")
    toolchain = parent.get("toolchain", {})
    if (not toolchain.get("emscriptenVersion")
            or not re.fullmatch(r"[a-f0-9]{40}", toolchain.get("compilerSourceRevision", ""))):
        raise ValueError("SDK manifest lacks Emscripten toolchain identity")

    payload = {}
    inventory = {}
    for entry in parent["files"]:
        name = entry["path"]
        if name in inventory or name == "manifest.json":
            raise ValueError(f"duplicate or recursive SDK inventory entry: {name}")
        member = archive.getinfo(name)
        if (type(entry["bytes"]) is not int or member.file_size != entry["bytes"]
                or not SHA256.fullmatch(entry["sha256"])):
            raise ValueError(f"invalid SDK size/SHA-256 metadata: {name}")
        if name in ASSETS:
            data = archive.read(member)
            payload[name] = data
            digest = hashlib.sha256(data).hexdigest()
        else:
            with archive.open(member) as stream:
                digest = digest_stream(stream)
        if digest != entry["sha256"]:
            raise ValueError(f"SDK SHA-256 mismatch: {name}")
        inventory[name] = {"path": name, "bytes": member.file_size, "sha256": digest}
    if set(names) != set(inventory) | {"manifest.json"}:
        raise ValueError("SDK manifest inventory differs from ZIP contents")
    if set(payload) != ASSETS:
        raise ValueError("SDK lacks full runner assets: " + ", ".join(sorted(ASSETS - payload.keys())))
    # Older unversioned SDKs also used the name em.mjs. Bind v1 to the actual
    # public adapter implementing version-3 image admission and budget requests.
    adapter = Path(__file__).resolve().parents[1] / "wasm" / "em.mjs"
    if (inventory["em.mjs"]["sha256"] not in PREVIOUS_V1_ADAPTERS
            and payload["em.mjs"] != adapter.read_bytes()):
        raise ValueError("unsupported SDK public EM adapter for runner API version 1")
    if not payload[STAGE["wasm"]].startswith(b"\x00asm\x01\x00\x00\x00"):
        raise ValueError("full EM interpreter payload lacks a WebAssembly v1 header")

    manifest = {
        "schemaVersion": 1, "kind": "ack-full-em-runner-wasm",
        "source": source, "toolchain": toolchain,
        "parentManifestSha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "stages": {INTERPRETER: STAGE},
        "runner": {
            "runtimeVersion": 1, "apiVersion": 1, "profileVersion": 1, "imageVersion": 3,
            "models": ["em22", "em44"], "entrypoint": "em.mjs", "factory": "createEmRunner",
            "instructionBudget": {"option": "instructionLimit", "error": "INSTRUCTION_LIMIT"},
        },
        "files": [inventory[name] for name in sorted(payload)],
    }
    return payload, manifest


def package(source, output, expected_hash):
    if source.resolve() == output.resolve():
        raise ValueError("choose an output path separate from the SDK archive")
    with source.open("rb") as stream:
        archive_hash = digest_stream(stream)
        if expected_hash is not None and archive_hash != expected_hash:
            raise ValueError("SDK archive SHA-256 differs from --package-sha256")
        with zipfile.ZipFile(stream) as archive:
            payload, manifest = verified_payload(archive)
    manifest["parentArchiveSha256"] = archive_hash
    payload["manifest.json"] = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temporary:
        path = Path(temporary) / "runner.zip"
        with zipfile.ZipFile(path, "w") as archive:
            for name, data in sorted(payload.items()):
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        path.replace(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True, help="built ACK Wasm SDK ZIP")
    parser.add_argument("--package-sha256", help="expected SDK ZIP SHA-256 from a trusted receipt")
    parser.add_argument("--output", type=Path, required=True, help="standalone runner ZIP to write")
    args = parser.parse_args()
    try:
        package(args.package, args.output, args.package_sha256)
    except (KeyError, OSError, TypeError, AttributeError, ValueError, zipfile.BadZipFile) as error:
        parser.exit(1, f"Cannot package full EM runner: {error}\n")
    print(args.output)


if __name__ == "__main__":
    main()
