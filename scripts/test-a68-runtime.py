#!/usr/bin/env python3
"""Qualify installed Algol 68 source routes with exact runtime and error oracles.

--target requires real execution; --link-target explicitly checks compilation
and linking only. Both native source suffixes, both optimization levels, a
deliberately wrong arithmetic expectation, and syntax/type failures are retained.
"""
import argparse
import json
import os
from pathlib import Path
import re
import resource
import shutil
import subprocess

from brickwright_provenance import BUILD_PRODUCTS, sha256, source_metadata, staged_inventory

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/a68-bootstrap"
LINUX = {"linux386": "qemu-i386", "linux68k": "qemu-m68k",
         "linuxmips": "qemu-mipsel", "linuxppc": "qemu-ppc"}


def command(argv, cwd, env, data=b""):
    result = {"argv": [str(value) for value in argv], "cwd": str(cwd)}
    try:
        run = subprocess.run(argv, cwd=cwd, env=env, input=data, capture_output=True, timeout=30)
        result.update(exitCode=run.returncode, timedOut=False,
                      stdoutHex=run.stdout.hex(), stderrHex=run.stderr.hex())
    except subprocess.TimeoutExpired as error:
        result.update(exitCode=None, timedOut=True,
                      stdoutHex=(error.stdout or b"").hex(), stderrHex=(error.stderr or b"").hex())
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--target", action="append", default=[], help="require execution on this target")
    parser.add_argument("--link-target", action="append", default=[], help="explicit compile/link-only target")
    parser.add_argument("--em-int", type=Path, help="full checked interpreter for EM targets")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    targets = args.target + args.link_target
    if not targets or len(set(targets)) != len(targets):
        parser.error("supply distinct --target and/or --link-target values")
    staging, output = args.staging.resolve(), args.output.resolve()
    if output == staging or output.is_relative_to(staging):
        parser.error("output must be outside the installed compiler")
    output.mkdir(parents=True, exist_ok=True)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    env = os.environ | {"ACKDIR": str(staging)}
    receipt = output / "qualification.json"
    report = {"schemaVersion": 1, "status": "failed", "cells": [], "runners": {},
              "scope": "Installed ACK Algol 68S compile/link, actual selected target execution, "
                       "and independent wrong-oracle/source-rejection controls. Link-only targets "
                       "are explicitly not runtime-qualified.",
              "executionTargets": args.target, "linkOnlyTargets": args.link_target}
    save = lambda: receipt.write_text(json.dumps(report, indent=2) + "\n")
    inputs = {}
    try:
        report["source"] = source_metadata(ROOT, excluded_paths=BUILD_PRODUCTS)
        report["staging"] = staged_inventory(staging)
        inputs = {str(staging / entry["path"]): entry["sha256"]
                  for entry in report["staging"]["files"] if entry["type"] == "file"}
        inputs[str(Path(__file__).resolve())] = sha256(Path(__file__))
        sources = {name: (FIXTURES / name).read_text()
                   for name in ("hello.8", "runtime.8", "transput.8", "nested.8", "external-names.8",
                                "syntax-error.8", "type-error.8")}
        inputs.update({str(FIXTURES / name): sha256(FIXTURES / name) for name in sources})
        if sources["runtime.8"].count("CHECK(SUM = 91);") != 1:
            raise RuntimeError("independent arithmetic control no longer applies uniquely")
        cases = [
            ("hello", "main.8", sources["hello.8"], "ACK Algol 68\n", None, b""),
            ("runtime", "main.a68", sources["runtime.8"], "Algol 68 runtime: 18 checks, 0 failures\n", None, b""),
            ("nested", "main.a68", sources["nested.8"], "nested:55:49\n", None, b""),
            ("external-names", "main.8", sources["external-names.8"], "external names passed\n", None, b""),
            ("external-wrong-expectation", "main.a68",
             sources["external-names.8"].replace("SQRT(16.0) - 4.0", "SQRT(16.0) - 5.0"),
             "external names rejected expectation\n", None, b""),
            ("wrong-expectation", "main.8", sources["runtime.8"].replace("CHECK(SUM = 91);", "CHECK(SUM = 92);"),
             "Failed check 1\nAlgol 68 runtime: 18 checks, 1 failures\n", None, b""),
            ("transput", "main.8", sources["transput.8"], "read:42:3.25\nwrite:-17\nput:25\n", None,
             b"42 3.25 -17\n"),
            ("transput-altered-input", "main.a68", sources["transput.8"], "read:43:3.25\nwrite:-17\nput:26\n", None,
             b"43 3.25 -17\n"),
            ("syntax-error", "main.8", sources["syntax-error.8"], None, "MISSING UNIT", b""),
            ("type-error", "main.a68", sources["type-error.8"], None, "ILLEGAL MODE", b""),
        ]
        for target in targets:
            if not re.fullmatch(r"[a-z][a-z0-9]*", target) or not (staging / "share/ack/descr" / target).is_file():
                raise RuntimeError("unknown installed target: " + target)
            runner = None
            if target in args.target:
                if target in LINUX:
                    executable = shutil.which(LINUX[target])
                elif target in ("em22", "em24", "em44", "emvm"):
                    executable = args.em_int or staging / "lib/ack/em_int"
                else:
                    raise RuntimeError("no execution runner defined for " + target)
                if not executable or not Path(executable).is_file():
                    raise RuntimeError("required execution runner missing for " + target)
                runner = Path(executable).resolve()
                inputs[str(runner)] = sha256(runner)
                report["runners"][target] = {"path": str(runner), "sha256": inputs[str(runner)]}
                if target in LINUX:
                    report["runners"][target]["version"] = command([runner, "--version"], output, env)
            for name, entrypoint, source, body, diagnostic, data in cases:
                for optimization in (0, 1):
                    directory = output / target / (name + "-O" + str(optimization))
                    directory.mkdir(parents=True, exist_ok=True)
                    source_path, artifact = directory / entrypoint, directory / "program.out"
                    source_path.write_text(source)
                    artifact.unlink(missing_ok=True)
                    for filename in ("main.lst", "main.8.lst", "main.a68.lst", "int.mess", "compiler-int.mess"):
                        (directory / filename).unlink(missing_ok=True)
                    row = {"target": target, "id": name, "optimization": optimization,
                           "sourceSha256": sha256(source_path), "entrypoint": entrypoint, "passed": False}
                    report["cells"].append(row)
                    row["compile"] = compiled = command([staging / "bin/ack", "-m" + target,
                        "-O" + str(optimization), "-o", artifact.name, entrypoint], directory, env)
                    listings = sorted(directory.glob("*.lst"))
                    row["listings"] = [{"path": listing.relative_to(output).as_posix(),
                                        "bytes": listing.stat().st_size, "sha256": sha256(listing)}
                                       for listing in listings]
                    compiler_log = directory / "int.mess"
                    if compiler_log.is_file():
                        kept = directory / "compiler-int.mess"
                        shutil.copyfile(compiler_log, kept)
                        row["compilerInterpreterLog"] = {"path": kept.relative_to(output).as_posix(), "sha256": sha256(kept)}
                        compiler_log.unlink()
                    if diagnostic:
                        observed = bytes.fromhex(compiled["stdoutHex"] + compiled["stderrHex"]).decode(errors="replace")
                        for listing in listings:
                            observed += listing.read_text(errors="replace")
                        row.update(kind="source-rejection", expectedDiagnostic=diagnostic)
                        row["passed"] = (not compiled["timedOut"] and compiled["exitCode"] is not None
                            and 0 < compiled["exitCode"] < 128 and diagnostic in observed and not artifact.exists())
                    else:
                        row["kind"] = "wrong-oracle" if name.endswith("wrong-expectation") else "source-program"
                        good = not compiled["timedOut"] and compiled["exitCode"] == 0 and artifact.is_file()
                        if good:
                            row["artifact"] = {"path": artifact.relative_to(output).as_posix(),
                                               "bytes": artifact.stat().st_size, "sha256": sha256(artifact)}
                            good = artifact.stat().st_size > 0
                        if good and runner:
                            expected = "STARTING ...\n" + body + "\n ... AND YET ANOTHER ALGOL68 PROGRAM RUNS TO COMPLETION\n"
                            row["execution"] = executed = command([runner, artifact], directory, env, data)
                            executed["stdinHex"] = data.hex()
                            executed["expectedStdoutHex"] = expected.encode().hex()
                            good = (not executed["timedOut"] and executed["exitCode"] == 0
                                    and executed["stdoutHex"] == expected.encode().hex() and executed["stderrHex"] == "")
                            executed["status"] = "passed" if good else "failed"
                            if compiler_log.is_file():
                                executed["interpreterLog"] = {"path": compiler_log.relative_to(output).as_posix(),
                                                              "sha256": sha256(compiler_log)}
                                executed["interpreterWarnings"] = [int(value) for value in re.findall(
                                    r"^\(Warning (\d+),", compiler_log.read_text(errors="replace"), re.MULTILINE)]
                        elif good:
                            row["execution"] = {"status": "not-run", "reason": "explicit --link-target scope"}
                        row["passed"] = good
                    save()
        for filename, digest in inputs.items():
            if sha256(Path(filename)) != digest:
                raise RuntimeError("qualification input changed during execution: " + filename)
        report["status"] = "passed" if all(row["passed"] for row in report["cells"]) else "failed"
    except Exception as error:
        report["error"] = {"type": type(error).__name__, "message": str(error)}
    finally:
        report["inputSha256"] = inputs
        report["summary"] = {"cells": len(report["cells"]),
            "passed": sum(row["passed"] for row in report["cells"]),
            "executionsPassed": sum(row.get("execution", {}).get("status") == "passed" for row in report["cells"]),
            "executionsNotRun": sum(row.get("execution", {}).get("status") == "not-run" for row in report["cells"])}
        save()
    if report["status"] != "passed":
        raise SystemExit("Algol 68 runtime gate failed: " + str(receipt))
    print("Algol 68 installed routes:", report["summary"])


if __name__ == "__main__":
    main()
