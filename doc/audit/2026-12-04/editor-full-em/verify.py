"""Check the source-bound three-target package and local qualification receipts."""
import hashlib
import json
from pathlib import Path
import tarfile
import zipfile

BASE = Path(__file__).resolve().parent
SOURCE = "d51245e0b5de9d604a68bc3464dcb0032dd5a589"
ARCHIVE = "ack-wasm-em22-em44-cpm.zip"
ENGINES = ("chromium", "firefox", "webkit")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def tar_members(name):
    with tarfile.open(BASE / name, "r:*") as archive:
        return {item.name: archive.extractfile(item).read() for item in archive if item.isfile()}


def inventory_hash(entries):
    return digest(json.dumps(entries, sort_keys=True, separators=(",", ":")).encode())


def check(condition, description):
    if not condition:
        raise ValueError(description)


def main():
    package = BASE / ARCHIVE
    package_hash = digest(package.read_bytes())
    manifest_bytes = (BASE / "manifest.json").read_bytes()
    manifest_hash = digest(manifest_bytes)
    manifest = json.loads(manifest_bytes)
    check(manifest["source"]["revision"] == SOURCE and not manifest["source"]["dirty"], "source")
    check(manifest["capabilities"]["targets"] == ["cpm", "em22", "em44"], "target scope")
    with zipfile.ZipFile(package) as archive:
        check(archive.read("manifest.json") == manifest_bytes, "manifest bytes")
        paths = [item["path"] for item in manifest["files"]]
        check(len(set(paths)) == len(paths) == 64 and sorted(archive.namelist()) == sorted(paths + ["manifest.json"]), "ZIP membership")
        for item in manifest["files"]:
            raw = archive.read(item["path"])
            check(len(raw) == item["bytes"] and digest(raw) == item["sha256"], item["path"])
    receipts = tar_members("build-and-offline.tar.xz")
    recorded = json.loads(receipts["receipts/build-receipt.json"])
    check(recorded["source"] == manifest["source"] and recorded["archive"]["sha256"] == package_hash
          and recorded["manifestSha256"] == manifest_hash, "build receipt")
    for name, count, identity in (("checkout", 9652, manifest["source"]["sourceTreeSha256"]),
                                  ("native-staging", 173, manifest["native"]["toolchainSha256"])):
        data = json.loads(receipts["receipts/" + name + ".json"])
        check(len(data["files"]) == count and data["sha256"] == inventory_hash(data["files"]) == identity, name)
    matrix = tar_members("compiler-matrix.tar.xz")
    for engine in ("node", *ENGINES):
        folder = "targets-" + ("check" if engine == "node" else engine) + "/"
        run = json.loads(matrix[folder + "qualification.json"])
        check(run["status"] == "passed" and run["buildManifest"] == manifest, engine)
        check(run["summary"][engine]["executionsPassed"] == run["summary"][engine]["nativeByteMatches"] == 76, "expected matrix")
        key = lambda cell: (cell["target"], cell["language"], cell["id"], cell["optimize"])
        native = {key(c): c for c in run["nativeCells"]}
        hosted = {key(c): c for c in run["engines"][engine]["cells"]}
        check(native.keys() == hosted.keys() and len(hosted) == 76, "exact cell set")
        for cell, actual in hosted.items():
            ref = native[cell]
            emitted = matrix[folder + actual["artifact"]["path"]]
            expected = matrix[folder + ref["artifact"]["path"]]
            check(emitted == expected and digest(emitted) == actual["artifact"]["sha256"] == ref["artifact"]["sha256"]
                  and actual["execution"]["status"] == ref["execution"]["status"] == "passed", cell)
    browser = tar_members("editor-artifacts-and-receipts.tar.gz")
    for engine in ENGINES:
        report = json.loads(browser[engine + "/qualification.json"])
        check(report["status"] == "passed" and report["compilerSource"] == manifest["source"], engine)
        refs = {item["name"]: item for item in report["downloads"]}
        check(len(refs) == 19 and not report["observation"]["pageErrors"] and not report["observation"]["forbiddenRequests"], "browser downloads")
        for entry in refs.values():
            sample = browser[engine + "/" + entry["artifact"]["path"]]
            ref = matrix["targets-check/" + entry["nativeArtifact"]["path"]]
            check(sample == ref and digest(sample) == entry["nativeArtifact"]["sha256"], entry["name"])
        runs = [c for c in report["controls"] if c["name"] == "full-em-editor-run"]
        check(len(runs) == 13 and all(c["exitCode"] == 0 and not c["stderr"] for c in runs), "browser interpreter")
        check(any(c["name"] == "full-em-cancel-restart" and c["exitCode"] == 7 for c in report["controls"]), "cancel and restart")
        offline = json.loads(receipts["receipts/" + engine + "-offline.json"])
        samples = [c for c in offline["checks"] if isinstance(c, dict)]
        check(offline["compilerArchiveSha256"] == package_hash and offline["localManifestSha256"] == manifest_hash
              and offline["closedPort"] != 0 and offline["status"] == "passed", "cold restart")
        check({case["target"] for case in samples} == {"em22", "em44", "cpm"} and len(samples) == 3, "cold cases")
        for case in samples:
            ext = "com" if case["target"] == "cpm" else "out"
            ref = matrix["targets-check/native/" + case["target"] + "/hello-O0/program." + ext]
            check(digest(ref) == case["sha256"] and case["exitCode"] == 0 and not case["stderr"], "cold image")
    print("Verified package, source and native inventories, 304 host/native comparisons, 57 browser downloads, 39 browser EM executions and 9 cold offline executions.")


if __name__ == "__main__":
    main()
