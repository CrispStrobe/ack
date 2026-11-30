#!/usr/bin/env python3
"""Check that EM STR 0 preserves values already on the operand stack.

Each EM control saves LB, temporarily changes LB, then uses the saved value.
The fourth reproduces the Algol 68 runtime's parent-frame copy sequence.
The independent C caller checks values and continued execution at O0/O1;
deliberately wrong expectations must fail the observable oracle.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
EM = """ mes 2,4,4
scratch
 con 0,0,0,0,0,0,0,0
copy
 con 0,0,0,0,0,0,0,0
 exp $literal_frame
 pro $literal_frame,0
 lor 0
 lae scratch+16
 str 0
 str 0
 loc 17
 ret 4
 end 0
 exp $dynamic_frame
 pro $dynamic_frame,0
 lor 0
 lol 0
 str 0
 str 0
 loc 23
 ret 4
 end 0
 exp $duplicate_frame
 pro $duplicate_frame,0
 lor 0
 dup 4
 lae scratch+16
 str 0
 str 0
 lor 0
 cmp
 ret 4
 end 0
 exp $parent_frame
 pro $parent_frame,0
 lor 0
 dup 4
 dch
 dup 4
 str 0
 lae copy
 lal 0
 lor 0
 sbs 4
 loc 12
 ads 4
 bls 4
 str 0
 loc 37
 ret 4
 end 0
"""


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--backend", type=Path, help="default: staged Linux386 backend")
    parser.add_argument("--baseline-backend", type=Path)
    parser.add_argument("--qemu", type=Path, help="default: qemu-i386 on PATH")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.backend = args.backend or args.staging / "lib/ack/linux386/ncg"
    if args.qemu is None:
        runner = shutil.which("qemu-i386")
        if runner is None:
            parser.error("qemu-i386 is unavailable; supply --qemu")
        args.qemu = Path(runner)
    for key in ("staging", "backend", "baseline_backend", "qemu", "output"):
        value = getattr(args, key)
        if value:
            setattr(args, key, value.resolve())
    args.output.mkdir(parents=True, exist_ok=True)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    report = {"scope": "i386 EM saved frame values across STR 0",
              "sources": {str(path): sha(ROOT / path) for path in
                          ("mach/i386/ncg/table", "scripts/test-i386-frame.py")},
              "tools": {str(path): sha(path) for path in
                        (args.backend, args.qemu, args.staging / "bin/ack",
                         args.staging / "lib/ack/em_opt")}, "cases": []}
    if args.baseline_backend:
        report["tools"][str(args.baseline_backend)] = sha(args.baseline_backend)
    for optimization in (0, 1):
        variants = [("fixed", args.backend, False), ("negative", args.backend, True)]
        if args.baseline_backend:
            variants.append(("baseline", args.baseline_backend, False))
        for label, backend, negative in variants:
            directory = args.output / (label + "-O" + str(optimization))
            directory.mkdir(exist_ok=True)
            (directory / "frame.e").write_text(EM)
            expected_literal = 18 if negative else 17
            c = """#include <stdio.h>
int literal_frame(void), dynamic_frame(void *), duplicate_frame(void), parent_frame(void);
static unsigned long frame[8];
int main(void) {
    int failures = 0;
    if (literal_frame() != EXPECTED) ++failures;
    if (dynamic_frame(frame + 4) != 23) ++failures;
    if (duplicate_frame() != 0) ++failures;
    if (parent_frame() != 37) ++failures;
    printf("i386 frame: 4 checks, %d failures\\n", failures);
    return failures != 0;
}
""".replace("EXPECTED", str(expected_literal))
            (directory / "main.c").write_text(c)
            command = [str(args.staging / "bin/ack"), "-mlinux386", "-O" + str(optimization),
                       "-Rbe=" + str(backend), "-o", "program", "main.c", "frame.e"]
            built = subprocess.run(command, cwd=directory, env=os.environ | {"ACKDIR": str(args.staging)},
                                   capture_output=True, timeout=30)
            row = {"variant": label, "optimization": optimization, "compileCommand": command,
                   "compileExit": built.returncode, "compileStderr": built.stderr.decode(errors="replace"),
                   "sources": {name: sha(directory / name) for name in ("main.c", "frame.e")}}
            if built.returncode == 0:
                result = subprocess.run([str(args.qemu), str(directory / "program")],
                                        capture_output=True, timeout=10)
                expected = ("i386 frame: 4 checks, %d failures\n" % int(negative)).encode()
                row.update(artifactSha256=sha(directory / "program"), exit=result.returncode,
                           stdoutHex=result.stdout.hex(), stderrHex=result.stderr.hex(),
                           expectedStdoutHex=expected.hex())
                if label == "baseline":
                    row["passed"] = result.returncode != 0
                else:
                    row["passed"] = result.returncode == int(negative) and result.stdout == expected and not result.stderr
            else:
                row["passed"] = False
            report["cases"].append(row)
            print(label, optimization, "passed" if row["passed"] else "FAILED", flush=True)
    report["passed"] = all(row["passed"] for row in report["cases"])
    (args.output / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
