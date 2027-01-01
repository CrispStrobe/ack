#!/usr/bin/env python3
"""Regression tests for util/int (em_int) loader, CLI, logging, and disassembler hardening."""

import argparse
from pathlib import Path
import struct
import subprocess
import sys
import tempfile


def make_eout(
    *,
    text: bytes = b"\xc5",  # ret 0 (mini opcode 197)
    ndata: int = 1,
    gda: bytes = b"\x01\x02",  # 2 uninitialized 4-byte words = 8 bytes (LIN + FIL)
    nproc: int = 1,
    entry: int = 0,
    szdata: int = 8,
    wsize: int = 4,
    psize: int = 4,
    flags: int = 0,
    procs: bytes | None = None,
) -> bytes:
    hdr1 = struct.pack("<8H", 0x0EAD, flags, 0, 3, wsize, psize, 0, 0)
    fmt = "<8H" if psize == 2 else "<8I"
    hdr2 = struct.pack(fmt, len(text), ndata, nproc, entry, 1, szdata, 0, 0)
    if procs is None:
        pfmt = "<2H" if psize == 2 else "<2I"
        procs = struct.pack(pfmt, 0, 0) * nproc
    return hdr1 + hdr2 + text + gda + procs


def assert_no_sanitizer(res: subprocess.CompletedProcess, label: str) -> None:
    err = res.stderr.decode("utf-8", errors="replace")
    if res.returncode < 0:
        raise AssertionError(f"{label}: terminated by signal {-res.returncode}\n{err}")
    for marker in ("AddressSanitizer", "UndefinedBehaviorSanitizer", "runtime error:"):
        if marker in err:
            raise AssertionError(f"{label}: sanitizer triggered ({marker})\n{err}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--int", dest="em_int", type=Path, required=True, help="Path to em_int binary")
    args = parser.parse_args()
    em_int = args.em_int.resolve()

    passed = 0
    with tempfile.TemporaryDirectory() as td_str:
        td = Path(td_str)

        def run_int(cli_args: list[str], label: str, blob: bytes | None = None) -> subprocess.CompletedProcess:
            cmd = [str(em_int), *cli_args]
            if blob is not None:
                p = td / f"{label}.out"
                p.write_bytes(blob)
                cmd.append(str(p))
            res = subprocess.run(cmd, cwd=td, capture_output=True, timeout=15)
            assert_no_sanitizer(res, label)
            return res

        valid = make_eout()

        # 1. Negative/out-of-range -I (previously UBSan shift exponent -1).
        for bad_opt in ("-I-1", "-I16", "-Iabc"):
            res = run_int([bad_opt], f"bad_{bad_opt}", valid)
            assert res.returncode != 0
            assert b"bad option" in res.stderr, res.stderr
            passed += 1

        # 2. Negative -W (previously OOB write warnmask[-1]).
        for bad_opt in ("-W-1", "-Wabc"):
            res = run_int([bad_opt], f"bad_{bad_opt}", valid)
            assert res.returncode != 0
            assert b"bad option" in res.stderr, res.stderr
            passed += 1

        # 3. Negative -h, -s, -r options.
        for bad_opt in ("-h-1", "-s-1", "-r-1"):
            res = run_int([bad_opt], f"bad_{bad_opt}", valid)
            assert res.returncode != 0
            assert b"bad option" in res.stderr, res.stderr
            passed += 1

        # 4. Malformed logmask strings (previously OOB read past NUL / before start).
        for label, opt in (
            ("logmask_nodigit", "L=abc"),
            ("logmask_leading_dash", "L=-z9"),
            ("logmask_trailing_dash", "L=a-9"),
            ("logmask_reversed_range", "L=z-a9"),
        ):
            res = run_int([opt], label, valid)
            assert res.returncode != 0
            assert b"Bad logmask" in res.stderr, res.stderr
            passed += 1

        # 5. Valid logmask works with -d.
        res = run_int(["L=a-z1", "-d"], "logmask_valid", valid)
        assert res.returncode == 0, res.stderr
        passed += 1

        # 6. rd_repeat heap buffer overflow (count repeats past SZDATA).
        gda_repeat_ovf = bytes([1, 1, 0]) + struct.pack("<I", 2000)
        res = run_int([], "rd_repeat_overflow", make_eout(ndata=2, gda=gda_repeat_ovf, szdata=8))
        assert res.returncode != 0
        assert b"Global data initializer exceeds SZDATA" in res.stderr, res.stderr
        passed += 1

        # 7. rd_descr direct overflow past SZDATA.
        gda_descr_ovf = bytes([1, 10])  # 10 words = 40 bytes > SZDATA(8)
        res = run_int([], "rd_descr_overflow", make_eout(ndata=1, gda=gda_descr_ovf, szdata=8))
        assert res.returncode != 0
        assert b"Global data initializer exceeds SZDATA" in res.stderr, res.stderr
        passed += 1

        # 8. Header validation: SZDATA too small for LIN+FIL, NTEXT > max, NPROC == 0 / huge.
        res = run_int([], "bad_szdata_small", make_eout(ndata=0, gda=b"", szdata=4))
        assert res.returncode != 0
        assert b"Bad data size" in res.stderr, res.stderr
        passed += 1

        res = run_int([], "bad_ntext_huge", make_eout(text=b"", ndata=0, gda=b"", szdata=8)
                      [:16] + struct.pack("<8I", 0x90000000, 0, 1, 0, 1, 8, 0, 0))
        assert res.returncode != 0
        assert b"Bad text size" in res.stderr, res.stderr
        passed += 1

        res = run_int([], "bad_nproc_zero",
                      struct.pack("<8H", 0x0EAD, 0, 0, 3, 4, 4, 0, 0)
                      + struct.pack("<8I", 1, 1, 0, 0, 1, 8, 0, 0))
        assert res.returncode != 0
        assert b"Bad procedure count" in res.stderr, res.stderr
        passed += 1

        # 9. Disassembler: negative shortie (loc sN), 2-byte negative (loc 2),
        #    4-byte negative (ESC_L loc 4), and truncated final instructions.
        for label, code, expected in (
            ("disasm_neg_sN", bytes([154, 0xFE]), b"LOC -2"),
            ("disasm_trunc_sN", bytes([154]), b"LOC -256"),
            ("disasm_trunc_l2", bytes([151, 0xFF]), b"LOC"),
            ("disasm_trunc_esc", bytes([255]), b"LDC 0"),
            ("disasm_bad_opcode", bytes([254, 254]), b"bad opcode"),
            ("disasm_neg_l4", bytes([255, 10, 0xFF, 0xFE, 0x79, 0x60]), b"LOC -100000"),
        ):
            res = run_int(["-d"], label, make_eout(text=code))
            assert res.returncode == 0, res.stderr
            assert expected in res.stdout, (label, res.stdout)
            passed += 1

        # 10. Corrupted FIL pointer in GDA (out of bounds + unterminated) during warning/trap.
        # GDA: 1 word LIN=1, 1 data pointer FIL=0x7fff0000 (out of data bounds),
        # text executes an illegal opcode to trigger trap/position() formatting.
        gda_bad_fil = bytes([3, 1]) + struct.pack("<I", 1) + bytes([4, 1]) + struct.pack("<I", 0x7FFF0000)
        res = run_int([], "bad_fil_oob", make_eout(text=bytes([254, 254]), ndata=2, gda=gda_bad_fil, szdata=8))
        assert res.returncode != 0
        assert b"<unknown>" in res.stderr or b"trap" in res.stderr.lower(), res.stderr
        passed += 1

        # 11. Long filename (>300 bytes) in GDA must not overflow position()'s buff[300].
        long_name = b"a" * 350 + b"\x00"
        # Align SZDATA to multiple of 4: 8 + 352 = 360
        gda_long_fil = (
            bytes([3, 1]) + struct.pack("<I", 7)
            + bytes([4, 1]) + struct.pack("<I", 8)
            + bytes([2, 200]) + b"a" * 200
            + bytes([2, 152]) + b"a" * 150 + b"\x00\x00"
        )
        res = run_int([], "long_fil_position", make_eout(text=bytes([254, 254]), ndata=4, gda=gda_long_fil, szdata=360))
        assert res.returncode != 0
        passed += 1

    print(f"test-int-hardening: {passed} em_int cases passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
