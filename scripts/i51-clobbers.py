#!/usr/bin/env python3
"""Per-routine register clobber table of the i51 runtime (I51-REGALLOC R1).

For every routine mach/i51/libem exports, the registers and runtime state
it may write, following its code through branches, jumps and calls into
other routines. Conservative: a write on any path counts, and a POP
counts as a write even where a PUSH saved the value first.

    i51-clobbers.py [--check FILE] mach/i51/libem/i51.h mach/i51/libem/*.s

(i51.h first: its equates name the runtime state, .t0 .. .tf, .sp, ...)

Without --check it prints the table; with it, it compares the table with
FILE (mach/i51/libem/CLOBBERS) and fails if they differ, so the table
cannot drift from the runtime.
"""
import re
import sys

LABEL = re.compile(r"^([.A-Za-z_0-9][\w.]*):")
DEFINE = re.compile(r"^\s*\.define\s+(.*)")
EQU = re.compile(r"^\s*([.A-Za-z_][\w.]*)\s*=\s*(\S+)")
END = {"ret", "reti"}
JUMPS = {"ljmp", "sjmp", "ajmp"}
BRANCH = {"jz", "jnz", "jc", "jnc", "jb", "jnb", "jbc", "cjne", "djnz"}
CALLS = {"lcall", "acall"}
# Writes of the first operand.
WRITE1 = {"mov", "movx", "movc", "add", "addc", "subb", "inc", "dec", "anl",
          "orl", "xrl", "clr", "setb", "cpl", "rl", "rr", "rlc", "rrc",
          "swap", "da", "pop", "djnz", "xchd"}

REGS = {"r%d" % i for i in range(8)}
NAMED = {"a": "A", "acc": "A", "0xe0": "A", "b": "B", "breg": "B", "0xf0": "B",
         "dptr": "DPTR", "dpl": "DPTR", "dph": "DPTR", "0x82": "DPTR",
         "0x83": "DPTR", "c": "C"}


def resolve(name, equ):
    seen = 0
    while name in equ and seen < 8:
        name = equ[name]
        seen += 1
    return name


def classify(op, equ):
    """The state an operand names: R0..R7, A, B, DPTR, C, .t0.., or None."""
    op = op.strip().lower()
    if op.startswith("@") or op.startswith("#"):
        return "@idata" if op in ("@r0", "@r1") else None
    base = op.split("+")[0]
    if base in REGS:
        return base.upper()
    if base in NAMED:
        return NAMED[base]
    v = resolve(op, equ)
    try:
        n = int(v, 0)
    except ValueError:
        return None
    if 0 <= n <= 7:
        return "R%d" % n
    if n in (0xe0,):
        return "A"
    if n == 0xf0:
        return "B"
    if n in (0x82, 0x83):
        return "DPTR"
    if 0x08 <= n <= 0x09:
        return ".sp"
    if 0x0a <= n <= 0x0b:
        return ".lb"
    if 0x0c <= n <= 0x0d:
        return ".hp"
    if 0x0e <= n <= 0x15:
        return ".fra"
    if 0x16 <= n <= 0x19:
        return ".trp"
    if 0x20 <= n <= 0x2f:
        return ".t%x" % (n - 0x20)
    if 0x30 <= n <= 0x3f:
        return "LEAF"
    if 0x78 <= n <= 0x7f:  # bits of .tf
        return ".tf"
    if n == 0x81:
        return "SP"
    if n == 0xd0 or 0xd0 <= n <= 0xd7:
        return "PSW"
    if 0xe0 <= n <= 0xe7:
        return "A"
    return None


def classify_bit(op, equ):
    """The state a bit operand (SETB, CLR, CPL, MOV bit,C, JBC) lies in:
    bit n below 0x80 is in byte 0x20 + n / 8 (.t0...tf), above it in
    the SFR at n & 0xf8."""
    v = resolve(op.strip().lower(), equ)
    try:
        n = int(v, 0)
    except ValueError:
        return classify(op, equ)
    if n < 0x80:
        return ".t%x" % (n >> 3)
    return classify(str(n & 0xF8), equ)


def parse(paths):
    equ = {}
    lines = []  # (file, label-or-None, mnemonic, operands)
    exported = []
    for path in paths:
        local = 0
        for raw in open(path):
            if raw.startswith("#"):
                continue
            l = raw.split("!", 1)[0].rstrip()
            m = DEFINE.match(l)
            if m:
                exported += [n.strip() for n in m.group(1).split(",") if n.strip()]
                continue
            m = EQU.match(l)
            if m:
                equ[m.group(1).lower()] = m.group(2).lower()
                continue
            while True:
                m = LABEL.match(l.strip())
                if not m:
                    break
                lines.append((path, m.group(1), None, []))
                l = l.strip()[m.end():]
            l = l.strip()
            if not l or l.startswith("."):
                continue
            parts = l.split(None, 1)
            ops = [o.strip() for o in parts[1].split(",")] if len(parts) > 1 else []
            lines.append((path, None, parts[0].lower(), ops))
    # i51.h is included: its equates
    return equ, lines, exported


