#!/usr/bin/env python3
"""Regression tests for the ACK Thumb (ARMv6-M) assembler and its
relocations.

    run-tests.py [ackdir]

ackdir is the work tree that holds `.obj/nat` (default: two directories above
this script).  Three things are checked:

  instructions  every instruction form: the bytes ACK's `as` produces must be
                identical to `arm-none-eabi-as -mcpu=cortex-m0`.
  link          two modules, a BL across them and a literal-pool word holding
                the address of an external data object: the linked image must
                be identical to GNU as + ld, and must run on qemu
                (-M mps2-an385) and exit with 42.
  bl-range      a BL 64 MB away must be refused by led, not mis-linked.
  top           the optimizer after the code generator: small functions and
                what must come out.
  m3            `cg output -> ACK as -> led` for return 6*7, run on qemu; the
                generated code must also match GNU as byte for byte.

Exit status: 0 all pass, 1 a test failed, 77 nothing could be tested (the
GNU ARM toolchain or qemu is missing).
"""
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

GAS = "arm-none-eabi-as"
OBJCOPY = "arm-none-eabi-objcopy"
LD = "arm-none-eabi-ld"
QEMU = "qemu-system-arm"
BASEDIR = os.path.dirname(os.path.abspath(__file__))

SZ_HEAD = 20
SZ_SECT = 20

failures = []
skipped = []


def run(cmd, **kw):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **kw)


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
    def __init__(self, ackdir, objdir=None):
        self.ackdir = ackdir
        # scripts/target-matrix.py names the build it is qualifying.
        objdir = objdir or os.environ.get("ACKMATRIX_OBJ")
        obj = objdir or os.path.join(ackdir, ".obj/nat")
        if objdir is None and not os.path.isdir(obj) and os.path.isdir(
                os.path.join(ackdir, ".obj/mach")):
            obj = os.path.join(ackdir, ".obj")
        self.asm = os.path.join(obj, "mach/thumb/+as/as")
        self.mcg = os.path.join(obj, "mach/thumb/+mcg/mcg")
        self.top = os.path.join(obj, "mach/thumb/+top/top")
        self.led = os.path.join(obj, "util/led/+led/led")
        self.cem = os.path.join(obj, "staging/lib/ack/em_cemcom.ansi")
        self.cpp = os.path.join(obj, "staging/lib/ack/cpp.ansi")
        self.obj = obj
        self.mps2_include_flags = [
            "-I" + os.path.join(ackdir, "lang/cem/libcc.ansi/headers"),
            "-I" + os.path.join(obj, "lang/cem/libcc.ansi/headers/+headers_hdr"),
            "-I" + os.path.join(obj, "plat/mps2an385/include/+include_hdr"),
        ]

    def missing(self):
        return [p for p in (self.asm, self.led) if not os.path.exists(p)]


def ack_assemble(tools, src, obj):
    r = run([tools.asm, "-", "-o", obj, src])
    if r.returncode:
        raise RuntimeError("as failed on %s:\n%s" % (src, r.stdout.decode()))
    return obj


def ack_link(tools, objs, out, extra=()):
    r = run([tools.led] + list(extra) + ["-o", out] + objs)
    return r


def aout_text(path):
    """The first (text) section's emitted bytes."""
    data = open(path, "rb").read()
    magic, _s, _f, nsect, _nr, _nn, _ne, _nc = struct.unpack_from("<6H2I", data, 0)
    assert magic == 0x0202, "not an ack.out file"
    for i in range(nsect):
        _base, _size, foff, flen, _lign = struct.unpack_from(
            "<5I", data, SZ_HEAD + i * SZ_SECT)
        return data[foff:foff + flen]
    raise RuntimeError("no sections in " + path)


def gas_source(src, globals_=(), funcs=()):
    """Translate an ACK .s file into what GNU as wants.

    Only the names in globals_ are exported: a global definition makes GNU as
    leave its references to the linker, which the byte comparison does not
    want for a single module."""
    sect = {".text": ".text", ".rom": ".section .rom",
            ".data": ".data", ".bss": ".bss"}
    directive = {".data4": ".word", ".data2": ".short", ".data1": ".byte"}
    out = [".syntax unified\n.thumb\n"]
    for line in open(src):
        line = line.rstrip("\n")
        m = re.match(r"^\.sect\s+(\S+)", line)
        if m:
            out.append(sect[m.group(1)] + "\n")
            continue
        if line.startswith((".define", ".extern")):
            continue
        # ACK's `.ltorg` aligns and emits the collected literals; GNU as
        # places its own pool at the end of the section, which is the same
        # byte stream whenever a pool is empty or a single source's pool is
        # the last thing in the section (all the fixtures here).
        if line.startswith(".ltorg"):
            out.append(".balign 4, 0\n")
            continue
        line = line.split("!", 1)[0]
        # GNU as wants a "!" unless ldmia loads its base; here that is a comment
        m = re.match(r"^\s*(ldm|stm)(ia)?\s+(r\d),\s*(\{.*\})", line)
        if m and (m.group(1) == "stm" or m.group(3) not in m.group(4)):
            line = "\t%s %s!, %s" % (m.group(1), m.group(3), m.group(4))
        m = re.match(r"^([A-Za-z_.][A-Za-z0-9_.]*):", line)
        if m:
            if m.group(1) in globals_:
                out.append(".global %s\n" % m.group(1))
            if m.group(1) in funcs:
                out.append(".thumb_func\n")
        for k, v in directive.items():
            line = re.sub(r"^(\s*)" + re.escape(k), r"\1" + v, line)
        out.append(line + "\n")
    return "".join(out)


def gas_assemble(src, funcs=(), extra_ld=(), globals_=()):
    """Assemble (and optionally link) with GNU as; return the image."""
    tmp = tempfile.mkdtemp()
    try:
        if isinstance(src, str):
            src = [src]
        objs = []
        for i, s in enumerate(src):
            g = os.path.join(tmp, "gas%d.s" % i)
            open(g, "w").write(gas_source(s, funcs=funcs, globals_=globals_))
            o = os.path.join(tmp, "gas%d.o" % i)
            r = run([GAS, "-mcpu=cortex-m0", "-o", o, g])
            if r.returncode:
                raise RuntimeError("arm-none-eabi-as failed on %s:\n%s"
                                   % (s, r.stdout.decode()))
            objs.append(o)
        if extra_ld:
            elf = os.path.join(tmp, "gas.elf")
            r = run([LD] + list(extra_ld) + ["-o", elf] + objs)
            if r.returncode:
                raise RuntimeError("ld failed:\n%s" % r.stdout.decode())
            binimg = os.path.join(tmp, "gas.bin")
            run([OBJCOPY, "-O", "binary", elf, binimg])
            return open(binimg, "rb").read()
        bins = []
        for i, o in enumerate(objs):
            b = os.path.join(tmp, "gas%d.bin" % i)
            run([OBJCOPY, "-O", "binary", "-j", ".text", o, b])
            bins.append(open(b, "rb").read())
        return b"".join(bins)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def first_diff(a, b):
    for i in range(max(len(a), len(b))):
        av = a[i] if i < len(a) else None
        bv = b[i] if i < len(b) else None
        if av != bv:
            return "first difference at 0x%x: ack %r gas %r" % (i, av, bv)
    return "identical"


