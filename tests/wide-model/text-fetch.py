#!/usr/bin/env python3
"""Exercise the narrow interpreter's checked operand fetch.

Builds ``text-fetch.c`` against the real ``util/int`` interpreter library (no
mocks) and runs:

* ``selftest`` -- big-endian decode for 1/2/4-byte operands, explicit sign
  extension at both boundaries of each width, the shortie form, the escape
  byte, and the pure span table at the first byte, the last full operand and
  one past it;
* ``trap`` -- one refused fetch per process.  Each must end with the trap the
  next instruction fetch would have taken: exit 1, the exact
  ``trap "Program counter out of range"`` diagnostic on stderr, and the
  matching warning number (173 for a fragment crossing, 172 for a text
  crossing) in the warning file;

then rebuilds with ``tf_span_ok`` returning true, the pre-change unchecked
fetch, as a mutation control: the span assertions must fail and the same
probes must read outside the text segment instead of trapping.

Exit status: 0 pass, 1 failure, 77 required artifacts absent.

Usage:
  python3 tests/wide-model/text-fetch.py --obj .obj/w2
"""

import argparse
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TRAP_TEXT = b'trap "Program counter out of range"'
# (case, warning number, which side of the extent the operand crosses)
TRAPS = [
    ("frag", 173),
    ("text", 172),
    ("escape", 173),
    ("wide", 172),
    ("before", 173),
]