def target(lines, i, name):
    """Index of the line a branch at i to name goes to."""
    path = lines[i][0]
    if re.fullmatch(r"\d+[fb]", name):
        num, d = name[:-1], name[-1]
        rng = range(i + 1, len(lines)) if d == "f" else range(i, -1, -1)
        for j in rng:
            if lines[j][0] == path and lines[j][1] == num:
                return j
        return None
    for j, l in enumerate(lines):
        if l[1] == name:
            return j
    return None


def clobbers(lines, start, equ, memo, stack):
    if start in memo:
        return memo[start]
    if start in stack:
        return set()
    stack.add(start)
    out = set()
    work, seen = [start], set()
    while work:
        i = work.pop()
        while i is not None and i < len(lines) and i not in seen:
            seen.add(i)
            _, lab, mn, ops = lines[i]
            if mn is None:
                i += 1
                continue
            if mn in WRITE1 and ops:
                bit = ((mn in ("setb", "clr", "cpl") and ops[0].lower() not in ("a", "c"))
                       or (mn == "mov" and len(ops) == 2 and ops[1].lower() == "c"))
                c = (classify_bit if bit else classify)(ops[0], equ)
                if c:
                    out.add(c)
            if mn == "xch" and len(ops) == 2:
                for o in ops:
                    c = classify(o, equ)
                    if c:
                        out.add(c)
            if mn in ("mul", "div"):
                out |= {"A", "B"}
            if mn in ("add", "addc", "subb", "rlc", "rrc", "cjne", "da"):
                out.add("C")
            if mn in ("push", "pop", "lcall", "acall", "ret", "reti"):
                out.add("SP")
            if mn in ("jbc",) and ops:
                c = classify_bit(ops[0], equ)
                if c:
                    out.add(c)
            if mn in CALLS:
                j = target(lines, i, ops[0])
                if j is None:
                    out.add("?" + ops[0])
                else:
                    out |= clobbers(lines, j, equ, memo, stack)
                i += 1
                continue
            if mn in BRANCH:
                j = target(lines, i, ops[-1])
                if j is not None:
                    work.append(j)
                i += 1
                continue
            if mn in JUMPS:
                if ops[0].lower() in ("@a+dptr",):
                    out.add("?jmp@a+dptr")
                    break
                j = target(lines, i, ops[0])
                if j is None:
                    out.add("?" + ops[0])
                    break
                i = j
                continue
            if mn == "jmp":
                out.add("?jmp@a+dptr")
                break
            if mn in END:
                break
            i += 1
    stack.discard(start)
    memo[start] = out
    return out


ORDER = ["A", "B", "C", "DPTR"] + ["R%d" % i for i in range(8)] + \
        [".t%x" % i for i in range(16)] + [".fra", ".sp", ".lb", ".hp", ".trp",
                                           "LEAF", "@idata", "PSW", "SP"]


def table(paths):
    equ, lines, exported = parse(paths)
    memo = {}
    rows = []
    for name in sorted(set(exported)):
        j = target(lines, 0, name)
        if j is None:
            continue
        c = clobbers(lines, j, equ, memo, set())
        known = [k for k in ORDER if k in c]
        other = sorted(k for k in c if k not in ORDER)
        rows.append("%-12s %s" % (name, " ".join(known + other)))
    return "\n".join(rows) + "\n"


HEADER = """\
# Registers and runtime state each mach/i51/libem routine may change
# (I51-REGALLOC R1). Generated by scripts/i51-clobbers.py from the
# sources; do not edit. Conservative: a write on any path counts, calls
# and jumps into other routines are followed, a POP counts as a write.
# A, B, C (carry), DPTR, R0..R7; .t0...tf the scratch block (bit 0x78+
# counts as .tf); .fra the return area; .sp .lb .hp .trp runtime state;
# LEAF the idata block 0x30..0x3f; @idata a write through @R0/@R1;
# SP the hardware stack pointer (calls, push, pop); ?x an unresolved
# target (an indirect jump: assume everything).
#
"""


def main():
    args = sys.argv[1:]
    check = None
    if args[:1] == ["--check"]:
        check, args = args[1], args[2:]
    paths = [p for p in args if p.endswith(".s")]
    hdr = [p for p in args if p.endswith(".h")]
    text = HEADER + table(hdr + paths)
    if check:
        old = open(check).read()
        if old != text:
            sys.stderr.write("%s is stale: regenerate with scripts/i51-clobbers.py\n" % check)
            return 1
        return 0
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
