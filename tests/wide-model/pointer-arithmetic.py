#!/usr/bin/env python3
"""Run the shared ADP/ADS/SBS handlers with 4/8 slots, without admitting an image."""

import argparse
import os
from pathlib import Path
import shlex
import subprocess

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "util/int"
VALUES = (
    "adp-mapped", "ads8-carry", "ads8-negative", "ads8-wrap", "ads4-positive",
    "ads4-negative", "sbs8-positive", "sbs8-negative", "sbs8-max", "sbs8-min",
    "sbs4-max", "sbs4-min",
)
OVERFLOW = (f"sbs{width}-{sign}-overflow" for width in (4, 8)
            for sign in ("positive", "negative"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--obj", default=".obj/w2", type=Path)
    parser.add_argument("--workdir", default=".obj/pointer-arithmetic", type=Path)
    parser.add_argument("--cc", default=os.environ.get("HOSTCC", "cc"))
    parser.add_argument("--sanitize", action="store_true")
    args = parser.parse_args()
    obj = args.obj.resolve()
    work = args.workdir.resolve()
    includes = [obj / name for name in (
        "h/+h_hdr", "modules/src/em_data/+em_data_hdr", "util/int/+warn_h",
    )]
    archives = [obj / name for name in (
        "util/int/+interpreter_lib/interpreter.a",
        "modules/src/em_data/+em_data_lib/em_data.a",
        "modules/src/em_hostio/+em_hostio_lib/em_hostio.a",
    )]
    missing = [str(path) for path in includes + archives if not path.exists()]
    if missing:
        print("SKIP missing build artifacts: " + ", ".join(missing))
        return 77
    work.mkdir(parents=True, exist_ok=True)
    binary = work / "pointer-arithmetic"
    cc = shlex.split(args.cc)
    if args.sanitize:
        cc += ["-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all"]
    subprocess.run(cc + [f"-I{path}" for path in [SOURCE] + includes]
                   + [str(Path(__file__).with_suffix(".c")), str(SOURCE / "do_ptrar.c"),
                      str(SOURCE / "stack.c")]
                   + [str(path) for path in archives] + ["-lm", "-o", str(binary)],
                   cwd=ROOT, check=True)
    env = dict(os.environ)
    env.setdefault("ASAN_OPTIONS", "detect_leaks=0")
    checks = [(value, 0, "") for value in VALUES]
    checks += [(value, 1, 'trap "Integer overflow"') for value in OVERFLOW]
    passed = 0
    for name, status, diagnostic in checks:
        result = subprocess.run([binary, name], cwd=work, env=env,
                                capture_output=True, text=True, timeout=10)
        if result.returncode == 77:
            print("SKIP " + result.stderr.strip())
            return 77
        ok = result.returncode == status and not result.stdout and (
            diagnostic in result.stderr if diagnostic else not result.stderr)
        print(f"{'PASS' if ok else 'FAIL'} {name}: "
              f"exit {result.returncode}, stdout {result.stdout!r}, stderr {result.stderr!r}")
        passed += ok
    print(f"{passed}/{len(checks)} pointer arithmetic checks passed")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())