#!/usr/bin/env python3
"""Check section extents and the unbound import tables of ACK win32 programs."""

from pathlib import Path
import struct
import sys


def check(data):
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    opt = pe + 24
    if data[pe:pe + 4] != b"PE\0\0" or struct.unpack_from("<H", data, opt)[0] != 0x10B:
        raise ValueError("expected PE32")
    count = struct.unpack_from("<H", data, pe + 6)[0]
    table = opt + struct.unpack_from("<H", data, pe + 20)[0]
    section_align, file_align = struct.unpack_from("<II", data, opt + 32)
    image_size, header_size = struct.unpack_from("<II", data, opt + 56)
    if (section_align, file_align) != (0x1000, 0x200):
        raise ValueError("unexpected win32 section or file alignment")
    if not table + count * 40 <= header_size <= len(data) or header_size % file_align:
        raise ValueError("invalid PE header extent")

    def rounded(size):
        return (size + section_align - 1) & -section_align

    # return42 has no initialized data. A zero-width .data would
    # occupy the same RVA as .bss and prevent native startup.
    next_rva = rounded(header_size)
    sections = []
    for i in range(count):
        size, rva, rawsize, rawptr = struct.unpack_from("<IIII", data, table + 40 * i + 8)
        if not size or rva != next_rva:
            raise ValueError(f"section {i}: size {size:#x}, RVA {rva:#x}, expected a nonempty section at {next_rva:#x}")
        next_rva += rounded(size)
        if rawsize and rawptr + rawsize > len(data):
            raise ValueError(f"{len(data)} bytes, but section {i} ends at {rawptr + rawsize}")
        sections.append((rva, min(size, rawsize), rawptr))

    if image_size != next_rva:
        raise ValueError("image size disagrees with section extents")

    def mapped(rva, length):
        for start, size, offset in sections:
            if start <= rva and rva + length <= start + size:
                return offset + rva - start
        raise ValueError(f"unmapped range at RVA {rva:#x} ({length} bytes)")

    # The stock win32 runtime imports from one DLL. Reading just the lookup
    # table (as objdump does) misses an empty FirstThunk array at startup.
    directory, size = struct.unpack_from("<II", data, opt + 96 + 8)
    if size != 40:
        raise ValueError("expected one import descriptor and its terminator")
    desc = mapped(directory, size)
    lookup, _, _, dll, first = struct.unpack_from("<IIIII", data, desc)
    if any(data[desc + 20:desc + 40]) or not lookup or not first or lookup == first:
        raise ValueError("invalid import descriptor or terminator")
    name = mapped(dll, 13)
    if data[name:name + 13].lower() != b"kernel32.dll\0":
        raise ValueError("expected kernel32.dll")
    iat, length = struct.unpack_from("<II", data, opt + 96 + 12 * 8)
    if iat != first or length < 8 or length % 4:
        raise ValueError("invalid import address directory")
    address = mapped(iat, length)
    names = mapped(lookup, length)
    if data[address:address + length] != data[names:names + length]:
        raise ValueError("unbound import address table differs from lookup table")
    entries = struct.unpack_from(f"<{length // 4}I", data, names)
    if entries[-1] or not all(entries[:-1]):
        raise ValueError("missing or premature import terminator")
    for entry in entries[:-1]:
        mapped(entry, 3)  # two-byte hint and at least the first name byte


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: pe-extent.py image.exe ...")
    bad = False
    for path in sys.argv[1:]:
        try:
            check(Path(path).read_bytes())
        except (ValueError, struct.error) as exc:
            print(f"{path}: {exc}", file=sys.stderr)
            bad = True
    sys.exit(int(bad))