# ---------------------------------------------------------------- tests


def test_instructions(tools):
    if not have(GAS) or not have(OBJCOPY):
        skip("instructions", "arm-none-eabi-as/objcopy not installed")
        return
    for name in ("instructions.s", "pools.s"):
        src = os.path.join(BASEDIR, name)
        tmp = tempfile.mkdtemp()
        try:
            obj = ack_assemble(tools, src, os.path.join(tmp, "i.o"))
            linked = os.path.join(tmp, "i.out")
            r = ack_link(tools, [obj], linked)
            if r.returncode:
                fail("instructions", name + ": led failed: "
                     + r.stdout.decode())
                return
            a = aout_text(linked)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        g = gas_assemble(src)
        if a == g:
            ok("instructions", "%s: %d bytes, identical to GNU as"
               % (name, len(a)))
        else:
            fail("instructions", "%s: %d bytes vs gas %d bytes: %s"
                 % (name, len(a), len(g), first_diff(a, g)))


def link_images(tools, a_src, b_src, funcs, extra=()):
    tmp = tempfile.mkdtemp()
    try:
        ao = ack_assemble(tools, a_src, os.path.join(tmp, "a.o"))
        bo = ack_assemble(tools, b_src, os.path.join(tmp, "b.o"))
        out = os.path.join(tmp, "ab.out")
        r = ack_link(tools, [ao, bo], out, extra)
        if r.returncode:
            raise RuntimeError("led failed: " + r.stdout.decode())
        img = os.path.join(tmp, "ab.bin")
        r = run([sys.executable, os.path.join(BASEDIR, "aout2bin.py"), out, img])
        if r.returncode:
            raise RuntimeError("aout2bin failed: " + r.stdout.decode())
        return open(img, "rb").read()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_link(tools):
    a_src = os.path.join(BASEDIR, "link-a.s")
    b_src = os.path.join(BASEDIR, "link-b.s")
    funcs = ("reset", "_main", "exit_with_r0", "_f")
    image = link_images(tools, a_src, b_src, funcs)
    if have(GAS) and have(LD) and have(OBJCOPY):
        globs = ("reset", "exit_with_r0", "_f", "_g")
        g = gas_assemble([a_src, b_src], funcs, ["-Ttext=0", "-z",
                                                 "max-page-size=4"], globs)
        if image == g:
            ok("link", "%d bytes, identical to GNU as + ld" % len(image))
        else:
            fail("link", "%d bytes vs gas %d: %s"
                 % (len(image), len(g), first_diff(image, g)))
    else:
        skip("link", "GNU ARM toolchain not installed")
    if not have(QEMU):
        skip("link-qemu", "qemu-system-arm not installed")
        return
    tmp = tempfile.mkdtemp()
    try:
        img = os.path.join(tmp, "ab.bin")
        open(img, "wb").write(image)
        r = run([QEMU, "-M", "mps2-an385", "-nographic",
                 "-semihosting-config", "enable=on,target=native",
                 "-kernel", img], timeout=60)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if r.returncode == 42:
        ok("link-qemu", "exit status 42")
    else:
        fail("link-qemu", "exit status %d (want 42): %s"
             % (r.returncode, r.stdout.decode()[-300:]))


def test_pool_object_alignment(tools):
    first = os.path.join(BASEDIR, "pool-align-a.s")
    second = os.path.join(BASEDIR, "pool-align-b.s")
    image = link_images(tools, first, second, ())
    expected = bytes.fromhex(
        "00400020 15000000 c0460000 26000200 2a000000 01492020 abbefee7 0c000000"
    )
    if image == expected:
        ok("pool-object", "aligned reset vector, literal instruction and two-module image")
    else:
        fail("pool-object", first_diff(image, expected))
        return
    if have(GAS) and have(LD) and have(OBJCOPY):
        gnu = gas_assemble([first, second], extra_ld=["-Ttext=0", "-z", "max-page-size=4"],
                           globals_=("reset",))
        if image == gnu:
            ok("pool-object-gnu", "linked bytes match GNU as + ld")
        else:
            fail("pool-object-gnu", first_diff(image, gnu))
    else:
        skip("pool-object-gnu", "GNU ARM toolchain not installed")
    if not have(QEMU):
        skip("pool-object-qemu", "qemu-system-arm not installed")
        return
    with tempfile.TemporaryDirectory() as tmp:
        img = os.path.join(tmp, "pool.bin")
        with open(img, "wb") as file:
            file.write(image)
        result = run([QEMU, "-M", "mps2-an385", "-nographic",
                      "-semihosting-config", "enable=on,target=native",
                      "-kernel", img], timeout=60)
    if result.returncode == 42 and not result.stdout:
        ok("pool-object-qemu", "exit status 42")
    else:
        fail("pool-object-qemu", "exit status %d: %r" % (result.returncode, result.stdout[-300:]))


def test_bl_high_bits(tools):
    """J1 and J2 vary independently in the second BL halfword."""
    with tempfile.TemporaryDirectory() as tmp:
        a = ack_assemble(tools, os.path.join(BASEDIR, "far-a.s"), os.path.join(tmp, "a.o"))
        b = ack_assemble(tools, os.path.join(BASEDIR, "far-b.s"), os.path.join(tmp, "b.o"))
        for mib, hw2 in [(4, 0xf000), (8, 0xd800), (12, 0xd000)]:
            target = (mib << 20) + 4  # PC is 4 at the first instruction.
            expected = struct.pack("<HH", 0xf000, hw2)
            src = os.path.join(tmp, "direct.s")
            with open(src, "w") as f:
                f.write(".sect .text\n\tbl 0x%x\n" % target)
            direct = ack_assemble(tools, src, os.path.join(tmp, "direct.o"))
            out = os.path.join(tmp, "ab.out")
            r = ack_link(tools, [a, b], out, ["-b1:0x%x" % target])
            if r.returncode:
                raise RuntimeError(r.stdout.decode())
            for stage, path in [("assembler", direct), ("linker", out)]:
                actual = aout_text(path)[:4]
                if actual != expected:
                    fail("bl-high", "%s +%d MiB gave %s, expected %s" %
                         (stage, mib, actual.hex(), expected.hex()))
                    return
    ok("bl-high", "direct and relocated BL at +4, +8 and +12 MiB")


def test_bl_range(tools):
    a_src = os.path.join(BASEDIR, "far-a.s")
    b_src = os.path.join(BASEDIR, "far-b.s")
    tmp = tempfile.mkdtemp()
    try:
        ao = ack_assemble(tools, a_src, os.path.join(tmp, "a.o"))
        bo = ack_assemble(tools, b_src, os.path.join(tmp, "b.o"))
        r = ack_link(tools, [ao, bo], os.path.join(tmp, "ab.out"),
                     ["-b1:0x04000000"])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    text = r.stdout.decode()
    if r.returncode != 0 and "outside +/-16 MB" in text:
        ok("bl-range", "refused: " + text.strip().splitlines()[-1])
    else:
        fail("bl-range", "led accepted a 64 MB BL (rc=%d): %s"
             % (r.returncode, text[-200:]))


