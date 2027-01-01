#!/usr/bin/env python3
"""Regression tests for util/ass (em_ass and maktab) hardening."""

import argparse
from pathlib import Path
import struct
import subprocess
import sys
import tempfile


# Compact EM opcodes and pseudos (h/em_spec.h, em_mnem.h, em_pseu.h).
MAGIC = struct.pack("<H", 173)
LAE, LOC, LOL, RET = 57, 69, 73, 88
BSS, CON, END, EXA, EXC, EXP, HOL, MES, PRO = (
    150, 151, 152, 153, 154, 155, 156, 159, 160
)
DNAM, CST2, CST4, PNAM, CEND = 244, 245, 246, 249, 255


def number(value: int) -> bytes:
    if -120 <= value < 120:
        return bytes([120 + value])
    if -32768 <= value <= 32767:
        return struct.pack("<Bh", CST2, value)
    return struct.pack("<Bi", CST4, value)


def sym(tag: int, name: bytes) -> bytes:
    return bytes([tag]) + number(len(name)) + name


def minimal_module(
    body: bytes = b"",
    proc_body: bytes | None = None,
    word: int = 4,
    ptr: int | None = None,
    include_mes: bool = True,
) -> bytes:
    if ptr is None:
        ptr = word
    mes = (
        bytes([MES]) + number(2) + number(word) + number(ptr) + bytes([CEND])
        if include_mes
        else b""
    )
    entry = sym(PNAM, b"_m_a_i_n")
    if proc_body is None:
        proc_body = bytes([LOC]) + number(0) + bytes([RET]) + number(word)
    prog = (
        bytes([EXP]) + entry
        + bytes([PRO]) + entry + number(0)
        + proc_body
        + bytes([END]) + number(0)
    )
    return MAGIC + mes + body + prog


def run_cmd(cmd: list[str], stdin_bytes: bytes | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        input=stdin_bytes,
        capture_output=True,
        timeout=15,
    )


def assert_no_sanitizer(res: subprocess.CompletedProcess, label: str) -> None:
    err = res.stderr.decode("utf-8", errors="replace")
    if res.returncode < 0:
        raise AssertionError(f"{label}: terminated by signal {-res.returncode}\n{err}")
    for marker in ("AddressSanitizer", "UndefinedBehaviorSanitizer", "runtime error:"):
        if marker in err:
            raise AssertionError(f"{label}: sanitizer triggered ({marker})\n{err}")


