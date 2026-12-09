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
4. Data symbols carry their address space: in a scheduler of the shape
   stc-compiler generates (I51-PLAN M5.2), the file statics mach/i51/be
   keeps in idata are "iram" at their idata address, an exported variable
   "xram" -- and the program runs.
5. Locals: a procedure the linker gives static frames has its blocks in
   the map (xram in bss, iram below 0x80) and a recursive one its frame,
   and the program, which checks the values it keeps there, runs.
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


# A cooperative scheduler as stc-compiler emits it (spec-004): the tick
# counter and each task's state are file statics. Exits with 0 after the
# task has run to its end.
SCHED = """static unsigned int bw_ms;
static unsigned int bw_task0_state;
static unsigned int bw_task0_until;
unsigned int bw_runs;
static void bw_task0(void)
{
    switch (bw_task0_state) {
    case 0:
    bw_task0_until = bw_ms + 5;
    bw_task0_state = 1;
    case 1:
    if ((int)(bw_ms - bw_task0_until) < 0) return;
    bw_runs++;
    bw_task0_state = 2;
    return;
    }
    bw_task0_state = 0xFFFF;   /* ran to the end */
}
int main(void)
{
    while (bw_task0_state != 0xFFFF) {
        bw_ms++;
        bw_task0();
    }
    return bw_runs == 1 && bw_ms == 7 ? 0 : 1;
}
"""


# Static frames (mach/i51/README, section 4): sum() keeps an array and
# its index in static blocks, fact() recurses and keeps its frame (its
# array's address is taken: with k[0] alone be keeps k in a register and
# fact is a light procedure without a frame, I51-PLAN M3.24).
LOCALS = """int sum(int n)
{
    int v[6], i, s = 0;
    for (i = 0; i < 6; i++)
        v[i] = n * i;
    for (i = 0; i < 6; i++)
        s += v[i];
    return s;
}
int fact(int n)
{
    int k[2];
    int* q = k;
    q[0] = n;
    return n < 2 ? 1 : q[0] * fact(n - 1);
}
int main(void)
{
    return sum(3) == 45 && fact(5) == 120 ? 0 : 1;
}
"""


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

        # 4: address spaces
        sched = tmp / "sched.c"
        sched.write_text(SCHED)
        run([ack, f"-m{args.plat}", "-O", "-Gline", "-NL", "-c.out", "-o", tmp / "s.out",
             "sched.c"], cwd=tmp, env=env)
        run([sys.executable, "-I", root / "scripts/i51-debuginfo.py", "--staging", staging,
             "--image", tmp / "s.out", "--source", sched, "--map", tmp / "smap.json"])
        data = json.loads((tmp / "smap.json").read_text())["data"]
        for name in ("_bw_ms", "_bw_task0_state", "_bw_task0_until"):
            d = data.get(name)
            if not d or d["space"] != "iram" or not 0x50 <= d["addr"] < 0x80:
                failures.append(f"{name}: expected in iram at 0x50..0x7f, map says {d}")
        if data.get("_bw_runs", {}).get("space") != "xram":
            failures.append(f"_bw_runs: expected in xram, map says {data.get('_bw_runs')}")
        run([staging / "bin/aslod", "-r", "-x", tmp / "s.out", tmp / "s.ihx"])
        r = subprocess.run([str(args.emu8051_run), "-p", args.part, str(tmp / "s.ihx")],
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=600)
        if r.returncode != 0 or not r.stdout or r.stdout[-1] != 0:
            failures.append(f"the scheduler did not finish cleanly (exit {r.returncode}, "
                            f"output {r.stdout[-8:].hex()})")
        else:
            print("scheduler state in iram:", {n: hex(data[n]["addr"]) for n in sorted(data)
                                               if data[n]["space"] == "iram"})

        # 5: locals
        (tmp / "loc.c").write_text(LOCALS)
        run([ack, f"-m{args.plat}", "-O", "-Gline", "-NL", "-c.out", "-o", tmp / "l.out",
             "loc.c"], cwd=tmp, env=env)
        run([sys.executable, "-I", root / "scripts/i51-debuginfo.py", "--staging", staging,
             "--image", tmp / "l.out", "--source", tmp / "loc.c", "--map", tmp / "lmap.json"])
        loc = json.loads((tmp / "lmap.json").read_text())["locals"]
        s = loc.get("_sum", {})
        if not (s.get("xram", {}).get("size") == 12 and s.get("iram")
                and 0x50 <= s["iram"]["addr"] < 0x80):
            failures.append(f"_sum: expected static blocks in xram and iram, map says {s}")
        if loc.get("_fact") != {"registerPool": True}:
            failures.append(f"_fact: expected the idata pool, map says {loc.get('_fact')}")

        # The same recursive source compiled without register allocation uses an EM frame.
        frame_env = dict(env, I51_RA="0")
        run([ack, f"-m{args.plat}", "-O", "-Gline", "-NL", "-c.out", "-o", tmp / "frame.out",
             "loc.c"], cwd=tmp, env=frame_env)
        run([sys.executable, "-I", root / "scripts/i51-debuginfo.py", "--staging", staging,
             "--image", tmp / "frame.out", "--source", tmp / "loc.c", "--map", tmp / "frame.json"])
        frame_loc = json.loads((tmp / "frame.json").read_text())["locals"].get("_fact")
        if frame_loc != {"frame": True}:
            failures.append(f"_fact without register allocation: expected an EM frame, map says {frame_loc}")
        run([staging / "bin/aslod", "-r", "-x", tmp / "l.out", tmp / "l.ihx"])
        r = subprocess.run([str(args.emu8051_run), "-p", args.part, str(tmp / "l.ihx")],
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=600)
        if r.returncode != 0 or not r.stdout or r.stdout[-1] != 0:
            failures.append(f"the locals program did not finish cleanly (exit {r.returncode}, "
                            f"output {r.stdout[-8:].hex()})")
        else:
            print("locals:", {p: loc[p] for p in sorted(loc)})

    for f in failures:
        print("FAIL:", f)
    if failures:
        return 1
    print("PASS: -Gline adds no code; listing and map agree with the image")
    return 0


if __name__ == "__main__":
    sys.exit(main())
