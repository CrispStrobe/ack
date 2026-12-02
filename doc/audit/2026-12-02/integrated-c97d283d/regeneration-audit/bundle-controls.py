#!/usr/bin/env python3
"""Exercise durable-input codec controls with real previously retained input bytes.

This tests preservation/rejection behavior only. It does not qualify regeneration
of the historical or current compiler source.
"""

import argparse
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tarfile
import tempfile
from types import SimpleNamespace


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipts", type=Path, required=True)
    parser.add_argument("--reference-report", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    script = Path(__file__).with_name("audit.py")
    spec = importlib.util.spec_from_file_location("regeneration_audit", script)
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    report = json.loads(args.reference_report.read_text())
    revision = report["source"]["revision"]
    with tarfile.open(args.receipts, "r:xz") as tar:
        manifest = tar.extractfile("wasm/package/manifest.json").read()
        build = tar.extractfile("wasm/build-receipt.json").read()
    files = {"wasm/package/manifest.json": manifest,
             "wasm/em-library-reproducibility/rebuild/baseline/manifest.json": manifest,
             "wasm/build-receipt.json": build}
    archive = audit.SelectedInputs(files)
    used = {name: audit.info(value) for name, value in files.items()}
    results = []
    with tempfile.TemporaryDirectory(prefix="bundle-controls-", dir=args.output) as temporary:
        temporary = Path(temporary)
        reports = []
        for name in ("first", "second"):
            output = temporary / name
            output.mkdir()
            observed = {key: copy.deepcopy(report[key]) for key in ("artifact", "runId", "jobId", "artifactId")}
            audit.preserve_selected_inputs(SimpleNamespace(output=output, revision=revision), archive, used, observed)
            reports.append(observed)
        original = temporary / "first/retained-inputs.tar.xz"
        data = original.read_bytes()
        identity = audit.info(data)
        require(identity == audit.info((temporary / "second/retained-inputs.tar.xz").read_bytes()),
                "repeated preservation was not byte-identical")
        results.append({"control": "deterministic-real-input-preservation", "passed": True,
                        "bundle": identity, "selectedEntries": 3, "uniqueBlobs": 2})
        replay, index = audit.load_selected_inputs(original, identity["sha256"], revision)
        require(replay.files == files and index["uniqueBlobs"] == 2, "real input readback differs")
        results.append({"control": "exact-readback-and-deduplication", "passed": True})

        def rejected(name, callback, diagnostic):
            try:
                callback()
            except (ValueError, KeyError) as error:
                require(diagnostic in str(error), f"{name}: unexpected rejection {error}")
                results.append({"control": name, "passed": True, "rejection": str(error)})
            else:
                raise RuntimeError(name + ": damaged input was accepted")

        rejected("wrong-external-hash", lambda: audit.load_selected_inputs(original, "0" * 64, revision),
                 "bundle hash differs")
        rejected("wrong-source", lambda: audit.load_selected_inputs(original, identity["sha256"], "0" * 40),
                 "source/schema differs")
        with tarfile.open(original, "r:xz") as tar:
            entries = [(member.name, tar.extractfile(member).read()) for member in tar]

        def mutated(name, selected):
            path = temporary / (name + ".tar.xz")
            with tarfile.open(path, "w:xz") as tar:
                for member_name, value in selected:
                    member = tarfile.TarInfo(member_name)
                    member.size, member.mode, member.mtime = len(value), 0o644, 0
                    tar.addfile(member, io.BytesIO(value))
            return lambda: audit.load_selected_inputs(path, audit.info(path.read_bytes())["sha256"], revision)

        changed = list(entries)
        position = next(i for i, (name, _) in enumerate(changed) if name.startswith("blobs/"))
        name, value = changed[position]
        changed[position] = (name, bytes((value[0] ^ 1,)) + value[1:])
        rejected("rehashed-wrong-blob-bytes", mutated("wrong-bytes", changed), "input bytes differ")
        rejected("rehashed-missing-blob", mutated("missing-blob", [row for i, row in enumerate(entries) if i != position]),
                 "blob membership differs")
        rejected("rehashed-duplicate-member", mutated("duplicate-member", [*entries, entries[position]]),
                 "duplicate selected-input bundle member")
        rejected("rehashed-escaping-member", mutated("escaping-member", [*entries, ("../escape", b"x")]),
                 "unsafe/duplicate selected-input bundle member")
    summary = {"status": "passed", "scope": "Durable-input codec controls using real historical retained input bytes; no compiler regeneration or execution",
               "source": revision, "verifierSha256": hashlib.sha256(script.read_bytes()).hexdigest(),
               "receipts": audit.info(args.receipts.read_bytes()), "referenceReport": audit.info(args.reference_report.read_bytes()),
               "controls": results}
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({"status": "passed", "controls": len(results), "report": str(args.output / "summary.json")}, indent=2))


if __name__ == "__main__":
    main()
