#!/usr/bin/env python3
"""Turbo51-dialect Pascal programs on the 8051 targets (emu8051-stc).

Each tests/turbo51/NAME.p is compiled with ack -m<plat> -O -Rpc-T (the
lean start of doc/PASCAL-DIALECT.md), run on the
emulator, and its console output compared with NAME.out. A directory
tests/turbo51/NAME/ is a program with units: its file "units" names them
in compile order (each U.pas is compiled with ack -c), main.p is the
program and main.out its output. A program that says "not on: <plats>"
in a comment is skipped on those platforms. The image size
and the cycle count are reported per program (the size and speed
comparison with Turbo51 in doc/TURBO51.md uses them).

    test-turbo51.py --staging <ack prefix> --emu8051-run <runner>
                    [--plat stc12 --part 0] [--only NAME]
"""
import argparse
import os
import re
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
    p.add_argument("--update", action="store_true",
                   help="write each program's output as its expected .out")
    args = p.parse_args()
    staging = args.staging.resolve()
    env = dict(os.environ, ACKDIR=str(staging))
    failures = []
    skipped = 0
    srcs = sorted((root / "tests/turbo51").glob("*.p"))
    srcs += sorted(d / "main.p" for d in (root / "tests/turbo51").iterdir()
                   if (d / "units").is_file())
    srcs += sorted((root / "tests/turbo51/invalid").glob("*.p"))
    if args.only:
        srcs = [s for s in srcs
                if (s.parent.name if s.name == "main.p" else s.stem) == args.only]
        if not srcs:
            p.error(f"no test is called {args.only}")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for src in srcs:
            name = src.parent.name if src.name == "main.p" else src.stem
            m = re.search(r"not on:([ a-z0-9]*)", src.read_text())
            if m and args.plat in m.group(1).split():
                print(f"skip {name} (not on {args.plat})")
                skipped += 1
                continue
            work = tmp / name
            work.mkdir()
            # compiled by its bare name: Pascal keeps the file name in xdata
            (work / src.name).write_bytes(src.read_bytes())
            # and the include files ({$I name}) next to it
            for inc in src.parent.glob("*.inc"):
                (work / inc.name).write_bytes(inc.read_bytes())
            ihx = work / (src.stem + ".ihx")
            ack = [str(staging / "bin/ack"), f"-m{args.plat}", "-O", "-Rpc-T"]
            objs = []
            r = None
            if src.name == "main.p":
                for u in (src.parent / "units").read_text().split():
                    (work / (u + ".pas")).write_bytes((src.parent / (u + ".pas")).read_bytes())
                for u in (src.parent / "units").read_text().split():
                    r = subprocess.run(ack + ["-c", u + ".pas"], cwd=work, env=env,
                                       capture_output=True, text=True)
                    if r.returncode:
                        break
                    objs.append(u + ".o")
            if not r or not r.returncode:
                # -Rpc-T: Turbo51's lean start (no run-time error reports)
                r = subprocess.run(ack + ["-o", str(ihx), src.name] + objs, cwd=work,
                                   env=env, capture_output=True, text=True)
            if src.parent.name == "invalid":
                expected = src.with_suffix(".err").read_text().strip()
                if r.returncode and expected in r.stderr and not ihx.exists():
                    print(f"ok   {name:20s} rejected at compile time")
                else:
                    failures.append(name)
                    print(f"FAIL {name}: expected compile diagnostic {expected!r}\n{r.stdout}{r.stderr}")
                continue
            if r.returncode:
                failures.append(name)
                print(f"FAIL {name}: compile\n{r.stdout}{r.stderr}")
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
            wantf = src.with_suffix(".out")
            if args.update and (not wantf.exists() or wantf.read_text() != got):
                wantf.write_text(got)
                print(f"updated {wantf}")
            want = wantf.read_text()
            size = image_size(ihx)
            if got != want:
                failures.append(name)
                print(f"FAIL {name}: output differs (exit {r.returncode})")
                print("--- want\n" + want + "--- got\n" + got)
            else:
                print(f"ok   {name:20s} {size:6d} bytes {cycles:>10s} cycles")
    checked = len(srcs) - skipped
    if failures:
        print(f"{len(failures)} of {checked} failed: {' '.join(failures)}")
        sys.exit(1)
    print(f"{checked}/{checked} Turbo51 checks passed on {args.plat} ({skipped} skipped)")


if __name__ == "__main__":
    main()
