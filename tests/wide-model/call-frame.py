#!/usr/bin/env python3
"""Check the shared call path's procedure-index and saved-frame metadata.

Builds ``call-frame.c`` together with the real ``proctab.c``, ``text.c``,
``rsb.c``, ``do_proc.c``, ``stack.c`` and ``fra.c`` from ``util/int`` (no
mocks) and runs:

* ``selftest`` -- for 2/2, 2/4 and 4/4 a real ``call()`` lays down an RSB
  whose saved PI/PC/LB, code word and LIN are the caller's, ``poprsb()``
  restores exactly those registers and the argument base, and a garbled code
  word is still returned as the legacy value instead of trapping;
* one process per refused access -- a negative or too-large procedure index,
  a table entry at the first byte after the text, a saved PI that is not a
  procedure, a saved PC outside the text, a saved LB with no RSB, and a
  local-area size that is negative or not a whole number of words.  Each
  must end in the specific trap (or load-time fatal) with no ``REACHED``
  marker and no sanitizer report.

``--mutate`` then rebuilds the same witness with one check removed at a time
from a copy of the real source; the matching probe must reach its marker
instead of refusing.

Exit status: 0 pass, 1 failure, 77 required artifacts absent.

Usage:
  python3 tests/wide-model/call-frame.py --obj .obj/w2
  python3 tests/wide-model/call-frame.py --obj .obj/w2 --sanitize --mutate
"""

import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT / "util/int"
WITNESS = Path(__file__).with_suffix(".c")

# (probe, expected substring of the diagnostic)
REFUSALS = [
    ("pi-negative", 'trap "Illegal instruction"'),
    ("pi-high", 'trap "Illegal instruction"'),
    ("newpc-pi", 'trap "Illegal instruction"'),
    ("entry-past-text", 'trap "Program counter out of range"'),
    ("rsb-span", 'trap "Stack overflow"'),
    ("rsb-pi", 'trap "Illegal instruction"'),
    ("rsb-pi-negative", 'trap "Illegal instruction"'),
    ("rsb-pc", 'trap "Program counter out of range"'),
    ("rsb-lb", 'trap "Stack overflow"'),
    ("nloc-unaligned", "local area size must be a whole number of words"),
    ("nloc-negative", "local area size must be a whole number of words"),
]

