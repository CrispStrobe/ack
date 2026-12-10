#!/usr/bin/env python3
"""Turbo51-dialect Pascal programs on the 8051 targets (emu8051-stc).

Each tests/turbo51/NAME.p is compiled with ack -m<plat> -O -Rpc-T (the
lean start of doc/PASCAL-DIALECT.md), run on the
emulator, and its console output compared with NAME.out. The image size
and the cycle count are reported per program (the size and speed
comparison with Turbo51 in doc/TURBO51.md uses them).

    test-turbo51.py --staging <ack prefix> --emu8051-run <runner>
                    [--plat stc12 --part 0] [--only NAME]
"""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def image_size(ihx):
    """Bytes of code and initialised data in an Intel hex image."""
    n = 0
    for line in ihx.read_text().splitlines():
        if line.startswith(":") and line[7:9] == "00":
            n += int(line[1:3], 16)
    return n


def main():
    root = Path(__file__).resolve().parents[1]
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--staging", type=Path, required=True)
    p.add_argument("--emu8051-run", type=Path, required=True)
    p.add_argument("--plat", default="stc12")
    p.add_argument("--part", default="0")
    p.add_argument("--only")
    args = p.parse_args()
    staging = args.staging.resolve()
    env = dict(os.environ, ACKDIR=str(staging))
    failures = []
    srcs = sorted((root / "tests/turbo51").glob("*.p"))
    if args.only:
        srcs = [s for s in srcs if s.stem == args.only]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for src in srcs:
            # compiled by its bare name: Pascal keeps the file name in xdata
            (tmp / src.name).write_bytes(src.read_bytes())
            ihx = tmp / (src.stem + ".ihx")
            # -Rpc-T: Turbo51's lean start (no run-time error reports)
            r = subprocess.run([str(staging / "bin/ack"), f"-m{args.plat}", "-O",
                                "-Rpc-T", "-o", str(ihx), src.name], cwd=tmp, env=env,
                               capture_output=True, text=True)
            if r.returncode:
                failures.append(src.stem)
                print(f"FAIL {src.stem}: compile\n{r.stdout}{r.stderr}")
                continue
            r = subprocess.run([str(args.emu8051_run.resolve()), "-c", "-p", args.part,
                                "-n", "200000000", str(ihx)], stdin=subprocess.DEVNULL,
                               capture_output=True, timeout=600)
            out = r.stdout.replace(b"\0", b"").decode("latin-1")
            cycles = "?"
            for line in r.stderr.decode("latin-1").splitlines():
                if line.startswith("cycles "):
                    cycles = line.split()[1]
            lines = []
            for line in out.splitlines(keepends=True):
                if line.startswith("cycles "):
                    cycles = line.split()[1]
                else:
                    lines.append(line)
            got = "".join(lines).rstrip("\n") + "\n"
            want = (src.with_suffix(".out")).read_text()
            size = image_size(ihx)
            if got != want:
                failures.append(src.stem)
                print(f"FAIL {src.stem}: output differs (exit {r.returncode})")
                print("--- want\n" + want + "--- got\n" + got)
            else:
                print(f"ok   {src.stem:20s} {size:6d} bytes {cycles:>10s} cycles")
    if failures:
        print(f"{len(failures)} of {len(srcs)} failed: {' '.join(failures)}")
        sys.exit(1)
    print(f"{len(srcs)}/{len(srcs)} Turbo51 programs passed on {args.plat}")


if __name__ == "__main__":
    main()
