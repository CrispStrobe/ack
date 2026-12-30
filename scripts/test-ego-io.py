#!/usr/bin/env python3
"""Regression tests for util/ego compact-EM I/O (ic, share, ca) and long strings/symbols."""

import argparse
import os
from pathlib import Path
import struct
import subprocess
import tempfile

# Compact EM encoding constants (matching generated em_spec.h, em_pseu.h, em_mnem.h).
SP_MAGIC = 173
SP_ZCST0 = 120

SP_ILB1 = 240
SP_ILB2 = 241
SP_DLB1 = 242
SP_DLB2 = 243
SP_DNAM = 244
SP_CST2 = 245
SP_CST4 = 246
SP_DOFF = 248
SP_PNAM = 249
SP_SCON = 250
SP_ICON = 251
SP_UCON = 252
SP_FCON = 253
SP_RESERVED = 254
SP_CEND = 255

PS_BSS = 150
PS_CON = 151
PS_END = 152
PS_EXA = 153
PS_EXP = 155
PS_HOL = 156
PS_MES = 159
PS_PRO = 160
PS_ROM = 161

OP_LAE = 57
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


def mes2(wsize=4, psize=4):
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


def run_ego(staging, infile, outfile, env, descr="em44.descr"):
    cmd = [
        str(staging / "lib/ack/em_ego"),
        "-P",
        str(staging / "lib/ack/ego"),
        "-M",
        str(staging / "share/ack/ego" / descr),
        "-O2",
        str(infile),
    ]
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=30)
    if r.returncode == 0 and outfile is not None:
        outfile.write_bytes(r.stdout)
    return r


def check_long_string_and_symbols(staging, work, env):
    # 1) 40,000-byte string literal through full EGO pipeline (ic -> share/put -> share/get -> ca).
    payload = (b"0123456789abcdef" * 2500)  # 40,000 bytes (> 32,767)
    assert len(payload) == 40000

    sym_prefix = "ego_long_symbol_" + ("x" * 260)
    sym_a = sym_prefix + "_alpha"
    sym_b = sym_prefix + "_beta"
    assert len(sym_a) > 256 and len(sym_b) > 256

    data_label = raw_u16(SP_DLB2, 65535)
    compact_in = (
        mes2(4, 4)
        + bytes([PS_EXA]) + data_label + data_label
        + bytes([PS_CON]) + cst0(7) + bytes([SP_CEND])
        + bytes([PS_EXA]) + ident(SP_DNAM, sym_a)
        + ident(SP_DNAM, sym_a)
        + bytes([PS_CON, SP_SCON]) + cst4(len(payload)) + payload + bytes([SP_CEND])
        + bytes([PS_EXA]) + ident(SP_DNAM, sym_b)
        + ident(SP_DNAM, sym_b)
        + bytes([PS_ROM]) + cst4(-2147483648) + cst4(2147483647) + bytes([SP_CEND])
        + bytes([PS_EXA]) + ident(SP_DNAM, "emptyr")
        + ident(SP_DNAM, "emptyr")
        + bytes([PS_ROM, SP_CEND])
        + bytes([PS_ROM]) + cst0(7) + bytes([SP_CEND])
        + bytes([PS_EXP]) + ident(SP_PNAM, "main")
        + bytes([PS_PRO]) + ident(SP_PNAM, "main") + cst0(0)
        + bytes([OP_LAE, SP_DOFF]) + ident(SP_DNAM, sym_a) + cst0(16)
        + bytes([OP_LAE, SP_DOFF]) + ident(SP_DNAM, sym_b) + cst0(-8)
        + bytes([OP_LOC]) + cst0(0)
        + bytes([OP_RET]) + cst0(4)
        + bytes([PS_END]) + cst0(0)
    )

    in_path = work / "long_roundtrip.k"
    out_path = work / "long_roundtrip.gk"
    in_path.write_bytes(compact_in)

    r = run_ego(staging, in_path, out_path, env)
    stderr = r.stderr.decode(errors="replace")
    if r.returncode != 0 or "Sanitizer" in stderr or "runtime error:" in stderr:
        raise SystemExit(
            f"long_roundtrip: em_ego failed ({r.returncode}):\n{stderr}"
        )

    out_bytes = out_path.read_bytes()
    if data_label not in out_bytes:
        raise SystemExit("long_roundtrip: unsigned data label 65535 lost")
    expected_scon = bytes([SP_SCON]) + cst4(len(payload)) + payload
    if expected_scon not in out_bytes:
        raise SystemExit(
            f"long_roundtrip: 40000-byte SP_SCON payload corrupted or truncated in EGO output"
        )
    if sym_a.encode("ascii") not in out_bytes or sym_b.encode("ascii") not in out_bytes:
        raise SystemExit(
            f"long_roundtrip: >256-byte distinct symbol names were truncated or collided in EGO output"
        )
    if cst4(-2147483648) not in out_bytes or cst4(2147483647) not in out_bytes:
        raise SystemExit(
            f"long_roundtrip: INT32_MIN/INT32_MAX constants lost in EGO output"
        )

    # Also verify a second EGO pass accepts the re-emitted compact EM cleanly!
    out_path2 = work / "long_roundtrip2.gk"
    r2 = run_ego(staging, out_path, out_path2, env)
    stderr2 = r2.stderr.decode(errors="replace")
    if r2.returncode != 0 or "Sanitizer" in stderr2 or "runtime error:" in stderr2:
        raise SystemExit(
            f"long_roundtrip pass 2: em_ego failed ({r2.returncode}):\n{stderr2}"
        )
    if expected_scon not in out_path2.read_bytes():
        raise SystemExit("long_roundtrip pass 2: 40000-byte SP_SCON lost on second EGO pass")
    return 2


