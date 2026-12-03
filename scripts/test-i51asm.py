#!/usr/bin/env python3
"""scripts/i51asm gives the bytes the converter tests require (I51-PLAN M5.1).

    test-i51asm.py --staging <ack prefix> [--plat stc12] [--sdas sdas8051 --sdld sdld]
                   [--asm51 PATH]

  asm51  every mach/i51/tests/asm51 source with a reference image beside it
         (as scripts/test-asm51toack.py), and the byte-exact controls of
         tests/asm51-macros, through i51asm with the syntax auto-detected
  sdas   every mach/i51/tests/sdas/*.asm against sdas8051 + sdld when they
         are installed, else against the converter pipeline that
         scripts/test-sdas2ack.py qualifies against them
  ack    a small native-syntax source with known bytes, two files linked
  asm51  with --asm51 PATH, the independent asm51 assembler
         (github.com/CrispStrobe/asm51) must give the same reference images
         for the asm51 and sdas sources (three-way check)
  also   .bin output, --lst/--map, --keep, and error cases (exit status and
         message, no output file)
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
I51ASM = ROOT / "scripts/i51asm"


def image(path):
    out = {}
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if line.startswith(":") and line[7:9] == "00":
            n, addr = int(line[1:3], 16), int(line[3:7], 16)
            for i in range(n):
                out[addr + i] = int(line[9 + 2 * i:11 + 2 * i], 16)
    return out


def i51asm(env, *args):
    return subprocess.run([sys.executable, str(I51ASM), *map(str, args)],
                          capture_output=True, text=True, env=env, timeout=120)


def same(want, got):
    """Every expected byte, and only zeros (ORG padding) elsewhere."""
    wrong = [a for a, b in want.items() if got.get(a) != b]
    extra = [a for a, b in got.items() if a not in want and b != 0]
    if wrong or extra:
        a = (wrong or extra)[0]
        return f"{len(wrong)} differ, {len(extra)} extra; first 0x{a:04x}: want {want.get(a)} got {got.get(a)}"
    return None


def run(cmd, cwd):
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError((r.stdout + r.stderr).strip()[-300:])
    return r.stdout


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--staging", type=Path, required=True)
    p.add_argument("--plat", default="stc12")
    p.add_argument("--sdas", default=shutil.which("sdas8051"))
    p.add_argument("--sdld", default=shutil.which("sdld"))
    p.add_argument("--asm51", type=Path,
                   help="also require the independent asm51 assembler's image to match")
    args = p.parse_args()
    staging = args.staging.resolve()
    env = dict(os.environ, ACKDIR=str(staging))
    bad, total = [], 0

    def check(name, err):
        nonlocal total
        total += 1
        if err:
            bad.append(name)
            print(f"{name}: FAIL: {err}")

    def cross(name, src, want, dialect):
        """--asm51: the independent assembler's image must equal want."""
        if not args.asm51:
            return
        o = tmp / "asm51.hex"
        o.unlink(missing_ok=True)
        r = subprocess.run([str(args.asm51.resolve()), "-x", dialect, "-I", str(src.parent),
                            "-o", str(o), str(src)], capture_output=True, text=True, timeout=30)
        got = image(o) if o.is_file() else None
        check(f"{name} (asm51)", r.stderr.strip()[-200:] if r.returncode else
              (None if got == want else "asm51 image differs from the reference"))

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        out = tmp / "out.hex"

        # ASM51: reference images, syntax auto-detected
        asm = ROOT / "mach/i51/tests/asm51"
        for hexf in sorted(asm.rglob("*.hex")):
            src = next(s for s in hexf.parent.iterdir()
                       if s.stem == hexf.stem and s.suffix.lower() in (".a51", ".asm"))
            out.unlink(missing_ok=True)
            r = i51asm(env, "--plat", args.plat, src, "-o", out)
            name = f"asm51/{src.relative_to(asm)}"
            check(name, r.stderr.strip()[-200:] if r.returncode else same(image(hexf), image(out)))
            cross(name, src, image(hexf), "asm51")
        macro = ROOT / "tests/asm51-macros"
        for case in json.loads((macro / "cases.json").read_text())["cases"]:
            out.unlink(missing_ok=True)
            r = i51asm(env, "--syntax", "asm51", macro / case["source"], "-o", out)
            name = f"asm51-macro/{case['id']}"
            if "expectedHex" in case:
                want = dict(enumerate(bytes.fromhex(case["expectedHex"])))
                check(name, r.stderr.strip()[-200:] if r.returncode else
                      (None if image(out) == want else f"got {image(out)}"))
            else:
                check(name, None if r.returncode == 1 and case["reject"] in r.stderr
                      and not out.exists() else f"rc {r.returncode}: {r.stderr.strip()[-200:]}")

        # sdas8051
        for src in sorted((ROOT / "mach/i51/tests/sdas").glob("*.asm")):
            w = tmp / ("sd-" + src.stem)
            w.mkdir()
            try:
                if args.sdas and args.sdld:
                    shutil.copy(src, w / "t.asm")
                    run([args.sdas, "-plosgff", "t.asm"], w)
                    run([args.sdld, "-i", "t.ihx", "t.rel"], w)
                    want, how = image(w / "t.ihx"), "sdas8051"
                else:
                    text = run([sys.executable, "-I", ROOT / "scripts/sdas2ack.py", src], w)
                    (w / "a.s").write_text(text)
                    flags = text.splitlines()[0].split(":", 1)[1].split()
                    run([staging / f"lib/ack/{args.plat}/as", "-o", "a.o", "a.s"], w)
                    run([staging / "lib/ack/em_led", *flags, "-o", "a.out", "a.o"], w)
                    run([sys.executable, "-I", ROOT / "scripts/i51-aout2ihx.py", "a.out", "a.ihx"], w)
                    want, how = image(w / "a.ihx"), "converter pipeline"
            except RuntimeError as e:
                check(f"sdas/{src.name}", f"reference: {e}")
                continue
            out.unlink(missing_ok=True)
            r = i51asm(env, "--plat", args.plat, src, "-o", out)
            check(f"sdas/{src.name} (vs {how})",
                  r.stderr.strip()[-200:] if r.returncode else same(want, image(out)))
            if how == "sdas8051":
                cross(f"sdas/{src.name}", src, want, "sdas")

        # ACK native syntax, two files linked
        a = tmp / "main.s"
        a.write_text(".sect .text\n.sect .rom\n.sect .data\n.sect .bss\n.sect .text\n"
                     ".define start\n.extern sub\nstart: mov a,#0x12\n lcall sub\nloop: sjmp loop\n")
        b = tmp / "sub.s"
        b.write_text(".sect .text\n.sect .rom\n.sect .data\n.sect .bss\n.sect .text\n"
                     ".define sub\nsub: cpl a\n ret\n")
        out.unlink(missing_ok=True)
        r = i51asm(env, a, b, "-o", out, "--map", "--lst")
        want = dict(enumerate(bytes.fromhex("741212000780fef422")))
        check("ack/two-files", r.stderr.strip()[-200:] if r.returncode else same(want, image(out)))
        m = out.with_suffix(".map")
        check("ack/map", None if m.is_file() and " sub" in m.read_text() and " start" in m.read_text()
              else "no map, or sub/start missing")
        lst = out.with_suffix(".lst")
        check("ack/lst", None if lst.is_file() and "LCALL sub" in lst.read_text()
              else "no listing, or LCALL sub missing")

        # .bin output and --keep
        feat = ROOT / "mach/i51/tests/sdas/features.asm"
        r1 = i51asm(env, feat, "-o", tmp / "f.hex")
        keep = tmp / "keep"
        r2 = i51asm(env, feat, "-o", tmp / "f.bin", "--keep", keep)
        if r1.returncode or r2.returncode:
            check("bin", (r1.stderr + r2.stderr).strip()[-200:])
        else:
            h, bn = image(tmp / "f.hex"), (tmp / "f.bin").read_bytes()
            check("bin", None if len(bn) == max(h) + 1 and all(bn[k] == v for k, v in h.items())
                  and all(bn[k] == 0 for k in range(len(bn)) if k not in h) else "bin != hex")
            check("keep", None if (keep / "a.s").is_file() and (keep / "a.out").is_file()
                  else "--keep did not keep a.s and a.out")

        # error cases: exit status, message, no output
        amb = tmp / "amb.asm"
        amb.write_text("        .area CSEG\n        ORG 0\n        mov a,#0FFH\n")
        bare = tmp / "bare.asm"
        bare.write_text("        nop\n")
        broken = tmp / "broken.asm"
        broken.write_text("        ORG 0\n        FOO BAR\n        END\n")
        bsd = tmp / "broken-sd.asm"
        bsd.write_text("        .area CSEG\n        .weird 1\n")
        cases = [
            ("missing-file", [tmp / "nope.asm"], {}, 1, "no such file"),
            ("ambiguous", [amb], {}, 1, "ambiguous"),
            ("undetectable", [bare], {}, 1, "--syntax"),
            ("asm51-error", [broken], {}, 1, "broken.asm"),
            ("sdas-error", [bsd], {}, 1, "line 2"),
            ("bad-output", [feat, "-o", tmp / "x.elf"], {}, 1, ".hex, .ihx or .bin"),
            ("two-sdas", [feat, feat], {}, 1, "one source file"),
            ("no-ack", [feat], {"ACKDIR": str(tmp / "none")}, 1, "no ACK i51 toolchain"),
            ("bad-plat", [feat, "--plat", "z80"], {}, 2, "invalid choice"),
        ]
        for name, argv, extra, code, msg in cases:
            o = tmp / f"err-{name}.hex"
            if "-o" not in argv:
                argv = [*argv, "-o", o]
            r = i51asm(dict(env, **extra), *argv)
            check(f"error/{name}", None if r.returncode == code and msg in r.stderr
                  and not o.exists() and not (tmp / "x.elf").exists()
                  else f"rc {r.returncode}: {r.stderr.strip()[-200:]}")

    print(f"{total - len(bad)}/{total} i51asm checks passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