def frame(locals_size, spills_size, saved_size):
    size = locals_size + spills_size + saved_size
    return ("! locals_size = %d\n! spills_size = %d\n! saved_size = %d\n"
            "push {r7, lr}\nadd r7, sp, #0\n" % (locals_size, spills_size, saved_size)
            + ("sub sp, #%d\n" % size if size else ""))


LEAVE = "mov sp, r7\npop {r7, pc}\n"


def constant(register, value):
    return "ldr %s, =%s\nb 1f\n.ltorg\n1:\n" % (register, value)


# name, body, result
TOP_CASES = (
    # an argument, twice: it can be volatile
    ("argument", frame(0, 0, 0)
     + (constant("r6", 8) + "adds r6, r6, r7\nldr r0, [r6]\n") * 2
     + "bl .end\n.ltorg\n.end:\n" + LEAVE,
     "ldr r0, [sp]\nldr r0, [sp]\nbx lr\n"),
    # a byte needs an address in a register
    ("byte", frame(4, 0, 0)
     + constant("r6", -3) + "adds r6, r6, r7\nldrb r0, [r6]\n" + LEAVE,
     "sub sp, #4\nadd r6, sp, #0\nldrb r0, [r6, #1]\nadd sp, #4\nbx lr\n"),
    # a spill that nobody reads, and one that is still in its register
    ("spills", frame(0, 8, 0)
     + "movs r1, #5\n" + constant("r6", -4) + "adds r6, r6, r7\nstr r1, [r6]\n"
     + constant("r6", -8) + "adds r6, r6, r7\nstr r1, [r6]\n"
     + constant("r6", -4) + "adds r6, r6, r7\nldr r0, [r6]\n" + LEAVE,
     "movs r1, #5\nmovs r0, #5\nbx lr\n"),
    # a local variable keeps its store
    ("local", frame(4, 0, 0)
     + "movs r0, #5\n" + constant("r6", -4) + "adds r6, r6, r7\nstr r0, [r6]\n" + LEAVE,
     "sub sp, #4\nmovs r0, #5\nstr r0, [sp]\nadd sp, #4\nbx lr\n"),
    # helpers with another number of words on the stack: .fef8 leaves one
    ("helper", frame(0, 0, 0)
     + "push {r0, r1}\nbl .fef8\npop {r0}\n"
     + constant("r6", 16) + "adds r6, r6, r7\nldr r1, [r6]\nstr r0, [r1]\n"
     + "pop {r0, r1}\n" + LEAVE,
     "push {r7, lr}\nadd r7, sp, #0\npush {r0, r1}\nbl .fef8\npop {r0}\n"
     "ldr r1, [r7, #16]\nstr r0, [r1]\npop {r0, r1}\nmov sp, r7\npop {r7, pc}\n"),
    # a test of -1, 0 or 1
    ("tristate", frame(0, 0, 0)
     + "cmp r0, r1\nblt 1f\nbgt 2f\nmovs r2, #0\nb 3f\n1:\nmovs r2, #1\n"
     "rsbs r2, r2, #0\nb 3f\n2:\nmovs r2, #1\n3:\ncmp r2, #0\nble 1f\n"
     "bl .yes\n1:\nbl .no\n.ltorg\n.yes:\nmovs r0, #1\nbl .end\n.no:\n"
     "movs r0, #0\n.end:\n" + LEAVE,
     "cmp r0, r1\nble .no\nmovs r0, #1\nbx lr\n.no:\nmovs r0, #0\nbx lr\n"),
    # the carry of an addition of two words
    ("carry", frame(0, 0, 0)
     + "adds r0, r0, r2\nmovs r6, #0\nadcs r1, r3\nadcs r1, r6\n" + LEAVE,
     "adds r0, r0, r2\nmovs r6, #0\nadcs r1, r3\nadcs r1, r6\nbx lr\n"),
    # a test of one bit: it becomes the sign, and the mask is not needed
    ("bit", frame(0, 0, 0)
     + "movs r6, #8\nmovs r2, r0\nands r2, r6\nbeq 1f\nbl .yes\n1:\nbl .no\n"
     ".ltorg\n.yes:\nmovs r0, #1\nbl .end\n.no:\nmovs r0, #0\n.end:\n" + LEAVE,
     "lsls r2, r0, #28\nbpl .no\nmovs r0, #1\nbx lr\n.no:\nmovs r0, #0\nbx lr\n"),
    # of the low bits
    ("low-bits", frame(0, 0, 0)
     + "movs r6, #7\nmovs r2, r0\nands r2, r6\nbeq 1f\nbl .yes\n1:\nbl .no\n"
     ".ltorg\n.yes:\nmovs r0, #1\nbl .end\n.no:\nmovs r0, #0\n.end:\n" + LEAVE,
     "lsls r2, r0, #29\nbeq .no\nmovs r0, #1\nbx lr\n.no:\nmovs r0, #0\nbx lr\n"),
    # of other bits: without the copy
    ("some-bits", frame(0, 0, 0)
     + "movs r6, #5\nmovs r2, r0\nands r2, r6\nbeq 1f\nbl .yes\n1:\nbl .no\n"
     ".ltorg\n.yes:\nmovs r0, #1\nbl .end\n.no:\nmovs r0, #0\n.end:\n" + LEAVE,
     "movs r6, #5\ntst r0, r6\nbeq .no\nmovs r0, #1\nbx lr\n.no:\nmovs r0, #0\nbx lr\n"),
    # the result is needed: nothing changes
    ("bit-value", frame(0, 0, 0)
     + "movs r6, #8\nands r0, r6\nbeq 1f\nbl .yes\n1:\nbl .end\n"
     ".ltorg\n.yes:\nadds r0, r0, #1\n.end:\n" + LEAVE,
     "movs r6, #8\nands r0, r6\nbeq .end\nadds r0, r0, #1\n.end:\nbx lr\n"),
    # two arguments that are computed in the same register: one push
    ("delayed-push", frame(0, 0, 0)
     + "movs r0, #1\npush {r0}\nmovs r0, #2\npush {r0}\nbl _g\nadd sp, #8\n" + LEAVE,
     "push {lr}\nmovs r6, #1\nmovs r0, #2\npush {r0, r6}\nbl _g\nadd sp, #8\npop {pc}\n"),
    # the first of them is needed later: it stays where it is
    ("needed-push", frame(0, 0, 0)
     + "movs r0, #1\npush {r0}\nmovs r1, #2\npush {r1}\nbl .f\nadd sp, #8\n" + LEAVE,
     "push {r7, lr}\nadd r7, sp, #0\nmovs r0, #1\npush {r0}\nmovs r1, #2\npush {r1}\nbl .f\nmov sp, r7\npop {r7, pc}\n"),
    # SP is still higher when the second one is loaded
    ("push-from-stack", frame(0, 0, 0)
     + "movs r0, #1\npush {r0}\nldr r0, [sp, #12]\npush {r0}\nbl _g\nadd sp, #8\n" + LEAVE,
     "push {lr}\nmovs r6, #1\nldr r0, [sp, #4]\npush {r0, r6}\nbl _g\nadd sp, #8\npop {pc}\n"),
    # this load reads the word that was pushed
    ("push-and-load", frame(0, 0, 0)
     + "movs r0, #1\npush {r0}\nldr r1, [sp, #0]\nadds r1, r1, #1\npush {r1}\nbl _g\nadd sp, #8\n" + LEAVE,
     "push {lr}\nmovs r0, #1\npush {r0}\nldr r1, [sp]\nadds r1, r1, #1\npush {r1}\nbl _g\nadd sp, #8\npop {pc}\n"),
    # two words of an object with a name: one instruction
    ("ldmia", frame(0, 0, 0)
     + "ldr r6, =_d\nldr r0, [r6, #0]\nldr r1, [r6, #4]\n" + LEAVE,
     "ldr r6, .top_1\nldmia r6, {r0, r1}\nbx lr\n.align 4\n.top_1: .data4 _d\n"),
    # an address that is a number can be a device: two loads
    ("two-loads", frame(0, 0, 0)
     + "ldr r6, =1073741824\nldr r0, [r6, #0]\nldr r1, [r6, #4]\n" + LEAVE,
     "movs r6, #1\nlsls r6, r6, #30\nldr r0, [r6]\nldr r1, [r6, #4]\nbx lr\n"),
    # the same for stores
    ("stmia", frame(0, 0, 0)
     + "ldr r6, =_d\nstr r0, [r6, #0]\nstr r1, [r6, #4]\n" + LEAVE,
     "ldr r6, .top_1\nstmia r6, {r0, r1}\nbx lr\n.align 4\n.top_1: .data4 _d\n"),
    # an address that is not a multiple of 4
    ("odd-address", frame(8, 0, 0)
     + "movs r6, #6\nmvns r6, r6\nadds r0, r7, r6\npush {r0}\nbl _g\nadd sp, #4\n" + LEAVE,
     "push {lr}\nsub sp, #8\nadd r0, sp, #0\nadds r0, r0, #1\npush {r0}\nbl _g\nadd sp, #12\npop {pc}\n"),
    # the saved registers in the other order
    ("save-order", frame(0, 0, 8)
     + "str r5, [sp, #0]\nstr r4, [sp, #4]\nmovs r4, #1\nmovs r5, #2\nbl _g\nadds r0, r4, r5\nldr r5, [sp, #0]\nldr r4, [sp, #4]\n" + LEAVE,
     "push {r4, r5, lr}\nbl _g\nmovs r0, #3\npop {r4, r5, pc}\n"),
    # a comparison with -1, with a value that is needed later and one that is not
    ("minus-one", frame(0, 0, 0)
     + "ldr r2, =-1\ncmp r0, r2\nbne 1f\nbl _g\n1:\n" + LEAVE,
     "push {lr}\nadds r2, r0, #1\nbne .top_1\nbl _g\n.top_1:\npop {pc}\n"),
    # x + -8
    ("minus-eight", frame(0, 0, 0)
     + "ldr r6, =-8\nadds r1, r0, r6\npush {r0, r1}\nbl _g\nadd sp, #8\n" + LEAVE,
     "push {lr}\nmov r1, r0\nsubs r1, #8\npush {r0, r1}\nbl _g\nadd sp, #8\npop {pc}\n"),
    # cmn if both registers are needed
    ("cmn", frame(0, 0, 0)
     + "ldr r2, =-100\ncmp r0, r2\nblt 1f\npush {r0}\nbl _g\nadd sp, #4\n1:\n" + LEAVE,
     "push {lr}\nmovs r2, #100\ncmn r0, r2\nblt .top_1\npush {r0}\nbl _g\nadd sp, #4\n.top_1:\npop {pc}\n"),
    # the spill that is used most is in r7, which has no frame to point to
    ("spill-in-r7", frame(0, 8, 0)
     + "str r0, [r7, #-4]\nstr r1, [r7, #-8]\nbl _g\nldr r1, [r7, #-4]\n"
       "cmp r1, #0\nbeq 1f\nldr r0, [r7, #-4]\nbl .dvi4\nstr r0, [r7, #-8]\n"
       "1:\nldr r0, [r7, #-4]\nldr r1, [r7, #-8]\n" + LEAVE,
     "push {r7, lr}\nsub sp, #4\nmov r7, r0\nstr r1, [sp]\nbl _g\nmov r1, r7\ncmp r7, #0\nbeq .top_1\nmov r0, r7\nbl .dvi4\nstr r0, [sp]\n.top_1:\nmov r0, r7\nldr r1, [sp]\nadd sp, #4\npop {r7, pc}\n"),
    # not if something has the address of a spill
    ("spill-address", frame(0, 4, 0)
     + "str r0, [r7, #-4]\nadd r2, sp, #0\npush {r2}\nbl _g\nadd sp, #4\n"
       "ldr r1, [r7, #-4]\npush {r1}\nbl _g\nadd sp, #4\nldr r0, [r7, #-4]\n" + LEAVE,
     "push {lr}\nsub sp, #4\nstr r0, [sp]\nadd r2, sp, #0\npush {r2}\nbl _g\nldr r1, [sp, #4]\nstr r1, [sp]\nbl _g\nldr r0, [sp, #4]\nadd sp, #8\npop {pc}\n"),
    # words that nothing uses: of the variables too, if none has its address taken
    ("unused-words", frame(12, 8, 0)
     + "ldr r0, [r7, #8]\nstr r0, [r7, #-8]\nbl _g\nldr r0, [r7, #-8]\n" + LEAVE,
     "push {lr}\nsub sp, #4\nldr r0, [sp, #8]\nstr r0, [sp]\nbl _g\nldr r0, [sp]\nadd sp, #4\npop {pc}\n"),
    ("unused-spills", frame(12, 8, 0)
     + "add r0, sp, #8\npush {r0}\nbl _g\nadd sp, #4\nldr r0, [r7, #8]\n" + LEAVE,
     "push {lr}\nsub sp, #12\nadd r0, sp, #0\npush {r0}\nbl _g\nldr r0, [sp, #20]\nadd sp, #16\npop {pc}\n"),
    # a sum and a constant that are known at a label
    ("known-at-label", frame(0, 0, 0)
     + "adds r0, r1, r3\nbmi 1f\nadds r0, r1, r3\ncmp r0, #20\nbge 1f\npush {r0}\nbl _g\nadd sp, #4\n1:\n" + LEAVE,
     "push {lr}\nadds r0, r1, r3\nbmi .top_1\ncmp r0, #20\nbge .top_1\npush {r0}\nbl _g\nadd sp, #4\n.top_1:\npop {pc}\n"),
    ("sum-at-label", frame(0, 0, 0)
     + "adds r0, r1, r3\nbpl 1f\nmovs r0, #1\nb 2f\n1:\nadds r0, r1, r3\nadds r0, r0, r2\n2:\n" + LEAVE,
     "adds r0, r1, r3\nbpl .top_1\nmovs r0, #1\nbx lr\n.top_1:\nadds r0, r0, r2\nbx lr\n"),
    ("equal-at-label", frame(0, 0, 0)
     + "cmp r1, #7\nbeq 1f\npush {r1}\nbl _g\nadd sp, #4\nb 2f\n1:\nmovs r1, #7\nmov r0, r1\n2:\n" + LEAVE,
     "push {lr}\ncmp r1, #7\nbeq .top_1\npush {r1}\nbl _g\nadd sp, #4\npop {pc}\n.top_1:\nmovs r0, #7\npop {pc}\n"),
    # not at the start of a loop
    ("loop", frame(0, 0, 0)
     + "movs r1, #7\n1:\nmovs r0, #7\nadds r1, r1, r0\ncmp r1, r2\nblt 1b\nmov r0, r1\n" + LEAVE,
     "movs r1, #7\n.top_1:\nadds r1, r1, #7\ncmp r1, r2\nblt .top_1\nmov r0, r1\nbx lr\n"),
    # longjmp(): a label in a function has no Thumb bit
    ("jump", frame(0, 0, 0) + "ldr r1, [r0, #8]\nldr r2, [r0, #4]\nmov sp, r2\nmov pc, r1\n",
     "push {r7, lr}\nadd r7, sp, #0\nldr r1, [r0, #8]\nldr r2, [r0, #4]\nmov sp, r2\nmov pc, r1\n"),
    # a private function takes its arguments in the registers that it loads
    ("private", frame(0, 0, 0)
     + "push {r1}\npush {r0}\nbl _h\nadd sp, #8\n" + LEAVE + ".sect .text\n.thumb_func\n_h:\n" + frame(0, 0, 0) + "ldr r0, [r7, #12]\nldr r1, [r7, #8]\nsubs r0, r1, r0\n"
     + LEAVE,
     "push {lr}\nmov r3, r1\nmov r1, r0\nmov r0, r3\nbl .r_h\npop {pc}\n.sect .text\n.thumb_func\n.r_h:\nsubs r0, r1, r0\nbx lr\n"),
    # one that others can call has both entries; a call with too few words
    ("exported", frame(0, 0, 0)
     + "push {r1}\npush {r0}\nbl _h\nadd sp, #8\npush {r0}\nbl _h\nadd sp, #4\n" + LEAVE + ".sect .text\n.extern _h\n.thumb_func\n_h:\n" + frame(0, 0, 0) + "ldr r0, [r7, #12]\nldr r1, [r7, #8]\nsubs r0, r1, r0\n"
     + LEAVE,
     "push {lr}\nmov r3, r1\nmov r1, r0\nmov r0, r3\nbl .r_h\npush {r0}\nbl _h\nadd sp, #4\npop {pc}\n.sect .text\n.extern _h\n.thumb_func\n_h:\nldr r1, [sp]\nldr r0, [sp, #4]\n.r_h:\nsubs r0, r1, r0\nbx lr\n"),
    # an argument that stays on the stack during another call
    ("nested", frame(0, 0, 0)
     + "push {r1}\npush {r0}\nbl _g\nadd sp, #4\npush {r0}\nbl _h\nadd sp, #8\n" + LEAVE + ".sect .text\n.thumb_func\n_h:\n" + frame(0, 0, 0) + "ldr r0, [r7, #12]\nldr r1, [r7, #8]\nsubs r0, r1, r0\n"
     + LEAVE,
     "push {lr}\npush {r0, r1}\nbl _g\nadd sp, #4\nmov r1, r0\npop {r0}\nbl .r_h\npop {pc}\n.sect .text\n.thumb_func\n.r_h:\nsubs r0, r1, r0\nbx lr\n"),
    # a byte, and an argument whose address is needed
    ("byte-argument", frame(0, 0, 0)
     + "push {r0}\nbl _h\nadd sp, #4\n" + LEAVE + ".sect .text\n.thumb_func\n_h:\n" + frame(0, 0, 0) + "movs r6, #8\nadds r6, r6, r7\nldrb r0, [r6]\n"
     + LEAVE,
     "push {lr}\nbl .r_h\npop {pc}\n.sect .text\n.thumb_func\n.r_h:\nuxtb r0, r0\nbx lr\n"),
    ("address-of-argument", frame(0, 0, 0)
     + "push {r0}\nbl _h\nadd sp, #4\n" + LEAVE + ".sect .text\n.thumb_func\n_h:\n" + frame(0, 0, 0) + "adds r1, r7, #4\nadds r1, #4\npush {r1}\nbl _g\nadd sp, #4\n"
     + LEAVE,
     "push {lr}\npush {r0}\nbl _h\nadd sp, #4\npop {pc}\n.sect .text\n.thumb_func\n_h:\npush {lr}\nadd r1, sp, #4\npush {r1}\nbl _g\nadd sp, #4\npop {pc}\n"),
    # a function with an instruction that is not known, and one of a person
    ("unknown", frame(0, 0, 0) + "dmb sy\nmov r0, r0\n" + LEAVE, None),
    ("by-hand", "movs r3, #1\nmov r0, r0\nbl .end\n.end:\nbx lr\n", None),
)