def malformed_cases():
    hdr = mes2(4, 4)
    lbl_d = ident(SP_DNAM, "d")
    return [
        ("empty_file", b"", "unexpected EOF in EM input"),
        ("short_magic_1byte", bytes([SP_MAGIC]), "unexpected EOF in EM input"),
        ("bad_magic", b"\x00\x00", "wrong magic number"),
        ("trunc_cst2_0", hdr + pro_f() + bytes([OP_LOC, SP_CST2]), "unexpected EOF in EM input"),
        ("trunc_cst2_1", hdr + pro_f() + bytes([OP_LOC, SP_CST2, 0x01]), "unexpected EOF in EM input"),
        ("trunc_cst4_0", hdr + pro_f() + bytes([OP_LOC, SP_CST4]), "unexpected EOF in EM input"),
        ("trunc_cst4_2", hdr + pro_f() + bytes([OP_LOC, SP_CST4, 0x01, 0x02]), "unexpected EOF in EM input"),
        ("trunc_ilb1", hdr + pro_f() + bytes([SP_ILB1]), "unexpected end of EM label"),
        ("trunc_ilb2", hdr + pro_f() + bytes([SP_ILB2, 0x01]), "unexpected end of EM label"),
        ("oob_ilb2", hdr + pro_f() + raw_u16(SP_ILB2, 0xFFFF), "illegal EM label"),
        ("trunc_dlb1", hdr + bytes([SP_DLB1]), "unexpected end of EM label"),
        ("trunc_dlb2", hdr + bytes([SP_DLB2, 0xFF]), "unexpected end of EM label"),
        ("empty_ident", hdr + bytes([PS_EXA]) + ident(SP_DNAM, b""), "illegal EM identifier length"),
        ("neg_ident_len", hdr + bytes([PS_EXA, SP_DNAM]) + cst2(-1), "illegal EM identifier length"),
        ("trunc_ident", hdr + bytes([PS_EXA, SP_DNAM]) + cst2(8) + b"abc", "unexpected end of EM identifier"),
        ("nonascii_ident_hash", hdr + bytes([PS_EXA]) + ident(SP_DNAM, b"\xff\xfe\xfd") + bytes([PS_END]) + cst0(0), "END without PRO"),
        ("nested_doff_20000", hdr + lbl_d + bytes([PS_CON]) + bytes([SP_DOFF]) * 20000, "symbol expected"),
        ("trunc_doff_sym", hdr + lbl_d + bytes([PS_CON, SP_DOFF]), "unexpected EOF in sp_doff symbol"),
        ("trunc_doff_off", hdr + lbl_d + bytes([PS_CON, SP_DOFF]) + lbl_d, "unexpected EOF in sp_doff offset"),
        ("neg_scon_len", hdr + lbl_d + bytes([PS_CON, SP_SCON]) + cst2(-1) + bytes([SP_CEND]), "negative EM string length"),
        ("trunc_scon", hdr + lbl_d + bytes([PS_CON, SP_SCON]) + cst2(10) + b"abc", "unexpected end of EM string"),
        ("icon_zero_size", hdr + lbl_d + bytes([PS_CON, SP_ICON]) + cst0(0) + cst0(1) + b"1" + bytes([SP_CEND]), "non-positive constant size"),
        ("icon_neg_size", hdr + lbl_d + bytes([PS_CON, SP_ICON]) + cst0(-4) + cst0(1) + b"1" + bytes([SP_CEND]), "non-positive constant size"),
        ("ucon_zero_size", hdr + lbl_d + bytes([PS_CON, SP_UCON]) + cst0(0) + cst0(1) + b"1" + bytes([SP_CEND]), "non-positive constant size"),
        ("fcon_neg_size", hdr + lbl_d + bytes([PS_CON, SP_FCON]) + cst0(-8) + cst0(3) + b"1.0" + bytes([SP_CEND]), "non-positive constant size"),
        ("bss_premature_cend", hdr + lbl_d + bytes([PS_BSS, SP_CEND]), "too few arguments in fixed-length arglist"),
        ("hol_premature_cend", hdr + bytes([PS_HOL]) + cst0(4) + bytes([SP_CEND]), "too few arguments in fixed-length arglist"),
        ("unterminated_con", hdr + lbl_d + bytes([PS_CON]) + cst0(1), "unexpected EOF in arglist"),
        ("unterminated_mes", magic() + bytes([PS_MES]) + cst0(2) + cst0(4) + cst0(4), "unexpected EOF in arglist"),
        ("bss_neg_size", hdr + lbl_d + bytes([PS_BSS]) + cst0(-4) + cst0(0) + cst0(0), "negative hol/bss size"),
        ("hol_bad_init_2", hdr + bytes([PS_HOL]) + cst0(4) + cst0(0) + cst0(2), "invalid hol/bss init flag"),
        ("hol_bad_init_neg", hdr + bytes([PS_HOL]) + cst0(4) + cst0(0) + cst0(-1), "invalid hol/bss init flag"),
        ("con_without_label", magic() + bytes([PS_CON]) + cst0(1) + bytes([SP_CEND]), "datablock without label"),
        ("bss_without_label", magic() + bytes([PS_BSS]) + cst0(4) + cst0(0) + cst0(0), "datablock without label"),
        ("end_without_pro", hdr + bytes([PS_END]) + cst0(0), "END without PRO"),
        ("pro_neg_locals", hdr + pro_f(-4), "negative local frame size"),
        ("ms_emx_wsize_0", mes2(0, 4), "illegal EM word/pointer size"),
        ("ms_emx_wsize_neg", mes2(-1, 4), "illegal EM word/pointer size"),
        ("ms_emx_wsize_3", mes2(3, 4), "illegal EM word/pointer size"),
        ("ms_emx_psize_0", mes2(4, 0), "illegal EM word/pointer size"),
        ("ms_emx_psize_7", mes2(4, 7), "illegal EM word/pointer size"),
        ("empty_mes", magic() + bytes([PS_MES, SP_CEND]), "too few parameters"),
        ("unused_mnem_134", hdr + bytes([134]), "illegal EM opcode or byte"),
        ("unused_mnem_149", hdr + bytes([149]), "illegal EM opcode or byte"),
        ("unused_pseu_162", hdr + bytes([162]), "illegal EM opcode or byte"),
        ("unused_pseu_179", hdr + bytes([179]), "illegal EM opcode or byte"),
        ("reserved_254", hdr + bytes([SP_RESERVED]), "illegal EM opcode or byte"),
        ("unknown_255", hdr + bytes([255]), "illegal EM opcode or byte"),
    ]


