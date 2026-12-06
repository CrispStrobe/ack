#!/usr/bin/env python3
"""Regression tests for the ACK AVR (ATmega328P, avr5) assembler and its
relocations, in the spirit of tests/mach-thumb/run-tests.py.

    run-tests.py [ackdir]

ackdir is the work tree that holds `.obj/nat` (default: two directories above
this script).  The checks:

  instructions  every instruction form: the bytes ACK's `as' produces, after
                linking, must be identical to `avr-as -mmcu=atmega328p'.

Exit status: 0 all pass, 1 a test failed, 77 nothing could be tested (the GNU
AVR toolchain is missing).
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cmp as cmpmod                      # noqa: E402  (comparison helpers)

GAS = "avr-as"
LD = "avr-ld"
OBJCOPY = "avr-objcopy"

failures = []
skipped = []


def run(cmd, **kw):
    return subprocess.run(cmd, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, **kw)


def have(tool):
    return shutil.which(tool) is not None


def ok(name, msg=""):
    print("PASS %-14s %s" % (name, msg))


def fail(name, msg):
    print("FAIL %-14s %s" % (name, msg))
    failures.append(name)


def skip(name, why):
    print("SKIP %-14s %s" % (name, why))
    skipped.append(name)


class Tools:
    def __init__(self, ackdir):
        obj = os.path.join(ackdir, ".obj/nat")
        self.asm = os.path.join(obj, "mach/avr/+as/as")
        self.led = os.path.join(obj, "util/led/+led/led")
        self.mcg = os.path.join(obj, "mach/avr/+mcg/mcg")
        self.cem = os.path.join(obj, "staging/lib/ack/em_cemcom.ansi")

    def missing(self):
        return [p for p in (self.asm, self.led) if not os.path.exists(p)]


def gas_toolchain():
    return have(GAS) and have(LD) and have(OBJCOPY)


def ld_script(tmp):
    path = os.path.join(tmp, "avr.ld")
    open(path, "w").write(
        "SECTIONS\n{\n"
        "  .text 0x0 : { *(.text) }\n"
        "  .data 0x100 : { *(.data) }\n"
        "  .bss 0x100 : { *(.bss) *(COMMON) }\n"
        "}\n")
    return path


def gas_assemble(tmp, src, tag="g"):
    s = os.path.join(tmp, tag + ".s")
    open(s, "w").write(cmpmod.gas_source(src))
    o = os.path.join(tmp, tag + ".o")
    r = run([GAS, "-mmcu=atmega328p", "-o", o, s])
    if r.returncode:
        raise RuntimeError("avr-as failed on %s: %s"
                           % (os.path.basename(src), r.stdout.decode().strip()))
    return o


def gas_link(tmp, sources):
    objs = [gas_assemble(tmp, src, "g%d" % i) for i, src in enumerate(sources)]
    elf = os.path.join(tmp, "g.elf")
    r = run([LD, "-T", ld_script(tmp), "-o", elf] + objs)
    if r.returncode:
        raise RuntimeError("avr-ld failed: " + r.stdout.decode().strip())
    return elf


def ack_link(tools, tmp, sources, bases, out="ab.out"):
    objs = []
    for i, src in enumerate(sources):
        o = os.path.join(tmp, "a%d.o" % i)
        r = run([tools.asm, "-o", o, src])
        if r.returncode:
            raise RuntimeError("as failed on %s: %s"
                               % (os.path.basename(src),
                                  r.stdout.decode().strip()))
        objs.append(o)
    out = os.path.join(tmp, out)
    flags = ["-b%d:0x%x" % (i, b) for i, b in enumerate(bases)]
    r = run([tools.led, "-o", out] + flags + objs)
    if r.returncode:
        raise RuntimeError("led failed: " + r.stdout.decode().strip())
    return out


def gas_section(elf, tmp, name):
    binf = os.path.join(tmp, "g.bin")
    if os.path.exists(binf):
        os.unlink(binf)
    r = run([OBJCOPY, "-O", "binary", "-j", name, elf, binf])
    if r.returncode:
        raise RuntimeError("avr-objcopy failed: " + r.stdout.decode().strip())
    return open(binf, "rb").read()


def report_sections(name, tag, ack, names, gbytes):
    for i, sect in enumerate(names):
        a = ack[i][2].ljust(ack[i][1], b"\0")
        g = gbytes[sect]
        if a == g:
            ok(name, "%s %s: %d bytes identical to GNU as"
               % (tag, sect, len(a)))
        else:
            j = cmpmod.first_diff(a, g)
            fail(name, "%s %s: %d vs %d bytes, first difference at 0x%x "
                 "(ack %02x gas %02x)"
                 % (tag, sect, len(a), len(g), j,
                    a[j] if j < len(a) else 0, g[j] if j < len(g) else 0))


# ---------------------------------------------------------------- tests

def test_instructions(tools):
    for base in ("instructions.s", "data.s"):
        src = os.path.join(HERE, base)
        if not gas_toolchain():
            skip("instructions", "the GNU AVR toolchain is not installed")
            return
        tmp = tempfile.mkdtemp()
        try:
            names = cmpmod.sections_of(src)
            bases = [cmpmod.BASES[n] for n in names]
            out = ack_link(tools, tmp, [src], bases)
            ack = cmpmod.ack_sections(out)
            elf = gas_link(tmp, [src])
            report_sections("instructions", base, ack, names,
                            {n: gas_section(elf, tmp, n) for n in names})
        except RuntimeError as e:
            fail("instructions", str(e).replace("\n", " ")[:300])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


def main(argv):
    ackdir = argv[1] if len(argv) > 1 else os.path.dirname(
        os.path.dirname(HERE))
    ackdir = os.path.abspath(ackdir)
    tools = Tools(ackdir)
    missing = tools.missing()
    if missing:
        print("missing tools (build them first): " + ", ".join(missing))
        return 77
    for t in (test_instructions,):
        try:
            t(tools)
        except RuntimeError as e:
            fail(t.__name__[5:], str(e).replace("\n", " ")[:300])
    print()
    if failures:
        print("%d test(s) failed: %s" % (len(failures), ", ".join(failures)))
        return 1
    print("all checks passed%s"
          % ((", %d skipped" % len(skipped)) if skipped else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
