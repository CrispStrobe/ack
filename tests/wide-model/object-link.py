#!/usr/bin/env python3
"""Independently encode ACK objects and check a native led's EM44W slice."""
import argparse
from pathlib import Path
import struct
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]
HF_WIDE = 0x10
RELO4, RELO8 = 3, 24
RELPC, RELBR, RELWR = 0x2000, 0x4000, 0x8000
ADDEND = 0x81234567FFFFFFFB
PREFIX, SUFFIX = b"\x5a\x6b", b"\x7c\x8d"
PROVIDER = b"def!"


def object_bytes(payload, *, kind=None, symbol=None, stamp=1, flags=HF_WIDE,
                 addr=2, section=2, index=0, size=None, align=1):
    """One section; relocation offsets and name offsets are on-disk fields."""
    reloc = b"" if kind is None else struct.pack("<HHHI", kind, section, index, addr)
    strings = b"" if symbol is None else b"target\0"
    names = b"" if symbol is None else struct.pack(
        "<IHHI", 40 + len(payload) + len(reloc) + 12, symbol[0], 0, symbol[1]
    )
    header = struct.pack("<6H2I", 0x202, stamp, flags, 1, bool(reloc), bool(names),
                         len(payload), len(strings))
    sect = struct.pack("<5I", 0, len(payload) if size is None else size,
                       40, len(payload), align)
    return header + sect + payload + reloc + names + strings


def slot(value, order):
    # Encode 16-bit words independently of the linker's read/write routines.
    words = struct.unpack("<4H", (value % 2**64).to_bytes(8, "little"))
    if order & RELWR:
        words = words[::-1]
    return struct.pack((">" if order & RELBR else "<") + "4H", *words)


def referring(*, kind=RELO8, addend=ADDEND, **kwargs):
    encoded = (slot(addend, kind) if (kind & 0xfff) != RELO4
               else struct.pack("<I", addend))
    return object_bytes(PREFIX + encoded + SUFFIX, kind=kind, symbol=(0x80, 0), **kwargs)


