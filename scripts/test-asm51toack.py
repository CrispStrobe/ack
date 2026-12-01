#!/usr/bin/env python3
"""Intel ASM51 sources through scripts/asm51toack.py give ASEM-51's bytes
(I51-PLAN M5.1).

    test-asm51toack.py --staging <ack prefix>

For every source under mach/i51/tests/asm51 with an image beside it (.hex,
made by ASEM-51; see the README there): assemble it with asm51toack, and
require every byte of the expected image, and zeros (ORG padding) anywhere
else. (handmade/ holds the Keil-only directives ASEM-51 lacks, with images
written by hand.) Every source under errors/ must be refused with a message.
"""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path


def image(path):
    out = {}
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if line.startswith(":") and line[7:9] == "00":
            n, addr = int(line[1:3], 16), int(line[3:7], 16)
            for i in range(n):
                out[addr + i] = int(line[9 + 2 * i:11 + 2 * i], 16)
    return out


def main():
    root = Path(__file__).resolve().parents[1]
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--staging", type=Path, required=True)
    args = p.parse_args()
    fixtures = sorted(h for h in (root / "mach/i51/tests/asm51").rglob("*.hex"))
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        for hexf in fixtures:
            src = next(s for s in hexf.parent.iterdir()
                       if s.stem == hexf.stem and s.suffix.lower() in (".a51", ".asm"))
            out = Path(tmp) / "out.ihx"
            r = subprocess.run([sys.executable, "-I", root / "scripts/asm51toack.py",
                                "--staging", args.staging, str(src), "-o", out],
                               capture_output=True, text=True)
            name = src.relative_to(root / "mach/i51/tests/asm51")
            if r.returncode != 0:
                print(f"{name}: FAIL: {r.stderr.strip()[-160:]}")
                bad += 1
                continue
            want, got = image(hexf), image(out)
            wrong = [a for a, b in want.items() if got.get(a) != b]
            extra = [a for a, b in got.items() if a not in want and b != 0]
            if wrong or extra:
                a = (wrong or extra)[0]
                print(f"{name}: FAIL at 0x{a:04x}: ASEM-51 {want.get(a)}, ACK {got.get(a)}")
                bad += 1
        errors = sorted((root / "mach/i51/tests/asm51/errors").glob("*.a51"))
        for src in errors:
            r = subprocess.run([sys.executable, "-I", root / "scripts/asm51toack.py",
                                "--staging", args.staging, str(src), "-o", Path(tmp) / "e.ihx"],
                               capture_output=True, text=True)
            if r.returncode == 0 or not r.stderr.strip():
                print(f"errors/{src.name}: FAIL: accepted")
                bad += 1
    print(f"{len(fixtures)} images and {len(errors)} refusals checked, {bad} failures")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
