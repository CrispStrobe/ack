#!/usr/bin/env python3
"""Regression test for em_ass library selection.

Builds a library whose members are in reverse dependency order:
main needs b, b needs c, and c comes before b in the archive. A single
pass over the archive skips c (nothing needs it yet), then loads b. em_ass
must scan again and load c. It must also leave out a member nothing needs,
and never load a member twice.
"""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCES = {
    "c.c": "int c(int x) { return x + 1; }\n",
    "b.c": "int c(int); int b(int x) { return c(x) * 2; }\n",
    "unused.c": "int unused(int x) { return x - 1; }\n",
    "main.c": "int b(int); int main(void) { return b(20); }\n",
}


def run(cmd, **kwargs):
    result = subprocess.run(cmd, capture_output=True, text=True, **kwargs)
    if result.returncode != 0:
        sys.stderr.write(result.stdout + result.stderr)
        raise SystemExit(f"failed: {' '.join(map(str, cmd))}")
    return result.stdout + result.stderr


def check_long_identifier(tmp, ack, em_int):
    # A procedure identifier must survive encoding, symbol lookup and linking.
    # MES 12 text is skipped by em_ass and does not exercise that lookup.
    identifier = "$helper_" + "z" * 240
    for word in (2, 4):
        target = f"em{word}{word}"
        source = tmp / f"long-identifier-{target}.e"
        source.write_text(
            f" mes 2,{word},{word}\n"
            f" exp $main\n pro $main,0\n cal {identifier}\n lfr {word}\n ret {word}\n end\n"
            f" pro {identifier},0\n loc 42\n ret {word}\n end\n"
        )
        output = source.with_suffix(".out")
        run([ack, "-m" + target, "-.c", "-O0", source, "-o", output], cwd=tmp, timeout=30)
        result = subprocess.run([em_int, output], cwd=tmp, capture_output=True, timeout=15)
        if result.returncode != 42 or result.stdout or result.stderr:
            raise SystemExit(f"{target} long identifier: {result}")
    print("PASS: long procedure identifier linked and executed on EM22 and EM44")


def check_entry(tmp, ack, em_ass, emvm):
    """A unit is a valid input module, even when it cannot be the whole program."""
    # Keep a repeated heading and an abbreviated one. The latter inherits
    # its parameter scope from the interface. Its nested routine must
    # reach both that parameter and its parent's local through a static link.
    (tmp / "helpers.p").write_text(
        "unit helpers; interface function twice(x: integer): integer;\n"
        "function successor(x: integer): integer; implementation\n"
        "function twice(x: integer): integer; begin twice := 2*x end;\n"
        "function successor; var t: integer;\n"
        "procedure add; begin t := x + 1 end;\n"
        "begin add; successor := t end; end.\n")
    (tmp / "use.p").write_text(
        "program test; uses helpers; begin writeln(twice(successor(20)):1) end.\n")
    data = "Unresolved references\n  Procedures:\n  Data:\n    _pstdin\n    _pstdout\n"
    entry = "Unresolved references\n  Procedures:\n    _m_a_i_n\n  Data:\n"
    executed = 0
    for target in ("em22", "em24", "em44", "emvm"):
        runner = emvm if target == "emvm" else em_ass.with_name("em_int")
        for level in (0, 1, 2, 6):
            options = [ack, "-m" + target, f"-O{level}"]
            output = tmp / f"unit-{target}-{level}.out"
            result = subprocess.run([*options, "helpers.p", "-o", output], cwd=tmp,
                                    capture_output=True, text=True, timeout=30)
            if (result.returncode != 1 or output.exists() or result.stdout
                    or result.stderr != (entry if level >= 2 else data)):
                raise SystemExit(f"standalone Pascal unit: {result}")
            run([*options, "-c", "helpers.p", "-o", "helpers.o"], cwd=tmp)
            run([*options, "use.p", "helpers.o", "-o", output], cwd=tmp)
            if runner is not None:
                result = subprocess.run([runner, output], cwd=tmp,
                                        capture_output=True, timeout=30)
                if result.returncode or result.stdout != b"42\n" or result.stderr:
                    raise SystemExit(f"program using a unit: {result}")
                executed += 1
    # An explicit incomplete link must not advertise a complete image.
    (tmp / "empty.p").write_text("unit empty; interface implementation end.\n")
    run([ack, "-mem44", "-O2", "-c.g", "empty.p", "-o", "empty.g"], cwd=tmp)
    partial = tmp / "no-entry.out"
    result = subprocess.run([em_ass, "-U", "-o", partial, "empty.g"], cwd=tmp,
                            capture_output=True, text=True, timeout=20)
    if (result.returncode or result.stdout or result.stderr != entry
            or partial.read_bytes()[4:6] != b"\x01\x00"):
        raise SystemExit(f"missing entry with -U: {result}")
    print(f"PASS: Pascal units ({executed} executions), program entry and explicit incomplete link")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True, help="staged ACK prefix")
    parser.add_argument("--emvm", type=Path, help="also execute compact images with this runner")
    args = parser.parse_args()
    staging = args.staging.resolve()
    ack = staging / "bin" / "ack"
    aal = staging / "bin" / "aal"
    em_ass = staging / "lib" / "ack" / "em_ass"
    plat = staging / "share" / "ack" / "em22"
    os.environ["ACKDIR"] = str(staging)

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        check_long_identifier(tmp, ack, em_ass.with_name("em_int"))
        check_entry(tmp, ack, em_ass, args.emvm.resolve() if args.emvm else None)
        for name, text in SOURCES.items():
            (tmp / name).write_text(text)
        for name in ("c", "b", "unused"):
            run([ack, "-mem22", "-O", "-LIB", "-c.m", "-o", f"{name}.m", f"{name}.c"], cwd=tmp)
        run([ack, "-mem22", "-O", "-c.m", "-o", "main.m", "main.c"], cwd=tmp)
        # Omit the archive first. -U permits an incomplete image but the
        # unresolved procedure still belongs on stderr, apart from listings.
        libs = [plat / "libc.a", plat / "libsys.a", plat / "libend.a"]
        for flags, status in (([], 1), (["-U"], 0)):
            output = tmp / "incomplete.out"
            result = subprocess.run([em_ass, *flags, "-o", output, plat / "c-ansi.m", "main.m", *libs],
                                    cwd=tmp, capture_output=True, text=True, timeout=20)
            if (result.returncode != status or output.exists() != (status == 0) or result.stdout
                    or result.stderr != "Unresolved references\n  Procedures:\n    b\n  Data:\n"):
                raise SystemExit(f"unexpected incomplete link: {result}, output exists: {output.exists()}")

        # c before b: needs a second pass.
        run([aal, "qc", "libt.a", "unused.m", "c.m", "b.m"], cwd=tmp)
        listing = run([em_ass, "-p", "-o", "t.out", plat / "c-ansi.m", "main.m", "libt.a", *libs], cwd=tmp)

    procs = [line.split()[3] for line in listing.splitlines() if len(line.split()) >= 5]
    failures = []
    for name in ("main", "b", "c"):
        if procs.count(name) != 1:
            failures.append(f"{name} loaded {procs.count(name)} times")
    if "unused" in procs:
        failures.append("unused was loaded")
    if "Unresolved" in listing:
        failures.append("unresolved references")
    if failures:
        print(listing)
        print("FAIL: " + "; ".join(failures))
        return 1
    print("PASS: em_ass rescans libraries; " + ", ".join(procs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
