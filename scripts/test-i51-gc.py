#!/usr/bin/env python3
"""Section gc of em_led -O for mach/i51 (I51-PLAN M3.26, data: M3.28).

Links small programs and checks with anm which procedures the image keeps:

  - a library member with several procedures, of which the program calls
    one: the others, and a procedure only they call, are gone;
  - mach/i51/tests/gc.c: unused globals and statics are gone; a procedure
    whose address is taken in code or in initialised data stays, as do
    data and the interrupt handler a vector names;
  - a dead procedure that is the only referrer of a name when the first
    archive defining it is searched: pass 1 must link the same member pass
    0 analysed, not a later archive's stub (a crash of em_led otherwise);
  - mach/i51/tests/gcdata.c: an unused global, bss array and static, data
    and a string literal only an unused procedure names are gone (the
    literal is looked for in the HEX bytes); used data, and arrays that
    code addresses only one past their end or below their start, stay;

  - the DPTR indirect call links independently of the stack call and its
    pop helpers, while both entries still call and return at runtime.

and runs each image on emu8051-stc (it must print @@FINISHED).

    test-i51-gc.py --staging <ack prefix> --emu8051-run <runner> [--plat stc12]
"""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

LIB = r"""
int lib_used(int a) { return a * 3 + 1; }
static int lib_helper(int a) { return a ^ 0x5a; }
int lib_unused(int a) { return lib_helper(a) + 7; }
int lib_unused2(long a) { return (int)(a >> 3); }
"""

MAIN = r"""
#include "test.h"
extern int lib_used(int);
volatile unsigned int ticks;
void isr_timer0(void) { ticks++; }
int main(void)
{
	volatile int k = 4;
	ASSERT(lib_used(k) == 13);
	finished();
	return 0;
}
"""


# The dead procedure names gc_pick while libpick.a is searched; libuse.a's
# member, which main calls, names it again before libstub.a.
PICK_MAIN = r"""
#include "test.h"
extern int gc_pick(void);
extern int gc_use(void);
int gc_dead_picker(void) { return gc_pick(); }
int main(void)
{
	ASSERT(gc_use() == 42);
	finished();
	return 0;
}
"""
PICK_REAL = "int gc_pick(void) { return 42; }\n"
PICK_STUB = "int gc_pick(void) { return 0; }\n"
PICK_USE = "extern int gc_pick(void);\nint gc_use(void) { return gc_pick(); }\n"


def hex_image(path):
    """The bytes of an Intel HEX file, in address order."""
    mem = {}
    for line in Path(path).read_text().splitlines():
        if not line.startswith(":"):
            continue
        b = bytes.fromhex(line[1:])
        if b[3] == 0:
            a = b[1] << 8 | b[2]
            for i, v in enumerate(b[4:4 + b[0]]):
                mem[a + i] = v
    return bytes(mem[a] for a in sorted(mem))


