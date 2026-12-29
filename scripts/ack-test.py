#!/usr/bin/env python3
"""Unified local test runner mirroring ACK CI verification tiers.

Examples:
    python3 scripts/ack-test.py --list
    python3 scripts/ack-test.py --suite quick
    python3 scripts/ack-test.py --suite arm
    python3 scripts/ack-test.py --suite wasm
    python3 scripts/ack-test.py --suite sanitize
"""

import argparse
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]


def suite_commands(staging: Path, output: Path):
    ack = staging / "bin" / "ack"
    py = sys.executable
    node = shutil.which("node") or "node"

    def arm(output_name, *flags):
        return [py, "mach/arm/tests/run.py", "--ack", str(ack), "--runner", "qemu-arm",
                "--output", str(output / output_name), *flags]

    def random_arm(first, count, *flags):
        return [py, "scripts/test-random-c.py", "--staging", str(staging),
                "--platform", "linuxarm", "--first", str(first), "--count", str(count),
                "--output", str(output / ("random-c-arm-r" if flags else "random-c-arm")), *flags]

    return {
        "controls": [
            ("Qualification negative controls", [py, "tests/targets/test_qualification.py"]),
            ("Random C controls", [py, "tests/random-c/test_runner.py"]),
            ("Build inputs", [py, "tests/test-build-inputs.py"]),
        ],
        "quick": [
            ("Wasm target catalog check", [py, "scripts/generate-target-data-models.py", "--check"]),
            ("Driver per-input language selection", [py, "scripts/test-driver-language.py", "--staging", str(staging)]),
            ("Modula-2 warning locations", [py, "scripts/test-m2-warning-location.py", "--staging", str(staging)]),
            ("Pascal extensions", [py, "scripts/test-pascal-extensions.py", "--staging", str(staging)]),
            ("C function-pointer initializer offsets", [py, "scripts/test-c-function-pointer-init.py", "--staging", str(staging)]),
            ("Pascal malloc/free runtime names", [py, "scripts/test-pascal-runtime-name-conflict.py", "--staging", str(staging)]),
            ("Target qualification kit (em44/em22)", [
                py, "tests/targets/run.py", "--staging", str(staging),
                "--platform", "em44", "--platform", "em22",
                "--output", str(output / "target-kit-quick"),
            ]),
        ],
        "arm": [
            ("ARM codegen and optimizer", arm("arm-tests")),
            ("ARM register arguments", arm("arm-tests-r", "--flag=-fregister-arguments")),
        ],
        "arm-random": [
            ("ARM random C", random_arm(1, 12)),
            ("ARM random C register arguments", random_arm(21, 6, "--flag=-fregister-arguments")),
        ],
        "cortex-m": [
            ("Thumb assembly and relocations", [py, "tests/mach-thumb/run-tests.py", "."]),
            ("Reset vectors", [py, "tests/cortex-m/test-vectors.py"]),
            *[(board, [py, f"tests/{board}/run-tests.py", "."])
              for board in ("stm32f4", "microbit1", "stm32f1", "stm32f2")],
            ("Microbit random C", [py, "scripts/test-random-c.py", "--staging", str(staging),
             "--platform", "microbit1", "--count", "5", "--output", str(output / "random-c-m0")]),
            # No Pascal, Modula-2, ARM register ABI or signals. The offsets
            # fixture needs more memory than the board provides.
            ("Microbit programs", [py, "mach/arm/tests/run.py", "--ack", str(ack),
             "--platform", "microbit1", "--runner", shlex.join([str(ROOT / "tests/cortex-m/qemu-run.sh"), "microbit"]),
             "--skip", "hellop,hello-m2,m2openarray,args,signals,offsets",
             "--output", str(output / "arm-m0")]),
        ],
        "linux-programs": [
            (target, [py, "mach/arm/tests/run.py", "--ack", str(ack), "--platform", target,
                      "--runner", runner, "--output", str(output / target), *options])
            for target, runner, options in (
                # x87 double rounding and fixtures that assume little-endian layout.
                ("linux386", "qemu-i386", ["--skip", "floats"]),
                ("linux68k", "qemu-m68k", ["--skip", "floats,globals,known"]),
                ("linuxmips", "qemu-mipsel", ["--no-long-long"]),
                ("linuxppc", "qemu-ppc", ["--no-long-long"]),
            )
        ],
        "ncg": [
            ("Compile register controls", [*shlex.split(os.environ.get("CC", "cc")),
             "-Wall", "-Wextra", "-Werror", "tests/ncg/registers.c", "-o", str(output / "registers")]),
            ("Register table and stale load controls", [str(output / "registers")]),
            ("Compare verified ARM and PowerPC stores",
             [py, "tests/ncg/stores.py", str(ack), str(output)]),
            ("Shared register and conversion regressions",
             arm("ncg-tests", "--only", "stale,stale8,overlap,square,aliases")),
            *[(f"{target} register table and instruction selection",
               [str(ack), "-m" + target, "-O3", "-c.s", "mach/arm/tests/overlap.c",
                "-o", str(output / (target + ".s"))])
              for target in ("linux386", "linux68k", "linuxppc")],
        ],
        "fortran-warnings": [
            ("Fortran integer constants and labels", [py, "scripts/test-fortran-integers.py", str(staging / "lib/ack/f2c")]),
            ("Fortran frontend warning baseline", [py, "scripts/check-fortran-warnings.py",
                                                    "--database", str(staging.parent / "compile_commands.json")]),
        ],
        "avr": [
            ("ATmega328P driver probe", ["sh", "plat/atmega328p/probe-driver.sh"]),
            ("ATmega328P SDK tests", ["sh", "tests/atmega328p/run-sdk.sh"]),
        ],
        "wasm": [
            ("Wasm build inventory", [py, "tests/wasm/build.py"]),
            ("Wasm data model metadata", [py, "tests/wasm/data_model.py"]),
            ("Wasm data model package contract", [py, "tests/wasm/data_model_package.py"]),
            ("Wasm target data model sync", [py, "scripts/generate-target-data-models.py", "--check"]),
            ("Wasm EM library rebuild check", [py, "tests/wasm/em-library-rebuild.py"]),
            ("Wasm i51 output contract", [py, "tests/wasm/i51-output.py"]),
            ("Wasm runtime archive order", [py, "tests/wasm/runtime-archive-order.py"]),
            ("Wasm targets contract", [node, "tests/wasm/targets.mjs"]),
            ("Wasm data-models contract", [node, "tests/wasm/data-models.mjs"]),
            ("Wasm requests contract", [node, "tests/wasm/requests.mjs"]),
            ("EM64 typed file records", [node, "tests/wasm/em64-records.mjs"]),
            ("Wasm external-EM requests contract", [node, "tests/wasm/external-em-requests.mjs"]),
            ("Wasm offline contract", [node, "tests/wasm/offline-contract.mjs"]),
            ("Wasm TypeScript declaration contract", [node, "tests/wasm/types-contract.mjs"]),
        ],
        "sanitize": [
            ("Compiler host ASan/UBSan check", [py, "scripts/test-compiler-sanitizers.py"]),
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, default=ROOT / ".obj/staging",
                        help="ACK staging directory (default: .obj/staging)")
    parser.add_argument("--output", type=Path, default=ROOT / ".obj/ack-test",
                        help="Directory for test artifacts")
    parser.add_argument("--suite", action="append", dest="suites",
                        help="Suite to run (repeatable); use --list to see choices")
    parser.add_argument("--list", action="store_true", help="List available suites and steps")
    parser.add_argument("--keep-going", action="store_true",
                        help="Run remaining steps after a failure")
    args = parser.parse_args()

    suites = suite_commands(args.staging.resolve(), args.output.resolve())
    if args.list:
        for name, steps in suites.items():
            print(f"{name} ({len(steps)} steps):")
            for label, _ in steps:
                print(f"  - {label}")
        return 0

    selected = args.suites or ["quick"]
    unknown = [s for s in selected if s not in suites]
    if unknown:
        parser.error(f"unknown suite(s): {', '.join(unknown)} (use --list)")

    env = os.environ.copy()
    pydeps = str(ROOT / ".obj/python-deps")
    env["PYTHONPATH"] = pydeps + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    args.output.mkdir(parents=True, exist_ok=True)
    env["ACKDIR"] = str(args.staging.resolve())
    env.setdefault("OBJ", str(args.staging.resolve().parent))
    env["ACKMATRIX_OBJ"] = str(args.staging.resolve().parent)
    env["ACKMATRIX_STAGING"] = str(args.staging.resolve())
    env.setdefault("AVR8JS_DIR", str(ROOT / ".obj/avrjs"))
    env.setdefault("ACK_ARM_TOP_VERIFY", "1")
    env.setdefault("ACK_AVR_MCG_VERIFY", "1")
    env.setdefault("ACK_MCG_VERIFY", "1")
    env.setdefault("ACK_NCG_VERIFY", "1")

    failures = []
    started = time.monotonic()
    for suite in selected:
        print(f"=== suite: {suite} ===", flush=True)
        for label, cmd in suites[suite]:
            step_start = time.monotonic()
            print(f"--> {label}", flush=True)
            res = subprocess.run(cmd, cwd=ROOT, env=env)
            elapsed = time.monotonic() - step_start
            if res.returncode != 0:
                print(f"FAIL ({res.returncode}, {elapsed:.1f}s): {label}", file=sys.stderr, flush=True)
                failures.append((suite, label, res.returncode))
                if not args.keep_going:
                    return res.returncode
            else:
                print(f"PASS ({elapsed:.1f}s): {label}", flush=True)

    total = time.monotonic() - started
    if failures:
        print(f"\n{len(failures)} step(s) failed in {total:.1f}s:", file=sys.stderr)
        for suite, label, rc in failures:
            print(f"  - [{suite}] {label} (exit {rc})", file=sys.stderr)
        return 1
    print(f"\nAll selected suites passed in {total:.1f}s.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
