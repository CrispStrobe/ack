#!/usr/bin/env python3
"""sdas8051 sources through scripts/sdas2ack.py and ACK give sdas8051's bytes
(I51-PLAN M5.1).

    test-sdas2ack.py --staging <ack prefix> [--plat stc12] [--sdas sdas8051 --sdld sdld]
                     [--asm51 PATH]

For each mach/i51/tests/sdas/*.asm: assemble and link with sdas8051 and
sdld (code at 0), and convert, assemble with ACK's i51 as and link with
em_led with the section bases the converter gives (one section per
.org). Every byte sdas8051 defines must be the same in ACK's image,
and ACK's image may only hold zeros (.org padding) anywhere else.

With --asm51 PATH (the independent clean-room assembler from
github.com/CrispStrobe/asm51) each source is also assembled by asm51 in its
sdas dialect, and asm51's image must equal sdas8051's exactly: ACK image ==
asm51 image == sdas8051 reference.
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def run(cmd, cwd, **kw):
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        raise RuntimeError((r.stdout + r.stderr).strip()[-400:])
    return r.stdout


def ihx(path):
    image = {}
    for line in Path(path).read_text().splitlines():
        if line.startswith(":") and line[7:9] == "00":
            n, addr = int(line[1:3], 16), int(line[3:7], 16)
            for i in range(n):
                image[addr + i] = int(line[9 + 2 * i:11 + 2 * i], 16)
    return image


def main():
    root = Path(__file__).resolve().parents[1]
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--staging", type=Path, required=True)
    p.add_argument("--plat", default="stc12")
    p.add_argument("--sdas", default=shutil.which("sdas8051"))
    p.add_argument("--sdld", default=shutil.which("sdld"))
    p.add_argument("--asm51", type=Path,
                   help="also require the independent asm51 assembler's image to match")
    args = p.parse_args()
    if not (args.sdas and args.sdld):
        p.error("needs sdas8051 and sdld")
    s = args.staging.resolve()
    as_, led, aslod = s / f"lib/ack/{args.plat}/as", s / "lib/ack/em_led", s / "bin/aslod"
    failures = 0

    for src in sorted((root / "mach/i51/tests/sdas").glob("*.asm")):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            try:
                shutil.copy(src, tmp / "t.asm")
                run([args.sdas, "-plosgff", "t.asm"], tmp)
                run([args.sdld, "-i", "t.ihx", "t.rel"], tmp)
                want = ihx(tmp / "t.ihx")
                text = run([sys.executable, "-I", root / "scripts/sdas2ack.py", src], tmp)
                (tmp / "a.s").write_text(text)
                # the converter's first line: the section bases for em_led
                flags = text.splitlines()[0].split(":", 1)[1].split()
                run([as_, "-o", "a.o", "a.s"], tmp)
                run([led, *flags, "-o", "a.out", "a.o"], tmp)
                run([sys.executable, "-I", root / "scripts/i51-aout2ihx.py", "a.out", "a.ihx"], tmp)
                mine = ihx(tmp / "a.ihx")
                theirs = None
                if args.asm51:
                    run([args.asm51.resolve(), "-x", "sdas", "-o", "x.hex", "t.asm"], tmp)
                    theirs = ihx(tmp / "x.hex")
                got = bytes(mine.get(a, 0) for a in range(max(mine) + 1)) if mine else b""
            except RuntimeError as e:
                print(f"{src.name:24} FAIL: {e}")
                failures += 1
                continue
            bad = [a for a, b in want.items() if a >= len(got) or got[a] != b]
            extra = [a for a in range(len(got)) if a not in want and got[a] != 0]
            if theirs is not None and theirs != want:
                failures += 1
                a = min(a for a in set(want) | set(theirs) if want.get(a) != theirs.get(a))
                print(f"{src.name:24} FAIL: asm51 differs from sdas at 0x{a:04x}: "
                      f"asm51 {theirs.get(a)}, sdas {want.get(a)}")
            elif bad or extra:
                failures += 1
                a = (bad or extra)[0]
                print(f"{src.name:24} FAIL: {len(bad)} bytes differ, {len(extra)} extra; "
                      f"first at 0x{a:04x}: ack {got[a] if a < len(got) else None}, "
                      f"sdas {want.get(a)}")
            else:
                print(f"{src.name:24} {len(want)} bytes identical"
                      + (" (ACK, asm51, sdas8051)" if args.asm51 else ""))
    if failures:
        print(f"FAIL: {failures} fixture(s)")
        return 1
    print("PASS: every fixture assembles to sdas8051's bytes"
          + (", in ACK and in asm51" if args.asm51 else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
