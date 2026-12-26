#!/usr/bin/env python3
"""Check ACK's 64-bit integer stdio against a Python integer oracle on Linux ARM."""

import argparse
import difflib
import hashlib
import os
from pathlib import Path
import shlex
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / "lang/cem/libcc.ansi/core"


def vectors():
    near = [2**bits + delta for bits in (32, 53) for delta in (-1, 0, 1)]
    signed = [-(2**63), *(-n for n in reversed(near)), -1, 0, 1, *near, 2**63 - 1]
    unsigned = [0, 1, *near, 2**63 - 1, 2**63, 2**64 - 1]
    inputs, outputs = [], []
    for kind, values in (("I", signed), ("U", unsigned)):
        for n in values:
            inputs.append(f"{kind}{n}!\n")
            outputs.append(f"{kind}{n} {n % 2**64:016x}\n")
    return "".join(inputs).encode(), "".join(outputs).encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, default=ROOT / ".obj/staging")
    parser.add_argument("--runner", default="qemu-arm")
    args = parser.parse_args()
    staging = args.staging.resolve()
    ack = staging / "bin/ack"
    data, expected = vectors()
    with tempfile.TemporaryDirectory(prefix="ack-stdio64-") as tmp:
        work = Path(tmp)
        # Build the public wrappers too. Installed ARM wrappers use the
        # register-argument entry points, unlike a default application build.
        wrappers = [CORE / name for name in (
            "printf/printf.c", "printf/sprintf.c", "printf/vsnprintf.c", "scanf/sscanf.c"
        )]
        env = dict(os.environ, ACKDIR=str(staging))
        for opt in ([], ["-O6"]):
            for mode in (None, (1, 1), (1, 0), (0, 1), (0, 0)):
                flags, sources = [], []
                if mode is not None:
                    ll, fp = mode
                    flags = [f"-DACKCONF_WANT_STDIO_LONG_LONG={ll}", f"-DACKCONF_WANT_STDIO_FLOAT={fp}"]
                    sources = [*wrappers, CORE / "printf/doprnt.c", CORE / "scanf/doscan.c"]
                image = work / "stdio64"
                image.unlink(missing_ok=True)
                command = [ack, "-mlinuxarm", "-ansi", *opt, *flags, "-o", image,
                           ROOT / "tests/inttypes/stdio64.c", *sources]
                print("+", shlex.join(map(str, command)), flush=True)
                subprocess.run(command, cwd=work, env=env, check=True, timeout=90)
                print("image SHA-256", hashlib.sha256(image.read_bytes()).hexdigest(), flush=True)
                result = subprocess.run([*shlex.split(args.runner), image], cwd=work,
                                        input=data, capture_output=True, timeout=30)
                wanted = (expected if mode is None or mode[0] else b"") + b"stdio64 ok\n"
                if result.returncode or result.stderr or result.stdout != wanted:
                    diff = difflib.unified_diff(wanted.decode().splitlines(True),
                        result.stdout.decode(errors="replace").splitlines(True), "expected", "actual")
                    raise SystemExit(f"exit {result.returncode}, stderr {result.stderr!r}\n" + "".join(diff))
    print("Linux ARM stdio64 passed at default optimization and -O6")


if __name__ == "__main__":
    main()
