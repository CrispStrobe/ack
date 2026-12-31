#!/usr/bin/env python3
"""Regression tests for modules/src/object and util/led (classic objects + archives)."""

import argparse
import os
from pathlib import Path
import struct
import subprocess
import tempfile

O_MAGIC = 0x0202
ARMAG = 0o177545
SZ_HEAD = 20
SZ_SECT = 20
SZ_RELO = 10
SZ_NAME = 12
SZ_RAN = 8

S_UND = 0x0000
S_ABS = 0x0001
S_MIN = 0x0002
S_CRS = 0x007F
S_EXT = 0x0080
S_SCT = 0x0100

RELO1 = 1
RELO2 = 2
RELO4 = 3
RELO8 = 24


def pack_head(nsect=1, nrelo=0, nname=0, nemit=0, nchar=0, flags=0, stamp=0, magic=O_MAGIC):
    return struct.pack("<HHHHHHII", magic, stamp, flags, nsect, nrelo, nname, nemit, nchar)


def pack_sect(base=0, size=0, foff=0, flen=0, lign=1):
    return struct.pack("<IIIII", base, size, foff, flen, lign)


def pack_relo(rtype, sect, nami, addr):
    return struct.pack("<HHHI", rtype, sect, nami, addr)


def pack_name(foff, ntype, desc=0, valu=0):
    return struct.pack("<IHHI", foff, ntype, desc, valu)


def pack_arhdr(name_bytes, size, date=0, uid=0, gid=0, mode=0o644):
    assert len(name_bytes) <= 14
    padded = name_bytes.ljust(14, b"\x00")
    # Archive longs store high 16-bit word first (big-endian words, little-endian bytes per word).
    def ar_long(v):
        u = v & 0xFFFFFFFF
        return struct.pack("<HH", (u >> 16) & 0xFFFF, u & 0xFFFF)
    return padded + ar_long(date) + struct.pack("<BBh", uid, gid, mode) + ar_long(size)


def build_object(sects, emits, relos, names, chars, flags=0, stamp=0, override_head=None):
    """Build an ACK a.out object file."""
    nsect = len(sects)
    nrelo = len(relos)
    nname = len(names)
    emit_bytes = b"".join(emits)
    nemit = len(emit_bytes)
    nchar = len(chars)
    off_emit = SZ_HEAD + nsect * SZ_SECT
    off_relo = off_emit + nemit
    off_name = off_relo + nrelo * SZ_RELO
    off_char = off_name + nname * SZ_NAME

    sect_bytes = bytearray()
    cur_off = off_emit
    for i, s in enumerate(sects):
        if isinstance(s, tuple) and len(s) == 5:
            base, size, foff, flen, lign = s
            if foff is None:
                foff = cur_off
            sect_bytes += pack_sect(base, size, foff, flen, lign)
            cur_off += len(emits[i]) if i < len(emits) else 0
        else:
            sect_bytes += s

    relo_bytes = b"".join(pack_relo(*r) for r in relos)
    name_bytes = bytearray()
    for foff, ntype, desc, valu in names:
        if foff is not None and foff >= 0:
            actual_foff = off_char + foff
        elif foff is None:
            actual_foff = 0
        else:
            # Explicit raw offset (encoded as -(raw + 1))
            actual_foff = -(foff + 1)
        if valu is not None and valu < 0:
            actual_valu = off_char + (-(valu + 1))
        else:
            actual_valu = valu
        name_bytes += pack_name(actual_foff, ntype, desc, actual_valu)

    if override_head is not None:
        head = override_head
    else:
        head = pack_head(nsect=nsect, nrelo=nrelo, nname=nname, nemit=nemit, nchar=nchar,
                         flags=flags, stamp=stamp)
    return head + bytes(sect_bytes) + emit_bytes + relo_bytes + bytes(name_bytes) + chars


def run_cmd(cmd, env):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=15)


