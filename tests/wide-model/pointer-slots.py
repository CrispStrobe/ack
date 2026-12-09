#!/usr/bin/env python3
"""Check LE pointer slots and real narrow VM callers (requires a built util/int)."""

import argparse
import os
from pathlib import Path
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT / "util/int"
WITNESS = Path(__file__).with_suffix(".c")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--obj", default=".obj/w2", type=Path)
    parser.add_argument("--workdir", default=".obj/pointer-slots/check", type=Path)
    parser.add_argument("--cc", default=os.environ.get("HOSTCC", "cc"))
    parser.add_argument("--sanitize", action="store_true")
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

    def compile_witness(out, first_include):
        # Compile the two real callers here, not just the harness, so the
        # focused sanitizer run instruments their mapping and byte access.
        subprocess.run(cc + [f"-I{p}" for p in [first_include, SOURCES] + includes]
                       + [WITNESS, SOURCES / "stack.c", SOURCES / "data.c"]
                       + archives + ["-lm", "-o", out], check=True, cwd=ROOT)

    def run(exe, *args):
        return subprocess.run([exe, *args], capture_output=True, text=True,
                              cwd=work, env=env, timeout=30)

    def require(ok, name, result):
        if not ok:
            sys.exit(f"FAIL {name}: exit {result.returncode}\n{result.stdout}{result.stderr}")
        print(f"PASS {name}")

    witness = work / "pointer-slots"
    compile_witness(witness, SOURCES)
    result = run(witness)
    expected = {"Destroying contents of Return Status Block", "Destroying contents of ROM (at or near loc 0)"}
    warnings = result.stderr.splitlines()
    require(result.returncode == 0 and not result.stdout and len(warnings) == len(expected)
            and all(sum(message in line for line in warnings) == 1 for message in expected),
            "literal bytes, narrowing, stride, tags and protection (2/2, 2/4, 4/4)", result)
    for segment in ("stack", "data"):
        for access in ("load", "store"):
            name = f"{segment}-{access}-short"
            result = run(witness, name)
            require(result.returncode == 1 and not result.stdout
                    and 'trap "Addressing non existent memory" not caught' in result.stderr
                    and "Sanitizer" not in result.stderr and "runtime error:" not in result.stderr,
                    name, result)

    # Mutate only the codec compiled into the direct test, not the VM sources.
    # Separate encode/decode controls must fail the corresponding byte oracle.
    header = (SOURCES / "ptrslot.h").read_text()
    for name, old, new, expected_failure in (
        ("wrong-order-load", "bits |= (uint64_t)base[index] << (8 * i);",
         "bits |= (uint64_t)base[index] << (8 * (width - 1 - i));", "codec/load literal bytes"),
        ("wrong-order-store", "base[index] = (unsigned char)(bits >> (8 * i));",
         "base[index] = (unsigned char)(bits >> (8 * (width - 1 - i)));",
         "codec/store literal bytes and sentinels"),
        ("low-half-load", "*value = bits;", "*value = width == 8 ? (uint32_t)bits : bits;",
         "codec/load literal bytes"),
        ("low-half-store", "base[index] = (unsigned char)(bits >> (8 * i));",
         "base[index] = i < 4 ? (unsigned char)(bits >> (8 * i)) : 0;",
         "codec/store literal bytes and sentinels"),
    ):
        if header.count(old) != 1:
            sys.exit(f"FAIL {name}: expected exactly one mutation site")
        mutant = work / name
        mutant.mkdir(exist_ok=True)
        (mutant / "ptrslot.h").write_text(header.replace(old, new))
        exe = mutant / "pointer-slots"
        compile_witness(exe, mutant)
        result = run(exe, "codec")
        require(result.returncode == 1 and not result.stdout and result.stderr.splitlines()
                and set(result.stderr.splitlines()) == {"FAIL " + expected_failure}, name, result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
