#!/usr/bin/env python3
"""Parity sweep of native 8051 code: ACK (mach/i51) against SDCC -mmcs51
(I51-PLAN M3.8).

Every C test of the plat suite (tests/plat core, bugs and floats), the parity
fixtures (plat/z80bench/tests/parity) and the i51 tests (mach/i51/tests)
is built twice -- ACK -m<plat> and SDCC -mmcs51 --model-large, with the
same memory limits -- and both images run on emu8051-stc. A plat test
passes when it prints @@FINISHED and no @@FAIL and ends with status 0; a
parity fixture passes when its output equals the checked-in .expected
trace. For every result the code size (bytes in the HEX file) and the
machine cycles to the end of the run are recorded; every non-pass carries
its reason.

SDCC builds use scripts/i51-sweep/ for the test library (UART console,
status byte) instead of tests/plat/lib. The i51 tests that use ACK's SFR
window (part.h), which SDCC does not have, are ACK only.

    i51-sweep.py --staging <ack prefix> --emu8051-run <runner>
                 [--plat stc12] [--json out.json] [--markdown out.md]
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# plat: emu8051-stc part, SDCC memory flags.
PLATS = {
    "stc12": ("0", ["--xram-size", "1024", "--iram-size", "256", "--code-size", "61440"]),
    "stc15": ("1", ["--xram-size", "1792", "--iram-size", "256", "--code-size", "61440"]),
}
INPUT = bytes([0x5A]) * 64


def hex_bytes(path):
    """Bytes of data in an Intel HEX file."""
    n = 0
    for line in Path(path).read_text().splitlines():
        if line.startswith(":") and line[7:9] == "00":
            n += int(line[1:3], 16)
    return n


def last_line(text):
    """The first error line of a tool's output (else the last line), with
    directories removed so that no local path ends up in the table."""
    lines = [l for l in text.strip().splitlines() if l.strip()]
    errors = [l for l in lines if re.search(r"error|the limit is", l, re.I)]
    line = (errors or lines or ["?"])[0]
    return re.sub(r"(?:[\w.,+-]*/)+", "", line).strip()[:120]


# Why SDCC cannot build a test, in words, where its message is obscure.
SDCC_NOTES = {
    "core/brk": "no brk/sbrk in SDCC's library",
    "bugs/bug-157-i80-varargs": "no fcntl.h/open() in SDCC's library",
    "core/structcopy": "SDCC cannot pass or return structs by value",
}


def run_image(runner, part, image, cycles):
    r = subprocess.run([str(runner), "-c", "-p", part, "-n", str(cycles), str(image)],
                       input=INPUT, capture_output=True, timeout=900)
    m = re.search(rb"cycles (\d+)", r.stderr)
    if r.returncode != 0:
        return None, None, "did not finish: " + r.stderr.decode(errors="replace").strip()[:100]
    return r.stdout, int(m.group(1)) if m else None, None


def judge(kind, out, expected):
    """-> (result, reason)"""
    if not out:
        return "fail", "no output"
    body, status = out[:-1], out[-1]
    if status == 0xED:
        return "no-mem", "stack or heap overflow at run time"
    if kind == "parity":
        if status != 0:
            return "fail", f"status {status:#04x}"
        if list(body) != expected:
            return "fail", "trace differs from .expected"
        return "pass", ""
    text = body.decode("latin-1")
    if "@@FAIL" in text:
        return "fail", last_line(text[text.find("@@FAIL"):])
    if "@@FINISHED" not in text:
        return "fail", f"no @@FINISHED (status {status:#04x})"
    if status != 0:
        return "fail", f"status {status:#04x}"
    return "pass", ""


def tests(root):
    """(name, kind, source path, ACK flags); the flags end with the
    language the suite links for (-.c or -.e, from the file name)."""
    out = []
    for d in ("core", "bugs", "floats"):
        for f in sorted((root / "tests/plat" / d).iterdir()):
            parts = f.name.split(",")
            if len(parts) < 3 or parts[-1] != ".c":
                continue
            out.append((f"{d}/{parts[0]}", "plat", f, parts[2:-1] + [f"-.{parts[1]}"]))
    for f in sorted((root / "plat/z80bench/tests/parity").glob("*.c")):
        out.append((f"parity/{f.stem}", "parity", f, ["-.c"]))
    for f in sorted((root / "mach/i51/tests").glob("*.c")):
        text = f.read_text(errors="replace")
        m = re.search(r"i51-suite flags:([^\n*]*)", text)
        out.append((f"i51/{f.stem}", "i51" if "part.h" in text else "i51c", f,
                    (m.group(1).split() if m else []) + ["-.c"]))
    return out


def main():
    root = Path(__file__).resolve().parents[1]
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--staging", type=Path, required=True)
    p.add_argument("--emu8051-run", type=Path, required=True)
    p.add_argument("--plat", default="stc12", choices=sorted(PLATS))
    p.add_argument("--sdcc", default=shutil.which("sdcc"))
    p.add_argument("--cycles", default=400_000_000, type=int)
    p.add_argument("--json", type=Path)
    p.add_argument("--markdown", type=Path)
    args = p.parse_args()
    if not args.sdcc:
        p.error("sdcc not found")
    part, sdcc_mem = PLATS[args.plat]
    staging = args.staging.resolve()
    runner = args.emu8051_run.resolve()
    env = dict(os.environ, ACKDIR=str(staging))
    ack = staging / "bin/ack"
    lib = root / "tests/plat/lib"
    shimdir = root / "scripts/i51-sweep"
    sdcc_flags = ["-mmcs51", "--model-large", "--std-c99", "--disable-warning", "85",
                  "--disable-warning", "283", "--disable-warning", "126"]
    rows = []

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        subprocess.run([str(ack), f"-m{args.plat}", "-O", "-c", "-o", "test.o",
                        str(lib / "test.c")], cwd=tmp, env=env, check=True)
        for name, kind, src, flags in tests(root):
            row = {"test": name}
            expected = None
            exp = src.with_name(src.name + ".expected")
            if kind == "parity":
                expected = [int(x, 16) for x in exp.read_text().split()]

            # ACK
            image = tmp / "ack.ihx"
            image.unlink(missing_ok=True)
            extra = ([str(tmp / "test.o"), f"-I{lib}"] if kind != "parity" else []) + [f"-I{src.parent}"]
            cc = subprocess.run([str(ack), f"-m{args.plat}", "-O", *flags, "-o", str(image),
                                 str(src), *extra], cwd=tmp, env=env,
                                capture_output=True, text=True)
            if cc.returncode != 0:
                msg = last_line(cc.stdout + cc.stderr)
                row["ack"] = ("no-mem" if "the limit is" in msg else "build-failed", msg)
            else:
                row["ackBytes"] = hex_bytes(image)
                out, cyc, err = run_image(runner, part, image, args.cycles)
                row["ackCycles"] = cyc
                row["ack"] = ("fail", err) if err else judge(kind, out, expected)

            # SDCC
            if kind == "i51":
                row["sdcc"] = ("n/a", "ACK's SFR window (no SDCC equivalent)")
            else:
                w = tmp / "sdcc"
                shutil.rmtree(w, ignore_errors=True)
                w.mkdir()
                entry = "_m_a_i_n"
                defs = []
                if "_m_a_i_n" not in src.read_text(errors="replace"):
                    entry, defs = "sweep_main", ["-Dmain=sweep_main"]
                inc = [f"-I{shimdir}", f"-I{src.parent}"]
                steps = [
                    [args.sdcc, *sdcc_flags, *inc, *defs, "-c", str(src), "-o", "t.rel"],
                    [args.sdcc, *sdcc_flags, *inc, f"-DENTRY={entry}", "-c",
                     str(shimdir / "shim.c"), "-o", "shim.rel"],
                    [args.sdcc, *sdcc_flags, *sdcc_mem, "-o", "t.ihx", "shim.rel", "t.rel"],
                ]
                err = None
                for cmd in steps:
                    r = subprocess.run(cmd, cwd=w, capture_output=True, text=True)
                    if r.returncode != 0:
                        err = last_line(r.stdout + r.stderr)
                        break
                if err:
                    nomem = re.search(r"(overlap|exceed|Insufficient|not enough)", err, re.I)
                    if name in SDCC_NOTES:
                        err = f"{SDCC_NOTES[name]} ({err})"
                    row["sdcc"] = ("no-mem" if nomem else "build-failed", err)
                else:
                    row["sdccBytes"] = hex_bytes(w / "t.ihx")
                    out, cyc, err = run_image(runner, part, w / "t.ihx", args.cycles)
                    row["sdccCycles"] = cyc
                    row["sdcc"] = ("fail", err) if err else judge(kind, out, expected)
            rows.append(row)
            print(f"{name:34} ack={row['ack'][0]:12} sdcc={row['sdcc'][0]:12} "
                  f"{row.get('ackBytes', '-')}/{row.get('sdccBytes', '-')} bytes  "
                  f"{row.get('ackCycles', '-')}/{row.get('sdccCycles', '-')} cycles", flush=True)

    banner = subprocess.run([args.sdcc, "-v"], capture_output=True, text=True).stdout
    m = re.search(r"\d+\.\d+\.\d+( #\d+)?", banner)
    version = "SDCC " + (m.group(0) if m else "?")
    if args.json:
        args.json.write_text(json.dumps({"plat": args.plat, "sdcc": version, "rows": rows},
                                        indent=1) + "\n")
    if args.markdown:
        args.markdown.write_text(markdown(rows, args.plat, version))
    bad = [r for r in rows if r["ack"][0] not in ("pass", "no-mem")]
    print(f"ACK: {sum(r['ack'][0] == 'pass' for r in rows)}/{len(rows)} pass; "
          f"SDCC: {sum(r['sdcc'][0] == 'pass' for r in rows)}/{len(rows)} pass")
    return 1 if bad else 0


def baseline(rows):
    """The fixed cost: the empty test (core/_dummy) on both sides."""
    d = next((r for r in rows if r["test"] == "core/_dummy"
              and "sdccBytes" in r and "ackBytes" in r), None)
    if not d:
        return ""
    return (f" Much of the size is fixed: the empty test takes {d['ackBytes']} bytes "
            f"with ACK (EM runtime, startup, console) and {d['sdccBytes']} with SDCC.")


def markdown(rows, plat, version):
    def cell(row, who):
        res, why = row[who]
        return res if not why else f"{res}: {why.replace('|', '/')}"

    def ratio(a, b):
        return f"{a / b:.2f}" if a and b else "-"

    both = [r for r in rows if r["ack"][0] == "pass" and r["sdcc"][0] == "pass"]
    tb = sum(r["ackBytes"] for r in both), sum(r["sdccBytes"] for r in both)
    tc = sum(r["ackCycles"] for r in both), sum(r["sdccCycles"] for r in both)
    L = [f"# i51 parity sweep ({plat})", "",
         "Generated by `scripts/i51-sweep.py` (I51-PLAN M3.8); do not edit.",
         f"ACK `-m{plat} -O` against {version} "
         "`-mmcs51 --model-large`, both run on emu8051-stc. Bytes are the code and "
         "initialised data in the HEX file, cycles the machine cycles to the end of "
         "the run (to 64).", "",
         f"ACK passes {sum(r['ack'][0] == 'pass' for r in rows)} of {len(rows)}, "
         f"SDCC {sum(r['sdcc'][0] == 'pass' for r in rows)}. Over the {len(both)} "
         f"tests both pass, ACK's images are {ratio(*tb)}x SDCC's size and take "
         f"{ratio(*tc)}x its cycles." + baseline(rows), "",
         "| test | ACK | SDCC | ACK bytes | SDCC bytes | ratio | ACK cycles | SDCC cycles | ratio |",
         "|---|---|---|---:|---:|---:|---:|---:|---:|"]
    for r in rows:
        L.append(f"| {r['test']} | {cell(r, 'ack')} | {cell(r, 'sdcc')} | "
                 f"{r.get('ackBytes', '-')} | {r.get('sdccBytes', '-')} | "
                 f"{ratio(r.get('ackBytes'), r.get('sdccBytes'))} | "
                 f"{r.get('ackCycles', '-')} | {r.get('sdccCycles', '-')} | "
                 f"{ratio(r.get('ackCycles'), r.get('sdccCycles'))} |")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    sys.exit(main())
