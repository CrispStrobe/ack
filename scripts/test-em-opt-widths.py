#!/usr/bin/env python3
"""Check compact EM rewrites on both optimizer paths, including 64-bit LDC."""

import argparse
from pathlib import Path
import struct
import subprocess


MAGIC = struct.pack("<H", 173)
LOC, RET = 69, 88
BSS, CON, END, EXA, EXC, EXP, HOL, MES, PRO = 150, 151, 152, 153, 154, 155, 156, 159, 160
ILB1, ILB2, DLB1, DLB2, DNAM, CST2, CST4 = 240, 241, 242, 243, 244, 245, 246
PNAM, SCON, ICON, RESERVED, CEND = 249, 250, 251, 254, 255


def number(value):
    if -120 <= value < 120:
        return bytes([120 + value])
    if -32768 <= value <= 32767:
        return struct.pack("<Bh", CST2, value)
    return struct.pack("<Bi", CST4, value)


# Each case gives the input instructions, return width and expected instructions.
# None means that the optimizer must leave the original sequence intact.
CASES = {
    4: [
        ("ldl 0; ldc 65536; mli 8; ldc 65536; mli 8", 8, None),
        ("ldl 0; ldc 65536; mlu 8; ldc 65536; mlu 8", 8, None),
        ("ldl 0; ldc 65535; mlu 8; ldc 65535; mlu 8", 8, None),
        ("ldl 0; ldc 2147483647; adu 8; ldc 1; adu 8", 8, None),
        ("ldl 0; ldc -2147483648; adu 8; ldc 1; sbu 8", 8, None),
        ("ldl 0; ldc 40000; mli 8; ldc 40000; mli 8", 8, "ldl 0; ldc 1600000000; mli 8"),
        ("ldl 0; ldc 123; mlu 8; ldc 123; mlu 8", 8, "ldl 0; ldc 15129; mlu 8"),
        ("ldl 0; ldc 10; adu 8; ldc 20; adu 8", 8, "ldl 0; ldc 30; adu 8"),
        ("lol 0; loc 65536; mli 4; loc 65536; mli 4", 4, None),
        ("loc 2147483647; inc", 4, None),
        ("loc 1; loc 32; sli 4", 4, None),
        ("loc 128; loc -1; sru 4", 4, None),
        ("loc 1; loc 3; sli 4", 4, "loc 8"),
        ("loc 128; loc 3; sru 4", 4, "loc 16"),
        ("loc -8; loc 2; sri 4", 4, "loc -2"),
    ],
    2: [
        ("ldl 0; ldc 65535; mlu 4; ldc 65535; mlu 4", 4, "ldl 0; ldc -131071; mlu 4"),
    ],
}


def fixture(word, cases):
    lines = [f" mes 2,{word},{word}"]
    for index, (body, width, _) in enumerate(cases):
        lines.extend([f" exp $p{index}", f" pro $p{index},0"])
        lines.extend(" " + op for op in body.split("; "))
        lines.extend([f" ret {width}", " end 0"])
    return "\n".join(lines) + "\n"


def verify(path, cases):
    lines = [s.strip() for s in path.read_text().splitlines()]
    for index, (body, width, expected) in enumerate(cases):
        start = lines.index(f"pro $p{index},0") + 1
        end = lines.index("end 0", start)
        actual = [op for op in lines[start:end] if not op.startswith("mes ")]
        want = (expected or body).split("; ") + [f"ret {width}"]
        if actual != want:
            raise SystemExit(f"{path.name}: {body} expected {want}, got {actual}")


def check_long_string_and_symbols(tools, out):
    """Verify >32767-byte strings and >100-byte distinct identifiers survive both optimizers."""
    mes = bytes([MES]) + number(2) + number(4) + number(4) + bytes([CEND])
    payload = b"A" * 40000
    sym1 = b"long_symbol_" + b"x" * 140 + b"_alpha"
    sym2 = b"long_symbol_" + b"x" * 140 + b"_omega"
    compact_in = (
        MAGIC + mes
        + bytes([EXA, DNAM]) + number(len(sym1)) + sym1
        + bytes([EXA, DNAM]) + number(len(sym2)) + sym2
        + bytes([DNAM]) + number(len(sym1)) + sym1
        + bytes([CON, SCON]) + number(len(payload)) + payload + bytes([CEND])
        + bytes([DNAM]) + number(len(sym2)) + sym2
        + bytes([CON]) + number(42) + bytes([CEND])
    )
    src = out / "long-str-sym.k"
    src.write_bytes(compact_in)
    for name in ("em_opt", "em_opt2"):
        res = subprocess.run([tools / name, src], check=True, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, cwd=out, timeout=15)
        out_k = out / f"{name}-long.m"
        out_k.write_bytes(res.stdout)
        # Ensure em_decode parses the full 40000-byte string and both distinct symbols cleanly.
        dec = out / f"{name}-long.e"
        subprocess.run([tools / "em_decode", out_k, dec], check=True, cwd=out, timeout=15)
        text = dec.read_text()
        if sym1.decode() not in text or sym2.decode() not in text:
            raise SystemExit(f"{name}: lost distinct >100-byte symbol names")
        if payload.decode() not in text:
            raise SystemExit(f"{name}: corrupted 40000-byte string literal")
    print("em_opt/em_opt2: 40000-byte string and >100-byte symbol checks passed")