def deep_argument_cases():
    # One register argument moves the locals four bytes farther from SP.
    call = "push {r0}\nbl _h\nadd sp, #4\n"
    callee = ".sect .text\n.thumb_func\n_h:\n"
    caller = frame(0, 0, 0) + call + LEAVE + callee
    stack_call = "push {lr}\n" + call + "pop {pc}\n" + callee
    prologue = "push {r7, lr}\nadd r7, sp, #0\n"
    deep = "sub sp, #508\n" * 2
    epilogue = "adds r0, r1, r0\n" + LEAVE
    for kind, access in [("load", "ldr r0, [sp, #1020]\n"), ("address", "add r0, sp, #1020\n")]:
        body = deep + "sub sp, #4\nldr r1, [r7, #8]\n" + access + epilogue
        yield ("deep-local-" + kind, caller + frame(8, 0, 0) + body,
               stack_call + prologue + "sub sp, #8\n" + body)

    # An FP-based argument would itself need an unencodable SP offset.
    body = deep + "sub sp, #8\nbl _g\nldr r0, [r7, #8]\n" + LEAVE
    yield "deep-argument", caller + frame(0, 0, 0) + body, stack_call + prologue + body

    # 1016 + 4 is still encodable, so retain the register entry.
    body = frame(8, 0, 0) + deep + "ldr r1, [r7, #8]\nadd r0, sp, #1016\n" + epilogue
    expected = ("push {lr}\nmov r1, r0\nbl .r_h\npop {pc}\n.sect .text\n.thumb_func\n.r_h:\n"
                "push {r7, lr}\nadd r7, sp, #0\nsub sp, #12\n" + deep + "add r0, sp, #1020\n" + epilogue)
    yield "last-encodable-local", caller + body, expected


