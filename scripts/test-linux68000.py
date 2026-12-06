#!/usr/bin/env python3
"""Build the m68k4 test programs and run them under qemu-m68k -cpu m68000.

The reference outputs in tests/m68k4/*.expected were produced by compiling
the same sources with the platform-independent -mem44 back end and running
them through the native EM interpreter (scripts/record-expected.sh records
them); these programs have no architecture-dependent output.

qemu-m68k is not installed on the macOS build host.  The default runner
copies each ELF executable to a remote host and runs it there with
`qemu-m68k -cpu m68000`, which faults on any MC68020-only instruction.

Usage:
    python3 scripts/test-linux68000.py [--tests 42 fib ...]
"""

import argparse
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
ACKDIR = pathlib.Path(os.environ.get("ACKDIR", ROOT / ".obj/nat/staging"))
ACK = ACKDIR / "bin/ack"
SRCDIR = ROOT / "tests/m68k4"


def build(test):
    src = SRCDIR / f"{test}.c"
    out = ROOT / ".obj/nat/m68k4-tests" / f"{test}.exe"
    out.parent.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, ACKDIR=str(ACKDIR))
    p = subprocess.run(
        [str(ACK), "-O", "-mlinux68000", "-o", str(out), str(src)],
        capture_output=True,
        text=True,
        env=env,
    )
    return out, p


def run_remote(host, remote_dir, exe):
    subprocess.run(
        ["ssh", host, f"mkdir -p {remote_dir}"], check=True, capture_output=True
    )
    subprocess.run(
        ["scp", "-q", str(exe), f"{host}:{remote_dir}/{exe.name}"], check=True
    )
    return subprocess.run(
        [
            "ssh",
            host,
            f"cd {remote_dir} && qemu-m68k -cpu m68000 ./{exe.name}",
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )


def run_local(exe):
    return subprocess.run(
        ["qemu-m68k", "-cpu", "m68000", str(exe)],
        capture_output=True,
        text=True,
        timeout=120,
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tests", nargs="*", help="test names (default: all)")
    ap.add_argument("--runner", choices=("vps", "local"), default="vps")
    ap.add_argument("--host", default="vps")
    ap.add_argument("--remote-dir", default="~/m68k4-tests")
    args = ap.parse_args()

    tests = args.tests or sorted(p.stem for p in SRCDIR.glob("*.c"))
    failures = 0
    results = []
    for test in tests:
        exe, bp = build(test)
        if bp.returncode != 0:
            print(f"FAIL {test}: build failed\n{bp.stdout}{bp.stderr}")
            failures += 1
            results.append((test, "build-fail", ""))
            continue
        if args.runner == "local":
            rp = run_local(exe)
        else:
            rp = run_remote(args.host, args.remote_dir, exe)
        expected = (SRCDIR / f"{test}.expected").read_text()
        ok = rp.returncode == 0 and rp.stdout == expected
        status = "PASS" if ok else "FAIL"
        if not ok:
            failures += 1
            print(f"FAIL {test}: exit={rp.returncode}")
            print(f"--- expected ---\n{expected}--- actual ---\n{rp.stdout}")
            if rp.stderr:
                print(f"--- stderr ---\n{rp.stderr}")
        results.append((test, status, rp.stdout.strip().replace("\n", " | ")))
        print(f"{status} {test}")

    print()
    print(f"{'test':10} {'result':6} output")
    for test, status, out in results:
        print(f"{test:10} {status:6} {out[:100]}")
    print(f"\n{len(results) - failures}/{len(results)} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