def check_valid_link_and_archive(staging, work, env):
    # Object 1: references external symbol "helper" via a 4-byte RELO4 relocation.
    chars1 = b"main\x00helper\x00"
    obj1 = build_object(
        sects=[(0, 4, None, 4, 4)],
        emits=[b"\x00\x00\x00\x00"],
        relos=[(RELO4, S_MIN, 1, 0)],
        names=[
            (0, S_MIN | S_EXT, 0, 0),       # main defined at text+0
            (5, S_UND | S_EXT, 0, 0),       # helper undefined
        ],
        chars=chars1,
    )
    # Object 2: defines "helper" at text+0, packed inside an archive with a 14-char member name!
    chars2 = b"helper\x00"
    obj2 = build_object(
        sects=[(0, 4, None, 4, 4)],
        emits=[b"\x11\x22\x33\x44"],
        relos=[],
        names=[(0, S_MIN | S_EXT, 0, 0)],
        chars=chars2,
    )
    o1 = work / "main.o"
    o2 = work / "member14charsX"  # exactly AR_NAME_MAX (14) bytes!
    lib = work / "libtest.a"
    out = work / "linked.out"
    o1.write_bytes(obj1)
    o2.write_bytes(obj2)

    r = run_cmd([str(staging / "bin/aal"), "cr", str(lib), str(o2)], env)
    if r.returncode != 0:
        raise SystemExit(f"valid aal failed ({r.returncode}): {r.stderr.decode(errors='replace')}")

    r = run_cmd([str(staging / "lib/ack/em_led"), "-o", str(out), str(o1), str(lib)], env)
    stderr = r.stderr.decode(errors="replace")
    if r.returncode != 0 or "Sanitizer" in stderr or "runtime error:" in stderr:
        raise SystemExit(f"valid em_led failed ({r.returncode}): {stderr}")

    for tool in ("anm", "asize", "ashow"):
        r = run_cmd([str(staging / "bin" / tool), str(out)], env)
        stderr = r.stderr.decode(errors="replace")
        if r.returncode != 0 or "Sanitizer" in stderr or "runtime error:" in stderr:
            raise SystemExit(f"valid {tool} failed ({r.returncode}): {stderr}")

    return 4


