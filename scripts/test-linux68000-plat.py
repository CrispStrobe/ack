#!/usr/bin/env python3
"""Run the ACK plat test suite's core/bugs tests on linux68000 under qemu.

The test sources are the same files tests/plat/build.py uses; each file name
encodes the language and flags (e.g. "intadd,e,.c" links with -.e and is
compiled from C).  The test library defines finished()/fail(), so a passing
test prints exactly @@FINISHED and exits 0.
"""

import argparse
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
ACKDIR = pathlib.Path(os.environ.get("ACKDIR", ROOT / ".obj/nat/staging"))
ACK = ACKDIR / "bin/ack"
PLAT = "linux68000"
OUT = ROOT / ".obj/nat/m68k4-plat"


def split_test_file(path):
    parts = path.name.split(",")
    assert len(parts) >= 3, path
    name, lang = parts[0], parts[1]
    flags = parts[2:-1]
    return name, lang, flags


def build_one(path, testlib):
    name, lang, flags = split_test_file(path)
    env = dict(os.environ, ACKDIR=str(ACKDIR))
    obj = OUT / f"{name}-{path.parent.name}.o"
    exe = OUT / f"{name}-{path.parent.name}.exe"
    cp = subprocess.run(
        [
            str(ACK), "-O", f"-m{PLAT}", "-Itests/plat/lib",
            *flags, "-c", "-o", str(obj), str(path),
        ],
        capture_output=True, text=True, env=env,
    )
    if cp.returncode != 0:
        return exe, cp
    lp = subprocess.run(
        [
            str(ACK), f"-m{PLAT}", f"-.{lang}", "-o", str(exe), str(obj),
            str(testlib),
        ],
        capture_output=True, text=True, env=env,
    )
    if lp.returncode != 0 and path.suffix == ".c":
        # Some C tests call libc helpers (strcmp) but still link through the
        # bare EM runtime so the test library supplies _m_a_i_n.
        lp = subprocess.run(
            [
                str(ACK), f"-m{PLAT}", f"-.{lang}", "-o", str(exe), str(obj),
                str(testlib), "-lc",
            ],
            capture_output=True, text=True, env=env,
        )
    return exe, lp


def run_remote(host, remote_dir, exe):
    subprocess.run(["ssh", host, f"mkdir -p {remote_dir}"], check=True,
                   capture_output=True)
    subprocess.run(["scp", "-q", str(exe), f"{host}:{remote_dir}/{exe.name}"],
                   check=True)
    return subprocess.run(
        ["ssh", host,
         f"cd {remote_dir} && timeout 20 qemu-m68k -cpu m68000 ./{exe.name}"],
        capture_output=True, text=True, timeout=120,
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sets", default="core")
    ap.add_argument("--host", default="vps")
    ap.add_argument("--remote-dir", default="~/m68k4-tests/plat")
    ap.add_argument("--runner", choices=("vps", "local"), default="vps")
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, ACKDIR=str(ACKDIR))
    testlib = OUT / "testlib.o"
    cp = subprocess.run(
        [str(ACK), "-O", f"-m{PLAT}", "-Itests/plat/lib", "-c", "-o",
         str(testlib), "tests/plat/lib/test.c"],
        capture_output=True, text=True, env=env,
    )
    if cp.returncode != 0:
        print(f"test library build failed\n{cp.stdout}{cp.stderr}")
        return 1

    paths = []
    for setname in args.sets.split(","):
        paths += sorted((ROOT / "tests/plat" / setname).iterdir())

    results = []
    failures = 0
    for path in paths:
        if not path.is_file():
            continue
        name, lang, flags = split_test_file(path)
        if path.suffix not in (".c", ".e", ".mod", ".p"):
            continue
        exe, p = build_one(path, testlib)
        if p.returncode != 0:
            failures += 1
            results.append((path.parent.name, name, "BUILDFAIL", p.stdout + p.stderr))
            continue
        if args.runner == "local":
            rp = subprocess.run(["qemu-m68k", "-cpu", "m68000", str(exe)],
                                capture_output=True, text=True, timeout=120)
        else:
            rp = run_remote(args.host, args.remote_dir, exe)
        ok = (rp.returncode == 0 and "@@FINISHED" in rp.stdout
              and "@@FAIL" not in rp.stdout and "@@SKIPPED" not in rp.stdout
              and "@@TIMEDOUT" not in rp.stdout)
        status = "PASS" if ok else "FAIL"
        if not ok:
            failures += 1
        results.append((path.parent.name, name, status,
                        (rp.stdout + rp.stderr).strip()[:200]))

    print(f"{'set':6} {'test':18} {'result':10} output")
    for setname, name, status, out in results:
        print(f"{setname:6} {name:18} {status:10} {out}")
    print(f"\n{len(results) - failures}/{len(results)} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
