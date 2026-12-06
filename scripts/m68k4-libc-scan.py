#!/usr/bin/env python3
"""Compile the ANSI C library corpus to m68k4 assembly and scan it for
MC68020-only constructs.  This is the M1 regression check."""

import concurrent.futures
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
ACKDIR = pathlib.Path(os.environ.get("ACKDIR", ROOT / ".obj/nat/staging"))
ACK = ACKDIR / "bin/ack"
OUT = ROOT / ".obj/nat/m68k4-corpus"


def include_flags():
    flags = [
        "-I" + str(ROOT / ".obj/nat/lang/cem/libcc.ansi/headers/+headers_hdr"),
        "-I" + str(ROOT / ".obj/nat/plat/linux/include/+include_hdr"),
        "-I" + str(ROOT / ".obj/nat/plat/linux68000/include/+include_hdr"),
    ]
    for d in (ROOT / "lang/cem/libcc.ansi").rglob("*"):
        if d.is_dir() and d.name in ("core", "sys") or (
            d.is_dir() and d.parent.name in ("core", "sys")
        ):
            flags.append("-I" + str(d))
    return flags


def compile_one(src, flags):
    rel = src.relative_to(ROOT)
    out = OUT / (str(rel).replace("/", "_") + ".s")
    env = dict(os.environ, ACKDIR=str(ACKDIR))
    cmd = [str(ACK), "-O", *flags, "-mlinux68000", "-c.s", "-o", str(out), str(src)]
    p = subprocess.run(cmd, capture_output=True, text=True, env=env)
    return (src, out, p.returncode, p.stdout + p.stderr)


def main():
    flags = include_flags()
    srcs = sorted((ROOT / "lang/cem/libcc.ansi").rglob("*.c"))
    OUT.mkdir(parents=True, exist_ok=True)
    failures = []
    asm = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for src, out, rc, msg in ex.map(lambda s: compile_one(s, flags), srcs):
            if rc != 0:
                failures.append((src, msg))
            else:
                asm.append(out)
    print(f"compiled {len(asm)}/{len(srcs)} C files")
    for src, msg in failures:
        print(f"COMPILE-FAIL {src.relative_to(ROOT)}: {msg.strip()}")
    scan = subprocess.run(
        [sys.executable, str(ROOT / "scripts/m68k4-scan-68000.py"), *map(str, asm)],
        capture_output=True,
        text=True,
    )
    sys.stdout.write(scan.stdout)
    sys.stderr.write(scan.stderr)
    if failures or scan.returncode != 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
