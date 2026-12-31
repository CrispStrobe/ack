#!/usr/bin/env python3
"""Regression tests for modules/src/read_em (compact + textual) and em_encode/em_decode."""

import argparse
import os
from pathlib import Path
import struct
import subprocess
import tempfile

# Compact EM encoding constants (matching generated em_spec.h, em_pseu.h, em_mnem.h).
SP_MAGIC = 173
SP_FMNEM = 1
SP_LMNEM = 133
SP_FPSEU = 150
SP_LPSEU = 161
SP_FCST0 = 0
SP_ZCST0 = 120
SP_NCST0 = 240
SP_FSPEC = 240

SP_ILB1 = 240
SP_ILB2 = 241
SP_DLB1 = 242
SP_DLB2 = 243
SP_DNAM = 244
SP_CST2 = 245
SP_CST4 = 246
SP_CST8 = 247
SP_DOFF = 248
SP_PNAM = 249
SP_SCON = 250
SP_ICON = 251
SP_UCON = 252
SP_FCON = 253
SP_RESERVED = 254
SP_CEND = 255

# Pseudo opcodes (from generated em_pseu.h).
PS_BSS = 150
PS_CON = 151
PS_END = 152
PS_EXA = 153
PS_EXC = 154
PS_EXP = 155
PS_HOL = 156
PS_INA = 157
PS_INP = 158
PS_MES = 159
PS_PRO = 160
PS_ROM = 161

# Mnemonic opcodes (from generated em_mnem.h).
OP_BRA = 18
OP_LAE = 57
OP_LDC = 60
OP_LOC = 69
OP_RET = 88


def magic():
    return struct.pack("<H", SP_MAGIC)


def cst0(n):
    assert -120 <= n <= 119
    return bytes([SP_ZCST0 + n])


def cst2(n):
    return bytes([SP_CST2]) + struct.pack("<h", n)


def cst4(n):
    return bytes([SP_CST4]) + struct.pack("<i", n)


def raw_u16(tag, val):
    return bytes([tag]) + struct.pack("<H", val)


def ident(tag, data):
    if isinstance(data, str):
        data = data.encode("ascii")
    return bytes([tag]) + cst2(len(data)) + data


def mes2(wsize, psize):
    return (
        magic()
        + bytes([PS_MES])
        + cst0(2)
        + cst2(wsize)
        + cst2(psize)
        + bytes([SP_CEND])
    )


def pro_f(nlocals=0):
    return bytes([PS_PRO]) + ident(SP_PNAM, "f") + cst0(nlocals)


def run_tool(tool, infile, outfile=None, env=None):
    cmd = [str(tool), str(infile)]
    if outfile is not None:
        cmd.append(str(outfile))
    return subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        timeout=15,
    )


def check_roundtrips(tools, work, env):
    fixtures = {
        "em22": (
            " mes 2,2,2\n"
            " exp $f\n"
            " pro $f,4\n"
            "1\n"
            " loc -32768\n"
            " loc 32767\n"
            " bra *1\n"
            " ret 2\n"
            " end 4\n"
        ),
        "em44": (
            " mes 2,4,4\n"
            "# 42 \"roundtrip.c\"\n"
            " exa sym\n"
            "sym\n"
            " con 1,2,-2147483648,2147483647\n"
            " con 'hello\\0world',\"abc\"\n"
            " con 123I4,456U4,+1.5F8,-infF8,+nanF4\n"
            "100\n"
            " rom sym+16,sym-8,.32767+4,.32767-4\n"
            " bss 16,0,0\n"
            " hol 8,1,1\n"
            " exp $f\n"
            " pro $f,?\n"
            " loc (2+3)*4-10/2+7%3\n"
            " lae sym+12\n"
            " ret 4\n"
            " end ?\n"
        ),
        "em44w": (
            " mes 2,4,8\n"
            " exp $w\n"
            " pro $w,0\n"
            " ldc -2147483648\n"
            " ret 8\n"
            " end 0\n"
        ),
        "em64": (
            " mes 2,8,8\n"
            " exp $g\n"
            " pro $g,0\n"
            " loc 42\n"
            " ret 8\n"
            " end 0\n"
        ),
    }

    for name, src in fixtures.items():
        e1 = work / f"rt_{name}_1.e"
        k1 = work / f"rt_{name}_1.k"
        e2 = work / f"rt_{name}_2.e"
        k2 = work / f"rt_{name}_2.k"
        e1.write_text(src)

        r = run_tool(tools / "em_encode", e1, k1, env=env)
        if r.returncode != 0:
            raise SystemExit(
                f"roundtrip {name}: em_encode #1 failed ({r.returncode}): {r.stderr.decode(errors='replace')}"
            )
        r = run_tool(tools / "em_decode", k1, e2, env=env)
        if r.returncode != 0:
            raise SystemExit(
                f"roundtrip {name}: em_decode failed ({r.returncode}): {r.stderr.decode(errors='replace')}"
            )
        r = run_tool(tools / "em_encode", e2, k2, env=env)
        if r.returncode != 0:
            raise SystemExit(
                f"roundtrip {name}: em_encode #2 failed ({r.returncode}): {r.stderr.decode(errors='replace')}"
            )
        if k1.read_bytes() != k2.read_bytes():
            raise SystemExit(f"roundtrip {name}: re-encoded compact EM differs")

    return len(fixtures)


