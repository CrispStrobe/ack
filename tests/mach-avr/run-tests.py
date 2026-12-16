#!/usr/bin/env python3
"""Regression tests for the ACK AVR (ATmega328P, avr5) assembler and its
relocations, in the spirit of tests/mach-thumb/run-tests.py.

    run-tests.py [ackdir]

ackdir is the work tree that holds `.obj/nat` (default: two directories above
this script).  The checks:

  instructions  every instruction form: the bytes ACK's `as' produces, after
                linking, must be identical to `avr-as -mmcu=atmega328p'.
  link          two modules; rcall, call/jmp, lo8/hi8/pm_* of data and code,
                and lds/sts all cross the module boundary.  The linked image
                must be identical to GNU as + ld.
  range         a branch further away than its field reaches is refused by
                `as'; the same across modules is refused by `led'.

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


def test_link(tools):
    a_src = os.path.join(HERE, "link-a.s")
    b_src = os.path.join(HERE, "link-b.s")
    tmp = tempfile.mkdtemp()
    try:
        names = cmpmod.sections_of(a_src)
        bases = [cmpmod.BASES[n] for n in names]
        out = ack_link(tools, tmp, [a_src, b_src], bases)
        ack = cmpmod.ack_sections(out)
        if not gas_toolchain():
            skip("link", "the GNU AVR toolchain is not installed")
            return
        elf = gas_link(tmp, [a_src, b_src])
        report_sections("link", "two modules", ack, names,
                        {n: gas_section(elf, tmp, n) for n in names})
    except RuntimeError as e:
        fail("link", str(e).replace("\n", " ")[:300])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_page_carry(tools):
    """High-byte immediates and data need the complete local addend at link time."""
    sections = ".sect .text\n.sect .rom\n.sect .data\n.sect .bss\n.sect .text\n"
    with tempfile.TemporaryDirectory() as tmp:
        pad, reader = (os.path.join(tmp, name) for name in ("pad.s", "reader.s"))
        with open(pad, "w") as stream:
            stream.write(sections + ".space 0x1f0\n")
        with open(reader, "w") as stream:
            stream.write(sections + """ldi r30, lo8(target)
ldi r31, hi8(target)
ldi r24, pm_lo8(target)
ldi r25, pm_hi8(target)
.space 0x18
target:
nop
.sect .rom
.data1 lo8(target)
.data1 hi8(target)
""")
        out = ack_link(tools, tmp, [pad, reader], [0, 0x212, 0x100, 0x100])
        text, rom, *_ = cmpmod.ack_sections(out)
        expected = bytes.fromhex("e0 e1 f2 e0 88 e0 91 e0")
        if text[2][0x1f0:0x1f8] == expected and rom[2] == bytes.fromhex("10 02"):
            ok("page-carry", "byte address 0x0210 and word address 0x0108")
        else:
            fail("page-carry", "lost the low-byte carry in an LDI or data relocation")


def test_range(tools):
    """What cannot be expressed must be refused, not truncated."""
    tmp = tempfile.mkdtemp()
    try:
        for src, tag, what in ((os.path.join(HERE, "far.s"), "range-asm",
                                "rjmp 4 KB away"),
                               (os.path.join(HERE, "far7.s"), "range-asm7",
                                "breq 300 bytes away")):
            r = run([tools.asm, "-o", os.path.join(tmp, "f.o"), src])
            text = r.stdout.decode()
            if r.returncode and "does not fit" in text:
                ok(tag, "refused %s: %s"
                   % (what, text.strip().splitlines()[-1]))
            else:
                fail(tag, "as accepted %s (rc=%d): %s"
                     % (what, r.returncode, text[-200:]))
        # Across modules: A is at 0, B's code section is placed 8 KB away, so
        # A's rcall cannot reach B and led has to say so.
        objs = []
        for i, n in enumerate(("far-a.s", "far-b.s")):
            o = os.path.join(tmp, "fa%d.o" % i)
            r = run([tools.asm, "-o", o, os.path.join(HERE, n)])
            objs.append(o)
        r = run([tools.led, "-o", os.path.join(tmp, "far.out"),
                 "-b1:0x2000"] + objs)
        text = r.stdout.decode()
        if r.returncode and "outside the 12-bit word range" in text:
            ok("range-link", "refused: " + text.strip().splitlines()[-1])
        else:
            fail("range-link", "led accepted an rcall 8 KB away (rc=%d): %s"
                 % (r.returncode, text[-200:]))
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
    for t in (test_instructions, test_link, test_page_carry, test_range):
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
