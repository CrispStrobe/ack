"""Verify the retained three-target package directly from its ZIP and build receipt."""
import base64
import hashlib
import json
import lzma
from pathlib import Path
import subprocess
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
SOURCE = "9d09858a141649a6916014aa50e6125f2d3f5170"
TREE = "4cb72f063a269d439ae7b03d87766ebe924f8305"
SOURCE_ASSETS = (
    "ack.mjs", "runtime.mjs", "worker.mjs", "offline.mjs", "cpm.mjs",
    "cpm-worker.mjs", "cpm-runtime.mjs", "em.mjs", "em-worker.mjs",
    "em-runtime.mjs", "editor.mjs", "index.html", "offline-worker.js",
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


receipt = json.loads(lzma.decompress((ROOT / "build-receipt.json.xz").read_bytes()))
package = ROOT / "ack-wasm-em22-em44-cpm.zip"
assert package.stat().st_size == receipt["archive"]["bytes"]
assert digest(package.read_bytes()) == receipt["archive"]["sha256"]
assert git("rev-parse", SOURCE + "^{tree}").decode().strip() == TREE
with ZipFile(package) as archive:
    manifest_data = archive.read("manifest.json")
    manifest = json.loads(manifest_data)
    assert digest(manifest_data) == receipt["manifestSha256"]
    source = manifest["source"]
    assert receipt["source"] == source and source["revision"] == SOURCE
    assert source["dirty"] is False and source["changedPaths"] == []
    assert manifest["capabilities"]["targets"] == ["cpm", "em22", "em44"]
    expected = {f["path"]: f for f in manifest["files"]}
    assert len(expected) == len(manifest["files"])
    assert sorted(archive.namelist()) == sorted([*expected, "manifest.json"])
    for name, item in expected.items():
        data = archive.read(name)
        assert len(data) == item["bytes"] and digest(data) == item["sha256"], name
    for name in SOURCE_ASSETS:
        assert archive.read(name) == git("show", SOURCE + ":wasm/" + name), name
    inventory = {item["path"]: item for item in manifest["filesystemInventory"]}
    payloads = json.loads(archive.read("filesystem.json"))["files"]
    assert len(inventory) == len(payloads) == manifest["filesystemFileCount"]
    assert sorted(inventory) == sorted(item["path"] for item in payloads)
    for item in payloads:
        data = base64.b64decode(item["data"], validate=True)
        expected_file = inventory[item["path"]]
        assert len(data) == expected_file["bytes"] and digest(data) == expected_file["sha256"], item["path"]
print(f"{SOURCE}: {len(expected)} assets, {len(SOURCE_ASSETS)} source assets and {len(inventory)} filesystem files passed")
