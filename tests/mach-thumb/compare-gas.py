#!/usr/bin/env python3
"""Byte comparison of the ACK Thumb assembler against GNU as.

For each .s file: assemble with mach/thumb/+as, link with led, and extract the
.text bytes from the a.out; assemble the same source with
`arm-none-eabi-as -mcpu=cortex-m0` and extract the .text bytes from the ELF
object.  The two byte strings must be identical.

The ACK source uses `.sect .text`/`.rom`/`.data`/`.bss`; the copy handed to
GNU as gets those lines dropped and `.syntax unified`/`.thumb` in front.

Usage: compare-gas.py <ackdir> <file.s> [more.s ...]
Exit status 0 on success, 1 on a mismatch, 77 when the tools are missing.
"""
import os
import subprocess
import sys
import tempfile

OBJCOPY = "arm-none-eabi-objcopy"
GAS = "arm-none-eabi-as"
SZ_HEAD = 20
SZ_SECT = 20


def sh(cmd):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def ack_text(ackdir, src, tmp):
    asm = os.path.join(ackdir, ".obj/nat/mach/thumb/+as/as")
    led = os.path.join(ackdir, ".obj/nat/util/led/+led/led")
    out = os.path.join(tmp, "test.o")
    linked = os.path.join(tmp, "test.out")
    r = sh([asm, "-o", out, src])
    if r.returncode:
        sys.exit("ack as failed on %s:\n%s" % (src, r.stdout.decode()))
    r = sh([led, "-o", linked, out])
    if r.returncode:
        sys.exit("led failed on %s:\n%s" % (src, r.stdout.decode()))
    import struct
    data = open(linked, "rb").read()
    (magic, _stamp, _flags, nsect, _nrelo, _nname, _nemit, _nchar) = \
        struct.unpack_from("<6H2I", data, 0)
    assert magic == 0x0202
    for i in range(nsect):
        base, _size, foff, flen, _lign = struct.unpack_from(
            "<5I", data, SZ_HEAD + i * SZ_SECT)
        # .text is the first ACK section written by mcg and by the corpus
        if i == 0:
            return data[foff:foff + flen]
    sys.exit("no sections in %s" % linked)


def gas_text(src, tmp):
    gasrc = os.path.join(tmp, "gas.s")
    with open(src) as f:
        body = []
        for l in f:
            if l.startswith(".sect") or l.startswith("!"):
                continue
            # ACK's .align takes a byte count, GNU as's takes a power of two
            if l.startswith(".align"):
                l = ".balign" + l[len(".align"):]
            body.append(l)
    open(gasrc, "w").write(".syntax unified\n.thumb\n.text\n" + "".join(body))
    obj = os.path.join(tmp, "gas.o")
    binimg = os.path.join(tmp, "gas.bin")
    r = sh([GAS, "-mcpu=cortex-m0", "-o", obj, gasrc])
    if r.returncode:
        sys.exit("arm-none-eabi-as failed on %s:\n%s" % (src, r.stdout.decode()))
    r = sh([OBJCOPY, "-O", "binary", "-j", ".text", obj, binimg])
    if r.returncode:
        sys.exit("objcopy failed on %s:\n%s" % (src, r.stdout.decode()))
    return open(binimg, "rb").read()


def main(argv):
    if len(argv) < 3:
        sys.exit("usage: compare-gas.py <ackdir> <file.s> ...")
    if not sh(["which", GAS, OBJCOPY]).returncode == 0:
        print("SKIP: arm-none-eabi-as/objcopy not installed")
        return 77
    ackdir = argv[1]
    bad = 0
    for src in argv[2:]:
        with tempfile.TemporaryDirectory() as tmp:
            a = ack_text(ackdir, src, tmp)
            g = gas_text(src, tmp)
        if a == g:
            print("ok   %s (%d bytes)" % (src, len(a)))
        else:
            bad += 1
            print("FAIL %s (%d bytes vs gas %d bytes)" % (src, len(a), len(g)))
            for i in range(max(len(a), len(g))):
                ab = a[i] if i < len(a) else None
                gb = g[i] if i < len(g) else None
                if ab != gb:
                    print("  first difference at offset 0x%x: ack %r gas %r"
                          % (i, ab, gb))
                    break
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
