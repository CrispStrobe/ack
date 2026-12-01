#!/usr/bin/env python3
"""Check the bench examples in mach/i51/examples on emu8051-stc.

blink.c (built with BLINKS=6, DELAY=1000) must toggle P1.0 six times and
exit; hello.c (LINES=3) must print its greeting and three counter lines,
and hello.p the same in Pascal.
Also reports the time per blink toggle at the part's default DELAY, for
the bench (11.0592 MHz crystal).

    i51-examples.py --staging <ack prefix> --emu8051-run <runner> [--plat stc12 --part 0]
"""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--staging", type=Path, required=True)
    p.add_argument("--emu8051-run", type=Path, required=True)
    p.add_argument("--plat", default="stc12")
    p.add_argument("--part", default="0")
    args = p.parse_args()
    staging = args.staging.resolve()
    env = dict(os.environ, ACKDIR=str(staging))
    ex = root / "mach/i51/examples"
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)

        def build(src, *defs):
            # Compiled by its bare name: Pascal keeps the source file name
            # in xdata, and a long path no longer fits the 256-byte parts.
            out = tmp / (src + ".ihx")
            (tmp / src).write_bytes((ex / src).read_bytes())
            subprocess.run([str(staging / "bin/ack"), f"-m{args.plat}", "-O", *defs,
                            "-o", str(out), src], cwd=tmp, env=env, check=True)
            return out

        def run(image, log=None):
            cmd = [str(args.emu8051_run.resolve()), "-p", args.part]
            if log:
                cmd += ["-w", str(log)]
            r = subprocess.run(cmd + [str(image)], stdin=subprocess.DEVNULL,
                               capture_output=True, timeout=600)
            return r.returncode, r.stdout

        log = tmp / "pins.log"
        code, out = run(build("blink.c", "-DBLINKS=6", "-DDELAY=1000"), log)
        toggles = [int(l.split()[0]) for l in log.read_text().splitlines() if " P1.0 " in l]
        if code != 0 or out[-1:] != b"\x00" or len(toggles) != 6:
            failures.append(f"blink: {len(toggles)} toggles of P1.0, status {out[-1:].hex()}")
        else:
            # The emulator counts oscillator clocks (11.0592 MHz); blink.c's
            # default DELAY is 3200 on the 12T platforms (stc89, mcs51), 52000 elsewhere.
            per = toggles[1] - toggles[0]
            default = 3200 if args.plat in ("stc89", "mcs51") else 52000
            print(f"blink: 6 toggles of P1.0, {per} clocks apart at DELAY=1000 "
                  f"(~{per * default / 1000 / 11059.2:.0f} ms at the default DELAY={default})")

        code, out = run(build("hello.c", "-DLINES=3"))
        want = b"hello from ACK on the 8051\ntick 0\ntick 1\ntick 2\n\x00"
        if code != 0 or out != want:
            failures.append(f"hello: got {out!r}")
        else:
            print("hello: greeting and 3 counter lines, status 0")

        code, out = run(build("hello.p"))
        want = b"hello, Pascal\ntick 0\ntick 1\ntick 2\n\x00"
        if code != 0 or out != want:
            failures.append(f"hello.p: got {out!r}")
        else:
            print("hello.p: greeting and 3 counter lines, status 0")
    for f in failures:
        print("FAIL:", f)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
