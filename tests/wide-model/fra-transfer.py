#!/usr/bin/env python3
"""Check the narrow interpreter's function-result transfers (RSB/FRA).

Builds ``fra-transfer.c`` together with the real ``fra.c`` and ``stack.c``
from ``util/int`` (no mocks) and runs:

* ``selftest`` -- the two Function Return Area copies as literal bytes and
  per-byte shadow tags for 2/2, 2/4 and 4/4, the legacy ``max(sz, wsize)``
  stack motion, the ``FRASize`` shadow rule, the result ending exactly at the
  last backed guest byte, a zero-size transfer and a wider area;
* one process per refused transfer -- ``popFRA``/``pushFRA`` wider than
  ``FRALimit``, a ``popFRA`` whose span runs past the backed top of the
  stack, and ``newLB`` with a Return Status Block that does not fit.  Each
  must end with the specific trap (exit 1, no sanitizer report, no
  ``REACHED`` marker);

then rebuilds the two real source files with each of the three checks removed
as separate mutation controls: the matching probe must then perform the
transfer instead of trapping.

Exit status: 0 pass, 1 failure, 77 required artifacts absent.

Usage:
  python3 tests/wide-model/fra-transfer.py --obj .obj/w2
"""

import argparse
import os
from pathlib import Path
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT / "util/int"
WITNESS = Path(__file__).with_suffix(".c")

# (case, substring of the expected trap diagnostic)
REFUSALS = [
    ("frabound", 'trap "Addressing non existent memory"'),
    ("pushbound", 'trap "Addressing non existent memory"'),
    ("fraspan", 'trap "Addressing non existent memory"'),
    ("rsbextent", 'trap "Stack overflow"'),
]

