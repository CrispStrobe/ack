#!/usr/bin/env python3
"""Regression test: ncgg must not clobber the base of a pending lvalue token.

A lvalue token such as the ARM table's ``regrel`` (``lof`` with a ``GENREG``
base) carries a register that holds an address; the token is only *consumed*
by a later instruction.  While it is pending on ncgg's fake stack, that
register must not be handed out to a value: the table's own scratch register
(R11 in mach/arm/ncg/table) used to be written by stacking rules and
coercions without going through ncgg's allocator, so the base was destroyed
before the store/load used it.  On ARM this made Modula-2 open-array
descriptors store through a garbage address (mach/arm/tests/m2openarray.mod,
hello.mod); i386/m68k only survived because their allocator happened not to
pick the base register.

The cases below are the smallest EM sequences that show it: ``lof`` yields an
lvalue, a second operand is materialised, and the lvalue is dereferenced
afterwards.  The check is on the generated assembly: once a register has been
loaded with an address for an lvalue (``LDR Rn,[R13,#k]`` etc.), it must not
be overwritten before it is used as the base of a memory access.

Usage:
    python3 tests/ncgg/lvalue-liveness.py --staging .obj/nat/staging
    python3 tests/ncgg/lvalue-liveness.py --ncg path/to/ncg

Exit status 0 when every case is clean, 1 otherwise.
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# name, body (a procedure named "probe" taking one pointer parameter at LB+8)
CASES = [
    (
        "field-arith",
        # the shape of lang/m2/libm2/confarray.c: (p->a + 1) * p->b
        """ lol 0
 lof 8
 loc 1
 adu 4
 lol 0
 lof 12
 mlu 4
 stl 0
""",
    ),
    (
        "store-field",
        # lol p; lof 8; sti 4   -- a store through a field of a pointer
        """ lol 0
 lof 8
 loc 1234
 sti 4
""",
    ),
    (
        "field-arith-const2",
        # pushing a constant while a field base is pending
        """ lol 0
 lof 4
 loc 99
 adu 4
 stl 0
""",
    ),
    (
        "two-field-sum",
        # two lvalues pending at once
        """ lol 0
 lof 4
 lol 0
 lof 8
 adu 4
 stl 0
""",
    ),
]

HEADER = """ mes 2,4,4
 exp $probe
 pro $probe,0
"""

FOOTER = """ ret 0
 end 0
