#!/usr/bin/env python3
"""Regression tests for hardened util/arch (aal) and util/amisc (ashow, asize, astrip, aslod68)."""

import argparse
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]

O_MAGIC = 0x0202
HF_WIDE = 0x0010
AALMAG = 0o177454
S_EXT = 0x0080
S_MIN = 0x0002


def pack_header(nsect=1, nrelo=0, nname=0, nemit=0, nchar=0, flags=0, stamp=0, magic=O_MAGIC):
    return struct.pack("<6H2I", magic, stamp, flags, nsect, nrelo, nname, nemit, nchar)


def pack_sect(base=0, size=0, foff=0, flen=0, lign=1):
    return struct.pack("<5I", base, size, foff, flen, lign)


def pack_name(foff, typ, desc=0, valu=0):
    return struct.pack("<IHHI", foff, typ, desc, valu)


def pack_arhdr(name, size, date=0, uid=0, gid=0, mode=0o644):
    raw_name = name.encode("ascii")[:14].ljust(14, b"\0")
    # ACK ar_hdr stores date and size as PDP-style high-word, low-word 16-bit pairs.
    return (
        raw_name
        + struct.pack("<HHBBHH", (date >> 16) & 0xFFFF, date & 0xFFFF, uid, gid, mode, (size >> 16) & 0xFFFF)
        + struct.pack("<H", size & 0xFFFF)
    )


def make_object(payload=b"\x90\x90", symbols=None, strings=None, nsect=1, flags=0):
    """Build a valid classic ACK object with optional symbols and string table."""
    if symbols is None:
        symbols = [("demo", S_EXT | S_MIN, 0, 0)]
    if strings is None:
        buf = bytearray()
        offsets = []
        for sname, *_ in symbols:
            if sname is None:
                offsets.append(0)
            else:
                offsets.append(len(buf))
                buf.extend(sname.encode("ascii") + b"\0")
        strings_bytes = bytes(buf)
    else:
        strings_bytes = strings
        offsets = [0 for _ in symbols]

    sect_off = 20
    emit_off = sect_off + 20 * nsect
    name_off = emit_off + len(payload)
    char_off = name_off + 12 * len(symbols)

    header = pack_header(
        nsect=nsect, nrelo=0, nname=len(symbols), nemit=len(payload), nchar=len(strings_bytes), flags=flags
    )
    sections = b"".join(
        pack_sect(base=0, size=len(payload) if i == 0 else 0, foff=emit_off, flen=len(payload) if i == 0 else 0, lign=1)
        for i in range(nsect)
    )
    names = bytearray()
    for (sname, typ, desc, valu), rel_off in zip(symbols, offsets):
        foff = 0 if sname is None else (char_off + rel_off if isinstance(sname, str) else sname)
        names.extend(pack_name(foff, typ, desc, valu))
    return header + sections + payload + bytes(names) + strings_bytes


def make_aslod68_object(
    text=b"\x01\x02", rom=b"\x03", data=b"\x04\x05", bss_size=4, lign=1, flen_override=None, flags=0
):
    """Build a 6-section (ZERO, TEXT, ROM, DATA, BSS, END) object for aslod68."""
    # ZERO=0, TEXT=1, ROM=2, DATA=3, BSS=4, END=5
    t_base = 0x100
    r_base = t_base + len(text)
    d_base = r_base + len(rom)
    b_base = d_base + len(data)
    e_base = b_base + bss_size

    emit_off = 20 + 20 * 6
    payload = text + rom + data
    t_flen = len(text) if flen_override is None else flen_override

    sections = [
        pack_sect(0, 0, emit_off, 0, lign),
        pack_sect(t_base, len(text), emit_off, t_flen, lign),
        pack_sect(r_base, len(rom), emit_off + len(text), len(rom), lign),
        pack_sect(d_base, len(data), emit_off + len(text) + len(rom), len(data), lign),
        pack_sect(b_base, bss_size, emit_off + len(payload), 0, lign),
        pack_sect(e_base, 0, emit_off + len(payload), 0, lign),
    ]
    return pack_header(nsect=6, nemit=len(payload), flags=flags) + b"".join(sections) + payload


def run_tool(cmd, cwd):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=20)


