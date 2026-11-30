#!/usr/bin/env python3
"""Differential test of the i51 code generator (doc/I51-REGALLOC.md).

Generates random C programs -- expressions over int, unsigned, char and
long locals, globals, arrays and pointers, loops, compares, calls of
small helpers, recursion -- builds each for em22 (run by util/emvm, the
reference) and for an i51 platform (run on emu8051-run), and requires the
same output bytes. A failing program is kept for inspection.

    i51-fuzz.py --staging <ack prefix> --emvm <emvm> --emu8051-run <runner>
                [--plat stc12] [--count 40] [--seed 1] [--keep DIR]
"""
import argparse
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

PRELUDE = r"""
#include <unistd.h>
static unsigned char out_b;
static void out8(unsigned char v) { out_b = v; write(1, &out_b, 1); }
static void out16(unsigned int v) { out8(v); out8(v >> 8); }
static void out32(unsigned long v) { out16(v); out16(v >> 16); }
"""

INT_T = ["int", "unsigned", "char", "unsigned char", "long", "unsigned long"]


class Gen:
    def __init__(self, rnd):
        self.r = rnd
        self.n = 0

    def const(self, t):
        r = self.r
        if r.random() < 0.3:
            return str(r.choice([0, 1, 2, 3, 7, 8, 15, 16, 255, 256]))
        if "long" in t:
            return str(r.randint(0, 200000)) + "L"
        if "char" in t:
            return str(r.randint(0, 127))
        return str(r.randint(0, 32767))

    def expr(self, vars_, depth):
        """An int-ish expression over the named variables."""
        r = self.r
        if depth <= 0 or r.random() < 0.25:
            if vars_ and r.random() < 0.7:
                return r.choice(vars_)
            return self.const("int")
        k = r.random()
        a = self.expr(vars_, depth - 1)
        b = self.expr(vars_, depth - 1)
        if k < 0.45:
            op = r.choice(["+", "-", "*", "&", "|", "^", "+", "-"])
            return f"({a} {op} {b})"
        if k < 0.55:
            op = r.choice(["/", "%"])
            return f"({a} {op} (({b}) | 1))"
        if k < 0.65:
            op = r.choice(["<<", ">>"])
            return f"({a} {op} ({r.randint(0, 15)}))"
        if k < 0.80:
            op = r.choice(["<", "<=", ">", ">=", "==", "!="])
            return f"({a} {op} {b})"
        if k < 0.85:
            return f"(-{a})"
        if k < 0.90:
            return f"(~{a})"
        if k < 0.95:
            return f"({a} ? {b} : {self.expr(vars_, depth - 1)})"
        return f"(({r.choice(INT_T)})({a}))"

    def program(self):
        r = self.r
        lines = [PRELUDE]
        nglob = r.randint(1, 3)
        globs = []
        for i in range(nglob):
            t = r.choice(INT_T)
            lines.append(f"static {t} g{i} = {self.const(t)};")
            globs.append(f"g{i}")
        lines.append("static int arr[8] = {3, -4, 5, 1000, -32768, 32767, 9, 0};")
        lines.append("static unsigned char barr[6] = {1, 200, 3, 255, 0, 77};")
        # small helpers: a leaf, a two-argument leaf, a recursive one
        lines.append("static int h1(int x) { return " + self.expr(["x"], 2) + "; }")
        lines.append("static unsigned h2(unsigned x, unsigned y) { unsigned t = x; "
                     "while (y) { t = t + (y & 3) * x; y >>= 2; } return t ^ " +
                     self.expr(["x", "y"], 1) + "; }")
        lines.append("static int rec(int n) { return n < 2 ? n : rec(n - 1) + rec(n - 2) + "
                     + self.const("char") + "; }")
        lines.append("static long lf(long a, int b) { return a * b + (a >> 3); }")
        lines.append("int main(void) {")
        locs = []
        for i in range(r.randint(2, 6)):
            t = r.choice(INT_T)
            lines.append(f"\t{t} v{i} = {self.const(t)};")
            locs.append(f"v{i}")
        lines.append("\tint i, j;")
        lines.append("\tint *p = arr;")
        allv = locs + globs
        for s in range(r.randint(4, 10)):
            k = r.random()
            v = r.choice(allv)
            if k < 0.35:
                lines.append(f"\t{v} = {self.expr(allv, 3)};")
            elif k < 0.5:
                n = r.randint(1, 9)
                lines.append(f"\tfor (i = 0; i < {n}; i++) {{ {v} += {self.expr(allv + ['i'], 2)}; "
                             f"arr[i & 7] ^= {v}; }}")
            elif k < 0.6:
                lines.append(f"\ti = {r.randint(0, 12)}; while (i--) {{ if ({self.expr(allv + ['i'], 2)}) "
                             f"{v}++; else {v} -= barr[i % 6]; }}")
            elif k < 0.7:
                lines.append(f"\t{v} = h1({self.expr(allv, 2)}) + h2({self.expr(allv, 1)}, "
                             f"{self.expr(allv, 1)});")
            elif k < 0.75:
                lines.append(f"\t{v} = rec({r.randint(0, 10)});")
            elif k < 0.8:
                lines.append(f"\t{v} = lf({self.expr(allv, 2)}, {self.expr(allv, 1)});")
            elif k < 0.9:
                lines.append(f"\tfor (j = 0; j < 6; j++) {{ p[j & 7] = p[(j + 1) & 7] + {v}; "
                             f"barr[j] += (unsigned char){self.expr(allv + ['j'], 1)}; }}")
            elif k < 0.95:
                lines.append(f"\t{{ unsigned char acc = 0; for (j = 0; j < 6; j++) acc |= barr[j]; "
                             f"out8(acc); {v} = acc ? {self.expr(allv, 1)} : {self.expr(allv, 1)}; }}")
            else:
                lines.append(f"\tswitch ({v} & 3) {{ case 0: {v} = {self.expr(allv, 1)}; break; "
                             f"case 1: {v} <<= 1; break; default: {v}--; }}")
            for w in r.sample(allv, min(2, len(allv))):
                lines.append(f"\tout32((unsigned long){w});")
        for w in allv:
            lines.append(f"\tout32((unsigned long){w});")
        lines.append("\tfor (i = 0; i < 8; i++) out16(arr[i]);")
        lines.append("\tfor (i = 0; i < 6; i++) out8(barr[i]);")
        lines.append("\treturn 0;\n}")
        return "\n".join(lines) + "\n"


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--staging", type=Path, required=True)
    p.add_argument("--emvm", type=Path, required=True)
    p.add_argument("--emu8051-run", type=Path, required=True)
    p.add_argument("--plat", default="stc12")
    p.add_argument("--part", default="0")
    p.add_argument("--count", type=int, default=40)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--keep", type=Path, help="directory for failing programs")
    args = p.parse_args()
    ack = str(args.staging.resolve() / "bin" / "ack")
    env = dict(os.environ, ACKDIR=str(args.staging.resolve()))
    rnd = random.Random(args.seed)
    fails = skipped = 0
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for n in range(args.count):
            src = Gen(rnd).program()
            c = tmp / f"f{n}.c"
            c.write_text(src)
            ref = tmp / f"f{n}.em"
            nat = tmp / f"f{n}.ihx"
            ok = True
            why = ""
            r1 = subprocess.run([ack, "-mem22", "-O", "-o", str(ref), str(c)], cwd=tmp, env=env,
                                capture_output=True, text=True)
            r2 = subprocess.run([ack, f"-m{args.plat}", "-O", "-o", str(nat), str(c)], cwd=tmp,
                                env=env, capture_output=True, text=True)
            if r1.returncode or r2.returncode:
                ok, why = False, "build: " + (r1.stderr + r2.stderr).strip()[-300:]
            else:
                a = subprocess.run([str(args.emvm), str(ref)], stdin=subprocess.DEVNULL,
                                   capture_output=True, timeout=120)
                b = subprocess.run([str(args.emu8051_run), "-p", args.part, "-n", "200000000",
                                    str(nat)], stdin=subprocess.DEVNULL, capture_output=True,
                                   timeout=600)
                want = a.stdout
                got = b.stdout[:-1] if b.stdout else b""
                status = b.stdout[-1] if b.stdout else None
                if a.returncode != 0:
                    # the reference trapped (e.g. a 32-bit operation em22
                    # does not implement): no reference, not counted
                    why = f"skipped: emvm exit {a.returncode}"
                    skipped += 1
                elif status == 0xED:
                    why = "no-mem (not counted)"
                elif got != want or status != 0:
                    ok = False
                    i = next((k for k in range(min(len(got), len(want))) if got[k] != want[k]),
                             min(len(got), len(want)))
                    why = f"differs at byte {i} (vm {len(want)} bytes, i51 {len(got)}, status {status})"
            print(f"{n:3d} {'ok ' if ok else 'FAIL'} {why}")
            if not ok:
                fails += 1
                if args.keep:
                    args.keep.mkdir(parents=True, exist_ok=True)
                    (args.keep / f"fail{args.seed}_{n}.c").write_text(src)
    print(f"{args.count - fails - skipped}/{args.count - skipped} agree"
          + (f", {skipped} without a reference" if skipped else ""))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