# (name, file, exact text in the fixed source, replacement, probe, evidence)
MUTATIONS = [
    (
        "no-call-index",
        "do_proc.c",
        "\tif (!pt_valid(new_PI))\n\t{\n\t\twtrap(WARGP, EILLINS);\n\t}\n",
        "",
        "pi-negative",
        "REACHED call(-1)",
        "sanitize",
    ),
    (
        "no-newpc-index",
        "text.c",
        "\tif (!pt_valid(PI))\n\t{\n\t\twtrap(WARGP, EILLINS);\n\t}\n",
        "",
        "newpc-pi",
        "REACHED newPC(PI = -1)",
        "sanitize",
    ),
    (
        "no-rsb-span",
        "rsb.c",
        "\tif (!is_in_stack(LB, (size)rsbsize))\n\t{\n\t\twtrap(WLBOUT, ESTACK);\n\t}\n",
        "",
        "rsb-span",
        "REACHED poprsb read an unbacked RSB",
        None,
    ),
    (
        "no-nloc",
        "proctab.c",
        "\tif (nloc < 0 || nloc % wsize != 0)\n\t{\n\t\tfatal(\"procedure local area size must be a whole number of words\");\n\t}\n",
        "",
        "nloc-unaligned",
        "REACHED add_proc",
        None,
    ),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--obj", default=".obj/w2", type=Path)
    parser.add_argument("--workdir", default=".obj/call-frame/check", type=Path)
    parser.add_argument("--cc", default=os.environ.get("HOSTCC", "cc"))
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--mutate", action="store_true",
                        help="run the one-check-removed mutation controls too")
    parser.add_argument("--output", help="write a JSON report here")
    args = parser.parse_args()

    obj = args.obj.resolve()
    work = args.workdir.resolve()
    includes = [obj / path for path in (
        "h/+h_hdr", "modules/src/em_data/+em_data_hdr", "modules/src/em_hostio/+em_hostio_hdr",
        "util/int/+warn_h", "util/int/+warn_msg", "util/int/+trap_msg",
    )]
    archives = [obj / path for path in (
        "util/int/+interpreter_lib/interpreter.a",
        "modules/src/em_data/+em_data_lib/em_data.a",
        "modules/src/em_hostio/+em_hostio_lib/em_hostio.a",
    )]
    missing = [str(path) for path in includes + archives if not path.exists()]
    if missing:
        print("SKIP missing build artifacts: " + ", ".join(missing))
        return 77
    work.mkdir(parents=True, exist_ok=True)
    cc = shlex.split(args.cc)
    if args.sanitize:
        # ASan only.  UBSan aborts in stack.c's legacy st_ldu signed shift
        # when the negative-saved-PI probe is read, which predates this gate
        # (see doc/WIDE-EM-INTERPRETER-AUDIT.md); the evidence this harness
        # needs is the out-of-bounds table read, which ASan reports.
        cc += ["-g", "-fsanitize=address", "-fno-sanitize-recover=all"]
    env = dict(os.environ)
    env.setdefault("ASAN_OPTIONS", "detect_leaks=0")  # Legacy warning state is process-lifetime.

    # The call path under test: these four files carry the checks, stack.c and
    # fra.c are the frame machinery they share.
    call_sources = ["proctab.c", "text.c", "rsb.c", "do_proc.c", "stack.c", "fra.c"]
    report = {"object_dir": str(args.obj), "sanitize": args.sanitize,
              "mutate": args.mutate, "checks": {}}
    ok = True

    def record(name, passed, detail):
        nonlocal ok
        report["checks"][name] = {"passed": bool(passed), "detail": detail}
        print(("PASS " if passed else "FAIL ") + name + ": " + detail)
        ok = ok and bool(passed)

    def compile_witness(out, first_include, source_dir=SOURCES):
        return subprocess.run(
            cc + [f"-I{p}" for p in [first_include, SOURCES] + includes]
            + [str(WITNESS)] + [str(source_dir / name) for name in call_sources]
            + [str(path) for path in archives] + ["-lm", "-o", str(out)],
            cwd=ROOT, capture_output=True, text=True)

    def run(exe, *extra):
        return subprocess.run([str(exe), *extra], capture_output=True, text=True,
                              cwd=work, env=env, timeout=120)

    def refused(exe, probe, diagnostic):
        result = run(exe, probe)
        output = result.stdout + result.stderr
        return (result.returncode == 1 and diagnostic in output
                and "REACHED" not in output and "Sanitizer" not in output
                and "runtime error:" not in output), result

    fixed = work / "call-frame"
    result = compile_witness(fixed, SOURCES)
    if result.returncode != 0:
        record("build/fixed", False, result.stderr.strip()[-3000:])
        emit(report, args.output)
        return 1
    record("build/fixed", True, "linked against the real call path and frame code")

    result = run(fixed, "selftest")
    record("fixed/selftest",
           result.returncode == 0 and "passed" in result.stdout,
           "exit %d: %s%s" % (result.returncode, result.stdout.strip()[:2000],
                              result.stderr.strip()[:1000]))

    for probe, diagnostic in REFUSALS:
        passed, result = refused(fixed, probe, diagnostic)
        record("fixed/refuse-" + probe, passed,
               "exit %d: %s%s" % (result.returncode, result.stdout.strip()[:300],
                                  result.stderr.strip()[-300:]))

    if args.mutate:
        headers = {path.name: path.read_text() for path in SOURCES.iterdir()
                   if path.suffix == ".h"}
        sources = {name: (SOURCES / name).read_text() for name in call_sources}
        for name, filename, old, new, probe, evidence, needs in MUTATIONS:
            if sources[filename].count(old) != 1:
                record("mutation/" + name, False,
                       "expected exactly one mutation site in " + filename)
                continue
            if needs == "sanitize" and not args.sanitize:
                record("mutation/" + name, True,
                       "SKIP: the layered refusal hides the missing check natively; "
                       "the out-of-bounds table read is only visible under --sanitize")
                continue
            mutant = work / name
            mutant.mkdir(exist_ok=True)
            for header, text in headers.items():
                (mutant / header).write_text(text)
            for source, text in sources.items():
                (mutant / source).write_text(
                    text.replace(old, new) if source == filename else text)
            exe = mutant / "call-frame"
            result = compile_witness(exe, mutant, mutant)
            if result.returncode != 0:
                record("mutation/" + name, False, result.stderr.strip()[-3000:])
                continue
            result = run(exe, probe)
            output = result.stdout + result.stderr
            unsafe = "Sanitizer" in output or "runtime error:" in output
            if needs == "sanitize":
                # With the earlier check removed the layered/newPC refusal may
                # still fire; the missing check itself is the out-of-bounds
                # read of the procedure table, which only ASan reports.
                red = unsafe
            else:
                red = (evidence in output or unsafe) and dict(REFUSALS)[probe] not in result.stderr
            record("mutation/" + name + "/" + probe, red,
                   "exit %d: %s%s" % (result.returncode, result.stdout.strip()[:300],
                                      result.stderr.strip()[-400:]))

    emit(report, args.output)
    return 0 if ok else 1


def emit(report, path):
    if path:
        with open(ROOT / path, "w") as f:
            json.dump(report, f, indent=2, sort_keys=True)
            f.write("\n")


if __name__ == "__main__":
    sys.exit(main())