def check_em_ass(ass: Path, tmp: Path) -> int:
    passed = 0

    def run_ass(args: list[str], label: str) -> subprocess.CompletedProcess:
        res = run_cmd([str(ass), *args])
        assert_no_sanitizer(res, label)
        return res

    # 1. -U with no input must not divide by zero on wordsize == 0.
    out = tmp / "no_input.out"
    res = run_ass(["-U", "-o", str(out)], "no_input_unresolved")
    assert res.returncode != 0, "expected failure on empty -U invocation"
    assert b"missing size specification" in res.stderr, res.stderr
    assert not out.exists()
    passed += 1

    # 2. Dangling -o without output filename.
    res = run_ass(["-o"], "dangling_o")
    assert res.returncode != 0
    assert b"-o requires an output filename" in res.stderr, res.stderr
    passed += 1

    # 3. -d and -d -r on a valid module (previously NULL-dereferenced empty mglobs).
    valid_k = tmp / "valid.k"
    valid_k.write_bytes(minimal_module())
    for flags in (["-d"], ["-d", "-r"]):
        out = tmp / f"valid_{'_'.join(flags)}.out"
        res = run_ass([*flags, "-o", str(out), str(valid_k)], f"dump {' '.join(flags)}")
        assert res.returncode == 0, res.stderr
        assert out.exists()
        passed += 1

    # 4. -d on fatal error before any procedure (previously NULL-dereferenced pstate.s_locl).
    bad_k = tmp / "bad_before_proc.k"
    bad_k.write_bytes(MAGIC + bytes([254]))  # unknown byte at start of line
    out = tmp / "bad_before_proc.out"
    res = run_ass(["-d", "-o", str(out), str(bad_k)], "dump_fatal_before_proc")
    assert res.returncode != 0
    passed += 1

    # 5. Non-ASCII and long global symbol names (previously UB negative char shift in glohash).
    for name, sym_bytes in (
        ("nonascii_sym", b"s\x80\xff\xfe_test"),
        ("long_nonascii_sym", b"\x81\x92\xa3" * 60),
    ):
        sym_k = tmp / f"{name}.k"
        body = (
            bytes([EXA]) + sym(DNAM, sym_bytes)
            + sym(DNAM, sym_bytes) + bytes([CON]) + number(42) + bytes([CEND])
        )
        sym_k.write_bytes(minimal_module(body=body))
        out = tmp / f"{name}.out"
        res = run_ass(["-o", str(out), str(sym_k)], name)
        assert res.returncode == 0, res.stderr
        assert out.exists()
        passed += 1

    # 6. EXC where p1 fits inside procedure but p1 + p2 exceeds procedure lines
    #    (previously NULL-dereferenced b_lnp->instr_num in exchange()).
    exc_k = tmp / "exc_oob.k"
    exc_body = (
        bytes([LOC]) + number(1)
        + bytes([EXC]) + number(1) + number(5)
        + bytes([RET]) + number(4)
    )
    exc_k.write_bytes(minimal_module(proc_body=exc_body))
    out = tmp / "exc_oob.out"
    res = run_ass(["-o", str(out), str(exc_k)], "exc_past_proc_lines")
    assert res.returncode != 0
    assert b"Cannot perform exchange" in res.stderr, res.stderr
    passed += 1

    # 7. EXC with negative operands.
    for p1, p2 in ((-1, 1), (1, -1)):
        exc_neg = tmp / f"exc_neg_{p1}_{p2}.k"
        body = (
            bytes([LOC]) + number(1)
            + bytes([EXC]) + number(p1) + number(p2)
            + bytes([RET]) + number(4)
        )
        exc_neg.write_bytes(minimal_module(proc_body=body))
        out = tmp / f"exc_neg_{p1}_{p2}.out"
        res = run_ass(["-o", str(out), str(exc_neg)], f"exc_neg_{p1}_{p2}")
        assert res.returncode != 0
        assert b"negative exc argument" in res.stderr, res.stderr
        passed += 1

    # 8. EXC outside a procedure.
    exc_out = tmp / "exc_outside.k"
    exc_out.write_bytes(
        minimal_module(body=bytes([EXC]) + number(1) + number(1))
    )
    out = tmp / "exc_outside.out"
    res = run_ass(["-o", str(out), str(exc_out)], "exc_outside_proc")
    assert res.returncode != 0
    assert b"exc outside procedure" in res.stderr, res.stderr
    passed += 1

    # 9. Instruction before MES 2 (no wordsize/ptrsize set).
    no_mes = tmp / "no_mes.k"
    no_mes.write_bytes(MAGIC + bytes([LOC]) + number(0))
    out = tmp / "no_mes.out"
    res = run_ass(["-o", str(out), str(no_mes)], "instr_before_mes2")
    assert res.returncode != 0
    assert b"missing size specification" in res.stderr, res.stderr
    passed += 1

    # 10. HOL VALLOW out-of-range check (previously checked VAL1(CONST) == -49).
    hol_decl = bytes([HOL]) + number(4) + number(0) + number(0)
    hol_ok = tmp / "hol_ok.k"
    hol_ok.write_bytes(
        minimal_module(
            body=hol_decl,
            proc_body=bytes([LAE]) + number(0) + bytes([RET]) + number(4),
        )
    )
    out_ok = tmp / "hol_ok.out"
    res = run_ass(["-o", str(out_ok), str(hol_ok)], "hol_vallow_in_range")
    assert res.returncode == 0, res.stderr
    assert b"address exceeds holsize" not in res.stderr, res.stderr
    passed += 1

    hol_warn = tmp / "hol_warn.k"
    hol_warn.write_bytes(
        minimal_module(
            body=hol_decl,
            proc_body=bytes([LAE]) + number(8) + bytes([RET]) + number(4),
        )
    )
    out_warn = tmp / "hol_warn.out"
    res = run_ass(["-o", str(out_warn), str(hol_warn)], "hol_vallow_out_of_range")
    assert res.returncode == 0, res.stderr
    assert b"address exceeds holsize" in res.stderr, res.stderr
    passed += 1

    # 11. Negative OPMINI, OPSHORT, and OP32 encodings (no signed right-shift UB).
    neg_k = tmp / "neg_ops.k"
    neg_proc = (
        bytes([LOC]) + number(-1)       # OPMINI negative -> 0x98 (152)
        + bytes([LOC]) + number(-2)     # OPSHORT negative -> 0x9a, 0xfe (154, -2 & 0xff)
        + bytes([LOC]) + number(-256)   # OPSHORT negative -> 0x9a, 0x00 (154, -256 & 0xff)
        + bytes([LOL]) + number(-40)    # OPSHORT word-multiple negative (-10 words)
        + bytes([LOC]) + number(-100000)  # OP32 negative
        + bytes([RET]) + number(4)
    )
    neg_k.write_bytes(minimal_module(proc_body=neg_proc))
    out_neg = tmp / "neg_ops.out"
    res = run_ass(["-o", str(out_neg), str(neg_k)], "neg_opshort_op32")
    assert res.returncode == 0, res.stderr
    img = out_neg.read_bytes()
    # Header is 16 bytes + 8 * 4-byte ptr slots = 48 bytes; text starts at offset 48.
    text = img[48:]
    # LOC -1 => [152]; LOC -2 => [154, 0xfe]; LOC -256 => [154, 0x00]
    assert text[:5] == bytes([152, 154, 0xFE, 154, 0x00]), text[:16]
    passed += 1

    return passed