def run(cmd, cwd, env=None):
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--obj", default=".obj/w2", help="build tree holding the interpreter library")
    parser.add_argument("--cc", default=os.environ.get("HOSTCC", "gcc"))
    parser.add_argument("--workdir", default=".obj/text-fetch")
    parser.add_argument("--output", help="write a JSON report here")
    parser.add_argument("--sanitize", action="store_true", help="build the witness with ASan/UBSan")
    args = parser.parse_args()

    obj = os.path.join(ROOT, args.obj)
    libs = [
        os.path.join(obj, "util/int/+interpreter_lib/interpreter.a"),
        os.path.join(obj, "modules/src/em_data/+em_data_lib/em_data.a"),
        os.path.join(obj, "modules/src/em_hostio/+em_hostio_lib/em_hostio.a"),
    ]
    includes = [
        os.path.join(obj, "h/+h_hdr"),
        os.path.join(obj, "modules/src/em_data/+em_data_hdr"),
        os.path.join(obj, "modules/src/em_hostio/+em_hostio_hdr"),
        os.path.join(obj, "util/int/+warn_h"),
        os.path.join(obj, "util/int/+warn_msg"),
        os.path.join(obj, "util/int/+trap_msg"),
    ]
    missing = [p for p in libs + includes if not os.path.exists(p)]
    if missing:
        print("SKIP missing build artifacts: " + ", ".join(missing))
        return 77

    work = os.path.join(ROOT, args.workdir)
    mut = os.path.join(work, "mut")
    os.makedirs(mut, exist_ok=True)
    src = os.path.join(ROOT, "tests/wide-model/text-fetch.c")
    source_include = os.path.join(ROOT, "util/int")

    report = {"object_dir": args.obj, "sanitize": args.sanitize, "checks": {}}
    ok = True

    def record(name, passed, detail):
        nonlocal ok
        report["checks"][name] = {"passed": bool(passed), "detail": detail}
        print(("PASS " if passed else "FAIL ") + name + ": " + detail)
        ok = ok and bool(passed)

    def compile_witness(out, include_first=None, extra_objects=()):
        cmd = [args.cc, "-o", out, "-I" + source_include]
        if include_first:
            cmd[1:1] = ["-I" + include_first]
        if args.sanitize:
            cmd[1:1] = ["-fsanitize=address,undefined", "-fno-omit-frame-pointer", "-g"]
        cmd += ["-I" + p for p in includes]
        cmd += [src] + list(extra_objects) + libs + ["-lm"]
        return run(cmd, ROOT)

    def witness_env():
        env = dict(os.environ)
        env.setdefault("ASAN_OPTIONS", "detect_leaks=0:abort_on_error=1")
        return env

    def trap_case(binary, case):
        """Run one refused fetch in its own directory; return (proc, mess)."""
        directory = os.path.join(work, "run-" + case)
        shutil.rmtree(directory, ignore_errors=True)
        os.makedirs(directory)
        result = subprocess.run(
            [binary, "trap", case, os.path.join(directory, "text-fetch.mess")],
            cwd=directory,
            capture_output=True,
            env=witness_env(),
        )
        mess = os.path.join(directory, "text-fetch.mess")
        warning = b""
        if os.path.exists(mess):
            warning = open(mess, "rb").read()
        return result, warning

    # Fixed build.
    fixed = os.path.join(work, "text-fetch")
    result = compile_witness(fixed)
    if result.returncode != 0:
        record("build/fixed", False, result.stderr.strip()[-2000:])
        emit(report, args.output)
        return 1
    record("build/fixed", True, "linked against the real interpreter library")

    result = run([fixed, "selftest"], work, witness_env())
    record(
        "fixed/selftest",
        result.returncode == 0 and "passed" in result.stdout,
        "exit %d: %s%s" % (result.returncode, result.stdout.strip(), result.stderr.strip()[:500]),
    )

    for case, warning_nr in TRAPS:
        result, warning = trap_case(fixed, case)
        refused = (
            result.returncode == 1
            and TRAP_TEXT in result.stderr
            and b"AddressSanitizer" not in result.stderr
            and ("(Warning %d," % warning_nr).encode() in warning
            and b"REACHED" not in result.stdout
        )
        record(
            "fixed/trap-" + case,
            refused,
            "exit %d warning %d: %s%s"
            % (
                result.returncode,
                warning_nr,
                result.stdout.strip()[:120],
                result.stderr.strip()[-200:],
            ),
        )

    # Mutation control: the unchecked fetch this increment replaced.
    for name in os.listdir(source_include):
        if name.endswith(".h"):
            shutil.copy(os.path.join(source_include, name), os.path.join(mut, name))
    header = os.path.join(mut, "textfetch.h")
    text = open(header).read()
    start = text.index("static inline int tf_span_ok")
    end = text.index("/* Refuse", start)
    open(header, "w").write(text[:start] + "static inline int tf_span_ok(ptr at, size n)\n{\n\t(void)at;\n\t(void)n;\n\treturn 1;\n}\n\n" + text[end:])

    mutated = os.path.join(work, "text-fetch-mut")
    result = compile_witness(mutated, include_first=mut)
    if result.returncode != 0:
        record("build/mutation", False, result.stderr.strip()[-2000:])
        emit(report, args.output)
        return 1
    record("build/mutation", True, "compiled with the unchecked fetch")

    result = run([mutated, "selftest"], work, witness_env())
    red = result.returncode != 0 and "FAIL span/" in result.stdout
    record("mutation/selftest-goes-red", red, "exit %d: %s" % (result.returncode, result.stdout.strip()[:800]))

    result, warning = trap_case(mutated, "text")
    # Without the check the operand is read from outside the text segment: a
    # sanitizer report or a signal, never the clean trap.
    evidence = (
        result.returncode != 1
        or TRAP_TEXT not in result.stderr.encode()
        or b"AddressSanitizer" in result.stderr.encode()
    )
    record(
        "mutation/trap-dereferences",
        evidence,
        "exit %d: %s%s" % (result.returncode, result.stdout.strip()[:200], result.stderr.strip()[-400:]),
    )

    emit(report, args.output)
    return 0 if ok else 1


def emit(report, path):
    if path:
        with open(os.path.join(ROOT, path), "w") as f:
            json.dump(report, f, indent=2, sort_keys=True)
            f.write("\n")


if __name__ == "__main__":
    sys.exit(main())