def check_refusals(staging, work, env):
    cases = malformed_cases()
    for name, payload, expected in cases:
        in_path = work / f"bad_{name}.k"
        in_path.write_bytes(payload)
        r = run_ego(staging, in_path, None, env)
        stderr = r.stderr.decode(errors="replace")
        if r.returncode <= 0:
            raise SystemExit(
                f"{name}: expected clean non-zero exit (>0), got {r.returncode}\n"
                f"stderr: {stderr}"
            )
        if "got a unix signal" in stderr or "Sanitizer" in stderr or "runtime error:" in stderr:
            raise SystemExit(
                f"{name}: crash/signal/sanitizer error detected:\n{stderr}"
            )
        if expected not in stderr:
            raise SystemExit(
                f"{name}: expected diagnostic {expected!r}, got:\n{stderr}"
            )

    # Direct ego/ic invocation with too few CLI arguments.
    r = subprocess.run(
        [str(staging / "lib/ack/ego/ic")],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        timeout=15,
    )
    stderr = r.stderr.decode(errors="replace")
    if r.returncode <= 0 or "Sanitizer" in stderr or "too few arguments" not in stderr:
        raise SystemExit(f"ic_too_few_args: unexpected result ({r.returncode}):\n{stderr}")

    return len(cases) + 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", required=True, type=Path)
    args = parser.parse_args()

    staging = args.staging.resolve()
    env = os.environ.copy()
    env.setdefault("ASAN_OPTIONS", "detect_leaks=0")
    env.setdefault("UBSAN_OPTIONS", "halt_on_error=1:print_stacktrace=1")

    with tempfile.TemporaryDirectory(prefix="ack-ego-io-") as tmp:
        work = Path(tmp)
        n_ok = check_long_string_and_symbols(staging, work, env)
        n_bad = check_refusals(staging, work, env)

    print(
        f"ego I/O regression suite passed: {n_ok} long-string/symbol passes, "
        f"{n_bad} malformed-input refusals ({n_ok + n_bad} total cases)."
    )


if __name__ == "__main__":
    main()
