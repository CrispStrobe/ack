#!/usr/bin/env python3
"""Run exact-output Fortran runtime regressions and an independent STOP control.

Use integer and character checks on CP/M, console input on EM and Linux,
and numerical/file checks on Linux and the full EM interpreters. The i51 profiles exercise integer
arithmetic, arrays, INTEGER*2 conversion and power
without the full formatted-I/O runtime. Every selected target needs a runner;
this harness never equates a successful link with successful execution.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

from brickwright_provenance import BUILD_PRODUCTS, source_metadata, staged_inventory

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/fortran"
I51 = {"stc12": 0, "stc15": 1, "stc89": 2, "stc15w": 3}
LINUX = {"linux386": "qemu-i386", "linux68k": "qemu-m68k",
         "linuxmips": "qemu-mipsel", "linuxppc": "qemu-ppc"}
CASES = {
    "integer-core": (b"", b""),
    "bit-constants": (b"", b""),
    "decimal-constants": (b"", b""),
    "integer-arrays": (b"", b""),
    "character": (b"", b"Fortran character and internal IO passed\n"),
    "input": (b"    21     3\n", b"Fortran input sum=  24\n"),
    "list-input": (b"21,3\n", b"Fortran list input sum=  24\n"),
    "arithmetic": (b"", b"Fortran real=  4.50 double=  9.00\n"),
    "files": (b"", b"Fortran files passed\n"),
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command(argv, cwd, env, data=b"", timeout=60):
    result = {"command": [str(a) for a in argv]}
    try:
        run = subprocess.run(argv, cwd=cwd, env=env, input=data,
                             capture_output=True, timeout=timeout)
        result.update(exitCode=run.returncode, timedOut=False,
                      stdoutHex=run.stdout.hex(), stderrHex=run.stderr.hex())
    except subprocess.TimeoutExpired as error:
        result.update(exitCode=None, timedOut=True,
                      stdoutHex=(error.stdout or b"").hex(),
                      stderrHex=(error.stderr or b"").hex())
    return result


def image_size(path):
    image = bytearray()
    ended = False
    for line in path.read_text().splitlines():
        if not line.startswith(":"):
            raise ValueError("invalid Intel HEX record")
        row = bytes.fromhex(line[1:])
        if len(row) != row[0] + 5 or sum(row) % 256:
            raise ValueError("invalid Intel HEX length/checksum")
        if row[3] == 1:
            if row != bytes.fromhex("00000001ff") or ended:
                raise ValueError("invalid Intel HEX EOF")
            ended = True
        elif row[3] == 0 and not ended:
            if int.from_bytes(row[1:3], "big") != len(image):
                raise ValueError("noncontiguous Intel HEX image")
            image.extend(row[4:-1])
        else:
            raise ValueError("unexpected Intel HEX record")
    if not ended:
        raise ValueError("missing Intel HEX EOF")
    return len(image)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", required=True, type=Path)
    parser.add_argument("--target", action="append", dest="targets")
    parser.add_argument("--cpm-emu", type=Path)
    parser.add_argument("--emvm", type=Path)
    parser.add_argument("--em-int", type=Path)
    parser.add_argument("--emu8051-run", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / ".obj/fortran-runtime")
    args = parser.parse_args()
    staging, out = args.staging.resolve(), args.output.resolve()
    targets = args.targets or list(LINUX)
    out.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, ACKDIR=str(staging))
    runners = {}
    for target in targets:
        if target in LINUX:
            executable = shutil.which(LINUX[target])
            runner = [executable] if executable else []
        elif target == "emvm":
            runner = [str(args.emvm.resolve())] if args.emvm else []
        elif target in ("em22", "em24", "em44"):
            runner = [str(args.em_int.resolve())] if args.em_int else []
        elif target == "cpm":
            runner = [str(args.cpm_emu.resolve())] if args.cpm_emu else []
        elif target in I51:
            runner = ([str(args.emu8051_run.resolve()), "-p", str(I51[target]),
                       "-n", "100000000"] if args.emu8051_run else [])
        else:
            parser.error("no runner defined for " + target)
        if not runner or not Path(runner[0]).is_file():
            parser.error("missing execution runner for " + target)
        runners[target] = runner

    source_identity = source_metadata(ROOT, excluded_paths=BUILD_PRODUCTS)
    staging_identity = staged_inventory(staging)
    inputs = {str(staging / entry["path"]): entry["sha256"]
              for entry in staging_identity["files"] if entry["type"] == "file"}
    inputs[str(Path(__file__).resolve())] = sha(Path(__file__))
    inputs.update({str(p): sha(p) for p in FIXTURES.glob("*.f")})
    for p in [staging / "bin/ack", staging / "lib/ack/f2c",
              staging / "share/ack/descr/fe"]:
        inputs[str(p)] = sha(p)
    for target in targets:
        for p in (staging / "share/ack" / target).glob("*.a"):
            inputs[str(p)] = sha(p)
        p = staging / "share/ack/descr" / target
        inputs[str(p)] = sha(p)
        p = Path(runners[target][0])
        inputs[str(p)] = sha(p)
    report = {"schemaVersion": 1, "status": "running",
              "scope": "Exact target execution of the selected fixtures; no hardware claim",
              "sourceRevision": subprocess.check_output(
                  ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
              "source": source_identity, "staging": staging_identity,
              "inputSha256": inputs, "cells": []}
    failed = False
    try:
        for target in targets:
            cases = ["integer-core", "integer-arrays"]
            if target not in I51:
                cases += ["character"]
            if target != "cpm" and target not in I51:
                cases += ["input"]
            if target in LINUX or target in ("em22", "em24", "em44"):
                cases += ["bit-constants", "decimal-constants", "list-input", "arithmetic", "files"]
            for name in cases:
                for negative in ([False, True] if name in ("integer-core", "integer-arrays") else [False]):
                    source = (FIXTURES / (name + ".f")).read_text()
                    if negative:
                        expected_sum = "S.NE.70" if name == "integer-core" else "S.NE.124"
                        if source.count(expected_sum) != 1:
                            raise ValueError("negative control replacement is not unique")
                        source = source.replace(expected_sum, "S.NE.999")
                    for opt in (0, 1):
                        cell_name = f"{target}-{name}-negative{int(negative)}-O{opt}"
                        directory = out / cell_name
                        directory.mkdir(exist_ok=True)
                        guest = directory / "guest"
                        guest.mkdir(exist_ok=True)
                        full_em = target in ("em22", "em24", "em44")
                        interpreter_log = guest / "int.mess"
                        if full_em:
                            interpreter_log.unlink(missing_ok=True)
                        if name == "files" and any(guest.iterdir()):
                            raise ValueError("file-test directory is not clean: " + str(guest))
                        (directory / "main.f").write_text(source)
                        artifact = directory / ("program.ihx" if target in I51 else "program.bin")
                        artifact.unlink(missing_ok=True)
                        compiled = command([str(staging / "bin/ack"), "-m" + target,
                            "-O" + str(opt), "-w", "main.f", "-o", artifact.name], directory, env)
                        row = {"target": target, "fixture": name, "negativeControl": negative,
                               "optimization": opt, "compile": compiled, "passed": False,
                               "sourceSha256": hashlib.sha256(source.encode()).hexdigest()}
                        if compiled["exitCode"] == 0 and artifact.is_file():
                            row["artifactSha256"] = sha(artifact)
                            row["artifactBytes"] = artifact.stat().st_size
                            if target in I51:
                                row["imageBytes"] = image_size(artifact)
                            data, expected = CASES[name]
                            diagnostic = b"STOP 1 statement executed\n" if negative else b""
                            separate_stderr = target in LINUX or full_em
                            expected_error = diagnostic if separate_stderr else b""
                            if not separate_stderr:
                                expected += diagnostic
                            if target in I51:
                                expected += b"\x00"
                            run = command([*runners[target], str(artifact)], guest, env,
                                          data=data, timeout=30)
                            stdout = bytes.fromhex(run["stdoutHex"])
                            if target == "cpm":
                                stdout = stdout.replace(b"\r\n", b"\n")
                            row.update(run=run, expectedStdoutHex=expected.hex(),
                                       expectedStderrHex=expected_error.hex(),
                                       passed=run["exitCode"] == 0 and stdout == expected
                                       and bytes.fromhex(run["stderrHex"]) == expected_error)
                            if full_em:
                                if interpreter_log.is_file():
                                    row["interpreterLog"] = {"path": interpreter_log.relative_to(out).as_posix(),
                                                             "sha256": sha(interpreter_log)}
                                else:
                                    row["passed"] = False
                                    row["error"] = "checked interpreter did not retain its diagnostic log"
                            if name == "files":
                                leftovers = sorted(p.name for p in guest.iterdir()
                                    if not (full_em and p == interpreter_log))
                                row["remainingFiles"] = leftovers
                                row["passed"] &= not leftovers
                        failed |= not row["passed"]
                        report["cells"].append(row)
                        print(cell_name, "passed" if row["passed"] else "FAILED", flush=True)
                        if not row["passed"]:
                            print(json.dumps(row), flush=True)
                        (out / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
        if inputs != {name: sha(Path(name)) for name in inputs}:
            raise RuntimeError("qualification inputs changed during execution")
        if staged_inventory(staging) != staging_identity:
            raise RuntimeError("staging inventory changed during execution")
        if source_metadata(ROOT, excluded_paths=BUILD_PRODUCTS) != source_identity:
            raise RuntimeError("source inventory changed during execution")
        report["status"] = "failed" if failed else "passed"
    except Exception as error:
        report.update(status="failed", error=str(error))
        failed = True
        print(error, flush=True)
    finally:
        (out / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