def malformed_object_cases():
    # Minimal valid object parts for mutation
    base_sect = [(0, 4, None, 4, 1)]
    base_emit = [b"\x00\x00\x00\x00"]

    # 65-section object (exceeds MAXSECT=64)
    nsect65 = 65
    sects65 = [(0, 0, SZ_HEAD + nsect65 * SZ_SECT, 0, 1)] * nsect65
    obj_65_sects = build_object(sects=sects65, emits=[], relos=[], names=[], chars=b"")

    # Truncated object after valid header claiming 1 section + 4 bytes emit
    obj_trunc_sect = pack_head(nsect=1, nemit=4) + b"\x00" * 10
    obj_trunc_emit = pack_head(nsect=1, nemit=4) + pack_sect(0, 4, SZ_HEAD + SZ_SECT, 4, 1) + b"\x00\x00"

    # Section os_flen > os_size
    obj_flen_gt_size = build_object(
        sects=[(0, 2, None, 4, 1)],
        emits=[b"\x00\x00\x00\x00"],
        relos=[],
        names=[],
        chars=b"",
    )

    # Section os_foff out of bounds
    obj_bad_foff = build_object(
        sects=[(0, 4, 0x100000, 4, 1)],
        emits=[b"\x00\x00\x00\x00"],
        relos=[],
        names=[],
        chars=b"",
    )

    # Section alignment wrap
    obj_align_wrap = build_object(
        sects=[(0, 0xFFFFFFFC, None, 0, 16)],
        emits=[b""],
        relos=[],
        names=[],
        chars=b"",
    )

    # Relocation section out of range (< S_MIN and >= S_MIN + nsect)
    obj_relo_sect_low = build_object(base_sect, base_emit, [(RELO4, 1, 0, 0)], [], b"")
    obj_relo_sect_high = build_object(base_sect, base_emit, [(RELO4, S_MIN + 1, 0, 0)], [], b"")

    # Relocation address past os_flen
    obj_relo_addr_oob = build_object(base_sect, base_emit, [(RELO4, S_MIN, 0, 4)], [], b"")
    obj_relo_addr_partial = build_object(base_sect, base_emit, [(RELO4, S_MIN, 0, 3)], [], b"")
    obj_relo_addr_huge = build_object(base_sect, base_emit, [(RELO1, S_MIN, 0, 0xFFFFFFFF)], [], b"")

    # Relocation symbol index > oh_nname
    obj_relo_nami_oob = build_object(base_sect, base_emit, [(RELO4, S_MIN, 2, 0)], [], b"")

    # Relocation unsupported type and RELO8 on classic object
    obj_relo_bad_type = build_object(base_sect, base_emit, [(0, S_MIN, 0, 0)], [], b"")
    obj_relo_type99 = build_object(base_sect, base_emit, [(99, S_MIN, 0, 0)], [], b"")
    obj_relo8_classic = build_object(base_sect, base_emit, [(RELO8, S_MIN, 0, 0)], [], b"")

    # Unterminated string in string table
    obj_unterm_str = build_object(
        base_sect, base_emit, [], [(0, S_MIN | S_EXT, 0, 0)], b"abcd"
    )

    # Symbol name offset out of range (raw offset 4 < OFF_CHAR, and past end)
    obj_name_off_low = build_object(
        base_sect, base_emit, [], [(-(4 + 1), S_MIN | S_EXT, 0, 0)], b"ok\x00"
    )
    obj_name_off_high = build_object(
        base_sect, base_emit, [], [(100, S_MIN | S_EXT, 0, 0)], b"ok\x00"
    )

    # Nameless external symbol (on_foff == 0 with S_EXT)
    obj_nameless_ext = build_object(
        base_sect, base_emit, [], [(None, S_MIN | S_EXT, 0, 0)], b""
    )

    # Symbol with section index >= MAXSECT (100)
    obj_sym_sect_100 = build_object(
        base_sect, base_emit, [], [(0, (S_MIN + 100) | S_EXT, 0, 0)], b"badsect\x00"
    )

    # Section symbol with invalid S_TYP
    obj_bad_sct_low = build_object(
        base_sect, base_emit, [], [(0, S_SCT | S_UND, 0, 0)], b"sct\x00"
    )
    obj_bad_sct_high = build_object(
        base_sect, base_emit, [], [(0, S_SCT | (S_MIN + 5), 0, 0)], b"sct\x00"
    )

    # S_CRS with out-of-range on_valu (0)
    obj_crs_bad_off = build_object(
        base_sect, base_emit, [], [(0, S_CRS, 0, 0)], b"alias\x00"
    )

    # S_CRS with unterminated target string
    obj_crs_unterm = build_object(
        base_sect, base_emit, [], [(0, S_CRS, 0, -(6 + 1))], b"alias\x00unterm"
    )

    # S_CRS referencing missing symbol (previously NULL deref in finish.c:do_crs)
    obj_crs_missing = build_object(
        base_sect, base_emit, [], [(0, S_CRS, 0, -(6 + 1))], b"alias\x00nosuchsym\x00"
    )

    # Relocation referencing nameless non-section symbol (S_UND without S_EXT and on_foff == 0)
    obj_relo_nameless = build_object(
        base_sect, base_emit, [(RELO4, S_MIN, 0, 0)], [(None, S_UND, 0, 0)], b""
    )

    return [
        ("empty_file", b"", "read error"),
        ("short_magic", b"\x02", "read error"),
        ("too_many_sections_65", obj_65_sects, "too many sections"),
        ("trunc_sect", obj_trunc_sect, "read error"),
        ("trunc_emit", obj_trunc_emit, "read error"),
        ("flen_gt_size", obj_flen_gt_size, "section file length exceeds section size"),
        ("bad_foff", obj_bad_foff, "section file layout out of bounds"),
        ("align_wrap", obj_align_wrap, "section size overflow"),
        ("relo_sect_low", obj_relo_sect_low, "relocation outside emitted section"),
        ("relo_sect_high", obj_relo_sect_high, "relocation outside emitted section"),
        ("relo_addr_oob", obj_relo_addr_oob, "relocation outside emitted section"),
        ("relo_addr_partial", obj_relo_addr_partial, "relocation outside emitted section"),
        ("relo_addr_huge", obj_relo_addr_huge, "relocation outside emitted section"),
        ("relo_nami_oob", obj_relo_nami_oob, "invalid relocation symbol index"),
        ("relo_bad_type", obj_relo_bad_type, "unsupported relocation type"),
        ("relo_type99", obj_relo_type99, "unsupported relocation type"),
        ("relo8_classic", obj_relo8_classic, "RELO8 requires a wide object"),
        ("unterm_str", obj_unterm_str, "unterminated symbol name"),
        ("name_off_low", obj_name_off_low, "illegal offset in name"),
        ("name_off_high", obj_name_off_high, "illegal offset in name"),
        ("nameless_ext", obj_nameless_ext, "missing external symbol name"),
        ("sym_sect_100", obj_sym_sect_100, "symbol section out of range"),
        ("bad_sct_low", obj_bad_sct_low, "invalid section symbol"),
        ("bad_sct_high", obj_bad_sct_high, "invalid section symbol"),
        ("crs_bad_off", obj_crs_bad_off, "illegal cross-reference string offset"),
        ("crs_unterm", obj_crs_unterm, "unterminated cross-reference name"),
        ("crs_missing", obj_crs_missing, "not found"),
        ("relo_nameless", obj_relo_nameless, "missing relocation symbol name"),
    ]


