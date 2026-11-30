#!/usr/bin/env python3
"""Exercise CPEM packed subword fields in the strict EM 4/4 interpreter."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("staging", "compiler", "baseline-compiler", "runner", "interpreter", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    for key in vars(args):
        setattr(args, key, getattr(args, key).resolve())
    args.output.mkdir(parents=True, exist_ok=True)
    report = {"scope": "CPEM packed fields under strict EM alignment", "cases": [],
              "sources": {str(path): sha(ROOT / path) for path in
                          ("lang/a68s/cpem/cpem.p", "tests/a68-bootstrap/packed.p",
                           "tests/a68-bootstrap/ini-adapter.c", "scripts/test-cpem-packed.py")},
              "tools": {str(path): sha(path) for path in
                        (args.compiler, args.baseline_compiler, args.runner, args.interpreter,
                         args.staging / "bin/ack", args.staging / "lib/ack/em_opt",
                         args.staging / "lib/ack/em_decode", args.staging / "lib/ack/em_ass")}}
    env = os.environ | {"ACKDIR": str(args.staging)}
    source = (ROOT / "tests/a68-bootstrap/packed.p").read_bytes()
    for label, compiler, data in (("aligned", args.compiler, source),
                                  ("negative", args.compiler, source.replace(b"120006", b"120007")),
                                  ("baseline", args.baseline_compiler, source)):
        directory = args.output / label
        directory.mkdir(exist_ok=True)
        row = {"variant": label, "commands": []}

        def run(command, stdin=None):
            command = [str(x) for x in command]
            result = subprocess.run(command, input=stdin, env=env, cwd=directory,
                                    capture_output=True, timeout=30)
            row["commands"].append({"argv": command, "exit": result.returncode,
                                     "stdoutHex": result.stdout.hex(), "stderrHex": result.stderr.hex()})
            return result

        (directory / "control").write_text("4\n8\n28\n1024\n32\n4\n4\n4\n4\npacked.p\n")
        (directory / "packed.p").write_bytes(data)
        emitted = run([args.runner, compiler, "packed.k", "control"], data)
        if emitted.returncode or (directory / "control").read_bytes():
            raise RuntimeError(label + " CPEM compilation failed")
        optimized = run([args.staging / "lib/ack/em_opt", "-m10", "packed.k"])
        (directory / "packed.m").write_bytes(optimized.stdout)
        decoded = run([args.staging / "lib/ack/em_decode", "packed.m"])
        (directory / "packed.e").write_bytes(decoded.stdout.replace(b"$m_a_i_n", b"$_m_a_i_n").replace(
            b"$_ini", b"$_c68ini"))
        linked = run([args.staging / "bin/ack", "-mem44", "-O1", "-.p",
                      "-I" + str(ROOT / "lang/pc/include"), "-o", "program.out",
                      "packed.e", ROOT / "tests/a68-bootstrap/ini-adapter.c"])
        if linked.returncode:
            raise RuntimeError(label + " link failed")
        executed = run([args.interpreter, "program.out"])
        row.update(artifactSha256=sha(directory / "program.out"), sourceSha256=sha(directory / "packed.p"),
                   stdout=executed.stdout.decode(errors="replace"), exit=executed.returncode,
                   interpreterMessages=(directory / "int.mess").read_text())
        expected = ((b"FAIL packed sum\n" if label == "negative" else b"") + b"CPEM packed fields OK\n")
        row["passed"] = (executed.returncode == 0 and executed.stdout == expected and not executed.stderr
                         if label != "baseline" else executed.returncode != 0 and "Bad pointer used" in row["interpreterMessages"])
        report["cases"].append(row)
    report["passed"] = all(row["passed"] for row in report["cases"])
    (args.output / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": report["passed"], "cases": [
        {key: row[key] for key in ("variant", "exit", "stdout", "passed")} for row in report["cases"]]}, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
