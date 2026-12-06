#!/usr/bin/env python3
"""Scan m68k4-generated assembly for instructions/modes a plain 68000 lacks.

The m68020 back-end table can emit MC68020-only instructions and addressing
modes.  This tool checks assembly text (the output of ncg) for construct names
that exist only on the MC68020.  It cannot detect the assembler's automatic
expansion of an out-of-range 16-bit branch into a 32-bit branch; check object
code with a 68000 disassembler for that.
"""

import argparse
import re
import sys

# Mnemonics (as printed by the table; ACK assembly uses a dot for the size).
MNEMONIC_PATTERNS = [
    r"\bmuls\.l\b", r"\bmulu\.l\b",
    r"\bdivs\.l\b", r"\bdivu\.l\b",
    r"\bdivsl\.l\b", r"\bdivul\.l\b",
    r"\b(?:bfchg|bfclr|bfexts|bfextu|bfffo|bfins|bfset|bftst)\b",
    r"\bextb(?:\.[bwl])?\b",
    r"\b(?:chk2|cmp2|cas2)\b",
    r"\bcas\.[bwl]\b",
    r"\blink\.l\b",
    r"\b(?:movec|moves|rtd|trapcc)\b",
    r"\bbkpt\b",
    r"\bcmpm\.l\b",
    r"\bmuls?_l\b", r"\bdivs?_l\b",
]

# Full-format / scaled / memory-indirect addressing modes.
ADDRESS_PATTERNS = [
    # (d8,An,Xn*scale) and (bd,Xn*scale), .l*2/.l*4/.l*8
    (r"\.[lw]\s*\*\s*[248]\b", "scaled index register"),
    # memory indirect, written as ([...],...) by the m68020 table
    (r"\[\s*[^]]*(?:a[0-7]|sp|pc)?[^]]*\]", "memory-indirect operand"),
    # full-format extension words are the only source of these spellings
    (r"\(\s*[^,()]+\s*,\s*a[0-7]\s*,\s*[^()]*\*", "full-format indexed operand"),
]

COMPILED_MNEMONICS = [(re.compile(p), p) for p in MNEMONIC_PATTERNS]
COMPILED_ADDRESSES = [(re.compile(p), label) for p, label in ADDRESS_PATTERNS]


def scan(path):
    hits = []
    with open(path, "r", errors="replace") as f:
        for lineno, line in enumerate(f, 1):
            code = line.split("!")[0]
            for rx, label in COMPILED_MNEMONICS:
                if rx.search(code):
                    hits.append((lineno, label, line.rstrip()))
            for rx, label in COMPILED_ADDRESSES:
                if rx.search(code):
                    hits.append((lineno, label, line.rstrip()))
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+", help="assembly files to scan")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    bad = 0
    for path in args.files:
        hits = scan(path)
        for lineno, label, line in hits:
            bad += 1
            print(f"{path}:{lineno}: {label}: {line}")
    if not args.quiet:
        print(f"scanned {len(args.files)} file(s), {bad} 68020-only construct(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
