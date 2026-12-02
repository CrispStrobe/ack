#!/usr/bin/env python3
"""Repeat exact executable byte comparisons using only the two compact bundles.

This verifies the preserved source-qualified evidence, not fresh execution or
the Wasm compiler distribution. It needs no Actions artifact and no Git checkout.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import tarfile

def sha256(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def bundle(path, expected_sha, expected_files, source):
    require(sha256(path.read_bytes()) == expected_sha, "bundle SHA-256 differs: " + str(path))
    files, hashes, deduplicated = {}, {}, {}
    with tarfile.open(path, "r|xz") as tar:
        for member in tar:
            name = member.name
            p = PurePosixPath(name)
            require(member.isfile() and not p.is_absolute() and ".." not in p.parts
                    and str(p) == name and "\\" not in name and name not in files,
                    "unsafe/duplicate tar member")
            data = tar.extractfile(member).read()
            digest = sha256(data)
            hashes[name] = {"bytes": len(data), "sha256": digest}
            files[name] = deduplicated.setdefault(digest, data)
    inventory = json.loads(files.pop("inventory.json"))
    require(inventory["source"] == source and len(files) == expected_files, "wrong source or file count")
    rows = inventory["files"]
    require(len(rows) == expected_files and {r["path"] for r in rows} == set(files), "inventory membership differs")
    require(sha256(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode())
            == inventory["inventorySha256"], "inventory fingerprint differs")
    for row in rows:
        require(hashes[row["path"]] == {k: row[k] for k in ("bytes", "sha256")}, "retained file differs")
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path(__file__).parent)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--binary-sha256", required=True)
    parser.add_argument("--receipt-sha256", required=True)
    parser.add_argument("--binary-files", required=True, type=int)
    parser.add_argument("--receipt-files", required=True, type=int)
    args = parser.parse_args()
    source = args.revision
    binaries = bundle(args.directory / "retained-binaries.tar.xz", args.binary_sha256, args.binary_files, source)
    receipts = bundle(args.directory / "raw-receipts.tar.xz", args.receipt_sha256, args.receipt_files, source)

    def report(path):
        return json.loads(receipts[path])

    def artifact(root, record):
        data = binaries[root + record["path"]]
        require(len(data) == record["bytes"] and sha256(data) == record["sha256"], "recorded artifact differs")
        return data

    def fixture_inputs(root, cell, fixtures):
        parent = root + cell["artifact"]["path"].rsplit("/", 1)[0] + "/"
        for name, digest in fixtures[cell["id"]]["files"].items():
            require(sha256(binaries[parent + name]) == digest, "retained native fixture input differs")

    matrix_pairs = matrix_refs = native_inputs = 0
    key = lambda c: tuple(c[k] for k in ("target", "language", "profile", "id", "optimize"))
    for path in (
            "wasm/targets/chromium/qualification.json",
            "wasm/targets/firefox/qualification.json",
            "wasm/targets/webkit/qualification.json",
            "wasm-mips-only/.obj/wasm/targets-node/qualification.json"):
        d = report(path)
        root = path.removesuffix("qualification.json")
        require(d["status"] == "passed" and d["compilerSource"]["revision"] == source, "wrong matrix source/status")
        native = {key(c): c for c in d["nativeCells"]}
        require(len(native) == len(d["nativeCells"]) == d["expectedCells"], "duplicate or missing native cell")
        fixtures = {f["id"]: f for f in d["fixtures"]}
        for cell in d["nativeCells"]:
            artifact(root, cell["artifact"])
            fixture_inputs(root, cell, fixtures)
            native_inputs += len(fixtures[cell["id"]]["files"])
            matrix_refs += 1
        for engine in d["engines"].values():
            require(len(engine["cells"]) == len(native) and {key(c) for c in engine["cells"]} == set(native), "hosted cell membership differs")
            for cell in engine["cells"]:
                require(artifact(root, cell["artifact"]) == artifact(root, native[key(cell)]["artifact"]), "hosted/native executable differs")
                matrix_pairs += 1
                matrix_refs += 1
    require(matrix_refs == 4200 and matrix_pairs == 2396, "wrong matrix replay counts")

    d = report("wasm/check/qualification.json")
    native = {(c["id"], c["optimize"]): c for c in d["nativeCells"]}
    fixtures = {f["id"]: f for f in d["fixtures"]}
    require(len(native) == 37, "wrong public contract membership")
    public_pairs = public_refs = 0
    for cell in d["nativeCells"]:
        artifact("wasm/check/", cell["artifact"])
        fixture_inputs("wasm/check/", cell, fixtures)
        native_inputs += len(fixtures[cell["id"]]["files"])
        public_refs += 1
    for engine in d["engines"].values():
        require(len(engine["cells"]) == 37 and {(c["id"], c["optimize"]) for c in engine["cells"]} == set(native), "public hosted membership differs")
        for cell in engine["cells"]:
            oracle = native[(cell["id"], cell["optimize"])]
            require(artifact("wasm/check/", cell["artifact"]) == artifact("wasm/check/", oracle["artifact"]), "public executable differs")
            public_pairs += 1
            public_refs += 1
    require(public_refs == 111 and public_pairs == 74, "wrong public replay counts")

    editor_pairs = 0
    for engine in ("chromium", "firefox", "webkit"):
        root = "wasm/target-editor/" + engine + "/"
        d = report(root + "qualification.json")
        oracle_root = "wasm/targets/" + engine + "/"
        require(sha256(receipts[oracle_root + "qualification.json"]) == d["nativeQualification"]["sha256"], "editor oracle receipt differs")
        require(len(d["downloads"]) == 63, "wrong editor download count")
        for download in d["downloads"]:
            require(artifact(root, download["artifact"]) == artifact(oracle_root, download["nativeArtifact"]), "editor downloaded bytes differ")
            editor_pairs += 1
    require(editor_pairs == 189, "wrong editor replay counts")
    result = {
        "status": "passed", "source": source,
        "binaryAndInputPathsRehashed": len(binaries), "rawReceiptPathsRehashed": len(receipts),
        "matrixArtifactReferences": matrix_refs, "matrixNativeHostedByteComparisons": matrix_pairs,
        "publicArtifactReferences": public_refs, "publicNativeHostedByteComparisons": public_pairs,
        "editorNativeDownloadByteComparisons": editor_pairs, "nativeFixtureInputReferencesChecked": native_inputs,
        "totalDirectByteComparisons": matrix_pairs + public_pairs + editor_pairs,
        "limits": ["Replay of previously audited retained bytes, not new program execution.",
                   "Original source fixture/expected-output qualification and detailed Occam row audit are recorded in report.json and audit.py.",
                   "Full Wasm distribution verification still requires its separately retained distribution; these bundles preserve program binaries, input files, logs and raw receipts."],
    }
    if args.output:
        args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
