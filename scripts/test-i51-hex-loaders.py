#!/usr/bin/env python3
"""Check that i51 Intel HEX loads unchanged in the existing flashing tools.

Builds programs for an i51 platform twice from the same link -- as Intel
HEX (the platform's output) and as a binary image (aslod -r without -x) --
and requires every HEX reader given to recover exactly the binary image:

  --stcgal            stcgal's own reader (stcgal.ihex.IHex), as the bench uses
  --flash-js PATH     parseIntelHex from stc-compiler's docs/flash.js (WebSerial
                      flasher), run with node

    test-i51-hex-loaders.py --staging <ack prefix> [--plat stc12] [--stcgal]
                            [--flash-js .../docs/flash.js]
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PROGRAMS = ["mach/i51/examples/blink.c", "plat/z80bench/tests/parity/intops.c"]


def run(cmd, **kw):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)
    if r.returncode != 0:
        sys.stderr.write(r.stdout + r.stderr)
        raise SystemExit(f"failed: {' '.join(map(str, cmd))}")
    return r.stdout


def main():
    root = Path(__file__).resolve().parents[1]
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--staging", type=Path, required=True)
    p.add_argument("--plat", default="stc12")
    p.add_argument("--stcgal", action="store_true")
    p.add_argument("--flash-js", type=Path)
    args = p.parse_args()
    staging = args.staging.resolve()
    env = dict(os.environ, ACKDIR=str(staging))
    readers = (["stcgal"] if args.stcgal else []) + (["flash.js"] if args.flash_js else [])
    if not readers:
        p.error("give --stcgal and/or --flash-js")
    failures = []

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for prog in PROGRAMS:
            src = root / prog
            name = src.stem
            out = tmp / f"{name}.out"
            run([staging / "bin/ack", f"-m{args.plat}", "-O", "-c.out", "-o", out, src,
                 f"-I{src.parent}"], cwd=tmp, env=env)
            run([staging / "bin/aslod", "-r", "-x", out, tmp / f"{name}.ihx"])
            run([staging / "bin/aslod", "-r", out, tmp / f"{name}.bin"])
            want = (tmp / f"{name}.bin").read_bytes()
            text = (tmp / f"{name}.ihx").read_text()

            if args.stcgal:
                from stcgal.ihex import IHex
                # as stcgal's front end does: the file is opened in binary
                got = bytes(IHex.read(text.encode().splitlines()).extract_data())
                if got != want:
                    failures.append(f"stcgal, {name}: {len(got)} bytes vs {len(want)}")
            if args.flash_js:
                js = (f"import {{ parseIntelHex }} from {json.dumps(args.flash_js.resolve().as_uri())};"
                      "import {readFileSync} from 'fs';"
                      f"const r = parseIntelHex(readFileSync({json.dumps(str(tmp / (name + '.ihx')))}, 'utf8'));"
                      "const img = r.image ?? r.bytes ?? r;"
                      "process.stdout.write(Buffer.from(img instanceof Map ? "
                      "Array.from({length: Math.max(...img.keys()) + 1}, (_, i) => img.get(i) ?? 0xff) : img).toString('hex'));")
                got = bytes.fromhex(run(["node", "--input-type=module", "-e", js]))
                # A flasher image may be padded (e.g. to a page); the program
                # must be its prefix, the rest erased flash.
                if got[:len(want)] != want or any(b != 0xff for b in got[len(want):]):
                    failures.append(f"flash.js, {name}: {len(got)} bytes, prefix differs")
            print(f"{name}: {len(want)} bytes, read back by {', '.join(readers)}")

    for f in failures:
        print("FAIL:", f)
    if failures:
        return 1
    print("PASS: the HEX loads unchanged in " + " and ".join(readers))
    return 0


if __name__ == "__main__":
    sys.exit(main())