class ObjectLink(unittest.TestCase):
    led: Path
    ashow: Path
    work: Path
    aout2bin: Path

    def inputs(self, use, define=None):
        modules = {"use.o": use, "define.o": define if define is not None else
                   object_bytes(PROVIDER, symbol=(0x82, 1))}
        for name, data in modules.items():
            (self.work / name).write_bytes(data)
        return list(modules)

    def invoke(self, *args):
        out = self.work / "linked.o"
        out.unlink(missing_ok=True)
        run = subprocess.run([str(self.led), "-o", out.name, *args], cwd=self.work,
                             capture_output=True, text=True, timeout=10)
        return run, out

    def rejects(self, reason, *args):
        run, out = self.invoke(*args)
        self.assertGreater(run.returncode, 0, run.stderr)
        self.assertIn(reason, run.stderr)
        self.assertFalse(out.exists(), "linker left an output after rejecting input")

    def check_link(self, expected, *args, stamp=1, flags=HF_WIDE, base=0):
        run, out = self.invoke("-s", *args)
        self.assertEqual(run.returncode, 0, run.stderr)
        expected_file = object_bytes(expected, stamp=stamp, flags=flags)
        expected_file = expected_file[:20] + struct.pack("<I", base) + expected_file[24:]
        self.assertEqual(out.read_bytes(), expected_file)

    def test_external_relo8_exact_object(self):
        for order in (0, RELBR, RELWR, RELBR | RELWR):
            with self.subTest(order=hex(order)):
                mods = self.inputs(referring(kind=RELO8 | order, flags=HF_WIDE | 0x4))
                raw_size = len(PREFIX) + 8 + len(SUFFIX)
                expected = PREFIX + slot(ADDEND + 0x100 + raw_size + 1, order) + SUFFIX + PROVIDER
                self.check_link(expected, "-b0:0x100", *mods, "--wide", base=0x100)

    def test_narrow_linker_rejects_wide_header_even_without_relocations(self):
        mods = self.inputs(object_bytes(b"data"))
        self.rejects("wide object requires --wide", mods[0])

    def test_generic_narrow_reader_rejects_wide_header(self):
        mods = self.inputs(object_bytes(b"data"))
        run = subprocess.run([str(self.ashow), mods[0]], cwd=self.work,
                             capture_output=True, text=True, timeout=10)
        self.assertGreater(run.returncode, 0, run.stderr)
        self.assertIn("wide object not supported", run.stderr)
        self.assertEqual(run.stdout, "")

    def test_flat_image_reader_refuses_wide_but_accepts_narrow(self):
        out = self.work / "image.bin"
        for stamp, flags in ((1, HF_WIDE), (0, 0)):
            with self.subTest(stamp=stamp):
                mods = self.inputs(object_bytes(b"data", stamp=stamp, flags=flags))
                out.unlink(missing_ok=True)
                run = subprocess.run([str(self.aout2bin), mods[0], out.name],
                                     cwd=self.work, capture_output=True, text=True, timeout=10)
                if flags:
                    self.assertGreater(run.returncode, 0, run.stderr)
                    self.assertIn("wide object not supported", run.stderr)
                    self.assertFalse(out.exists())
                else:
                    self.assertEqual(run.returncode, 0, run.stderr)
                    self.assertEqual(out.read_bytes(), b"data")

    def test_mixed_objects_refused_in_either_order(self):
        mods = self.inputs(referring(), object_bytes(PROVIDER, symbol=(0x82, 1), stamp=0, flags=0))
        for order in (mods, mods[::-1]):
            self.rejects("--wide requires wide objects", "--wide", *order)

    def test_only_final_links_enabled(self):
        mods = self.inputs(referring())
        for option in ("-r", "-c", "-n", "-O0:0:0"):
            with self.subTest(option=option):
                self.rejects("--wide does not support", "--wide", option, *mods)
        self.rejects("undefined", "--wide", mods[0])

    def test_bad_wide_header(self):
        for stamp, flags in ((0, HF_WIDE), (1, 0), (2, HF_WIDE), (1, HF_WIDE | 0x8),
                             (1, HF_WIDE | 0x20)):
            with self.subTest(stamp=stamp, flags=flags):
                mods = self.inputs(referring(stamp=stamp, flags=flags))
                self.rejects("invalid wide object header", "--wide", *mods)

    def test_invalid_wide_container_records(self):
        blob = bytearray(referring())
        struct.pack_into("<I", blob, 12, 0xffffffff)  # oh_nemit leaves no room for tables
        self.rejects("wide object exceeds 32-bit or host file offsets", "--wide",
                     *self.inputs(blob))
        blob = bytearray(referring())
        struct.pack_into("<I", blob, 28, 39)  # os_foff points into the section table
        self.rejects("invalid wide section file layout", "--wide", *self.inputs(blob))
        self.rejects("invalid wide relocation symbol index", "--wide",
                     *self.inputs(referring(index=2)))

    def test_unsupported_relocation_kind_or_bits(self):
        for kind in (25, RELO8 | 0x1000):
            with self.subTest(kind=kind):
                mods = self.inputs(referring(kind=kind))
                self.rejects("unsupported wide relocation", "--wide", *mods)

    def test_relo8_in_narrow_object_is_not_reinterpreted(self):
        mods = self.inputs(referring(stamp=0, flags=0),
                           object_bytes(PROVIDER, symbol=(0x82, 1), stamp=0, flags=0))
        self.rejects("RELO8 requires a wide object", *mods)

    def test_slot_must_fit_in_emitted_bytes(self):
        for addr, sect in ((5, 2), (0xffffffff, 2), (2, 1), (2, 3)):
            with self.subTest(addr=addr, sect=sect):
                mods = self.inputs(referring(addr=addr, size=24, section=sect))
                self.rejects("wide relocation outside emitted section", "--wide", *mods)

    def test_wide_image_range_is_not_slot_width(self):
        mods = self.inputs(referring())
        self.rejects("wide image exceeds 32-bit address range", "--wide", "-b0:0xfffffff8", *mods)
        self.rejects("wide base or alignment exceeds 32 bits", "--wide", "-b0:0x100000000", *mods)
        (self.work / "empty.o").write_bytes(object_bytes(b"", size=0xffffffff, align=2))
        self.rejects("wide section exceeds 32-bit size", "--wide", "empty.o")
        (self.work / "empty.o").write_bytes(object_bytes(b"", size=0xffffffff))
        self.rejects("wide section exceeds 32-bit size", "--wide", "empty.o", *mods)

    def test_unstripped_output_keeps_32_bit_symbol_values(self):
        mods = self.inputs(referring(size=12, align=8))
        run, out = self.invoke("--wide", "-b0:0xffffffe0", *mods)
        self.assertEqual(run.returncode, 0, run.stderr)
        data = out.read_bytes()
        base, symbol = 0xffffffe0, 0xffffffe0 + 16 + 1
        payload = PREFIX + slot(ADDEND + symbol, 0) + SUFFIX + bytes(4) + PROVIDER
        self.assertEqual(struct.unpack_from("<6H2I", data),
                         (0x202, 1, HF_WIDE, 1, 0, 2, len(payload), 7))
        self.assertEqual(struct.unpack_from("<5I", data, 20), (base, len(payload), 40, len(payload), 1))
        self.assertEqual(data[40:40+len(payload)], payload)
        offset = 40 + len(payload)
        self.assertEqual(struct.unpack_from("<IHHI", data, offset), (offset + 24, 0x82, 0, symbol))
        self.assertEqual(struct.unpack_from("<IHHI", data, offset + 12), (0, 0x102, 0, base))
        self.assertEqual(data[offset + 24:], b"target\0")

    def test_pc_relative_and_modular_64_bit_addends(self):
        # As in RELO4, the stored PC-relative addend already accounts for or_addr.
        mods = self.inputs(referring(kind=RELO8 | RELPC, addend=-2))
        expected = PREFIX + slot(-2 + 12 + 1, 0) + SUFFIX + PROVIDER
        self.check_link(expected, "--wide", "-b0:0x100", *mods, base=0x100)
        # Provider first: subtract the user's nonzero module offset as well.
        expected = PROVIDER + PREFIX + slot(-2 + 1 - len(PROVIDER), 0) + SUFFIX
        self.check_link(expected, "--wide", "-b0:0x100", *mods[::-1], base=0x100)
        mods = self.inputs(referring(addend=-2))
        expected = PREFIX + slot(-2 + 0x100 + 12 + 1, 0) + SUFFIX + PROVIDER
        self.check_link(expected, "--wide", "-b0:0x100", *mods, base=0x100)

    def test_relo4_still_wraps_at_32_bits_in_both_modes(self):
        expected = PREFIX + struct.pack("<I", 8) + SUFFIX + PROVIDER
        for stamp, flags, args in ((0, 0, ()), (1, HF_WIDE, ("--wide",))):
            mods = self.inputs(referring(kind=RELO4, addend=0xffffffff, stamp=stamp, flags=flags),
                               object_bytes(PROVIDER, symbol=(0x82, 1), stamp=stamp, flags=flags))
            self.check_link(expected, *args, *mods, stamp=stamp, flags=flags)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--led", type=Path, required=True)
    parser.add_argument("--ashow", type=Path, required=True)
    parser.add_argument("--aout2bin", type=Path, required=True)
    parser.add_argument("--work", type=Path, default=ROOT / ".obj/wide-object-fixtures")
    args, unittest_args = parser.parse_known_args()
    ObjectLink.led = args.led.resolve(strict=True)
    ObjectLink.ashow = args.ashow.resolve(strict=True)
    ObjectLink.aout2bin = args.aout2bin.resolve(strict=True)
    ObjectLink.work = args.work.resolve()
    ObjectLink.work.mkdir(parents=True, exist_ok=True)
    unittest.main(argv=[__file__, *unittest_args], verbosity=2)


if __name__ == "__main__":
    main()
