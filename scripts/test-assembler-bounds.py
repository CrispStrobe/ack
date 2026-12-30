#!/usr/bin/env python3
"""Exercise the prototype assembler's location counter and optional ASLD reader.

Pass a built assembler and its section width, e.g.
python3 scripts/test-assembler-bounds.py .obj/mach/z80/+as/as 16
Use 31 for signed long32, 32 for long64 or uint32_t. For ASLD, build
the same assembler with ASLD defined in mach0.c and pass --asld.
"""
import argparse
from pathlib import Path
import struct
import subprocess
import tempfile


def check(assembler, work, source, error=None, archive=None):
    text = work / "test.s"
    output = work / "test.o"
    text.write_text(".sect .data\n" + source + "\n")
    output.unlink(missing_ok=True)
    command = [assembler, "-o", output, text]
    if archive is not None:
        library = work / "test.a"
        library.write_bytes(struct.pack("<H", 0o177545) + archive)
        command.append(library)
    result = subprocess.run(command, cwd=work, capture_output=True, timeout=5)
    if error is None:
        if result.returncode == 0:
            return output.read_bytes()
    elif result.returncode > 0 and error.encode() in result.stderr:
        return
    raise RuntimeError(f"{source!r}, expected {error or 'success'}, "
                       f"got {result.returncode} {result.stderr!r}")


def sections(assembler, work, bits):
    limit = (1 << bits) - 1
    obj = check(assembler, work, ".align 0\n.data1 1\n.align 8\n.data1 2")
    _, size, offset, length, alignment = struct.unpack_from("<5I", obj, 20)
    if (size, length, alignment, obj[offset:offset+length]) != (9, 9, 8, b"\1" + bytes(7) + b"\2"):
        raise RuntimeError("incorrect aligned section")
    # Trailing space consumes no file data. Never emit bytes after a large
    # hole in the control case, even if a broken assembler accepts it.
    for directive in (".space", ".seek"):
        obj = check(assembler, work, f"{directive} {limit}")
        if struct.unpack_from("<I", obj, 24)[0] != limit:
            raise RuntimeError(f"{directive} truncated a representable section")
        check(assembler, work, f"{directive} {limit+1}", "section too large")
        check(assembler, work, f"{directive} -1", "section too large")
    check(assembler, work, f".space {limit}\n.space 1", "section too large")
    check(assembler, work, f".seek {limit}\n.align 8", "section too large")
    check(assembler, work, f".align {limit+1}", "illegal alignment")
    check(assembler, work, ".align -1", "illegal alignment")


def i86_opcodes(assembler, work):
    obj = check(assembler, work, "aam\naad\nclts")
    _, _, offset, length, _ = struct.unpack_from("<5I", obj, 20)
    if obj[offset:offset + length] != bytes.fromhex("d4 0a d5 0a 0f 06"):
        raise RuntimeError("incorrect i86 bytes for aam, aad or clts")


def archives(assembler, work):
    def member(data, size=None):
        n = len(data) if size is None else size
        return struct.pack("<22x2H", n >> 16, n & 65535) + data + bytes(n % 2)

    ref = ".extern target\n.data2 target"
    for prefix in (b".sect .data\n.define target\n", b".define target\n.sect .data\n"):
        check(assembler, work, ref, archive=member(prefix + b"target: .data1 1\n"))
    check(assembler, work, ref, "invalid archive member size", member(b"", 0x80000000))
    check(assembler, work, ref, "cannot read archive header", b"short")
    check(assembler, work, ref, "unterminated archive section directive", member(b".sect .data"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assembler", type=Path)
    parser.add_argument("bits", type=int, choices=(16, 31, 32))
    parser.add_argument("--asld", action="store_true")
    parser.add_argument("--i86", action="store_true", help="also check i86 two-byte opcodes")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        sections(args.assembler.resolve(), Path(work), args.bits)
        if args.i86:
            i86_opcodes(args.assembler.resolve(), Path(work))
        if args.asld:
            archives(args.assembler.resolve(), Path(work))
    print(f"{args.assembler} passed")


if __name__ == "__main__":
    main()
