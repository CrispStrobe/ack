#!/usr/bin/env python3
"""Regression tests for hardened mach/proto/as universal assembler framework."""

import argparse
from pathlib import Path
import struct
import subprocess
import sys
import tempfile


def run_as(assembler, args, work):
    res = subprocess.run(
        [str(assembler), *args],
        cwd=work,
        capture_output=True,
        timeout=30,
    )
    stderr = res.stderr.decode("latin1", errors="replace")
    if res.returncode < 0 or "Sanitizer" in stderr or "runtime error:" in stderr:
        raise AssertionError(f"assembler crashed or sanitizer triggered (rc={res.returncode}):\n{stderr}")
    return res.returncode, res.stdout, stderr


def assemble(assembler, work, name, src, extra_args=()):
    sfile = work / f"{name}.s"
    ofile = work / f"{name}.o"
    if isinstance(src, bytes):
        sfile.write_bytes(src)
    else:
        sfile.write_text(src, encoding="ascii")
    ofile.unlink(missing_ok=True)
    rc, out, err = run_as(assembler, [*extra_args, "-o", str(ofile), str(sfile)], work)
    data = ofile.read_bytes() if rc == 0 and ofile.is_file() else b""
    return rc, out, err, data


def parse_first_sect(obj):
    magic, stamp, flags, nsect, nrelo, nname, nemit, nchar = struct.unpack_from("<6H2I", obj, 0)
    assert magic == 0x0202, hex(magic)
    base, size, foff, flen, lign = struct.unpack_from("<5I", obj, 20)
    return dict(
        nsect=nsect,
        nrelo=nrelo,
        nname=nname,
        nemit=nemit,
        nchar=nchar,
        base=base,
        size=size,
        foff=foff,
        flen=flen,
        lign=lign,
        bytes=obj[foff : foff + flen],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assembler", type=Path)
    parser.add_argument("bits", type=int, choices=(16, 31, 32))
    parser.add_argument("--arch", default="generic", choices=("generic", "i386", "z80", "i86", "m68020", "mips"))
    args = parser.parse_args()
    assembler = args.assembler.resolve()
    if not assembler.is_file():
        sys.exit(f"missing assembler: {assembler}")

    limit = (1 << args.bits) - 1
    passed = 0

    def ok():
        nonlocal passed
        passed += 1

    with tempfile.TemporaryDirectory(prefix="ack-proto-as-") as tmp:
        work = Path(tmp)

        # 1. -d and -s octal flag overflow (previously signed short shift UB)
        rc, out, err, _ = assemble(
            assembler, work, "flag-s-overflow", ".sect .data\n.data1 1\n", extra_args=("-s77777777777",)
        )
        assert rc == 0, err
        ok()

        rc, out, err, _ = assemble(
            assembler, work, "flag-d-overflow", ".sect .data\n.data1 1\n", extra_args=("-d77777777777",)
        )
        assert rc == 0, err
        ok()

        # 2. Listing mode (-d) on input without trailing newline (previously asserted / hung on EOF)
        rc, out, err, _ = assemble(
            assembler, work, "listing-no-nl", b".sect .data\n.data1 42", extra_args=("-d",)
        )
        assert rc == 0, err
        ok()

        # 3. .comm validation: negative, zero, oversized, combined overflow, valid
        for label, body, expect in [
            ("comm-neg", ".sect .bss\n.comm sym_x, -1\n", "bad size"),
            ("comm-zero", ".sect .bss\n.comm sym_x, 0\n", "bad size"),
            ("comm-huge", f".sect .bss\n.comm sym_x, {limit + 1}\n", "bad size"),
            ("comm-sum-overflow", f".sect .bss\n.comm sym_a, {limit}\n.comm sym_b, 1\n", "section too large"),
            ("comm-plus-space-overflow", f".sect .bss\n.space {limit}\n.comm sym_a, 1\n", "section too large"),
        ]:
            rc, out, err, _ = assemble(assembler, work, label, body)
            assert rc != 0 and expect in err, (label, rc, err)
            ok()

        rc, out, err, obj = assemble(assembler, work, "comm-valid", ".sect .bss\n.comm sym_ok, 16\n")
        assert rc == 0, err
        info = parse_first_sect(obj)
        assert info["size"] == 16 and info["flen"] == 0, info
        ok()

        # 4. #line with > 250-char filename (previously strncpy truncation without NUL guarantee)
        long_fn = "f" * 260
        rc, out, err, _ = assemble(
            assembler, work, "long-hash-line", f'.sect .data\n# 42 "{long_fn}"\n.data1 7\n'
        )
        assert rc == 0, err
        ok()

        # 5. Long string literal (> 3000 bytes) round-tripping through tempfile putval/getval
        long_str = "A" * 3000
        rc, out, err, obj = assemble(assembler, work, "long-ascii", f'.sect .data\n.ascii "{long_str}"\n')
        assert rc == 0, err
        info = parse_first_sect(obj)
        assert info["bytes"] == long_str.encode("ascii"), len(info["bytes"])
        ok()

        # 6. Negative & extreme 64-bit values serialized through putval/getval + emit1/2/4/8
        src_vals = (
            ".sect .data\n"
            ".data1 -1\n"
            ".data2 -2\n"
            ".data4 -3\n"
            ".data8 -1\n"
            ".data8 0x7fffffffffffffff\n"
            ".data8 0x8000000000000000\n"
            ".data8 0x8000000000000000 / -1\n"
            ".data8 0x8000000000000000 % -1\n"
        )
        rc, out, err, obj = assemble(assembler, work, "extreme-vals", src_vals)
        assert rc == 0, err
        info = parse_first_sect(obj)
        assert info["flen"] == 1 + 2 + 4 + 8 * 5, info["flen"]
        ok()

        # 7. Section count limit: 64 sections OK, 65 sections rejected cleanly
        src64 = "".join(f".sect s{i}\n" for i in range(64))
        rc, out, err, obj = assemble(assembler, work, "sect-64", src64)
        assert rc == 0 and parse_first_sect(obj)["nsect"] == 64, (rc, err)
        ok()

        src65 = "".join(f".sect s{i}\n" for i in range(65))
        rc, out, err, _ = assemble(assembler, work, "sect-65", src65)
        assert rc != 0 and "too many sections" in err, (rc, err)
        ok()

        # 8. .symb and .symd directives (including high type byte and .comm cross-ref)
        rc, out, err, _ = assemble(
            assembler,
            work,
            "symb-symd",
            '.sect .data\n.define cvar\n.comm cvar, 4\n'
            '.symb "cvar", cvar, 0xff, 1\n'
            '.symd "here", 0xff, 2\n'
            '.data1 0\n',
        )
        assert rc == 0, err
        ok()

        # 9. Symbol table overflow (> 65535 symbols rejected cleanly instead of wrapping uint16_t)
        many_syms = ".sect .data\n" + "".join(f"L{i}:\n" for i in range(65536))
        rc, out, err, _ = assemble(assembler, work, "many-syms", many_syms)
        assert rc != 0 and "too many symbols" in err, (rc, err)
        ok()

        # 10. Relocation count overflow (> 65535 relocations rejected cleanly instead of wrapping uint16_t)
        many_relos = ".sect .data\n.extern ext_sym\n" + (".data2 ext_sym\n" * 65536 if args.bits == 32 else ".data1 ext_sym\n" * 65536)
        rc, out, err, _ = assemble(assembler, work, "many-relos", many_relos)
        assert rc != 0 and ("too many relocations" in err or "section too large" in err), (rc, err)
        ok()

        # 11. Architecture-specific fitb/fitw UB check with INT64_MAX / INT64_MIN
        if args.arch == "i386":
            rc, out, err, _ = assemble(
                assembler,
                work,
                "i386-fit-extreme",
                ".sect .text\npush 0x7fffffffffffffff\npush 0x8000000000000000\n",
            )
            assert rc == 0, err
            ok()

    print(f"test-proto-as ({args.arch}, {args.bits}-bit): {passed} cases passed")


if __name__ == "__main__":
    main()
