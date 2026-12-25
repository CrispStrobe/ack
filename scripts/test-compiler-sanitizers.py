#!/usr/bin/env python3
"""Build ACK host compiler tools with ASan+UBSan and exercise them end-to-end.

The ACK build itself compiles the target runtime libraries using the freshly
built host toolchain, so building with ACK_SANITIZE=1 immediately exercises
cpp.ansi, cemcom.ansi, em_opt, ego, ncg, top, as, led and aal under Address
and Undefined Behavior Sanitizers. This script then compiles and runs
additional C, Pascal, Modula-2 and ARM optimizer fixtures at multiple
optimization levels.
"""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run(cmd, env, cwd=ROOT):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--obj", type=Path, default=ROOT / ".obj/san",
                        help="Build object directory for sanitized host tools")
    parser.add_argument("--plats", default="em44 linuxarm atmega328p",
                        help="Space-separated platforms to build (default: 'em44 linuxarm atmega328p')")
    parser.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1),
                        help="Parallel Ninja jobs")
    parser.add_argument("--skip-build", action="store_true",
                        help="Reuse an existing sanitized staging directory")
    args = parser.parse_args()

    obj = args.obj.resolve()
    staging = obj / "staging"
    env = os.environ.copy()
    pydeps = str(ROOT / ".obj/python-deps")
    env["PYTHONPATH"] = pydeps + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    # Compiler stages rely on process exit for arena teardown; disable LeakSanitizer
    # while keeping full AddressSanitizer and UndefinedBehaviorSanitizer checks fatal.
    env["ASAN_OPTIONS"] = "detect_leaks=0:halt_on_error=1:abort_on_error=1"
    env["UBSAN_OPTIONS"] = "print_stacktrace=1:halt_on_error=1"
    env["ACK_ARM_TOP_VERIFY"] = "1"
    env["ACK_AVR_MCG_VERIFY"] = "1"
    env["ACK_MCG_VERIFY"] = "1"

    make = shutil.which("gmake") or shutil.which("make")
    if not make:
        raise RuntimeError("GNU Make is required")

    if not args.skip_build:
        run([
            make,
            "ACK_SANITIZE=1",
            f"OBJ={obj}",
            f"PLATS={args.plats}",
            f"NINJA=ninja -j{args.jobs}",
            "AB_SANDBOX=no",
            "+compiler",
            "+em-interpreter",
            "mach/i51/+be",
            "mach/avr/+mcg",
            "mach/thumb/+mcg",
        ], env=env)

    ack = staging / "bin" / "ack"
    em_int = staging / "lib" / "ack" / "em_int"
    work = obj / "san-work"
    work.mkdir(parents=True, exist_ok=True)
    run_env = env | {"ACKDIR": str(staging)}
    plats = set(args.plats.split())

    # Exercise C, Pascal, and Modula-2 across optimization levels on EM44.
    for opt in ("-O0", "-O1", "-O2", "-O3", "-O4", "-O6"):
        out = work / f"smoke_{opt.lstrip('-')}.out"
        run([ack, "-mem44", opt, ROOT / "examples/brickwright/smoke.c", "-o", out], env=run_env, cwd=work)
        res = subprocess.run([str(em_int), str(out)], capture_output=True, text=True, env=run_env, check=True)
        if "ACK smoke ok" not in res.stdout:
            raise RuntimeError(f"unexpected EM44 output at {opt}: {res.stdout!r}")

    for lang_src, stem in (("tests/ego/mul.p", "pascal"), ("tests/ego/mul.mod", "modula")):
        out = work / f"{stem}.out"
        run([ack, "-mem44", "-O2", ROOT / lang_src, "-o", out], env=run_env, cwd=work)
        res = subprocess.run([str(em_int), str(out)], capture_output=True, text=True, env=run_env, check=True)
        if "126" not in res.stdout:
            raise RuntimeError(f"unexpected {stem} output: {res.stdout!r}")

    # Exercise EM interpreter signed left shift on negative operands (SLI UB regression).
    shift_src = work / "negshift.c"
    shift_src.write_text(
        "#include <stdio.h>\n"
        "static int shl(int x, int n) { return x << n; }\n"
        "int main(void) { printf(\"%d\\n\", shl(-1, 3) + shl(-7, 2)); return 0; }\n",
        encoding="utf-8",
    )
    shift_out = work / "negshift.out"
    run([ack, "-mem44", "-O1", shift_src, "-o", shift_out], env=run_env, cwd=work)
    res = subprocess.run([str(em_int), str(shift_out)], capture_output=True, text=True, env=run_env, check=True)
    if res.stdout.strip() != "-36":
        raise RuntimeError(f"unexpected EM44 negshift output: {res.stdout!r}")

    # Exercise read_em (reade.c / readk.c) initial float constant and 256/300/512-byte
    # string/identifier boundary growth under ASan+UBSan.
    em_encode = staging / "lib" / "ack" / "em_encode"
    em_decode = staging / "lib" / "ack" / "em_decode"
    if em_encode.is_file() and em_decode.is_file():
        s300, s256, s512 = "A" * 300, "B" * 256, "C" * 512
        id256, id512 = "I" * 256, "J" * 512
        for stem, src_text, needles in (
            ("readem_f8", " mes 2,4,4\n con 1.25F8\n", ("1.25F8",)),
            (
                "readem_long",
                f" mes 2,4,4\n con '{s300}'\n con '{s256}'\n con '{s512}'\n"
                f' con "{s256}"\n con "{s512}"\n'
                f" exa {id256}\n{id256}\n con 1\n"
                f" exa {id512}\n{id512}\n con 2\n",
                (s300, s256, s512, id256, id512),
            ),
        ):
            e_in = work / f"{stem}.e"
            k_mid = work / f"{stem}.k"
            e_in.write_text(src_text, encoding="utf-8")
            enc_res = subprocess.run([str(em_encode), str(e_in)], capture_output=True, env=run_env, check=True)
            k_mid.write_bytes(enc_res.stdout)
            dec_res = subprocess.run([str(em_decode), str(k_mid)], capture_output=True, text=True, env=run_env, check=True)
            for needle in needles:
                if needle not in dec_res.stdout:
                    raise RuntimeError(f"missing {needle[:20]!r} in {stem} decode output")

    # Stress em_opt/em_opt2, ego, ncg/top, and mcg with generated C programs.
    gen_py = ROOT / "tests/random-c/generate.py"
    gen_inc = ROOT / "tests/random-c"
    for seed in (1, 2, 3):
        cfile = work / f"rand_{seed}.c"
        gen = subprocess.run([sys.executable, str(gen_py), str(seed)],
                             capture_output=True, text=True, check=True)
        cfile.write_text(gen.stdout, encoding="utf-8")
        if "linuxarm" in plats:
            for opt in ("-O2", "-O4"):
                run([ack, "-mlinuxarm", opt, f"-I{gen_inc}", "-c", cfile,
                     "-o", work / f"rand_{seed}_arm_{opt.lstrip('-')}.o"],
                    env=run_env, cwd=work)
                run([ack, "-mlinuxarm", opt, "-fregister-arguments", f"-I{gen_inc}", "-c", cfile,
                     "-o", work / f"rand_{seed}_arm_r_{opt.lstrip('-')}.o"],
                    env=run_env, cwd=work)
        if "atmega328p" in plats:
            run([ack, "-matmega328p", "-O2", f"-I{gen_inc}", "-c", cfile,
                 "-o", work / f"rand_{seed}_avr.o"],
                env=run_env, cwd=work)

    # Exercise ARM codegen and whole-function optimizer under ASan+UBSan + verifier.
    if "linuxarm" in plats and shutil.which("qemu-arm"):
        run([
            sys.executable,
            ROOT / "mach/arm/tests/run.py",
            "--ack", ack,
            "--runner", "qemu-arm",
        ], env=run_env)

    print("Compiler ASan/UBSan checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