def test_top(tools):
    if not os.path.exists(tools.top):
        skip("top", "mach/thumb/+top not built")
        return
    for name, body, want in (*TOP_CASES, *deep_argument_cases()):
        head = ".sect .text\n.thumb_func\n_f:\n"
        r = subprocess.run([tools.top], input=(head + body).encode(),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        got = r.stdout.decode()
        if r.returncode or got != head + (body if want is None else want):
            fail("top/" + name, "status %d, got\n%s%s"
                 % (r.returncode, got, r.stderr.decode()))
        else:
            ok("top/" + name)


def test_saves(tools):
    """r4 and r5 are saved once, also when they are used as a pair too."""
    if not os.path.exists(tools.mcg) or not os.path.exists(tools.cem):
        skip("saves", "mach/thumb/+mcg or em_cemcom.ansi not built")
        return
    tmp = tempfile.mkdtemp()
    try:
        c, em, gen = (os.path.join(tmp, "t." + e) for e in ("c", "m", "s"))
        open(c, "w").write(
            "int g(int); double h(double);\n"
            "int f(int a, double d) {\n"
            "  int i, s = 0; double e = d * 2;\n"
            "  for (i = 0; i < a; i++) s += g(i) + a;\n"
            "  for (i = 0; i < a; i++) e = h(e) + d;\n"
            "  return s + (int)h(e); }\n")
        r = run([tools.cem, c, em])
        if not r.returncode:
            r = run([tools.mcg, "-o", gen, em])
        if r.returncode:
            fail("saves", "does not compile: " + r.stdout.decode())
            return
        text = open(gen).read()
        size = int(re.search(r"saved_size = (\d+)", text).group(1))
        stores = re.findall(r"^\s*str (r[45]), \[sp", text, re.M)
        if size == 4 * len(set(stores)) == 4 * len(stores):
            ok("saves", "%d bytes" % size)
        else:
            fail("saves", "%d bytes for %s" % (size, " ".join(stores)))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_m3(tools):
    if not os.path.exists(tools.mcg) or not os.path.exists(tools.cem):
        skip("m3", "mach/thumb/+mcg or em_cemcom.ansi not built")
        return
    tmp = tempfile.mkdtemp()
    try:
        c = os.path.join(tmp, "t.c")
        open(c, "w").write("int main(void){ return 6*7; }\n")
        em = os.path.join(tmp, "t.m")
        r = run([tools.cem, c, em])
        if r.returncode:
            fail("m3", "cem failed: " + r.stdout.decode())
            return
        gen = os.path.join(tmp, "t.s")
        r = run([tools.mcg, "-o", gen, em])
        if r.returncode:
            fail("m3", "mcg failed: " + r.stdout.decode())
            return
        start = os.path.join(BASEDIR, "qemu-start.s")
        go = ack_assemble(tools, gen, os.path.join(tmp, "t.o"))
        so = ack_assemble(tools, start, os.path.join(tmp, "start.o"))
        # The code generator declares the libem helpers it may call, so the
        # link needs the library even when this program calls none of them.
        libem = []
        libemdir = os.path.join(os.path.dirname(os.path.dirname(BASEDIR)),
                                "mach/thumb/libem")
        for f in sorted(os.listdir(libemdir)):
            if f.endswith(".s"):
                libem.append(ack_assemble(tools, os.path.join(libemdir, f),
                                          os.path.join(tmp, f + ".o")))
        out = os.path.join(tmp, "prog.out")
        r = ack_link(tools, [so, go] + libem, out)
        if r.returncode:
            fail("m3", "led failed: " + r.stdout.decode())
            return
        img = os.path.join(tmp, "prog.bin")
        run([sys.executable, os.path.join(BASEDIR, "aout2bin.py"), out, img])
        image = open(img, "rb").read()
        text = aout_text(go)
        g = gas_assemble(gen) if have(GAS) and have(OBJCOPY) else None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if g is not None:
        if text == g:
            ok("m3-asm", "%d bytes of cg output, identical to GNU as" % len(text))
        else:
            fail("m3-asm", "cg output differs from GNU as: " + first_diff(text, g))
    if not have(QEMU):
        skip("m3", "qemu-system-arm not installed")
        return
    tmp = tempfile.mkdtemp()
    try:
        img = os.path.join(tmp, "prog.bin")
        open(img, "wb").write(image)
        r = run([QEMU, "-M", "mps2-an385", "-nographic",
                 "-semihosting-config", "enable=on,target=native",
                 "-kernel", img], timeout=60)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if r.returncode == 42:
        ok("m3", "cg -> as -> led -> qemu, exit status 42")
    else:
        fail("m3", "exit status %d (want 42): %s"
             % (r.returncode, r.stdout.decode()[-300:]))


def test_large(tools):
    """M2: a .text past 64 KiB keeps 32-bit addresses.

    Module B's .text is padded past 65536 bytes; module A calls into it with a
    BL and module B's last word holds the address of _big (odd: Thumb bit), so
    both the assembler and the linker have to handle an address above 64 KiB.
    """
    a_src = os.path.join(BASEDIR, "large-a.s")
    b_src = os.path.join(BASEDIR, "large-b.s")
    image = link_images(tools, a_src, b_src, ())
    if len(image) <= 65536:
        fail("large", "image is only %d bytes" % len(image))
        return
    addr = struct.unpack_from("<I", image, len(image) - 4)[0]
    if addr & 1 and (addr & ~1) == len(image) - 8:
        ok("large", "%d-byte image, _big at 0x%x past the 64 KiB boundary"
           % (len(image), addr & ~1))
    else:
        fail("large", "address word 0x%x: want 0x%x (len %d)"
             % (addr, (len(image) - 8) | 1, len(image)))
    if have(QEMU):
        tmp = tempfile.mkdtemp()
        try:
            img = os.path.join(tmp, "lg.bin")
            open(img, "wb").write(image)
            r = run([QEMU, "-M", "mps2-an385", "-nographic",
                     "-semihosting-config", "enable=on,target=native",
                     "-kernel", img], timeout=60)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        if r.returncode == 42:
            ok("large-qemu", "BL into a .text past 64 KiB, exit status 42")
        else:
            fail("large-qemu", "exit status %d (want 42): %s"
                 % (r.returncode, r.stdout.decode()[-300:]))
    else:
        skip("large-qemu", "qemu-system-arm not installed")


def test_thumbfunc(tools):
    """M1: `.thumb_func` symbols carry the Thumb state bit in their value.

    Both the vector table word and the function pointer are addresses taken
    as data across modules; if the bit were missing, qemu would lock up
    instead of exiting with 42.
    """
    a_src = os.path.join(BASEDIR, "thumbfunc-a.s")
    b_src = os.path.join(BASEDIR, "thumbfunc-b.s")
    image = link_images(tools, a_src, b_src, ())
    reset = struct.unpack_from("<I", image, 4)[0] & ~1
    # In this fixture, reset+0 and reset+4 branch back to 0x08 (_main)
    # and 0x10 (exit_with_r0). Check both Thumb encodings even on runners
    # without GNU ARM tools or QEMU. Both displacements are multiples
    # of four, so an ARM encoder can corrupt them without reporting an error.
    want_branches = bytes.fromhex("ff f7 ec ff ff f7 ee ff")
    branches = image[reset:reset + len(want_branches)]
    if branches == want_branches:
        ok("thumbfunc-bl", "both backward BL instructions retain their Thumb encoding")
    else:
        fail("thumbfunc-bl", "got %s, expected %s" % (
             branches.hex(), want_branches.hex()))
    if have(GAS) and have(LD) and have(OBJCOPY):
        globs = ("_f", "_reset", "_main", "exit_with_r0")
        g = gas_assemble([a_src, b_src], (), ["-Ttext=0", "-z",
                                              "max-page-size=4"], globs)
        if image == g:
            ok("thumbfunc", "%d bytes, identical to GNU as + ld" % len(image))
        else:
            fail("thumbfunc", "%d bytes vs gas %d: %s"
                 % (len(image), len(g), first_diff(image, g)))
    else:
        skip("thumbfunc", "GNU ARM toolchain not installed")
    if not have(QEMU):
        skip("thumbfunc-qemu", "qemu-system-arm not installed")
        return
    tmp = tempfile.mkdtemp()
    try:
        img = os.path.join(tmp, "tf.bin")
        open(img, "wb").write(image)
        r = run([QEMU, "-M", "mps2-an385", "-nographic",
                 "-semihosting-config", "enable=on,target=native",
                 "-kernel", img], timeout=60)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if r.returncode == 42:
        ok("thumbfunc-qemu", "indirect call through a function pointer, "
           "exit status 42")
    else:
        fail("thumbfunc-qemu", "exit status %d (want 42): %s"
             % (r.returncode, r.stdout.decode()[-300:]))




def test_plat_printf(tools):
    """M5: the C library's printf, linked for ARMv6-M and run on qemu.

    This is the gate the whole register-pressure line of work exists for: the
    library's own printf core (doprnt.c) has more live values than the six
    allocatable Thumb registers, so it needs the allocator to spill and
    reload.  Skipped (77) unless libc.a has been built for the platform, which
    only the platform build does:
        gmake ... plat/mps2an385/+all
    """
    ackdir = tools.ackdir
    plat = os.path.join(ackdir, "plat/mps2an385")
    libdir = os.path.join(tools.obj, "staging/share/ack/mps2an385")
    libc = os.path.join(libdir, "libc.a")
    if not os.path.exists(libc):
        skip("printf", "libc.a for mps2an385 not built "
             "(gmake ... plat/mps2an385/+all)")
        return

    source = """#include <stdio.h>
int main(void)
{
	int i;
	long l = -1234567L;
	unsigned long u = 4000000000UL;

	printf("hello from printf\\n");
	printf("int %d hex %x octal %o\\n", 42, 0xbeef, 8);
	printf("string [%s] char %c [%5d] [%-5d] [%05d]\\n",
		"thumb", 'A', 42, 42, 42);
	printf("long %ld unsigned %lu\\n", l, u);
	for (i = 0; i < 2; i++)
		printf("loop %d\\n", i);
	printf("%s %d%%\\ndone\\n", "percent", 100);
	return 0;
}
"""
    expected = (
        "hello from printf\n"
        "int 42 hex beef octal 10\n"
        "string [thumb] char A [   42] [42   ] [00042]\n"
        "long -1234567 unsigned 4000000000\n"
        "loop 0\n"
        "loop 1\n"
        "percent 100%\n"
        "done\n")

    tmp = tempfile.mkdtemp()
    objs = []
    for src in [os.path.join(plat, "boot.s"),
                os.path.join(plat, "libsys/semihost.s")] + [
                    os.path.join(ackdir, "mach/thumb/libem", f) for f in
                    sorted(os.listdir(os.path.join(ackdir, "mach/thumb/libem")))
                    if f.endswith(".s")]:
        obj = os.path.join(tmp, os.path.basename(src) + ".o")
        ack_assemble(tools, src, obj)
        objs.append(obj)

    c = os.path.join(tmp, "printf.c")
    open(c, "w").write(source)
    i = os.path.join(tmp, "printf.i")
    em = os.path.join(tmp, "printf.m")
    with open(c, "rb") as f:
        r = run([tools.cpp, "-D__ACK", "-D__thumb", "-D__mps2an385",
                 "-D_EM_WSIZE=4", "-D_EM_PSIZE=4", "-D_EM_SSIZE=2",
                 "-D_EM_LSIZE=4", "-D_EM_FSIZE=4", "-D_EM_DSIZE=8"]
                + tools.mps2_include_flags, stdin=f)
    if r.returncode:
        fail("printf", "cpp failed: " + r.stdout.decode()[:200])
        return
    open(i, "wb").write(r.stdout)
    r = run([tools.cem, "-Vw4.4i4.4p4.4f4.4s2.2l4.4d8.8x8.8", i, em])
    if r.returncode:
        fail("printf", "cem failed: " + r.stdout.decode()[:200])
        return
    gen = os.path.join(tmp, "printf.s")
    r = run([tools.mcg, "-o", gen, em])
    if r.returncode:
        fail("printf", "mcg failed: " + r.stdout.decode()[-200:])
        return
    objs.append(ack_assemble(tools, gen, os.path.join(tmp, "printf.o")))

    # the console and the exit call come from libsys, which is compiled the
    # same way the platform build does it
    write_c = os.path.join(plat, "libsys/write.c")
    wi = os.path.join(tmp, "write.i")
    wm = os.path.join(tmp, "write.m")
    with open(write_c, "rb") as f:
        r = run([tools.cpp, "-D__ACK", "-D__thumb", "-D__mps2an385",
                 "-D_EM_WSIZE=4", "-D_EM_PSIZE=4", "-D_EM_SSIZE=2",
                 "-D_EM_LSIZE=4", "-D_EM_FSIZE=4", "-D_EM_DSIZE=8"]
                + tools.mps2_include_flags, stdin=f)
    if r.returncode:
        fail("printf", "cpp failed on write.c")
        return
    open(wi, "wb").write(r.stdout)
    r = run([tools.cem, "-Vw4.4i4.4p4.4f4.4s2.2l4.4d8.8x8.8", wi, wm])
    if r.returncode:
        fail("printf", "cem failed on write.c")
        return
    ws = os.path.join(tmp, "write.s")
    r = run([tools.mcg, "-o", ws, wm])
    if r.returncode:
        fail("printf", "mcg failed on write.c")
        return
    objs.append(ack_assemble(tools, ws, os.path.join(tmp, "write.o")))

    out = os.path.join(tmp, "printf.out")
    r = ack_link(tools, objs + [
        os.path.join(libdir, "libem.a"),
        os.path.join(libdir, "libc.a"),
        os.path.join(libdir, "libend.a")], out)
    if r.returncode:
        fail("printf", "led failed: " + r.stdout.decode()[-200:])
        return
    img = os.path.join(tmp, "printf.bin")
    r = run([sys.executable, os.path.join(BASEDIR, "aout2bin.py"), out, img])
    if r.returncode:
        fail("printf", "aout2bin failed")
        return
    if not have(QEMU):
        skip("printf", "qemu-system-arm not installed")
        return
    r = run([QEMU, "-M", "mps2-an385", "-nographic",
             "-semihosting-config", "enable=on,target=native",
             "-kernel", img], timeout=60)
    got = r.stdout.decode(errors="replace")
    if r.returncode != 0:
        fail("printf", "qemu exit status %d" % r.returncode)
    elif got != expected:
        fail("printf", "output was %r" % got[:200])
    else:
        ok("printf", "%d characters of printf output on qemu" % len(got))


def test_plat(tools):
    """M4: C programs through the mps2an385 platform, run on qemu.

    boot.s (vector table), libsys (semihosting write/exit) and libem (divide,
    block move) are assembled with ACK's own Thumb tools; each C program goes
    through cem -> mcg -> as -> led -> aout2bin and qemu, and its exit status
    must be the value main returned.
    """
    ackdir = tools.ackdir
    plat = os.path.join(ackdir, "plat/mps2an385")
    libem = os.path.join(ackdir, "mach/thumb/libem")
    cem = tools.cem
    if not os.path.exists(cem):
        skip("plat", "em_cemcom.ansi not built")
        return
    sources = {
        "c42": ("int main(void) { return 42; }", 42),
        "c48": ("int f(int a, int b) { return a * b; }\n"
                "int main(void) { return f(6, 8); }", 48),
        "fib": ("int fib(int n) { if (n < 2) return n; "
                "return fib(n - 1) + fib(n - 2); }\n"
                "int main(void) { return fib(10); }", 55),
        "arrays": ("int a[5];\n"
                   "int main(void) { int i, s = 0;\n"
                   "  for (i = 0; i < 5; i++) a[i] = i * 3;\n"
                   "  for (i = 4; i >= 0; i--) s = s + a[i] - i;\n"
                   "  return s; }", 20),
        "structs": ("struct s { int a; char b; short c; };\n"
                    "struct s st;\n"
                    "int main(void) { struct s t; t.a = 3; t.b = 2; "
                    "t.c = 5; st = t;\n"
                    "  return st.a + st.b + st.c; }", 10),
        "switch": ("int f(int n) { switch (n) { case 0: return 10; "
                   "case 1: return 20; case 2: return 30; case 3: return 7; "
                   "default: return 1; } }\n"
                   "int main(void) { return f(3); }", 7),
        "initialised": ("int a[4] = { 1, 2, 3, 4 };\n"
                        "struct s { int x; int y; };\n"
                        "struct s tab[3] = { {1,2}, {3,4}, {5,6} };\n"
                        "int main(void) { int i, t = 0;\n"
                        "  for (i = 0; i < 4; i++) t = t + a[i];\n"
                        "  for (i = 0; i < 3; i++) t = t + tab[i].x * tab[i].y;\n"
                        "  return t % 100; }", 54),
    }
    tmp = tempfile.mkdtemp()
    try:
        objs = []
        for src in [os.path.join(plat, "boot.s"),
                    os.path.join(plat, "libsys/semihost.s")] + [
                        os.path.join(libem, f) for f in
                        sorted(os.listdir(libem)) if f.endswith(".s")]:
            obj = os.path.join(tmp, os.path.basename(src) + ".o")
            ack_assemble(tools, src, obj)
            objs.append(obj)

        # The console is C (plat/mps2an385/libsys/write.c) on top of the
        # semihosting trampoline, so it goes through the preprocessor and
        # needs the library headers.
        c = os.path.join(plat, "libsys/write.c")
        i = os.path.join(tmp, "write.i")
        em = os.path.join(tmp, "write.m")
        with open(c, "rb") as f:
            r = run([tools.cpp, "-D__ACK", "-D__thumb", "-D__mps2an385",
                     "-D_EM_WSIZE=4", "-D_EM_PSIZE=4", "-D_EM_SSIZE=2",
                     "-D_EM_LSIZE=4", "-D_EM_FSIZE=4", "-D_EM_DSIZE=8"]
                    + tools.mps2_include_flags, stdin=f)
        if r.returncode:
            fail("plat", "cpp failed on write.c: " + r.stdout.decode())
            return
        with open(i, "wb") as f:
            f.write(r.stdout)
        r = run([cem, "-Vw4.4i4.4p4.4f4.4s2.2l4.4d8.8x8.8", i, em])
        if r.returncode:
            fail("plat", "cem failed on write.c: " + r.stdout.decode())
            return
        gen = os.path.join(tmp, "write.s")
        r = run([tools.mcg, "-o", gen, em])
        if r.returncode:
            fail("plat", "mcg failed on write.c: " + r.stdout.decode()[-200:])
            return
        objs.append(ack_assemble(tools, gen, os.path.join(tmp, "write.o")))
        for name, (text, want) in sorted(sources.items()):
            c = os.path.join(tmp, name + ".c")
            open(c, "w").write(text + "\n")
            em = os.path.join(tmp, name + ".m")
            r = run([cem, c, em])
            if r.returncode:
                fail("plat " + name, "cem failed: " + r.stdout.decode())
                continue
            gen = os.path.join(tmp, name + ".s")
            r = run([tools.mcg, "-o", gen, em])
            if r.returncode:
                fail("plat " + name, "mcg failed: " + r.stdout.decode()[-200:])
                continue
            obj = ack_assemble(tools, gen, os.path.join(tmp, name + ".o"))
            out = os.path.join(tmp, name + ".out")
            r = ack_link(tools, objs + [obj], out)
            if r.returncode:
                fail("plat " + name, "led failed: " + r.stdout.decode()[-200:])
                continue
            img = os.path.join(tmp, name + ".bin")
            r = run([sys.executable, os.path.join(BASEDIR, "aout2bin.py"),
                     out, img])
            if r.returncode:
                fail("plat " + name, "aout2bin failed")
                continue
            if not have(QEMU):
                skip("plat " + name, "qemu-system-arm not installed")
                continue
            r = run([QEMU, "-M", "mps2-an385", "-nographic",
                     "-semihosting-config", "enable=on,target=native",
                     "-kernel", img], timeout=60)
            if r.returncode == want:
                ok("plat " + name, "qemu exit status %d" % want)
            else:
                fail("plat " + name, "exit status %d (want %d)"
                     % (r.returncode, want))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv):
    ackdir = argv[1] if len(argv) > 1 else os.path.dirname(
        os.path.dirname(BASEDIR))
    ackdir = os.path.abspath(ackdir)
    tools = Tools(ackdir)
    missing = tools.missing()
    if missing:
        print("missing tools (build them first): " + ", ".join(missing))
        return 77
    for t in (test_instructions, test_link, test_bl_range, test_bl_high_bits,
              test_pool_object_alignment, test_thumbfunc,
              test_large, test_top, test_saves, test_plat, test_plat_printf,
              test_m3):
        try:
            t(tools)
        except RuntimeError as e:
            fail(t.__name__[5:], str(e).replace("\n", " ")[:300])
    print()
    if failures:
        print("%d test(s) failed: %s" % (len(failures), ", ".join(failures)))
        return 1
    print("all checks passed%s" % (
        (", %d skipped" % len(skipped)) if skipped else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