def main():
    root = Path(__file__).resolve().parents[1]
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--staging", type=Path, required=True)
    p.add_argument("--emu8051-run", type=Path, required=True)
    p.add_argument("--plat", default="stc12")
    p.add_argument("--part", default="0")
    args = p.parse_args()
    staging = args.staging.resolve()
    runner = args.emu8051_run.resolve()
    env = dict(os.environ, ACKDIR=str(staging))
    ack, aal, anm = (str(staging / "bin" / t) for t in ("ack", "aal", "anm"))
    lib = root / "tests/plat/lib"
    bad = []

    def run(cmd, cwd):
        r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"failed: {' '.join(cmd)}\n{r.stdout}{r.stderr}")
        return r.stdout

    def names(out, cwd):
        return {l.split()[-1] for l in run([anm, out], cwd).splitlines() if l.split()}

    def check(label, out, ihx, cwd, present, absent, strings=(), nostrings=()):
        syms = names(out, cwd)
        image = hex_image(ihx)
        for s in strings:
            if s.encode() not in image:
                bad.append(f"{label}: literal {s} missing")
        for s in nostrings:
            if s.encode() in image:
                bad.append(f"{label}: literal {s} not removed")
        for s in present:
            if s not in syms:
                bad.append(f"{label}: {s} missing")
        for s in absent:
            if s in syms:
                bad.append(f"{label}: {s} not removed")
        r = subprocess.run([str(runner), "-p", args.part, "-n", "100000000", str(ihx)],
                           input=b"", capture_output=True, timeout=300)
        text = r.stdout.decode(errors="replace")
        if "@@FINISHED" not in text or "@@FAIL" in text:
            bad.append(f"{label}: run: {text.strip()[-80:]}")
        print(f"{label:24} {'ok' if not [b for b in bad if b.startswith(label)] else 'FAIL'}")

    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        m = f"-m{args.plat}"
        run([ack, m, "-O", "-c", "-o", "test.o", str(lib / "test.c")], t)
        (t / "lib.c").write_text(LIB)
        (t / "main.c").write_text(MAIN)
        run([ack, m, "-O", "-c", "-o", "lib.o", "lib.c"], t)
        run([aal, "cr", "libgc.a", "lib.o"], t)
        for kind in (".out", ".ihx"):
            run([ack, m, "-O", "-.c", f"-I{lib}", "-o", "m" + kind, "main.c", "test.o",
                 "libgc.a"] + (["-c.out"] if kind == ".out" else []), t)
        check("library member", "m.out", t / "m.ihx", t, ["_lib_used", "_isr_timer0", "_main"],
              ["_lib_unused", "_lib_unused2", "_lib_helper"])

        out = t / "gc.out"
        src = root / "mach/i51/tests/gc.c"
        run([ack, m, "-O", "-.c", f"-I{lib}", "-c.out", "-o", str(out), str(src), "test.o"], t)
        run([ack, m, "-O", "-.c", f"-I{lib}", "-o", "gc.ihx", str(src), "test.o"], t)
        check("mach/i51/tests/gc.c", "gc.out", t / "gc.ihx", t,
              ["_gc_direct", "_gc_taken", "_gc_tab0", "_gc_tab1", "_gc_table", "_gc_data",
               "_gc_fp"],
              ["_gc_unused_global", "_gc_unused_leaf", "_gc_unused_caller"])

        for f, text in (("real.c", PICK_REAL), ("stub.c", PICK_STUB), ("use.c", PICK_USE),
                        ("pick.c", PICK_MAIN)):
            (t / f).write_text(text)
        for f, a in (("real", "libpick.a"), ("stub", "libstub.a"), ("use", "libuse.a")):
            run([ack, m, "-O", "-c", "-o", f + ".o", f + ".c"], t)
            run([aal, "cr", a, f + ".o"], t)
        for kind in (".out", ".ihx"):
            run([ack, m, "-O", "-.c", f"-I{lib}", "-o", "pick" + kind, "pick.c", "test.o",
                 "libpick.a", "libuse.a", "libstub.a"] + (["-c.out"] if kind == ".out" else []), t)
        check("archive choice", "pick.out", t / "pick.ihx", t, ["_gc_pick", "_gc_use"],
              ["_gc_dead_picker"])

        src = root / "mach/i51/tests/gcdata.c"
        run([ack, m, "-O", "-.c", f"-I{lib}", "-c.out", "-o", "gcdata.out", str(src), "test.o"], t)
        run([ack, m, "-O", "-.c", f"-I{lib}", "-o", "gcdata.ihx", str(src), "test.o"], t)
        check("mach/i51/tests/gcdata.c", "gcdata.out", t / "gcdata.ihx", t,
              ["_gcd_used", "_gcd_buf", "_gcd_arr", "_gcd_base"],
              ["_gcd_unused_global", "_gcd_unused_bss", "_gcd_unused_static", "_gcd_dead_only",
               "_gcd_dead_proc"],
              ["GCD-USED-LITERAL"], ["GCD-DEAD-LITERAL"])

        for entry, setup, present, absent in (
            (".calldptr", "", [".calldptr"], [".cai", ".popdptr", ".pop16"]),
            (".cai", "lcall .pushd\n", [".cai", ".popdptr", ".pop16"], [".calldptr"]),
        ):
            marker = "".join(f"mov a,#{byte}\nlcall .putc\n" for byte in b"@@FINISHED\n")
            probe = (
                ".sect .text\n.define __m_a_i_n\n.extern .putc, .pushd, " + entry + "\n"
                "__m_a_i_n:\nmov dptr,#callback\n" + setup + f"lcall {entry}\n"
                "cjne a,#42,done\n" + marker + "done:\nret\ncallback:\nmov a,#42\nret\n"
            )
            (t / "dispatch.s").write_text(probe)
            run([ack, m, "-O", "-.e", "-c.out", "-o", "dispatch.out", "dispatch.s"], t)
            run([ack, m, "-O", "-.e", "-o", "dispatch.ihx", "dispatch.s"], t)
            check(entry, "dispatch.out", t / "dispatch.ihx", t, present, absent)

    if bad:
        print("\n".join(bad))
        sys.exit(1)
    print("PASS")


if __name__ == "__main__":
    main()