def compact_malformed_cases():
    hdr = mes2(4, 4)
    return [
        ("empty_file", b"", "Unexpected EOF"),
        ("short_magic_1byte", bytes([SP_MAGIC]), "Unexpected EOF"),
        ("bad_magic", b"\x00\x00", "Illegal magic word"),
        ("trunc_cst2_0", hdr + pro_f() + bytes([OP_LOC, SP_CST2]), "Unexpected EOF"),
        ("trunc_cst2_1", hdr + pro_f() + bytes([OP_LOC, SP_CST2, 0x01]), "Unexpected EOF"),
        ("trunc_cst4_0", hdr + pro_f() + bytes([OP_LOC, SP_CST4]), "Unexpected EOF"),
        ("trunc_cst4_1", hdr + pro_f() + bytes([OP_LOC, SP_CST4, 0x01]), "Unexpected EOF"),
        ("trunc_cst4_2", hdr + pro_f() + bytes([OP_LOC, SP_CST4, 0x01, 0x02]), "Unexpected EOF"),
        ("trunc_cst4_3", hdr + pro_f() + bytes([OP_LOC, SP_CST4, 0x01, 0x02, 0x03]), "Unexpected EOF"),
        ("trunc_ilb1_op", hdr + bytes([PS_CON, SP_ILB1]), "Unexpected EOF"),
        ("trunc_ilb2_op", hdr + bytes([PS_CON, SP_ILB2, 0x01]), "Unexpected EOF"),
        ("neg_ilb2_op", hdr + bytes([PS_CON]) + raw_u16(SP_ILB2, 0xFFFF), "Illegal instruction label"),
        ("trunc_dlb1_op", hdr + pro_f() + bytes([OP_LAE, SP_DLB1]), "Unexpected EOF"),
        ("trunc_dlb2_op", hdr + pro_f() + bytes([OP_LAE, SP_DLB2, 0x01]), "Unexpected EOF"),
        ("neg_dlb2_op", hdr + pro_f() + bytes([OP_LAE]) + raw_u16(SP_DLB2, 0xFFFF), "Illegal data label"),
        ("trunc_ilb1_def", hdr + pro_f() + bytes([SP_ILB1]), "Unexpected EOF"),
        ("trunc_ilb2_def", hdr + pro_f() + bytes([SP_ILB2, 0x01]), "Unexpected EOF"),
        ("neg_ilb2_def", hdr + pro_f() + raw_u16(SP_ILB2, 0xFFFF), "Illegal instruction label definition"),
        ("trunc_dlb1_def", hdr + bytes([SP_DLB1]), "Unexpected EOF"),
        ("trunc_dlb2_def", hdr + bytes([SP_DLB2, 0x01]), "Unexpected EOF"),
        ("neg_dlb2_def", hdr + raw_u16(SP_DLB2, 0xFFFF), "Illegal data label definition"),
        ("trunc_scon_payload", hdr + bytes([PS_CON, SP_SCON]) + cst2(10) + b"abc", "Unexpected EOF"),
        ("neg_scon_len", hdr + bytes([PS_CON, SP_SCON]) + cst2(-1) + bytes([SP_CEND]), "Negative length in string"),
        ("huge_scon_len", hdr + bytes([PS_CON, SP_SCON]) + cst4(0x7FFFFFFF) + bytes([SP_CEND]), "String too long"),
        ("neg_pnam_len", hdr + bytes([PS_EXP, SP_PNAM]) + cst2(-1), "Negative length in string"),
        ("empty_pnam", hdr + bytes([PS_EXP]) + ident(SP_PNAM, b""), "Illegal identifier"),
        ("nonascii_dnam", hdr + bytes([PS_EXA]) + ident(SP_DNAM, b"\xffabc"), "Illegal identifier"),
        ("unterminated_mes", magic() + bytes([PS_MES]) + cst0(2) + cst0(4) + cst0(4), "Unexpected EOF"),
        ("unterminated_con", hdr + bytes([PS_CON]) + cst0(1), "Unexpected EOF"),
        ("unterminated_rom", hdr + bytes([PS_ROM]) + cst0(1), "Unexpected EOF"),
        ("nested_doff_20000", hdr + bytes([PS_CON]) + bytes([SP_DOFF]) * 20000, "Bad argument type"),
        ("nested_icon_20000", hdr + bytes([PS_CON]) + bytes([SP_ICON]) * 20000, "Bad argument type"),
        ("cst8_unsupported_tag", hdr + pro_f() + bytes([OP_LOC, SP_CST8]), "Bad argument type"),
        ("reserved_tag_254", hdr + pro_f() + bytes([OP_LOC, SP_RESERVED]), "Bad argument type"),
        ("bad_arg_pnam_for_cst", hdr + pro_f() + bytes([OP_LOC]) + ident(SP_PNAM, "x"), "Bad argument type"),
        ("bad_arg_cend_for_cst", hdr + pro_f() + bytes([OP_LOC, SP_CEND]), "Bad argument type"),
        ("icon_zero_size", hdr + bytes([PS_CON, SP_ICON]) + cst0(0) + cst0(1) + b"1" + bytes([SP_CEND]), "Illegal constant size"),
        ("icon_neg_size", hdr + bytes([PS_CON, SP_ICON]) + cst0(-4) + cst0(1) + b"1" + bytes([SP_CEND]), "Illegal constant size"),
        ("ucon_zero_size", hdr + bytes([PS_CON, SP_UCON]) + cst0(0) + cst0(1) + b"1" + bytes([SP_CEND]), "Illegal constant size"),
        ("fcon_neg_size", hdr + bytes([PS_CON, SP_FCON]) + cst0(-8) + cst0(3) + b"1.0" + bytes([SP_CEND]), "Illegal constant size"),
        ("ms_emx_wsize_0", mes2(0, 4) + pro_f() + bytes([OP_LOC]) + cst0(1), "Illegal wordsize in ms_emx"),
        ("ms_emx_wsize_neg", mes2(-1, 4) + pro_f() + bytes([OP_LOC]) + cst0(1), "Illegal wordsize in ms_emx"),
        ("ms_emx_wsize_3", mes2(3, 4) + pro_f() + bytes([OP_LOC]) + cst0(1), "Illegal wordsize in ms_emx"),
        ("ms_emx_wsize_5", mes2(5, 4) + pro_f() + bytes([OP_LOC]) + cst0(1), "Illegal wordsize in ms_emx"),
        ("ms_emx_psize_0", mes2(4, 0) + pro_f() + bytes([OP_LOC]) + cst0(1), "Illegal pointersize in ms_emx"),
        ("ms_emx_psize_neg", mes2(4, -2) + pro_f() + bytes([OP_LOC]) + cst0(1), "Illegal pointersize in ms_emx"),
        ("ms_emx_psize_7", mes2(4, 7) + pro_f() + bytes([OP_LOC]) + cst0(1), "Illegal pointersize in ms_emx"),
        ("bss_neg_size", hdr + bytes([PS_BSS]) + cst0(-4) + cst0(0) + cst0(0), "Negative hol/bss size"),
        ("hol_bad_init_2", hdr + bytes([PS_HOL]) + cst0(4) + cst0(0) + cst0(2), "Third argument of hol/bss not 0/1"),
        ("hol_bad_init_neg", hdr + bytes([PS_HOL]) + cst0(4) + cst0(0) + cst0(-1), "Third argument of hol/bss not 0/1"),
        ("pro_neg_locals", hdr + pro_f(-4), "Negative number of locals in pro"),
        ("unused_mnem_134", hdr + bytes([134]), "Unknown opcode"),
        ("unused_mnem_149", hdr + bytes([149]), "Unknown opcode"),
        ("unused_pseu_162", hdr + bytes([162]), "Unknown opcode"),
        ("unused_pseu_179", hdr + bytes([179]), "Unknown opcode"),
        ("unknown_opcode_255", hdr + bytes([255]), "Unknown opcode"),
    ]


