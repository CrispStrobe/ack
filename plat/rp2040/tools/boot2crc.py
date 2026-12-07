#!/usr/bin/env python3
"""Pad an RP2040 boot2 blob to 256 bytes and write its bootrom checksum.

The mask ROM copies the first 256 bytes of flash to SRAM, checks the header
word (word 0 must be an SRAM stack pointer) and word 1 (a Thumb reset vector),
then compares the last word against the CRC32 of the preceding 252 bytes.  A
mismatch is fatal: the ROM drops into its own USB boot path and the image
never runs, so this step is not optional for a real Pico.

The checksum is the ROM's "bass-ackward" CRC32 as implemented by the pico-sdk's
pad_checksum: the standard reflected CRC32 with the seed inverted, computed
over byte-reversed input, then bit-reversed.  It is reproduced here rather than
shelled out to the SDK so the platform builds with nothing but ACK and Python.

    boot2crc.py boot2.bin              # pad to 252 + append the CRC, in place
    boot2crc.py boot2.bin --verify     # check an existing 256-byte blob

Exit status 1 on a blob that is too large or whose checksum does not match.
"""

import argparse
import binascii
import struct
import sys

SIZE = 256
CHECKED = SIZE - 4


def bitrev(x, width):
    return int("{:0{w}b}".format(x, w=width)[::-1], 2)


def bootrom_crc(data):
    """The RP2040 bootrom CRC32 of `data` (0..252 bytes)."""
    assert len(data) <= CHECKED
    padded = bytes(data) + bytes(CHECKED - len(data))
    rev = bytes(bitrev(b, 8) for b in padded)
    crc = (binascii.crc32(rev, 0xFFFFFFFF) ^ 0xFFFFFFFF) & 0xFFFFFFFF
    return bitrev(crc, 32)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("blob", help="boot2 binary (padded and checksummed in place)")
    ap.add_argument("--verify", action="store_true",
                    help="verify instead of write")
    args = ap.parse_args()

    with open(args.blob, "rb") as f:
        data = f.read()

    if args.verify:
        if len(data) != SIZE:
            sys.exit("%s: %d bytes, expected %d" % (args.blob, len(data), SIZE))
        want = bootrom_crc(data[:CHECKED])
        got = struct.unpack("<L", data[CHECKED:])[0]
        if want != got:
            sys.exit("%s: boot2 checksum 0x%08x, expected 0x%08x"
                     % (args.blob, got, want))
        print("%s: boot2 checksum 0x%08x ok" % (args.blob, got))
        return

    if len(data) > CHECKED:
        sys.exit("%s: %d bytes of boot2, the ROM only reads %d"
                 % (args.blob, len(data), CHECKED))
    data = data[:CHECKED] + bytes(CHECKED - len(data))
    data += struct.pack("<L", bootrom_crc(data))
    with open(args.blob, "wb") as f:
        f.write(data)
    print("%s: %d bytes, checksum 0x%08x"
          % (args.blob, len(data), struct.unpack("<L", data[CHECKED:])[0]))


if __name__ == "__main__":
    main()
