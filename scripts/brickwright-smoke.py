#!/usr/bin/env python3
"""Compile four deterministic examples for DOS86 and CP/M; never claim execution."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from brickwright_provenance import source_metadata, staged_inventory


ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = {"c": "c", "pascal": "p", "basic": "bas", "modula2": "mod"}
PLATFORMS = {"msdos86": "dos", "cpm": "cpm"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compile_matrix(ack, output, timeout):
    output.mkdir(parents=True, exist_ok=True)
    (output / "manifest.json").unlink(missing_ok=True)
    ack_hash = digest(ack)
    compiler = {"repository": None, "revision": None,
                "dirty": None, "ackPath": str(ack), "ackSha256": ack_hash,
                "provenance": "unrecorded", "toolchainVerified": False}
    build_receipt = ack.parent.parent / "share" / "ack" / "brickwright-build.json"
    if build_receipt.is_file():
        recorded = json.loads(build_receipt.read_text())
        if recorded.get("ackSha256") != ack_hash:
            raise ValueError("compiler hash does not match its build provenance")
        actual_inventory = staged_inventory(ack.parent.parent)
        if recorded.get("toolchain") != actual_inventory:
            raise ValueError("staged toolchain does not match its build provenance")
        compiler.update(repository=recorded["repository"], revision=recorded["revision"],
                        dirty=recorded["dirty"], provenance="recorded",
                        changedPaths=recorded["changedPaths"],
                        sourceTreeSha256=recorded["sourceTreeSha256"],
                        sourceExcludedPaths=recorded.get("sourceExcludedPaths", []),
                        toolchainSha256=actual_inventory["sha256"],
                        toolchainFileCount=actual_inventory["fileCount"], toolchainVerified=True)
    input_paths = ["scripts/brickwright-smoke.py", "scripts/brickwright_provenance.py"]
    input_paths += ["examples/brickwright/smoke." + extension for extension in LANGUAGES.values()]
    manifest = {"schemaVersion": 1, "stage": "compile", "compiler": compiler,
                "inputs": source_metadata(ROOT, input_paths), "cells": []}
    environment = dict(os.environ, ACKDIR=str(ack.parent.parent))
    for platform, abi in PLATFORMS.items():
        target_dir = output / platform
        target_dir.mkdir(exist_ok=True)
        for language, extension in LANGUAGES.items():
            source = ROOT / "examples" / "brickwright" / ("smoke." + extension)
            destination = target_dir / (language + ".com")
            # Clear only this script's named product; a previous successful build
            # must not survive and be mistaken for the current failed build.
            destination.unlink(missing_ok=True)
            cell = {"platform": platform, "language": language, "abi": abi, "format": "com",
                    "source": {"path": source.relative_to(ROOT).as_posix(), "sha256": digest(source)},
                    "artifact": None, "run": {"status": "not-run"},
                    "expectedOutput": "ACK smoke ok"}
            with tempfile.TemporaryDirectory(prefix="ack-smoke-") as temporary:
                product = Path(temporary) / "smoke.com"
                command = [str(ack), "-m" + platform]
                if language == "c":
                    command.append("-ansi")
                command += ["-O", "-o", str(product), str(source)]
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
                                            "sha256": digest(destination)}
                        result["status"] = "passed"
                    elif process.returncode == 0:
                        result["stderr"] += "\nACK returned success without a nonempty artifact"
                except subprocess.TimeoutExpired:
                    result["stderr"] = "ACK exceeded timeout of " + str(timeout) + " seconds"
                except OSError as error:
                    result["stderr"] = str(error)
                cell["compile"] = result
            manifest["cells"].append(cell)
            print(platform + "/" + language + ": compile " + result["status"])
    # A receipt must describe the bytes used throughout the suite, not merely
    # the state observed before the first compiler invocation.
    if digest(ack) != ack_hash:
        raise ValueError("compiler changed during compilation")
    if compiler["toolchainVerified"]:
        if (staged_inventory(ack.parent.parent) != actual_inventory or
                json.loads(build_receipt.read_text()) != recorded):
            raise ValueError("staged toolchain or build provenance changed during compilation")
    final_inputs = source_metadata(ROOT, input_paths)
    if any(final_inputs[key] != manifest["inputs"][key] for key in ("revision", "sha256")):
        raise ValueError("source inputs changed during compilation")
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return all(cell["compile"]["status"] == "passed" for cell in manifest["cells"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ack", type=Path,
                        default=ROOT / ".obj" / "brickwright" / "staging" / "bin" / "ack")
    parser.add_argument("--output", type=Path, default=ROOT / ".obj" / "brickwright-smoke")
    parser.add_argument("--timeout", type=float, default=60)
    args = parser.parse_args()
    ack = args.ack.resolve()
    if not ack.is_file() or not os.access(ack, os.X_OK):
        parser.error("--ack must be an executable compiler file")
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    return 0 if compile_matrix(ack, args.output.resolve(), args.timeout) else 1


if __name__ == "__main__":
    raise SystemExit(main())