def textual_malformed_cases():
    hdr = " mes 2,4,4\n"
    return [
        ("missing_mes2", " exp $f\n pro $f,0\n end 0\n", "EM code should start with mes 2"),
        ("long_unknown_mnemonic", hdr + " " + "a" * 60 + "\n", "bad mnemonic"),
        ("line_dir_long_filename", hdr + '# 1 "' + "x" * 300 + '"\n', "filename too long"),
        ("line_dir_bad_filename_arg", hdr + "# 1 42\n", "Bad argument type"),
        ("line_dir_missing_filename", hdr + "# 1\n", "Bad argument type"),
        ("div_by_zero", hdr + " pro $f,0\n loc 1/0\n end 0\n", "division by zero"),
        ("mod_by_zero", hdr + " pro $f,0\n loc 1%0\n end 0\n", "division by zero"),
        ("int_min_div_neg1", hdr + " pro $f,0\n loc (-9223372036854775807-1)/-1\n end 0\n", "arithmetic overflow"),
        ("expr_add_overflow", hdr + " pro $f,0\n loc 9223372036854775807+1\n end 0\n", "arithmetic overflow"),
        ("expr_sub_overflow", hdr + " pro $f,0\n loc (-9223372036854775807-1)-1\n end 0\n", "arithmetic overflow"),
        ("expr_mul_overflow", hdr + " pro $f,0\n loc 9223372036854775807*2\n end 0\n", "arithmetic overflow"),
        ("literal_overflow", hdr + " pro $f,0\n loc 99999999999999999999999999999\n end 0\n", "constant out of range"),
        ("deep_parens", hdr + " pro $f,0\n loc " + "(" * 600 + "1" + ")" * 600 + "\n end 0\n", "expression too deeply nested"),
        ("icon_zero_size", hdr + " con 1I0\n", "positive constant size expected"),
        ("icon_neg_size", hdr + " con 1I-4\n", "positive constant size expected"),
        ("ucon_zero_size", hdr + " con 1U0\n", "positive constant size expected"),
        ("fcon_zero_size", hdr + " con 1.0F0\n", "positive constant size expected"),
        ("icon_ident_size", hdr + " con 1Ifoo\n", "Bad argument type"),
        ("label_def_neg", hdr + "-1\n", "label out of range"),
        ("label_def_oob", hdr + "32768\n", "Bad argument type"),
        ("dlb_oob", hdr + " con .32768\n", "label out of range"),
        ("ilb_oob", hdr + " pro $f,0\n bra *32768\n end 0\n", "label out of range"),
        ("dlb_neg", hdr + " con .-1\n", "label out of range"),
        ("ilb_neg", hdr + " pro $f,0\n bra *-1\n end 0\n", "label out of range"),
        ("ms_emx_wsize_0", " mes 2,0,4\n pro $f,0\n loc 1\n end 0\n", "Illegal wordsize in ms_emx"),
        ("ms_emx_wsize_neg", " mes 2,-1,4\n pro $f,0\n loc 1\n end 0\n", "Illegal wordsize in ms_emx"),
        ("ms_emx_psize_0", " mes 2,4,0\n pro $f,0\n loc 1\n end 0\n", "Illegal pointersize in ms_emx"),
        ("ms_emx_wsize_3", " mes 2,3,4\n pro $f,0\n loc 1\n end 0\n", "Illegal wordsize in ms_emx"),
        ("bss_neg_size", hdr + " bss -4,0,0\n", "Negative hol/bss size"),
        ("hol_bad_init", hdr + " hol 4,0,2\n", "Third argument of hol/bss not 0/1"),
        ("pro_neg_locals", hdr + " pro $f,-4\n end 0\n", "Negative number of locals in pro"),
        ("unterminated_string", hdr + ' con "hello\n', "non-terminated string"),
        ("missing_f_suffix", hdr + " con 1.5\n", "'F' expected"),
    ]


