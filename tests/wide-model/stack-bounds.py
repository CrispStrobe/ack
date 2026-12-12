#!/usr/bin/env python3
"""Exercise the narrow interpreter's real stack/shadow backing.

Builds ``stack-backing.c`` against the real ``util/int`` interpreter library
(no mocks) for the two-or-four-byte stack layouts and runs:

* ``selftest``  -- bytes and shadow bytes compared with independent literal
  oracles at the last backed guest byte, the last full pointer slot, a slot
  reached after the backing array grows, and the range predicates at the
  exclusive top, one past it, and at a length that wraps ``a + n``;
* ``refuse``    -- a checked load whose span wraps the addition must trap
  (EMEMFLT, exit 1), not form a host pointer;

then rebuilds with the pre-change range rule (``a + n - 1 <= ML``) in a copy
of ``stackmap.h`` and ``stack.c`` as a mutation control: the selftest must
fail on the overflow checks and the same probe must dereference memory
outside the allocation instead of trapping.

Exit status: 0 pass, 1 failure, 77 required artifacts absent.

Usage:
  python3 tests/wide-model/stack-bounds.py --obj .obj/w2
"""

import argparse
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

LEGACY_RULE = """static inline int st_stack_span(ptr a, ptr n)
{
\treturn SP <= (a) && (a) + (n) - 1 <= ML;
}
"""


def run(cmd, cwd, env=None):
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--obj", default=".obj/w2", help="build tree holding the interpreter library")
    parser.add_argument("--cc", default=os.environ.get("HOSTCC", "gcc"))
    parser.add_argument("--workdir", default=".obj/stack-bounds")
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
    src = os.path.join(ROOT, "tests/wide-model/stack-backing.c")
    source_include = os.path.join(ROOT, "util/int")

    report = {"object_dir": args.obj, "sanitize": args.sanitize, "checks": {}}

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

    ok = True

    def record(name, passed, detail):
        nonlocal ok
        report["checks"][name] = {"passed": bool(passed), "detail": detail}
        print(("PASS " if passed else "FAIL ") + name + ": " + detail)
        ok = ok and bool(passed)

    # Fixed build.
    fixed = os.path.join(work, "stack-backing")
    result = compile_witness(fixed)
    if result.returncode != 0:
        record("build/fixed", False, result.stderr.strip()[-2000:])
        emit(report, args.output)
        return 1
    record("build/fixed", True, "linked against the real interpreter library")

    result = run([fixed, "selftest"], ROOT, witness_env())
    record(
        "fixed/selftest",
        result.returncode == 0 and "passed" in result.stdout,
        "exit %d: %s%s" % (result.returncode, result.stdout.strip(), result.stderr.strip()[:500]),
    )

    result = run([fixed, "refuse"], ROOT, witness_env())
    trapped = (
        result.returncode == 0
        and "refuse status 1" in result.stdout
        and "Addressing non existent memory" in result.stderr
        and "AddressSanitizer" not in result.stderr
    )
    record(
        "fixed/refuse-traps",
        trapped,
        "exit %d: %s%s" % (result.returncode, result.stdout.strip(), result.stderr.strip()[:500]),
    )

    # Mutation control: the pre-change predicate, compiled into a copy of
    # stack.c so the archived object cannot mask it.
    for name in os.listdir(source_include):
        if name.endswith(".h") or name == "stack.c":
            shutil.copy(os.path.join(source_include, name), os.path.join(mut, name))
    stackmap = os.path.join(mut, "stackmap.h")
    text = open(stackmap).read()
    start = text.index("static inline int st_stack_span")
    end = text.index("/** Host index")
    open(stackmap, "w").write(text[:start] + LEGACY_RULE + "\n" + text[end:])

    stack_o = os.path.join(mut, "stack.o")
    cmd = [args.cc, "-c", "-o", stack_o, "-I" + mut]
    if args.sanitize:
        cmd[1:1] = ["-fsanitize=address,undefined", "-fno-omit-frame-pointer", "-g"]
    cmd += ["-I" + p for p in includes] + [os.path.join(mut, "stack.c")]
    result = run(cmd, ROOT)
    if result.returncode != 0:
        record("build/mutation", False, result.stderr.strip()[-2000:])
        emit(report, args.output)
        return 1
    mutated = os.path.join(work, "stack-backing-mut")
    result = compile_witness(mutated, include_first=mut, extra_objects=[stack_o])
    if result.returncode != 0:
        record("build/mutation-witness", False, result.stderr.strip()[-2000:])
        emit(report, args.output)
        return 1

    result = run([mutated, "selftest"], ROOT, witness_env())
    red = result.returncode != 0 and "FAIL span/addition-overflow" in result.stdout
    record(
        "mutation/selftest-goes-red",
        red,
        "exit %d: %s" % (result.returncode, result.stdout.strip()[:800]),
    )

    result = run([mutated, "refuse"], ROOT, witness_env())
    # The mutation must not produce the clean trap; a signal or sanitizer
    # report is the expected evidence that it dereferenced outside the array.
    evidence = result.returncode != 0 or "AddressSanitizer" in result.stderr
    record(
        "mutation/refuse-dereferences",
        evidence,
        "exit %d: %s%s" % (result.returncode, result.stdout.strip(), result.stderr.strip()[:400]),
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
