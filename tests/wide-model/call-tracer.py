#!/usr/bin/env python3
"""The Phase B direct-call witness: shared call/return controls and its RED.

Builds the exact multi-procedure witness from
``doc/WIDE-EM-INTERPRETER-AUDIT.md`` with the staged ``em_encode`` and
``em_ass --wide``, decodes the loadfile without ACK, and records the current
state of 4/8 *execution*:

* ``wide/refuse`` (default) -- the image is well formed (4/8, three
  procedures, ``(locals, PC)`` = ``[(4, 0), (8, 16), (0, 34)]``, entry 0), but
  neither the legacy interpreter nor the bounded wide runner executes it.
  Every refusal must be a diagnostic, never a status of 255 and never empty
  output.  This is the RED fixture: it stays green while the runner refuses.
* ``--wide-expect 255`` -- the Phase B GREEN gate.  The same image must then
  run under ``--wide-shared`` and return 255 with empty stdout/stderr. Changing
  either tag or clearing only the upper half of the tested pointer must
  return 0 with empty stdout/stderr.

The narrow mirrors of the same control shape run today on the shared
``CAL``/``RET``/``LFR``/RSB path for 2/2, 2/4 and 4/4: 255 with empty
stdout/stderr, 0 when either tag changes or when the two constants are equal.
A negative procedure identity (``loc -1`` + ``cai``) must be refused with the
procedure-identifier trap, not read the table out of bounds.

Exit status: 0 pass, 1 failure, 77 required artifacts absent.

Usage:
  python3 tests/wide-model/call-tracer.py --staging .obj/w2/staging
  python3 tests/wide-model/call-tracer.py --staging .obj/w2/staging \\
      --wide-expect 255
"""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from loadfile import read_image  # noqa: E402  (independent decoder, no ACK)

# The witness exactly as recorded in doc/WIDE-EM-INTERPRETER-AUDIT.md.
WIDE_WITNESS = """ mes 2,4,8
.3
 con 8589934576U8
.4
 con 4294967280U8
 exp $_m_a_i_n
 pro $_m_a_i_n,4
 loc 5
 stl -4
 lde .4
 loc 19
 lal -4
 loc 7
 lde .3
 cal $relay
 asp 24
 lfr 8
 cmp
 ret 4
 end 4
 pro $relay,8
 lol 20
 ldl 12
 lol 8
 ldl 0
 cal $leaf
 asp 24
 lfr 8
 sdl -8
 ldl -8
 ret 8
 end 8
 pro $leaf,0
 lol 8
 loc 7
 bne *1
 lol 20
 loc 19
 bne *1
 ldl 12
 loi 4
 loc 5
 bne *1
 ldl 0
 ret 8
1
 lde .4
 ret 8
 end 0
"""

WIDE_HEADER = (4, 8, 60, 3, 3, 0, 0, 28)
WIDE_PROCS = [(4, 0), (8, 16), (0, 34)]
WIDE_ENTRY = 0

# Narrow mirrors: the same five-push/relay/leaf shape with P=W single-word or
# P=2W double-word moves, the packed argument offsets (0, P, P+W, 2P+W), a
# caller local dereferenced from two frames down, and one caller cleanup of
# 2*(W+P) per call.  LDE/LDL/SDL move two words, so a machine whose pointer
# is one word (P == W) uses LOE/LOL/STL for the pointer slots instead.
#
# The entry's leftover pointer constant stays below the result and `cmp`
# compares the two pointers; the exit status is the top byte of its word
# result, so a differing pair returns 255 and an equal pair 0.
MIRROR = """ mes 2,{w},{p}
.3
 con {c3}U{p}
.4
 con {c4}U{p}
 exp $_m_a_i_n
 pro $_m_a_i_n,{w}
 loc 5
 stl -{w}
 {ld} .4
 loc 19
 lal -{w}
 loc {tag_entry}
 {ld} .3
 cal $relay
 asp {args}
 lfr {p}
 cmp
 ret {w}
 end {w}
 pro $relay,{p}
 lol {o19}
 {lp} {optr}
 lol {otag}
 {lp} 0
 cal $leaf
 asp {args}
 lfr {p}
 {sp} -{p}
 {lp} -{p}
 ret {p}
 end {p}
 pro $leaf,0
 lol {otag}
 loc {tag_leaf}
 bne *1
 lol {o19}
 loc 19
 bne *1
 {lp} {optr}
 loi {w}
 loc 5
 bne *1
 {lp} 0
 ret {p}
1
 {ld} .4
 ret {p}
 end 0
"""