# (name, file, exact text in the fixed source, replacement, refusal case,
#  text the mutant must produce instead of the clean refusal)
MUTATIONS = [
    (
        "no-pop-bound",
        "fra.c",
        "\tif (sz > FRALimit || !is_in_stack(SP, sz))",
        "\tif (!is_in_stack(SP, sz))",
        "frabound",
        "REACHED popFRA",
    ),
    (
        "no-pop-span",
        "fra.c",
        "\tif (sz > FRALimit || !is_in_stack(SP, sz))",
        "\tif (sz > FRALimit)",
        "fraspan",
        # The copy happens, then the freed stack pointer is refused: the
        # mutant reaches the stack motion with the result already read.
        "trap \"Stack overflow\"",
    ),
    (
        "no-push-bound",
        "fra.c",
        "\tif (sz > FRALimit)\n\t{\n\t\ttrap(EMEMFLT);\n\t}\n",
        "",
        "pushbound",
        "REACHED pushFRA",
    ),
    (
        "rsb-one-byte",
        "stack.c",
        "if (!is_in_stack(p, rsbsize))",
        "if (!in_stack(p))",
        "rsbextent",
        "REACHED newLB",
    ),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--obj", default=".obj/w2", type=Path)
    parser.add_argument("--workdir", default=".obj/fra-transfer/check", type=Path)
    parser.add_argument("--cc", default=os.environ.get("HOSTCC", "cc"))
    parser.add_argument("--sanitize", action="store_true")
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
        "modules/src/em_data/+em_data_lib/em_data.a", "modules/src/em_hostio/+em_hostio_lib/em_hostio.a",
    )]
    missing = [str(path) for path in includes + archives if not path.exists()]
    if missing:
        print("SKIP missing build artifacts: " + ", ".join(missing))
        return 77
    work.mkdir(parents=True, exist_ok=True)
    cc = shlex.split(args.cc)
    if args.sanitize:
        cc += ["-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all"]
    env = dict(os.environ)
    env.setdefault("ASAN_OPTIONS", "detect_leaks=0")  # Legacy warning state is process-lifetime.

    report = {"object_dir": str(args.obj), "sanitize": args.sanitize, "checks": {}}
    ok = True

    def record(name, passed, detail):
        nonlocal ok
        report["checks"][name] = {"passed": bool(passed), "detail": detail}
        print(("PASS " if passed else "FAIL ") + name + ": " + detail)
        ok = ok and bool(passed)

    def compile_witness(out, first_include, source_dir=SOURCES):
        # Compile the two real callers here, not just the harness, so the
        # focused sanitizer run instruments their stack access too.  A mutant
        # builds its own copies of both files, not only its own headers.
        return subprocess.run(
            cc + [f"-I{p}" for p in [first_include, SOURCES] + includes]
            + [str(WITNESS), str(source_dir / "fra.c"), str(source_dir / "stack.c")]
            + [str(path) for path in archives] + ["-lm", "-o", str(out)],
            cwd=ROOT, capture_output=True, text=True)

    def run(exe, *extra):
        return subprocess.run([str(exe), *extra], capture_output=True, text=True,
                              cwd=work, env=env, timeout=120)

    fixed = work / "fra-transfer"
    result = compile_witness(fixed, SOURCES)
    if result.returncode != 0:
        record("build/fixed", False, result.stderr.strip()[-3000:])
        emit(report, args.output)
        return 1
    record("build/fixed", True, "linked against the real fra.c and stack.c")

    result = run(fixed, "selftest")
    record("fixed/selftest",
           result.returncode == 0 and "passed" in result.stdout,
           "exit %d: %s%s" % (result.returncode, result.stdout.strip()[:2000],
                              result.stderr.strip()[:1000]))

    for case, diagnostic in REFUSALS:
        result = run(fixed, case)
        refused = (result.returncode == 0 and "refuse status 1" in result.stdout
                   and diagnostic in result.stderr and "REACHED" not in result.stdout
                   and "AddressSanitizer" not in result.stderr
                   and "runtime error:" not in result.stderr)
        record("fixed/refuse-" + case, refused,
               "exit %d: %s%s" % (result.returncode, result.stdout.strip()[:300],
                                  result.stderr.strip()[-300:]))

    # Mutation controls: remove one check at a time from a copy of the two
    # real source files so the archived objects cannot mask it.
    headers = {path.name: path.read_text() for path in SOURCES.iterdir() if path.suffix == ".h"}
    sources = {name: (SOURCES / name).read_text() for name in ("fra.c", "stack.c")}
    for name, filename, old, new, case, evidence in MUTATIONS:
        if sources[filename].count(old) != 1:
            record("mutation/" + name, False,
                   "expected exactly one mutation site in " + filename)
            continue
        mutant = work / name
        mutant.mkdir(exist_ok=True)
        for header, text in headers.items():
            (mutant / header).write_text(text)
        for source, text in sources.items():
            (mutant / source).write_text(
                text.replace(old, new) if source == filename else text)
        exe = mutant / "fra-transfer"
        result = compile_witness(exe, mutant, mutant)
        if result.returncode != 0:
            record("mutation/" + name, False, result.stderr.strip()[-3000:])
            continue
        result = run(exe, case)
        # Without the check the transfer happens: the probe reaches its marker
        # (or dies in the sanitizer or on a signal).  The clean refusal must
        # be gone.
        output = result.stdout + result.stderr
        refused = dict(REFUSALS)[case]
        unsafe = "Sanitizer" in output or "runtime error:" in output
        red = (evidence in output or unsafe) and refused not in result.stderr
        record("mutation/" + name + "/" + case, red,
               "exit %d: %s%s" % (result.returncode, result.stdout.strip()[:300],
                                  result.stderr.strip()[-400:]))

    emit(report, args.output)
    return 0 if ok else 1


def emit(report, path):
    if path:
        with open(os.path.join(ROOT, path), "w") as f:
            import json

            json.dump(report, f, indent=2, sort_keys=True)
            f.write("\n")


if __name__ == "__main__":
    sys.exit(main())
