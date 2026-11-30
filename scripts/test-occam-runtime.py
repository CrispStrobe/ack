#!/usr/bin/env python3
"""Compile and execute the restored Occam route on Linux/i386."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(command, *, env=None, data=None, timeout=30):
    result = subprocess.run(command, cwd=ROOT, env=env, input=data,
                            capture_output=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"{command!r} exited {result.returncode}:\n"
                           + result.stderr.decode(errors="replace"))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=ROOT / ".obj/occam-runtime")
    parser.add_argument("--qemu-i386", default="qemu-i386")
    args = parser.parse_args()
    staging, output = args.staging.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, ACKDIR=str(staging))
    qemu = shutil.which(args.qemu_i386)
    if qemu is None:
        raise RuntimeError(f"missing emulator: {args.qemu_i386}")
    cases = [
        ("hello", "tests/occam/hello.ocm", b"", b"ACK\n"),
        ("use_prnt", "lang/occam/test/use_prnt.ocm", b"",
         b"philosopher 2048 eats ice\nphil.                65536 also\n"
         b"10 times 10 makes 100\n"),
        ("copy", "lang/occam/test/copy.ocm", b"Occam channels\n\x00\xff",
         b"Occam channels\n\x00\xff"),
    ]
    results = []
    for opt in (0, 1):
        for name, source, data, expected in cases:
            binary = output / f"{name}-O{opt}.exe"
            compile_result = run([str(staging / "bin/ack"), "-mlinux386",
                                  f"-O{opt}", "-o", str(binary), source], env=env)
            actual = run([qemu, str(binary)], data=data)
            if actual.stdout != expected or actual.stderr:
                raise RuntimeError(f"{name}/O{opt}: output mismatch: {actual!r}")
            results.append({"case": name, "optimization": opt, "source": source,
                            "source_sha256": sha256(ROOT / source),
                            "binary_bytes": binary.stat().st_size,
                            "binary_sha256": sha256(binary),
                            "stdout_hex": actual.stdout.hex(),
                            "compile_stderr": compile_result.stderr.decode()})
            print(f"PASS {name} O{opt}")
    receipt = {
        "scope": "native ACK Occam compile/link and qemu-i386 execution",
        "revision": run(["git", "rev-parse", "HEAD"]).stdout.decode().strip(),
        "worktree_dirty": bool(run(["git", "status", "--porcelain"]).stdout),
        "stages": {str(p): sha256(staging / p) for p in
                   [Path("bin/ack"), Path("lib/ack/em_occam"),
                    Path("share/ack/linux386/liboccam.a")]},
        "emulator": run([qemu, "--version"]).stdout.decode().splitlines()[0],
        "results": results,
    }
    (output / "qualification.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(f"{len(results)} Occam execution controls passed")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, subprocess.TimeoutExpired) as error:
        print(error, file=sys.stderr)
        sys.exit(1)
