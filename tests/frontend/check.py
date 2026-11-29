#!/usr/bin/env python3
"""Check C, Pascal, and BASIC frontend regressions on an IEEE Linux target."""

import argparse
import os
from pathlib import Path
import shlex
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]


def run(command, **kwargs):
    print("+ " + shlex.join(map(str, command)), flush=True)
    return subprocess.run(list(map(str, command)), text=True, capture_output=True,
                          timeout=60, **kwargs)


def require_success(result):
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ack", type=Path, required=True)
    parser.add_argument("--platform", choices=("linux386", "linux68k"), required=True)
    parser.add_argument("--runner", required=True, help="e.g. qemu-i386 or qemu-m68k")
    args = parser.parse_args()
    ack = args.ack.resolve()
    env = dict(os.environ, ACKDIR=str(ack.parent.parent))
    compiler = [ack, "-m" + args.platform]
    count = 0
    with tempfile.TemporaryDirectory(prefix="ack-frontend-") as tmp:
        tmp = Path(tmp)
        cases = [
            (ROOT / "tests/frontend/runtime.c", ["-ansi"], "ACK frontend regressions ok"),
            (ROOT / "lang/basic/test/test36.bas", [], "ACK integer FOR ok"),
            (ROOT / "lang/basic/test/test37.bas", [], "ACK floating FOR ok"),
            (ROOT / "tests/frontend/sets.p", [], "ACK Pascal sets ok"),
        ]
        for flags in ([], ["-O6"]):
            for source, language, expected in cases:
                binary = tmp / (source.stem + ("-O6" if flags else "-O0"))
                # ACK retains a normal object before linking; keep it with
                # this test's executable, not in the source checkout.
                require_success(run(compiler + language + flags + ["-o", binary, source], env=env, cwd=tmp))
                result = run(shlex.split(args.runner) + [binary], env=env, cwd=tmp)
                require_success(result)
                if result.stdout.strip() != expected:
                    raise RuntimeError("unexpected output: " + repr(result.stdout) + result.stderr)
                count += 1

        # Until IEEE specials have a constant representation, reject these
        # initializers instead of emitting silently incorrect values.
        for expression in ("0.0 / 0.0", "1.0 / 0.0", "NAN", "INFINITY"):
            source = tmp / "static-special.c"
            source.write_text("#include <math.h>\ndouble value = " + expression + ";\n")
            result = run(compiler + ["-ansi", "-c", "-o", tmp / "static-special.o", source], env=env, cwd=tmp)
            if result.returncode == 0 or "illegal initialization" not in result.stderr:
                raise RuntimeError("missing static-special diagnostic: " + result.stdout + result.stderr)
            count += 1

        # Invalid Pascal set element types must be diagnosed without crashing
        # em_pc, including an error-typed expression and either range endpoint.
        bad_sets = [
            ("real-first", "[0.0, 10.0]", "illegal base type of set"),
            ("real-single", "[0.0]", "illegal base type of set"),
            ("real-range", "[0.0..10.0]", "illegal base type of set"),
            ("real-later", "['a', 0.0]", "set element has incompatible type"),
            ("real-upper", "['a'..10.0]", "set element has incompatible type"),
            ("string-first", "['ab']", "illegal base type of set"),
            ("nil-first", "[nil]", "illegal base type of set"),
            ("unknown-first", "[missing]", "not declared"),
        ]
        for name, expression, diagnostic in bad_sets:
            bad_set = tmp / ("bad-set-" + name + ".p")
            bad_set.write_text("program p(output); var s: set of char; begin s := "
                               + expression + " end.\n")
            result = run(compiler + ["-c", "-o", tmp / (name + ".o"), bad_set], env=env, cwd=tmp)
            crashed = (result.returncode < 0 or "died with signal" in result.stderr
                       or "segmentation fault" in result.stderr.lower())
            if result.returncode == 0 or crashed or diagnostic not in result.stderr:
                raise RuntimeError("unexpected " + name + " result: "
                                   + result.stdout + result.stderr)
            count += 1

    print(str(count) + " C/Pascal/BASIC frontend checks passed on " + args.platform)


if __name__ == "__main__":
    main()
