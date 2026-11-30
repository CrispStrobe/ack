#!/usr/bin/env python3
"""Check real empty EM string initializers and retain malformed-label rejection."""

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
    parser.add_argument("--em22-staging", type=Path, required=True)
    parser.add_argument("--em44-staging", type=Path, required=True)
    parser.add_argument("--assembler", type=Path, required=True)
    parser.add_argument("--preceding-assembler", type=Path)
    parser.add_argument("--runner", type=Path, required=True)
    parser.add_argument("--workdir", type=Path, required=True)
    args = parser.parse_args()
    for key, value in vars(args).items():
        if value is not None:
            setattr(args, key, value.resolve())
    args.workdir.mkdir(parents=True, exist_ok=True)
    source = ROOT / "tests/em-ass-empty"
    report = {"sources": {str(path.relative_to(ROOT)): sha(path) for path in
                          (source / "check.c", source / "strings.e.in", ROOT / "util/ass/assci.c")},
              "tools": {str(path): sha(path) for path in [args.assembler, args.runner]
                        + ([args.preceding_assembler] if args.preceding_assembler else [])},
              "cases": [], "commands": []}

    def run(command, env):
        result = subprocess.run([str(x) for x in command], cwd=args.workdir, env=env,
                                capture_output=True, timeout=20)
        report["commands"].append({"argv": [str(x) for x in command], "exit": result.returncode,
                                    "stdoutHex": result.stdout.hex(), "stderrHex": result.stderr.hex()})
        return result

    for word in (2, 4):
        plat = "em" + str(word) * 2
        staging = getattr(args, plat + "_staging")
        env = os.environ | {"ACKDIR": str(staging)}
        data = (source / "strings.e.in").read_bytes().replace(b"@WORD@", str(word).encode())
        for optimization in (0, 1):
            for name, encoded, expected in (
                ("positive", data, 0),
                ("wrong-value", data.replace(b"1234", b"1235"), 1),
                ("dangling-label", data.replace(b" con ''\n exa con_value\n", b"", 1), None),
            ):
                stem = "%s-O%d-%s" % (plat, optimization, name)
                em = args.workdir / (stem + ".e")
                em.write_bytes(encoded)
                binary = args.workdir / (stem + ".out")
                command = [staging / "bin/ack", "-m" + plat, "-O" + str(optimization),
                           "-Rasld=" + str(args.assembler), "-o", binary, source / "check.c", em]
                compiled = run(command, env)
                row = {"platform": plat, "optimization": optimization, "control": name,
                       "compiled": compiled.returncode == 0}
                if expected is None:
                    row["passed"] = compiled.returncode != 0 and b"no pseudo after data label" in compiled.stderr
                elif compiled.returncode == 0:
                    executed = run([args.runner, binary], env)
                    row.update(exit=executed.returncode, expectedExit=expected, artifactSha256=sha(binary),
                               passed=executed.returncode == expected and not executed.stdout and not executed.stderr)
                else:
                    row["passed"] = False
                report["cases"].append(row)
                if name == "positive" and args.preceding_assembler:
                    command[3] = "-Rasld=" + str(args.preceding_assembler)
                    old = run(command, env)
                    report["cases"].append({"platform": plat, "optimization": optimization,
                        "control": "preceding-assembler", "passed": old.returncode != 0
                        and b'unknown byte at start of "line"' in old.stderr})
    report["passed"] = all(row["passed"] for row in report["cases"])
    (args.workdir / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": report["passed"], "cases": report["cases"]}, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
