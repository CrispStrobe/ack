#!/usr/bin/env python3
"""Regression test for em_ass library selection.

Builds a library whose members are in reverse dependency order:
main needs b, b needs c, and c comes before b in the archive. A single
pass over the archive skips c (nothing needs it yet), then loads b. em_ass
must scan again and load c. It must also leave out a member nothing needs,
and never load a member twice.
"""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCES = {
    "c.c": "int c(int x) { return x + 1; }\n",
    "b.c": "int c(int); int b(int x) { return c(x) * 2; }\n",
    "unused.c": "int unused(int x) { return x - 1; }\n",
    "main.c": "int b(int); int main(void) { return b(20); }\n",
}


def run(cmd, **kwargs):
    result = subprocess.run(cmd, capture_output=True, text=True, **kwargs)
    if result.returncode != 0:
        sys.stderr.write(result.stdout + result.stderr)
        raise SystemExit(f"failed: {' '.join(map(str, cmd))}")
    return result.stdout + result.stderr


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True, help="staged ACK prefix")
    args = parser.parse_args()
    staging = args.staging.resolve()
    ack = staging / "bin" / "ack"
    aal = staging / "bin" / "aal"
    em_ass = staging / "lib" / "ack" / "em_ass"
    plat = staging / "share" / "ack" / "em22"
    os.environ["ACKDIR"] = str(staging)

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for name, text in SOURCES.items():
            (tmp / name).write_text(text)
        for name in ("c", "b", "unused"):
            run([ack, "-mem22", "-O", "-LIB", "-c.m", "-o", f"{name}.m", f"{name}.c"], cwd=tmp)
        run([ack, "-mem22", "-O", "-c.m", "-o", "main.m", "main.c"], cwd=tmp)
        # Omit the archive first. -U permits an incomplete image but the
        # unresolved procedure still belongs on stderr, apart from listings.
        libs = [plat / "libc.a", plat / "libsys.a", plat / "libend.a"]
        for flags, status in (([], 1), (["-U"], 0)):
            output = tmp / "incomplete.out"
            result = subprocess.run([em_ass, *flags, "-o", output, plat / "c-ansi.m", "main.m", *libs],
                                    cwd=tmp, capture_output=True, text=True, timeout=20)
            if (result.returncode != status or output.exists() != (status == 0) or result.stdout
                    or result.stderr != "Unresolved references\n  Procedures:\n    b\n  Data:\n"):
                raise SystemExit(f"unexpected incomplete link: {result}, output exists: {output.exists()}")

        # c before b: needs a second pass.
        run([aal, "qc", "libt.a", "unused.m", "c.m", "b.m"], cwd=tmp)
        listing = run([em_ass, "-p", "-o", "t.out", plat / "c-ansi.m", "main.m", "libt.a", *libs], cwd=tmp)

    procs = [line.split()[3] for line in listing.splitlines() if len(line.split()) >= 5]
    failures = []
    for name in ("main", "b", "c"):
        if procs.count(name) != 1:
            failures.append(f"{name} loaded {procs.count(name)} times")
    if "unused" in procs:
        failures.append("unused was loaded")
    if "Unresolved" in listing:
        failures.append("unresolved references")
    if failures:
        print(listing)
        print("FAIL: " + "; ".join(failures))
        return 1
    print("PASS: em_ass rescans libraries; " + ", ".join(procs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
