#!/usr/bin/env python3
"""Check the i51 debug artifacts (I51-PLAN M5.2) against the image they describe.

    test-i51-debuginfo.py --staging <ack prefix> --emu8051-run <runner> [--plat stc12]

1. -Gline adds no code: the image built with -Gline -NL is the one built
   with -NL.
2. scripts/i51-debuginfo.py writes a listing ({asm, lineMap, format, v})
   and a map whose code symbols agree with the image's symbol table.
3. The line addresses are real: blink.c built to toggle twice and exit
   reaches every source line it has code for, so every line address in the
   map must be executed -- checked with emu8051-run's cycle profile.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def run(cmd, **kw):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)
    if r.returncode != 0:
        sys.stderr.write(r.stdout + r.stderr)
        raise SystemExit(f"failed: {' '.join(map(str, cmd))}")
    return r.stdout


def main():
    root = Path(__file__).resolve().parents[1]
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--staging", type=Path, required=True)
    p.add_argument("--emu8051-run", type=Path, required=True)
    p.add_argument("--plat", default="stc12")
    p.add_argument("--part", default="0")
    args = p.parse_args()
    staging = args.staging.resolve()
    env = dict(os.environ, ACKDIR=str(staging))
    ack = staging / "bin/ack"
    orig = root / "mach/i51/examples/blink.c"
    # -NL stores the source file name in data (xdata): compile a copy under
    # a short relative name, or a 256-byte part runs out of room at reset.
    # (Compiling in the source tree would also leave blink.o there.)
    rel = "blink.c"
    failures = []

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        src = tmp / rel
        src.write_text(orig.read_text())
        flags = [f"-m{args.plat}", "-O", "-DBLINKS=2", "-DDELAY=10"]
        run([ack, *flags, "-Gline", "-NL", "-o", tmp / "g.ihx", rel], cwd=tmp, env=env)
        run([ack, *flags, "-NL", "-o", tmp / "nl.ihx", rel], cwd=tmp, env=env)
        if (tmp / "g.ihx").read_bytes() != (tmp / "nl.ihx").read_bytes():
            failures.append("-Gline changed the image")

        run([ack, *flags, "-Gline", "-NL", "-c.out", "-o", tmp / "g.out", rel], cwd=tmp, env=env)
        print(run([sys.executable, "-I", root / "scripts/i51-debuginfo.py", "--staging", staging,
                   "--image", tmp / "g.out", "--source", src,
                   "--listing", tmp / "listing.json", "--map", tmp / "map.json"]).strip())
        listing = json.loads((tmp / "listing.json").read_text())
        dmap = json.loads((tmp / "map.json").read_text())
        if listing.get("format") != "ack" or listing.get("v") != 1 or not listing["lineMap"]:
            failures.append(f"listing shape: {sorted(listing)}")
        nsrc = len(src.read_text().splitlines())
        if any(not 1 <= e["line"] <= nsrc for e in dmap["lines"]):
            failures.append("a line number outside the source")

        anm = {}
        for line in run([staging / "bin/anm", tmp / "g.out"]).splitlines():
            f = line.split()
            if len(f) >= 4:
                anm.setdefault(f[3], int(f[0], 16))
        for name, addr in dmap["code"].items():
            if anm.get(name) != addr:
                failures.append(f"{name}: map 0x{addr:04x}, image 0x{anm.get(name, -1):04x}")
        if "_main" not in dmap["code"] or "_delay" not in dmap["code"]:
            failures.append("_main or _delay missing from the map")

        # Every line address must be executed.
        run([staging / "bin/aslod", "-r", "-x", tmp / "g.out", tmp / "run.ihx"])
        prof = tmp / "prof.txt"
        r = subprocess.run([str(args.emu8051_run), "-p", args.part, "-P", str(prof),
                            str(tmp / "run.ihx")], stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=600)
        if r.returncode != 0 or not r.stdout or r.stdout[-1] != 0:
            failures.append(f"the program did not finish cleanly (exit {r.returncode}, "
                            f"output {r.stdout[-8:].hex()}, {r.stderr.decode(errors='replace').strip()[:80]})")
        else:
            executed = {int(l.split()[0], 16) for l in prof.read_text().splitlines()}
            missed = [e for e in dmap["lines"] if e["addr"] not in executed]
            for e in missed:
                failures.append(f"line {e['line']} at 0x{e['addr']:04x} never executed")
            print(f"{len(dmap['lines'])} line addresses, all executed" if not missed else "")

    for f in failures:
        print("FAIL:", f)
    if failures:
        return 1
    print("PASS: -Gline adds no code; listing and map agree with the image")
    return 0


if __name__ == "__main__":
    sys.exit(main())
