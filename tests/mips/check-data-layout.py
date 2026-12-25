#!/usr/bin/env python3
"""Execute the MIPS mixed-initializer regression at both local optimizations,
and the floating point tests of tests/plat."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess


ROOT = Path(__file__).resolve().parents[2]


def run(command, env, cwd):
    command = list(map(str, command))
    print("+ " + shlex.join(command), flush=True)
    try:
        result = subprocess.run(command, env=env, cwd=cwd,
                                stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, timeout=60)
    except subprocess.TimeoutExpired as error:
        def decode(value):
            return value.decode(errors="replace") if isinstance(value, bytes) else (value or "")
        return {"command": command, "returncode": None, "timed_out": True,
                "stdout": decode(error.stdout), "stderr": decode(error.stderr)}
    except OSError as error:
        return {"command": command, "returncode": None,
                "stdout": "", "stderr": str(error)}
    return {"command": command, "returncode": result.returncode,
            "stdout": result.stdout, "stderr": result.stderr}


def identity(path):
    path = Path(path).resolve()
    return {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ack", type=Path, required=True)
    parser.add_argument("--runner", default="qemu-mipsel")
    parser.add_argument("--output", type=Path, default=ROOT / ".obj/mips-data-layout")
    args = parser.parse_args()
    ack = args.ack.resolve()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, ACKDIR=str(ack.parent.parent))
    source = ROOT / "tests/mips/data-layout.c"
    expected = "ACK MIPS aggregate layout ok\n"
    runner = shlex.split(args.runner)
    if not runner:
        parser.error("--runner must name a command")
    records = []
    plain = [("data-layout", source, expected),
             ("signals", ROOT / "mach/arm/tests/signals.c", "signals ok\n"),
             ("longjmp", ROOT / "mach/arm/tests/longjmp.c", "10 13 16 19 250 1\n")]
    for name, program, wanted in plain:
        for opt in ("-O0", "-O1"):
            executable = output / (name + opt)
            executable.unlink(missing_ok=True)
            compiled = run([ack, "-mlinuxmips", opt, "-o", executable, program], env, output)
            record = {"test": name, "optimization": opt, "compile": compiled, "passed": False}
            if compiled["returncode"] == 0 and executable.is_file():
                record["artifact_sha256"] = hashlib.sha256(executable.read_bytes()).hexdigest()
                executed = run(runner + [executable], env, output)
                record["execute"] = executed
                record["passed"] = (executed["returncode"] == 0
                                    and executed["stdout"] == wanted
                                    and executed["stderr"] == "")
            records.append(record)
    library = ROOT / "tests/plat/lib"
    for test in sorted([*(ROOT / "tests/plat/floats").glob("*.c"),
                       *(ROOT / "tests/plat/nan-order").glob("*.c")]):
        for opt in ("-O0", "-O1", "-O4"):
            name, language = test.name.split(",")[:2]
            executable = output / (name + opt)
            executable.unlink(missing_ok=True)
            compiled = run([ack, "-mlinuxmips", "-." + language, opt,
                            "-I" + str(library), "-o",
                            executable, test, library / "test.c"], env, output)
            record = {"test": name, "optimization": opt, "compile": compiled,
                      "passed": False}
            if compiled["returncode"] == 0 and executable.is_file():
                executed = run(runner + [executable], env, output)
                record["execute"] = executed
                record["passed"] = (executed["returncode"] == 0
                                    and "@@FINISHED" in executed["stdout"]
                                    and "@@FAIL" not in executed["stdout"])
            if not record["passed"]:
                print("FAILED: " + name + " " + opt, flush=True)
            records.append(record)
    receipt = {"source": "tests/mips/data-layout.c",
               "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
               "ack": identity(ack),
               "runner_version": run(runner + ["--version"], env, output),
               "expected_stdout": expected, "cases": records,
               "passed": all(record["passed"] for record in records)}
    mcg = ack.parent.parent / "lib/ack/linuxmips/mcg"
    if mcg.is_file():
        receipt["mcg"] = identity(mcg)
    runner_path = shutil.which(runner[0])
    if runner_path:
        receipt["runner"] = identity(runner_path)
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    if not receipt["passed"]:
        raise SystemExit("MIPS regression failed; see " + str(output / "receipt.json"))
    print("MIPS regressions: %d output-checked executions passed" % len(records))


if __name__ == "__main__":
    main()
