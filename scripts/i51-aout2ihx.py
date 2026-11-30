#!/usr/bin/env python3
"""Write an ACK a.out as Intel HEX, every section at its own base
(I51-PLAN M5.1).

    i51-aout2ihx.py prog.out prog.ihx

aslod (the platforms' loader) wants the four ACK sections one after the
other, as the compilers lay them out. Assembly converted by
scripts/sdas2ack.py puts each .org area in a section of its own at an
address of its choosing, with gaps between them; this writes exactly the
bytes each section holds, at its base, and nothing for the gaps.
"""
import struct
import sys

O_MAGIC = 0x0202


def sections(data):
    """[(base, bytes)] of the sections that hold bytes."""
    magic, _stamp, _flags, nsect, _nrelo, _nname, _nemit, _nchar = \
        struct.unpack_from("<6H2I", data, 0)
    if magic != O_MAGIC:
        raise SystemExit("not an ACK a.out")
    out = []
    for i in range(nsect):
        base, _size, foff, flen, _lign = struct.unpack_from("<5I", data, 20 + 20 * i)
        if flen:
            out.append((base, data[foff:foff + flen]))
    return out


def ihx(secs):
    lines = []
    for base, blob in secs:
        for off in range(0, len(blob), 16):
            chunk = blob[off:off + 16]
            addr = base + off
            rec = bytes([len(chunk), addr >> 8 & 255, addr & 255, 0]) + chunk
            lines.append(":" + rec.hex().upper() + f"{-sum(rec) & 255:02X}")
    lines.append(":00000001FF")
    return "\n".join(lines) + "\n"


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    secs = sections(open(sys.argv[1], "rb").read())
    for base, blob in secs:
        if base + len(blob) > 0x10000:
            raise SystemExit(f"a section at 0x{base:x} runs past 64 KB")
    open(sys.argv[2], "w").write(ihx(secs))


if __name__ == "__main__":
    main()