def check_no_crash(res, label):
    if res.returncode < 0 or "Sanitizer" in res.stderr or "runtime error:" in res.stderr:
        raise AssertionError(f"{label}: crashed or sanitizer error (rc={res.returncode}):\n{res.stderr}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    args = parser.parse_args()
    bindir = args.staging.resolve() / "bin"
    aal = bindir / "aal"
    ashow = bindir / "ashow"
    asize = bindir / "asize"
    astrip = bindir / "astrip"
    aslod68 = bindir / "aslod68"
    for tool in (aal, ashow, asize, astrip, aslod68):
        if not tool.is_file():
            sys.exit(f"missing staged tool: {tool}")

    passed = 0

    def ok(name):
        nonlocal passed
        passed += 1

    with tempfile.TemporaryDirectory(prefix="ack-arch-amisc-") as tmp:
        work = Path(tmp)

        # --- aal tests ---
        good_o = work / "good.o"
        good_o.write_bytes(make_object())

        # 1. Valid archive round-trip (create, list with argc==3, extract)
        ar = work / "libgood.a"
        res = run_tool([str(aal), "cr", str(ar), str(good_o)], work)
        check_no_crash(res, "aal-create")
        assert res.returncode == 0, res
        ok("aal-create")

        res = run_tool([str(aal), "t", str(ar)], work)
        check_no_crash(res, "aal-list")
        assert res.returncode == 0 and res.stdout.splitlines() == ["good.o"], res
        ok("aal-list")

        exdir = work / "extract"
        exdir.mkdir()
        res = run_tool([str(aal), "x", str(ar)], exdir)
        check_no_crash(res, "aal-extract")
        assert res.returncode == 0 and (exdir / "good.o").read_bytes() == good_o.read_bytes(), res
        ok("aal-extract")

        # 2. Long (>300 char) path triggers error() without 256-byte stack overflow
        long_missing = "a" * 320 + ".a"
        res = run_tool([str(aal), "t", long_missing], work)
        check_no_crash(res, "aal-long-error")
        assert res.returncode != 0 and "cannot open" in res.stderr, res
        ok("aal-long-error")

        # 3. Very long member path (>300 chars nested) via -F member list exercises bounded member_basename
        deep = work
        for idx in range(20):
            deep = deep / (f"dir{idx:02d}_" + "x" * 12)
        deep.mkdir(parents=True)
        deep_o = deep / "longname_member_test.o"
        deep_o.write_bytes(make_object())
        mlist = work / "members.txt"
        mlist.write_text(str(deep_o) + "\n", encoding="ascii")
        ar_deep = work / "deep.a"
        res = run_tool([str(aal), "qcF", str(ar_deep), str(mlist)], work)
        check_no_crash(res, "aal-long-member-path")
        assert res.returncode == 0, res
        res = run_tool([str(aal), "t", str(ar_deep)], work)
        check_no_crash(res, "aal-long-member-list")
        assert res.returncode == 0 and res.stdout.splitlines() == ["longname_membe"], res
        ok("aal-long-member-path")

        # 4. Object with zero-length string table and anonymous symbol (on_foff == 0)
        anon_o = work / "anon.o"
        anon_o.write_bytes(make_object(symbols=[(None, S_EXT | S_MIN, 0, 0)], strings=b""))
        ar_anon = work / "anon.a"
        res = run_tool([str(aal), "cr", str(ar_anon), str(anon_o)], work)
        check_no_crash(res, "aal-zero-strtab-anon")
        assert res.returncode == 0, res
        ok("aal-zero-strtab-anon")

        # 5. Object with on_foff before OFF_CHAR
        oob_before = work / "oob_before.o"
        oob_before.write_bytes(make_object(symbols=[(1, S_EXT | S_MIN, 0, 0)], strings=b"abc\0"))
        res = run_tool([str(aal), "cr", str(work / "bad1.a"), str(oob_before)], work)
        check_no_crash(res, "aal-oob-before")
        assert res.returncode != 0 and "invalid symbol name" in res.stderr, res
        ok("aal-oob-before")

        # 6. Object with on_foff past end of string table
        oob_after = work / "oob_after.o"
        char_off = 20 + 20 + 2 + 12
        oob_after.write_bytes(make_object(symbols=[(char_off + 4, S_EXT | S_MIN, 0, 0)], strings=b"abc\0"))
        res = run_tool([str(aal), "cr", str(work / "bad2.a"), str(oob_after)], work)
        check_no_crash(res, "aal-oob-after")
        assert res.returncode != 0 and "invalid symbol name" in res.stderr, res
        ok("aal-oob-after")

        # 7. Object with unterminated string table
        unterm = work / "unterm.o"
        unterm.write_bytes(make_object(symbols=[(char_off, S_EXT | S_MIN, 0, 0)], strings=b"ABCD"))
        res = run_tool([str(aal), "cr", str(work / "bad3.a"), str(unterm)], work)
        check_no_crash(res, "aal-unterminated-strtab")
        assert res.returncode != 0 and "invalid symbol name" in res.stderr, res
        ok("aal-unterminated-strtab")

        # 8. Object with zero-length string table and non-zero on_foff
        zero_bad = work / "zero_bad.o"
        zero_bad.write_bytes(make_object(symbols=[(char_off, S_EXT | S_MIN, 0, 0)], strings=b""))
        res = run_tool([str(aal), "cr", str(work / "bad4.a"), str(zero_bad)], work)
        check_no_crash(res, "aal-zero-strtab-bad-foff")
        assert res.returncode != 0 and "invalid symbol name" in res.stderr, res
        ok("aal-zero-strtab-bad-foff")

        # 9. Truncated object member inside archive followed by another member (must not bleed)
        full_obj = make_object()
        trunc_member = full_obj[:24]  # valid header claiming symbols, truncated before string table
        crafted_ar = work / "trunc_member.a"
        crafted_ar.write_bytes(
            struct.pack("<H", AALMAG)
            + pack_arhdr("trunc.o", len(trunc_member))
            + trunc_member
            + pack_arhdr("next.o", len(full_obj))
            + full_obj
        )
        res = run_tool([str(aal), "d", str(crafted_ar), "next.o"], work)
        check_no_crash(res, "aal-truncated-member-bleed")
        assert res.returncode != 0 and "read error" in res.stderr, res
        ok("aal-truncated-member-bleed")

        # 10. Extract when target filename is an existing directory (must not chmod the directory)
        clash_dir = work / "clash"
        clash_dir.mkdir()
        target_dir = clash_dir / "good.o"
        target_dir.mkdir()
        os.chmod(target_dir, 0o755)
        res = run_tool([str(aal), "x", str(ar)], clash_dir)
        check_no_crash(res, "aal-extract-dir-clash")
        assert "cannot create good.o" in res.stderr, res
        assert (os.stat(target_dir).st_mode & 0o777) == 0o755, "directory permissions were modified!"
        ok("aal-extract-dir-clash")

        # --- ashow tests ---
        # 11. Valid object
        res = run_tool([str(ashow), str(good_o)], work)
        check_no_crash(res, "ashow-valid")
        assert res.returncode == 0 and "\tdemo\n" in res.stdout, res
        ok("ashow-valid")

        # 12. Unterminated string table (no heap-buffer-overflow)
        res = run_tool([str(ashow), str(unterm)], work)
        check_no_crash(res, "ashow-unterminated")
        assert res.returncode == 0 and "\tABCD\n" in res.stdout, res
        ok("ashow-unterminated")

        # 13. OOB symbol offsets (before, after, high-bit 0xffffffff)
        oob_high = work / "oob_high.o"
        oob_high.write_bytes(make_object(symbols=[(0xFFFFFFFF, S_EXT | S_MIN, 0, 0)], strings=b"ok\0"))
        for lbl, path in [("before", oob_before), ("after", oob_after), ("high", oob_high)]:
            res = run_tool([str(ashow), str(path)], work)
            check_no_crash(res, f"ashow-oob-{lbl}")
            assert res.returncode == 0 and "\t????\n" in res.stdout, res
            ok(f"ashow-oob-{lbl}")

        # 14. Missing file and bad magic propagate non-zero exit status
        bad_magic = work / "not_an_obj.bin"
        bad_magic.write_bytes(b"NOT AN ACK OBJECT FILE!!!!")
        res = run_tool([str(ashow), str(work / "no_such.o")], work)
        check_no_crash(res, "ashow-missing")
        assert res.returncode != 0 and "cannot read" in res.stderr, res
        ok("ashow-missing")

        res = run_tool([str(ashow), str(bad_magic)], work)
        check_no_crash(res, "ashow-bad-magic")
        assert res.returncode != 0 and "not an ACK object file" in res.stderr, res
        ok("ashow-bad-magic")

        res = run_tool([str(ashow), str(good_o), str(bad_magic)], work)
        check_no_crash(res, "ashow-mixed")
        assert res.returncode != 0 and "\tdemo\n" in res.stdout and "not an ACK object file" in res.stderr, res
        ok("ashow-mixed")

        # --- asize tests ---
        # 15. Valid object and default a.out
        res = run_tool([str(asize), str(good_o)], work)
        check_no_crash(res, "asize-valid")
        assert res.returncode == 0 and res.stdout.strip() == "2 = 2 = 0x2", res
        ok("asize-valid")

        (work / "a.out").write_bytes(good_o.read_bytes())
        res = run_tool([str(asize)], work)
        check_no_crash(res, "asize-default-aout")
        assert res.returncode == 0 and res.stdout.strip() == "2 = 2 = 0x2", res
        ok("asize-default-aout")

        # 16. Missing, bad magic, and zero-section files propagate non-zero exit status
        res = run_tool([str(asize), str(work / "no_such.o")], work)
        check_no_crash(res, "asize-missing")
        assert res.returncode != 0 and "cannot open" in res.stderr, res
        ok("asize-missing")

        res = run_tool([str(asize), str(bad_magic)], work)
        check_no_crash(res, "asize-bad-magic")
        assert res.returncode != 0 and "bad format" in res.stderr, res
        ok("asize-bad-magic")

        nosect = work / "nosect.o"
        nosect.write_bytes(pack_header(nsect=0))
        res = run_tool([str(asize), str(nosect)], work)
        check_no_crash(res, "asize-no-sections")
        assert res.returncode != 0 and "no sections" in res.stderr, res
        ok("asize-no-sections")

        # --- astrip tests ---
        # 17. Valid strip and bad format
        strip_o = work / "stripme.o"
        strip_o.write_bytes(good_o.read_bytes())
        res = run_tool([str(astrip), str(strip_o)], work)
        check_no_crash(res, "astrip-valid")
        assert res.returncode == 0, res
        res = run_tool([str(ashow), str(strip_o)], work)
        check_no_crash(res, "astrip-verify")
        assert res.returncode == 0 and "Name 0:" not in res.stdout, res
        ok("astrip-valid")

        res = run_tool([str(astrip), str(bad_magic)], work)
        check_no_crash(res, "astrip-bad-magic")
        assert res.returncode != 0 and "bad format" in res.stderr, res
        ok("astrip-bad-magic")

        # --- aslod68 tests ---
        # 18. Valid 6800 image with and without prefix & -me6800
        obj68 = work / "prog68.out"
        obj68.write_bytes(make_aslod68_object())
        out68 = work / "prog68.bin"
        res = run_tool([str(aslod68), str(obj68), str(out68)], work)
        check_no_crash(res, "aslod68-valid")
        assert res.returncode == 0 and out68.read_bytes() == b"\x01\x02\x03\x04\x05", res
        ok("aslod68-valid")

        prefix = work / "prefix.bin"
        prefix.write_bytes(b"HDR!")
        out68_p = work / "prog68_p.bin"
        res = run_tool([str(aslod68), "-p", str(prefix), "-me6800", str(obj68), str(out68_p)], work)
        check_no_crash(res, "aslod68-prefix-emu6800")
        assert res.returncode == 0 and out68_p.read_bytes() == b"HDR!" + bytes(256) + b"\x01\x02\x03\x04\x05", res
        ok("aslod68-prefix-emu6800")

        # 19. Missing -p operand
        res = run_tool([str(aslod68), "-p"], work)
        check_no_crash(res, "aslod68-missing-p-arg")
        assert res.returncode != 0 and "syntax error" in res.stderr, res
        ok("aslod68-missing-p-arg")

        # 20. Nonexistent prefix file (previously NULL FILE* dereference)
        out68_badp = work / "prog68_badp.bin"
        res = run_tool([str(aslod68), "-p", str(work / "no_prefix.bin"), str(obj68), str(out68_badp)], work)
        check_no_crash(res, "aslod68-missing-prefix")
        assert res.returncode != 0 and "unable to open prefix file" in res.stderr, res
        assert not out68_badp.exists(), "failed output file was left behind"
        ok("aslod68-missing-prefix")

        # 21. Zero section alignment (previously SIGFPE divide-by-zero) + preserve existing output
        zero_align = work / "zero_align.out"
        zero_align.write_bytes(make_aslod68_object(lign=0))
        keep_out = work / "keep.bin"
        keep_out.write_bytes(b"PRESERVE")
        res = run_tool([str(aslod68), str(zero_align), str(keep_out)], work)
        check_no_crash(res, "aslod68-zero-align")
        assert res.returncode != 0 and "zero alignment" in res.stderr, res
        assert keep_out.read_bytes() == b"PRESERVE", "existing output overwritten on bad input"
        ok("aslod68-zero-align")

        # 22. os_flen > os_size (previously uint32_t underflow -> 4GB zero-fill)
        bad_flen = work / "bad_flen.out"
        bad_flen.write_bytes(make_aslod68_object(flen_override=100))
        res = run_tool([str(aslod68), str(bad_flen), str(keep_out)], work)
        check_no_crash(res, "aslod68-flen-gt-size")
        assert res.returncode != 0 and "more file data than its size" in res.stderr, res
        assert keep_out.read_bytes() == b"PRESERVE", "existing output overwritten on bad flen"
        ok("aslod68-flen-gt-size")

        # 23. Wide object rejected without touching existing output
        wide68 = work / "wide68.out"
        wide68.write_bytes(make_aslod68_object(flags=HF_WIDE))
        res = run_tool([str(aslod68), str(wide68), str(keep_out)], work)
        check_no_crash(res, "aslod68-wide")
        assert res.returncode != 0 and "wide object not supported" in res.stderr, res
        assert keep_out.read_bytes() == b"PRESERVE", "existing output overwritten on wide object"
        ok("aslod68-wide")

    print(f"test-arch-amisc: {passed} cases passed")


if __name__ == "__main__":
    main()