def check_refusals(tool, kind, cases, work, env):
    for name, payload, expected in cases:
        infile = work / f"bad_{kind}_{name}.in"
        outfile = work / f"bad_{kind}_{name}.out"
        if isinstance(payload, bytes):
            infile.write_bytes(payload)
        else:
            infile.write_text(payload)
        r = run_tool(tool, infile, outfile, env=env)
        stderr = r.stderr.decode(errors="replace")
        if r.returncode <= 0:
            raise SystemExit(
                f"{kind}/{name}: expected clean non-zero exit (>0), got {r.returncode}\n"
                f"stderr: {stderr}"
            )
        if "Sanitizer" in stderr or "runtime error:" in stderr:
            raise SystemExit(
                f"{kind}/{name}: sanitizer error detected:\n{stderr}"
            )
        if expected not in stderr:
            raise SystemExit(
                f"{kind}/{name}: expected diagnostic {expected!r}, got:\n{stderr}"
            )
    return len(cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", required=True, type=Path)
    args = parser.parse_args()

    tools = args.staging.resolve() / "lib/ack"
    env = os.environ.copy()
    env.setdefault("ASAN_OPTIONS", "detect_leaks=0")
    env.setdefault("UBSAN_OPTIONS", "halt_on_error=1:print_stacktrace=1")

    with tempfile.TemporaryDirectory(prefix="ack-read-em-") as tmp:
        work = Path(tmp)
        n_rt = check_roundtrips(tools, work, env)
        n_k = check_refusals(tools / "em_decode", "compact", compact_malformed_cases(), work, env)
        n_e = check_refusals(tools / "em_encode", "textual", textual_malformed_cases(), work, env)

    print(
        f"read_em regression suite passed: {n_rt} round-trips, "
        f"{n_k} compact refusals, {n_e} textual refusals "
        f"({n_rt + n_k + n_e} total cases)."
    )


if __name__ == "__main__":
    main()