def malformed_archive_cases(work):
    # Need a tiny referencing object so led scans the archive's ranlib entries!
    ref_obj = build_object(
        sects=[(0, 4, None, 4, 1)],
        emits=[b"\x00\x00\x00\x00"],
        relos=[(RELO4, S_MIN, 0, 0)],
        names=[(0, S_UND | S_EXT, 0, 0)],
        chars=b"needme\x00",
    )
    ref_path = work / "ref.o"
    ref_path.write_bytes(ref_obj)

    armag = struct.pack("<H", ARMAG)

    # 1) Archive with only ARMAG (EOF before first ar_hdr)
    ar_eof = armag

    # 2) Archive with truncated SYMDEF header
    ar_trunc_hdr = armag + b"__.SYMDEF\x00\x00\x00"

    # 3) Archive with negative nran (-1)
    symdef_neg = struct.pack("<i", -1)
    ar_neg_nran = armag + pack_arhdr(b"__.SYMDEF", len(symdef_neg)) + symdef_neg

    # 4) Archive with unterminated ranlib string table
    ran_entry = struct.pack("<ii", 0, 100)  # ran_off=0, ran_pos=100
    symdef_unterm = struct.pack("<i", 1) + ran_entry + struct.pack("<i", 6) + b"needme"
    ar_unterm_ran = armag + pack_arhdr(b"__.SYMDEF", len(symdef_unterm)) + symdef_unterm

    # 5) Archive whose ran_pos points directly to EOF
    symdef_eof_pos = struct.pack("<i", 1) + struct.pack("<ii", 0, 2 + 26 + 4 + 8 + 4 + 7) + struct.pack("<i", 7) + b"needme\x00"
    ar_eof_pos = armag + pack_arhdr(b"__.SYMDEF", len(symdef_eof_pos)) + symdef_eof_pos

    return ref_path, [
        ("ar_eof_hdr", ar_eof, "unexpected EOF in archive header"),
        ("ar_trunc_hdr", ar_trunc_hdr, "read error"),
        ("ar_neg_nran", ar_neg_nran, "no space for ranlib structs"),
        ("ar_unterm_ran", ar_unterm_ran, "unterminated ranlib string"),
        ("ar_eof_pos", ar_eof_pos, "unexpected EOF in archive header"),
    ]


def check_refusals(staging, work, env):
    led = staging / "lib/ack/em_led"
    count = 0

    for name, payload, expected in malformed_object_cases():
        obj_path = work / f"bad_{name}.o"
        out_path = work / f"bad_{name}.out"
        obj_path.write_bytes(payload)
        r = run_cmd([str(led), "-o", str(out_path), str(obj_path)], env)
        stderr = r.stderr.decode(errors="replace")
        if r.returncode <= 0:
            raise SystemExit(
                f"object/{name}: expected clean non-zero exit (>0), got {r.returncode}\n"
                f"stderr: {stderr}"
            )
        if "Sanitizer" in stderr or "runtime error:" in stderr:
            raise SystemExit(f"object/{name}: sanitizer error:\n{stderr}")
        if expected not in stderr:
            raise SystemExit(
                f"object/{name}: expected diagnostic {expected!r}, got:\n{stderr}"
            )
        count += 1

    # Also verify modules/src/object rejects oh_nsect=65 cleanly in anm, asize, ashow!
    obj65 = work / "bad_too_many_sections_65.o"
    for tool in ("anm", "asize", "ashow"):
        r = run_cmd([str(staging / "bin" / tool), str(obj65)], env)
        stderr = r.stderr.decode(errors="replace")
        if r.returncode <= 0 or "Sanitizer" in stderr or "runtime error:" in stderr:
            raise SystemExit(f"{tool}/too_many_sections_65: unexpected ({r.returncode}):\n{stderr}")
        if "too many sections" not in stderr:
            raise SystemExit(f"{tool}/too_many_sections_65: expected 'too many sections', got:\n{stderr}")
        count += 1

    ref_path, ar_cases = malformed_archive_cases(work)
    for name, payload, expected in ar_cases:
        ar_path = work / f"bad_{name}.a"
        out_path = work / f"bad_{name}.out"
        ar_path.write_bytes(payload)
        r = run_cmd([str(led), "-o", str(out_path), str(ref_path), str(ar_path)], env)
        stderr = r.stderr.decode(errors="replace")
        if r.returncode <= 0:
            raise SystemExit(
                f"archive/{name}: expected clean non-zero exit (>0), got {r.returncode}\n"
                f"stderr: {stderr}"
            )
        if "Sanitizer" in stderr or "runtime error:" in stderr:
            raise SystemExit(f"archive/{name}: sanitizer error:\n{stderr}")
        if expected not in stderr:
            raise SystemExit(
                f"archive/{name}: expected diagnostic {expected!r}, got:\n{stderr}"
            )
        count += 1

    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", required=True, type=Path)
    args = parser.parse_args()

    staging = args.staging.resolve()
    env = os.environ.copy()
    env.setdefault("ASAN_OPTIONS", "detect_leaks=0")
    env.setdefault("UBSAN_OPTIONS", "halt_on_error=1:print_stacktrace=1")

    with tempfile.TemporaryDirectory(prefix="ack-object-led-") as tmp:
        work = Path(tmp)
        n_ok = check_valid_link_and_archive(staging, work, env)
        n_bad = check_refusals(staging, work, env)

    print(
        f"object/led regression suite passed: {n_ok} valid link/tool checks, "
        f"{n_bad} malformed object/archive refusals ({n_ok + n_bad} total cases)."
    )


if __name__ == "__main__":
    main()
