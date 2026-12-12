#!/usr/bin/env python3
"""Check EGO word recurrences and overflow behavior in the full EM interpreter."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile


FIXTURES = Path(__file__).resolve().parents[1] / "tests/ego"


def loop(w, p, expression, values):
    """Print each value with overflow checking enabled, including the last use."""
    return f""" mes 2,{w},{p}
 exp $main
 pro $main,{w}
 mes 3,-{w},{w},0,5
 mes 3
 mes 9,0
 loc 0
 sim
 loc {values.start}
 stl -{w}
1
 {expression}
 lae format
 cal $printf
 asp {p+w}
 {"inl" if values.step == 1 else "del"} -{w}
 lol -{w}
 loc {values.stop}
 {"blt" if values.step == 1 else "bgt"} *1
 loc 42
 ret {w}
 end {w}
format
 rom '%d\\012\\000'
"""


def check(stage, model, work):
    w, p = map(int, model[-2:])
    bits = 8 * w
    env = dict(os.environ, ACKDIR=str(stage), UBSAN_OPTIONS="halt_on_error=1")
    # Check signed reductions too, with small values that cannot overflow.
    # Pass an explicit non-trapping descriptor without changing the SDK.
    descriptor = (stage / f"share/ack/ego/{model}.descr").read_text()
    relaxed = work / "unchecked.descr"
    relaxed.write_text(descriptor.replace("overflow_harmful = true", "overflow_harmful = false"))
    builds = runs = reductions = 0

    def probe(name, filename, source, expected, status=42, *, reduce=False, unchecked=False):
        nonlocal builds, runs, reductions
        runtime = ["-.c"] if filename.endswith(".e") else []
        (work / filename).write_text(source, encoding="ascii")
        for level in ([3, 4] if unchecked else range(5)):
            flags = ["-m" + model, *runtime, f"-O{level}", "-Q"]
            if unchecked:
                flags.append("-EGO-M" + str(relaxed))
            label = f"{name} {flags}"
            image = work / "test.out"
            image.unlink(missing_ok=True)
            build = subprocess.run([stage / "bin/ack", *flags, filename, "-o", image],
                                   cwd=work, env=env, capture_output=True, timeout=30)
            if build.returncode or b"runtime error:" in build.stderr or not image.is_file():
                raise ValueError(f"{label}: build failed {build}")
            builds += 1
            # Leave out-of-range distances to the guest. Only check compilation.
            if expected is not None:
                result = subprocess.run([stage / "lib/ack/em_int", image], cwd=work, env=env,
                                        capture_output=True, timeout=15)
                runs += 1
                if status == 1:
                    if result.returncode != 1 or b'trap "Integer overflow"' not in result.stderr:
                        raise ValueError(f"{label}: expected signed overflow, got {result}")
                elif (result.returncode, result.stdout, result.stderr) != (status, expected.encode(), b""):
                    raise ValueError(f"{label}: expected {expected!r} and exit {status}, got {result}")
            counts = re.findall(rb"^strength reductions:\s*(\d+)$", build.stderr, re.M)
            wanted = [b"1" if reduce else b"0"] if level >= 3 else []
            if counts != wanted:
                raise ValueError(f"{label}: expected {wanted} reductions, got {build.stderr!r}")
            reductions += counts == [b"1"]

    for suffix in ("c", "p", "mod"):
        filename = "mul." + suffix
        source = (FIXTURES / filename).read_text()
        for unchecked in (False, True):
            probe(filename, filename, source, "126\n", 126 if suffix == "c" else 0,
                  reduce=unchecked, unchecked=unchecked)

    # Vary both operand order and induction-variable sign. Distinguish the
    # outer factor (7) from the constant inside the expression (3 or 6).
    iv = f"lol -{w}"
    for name, expression, values in [
        ("7*(i+3)", f"loc 7\n {iv}\n loc 3\n adu {w}\n mlu {w}", [21, 28, 35, 42]),
        ("7*(6-i)", f"loc 7\n loc 6\n {iv}\n sbu {w}\n mlu {w}", [42, 35, 28, 21]),
        ("(i+3)*7", f"{iv}\n loc 3\n adu {w}\n loc 7\n mlu {w}", [21, 28, 35, 42]),
    ]:
        probe(name, "loop.e", loop(w, p, expression, range(4)),
              "".join(f"{x}\n" for x in values), reduce=True)

    # A signed subexpression can still trap inside an unsigned product.
    maximum = (1 << (bits - 1)) - 1
    mixed = f"loc 7\n {iv}\n loc {maximum}\n adi {w}\n mlu {w}"
    probe("checked inner sum", "loop.e", loop(w, p, mixed, range(2)), "", 1)

    # A wide LOC must not be read through its short union member. Compare
    # a reduced non-unit step with the unreduced wide step on EM44.
    if w == 4:
        for step in (3, 65537):
            source = loop(w, p, "lol -4\n loc 2\n slu 4\n loc 2\n sru 4",
                          range(2 * step, -step, -1))
            source = source.replace("del -4", f"lol -4\n loc {step}\n sbu 4\n stl -4")
            probe(f"step -{step}", "loop.e", source, f"{2 * step}\n{step}\n0\n", reduce=step == 3)

    for op in ("slu", "mlu", "sli", "mli"):
        signed = op.endswith("i")
        for distance in (bits - 2, bits - 1):
            factor = 1 << distance
            # Encode the high bit using the signed LOC immediate.
            operand = distance if op.startswith("s") else (factor if factor <= maximum else -factor)
            expression = f"{iv}\n loc {operand}\n {op} {w}\n loc {distance}\n sru {w}"
            name = f"{op} {operand}"
            if signed:
                # A final unused recurrence update must not trap. Extending
                # the loop by one real operation must still trap.
                last = 1 if distance == bits - 2 or op == "mli" else 0
                probe(name, "loop.e", loop(w, p, expression, range(last + 1)),
                      "0\n1\n" if last else "0\n")
                probe(name, "loop.e", loop(w, p, expression, range(last + 2)), "", 1)
            else:
                for values in (range(4), range(3, -1, -1)):
                    mask = (1 << (bits - distance)) - 1
                    probe(name, "loop.e", loop(w, p, expression, values),
                          "".join(f"{i & mask}\n" for i in values), reduce=True)
    probe("invalid distance", "loop.e", loop(w, p, f"{iv}\n loc {bits}\n slu {w}", range(4)), None)
    print(f"{model}: {builds} builds, {runs} executions, {reductions} confirmed strength reductions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", required=True, type=Path)
    staging = parser.parse_args().staging.resolve()
    for target in ("em22", "em24", "em44"):
        with tempfile.TemporaryDirectory() as tmp:
            check(staging, target, Path(tmp))
