#!/usr/bin/env python3
"""Compare an ACK AVR assembly source against GNU avr-as, byte for byte.

    cmp.py <source.s> [--keep]

Both sides are linked (.text at 0, .data at 0x100) because GNU as leaves a
relocation for every branch and absolute address, and the sections are then
compared one by one in the order the source switches to them.
"""
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OBJ = os.path.join(ROOT, ".obj/nat")
AS = os.path.join(OBJ, "mach/avr/+as/as")
LED = os.path.join(OBJ, "util/led/+led/led")

SZ_HEAD = 20
SZ_SECT = 20
BASES = {".text": 0x0, ".rom": 0x0, ".data": 0x100, ".bss": 0x100}


def run(cmd, **kw):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **kw)
    if r.returncode:
        raise RuntimeError("%s failed:\n%s" % (" ".join(cmd), r.stdout.decode()))
    return r.stdout.decode()


def ack_sections(path):
    data = open(path, "rb").read()
    magic, _s, _f, nsect, _nr, _nn, _ne, _nc = struct.unpack_from("<6H2I", data, 0)
    assert magic == 0x0202, "not an ack.out file"
    out = []
    for i in range(nsect):
        base, size, foff, flen, lign = struct.unpack_from("<5I", data, SZ_HEAD + i * SZ_SECT)
        out.append((base, size, data[foff:foff + flen]))
    return out


def sections_of(src):
    names = []
    for line in open(src):
        m = re.match(r"^\s*\.sect\s+(\S+)", line)
        if m and m.group(1) not in names:
            names.append(m.group(1))
    return names


def gas_source(src):
    sect = {".text": ".text", ".rom": ".section .rom",
            ".data": ".data", ".bss": ".bss"}
    directive = {".data4": ".long", ".data2": ".word", ".data1": ".byte"}
    out = []
    for line in open(src):
        line = line.rstrip("\n")
        s = line.strip()
        if s.startswith(".sect"):
            out.append(sect[s.split()[1]] + "\n")
            continue
        if s.startswith((".define", ".extern")):
            # ACK exports a symbol with .define/.extern; GNU as needs .global
            out.append(".global %s\n" % s.split()[1])
            continue
        line = line.split("!", 1)[0]
        for k, v in directive.items():
            if line.strip().startswith(k):
                line = line.replace(k, v, 1)
                break
        out.append(line + "\n")
    return "".join(out)


def first_diff(a, b):
    for i in range(min(len(a), len(b))):
        if a[i] != b[i]:
            return i
    return min(len(a), len(b))


def main(argv):
    src = argv[1]
    keep = "--keep" in argv
    tmp = tempfile.mkdtemp()
    names = sections_of(src)
    try:
        ack_o = os.path.join(tmp, "ack.o")
        run([AS, "-o", ack_o, src])
        ack_out = os.path.join(tmp, "ack.out")
        baseflags = ["-b%d:0x%x" % (i, BASES[n]) for i, n in enumerate(names)]
        run([LED, "-o", ack_out] + baseflags + [ack_o])
        gas_s = os.path.join(tmp, "gas.s")
        open(gas_s, "w").write(gas_source(src))
        gas_o = os.path.join(tmp, "gas.o")
        run(["avr-as", "-mmcu=atmega328p", "-o", gas_o, gas_s])
        # The default AVR linker script keeps .data above 0x800000 (the
        # data-space offset), so a script of our own is used to put the
        # sections where the ACK side puts them.
        ldscript = os.path.join(tmp, "avr.ld")
        open(ldscript, "w").write(
            "SECTIONS\n{\n"
            "  .text 0x0 : { *(.text) }\n"
            "  .data 0x100 : { *(.data) }\n"
            "  .bss 0x100 : { *(.bss) *(COMMON) }\n"
            "}\n")
        gas_elf = os.path.join(tmp, "gas.elf")
        run(["avr-ld", "-T", ldscript, "-o", gas_elf, gas_o])
        ack = ack_sections(ack_out)
        rc = 0
        for i, name in enumerate(names):
            if i >= len(ack):
                print("%s: missing on the ACK side" % name)
                rc = 1
                continue
            # led does not store the trailing zeros of a section; the
            # section size still counts them.
            a = ack[i][2].ljust(ack[i][1], b"\0")
            gas_bin = os.path.join(tmp, "gas.bin")
            run(["avr-objcopy", "-O", "binary", "-j", name, gas_elf, gas_bin])
            g = open(gas_bin, "rb").read()
            if a == g:
                print("%-6s identical: %d bytes" % (name, len(a)))
                continue
            rc = 1
            i2 = first_diff(a, g)
            print("%s: %d bytes vs gas %d; first difference at 0x%x "
                  "(ack %02x gas %02x)" % (name, len(a), len(g), i2,
                                           a[i2] if i2 < len(a) else 0,
                                           g[i2] if i2 < len(g) else 0))
        return rc
    finally:
        if keep:
            print("kept " + tmp)
        else:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
