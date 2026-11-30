#!/usr/bin/env python3
"""Check CP/M file failure handling, real file I/O, and console descriptor close."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/wasm/cpm-files.c"
CONTROLS = ["missing-close", "missing-sequential-read", "missing-sequential-write",
            "missing-random-read", "missing-random-write", "missing-file-length",
            "invalid-drive", "disk-roundtrip", "runtime-descriptors"]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command(argv, cwd, timeout, env):
    result = {"command": [str(item) for item in argv], "timeoutSeconds": timeout}
    try:
        completed = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, timeout=timeout)
        result.update(exitCode=completed.returncode, timedOut=False,
                      stdout=completed.stdout.decode("utf-8", "replace"),
                      stderr=completed.stderr.decode("utf-8", "replace"))
    except subprocess.TimeoutExpired as error:
        result.update(exitCode=None, timedOut=True,
                      stdout=(error.stdout or b"").decode("utf-8", "replace"),
                      stderr=(error.stderr or b"").decode("utf-8", "replace"))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ack", type=Path, default=ROOT / ".obj/wasm/native/staging/bin/ack")
    parser.add_argument("--emu", type=Path, default=ROOT / ".obj/wasm/native/plat/cpm/emu/+emu/emu")
    parser.add_argument("--output", type=Path, default=ROOT / ".obj/wasm/cpm-files")
    parser.add_argument("--timeout", type=float, default=10)
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    args.ack, args.emu, args.output = args.ack.resolve(), args.emu.resolve(), args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=True)
    temporary = args.output / "tmp"
    temporary.mkdir(exist_ok=True)
    env = dict(os.environ, ACKDIR=str(args.ack.parent.parent), TMPDIR=str(temporary))
    runtime_archive = args.ack.parent.parent / "share/ack/cpm/libsys.a"
    report = {"schemaVersion": 1, "status": "running",
              "fixture": {"path": FIXTURE.relative_to(ROOT).as_posix(), "sha256": digest(FIXTURE)},
              "ack": {"path": str(args.ack), "sha256": digest(args.ack)},
              "emu": {"path": str(args.emu), "sha256": digest(args.emu)},
              "runtimeArchive": {"path": str(runtime_archive), "sha256": digest(runtime_archive)},
              "sourceFiles": {name: digest(ROOT / name) for name in
                  ("plat/cpm/emu/biosbdos.c", "plat/cpm/libsys/close.c", "plat/cpm/libsys/cpmsys.h")},
              "sanitizerOptions": {name: env[name] for name in ("ASAN_OPTIONS", "UBSAN_OPTIONS")
                                   if name in env},
              "cells": []}
    inputs = [FIXTURE, Path(__file__).resolve(), args.ack, args.emu, runtime_archive]
    inputs += [ROOT / name for name in report["sourceFiles"]]
    report["inputSha256"] = {str(path): digest(path) for path in inputs}
    failed = False
    try:
        for optimize in (0, 1):
            directory = args.output / ("O" + str(optimize))
            directory.mkdir(exist_ok=True)
            artifact = directory / "program.com"
            artifact.unlink(missing_ok=True)
            compiled = command([str(args.ack), "-mcpm", "-O" + str(optimize),
                "-I" + str(ROOT / "plat/cpm/libsys"), str(FIXTURE), "-o", str(artifact)],
                directory, args.timeout, env)
            if compiled["exitCode"] != 0 or compiled["timedOut"] or not artifact.is_file():
                raise RuntimeError("regression compilation failed: " + json.dumps(compiled))
            for mode, name in enumerate(CONTROLS, 1):
                # Each guest has an isolated, initially empty CP/M drive.
                drive = directory / name
                drive.mkdir(exist_ok=True)
                if any(drive.iterdir()):
                    raise RuntimeError("regression drive is not empty: " + str(drive))
                result = command([str(args.emu), str(artifact), str(mode)],
                                 drive, args.timeout, env)
                expected = "CP/M file control " + str(mode) + " passed\n"
                result["expectedOutput"] = expected
                result["remainingDriveFiles"] = sorted(path.name for path in drive.iterdir())
                passed = (result["exitCode"] == 0 and not result["timedOut"]
                          and result["stdout"].replace("\r\n", "\n") == expected
                          and result["stderr"] == "" and not result["remainingDriveFiles"])
                cell = {"name": name, "optimize": optimize, "status": "passed" if passed else "failed",
                        "compile": compiled, "artifactSha256": digest(artifact), "run": result}
                report["cells"].append(cell)
                print("CP/M", name, "-O" + str(optimize) + ":", cell["status"], flush=True)
                failed |= not passed
        if {str(path): digest(path) for path in inputs} != report["inputSha256"]:
            raise RuntimeError("CP/M regression inputs changed during qualification")
        report["status"] = "failed" if failed else "passed"
    except Exception as error:
        report["status"] = "failed"
        report["error"] = str(error)
        failed = True
        print(error, file=sys.stderr)
    finally:
        (args.output / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