def check_maktab(maktab: Path, ip_spec: Path, tmp: Path) -> int:
    passed = 0

    def run_maktab(text: str, label: str) -> subprocess.CompletedProcess:
        inp = tmp / f"{label}.t"
        out = tmp / f"{label}.c"
        inp.write_text(text, encoding="ascii")
        res = run_cmd([str(maktab), str(inp), str(out)])
        assert_no_sanitizer(res, label)
        return res

    # 1. >=200-char identifier (previously OOB write at array[200]).
    res = run_maktab("a" * 260 + " - 0\n", "maktab_long_ident")
    assert res.returncode != 0
    assert b"Illegal mnemonic" in res.stderr, res.stderr
    passed += 1

    # 2. Mini/short range extending past opcode 255 (previously OOB codes[256]).
    res = run_maktab("loc mP 20 250\n", "maktab_opcode_oob")
    assert res.returncode != 0
    assert b"Opcode 256 out of range" in res.stderr, res.stderr
    passed += 1

    # 3. Duplicate long opcode diagnostic must name lcodes[icode], not codes[icode] (-1).
    res = run_maktab("loc 4 10\nlae 4 10\n", "maktab_dup_long_opcode")
    assert b"Long opcode 10 used by lae and loc" in res.stderr, res.stderr
    passed += 1

    # 4. Missing type flag must not propagate ILLGL (-1) into flags.
    res = run_maktab("loc P 10\n", "maktab_missing_type")
    assert res.returncode != 0
    assert b"Type must be specified" in res.stderr, res.stderr
    passed += 1

    # 5. Comment immediately attached to token and trailing whitespace before EOF.
    res = run_maktab("loc 4 10#attached comment\n   \t  ", "maktab_hash_eof")
    assert b"End of line expected" not in res.stderr, res.stderr
    passed += 1

    # 6. Real etc/ip_spec.t succeeds and produces valid table definitions.
    out_spec = tmp / "real_asstb.c"
    res = run_cmd([str(maktab), str(ip_spec), str(out_spec)])
    assert_no_sanitizer(res, "maktab_real_ip_spec")
    assert res.returncode == 0, res.stderr
    generated = out_spec.read_text(encoding="ascii")
    assert "char opchoice[]" in generated and "char *opindex[]" in generated
    passed += 1

    return passed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ass", type=Path, required=True, help="Path to em_ass binary")
    parser.add_argument("--maktab", type=Path, required=True, help="Path to maktab binary")
    parser.add_argument(
        "--ip-spec",
        type=Path,
        default=Path("etc/ip_spec.t"),
        help="Path to etc/ip_spec.t",
    )
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        ass_count = check_em_ass(args.ass, tmp)
        maktab_count = check_maktab(args.maktab, args.ip_spec, tmp)
    print(f"test-ass-hardening: {ass_count} em_ass + {maktab_count} maktab cases passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
