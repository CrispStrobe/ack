#!/usr/bin/env python3
"""Convert an ack.out file produced by led into a flat binary image.

ACK's `led` links a .out in which every section has a base address
(`os_base`) and a block of emitted bytes at a file offset (`os_foff`,
`os_flen`).  For a bare-metal image the sections are laid out from the base
of the first one, so a straight concatenation in section order is the image
that a loader (or qemu's `-kernel`) wants.

Usage: aout2bin.py <file.out> <file.bin>
"""
import struct
import sys

SZ_HEAD = 20
SZ_SECT = 20


def main(argv):
    if len(argv) != 3:
        sys.exit("usage: aout2bin.py <file.out> <file.bin>")
    data = open(argv[1], "rb").read()
    (magic, _stamp, _flags, nsect, _nrelo, _nname, _nemit, _nchar) = \
        struct.unpack_from("<6H2I", data, 0)
    if magic != 0x0202:
        sys.exit("not an ack.out file (magic 0x%04x)" % magic)
    image = bytearray()
    for i in range(nsect):
        (_base, size, foff, flen, _lign) = struct.unpack_from(
            "<5I", data, SZ_HEAD + i * SZ_SECT)
        # Section alignment leaves gaps; a loader sees them as zeroes.
        base = base_of(i, data)
        if base < len(image):
            sys.exit("section %d starts inside its predecessor" % i)
        image += bytes(base - len(image))
        image += data[foff:foff + flen]
        image += bytes(size - flen)
    open(argv[2], "wb").write(image)


def base_of(i, data):
    return struct.unpack_from("<I", data, SZ_HEAD + i * SZ_SECT)[0]


if __name__ == "__main__":
    main(sys.argv)
