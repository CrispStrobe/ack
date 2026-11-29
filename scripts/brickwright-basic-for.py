#!/usr/bin/env python3
"""Compile BASIC FOR regressions and explicit limitation controls; never run them."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

from brickwright_provenance import sha256, source_metadata, staged_inventory


ROOT = Path(__file__).resolve().parents[1]
CASES = {
    "integer-for": ("lang/basic/test/test36.bas", "ACK integer FOR ok", "regression"),
    "integer-for-overflow": ("examples/brickwright/basic-for-overflow.bas",
                             "ACK integer FOR overflow wraps", "known-limitation"),
    "floating-for": ("lang/basic/test/test37.bas", "ACK floating FOR ok", "regression"),
}


def compile_suite(ack, smoke_manifest, output, timeout):
    output.mkdir(parents=True, exist_ok=True)
    (output / "manifest.json").unlink(missing_ok=True)
    # Reuse the eight-cell receipt's compiler identity, but independently verify
    # the exact current staging tree before using that provenance for this suite.
    original = json.loads(smoke_manifest.read_text())
    compiler = original["compiler"]
    recorded = json.loads((ack.parent.parent / "share" / "ack" /
                           "brickwright-build.json").read_text())
    actual = staged_inventory(ack.parent.parent)
    if (original.get("stage") != "compile" or
            compiler.get("provenance") != "recorded" or
            compiler.get("toolchainVerified") is not True or
            compiler.get("ackSha256") != sha256(ack) or
            recorded.get("ackSha256") != sha256(ack) or
            recorded.get("toolchain") != actual or
            compiler.get("toolchainSha256") != actual["sha256"] or
            compiler.get("toolchainFileCount") != actual["fileCount"] or
            compiler.get("sourceExcludedPaths", []) != recorded.get("sourceExcludedPaths", []) or
            any(compiler.get(key) != recorded.get(key) for key in
                ("repository", "revision", "dirty", "changedPaths", "sourceTreeSha256"))):
        raise ValueError("BASIC regression compiler does not match the verified smoke toolchain")
    paths = ["scripts/brickwright-basic-for.py", "scripts/brickwright_provenance.py"]
    paths += [case[0] for case in CASES.values()]
    manifest = {"schemaVersion": 1, "stage": "compile", "suite": "basic-for",
                "compiler": compiler, "inputs": source_metadata(ROOT, paths), "cells": []}
    environment = dict(os.environ, ACKDIR=str(ack.parent.parent))
    for platform, abi in (("msdos86", "dos"), ("cpm", "cpm")):
        target = output / platform
        target.mkdir(exist_ok=True)
        for name, (relative, expected, purpose) in CASES.items():
            if name == "floating-for" and platform == "cpm":
                expected, purpose = "TRAP!", "unsupported-control"
            source = ROOT / relative
            for optimization, flags in (("unoptimized", []), ("optimized", ["-O"])):
                destination = target / (name + "-" + optimization + ".com")
                destination.unlink(missing_ok=True)
                cell = {"case": name, "optimization": optimization, "purpose": purpose,
                        "platform": platform, "language": "basic", "abi": abi, "format": "com",
                        "source": {"path": relative, "sha256": sha256(source)},
                        "artifact": None, "expectedOutput": expected,
                        "run": {"status": "not-run"}}
                with tempfile.TemporaryDirectory(prefix="ack-basic-for-") as temporary:
                    product = Path(temporary) / "test.com"
                    command = [str(ack), "-m" + platform] + flags + ["-o", str(product), str(source)]
                    result = {"status": "failed", "command": command, "returnCode": None,
                              "stdout": "", "stderr": ""}
                    try:
                        process = subprocess.run(command, cwd=temporary, capture_output=True,
                                                 text=True, errors="replace", timeout=timeout,
                                                 env=environment)
                        result.update(returnCode=process.returncode, stdout=process.stdout,
                                      stderr=process.stderr)
                        if process.returncode == 0 and product.is_file() and product.stat().st_size:
                            destination.write_bytes(product.read_bytes())
                            cell["artifact"] = {"path": destination.relative_to(output).as_posix(),
                                                "bytes": destination.stat().st_size,
                                                "sha256": sha256(destination)}
                            result["status"] = "passed"
                        elif process.returncode == 0:
                            result["stderr"] += "\nACK returned success without a nonempty artifact"
                    except subprocess.TimeoutExpired:
                        result["stderr"] = "ACK exceeded timeout of " + str(timeout) + " seconds"
                    except OSError as error:
                        result["stderr"] = str(error)
                    cell["compile"] = result
                manifest["cells"].append(cell)
                print(platform + "/" + name + "/" + optimization + ": compile " + result["status"])
    if (staged_inventory(ack.parent.parent) != actual or
            json.loads((ack.parent.parent / "share" / "ack" /
                        "brickwright-build.json").read_text()) != recorded):
        raise ValueError("BASIC regression toolchain or build provenance changed during compilation")
    final_inputs = source_metadata(ROOT, paths)
    if any(final_inputs[key] != manifest["inputs"][key] for key in ("revision", "sha256")):
        raise ValueError("BASIC regression source inputs changed during compilation")
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return all(cell["compile"]["status"] == "passed" for cell in manifest["cells"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ack", type=Path,
                        default=ROOT / ".obj" / "brickwright" / "staging" / "bin" / "ack")
    parser.add_argument("--smoke-manifest", type=Path,
                        default=ROOT / ".obj" / "brickwright-smoke" / "manifest.json")
    parser.add_argument("--output", type=Path, default=ROOT / ".obj" / "brickwright-basic-for")
    parser.add_argument("--timeout", type=float, default=60)
    args = parser.parse_args()
    ack = args.ack.resolve()
    if not ack.is_file() or not os.access(ack, os.X_OK):
        parser.error("--ack must be an executable compiler file")
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    return 0 if compile_suite(ack, args.smoke_manifest.resolve(), args.output.resolve(), args.timeout) else 1


if __name__ == "__main__":
    raise SystemExit(main())
