#!/usr/bin/env python3
"""Exercise compact EMVM wrapping arithmetic and the opt-in EGO profile."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
# Use the same checked SIM 0 loops as the full interpreter regression.
loop = runpy.run_path(str(ROOT / "scripts/test-ego-strength-reduction.py"))["loop"]


def instrument(work):
    """Build a second compact runner with GCC coverage and fatal UB checks."""
    src = ROOT / "util/emvm"
    subprocess.run([sys.executable, src / "gen_optab.py", ROOT / "etc/ip_spec.t",
                    ROOT / "h/em_table", work / "optab.h"], check=True)
    flags = ["gcc", "-I.", "-O0", "--coverage", "-fsanitize=undefined",
             "-fno-sanitize-recover=all"]
    subprocess.run([*flags, "-c", src / "emvm.c", "-o", "emvm.o"], cwd=work, check=True)
    subprocess.run([*flags, src / "host.c", "emvm.o", "-o", "count"], cwd=work, check=True)
    return work / "count"


def dispatches(work):
    lines = subprocess.check_output(["gcov", "-t", "emvm.o"], cwd=work, text=True)
    count, = re.findall(r"^\s*(\d+)\*?:\s*\d+:\s*step\(\);\s*$", lines, re.M)
    return int(count)


def check(stage, emvm, work, profile, sweep):
    env = dict(os.environ, ACKDIR=str(stage), UBSAN_OPTIONS="halt_on_error=1")
    runners = [emvm]
    if profile:
        runners.append(instrument(work))
    builds = reductions = 0

    def probe(name, filename, source, status, stdout=b"", *, runtime=False,
              default=0, opt_in=1, trap=False, measurements=None):
        nonlocal builds, reductions
        (work / filename).write_text(source, encoding="ascii")
        steps = []
        # Runtime probes use the original instructions, without constant folding.
        variants = [(0, False)]
        if not runtime:
            if measurements is not None:
                variants = []
            variants.extend([(3, False), (3, True), (4, False), (4, True)])
        for level, opt in variants:
            flags = ["-memvm", f"-O{level}", "-Q"]
            if filename.endswith(".e") and not runtime:
                flags.append("-.c")
            if opt:
                flags.append("-EGO-M" + str(stage / "share/ack/ego/emvm.descr"))
            image = work / "test.out"
            image.unlink(missing_ok=True)
            label = f"{name} {flags}"
            build = subprocess.run([stage / "bin/ack", *flags, filename, "-o", image],
                                   cwd=work, env=env, capture_output=True, timeout=30)
            if build.returncode or b"runtime error:" in build.stderr or not image.is_file():
                raise ValueError(f"{label}: build failed {build}")
            counts = re.findall(rb"^strength reductions:\s*(\d+)$", build.stderr, re.M)
            wanted = [opt_in if opt else default] if level else []
            if list(map(int, counts)) != wanted:
                raise ValueError(f"{label}: expected {wanted} reductions, got {build.stderr!r}")
            builds += 1
            reductions += sum(wanted)
            (work / "emvm.gcda").unlink(missing_ok=True)
            for runner in runners:
                result = subprocess.run([runner, image], cwd=work, env=env,
                                        capture_output=True, timeout=15)
                err = result.stderr
                if ((result.returncode, result.stdout) != (status, stdout) or
                        (not re.fullmatch(rb"emvm: trap 6 at pc \d+, op \d+\n", err) if trap else err)):
                    raise ValueError(f"{label}: expected exit {status}, stdout {stdout!r}, got {result}")
            if measurements is not None:
                data = image.read_bytes()
                measurements.append(dict(level=level, optIn=opt, dispatches=dispatches(work),
                                         bytes=len(data), imageSha256=hashlib.sha256(data).hexdigest()))
            elif level == 3 and profile and not filename.endswith(".e"):
                steps.append(dispatches(work))
                print(f"{name} -O3 {'emvm' if opt else 'default'}: "
                      f"{steps[-1]} dispatches, {image.stat().st_size} bytes")
        if profile and name == "affine.c" and steps[1] >= steps[0]:
            raise ValueError(f"{name}: no dispatch reduction {steps}")

    if sweep:
        rows = []
        for src in ("tests/emvm/affine.c", "tests/ego/mul.c", "tests/ego/mul.p", "tests/ego/mul.mod"):
            path = ROOT / src
            affine = path.name == "affine.c"
            c = path.suffix == ".c"
            text = path.read_text()
            before = "i < 50" if affine else "i < 4" if c else "i = 4"
            if text.count(before) != 1:
                raise ValueError(f"{src}: expected a single loop bound {before}")
            for n in (1, 2, 3, 4, 5, 6, 7, 8, 10, 16, 32, 50, 64):
                source = text.replace(before, ("i < " if c else "i = ") + str(n))
                total = sum((i + 3) * (63 if affine else 7) for i in range(n))
                results = []
                probe(f"{src} n={n}", path.name, source, total & 255 if c else 0,
                      b"" if affine else f"{total}\n".encode(), measurements=results)
                rows.append(dict(source=src, iterations=n, measurements=results))
        sweep.parent.mkdir(parents=True, exist_ok=True)
        sweep.write_text(json.dumps(rows, indent=2) + "\n")
        print(f"emvm sweep: {builds} builds, {builds * len(runners)} executions, "
              f"{reductions} confirmed strength reductions")
        return

    # Normal returns and MON 1 use the low exit byte. A value of 262 must
    # not alias the genuine divide-by-zero trap exercised below.
    for code in (-1, 255, 256, 262, 294, 512, 513, 514, 32767):
        for mode, end in (("return", ""), ("exit", " loc 1\n mon\n loc 99\n")):
            source = (f" mes 2,2,2\n exp $_m_a_i_n\n pro $_m_a_i_n,0\n loc {code}\n"
                      f"{end} ret 2\n end 0\n")
            probe(f"{mode} {code}", "status.e", source, code & 255, runtime=True)

    # Double-word arithmetic never qualifies for word strength reduction.
    # Check the 32-bit VM operations themselves, including the C division edge.
    low, high = -(1 << 31), (1 << 31) - 1
    for op, x, y, expected in [
        ("adi", high, 1, low), ("sbi", low, 1, high), ("mli", high, 2, -2),
        ("ngi", low, None, low), ("dvi", low, -1, low), ("rmi", low, -1, 0),
        ("dvi", 37, -1, -37), ("rmi", 37, -1, 0),
        ("dvi", 37, 0, None), ("rmi", 37, 0, None),
    ]:
        source = f" mes 2,2,2\n exp $_m_a_i_n\n pro $_m_a_i_n,0\n loc 0\n sim\n ldc {x}\n"
        if y is not None:
            source += f" ldc {y}\n"
        source += (f" {op} 4\n ldc {expected or 0}\n cmu 4\n zne *1\n"
                   " loc 42\n ret 2\n1\n loc 11\n ret 2\n end 0\n")
        probe(f"{op} {x} {y}", "double.e", source, 2 if y == 0 else 42,
              runtime=True, trap=y == 0)

    for suffix in ("c", "p", "mod"):
        filename = "mul." + suffix
        probe(filename, filename, (ROOT / "tests/ego" / filename).read_text(),
              126 if suffix == "c" else 0, b"126\n")
    probe("affine.c", "affine.c", (ROOT / "tests/emvm/affine.c").read_text(),
          sum(63 * (i + 3) for i in range(50)) & 255)

    # Compare every printed word with the independent modular result.
    for expr, value, default, opt_in in [
        ("lol -2\n loc 16384\n mli 2", lambda i: i * 16384, 0, 1),
        ("lol -2\n loc 15\n sli 2", lambda i: i << 15, 0, 1),
        ("lol -2\n loc 15\n slu 2", lambda i: i << 15, 1, 1),
        ("lol -2\n loc 16\n sli 2", lambda i: i << 16, 0, 0),
        ("loc 7\n lol -2\n loc 32767\n adi 2\n mlu 2", lambda i: 7 * (32767 + i), 0, 1),
        ("loc -32768\n lol -2\n sbi 2\n loc 7\n mli 2", lambda i: (-32768 - i) * 7, 0, 1),
        ("lol -2\n ngi 2\n loc -16383\n mli 2", lambda i: -i * -16383, 0, 1),
    ]:
        for values in (range(4), range(3, -1, -1)):
            expected = "".join(f"{(value(i) + 32768) % 65536 - 32768}\n" for i in values)
            probe(f"{expr} {values}", "loop.e", loop(2, 2, expr, values), 42,
                  expected.encode(), default=default, opt_in=opt_in)
    print(f"emvm: {builds} builds, {builds * len(runners)} executions, "
          f"{reductions} confirmed strength reductions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", required=True, type=Path)
    parser.add_argument("--emvm", required=True, type=Path)
    parser.add_argument("--profile", action="store_true", help="repeat under GCC UBSan and gcov")
    parser.add_argument("--sweep", type=Path, metavar="JSON",
                        help="run the loop-length sweep instead of the regression, recording counts and hashes")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        check(args.staging.resolve(), args.emvm.resolve(), Path(tmp), args.profile or args.sweep, args.sweep)
