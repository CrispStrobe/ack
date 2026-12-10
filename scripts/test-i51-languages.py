#!/usr/bin/env python3
"""I51-PLAN M4: the language matrix on the STC parts (level 3, emulator).

For every (target, language) cell this compiles and runs, on emu8051-stc:

  empty    the smallest program of the language; its image size and the end
           of its static data are the runtime floor recorded per language;
  integer  a self-checking integer fixture (exit status only, no console
           library), with a negative control that must take the language's
           own error path;
  console  an integer loop printed through the language's console library
           (the z80bench parity "sums" programs; Occam's hello).

Each result is one of pass, no-mem (the linker refuses the image because code
exceeds flash or data exceeds the RAM below the stack, or reset stops it with
0xED) or fail. EXPECTED records the outcome of every cell, so a known failure
stays visible as a reported failure instead of being dropped, and any change
- a regression or an improvement - fails this check until the table (and
doc/I51-LANGUAGES.md) is updated. Level 5 (physical board) is not claimed.

    test-i51-languages.py --staging <ack prefix> --emu8051-run <runner>
                          [--output dir] [--targets stc12,stc15]
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
TARGETS = {"stc12": 0, "stc15": 1, "stc89": 2, "stc15w": 3}
LANGUAGES = ("c", "pascal", "modula2", "basic", "occam")
SUFFIX = {"c": "c", "pascal": "p", "modula2": "mod", "basic": "bas", "occam": "ocm"}
EMPTY = {
    "c": "int main(void) { return 0; }\n",
    "pascal": "program empty;\nbegin\nend.\n",
    "modula2": "MODULE empty;\nEND empty.\n",
    "basic": "10 END\n",
    "occam": "skip\n",
}
SB = ROOT / "tests/smallboard-runtime"
# language: (source, positive text, negative text, negative-control output)
INTEGER = {
    "c": (SB / "c-arithmetic.c", "== 91", "== 90", b"\x01"),
    "pascal": (SB / "pascal-arithmetic.p", "= 91", "= 90", b": error number 68\n\x45"),
    "modula2": (SB / "modula2-arithmetic.mod", "#91", "#90", b": error number 123\n\x7c"),
    "basic": (SB / "basic-arithmetic.bas", "<>385", "<>384", b"LINE 0:ERROR 3\n\xff"),
    "occam": (ROOT / "tests/occam-i51/integers.ocm", "sum=262150", "sum=262151", bytes([91])),
}
SUMS_C = """#include <stdio.h>
/* The parity sums program in C: integer loop, call, printf. */
static int sq(int x) { return x * x; }
int main(void)
{
\tint i, s = 0;
\tfor (i = 1; i <= 10; i++)
\t\ts += sq(i);
\tprintf("C%d\\n", s);
\treturn 0;
}
"""
PARITY = ROOT / "plat/z80bench/tests/parity"
CONSOLE = {
    "c": (None, b"C385\n\0"),
    "pascal": (PARITY / "sums.p", b"P   385\n\0"),
    "modula2": (PARITY / "sums.mod", b"M385\n\0"),
    "basic": (PARITY / "sums.bas", b"B 385 \n\0"),
    "occam": (ROOT / "tests/occam/hello.ocm", b"ACK\r\n\0"),
}

# Largest accepted image of the empty program (bytes, every target): the
# Pascal, BASIC, Modula-2 and Occam runtime floors after the i51 splits
# (doc/I51-LANGUAGES.md, "Runtime floors" and "Occam runtime"). A change
# that links file closing, Unix signals, channel I/O, the Occam scheduler,
# the Modula-2 bss fill, argument saving, Storage or CallAtEnd's table or
# C startup code back into an empty program fails here.
FLOOR_LIMIT = {"pascal": 1950, "modula2": 1650, "basic": 2200, "occam": 1100}

# BASIC OPEN on the 8 KB parts, which have no user channels
# (ACKCONF_BASIC_CHANNELS 0): the program links (no fopen, no printf) and
# OPEN is error 27.
OPEN_BAS = '10 OPEN "O", #1, "X"\n20 PRINT #1, 42\n30 CLOSE #1\n40 END\n'
OPEN_TARGETS = ("stc89", "stc15w")

# Measured outcome of every cell: (target, language, fixture) -> result.
# Not listed means pass.
EXPECTED = {
    # Every cell passes since the i51 library variants (doc/I51-LANGUAGES.md,
    # "Console libraries on i51"); record a known failure here if one returns.
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def image_bytes(path):
    """Bytes of a contiguous Intel HEX image (what the part's flash holds)."""
    total = 0
    for line in path.read_text().splitlines():
        record = bytes.fromhex(line[1:])
        if record[3] == 0:
            total = max(total, int.from_bytes(record[1:3], "big") + record[0])
    return total


def symbols(anm, aout):
    out = subprocess.run([str(anm), "-g", str(aout)], capture_output=True, text=True).stdout
    table = {}
    for line in out.splitlines():
        f = line.split()
        if len(f) >= 4:
            table[f[-1]] = int(f[0], 16)
    return table


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--staging", type=Path, required=True)
    p.add_argument("--emu8051-run", type=Path, required=True)
    p.add_argument("--output", type=Path, default=Path(".obj/i51-languages"))
    p.add_argument("--targets", default=",".join(TARGETS))
    p.add_argument("--cycles", default="200000000")
    args = p.parse_args()
    staging = args.staging.resolve()
    ack, anm = staging / "bin/ack", staging / "bin/anm"
    runner = args.emu8051_run.resolve()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, ACKDIR=str(staging))
    report = {"schemaVersion": 1,
              "scope": "I51-PLAN M4 level 3: native ACK on emu8051-stc; no physical-board claim",
              "sourceRevision": subprocess.check_output(["git", "rev-parse", "HEAD"],
                                                        cwd=ROOT, text=True).strip(),
              "compilerSha256": sha(ack.read_bytes()), "runnerSha256": sha(runner.read_bytes()),
              "harnessSha256": sha(Path(__file__).read_bytes()), "cells": []}
    bad = []

    def cell(target, language, fixture, text, want, negative=False):
        part = TARGETS[target]
        name = f"{target}-{language}-{fixture}" + ("-negative" if negative else "")
        d = out / name
        d.mkdir(exist_ok=True)
        src = d / ("main." + SUFFIX[language])
        src.write_text(text)
        flags = ["-m" + target, "-O"]
        if language == "occam":
            flags.append("-I" + str(ROOT / "h"))
        row = {"target": target, "language": language, "fixture": fixture,
               "negativeControl": negative, "sourceSha256": sha(text.encode())}
        build = subprocess.run([str(ack)] + flags + ["-o", "program.ihx", src.name],
                               cwd=d, env=env, capture_output=True, text=True, timeout=120)
        row["compileStderr"] = (build.stdout + build.stderr)[-2000:]
        if build.returncode != 0:
            limit = re.search(r"the limit is|RAM below the stack", build.stderr)
            row["result"] = "no-mem" if limit else "fail: compile"
            return row
        subprocess.run([str(ack)] + flags + ["-c.out", "-o", "program.out", src.name],
                       cwd=d, env=env, capture_output=True, timeout=120)
        row["imageBytes"] = image_bytes(d / "program.ihx")
        if (d / "program.out").exists():
            s = symbols(anm, d / "program.out")
            row["staticEnd"] = s.get("endbss")
            row["stackTop"] = s.get(".stacktop")
        run = subprocess.run([str(runner), "-p", str(part), "-n", args.cycles,
                              str(d / "program.ihx")], input=b"", capture_output=True, timeout=600)
        row["stdoutHex"], row["expectedHex"] = run.stdout.hex(), want.hex()
        got = run.stdout
        if negative:
            # parts with source context name the line: ", 12: error number 68"
            got = re.sub(rb"^, \d+(?=: error number)", b"", got)
        limit = FLOOR_LIMIT.get(language) if fixture == "empty" else None
        if limit and row["imageBytes"] > limit:
            row["result"] = f"fail: floor {row['imageBytes']} > {limit}"
        elif run.returncode == 0 and not run.stderr and got == want:
            row["result"] = "pass"
        elif run.stdout.endswith(b"\xed") and not negative:
            row["result"] = "no-mem"
        else:
            row["result"] = "fail: output"
        return row

    for target in args.targets.split(","):
        for language in LANGUAGES:
            jobs = [("empty", EMPTY[language], b"\0", False)]
            src, good, wrong, diag = INTEGER[language]
            text = src.read_text()
            assert text.count(good) == 1, src
            jobs.append(("integer", text, b"\0", False))
            jobs.append(("integer", text.replace(good, wrong), diag, True))
            csrc, cwant = CONSOLE[language]
            jobs.append(("console", csrc.read_text() if csrc else SUMS_C, cwant, False))
            if language == "basic" and target in OPEN_TARGETS:
                jobs.append(("open", OPEN_BAS, b"LINE 0:ERROR 27\n\xff", False))
            for fixture, text, want, negative in jobs:
                row = cell(target, language, fixture, text, want, negative)
                expected = "pass" if negative else EXPECTED.get((target, language, fixture), "pass")
                row["expected"] = expected
                report["cells"].append(row)
                ok = row["result"] == expected
                print(f"{target:7}{language:9}{fixture:8}{' neg' if negative else '    '} "
                      f"{row['result']:14}{row.get('imageBytes', '-'):>7} {row.get('staticEnd', '-')}"
                      + ("" if ok else f"   UNEXPECTED (expected {expected})"), flush=True)
                if not ok:
                    bad.append(row)
                (out / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
    report["passed"] = not bad
    (out / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