"""

ADDRESS_DEF = re.compile(r"^LDR\s+(R\d+)\s*,\s*\[(R1[23])[,\]]")
# A memory access: "LDR Rd,[Rn...", "STR Rs,[Rn...", "LDM.. Rn,{...}"
MEMORY_ACCESS = re.compile(r"\[(R\d+)[,\]]")
# any instruction that writes its first register operand
WRITES_FIRST = re.compile(
    r"^(?:MOV|MOVS|MVN|ADD|ADDS|ADC|SUB|SUBS|SBC|RSB|RSBS|RSC|AND|EOR|ORR|"
    r"BIC|MUL|MULS|MLA|CMP|CMN|TST|TEQ|LDR|LDRB|LDR_B|LDRH|LDRSH|LDRSB|ADR)\s+"
    r"(R\d+)"
)

REGISTER_NAME = re.compile(r"\b(R\d+|SP|LB|LR|PC)\b")
TABLE_RULE_KEYWORDS = {"from", "to", "with", "uses", "pat", "kills", "cost",
                       "gen", "leaving", "stackingrule", "coercion", "move"}


def run(cmd, stdin=None):
    return subprocess.run(cmd, input=stdin, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE)


def assemble(ncg, encoder, em, workdir, name):
    source = workdir / (name + ".e")
    source.write_text(em)
    encoded = workdir / (name + ".m")
    enc = run([str(encoder), str(source), str(encoded)])
    if enc.returncode != 0:
        raise SystemExit("%s: em_encode failed: %s" % (name, enc.stderr.decode(errors="replace")))
    result = run([str(ncg)], stdin=encoded.read_bytes())
    if result.returncode != 0:
        raise SystemExit("%s: ncg failed: %s" % (name, result.stderr.decode(errors="replace")))
    return result.stdout.decode()


def check(name, asm):
    """Report a base register that was overwritten between definition and use."""
    problems = []
    live = {}      # register -> line number holding an lvalue base
    clobbered = {} # register -> line number where its base was overwritten
    lines = asm.splitlines()
    for lineno, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith(".") or line.endswith(":"):
            continue
        # a memory access uses a base register
        access = MEMORY_ACCESS.search(line)
        if access:
            base = access.group(1)
            if base in clobbered:
                problems.append(
                    "line %d: %s uses %s as a base, but the address in %s was "
                    "overwritten on line %d" % (lineno, line, base, base, clobbered[base]))
        # a load of an address (lol/lal coercion) makes its destination live
        addr_def = ADDRESS_DEF.match(line)
        if addr_def:
            dest = addr_def.group(1)
            live[dest] = lineno
            clobbered.pop(dest, None)
            continue
        write = WRITES_FIRST.match(line)
        if write:
            dest = write.group(1)
            if dest in live and dest not in {"R12", "R13"}:
                clobbered[dest] = lineno
    return problems


def check_table(table):
    """Static assertion on the code table itself.

    A register that ncgg's allocator may hand out for a value (a member of a
    property named in a ``uses`` clause) must never be written literally in a
    move, a stacking rule or a coercion: those rules run outside any pattern
    and outside any ``kills``/``uses`` declaration, so the allocator cannot
    know the value was destroyed.  That is how the ARM table's R11 scratch
    register clobbered a pending lvalue base.
    """
    if not table.is_file():
        return None
    lines = table.read_text().splitlines()
    try:
        first = lines.index("REGISTERS")
        last = lines.index("TOKENS")
    except ValueError:
        return None
    members = {}
    for line in lines[first + 1:last]:
        if ":" not in line:
            continue
        names, props = line.split(":", 1)
        props = [p.strip() for p in props.replace(".", " ").split(",") if p.strip()]
        for name in names.split(","):
            name = name.strip()
            match = re.match(r"([A-Za-z0-9]+)(?:\\(\"([A-Za-z0-9]+)\"\\))?", name)
            if not match:
                continue
            nm = match.group(2) or match.group(1)
            for prop in props:
                prop = prop.split()[0]
                members.setdefault(prop, set()).add(nm)

    used = set()
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("/*") or not (stripped.startswith("uses ")
                                              or stripped.startswith("uses\t")):
            continue
        for ident in re.findall(r"[A-Z][A-Z0-9_]+", stripped[4:]):
            used.add(ident)
    allocatable = set()
    for prop in used:
        allocatable |= members.get(prop, set())

    try:
        start = lines.index("MOVES")
        end = lines.index("PATTERNS")
    except ValueError:
        return None
    problems = []
    for lineno, line in enumerate(lines[start:end], start + 1):
        code = line.split("yields")[0]
        stripped = code.strip()
        if not stripped or stripped.startswith("/*") or stripped.startswith("*"):
            continue
        for reg in REGISTER_NAME.findall(code):
            if reg in allocatable:
                problems.append("%s:%d: %s may be allocated, but the rule writes "
                                "it literally: %s"
                                % (table.name, lineno, reg, stripped))
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--staging", default=str(ROOT / ".obj/nat/staging"),
                    help="compiler staging tree (needs lib/ack/em_encode and lib/ack/linuxarm/ncg)")
    ap.add_argument("--ncg", default=None, help="ncg binary to test (default: <staging>/lib/ack/linuxarm/ncg)")
    ap.add_argument("--table", default=str(ROOT / "mach/arm/ncg/table"),
                    help="code table for the static check (default: the ARM table)")
    ap.add_argument("--no-table-check", action="store_true")
    ap.add_argument("--dump", action="store_true", help="print the generated assembly for every case")
    args = ap.parse_args()

    staging = Path(args.staging)
    ncg = Path(args.ncg) if args.ncg else staging / "lib/ack/linuxarm/ncg"
    if not ncg.is_file():
        raise SystemExit("no ncg at %s (build plat/linuxarm/+ncg)" % ncg)

    failures = 0
    encoder = staging / "lib/ack/em_encode"
    if not args.no_table_check:
        table = Path(args.table)
        table_problems = check_table(table)
        if table_problems is None:
            print("skip table check (no %s)" % table)
        elif table_problems:
            failures += 1
            print("FAIL table (%s)" % table)
            for p in table_problems:
                print("     " + p)
        else:
            print("ok   table (%s)" % table)
    with tempfile.TemporaryDirectory(prefix="ncgg-lvalue-") as tmp:
        workdir = Path(tmp)
        for name, body in CASES:
            asm = assemble(ncg, encoder, HEADER + body + FOOTER, workdir, name)
            if args.dump:
                print("=== %s\n%s" % (name, asm))
            problems = check(name, asm)
            if problems:
                failures += 1
                print("FAIL %s" % name)
                for p in problems:
                    print("     " + p)
                print("     generated:\n" + "\n".join("       " + l for l in asm.splitlines()))
            else:
                print("ok   %s" % name)
    if failures:
        print("\n%d case(s) failed: a live lvalue base register was clobbered" % failures)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())