def mirror(word, pointer, tag_entry=7, tag_leaf=7, c3=4096, c4=4095):
    two_word = pointer == 2 * word
    return MIRROR.format(
        w=word, p=pointer,
        ld="lde" if two_word else "loe",
        lp="ldl" if two_word else "lol",
        sp="sdl" if two_word else "stl",
        args=2 * (word + pointer),
        o19=2 * pointer + word,
        optr=pointer + word,
        otag=pointer,
        tag_entry=tag_entry,
        tag_leaf=tag_leaf,
        c3=c3, c4=c4,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", default=".obj/w2/staging", type=Path)
    parser.add_argument("--workdir", default=".obj/call-tracer", type=Path)
    parser.add_argument("--wide-expect", choices=("refuse", "255"), default="refuse",
                        help="refuse: the Phase B RED fixture; 255: its GREEN gate")
    parser.add_argument("--wide-runner", type=Path,
                        help="em_int to run the wide image with (default: staged)")
    parser.add_argument("--output", help="write a JSON report here")
    args = parser.parse_args()

    staging = args.staging if args.staging.is_absolute() else (ROOT / args.staging)
    tools = {name: staging / "lib/ack" / name for name in ("em_encode", "em_ass", "em_int")}
    if args.wide_runner:
        tools["em_int"] = args.wide_runner if args.wide_runner.is_absolute() else (ROOT / args.wide_runner)
    missing = [str(path) for path in tools.values() if not path.exists()]
    if missing:
        print("SKIP missing staged tools: " + ", ".join(missing))
        return 77
    work = args.workdir if args.workdir.is_absolute() else (ROOT / args.workdir)
    work.mkdir(parents=True, exist_ok=True)

    report = {"wide_expect": args.wide_expect, "checks": {}}
    ok = True

    def record(name, passed, detail):
        nonlocal ok
        report["checks"][name] = {"passed": bool(passed), "detail": detail}
        print(("PASS " if passed else "FAIL ") + name + ": " + detail)
        ok = ok and bool(passed)

    def assemble(name, source, wide=False):
        directory = work / name
        directory.mkdir(parents=True, exist_ok=True)
        em = directory / (name + ".em")
        em.write_text(source)
        for command in ([tools["em_encode"], em, directory / (name + ".k")],
                        [tools["em_ass"]] + (["--wide"] if wide else [])
                        + ["-o", directory / (name + ".out"), directory / (name + ".k")]):
            result = subprocess.run([str(part) for part in command], cwd=directory,
                                    capture_output=True, text=True)
            if result.returncode != 0:
                return None, (result.stdout + result.stderr).strip()[-2000:]
        return directory / (name + ".out"), None

    def execute(image, *flags):
        # Fixed argv[0] so diagnostics are comparable with the stored receipt.
        return subprocess.run(["em_int", *flags, image.name], executable=str(tools["em_int"]),
                              cwd=image.parent, capture_output=True, text=True, timeout=120)

    # --- the wide witness -------------------------------------------------
    image, error = assemble("wide", WIDE_WITNESS, wide=True)
    if image is None:
        record("wide/assemble", False, error)
    else:
        header, text, records, procs = read_image(image.read_bytes())
        record("wide/decode",
               header == WIDE_HEADER and procs == WIDE_PROCS and len(text) == WIDE_HEADER[2],
               "header %r, procedures %r, text %d bytes" % (header, procs, len(text)))
        # The entry descriptor of _m_a_i_n (index 0) and the table's ordering.
        entry_ok = procs[WIDE_ENTRY] == (4, 0)
        record("wide/entry", entry_ok, "entry %d -> %r" % (WIDE_ENTRY, procs[WIDE_ENTRY]))

        legacy = execute(image)
        record("wide/legacy-reader-refuses",
               legacy.returncode == 1 and "Bad pointersize in loadfile" in legacy.stderr
               and legacy.stdout == "" and legacy.returncode != 255,
               "exit %d, stderr %r" % (legacy.returncode, legacy.stderr.strip()[-160:]))

        if args.wide_expect == "refuse":
            wide = execute(image, "--wide")
            record("wide/runner-refuses",
                   wide.returncode == 1 and wide.stdout == "" and wide.stderr.strip() != ""
                   and wide.returncode != 255,
                   "exit %d, stderr %r (RED fixture: recorded, not a green run)"
                   % (wide.returncode, wide.stderr.strip()[-160:]))
        else:
            wide = execute(image, "--wide-shared")
            record("wide/runner-returns-255",
                   wide.returncode == 255 and wide.stdout == "" and wide.stderr == "",
                   "exit %d, stdout %r, stderr %r"
                   % (wide.returncode, wide.stdout[:80], wide.stderr.strip()[:160]))
            controls = (
                ("wrong-first-tag", " loc 7\n lde .3", " loc 8\n lde .3"),
                ("wrong-second-tag", " loc 19\n lal -4", " loc 18\n lal -4"),
                ("clear-upper-half", "con 8589934576U8", "con 4294967280U8"),
            )
            for label, old, new in controls:
                assert WIDE_WITNESS.count(old) == 1, label
                control, error = assemble("wide-" + label, WIDE_WITNESS.replace(old, new),
                                          wide=True)
                if control is None:
                    record("wide/" + label, False, error)
                    continue
                result = execute(control, "--wide-shared")
                record("wide/" + label,
                       result.returncode == 0 and result.stdout == "" and result.stderr == "",
                       "exit %d (want 0), stdout %r, stderr %r"
                       % (result.returncode, result.stdout[:80], result.stderr.strip()[:160]))

            def shared_check(label, binary, want, diagnostic=""):
                result = execute(binary, "--wide-shared")
                record("wide/" + label, result.returncode == want and not result.stdout
                       and (diagnostic in result.stderr if diagnostic else not result.stderr)
                       and not (binary.parent / "int.core").exists(),
                       "exit %d (want %d), stderr %r"
                       % (result.returncode, want, result.stderr.strip()[:180]))

            def single(label, body, want, diagnostic="", locals_=0):
                source = (f" mes 2,4,8\n exp $_m_a_i_n\n pro $_m_a_i_n,{locals_}\n"
                          f"{body} end {locals_}\n")
                binary, error = assemble("wide-" + label, source, wide=True)
                if binary is None:
                    record("wide/" + label, False, error)
                else:
                    shared_check(label, binary, want, diagnostic)

            single("arithmetic", " loc 5\n stl -4\n lal -8\n lal -4\n lal -4\n"
                   " adp -4\n sbs 8\n ads 8\n loi 4\n ret 4\n", 5, locals_=8)
            single("loop-budget", "1\n bra *1\n ret 4\n", 1, "instruction budget exhausted")
            single("frame-budget", " cal $_m_a_i_n\n ret 4\n", 1, "frame budget exhausted")
            single("bounded-stack", " loc 1\n loc 2\n ret 4\n", 1, "stack budget exhausted",
                   locals_=936)  # 20 startup bytes + 40 RSB bytes + 936 locals + 4 first push
            single("missing-result", " ret 4\n", 1, "insufficient operand bytes")
            single("unsupported-form", " nop\n loc 0\n ret 4\n", 1, "unsupported opcode")
            single("unsupported-width", " lal -8\n loi 2\n ret 4\n", 1, "unsupported LOI width",
                   locals_=8)
            single("store-outside-locals", " loc 1\n stl -12\n ret 4\n", 1,
                   "invalid local or parameter span", locals_=4)
            branch, error = assemble("wide-branch-into-operand",
                                     " mes 2,4,8\n exp $_m_a_i_n\n pro $_m_a_i_n,0\n"
                                     " bra *2\n loc 0\n2\n ret 4\n end 0\n", wide=True)
            if branch is None:
                record("wide/branch-into-operand", False, error)
            else:
                # One byte further: the target becomes the end of the fragment.
                patched = bytearray(branch.read_bytes())
                patched[0x50 + 1] += 1
                branch.write_bytes(patched)
                shared_check("branch-into-operand", branch, 1,
                             "branch target is not an instruction")
            narrow_mirror, error = assemble(
                "wide-shared-narrow", mirror(4, 4))
            if narrow_mirror is None:
                record("wide/shared-refuses-narrow", False, error)
            else:
                shared_check("shared-refuses-narrow", narrow_mirror, 1,
                             "requires a version 3 4/8 loadfile")
            # Full-width fields and a boundary at the first LDE's immediate.
            raw = image.read_bytes()
            for label, field, value, diagnostic in (
                ("high-entry", 40, 1 << 32, "invalid procedure count, entry or line table"),
                ("unaligned-locals", len(raw) - 48, 5, "invalid procedure local area"),
                ("entry-in-operand", len(raw) - 24, 3, 'trap "Program counter out of range"'),
            ):
                directory = work / ("wide-" + label)
                directory.mkdir(exist_ok=True)
                binary = directory / (label + ".out")
                binary.write_bytes(raw[:field] + value.to_bytes(8, "little") + raw[field + 8:])
                shared_check(label, binary, 1, diagnostic)

    # --- the narrow mirrors ----------------------------------------------
    for word, pointer in ((2, 2), (2, 4), (4, 4)):
        name = "mirror-%d%d" % (word, pointer)
        cases = [
            ("base", {}, 255),
            ("tag-entry", {"tag_entry": 8}, 0),
            ("tag-second", {"c3": 4096}, 0),
            ("equal-constants", {"c3": 4095}, 0),
        ]
        for label, override, want in cases:
            source = mirror(word, pointer, **override)
            if label == "tag-second":
                source = source.replace(" loc 19\n bne *1", " loc 18\n bne *1", 1)
            binary, error = assemble("%s-%s" % (name, label), source)
            if binary is None:
                record("%s/%s" % (name, label), False, error)
                continue
            result = execute(binary)
            record("%s/%s" % (name, label),
                   result.returncode == want and result.stdout == "" and result.stderr == "",
                   "exit %d (want %d), stdout %r, stderr %r"
                   % (result.returncode, want, result.stdout[:60], result.stderr.strip()[:120]))

        # A negative procedure identity must be refused, not index the table.
        # "loc" pushes one word, "cai" pops one pointer: a pointer wider than
        # a word needs the sign-extension words pushed separately.
        pushes = " loc -1\n" * (pointer // word)
        negative = (" mes 2,%d,%d\n exp $_m_a_i_n\n pro $_m_a_i_n,0\n"
                    "%s cai\n ret %d\n end 0\n pro $target,0\n loc 0\n ret %d\n end 0\n"
                    % (word, pointer, pushes, word, word))
        binary, error = assemble("%s-negative-index" % name, negative)
        if binary is None:
            record("%s/negative-index" % name, False, error)
        else:
            result = execute(binary)
            record("%s/negative-index" % name,
                   result.returncode == 1 and 'trap "Illegal instruction"' in result.stderr
                   and result.stdout == "",
                   "exit %d, stderr %r" % (result.returncode, result.stderr.strip()[-160:]))

    if args.output:
        with open(ROOT / args.output, "w") as f:
            json.dump(report, f, indent=2, sort_keys=True)
            f.write("\n")
    print("%d/%d call-tracer checks passed (%s)"
          % (sum(1 for c in report["checks"].values() if c["passed"]),
             len(report["checks"]), args.wide_expect))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
