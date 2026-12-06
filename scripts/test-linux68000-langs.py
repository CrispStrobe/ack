#!/usr/bin/env python3
"""Compare the Pascal and Modula-2 routes on linux68000 (qemu -cpu m68000)
against linux68k (qemu -cpu m68020): output and code size."""

import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
ACKDIR = pathlib.Path(os.environ.get("ACKDIR", ROOT / ".obj/nat/staging"))
ACK = ACKDIR / "bin/ack"
OUT = ROOT / ".obj/nat/m68k4-langs"
HOST = "vps"
RDIR = "~/m68k4-tests/langs"
TESTS = [("writeln42.p", "p"), ("writeln42.mod", "mod")]


def build(src, plat, tag):
    exe = OUT / f"{src.name}.{tag}.exe"
    env = dict(os.environ, ACKDIR=str(ACKDIR))
    p = subprocess.run(
        [str(ACK), "-O", f"-m{plat}", "-o", str(exe), str(src)],
        capture_output=True, text=True, env=env,
    )
    return exe, p


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ssh", HOST, f"mkdir -p {RDIR}"], check=True,
                   capture_output=True)
    results = []
    failures = 0
    for name, lang in TESTS:
        src = ROOT / "tests/m68k4" / name
        exe4, p4 = build(src, "linux68000", "m68k4")
        exe20, p20 = build(src, "linux68k", "m68020")
        if p4.returncode or p20.returncode:
            failures += 1
            results.append((name, "BUILDFAIL", "", p4.stdout + p4.stderr +
                            p20.stdout + p20.stderr))
            continue
        for exe in (exe4, exe20):
            subprocess.run(["scp", "-q", str(exe), f"{HOST}:{RDIR}/"],
                           check=True)
        r4 = subprocess.run(
            ["ssh", HOST, f"cd {RDIR} && qemu-m68k -cpu m68000 ./{exe4.name}"],
            capture_output=True, text=True, timeout=120)
        r20 = subprocess.run(
            ["ssh", HOST, f"cd {RDIR} && qemu-m68k -cpu m68020 ./{exe20.name}"],
            capture_output=True, text=True, timeout=120)
        ok = (r4.returncode == 0 and r20.returncode == 0
              and r4.stdout == r20.stdout)
        if not ok:
            failures += 1
        results.append((name, "PASS" if ok else "FAIL",
                        r4.stdout.strip().replace("\n", " | "),
                        r20.stdout.strip().replace("\n", " | ")))

    # Collect sizes of every produced executable.
    sizes = {}
    for exe in sorted(OUT.glob("*.exe")):
        out = subprocess.run(
            ["ssh", HOST,
             f"m68k-linux-gnu-objdump -h {RDIR}/{exe.name}"],
            capture_output=True, text=True, timeout=120)
        for line in out.stdout.splitlines():
            m = re.match(
                r"\s*\d+\s+(\.text|\.rodata|\.data)\s+([0-9a-fA-F]+)", line)
            if m:
                sizes.setdefault((exe.name, m.group(1)), int(m.group(2), 16))

    print(f"{'program':16} {'result':6} m68k4 output / m68020 output")
    for name, status, o4, o20 in results:
        print(f"{name:16} {status:6} [{o4}] / [{o20}]")

    print("\ncode size (bytes)")
    print(f"{'exe':26} {'.text':>8} {'.rodata':>8} {'.data':>8} {'file':>8}")
    for exe in sorted(OUT.glob("*.exe")):
        n = exe.name
        print(f"{n:26} {sizes.get((n, '.text'), 0):8d} "
              f"{sizes.get((n, '.rodata'), 0):8d} "
              f"{sizes.get((n, '.data'), 0):8d} {exe.stat().st_size:8d}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
