#!/usr/bin/env python3
"""Check compact MON5 compatibility and measured embedded Occam capacities."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--mini", type=Path, required=True)
    parser.add_argument("--host", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cc", default="cc")
    args = parser.parse_args()
    staging, mini, host, output = (p.resolve() for p in
                                   (args.staging, args.mini, args.host, args.output))
    output.mkdir(parents=True, exist_ok=True)
    optab = mini.parent.parent / "+optab/optab.h"
    if not optab.is_file():
        parser.error("--mini must refer to the normal build with its sibling +optab/optab.h")
    compiler = shutil.which(args.cc)
    if not compiler:
        parser.error("missing native C compiler")
    env = dict(os.environ, ACKDIR=str(staging))
    inputs = {p: sha(p) for p in (mini, host, optab, Path(compiler), Path(__file__).resolve())}
    for tree in (staging, ROOT / "util/emvm", ROOT / "modules/src/em_hostio", ROOT / "tests/emvm"):
        inputs.update({p: sha(p) for p in tree.rglob("*") if p.is_file()})
    inputs[ROOT / "scripts/z80bench-parity.py"] = sha(ROOT / "scripts/z80bench-parity.py")
    report = {"schemaVersion": 1, "status": "failed", "cases": [],
              "scope": "Real legacy and POSIX host execution; configured embedded VM memory checks, not hardware execution",
              "inputs": {str(p): value for p, value in inputs.items()},
              "sourceRevision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()}

    def run(argv, cwd):
        completed = subprocess.run(argv, cwd=cwd, env=env, capture_output=True,
                                   stdin=subprocess.DEVNULL, timeout=20)
        return {"command": [str(a) for a in argv], "exitCode": completed.returncode,
                "stdoutHex": completed.stdout.hex(), "stderr": completed.stderr.decode(errors="replace")}

    try:
        for opt in (0, 1):
            directory = output / ("legacy-open-O" + str(opt)); directory.mkdir()
            shutil.copyfile(ROOT / "tests/emvm/legacy-open.c", directory / "main.c")
            (directory / "legacy-input.bin").write_bytes(b"Q")
            compiled = run([staging / "bin/ack", "-memvm", "-O" + str(opt),
                            "main.c", "-o", "program.out"], directory)
            if compiled["exitCode"]:
                raise RuntimeError("legacy-open fixture did not compile: " + str(compiled))
            legacy = run([mini, "program.out"], directory)
            hosted = run([host, "program.out"], directory)
            row = {"case": "legacy-open", "optimization": opt, "compile": compiled,
                   "legacy": legacy, "host": hosted,
                   "imageSha256": sha(directory / "program.out"),
                   "passed": legacy["exitCode"] == 2 and legacy["stdoutHex"] == ""
                     and "unsupported monitor call 5\n" in legacy["stderr"]
                     and hosted["exitCode"] == 0 and hosted["stderr"] == ""
                     and bytes.fromhex(hosted["stdoutHex"]) == b"legacy open: ok\n"}
            report["cases"].append(row)

        directory = output / "minimum"; directory.mkdir()
        shutil.copyfile(ROOT / "tests/emvm/minimum.ocm", directory / "minimum.ocm")
        compiled = run([staging / "bin/ack", "-memvm", "-O1", "minimum.ocm",
                        "-o", "program.out"], directory)
        if compiled["exitCode"]:
            raise RuntimeError("minimum fixture did not compile: " + str(compiled))
        image = directory / "program.out"
        data_bytes = int.from_bytes(image.read_bytes()[26:28], "little")
        ordinary = run([mini, image], directory)
        if ordinary["exitCode"] or ordinary["stdoutHex"] or ordinary["stderr"]:
            raise RuntimeError("minimum program must execute on the ordinary compact host")
        for part, budget in (("stc12", 768), ("stc15", 1536)):
            runner = directory / ("emvm-" + part)
            built = run([compiler, "-O2", "-DEM_MEMSIZE=" + str(budget),
                "-I" + str(ROOT / "util/emvm"), "-I" + str(optab.parent),
                ROOT / "util/emvm/host.c", ROOT / "util/emvm/emvm.c", "-o", runner], directory)
            if built["exitCode"]:
                raise RuntimeError("bounded embedded core did not build: " + str(built))
            result = run([runner, image], directory)
            # Record the actual outcome; fitting programs must not be relabeled
            # as exclusions. This is a capacity probe, not an expected failure.
            report["cases"].append({"case": "minimum-capacity", "part": part,
                "memoryBytes": budget, "dataBytes": data_bytes,
                "imageBytes": image.stat().st_size, "imageSha256": sha(image),
                "runnerSha256": sha(runner), "build": built, "run": result,
                "outcome": "fits" if result["exitCode"] == 0 else "rejected",
                "passed": result["stdoutHex"] == "" and
                    ((result["exitCode"] == 0 and result["stderr"] == "")
                     or (result["exitCode"] == 2 and any(message in result["stderr"]
                         for message in ("emvm: failure 513 ", "emvm: failure 514 "))))} )
        for path, expected in inputs.items():
            if sha(path) != expected:
                raise RuntimeError("qualification input changed: " + str(path))
        report["status"] = "passed" if all(row["passed"] for row in report["cases"]) else "failed"
    finally:
        (output / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
    print("Compact monitor compatibility and capacity controls:", report["status"])
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
