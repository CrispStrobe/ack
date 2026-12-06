#!/usr/bin/env python3
"""Compare the Z80 cg route (plat/z80native) with the i80 ncg route
(plat/z80bench) on the same C programs, on the same machine model.

For every fixture in plat/z80native/tests:

  1. compile it for both platforms with -t (keeping the linked .out);
  2. run both images on the same Z80 core (scripts/z80native-run.py), so the
     T-state counts are directly comparable even though one image is 8080
     code (which the Z80 executes unchanged);
  3. run the i80 image on the 8080 bench runner as well, and require the
     three outputs to agree;
  4. report .text/.rom/.data sizes from the .out and the T-states.

    z80native-compare.py --ack <staged>/bin/ack --emu <8080 runner> \
        --python <interpreter with the z80 package> [--work dir]
"""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROUTES = ("z80bench", "z80native")
FIXTURES = ("print42", "print48", "fib", "arrays", "structs", "switch")


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def section_sizes(ashow, out):
    text = run([ashow, out]).stdout
    sizes = []
    for m in re.finditer(r"section size in machine\s+(0x[0-9A-Fa-f]+)", text):
        sizes.append(int(m.group(1), 16))
    while len(sizes) < 4:
        sizes.append(0)
    return sizes[:4]


def main():
    root = Path(__file__).resolve().parents[1]
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ack", type=Path, required=True)
    ap.add_argument("--emu", type=Path,
                    help="8080 bench runner (plat/z80bench/emu); optional")
    ap.add_argument("--python", default=sys.executable,
                    help="interpreter that can import the z80 package")
    ap.add_argument("--runner", type=Path,
                    default=root / "scripts/z80native-run.py")
    ap.add_argument("--work", type=Path, default=root / ".obj/z80native-compare")
    args = ap.parse_args()
    args.ack = args.ack.resolve()
    if args.emu:
        args.emu = args.emu.resolve()
    args.runner = args.runner.resolve()

    staging = args.ack.parent.parent
    ashow = staging / "bin" / "ashow"
    env = dict(os.environ, ACKDIR=str(staging))
    args.work.mkdir(parents=True, exist_ok=True)

    rows = []
    failed = False
    for fixture in FIXTURES:
        src = root / "plat/z80native/tests" / (fixture + ".c")
        outs = {}
        for route in ROUTES:
            d = args.work / fixture / route
            d.mkdir(parents=True, exist_ok=True)
            img = d / "prog.bin"
            p = run([str(args.ack), "-m" + route, "-t", str(src),
                     "-o", str(img)], env=env, cwd=str(d))
            if p.returncode != 0:
                print("FAIL compile %s %s: %s" % (fixture, route, p.stderr))
                failed = True
                break
            sizes = section_sizes(str(ashow), str(d / (fixture + ".out")))
            r = run([args.python, str(args.runner), str(img)])
            if r.returncode != 0:
                print("FAIL run %s %s: %s" % (fixture, route, r.stderr))
                failed = True
                break
            m = re.search(r"^cycles (\d+)$", r.stderr, re.M)
            cycles = int(m.group(1)) if m else -1
            outs[route] = (r.stdout, cycles, sizes, img.stat().st_size)
            if route == "z80bench" and args.emu:
                e = run([str(args.emu), str(img)])
                if e.returncode != 0:
                    print("FAIL 8080 emu %s: %s" % (fixture, e.stderr))
                    failed = True
                elif e.stdout != r.stdout:
                    print("FAIL 8080 emu output differs for %s" % fixture)
                    failed = True
                    print("  8080 : %r" % e.stdout)
                    print("  z80  : %r" % r.stdout)
        if len(outs) != 2:
            continue
        if outs["z80bench"][0] != outs["z80native"][0]:
            print("FAIL output differs for %s" % fixture)
            print("  i80 : %r" % outs["z80bench"][0])
            print("  z80 : %r" % outs["z80native"][0])
            failed = True
        first_line = outs["z80bench"][0].splitlines()[0] if outs["z80bench"][0] else ""
        rows.append((fixture, first_line, outs["z80bench"], outs["z80native"]))

    print()
    print("%-9s %-14s %-8s %8s %8s %8s %8s" %
          ("fixture", "first line", "route", "text", "rom", "data", "cycles"))
    for fixture, first, i80, z80 in rows:
        for name, (out, cycles, sizes, imgsize) in (("z80bench", i80), ("z80native", z80)):
            print("%-9s %-14s %-8s %8d %8d %8d %8d" %
                  (fixture, first[:14], name, sizes[0], sizes[1], sizes[2], cycles))
    if failed:
        print("\nFAILED")
        return 1
    print("\nok: all outputs agree")
    return 0


if __name__ == "__main__":
    sys.exit(main())