def check_malformed_inputs(tools, out):
    """Verify malformed compact EM exits cleanly with status 1 (never abort/hang/OOM)."""
    mes4 = bytes([MES]) + number(2) + number(4) + number(4) + bytes([CEND])
    pro_hdr = bytes([PRO, PNAM]) + number(4) + b"main" + number(0)
    cases = [
        ("truncated ilb1", MAGIC + mes4 + pro_hdr + bytes([ILB1]), b"unexpected EOF"),
        ("truncated dlb1", MAGIC + mes4 + bytes([EXA, DLB1]), b"unexpected EOF"),
        ("truncated ident", MAGIC + mes4 + bytes([EXA, DNAM]) + number(5) + b"ab", b"unexpected EOF"),
        ("truncated string", MAGIC + mes4 + bytes([CON, SCON]) + number(5) + b"ab", b"unexpected EOF"),
        ("negative ident len", MAGIC + mes4 + bytes([EXA, DNAM]) + number(-1), b"identifier too long"),
        ("oversized ident", MAGIC + mes4 + bytes([EXA, DNAM]) + number(513) + b"a" * 513, b"identifier too long"),
        ("negative string len", MAGIC + mes4 + bytes([CON, SCON]) + number(-1), b"negative string length"),
        ("negative dlb2", MAGIC + mes4 + bytes([EXA, DLB2]) + struct.pack("<h", -1), b"illegal data label"),
        ("negative ilb2", MAGIC + mes4 + pro_hdr + bytes([ILB2]) + struct.pack("<h", -1), b"illegal instruction label"),
        ("end missing arg", MAGIC + mes4 + pro_hdr + bytes([END]), b"unexpected EOF"),
        ("end bad tag", MAGIC + mes4 + pro_hdr + bytes([END, RESERVED]), b"bad argument of END"),
        ("end symbol tag", MAGIC + mes4 + pro_hdr + bytes([END, DNAM]) + number(1) + b"x", b"bad argument of END"),
        ("bss bad flag 2", MAGIC + mes4 + bytes([BSS]) + number(4) + number(0) + number(2), b"bad BSS initialization flag"),
        ("bss bad flag -1", MAGIC + mes4 + bytes([BSS]) + number(4) + number(0) + number(-1), b"bad BSS initialization flag"),
        ("hol symbol flag", MAGIC + mes4 + bytes([HOL]) + number(4) + number(0) + bytes([DNAM]) + number(1) + b"x", b"offset expected"),
        ("bss reserved flag", MAGIC + mes4 + bytes([BSS]) + number(4) + number(0) + bytes([RESERVED]), b"unknown byte in arglist"),
        ("bss short arglist", MAGIC + mes4 + bytes([BSS]) + number(4) + bytes([CEND]), b"too few parameters"),
        ("bss negative size", MAGIC + mes4 + bytes([BSS]) + number(-4) + number(0) + number(0), b"bad BSS size"),
        ("icon zero size", MAGIC + mes4 + bytes([CON, ICON]) + number(0) + number(1) + b"0" + bytes([CEND]), b"bad constant size"),
        ("emx zero word", MAGIC + bytes([MES]) + number(2) + number(0) + number(4) + bytes([CEND]), b"bad word or pointer size"),
        ("exc out of range", MAGIC + mes4 + pro_hdr + bytes([EXC]) + number(5) + number(5) + bytes([END]) + number(0), b"EXC out of range"),
        ("exc negative", MAGIC + mes4 + pro_hdr + bytes([EXC]) + number(-1) + number(1) + bytes([END]) + number(0), b"bad EXC count"),
    ]
    bad = out / "malformed.k"
    for name in ("em_opt", "em_opt2"):
        for case_name, data, expected in cases:
            bad.write_bytes(data)
            res = subprocess.run([tools / name, bad], stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, cwd=out, timeout=10)
            if res.returncode != 1 or expected not in res.stderr:
                raise SystemExit(
                    f"{name} {case_name}: exit {res.returncode}, expected {expected!r}, stderr {res.stderr!r}"
                )
        print(f"{name}: {len(cases)} malformed compact EM refusal checks passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=Path(".obj/em-opt-widths"))
    args = parser.parse_args()
    tools = args.staging.resolve() / "lib/ack"
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)

    def run(name, *paths):
        return subprocess.run([tools / name, *paths], check=True, stdout=subprocess.PIPE,
                              cwd=out, timeout=15).stdout

    for word, cases in CASES.items():
        source, compact = out / f"word{word}.e", out / f"word{word}.k"
        source.write_text(fixture(word, cases))
        run("em_encode", source, compact)
        for name in ("em_opt", "em_opt2"):
            binary = out / f"{name}-{word}.m"
            decoded = binary.with_suffix(".e")
            binary.write_bytes(run(name, compact))
            run("em_decode", binary, decoded)
            verify(decoded, cases)
            print(f"{name} word size {word}: {len(cases)} width checks passed")

    check_long_string_and_symbols(tools, out)
    check_malformed_inputs(tools, out)


if __name__ == "__main__":
    main()
