#!/usr/bin/env python3
"""Replay canonical console cases and descriptor and signal-error controls."""
import argparse
import os
from pathlib import Path
import runpy


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for path in ("staging", "runner", "output"):
        parser.add_argument("--" + path, required=True, type=Path)
    args = parser.parse_args()
    args.staging = args.staging.resolve()
    args.runner = args.runner.resolve()
    args.output = args.output.resolve()
    args.timeout = 30
    args.max_instructions = 10000000
    args.max_output_bytes = 1048576
    args.output.mkdir(parents=True)

    pilot = runpy.run_path(str(ROOT / "scripts/test-minix68k-pilot.py"))
    matrix = runpy.run_path(str(ROOT / "scripts/test-wasm-targets.py"))
    ack = args.staging / "bin/ack"
    report = {"schemaVersion": 1, "runner": pilot["identity"](args.runner),
              "driver": pilot["identity"](ack), "cells": []}
    cases = []
    for fixture in matrix["fixtures"]():
        if fixture["language"] in ("pascal", "modula2", "basic", "fortran") and fixture["profile"] == "console":
            for optimize in (0, 1):
                cases.append((f'{fixture["id"]}-O{optimize}', optimize, fixture["files"],
                              fixture["entrypoints"], fixture["expectedOutput"], []))
    control = ROOT / "tests/minix68k/pilot-controls.c"
    cases.append(("console-close", 0, {"main.c": control.read_text()}, ["main.c"],
                  "OK\n", ["-DCONTROL_KIND=7"]))
    cases.append(("signal-enosys", 0, {"main.c": control.read_text()}, ["main.c"],
                  "OK\n", ["-DCONTROL_KIND=8"]))
    if len(cases) != 18:
        raise RuntimeError("expected 16 Pascal, BASIC, Modula-2 and Fortran matrix cells and two guest controls")

    for name, optimize, files, main_files, expected, flags in cases:
        directory = args.output / name
        directory.mkdir()
        for path, source in files.items():
            (directory / path).write_bytes(source.encode())
        artifact = directory / "program.out"
        command = [str(ack), "-mminix68k", f"-O{optimize}", *flags, "-o", artifact.name, *main_files]
        compiled = pilot["command"](command, directory, args.timeout, "compile",
                                     dict(os.environ, ACKDIR=str(args.staging)))
        execution = None
        if compiled["exitCode"] == 0 and not compiled["timedOut"] and artifact.is_file():
            execution = pilot["execute"](args, artifact, directory / "guest")
        passed = execution is not None and pilot["successful"](execution, expected.encode())
        report["cells"].append({"id": name, "status": "passed" if passed else "failed",
                                "expectedOutput": expected, "compile": compiled, "execution": execution})
        pilot["write_json"](args.output / "qualification.json", report)
        print(f'MINIX68K {name} {"passed" if passed else "failed"}')
    return 0 if all(cell["status"] == "passed" for cell in report["cells"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
