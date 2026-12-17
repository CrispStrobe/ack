#!/usr/bin/env python3
"""Replay canonical MINIX68K console cases and the software floating-point probes."""
import argparse
import os
from pathlib import Path
import runpy
import struct


ROOT = Path(__file__).resolve().parents[1]
SOFT_FLOAT = ["-soft-float"]
SOFT_FLOAT_RESERVE = 16384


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
    environment = dict(os.environ, ACKDIR=str(args.staging))
    share = args.staging / "share/ack"
    report = {"schemaVersion": 1, "runner": pilot["identity"](args.runner),
              "driver": pilot["identity"](ack),
              "descriptor": pilot["identity"](share / "descr/minix68k"),
              "softwareRuntime": pilot["identity"](share / "minix68k/libem-softfloat.a"),
              "cells": [], "controls": []}
    cases = []
    for fixture in matrix["fixtures"]():
        if fixture["profile"] == "console":
            flags = SOFT_FLOAT if fixture["language"] == "algol68" else []
            for optimize in (0, 1):
                cases.append((f'{fixture["id"]}-O{optimize}', optimize, fixture["files"],
                              fixture["entrypoints"], fixture["expectedOutput"], flags))
    if len(cases) != 28:
        raise RuntimeError("expected 28 canonical console matrix cells")

    fixtures = ROOT / "tests/minix68k"
    control = (fixtures / "pilot-controls.c").read_text()
    cases.append(("console-close", 0, {"main.c": control}, ["main.c"],
                  "OK\n", ["-DCONTROL_KIND=7"]))
    cases.append(("signal-enosys", 0, {"main.c": control}, ["main.c"],
                  "OK\n", ["-DCONTROL_KIND=8"]))
    # These are guest write() records of exact binary64 words, signed values
    # and comparison bits independent of the target's floating formatter.
    for name, expected in (
        ("binary64", "c00c000000000000 c023000000000000 c033800000000000 "
                     "c001555555555555 401a000000000000 05"),
        ("binary64-conversions", "c0e0000000000000 c0f0001000000000 fffd fffeffff "
                                 "bfe0000000000000 fffe 0000000000000000 0000 "
                                 "0000000000000000 40e0000000000000 40efffe000000000 "
                                 "0000000000000000 41e0000000000000 41efffffffe00000"),
    ):
        source = (fixtures / (name + ".c")).read_text()
        for optimize in (0, 1):
            cases.append((f"{name}-O{optimize}", optimize, {"main.c": source}, ["main.c"],
                          bytes.fromhex(expected), SOFT_FLOAT))

    basic_fixture = ROOT / "lang/basic/test/test37.bas"
    basic_source = basic_fixture.read_text()
    basic_expected = basic_fixture.with_suffix(".bas.g").read_text()
    for optimize in (0, 1):
        cases.append((f"basic-floating-for-O{optimize}", optimize, {"main.bas": basic_source},
                      ["main.bas"], basic_expected, SOFT_FLOAT))

    for name, optimize, files, main_files, expected, flags in cases:
        directory = args.output / name
        directory.mkdir()
        for path, source in files.items():
            (directory / path).write_bytes(source.encode())
        artifact = directory / "program.out"
        argv = [str(ack), "-mminix68k", f"-O{optimize}", *flags, "-o", artifact.name, *main_files]
        compiled = pilot["command"](argv, directory, args.timeout, "compile", environment)
        execution = None
        relocated = None
        reserve = None
        if compiled["exitCode"] == 0 and not compiled["timedOut"] and artifact.is_file():
            header = artifact.read_bytes()[:32]
            if len(header) == 32:
                _, _, text, data, bss, _, allocation, _ = struct.unpack(">8I", header)
                reserve = allocation - text - data - bss
            execution = pilot["execute"](args, artifact, directory / "guest")
            if flags == SOFT_FLOAT:
                relocated = pilot["execute"](args, artifact, directory / "relocated",
                                             base=pilot["SECOND_BASE"])
        expected_bytes = expected.encode() if isinstance(expected, str) else expected
        passed = execution is not None and pilot["successful"](execution, expected_bytes)
        if flags == SOFT_FLOAT:
            passed = (passed and reserve == SOFT_FLOAT_RESERVE and relocated is not None
                      and pilot["successful"](relocated, expected_bytes))
        report["cells"].append({"id": name, "status": "passed" if passed else "failed",
                                "expectedOutput": expected if isinstance(expected, str) else None,
                                "expectedOutputHex": expected_bytes.hex(),
                                "stackAndHeapBytes": reserve, "compile": compiled,
                                "execution": execution, "relocatedExecution": relocated})
        pilot["write_json"](args.output / "qualification.json", report)
        print(f'MINIX68K {name} {"passed" if passed else "failed"}')
    # Check that selecting software floating point cannot silently load the
    # monolithic 68881 object to fill a missing single-precision helper.
    directory = args.output / "unsupported-single-precision"
    directory.mkdir()
    (directory / "main.s").write_bytes((fixtures / "hardware-float.s").read_bytes())
    for profile, flags in (("hardware", []), ("software", SOFT_FLOAT)):
        artifact = directory / (profile + ".out")
        argv = [str(ack), "-mminix68k", "-.c", *flags, "-o", artifact.name, "main.s"]
        compiled = pilot["command"](argv, directory, args.timeout, profile, environment)
        if profile == "hardware":
            passed = compiled["exitCode"] == 0 and artifact.is_file()
        else:
            stderr = (directory / "software.stderr").read_text()
            passed = compiled["exitCode"] == 1 and not artifact.exists() and ".adf4" in stderr
        passed = passed and not compiled["timedOut"]
        report["controls"].append({"id": profile + "-single-precision-link", "compile": compiled,
                                   "status": "passed" if passed else "failed"})
        pilot["write_json"](args.output / "qualification.json", report)
        print(f'MINIX68K {profile}-single-precision-link {"passed" if passed else "failed"}')
    return 0 if all(row["status"] == "passed" for row in report["cells"] + report["controls"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
