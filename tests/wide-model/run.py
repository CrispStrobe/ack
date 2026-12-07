#!/usr/bin/env python3
"""Wide-model vertical slice: 64-bit values on the existing EM44 path (M3).

Builds ``slice.c`` with the staged C frontend for em44 twice:

  * without ``-Vq8.4`` — the platform descriptor must refuse ``long long``
    ("no long long for this machine"), which is the current 32-bit value
    model;
  * with ``-Vq8.4`` — the program must link, run under the staged ``em_int``
    and print exactly the oracle computed here in Python.

A deliberately wrong oracle is fed to the same comparison as a negative
control, so a harness that compares nothing cannot pass.

Exit status: 0 pass, 1 mismatch/failure, 77 skipped (staged tools absent).
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
MASK = (1 << 64) - 1


def oracle():
    x = 0x0123456789ABCDEF
    x = (x ^ ((x << 13) & MASK)) & MASK
    x = (x ^ (x >> 7)) & MASK
    x = (x ^ ((x << 17) & MASK)) & MASK
    return "model: int=4 long=4 llong=8 ptr=4\nmix:%016x\nbad=0\n" % x


def run(cmd, **kwargs):
    return subprocess.run(cmd, capture_output=True, text=True, **kwargs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path,
                        default=HERE.parents[1] / ".obj/nat/staging")
    parser.add_argument("--source", type=Path, default=HERE / "slice.c")
    parser.add_argument("--output", type=Path,
                        help="write a JSON report here")
    args = parser.parse_args()

    source = args.source.resolve()
    staging = args.staging.resolve()
    ack = staging / "bin/ack"
    interp = staging / "lib/ack/em_int"
    if not (ack.exists() and interp.exists()):
        print("SKIP: no staged ack/em_int at %s" % staging, file=sys.stderr)
        return 77

    work = Path(tempfile.mkdtemp(prefix="wide-model-"))
    checks = []
    ok = True

    def record(name, passed, detail=""):
        nonlocal ok
        checks.append({"name": name, "passed": passed, "detail": detail})
        if not passed:
            ok = False
        print("%-42s %s %s" % (name, "PASS" if passed else "FAIL", detail))

    env = dict(os.environ, ACKDIR=str(staging), TMPDIR=str(work))

    try:
        # 1. the descriptor refuses long long without an explicit -Vq
        refused = run([str(ack), "-mem44", "-c", str(source),
                       "-o", str(work / "default.k")], cwd=work, env=env)
        out = (refused.stdout + refused.stderr).strip()
        record("default descriptor refuses long long",
               refused.returncode != 0 and "no long long" in out, out)

        # 2. build and run with the 64-bit value model enabled
        built = run([str(ack), "-mem44", "-Vq8.4", str(source),
                     "-o", str(work / "slice.out")], cwd=work, env=env)
        if built.returncode != 0:
            record("build slice.c (-mem44 -Vq8.4)", False,
                   (built.stdout + built.stderr).strip())
        else:
            record("build slice.c (-mem44 -Vq8.4)", True)
            went = run([str(interp), str(work / "slice.out")])
            record("em_int exit status 0", went.returncode == 0,
                   "exit=%d" % went.returncode)
            record("stdout equals Python oracle", went.stdout == oracle(),
                   repr(went.stdout))
            wrong = oracle().replace("bad=0", "bad=1")
            record("negative control rejects a wrong oracle",
                   went.stdout != wrong)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    report = {"staging": str(staging), "source": str(source),
              "oracle": oracle(), "ok": ok, "checks": checks}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
