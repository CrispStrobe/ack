#!/usr/bin/env python3
"""Regression tests for plat/rp2040 (RP2040 / Raspberry Pi Pico).

    run-tests.py [ackdir]

ackdir is the work tree holding `.obj/nat` (default: two directories above
this script).  Everything is built from that tree; nothing is installed.

For each test program the pipeline is the real one:

    em_cemcom.ansi -> mcg -> as -> led (boot.o, program, libsys, libem,
    libend) -> aout2uf2 (boot2 in front, `-r` ROM data) -> rp2040-run.mjs

and the checks are:

  boot2       the first 256 bytes of the image carry a valid bootrom CRC32
              (plat/rp2040/tools/boot2crc.py --verify)
  vectors     word 0 is an SRAM stack pointer and word 1 is the reset vector
              with the Thumb bit, at flash+0x100
  uf2         the UF2 decodes back to the same bytes (microsoft/uf2's
              uf2conv.py when it is on disk, else this script's own reader)
  <program>   the program's UART output and its exit status, on both engines
              when labwired is installed (the runner compares them)

Exit status: 0 all pass, 1 a test failed, 77 nothing could be tested (no
built platform, or neither RP2040 engine is available).
"""
import importlib.util
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile

BASEDIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(BASEDIR))
SS = "\x04"          # the platform's EOT stop byte

failures = []
skipped = []


def run(cmd, cwd=None, env=None):
    try:
        return subprocess.run(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=300)
    except subprocess.TimeoutExpired as e:
        # node has been seen to hang in its own threads
        return subprocess.CompletedProcess(
            cmd, 124, (e.stdout or b"") + b"\nno end after 300 seconds\n")


def ok(name, msg=""):
    print("PASS %-12s %s" % (name, msg))


def fail(name, msg):
    print("FAIL %-12s %s" % (name, msg))
    failures.append(name)


def skip(name, why):
    print("SKIP %-12s %s" % (name, why))
    skipped.append(name)


class Tools:
    def __init__(self, ackdir):
        self.ackdir = ackdir
        # scripts/target-matrix.py names the build it is qualifying.
        obj = os.environ.get("ACKMATRIX_OBJ") or os.path.join(ackdir, ".obj/nat")
        if not os.path.isdir(obj):
            obj = os.path.join(ackdir, ".obj")
        self.obj = obj
        self.stage = os.path.join(obj, "staging")
        self.plat = os.path.join(self.stage, "share/ack/rp2040")
        self.asm = os.path.join(self.stage, "lib/ack/rp2040/as")
        self.mcg = os.path.join(self.stage, "lib/ack/rp2040/mcg")
        self.led = os.path.join(obj, "util/led/+led/led")
        self.cem = os.path.join(self.stage, "lib/ack/em_cemcom.ansi")
        self.pc = os.path.join(self.stage, "lib/ack/em_pc")
        self.m2 = os.path.join(self.stage, "lib/ack/em_m2")
        self.aout2bin = os.path.join(obj, "util/amisc/+aout2bin/aout2bin")
        self.aout2uf2 = os.path.join(obj, "util/amisc/+aout2uf2/aout2uf2")
        self.aout2hex = os.path.join(obj, "util/amisc/+aout2hex/aout2hex")
        self.runner = os.path.join(ackdir, "plat/rp2040/tools/rp2040-run.mjs")
        self.crc = os.path.join(ackdir, "plat/rp2040/tools/boot2crc.py")

    def libs(self):
        return [os.path.join(self.plat, n) for n in
                ("boot.o", "libsys.a", "libem.a", "libend.a")]


def ldflags():
    return ["-a0:4", "-a1:4", "-a2:4", "-a3:4",
            "-b0:0x10000100", "-b2:0x20000000"]


# (name, source, expected exit status, expected UART text before "exit N")
C_PROGRAMS = [
    ("c42", "int main(void) { return 42; }\n", 42, ""),
    ("c48", "int main(void) { return 6 * 8; }\n", 48, ""),
    ("divide-live", """
static int decode_bcd(int packed)
{
    if (packed % 16 > 9 || packed / 16 > 9)
        return -1;
    return packed / 16 * 10 + packed % 16;
}
int main(void)
{
    return decode_bcd(1) != 1 || decode_bcd(0x99) != 99 || decode_bcd(0x1f) != -1;
}
""", 0, ""),
    ("fib", """
int fib(int n) { return n < 2 ? n : fib(n-1) + fib(n-2); }
int main(void) { return fib(10); }
""", 55, ""),
    ("arrays", """
int a[10];
int main(void) {
    int i, s = 0;
    for (i = 0; i < 10; i++) a[i] = i * 2;
    for (i = 0; i < 10; i++) s += a[i];
    return s;
}
""", 90, ""),
    ("structs", """
struct p { int x; int y; };
int main(void) {
    struct p a, b;
    a.x = 3; a.y = 4;
    b = a;
    return b.x + b.y + 3;
}
""", 10, ""),
    ("initialised", """
int table[4] = { 10, 20, 30, 40 };
int main(void) { return table[0] + table[3] + 4; }
""", 54, ""),
    ("switch", """
int f(int n) {
    switch (n) {
    case 0: return 1;
    case 1: return 3;
    case 2: return 5;
    default: return 9;
    }
}
int main(void) { return f(2) + 2; }
""", 7, ""),
    ("print", """
extern int write(int, char *, int);
int main(void) {
    write(1, "AC", 2);
    return 5;
}
""", 5, "AC"),
    ("divmod", """
extern int put(int);
int main(void) {
    int a = 100, b = 7;
    return (a / b) * 10 + (a % b) * 3;
}
""", 146, ""),
]


FLOAT_PRINT = r"""
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

double table[4] = { 1.0, -2.5, 3.25e3, 0.001 };

static double limit(double x) { return x > 1e30 ? 1.25 : x; }

/* d1 and d2 must survive the calls in between */
static void live(double d0, int i)
{
    double d1 = d0, d2 = 1;

    table[1] = limit(-(i ? table[i & 3] : d0) - 1);
    printf("%g %g %g\n", d1, d2, table[1]);
}

int main(void)
{
    float f = 3.5f;

    live(9.0, 0);
    live(9.0, 2);
    printf("%.3f %e %g\n", 3.14159, -12345.678, f / 3);
    printf("%.4f %.4f %d\n", sqrt(2.0), exp(1.0), (int) (atof("2.75") * 4));
    return 0;
}
"""
FLOAT_TEXT = r"9 1 -10\n9 1 -3251\n3.142 -1.234568e+04 1.16667\n1.4142 2.7183 11\n"


LONG_LONG = r"""
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>

long long a[8] = { 0, 1, -1, 0x123456789abcdefLL, -0x7fffffffffffffffLL - 1,
    0x7fffffffffffffffLL, 0x100000000LL, -1000000007LL };

static unsigned sum;

static void put(unsigned long long x)
{
    unsigned lo = x, hi = x >> 32;

    sum = (sum << 5 | sum >> 27) * 9 + lo;
    sum = (sum << 5 | sum >> 27) * 9 + hi;
}

static void two(long long x, long long y)
{
    unsigned long long u = x, v = y;
    int n;

    put(u + v); put(u - v); put(u * v); put(x & y); put(x | y); put(x ^ y);
    put(~x); put(0 - u); put(x < y); put(u < v); put(x >= y); put(x == y);
    put(!x); put(x ? 3 : 4); put((int) x); put((short) x); put((char) x);
    for (n = 0; n < 64; n++) {
        put(u << n); put(u >> n); put(x >> n);
    }
    put(u << 1); put(u << 31); put(u << 32); put(u << 33); put(u << 63);
    put(u >> 1); put(u >> 31); put(u >> 32); put(u >> 33); put(u >> 63);
    put(x >> 1); put(x >> 31); put(x >> 32); put(x >> 33); put(x >> 63);
    if (y) {
        put(u / v); put(u % v);
        if (y != -1) {
            put(x / y); put(x % y);
        }
    }
}

int main(void)
{
    int i, j;
    long long x;

    for (i = 0; i < 8; i++)
        for (j = 0; j < 8; j++)
            two(a[i], a[j]);
    printf("%08x %lld %llu %llx\n", sum, a[4], a[2], a[3]);
    printf("%d %24lld|%-24lld|%+lld %ld\n", 7, a[3], a[7], a[6], -8L);
#ifdef FLOATING
    printf("%.1f %g\n", (double) a[6], (double) (unsigned long long) a[2]);
#endif
    x = strtoll("-9000000000", NULL, 10);
    printf("%lld ", x);
    if (sscanf("123456789012", "%lld", &x) != 1)
        return 1;
    printf("%" PRId64 " %d\n", x, (int) (llabs(a[7]) % 1000));
    return 0;
}
"""
LONG_FLOATS = r"4294967296.0 1.84467e+19\n"
LONG_TEXT = (r"bae3473a -9223372036854775808 18446744073709551615 123456789abcdef\n"
             r"7        81985529216486895|-1000000007             |+4294967296 -8\n"
             r"%s-9000000000 123456789012 7\n")


def arm_programs():
    """The C programs of the ARM suite and their output, but for floats (above),
    args (it has its own read()) and signals (there are none)."""
    spec = importlib.util.spec_from_file_location(
        "arm_run", os.path.join(ROOT, "mach/arm/tests/run.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return [(name, os.path.join(ROOT, "mach/arm/tests", source), text)
            for name, source, text in module.PROGRAMS
            if source.endswith(".c") and name not in ("floats", "nan-order", "args", "signals")]


def assemble_and_link(t, src_text, objdir, code_ext):
    """src already assembled to a .s or .m in objdir; returns the .out path."""
    src = os.path.join(objdir, "t." + code_ext)
    o = os.path.join(objdir, "t.o")
    out = os.path.join(objdir, "t.out")
    r = run([t.asm, "-", "-o", o, src])
    if r.returncode:
        return None, r.stdout.decode(errors="replace")
    r = run([t.led] + ldflags() + ["-o", out, t.libs()[0], o]
            + t.libs()[1:])
    if r.returncode:
        return None, r.stdout.decode(errors="replace")
    return out, ""


def compile_c(t, text, objdir):
    c = os.path.join(objdir, "t.c")
    m = os.path.join(objdir, "t.m")
    s = os.path.join(objdir, "t.s")
    with open(c, "w") as f:
        f.write(text)
    r = run([t.cem, c, m])
    if r.returncode:
        return None, "cem: " + r.stdout.decode(errors="replace")
    r = run([t.mcg, "-o", s, m])
    if r.returncode:
        return None, "mcg: " + r.stdout.decode(errors="replace")
    return assemble_and_link(t, s, objdir, "s")


def uf2_decode(data):
    """Minimal independent UF2 reader (block size, magic, family)."""
    img = {}
    fam = None
    for off in range(0, len(data), 512):
        b = data[off:off + 512]
        if len(b) != 512:
            raise ValueError("short block")
        m0, m1, flags, addr, size, no, total, famid = struct.unpack("<8I", b[:32])
        if m0 != 0x0A324655 or m1 != 0x9E5D5157 or \
                struct.unpack("<I", b[508:])[0] != 0x0AB16F30:
            raise ValueError("bad block magic")
        if not flags & 0x2000:
            raise ValueError("no family flag")
        fam = famid
        for i in range(size):
            img[addr + i] = b[32 + i]
    lo, hi = min(img), max(img) + 1
    return bytes(img.get(a, 0) for a in range(lo, hi)), lo, fam


def verify_run(t, name, uf2, engine, want_status, want_text, steps=5000000):
    rr = run(["node", t.runner, "--uf2", uf2, "--engine", engine, "--json",
              "--max-steps", str(steps)])
    try:
        import json
        rep = json.loads(rr.stdout.decode())
    except Exception:
        fail(name, "runner: " + rr.stdout.decode(errors="replace")[-300:])
        return
    got = [r for r in rep["results"] if not r.get("skipped")]
    if not got:
        skip(name, "no engine ran")
        return
    bad = [g for g in got if g["status"] != want_status or
           not g["uart"].startswith(want_text) or
           not g["uart"].endswith("exit %d\\n" % want_status)]
    if bad or (rep.get("match") is False):
        fail(name, "status %s, uart %r" %
             ([g["status"] for g in got], [g["uart"] for g in got]))
    else:
        ok(name, "exit %d on %s" % (want_status,
           " + ".join(g["name"] for g in got)))

def verify_serial(uf2):
    """The baud rate, and the resets of IO_BANK0, PADS_BANK0 and UART0"""
    modules = [d for d in ("plat/rp2040/tools/node_modules", ".obj/tools/npm/node_modules")
               if os.path.isdir(os.path.join(ROOT, d, "rp2040js"))]
    if not modules:
        skip("serial", "rp2040js is not installed")
        return
    r = run(["node", os.path.join(ROOT, "tests/rp2040/serial.mjs"), uf2,
             os.path.join(ROOT, modules[0])])
    try:
        got = json.loads(r.stdout.decode(errors="replace"))
    except ValueError:
        fail("serial", r.stdout.decode(errors="replace").strip()[-200:])
        return
    resets = 1 << 5 | 1 << 8 | 1 << 22
    text = "%d baud, resets released 0x%08x" % (got["baud"], got["released"])
    if got["done"] and abs(got["baud"] - 115200) < 1152 and got["released"] & resets == resets:
        ok("serial", text)
    else:
        fail("serial", text)

def main():
    ackdir = sys.argv[1] if len(sys.argv) > 1 else ROOT
    t = Tools(ackdir)
    missing = [p for p in (t.asm, t.mcg, t.led, t.aout2uf2, t.runner)
               if not os.path.exists(p)]
    missing += [p for p in t.libs() if not os.path.exists(p)]
    if missing:
        skip("all", "platform not built: " + ", ".join(missing))
        print("\nnothing tested")
        return 77
    if not shutil.which("node"):
        skip("all", "node is not installed")
        print("\nnothing tested")
        return 77

    tmp = tempfile.mkdtemp(prefix="ack-rp2040-")
    engine = os.environ.get("RP2040_ENGINE", "both")
    have_labwired = os.path.exists(os.path.join(ackdir, ".obj/tools/labwired"))
    if engine == "both" and not have_labwired:
        engine = "rp2040js"

    def build(t, text):
        return compile_c(t, text, tmp)

    for name, text, want_status, want_text in C_PROGRAMS:
        out, err = build(t, text)
        if out is None:
            fail(name, err.strip().splitlines()[-1] if err else "build failed")
            continue
        uf2 = os.path.join(tmp, name + ".uf2")
        r = run([t.aout2uf2, "-b", "0x10000000", "-B",
                 os.path.join(t.plat, "boot2.bin"), "-r", out, uf2])
        if r.returncode:
            fail(name, "aout2uf2: " + r.stdout.decode(errors="replace").strip())
            continue
        verify_run(t, name, uf2, engine, want_status, want_text)

    source = os.path.join(tmp, "console.p")
    uf2 = os.path.join(tmp, "console.uf2")
    with open(source, "w") as f:
        f.write("program console(output); begin writeln('PASCAL OK') end.\n")
    # the driver runs in tmp: give it absolute paths
    stage = os.path.abspath(t.stage)
    compiler = os.path.join(stage, "bin", "ack")
    ackenv = dict(os.environ, ACKDIR=stage)
    r = run([compiler, "-mrp2040", "-.p", "-o", uf2, source], cwd=tmp,
            env=ackenv)
    if r.returncode:
        fail("pascal", r.stdout.decode(errors="replace").strip())
    else:
        verify_run(t, "pascal", uf2, engine, 0, "PASCAL OK\\n")

    source = os.path.join(tmp, "console.bas")
    uf2 = os.path.join(tmp, "basic-console.uf2")
    with open(source, "w") as f:
        f.write('10 A$="BASIC":PRINT A$+" OK"\n20 END\n')
    r = run([compiler, "-mrp2040", "-.bas", "-o", uf2, source], cwd=tmp,
            env=ackenv)
    if r.returncode:
        fail("basic", r.stdout.decode(errors="replace").strip())
    else:
        verify_run(t, "basic", uf2, engine, 0, "BASIC OK\\n")

    # Floating point: every operation against sums from IEEE hardware, values
    # that live across operations, and the C library's conversions.
    floats = os.path.join(tmp, "float-print.c")
    with open(floats, "w") as f:
        f.write(FLOAT_PRINT)
    longs = os.path.join(tmp, "long-long.c")
    with open(longs, "w") as f:
        f.write(LONG_LONG)
    operations = os.path.join(ROOT, "mach/arm/tests/floats.c")
    for name, source, flags, want_text in (
            ("floats", operations, ["-DSHORT"], ""),
            ("nan-order", os.path.join(ROOT, "mach/arm/tests/nan-order.c"), [], ""),
            ("float-print", floats, [], FLOAT_TEXT),
            ("long-long", longs, [], LONG_TEXT % ""),
            ("long-long-float", longs, ["-DFLOATING"], LONG_TEXT % LONG_FLOATS)):
        for level in ("-O0", "-O4"):
            uf2 = os.path.join(tmp, name + level + ".uf2")
            r = run([compiler, "-mrp2040", level] + flags + ["-o", uf2, source],
                    cwd=tmp, env=ackenv)
            if r.returncode:
                fail(name + level, r.stdout.decode(errors="replace").strip())
            else:
                verify_run(t, name + level, uf2, engine, 0, want_text, 50000000)

    for name, source, want_text in arm_programs():
        uf2 = os.path.join(tmp, "arm-" + name + ".uf2")
        r = run([compiler, "-mrp2040", "-O4", "-o", uf2, source], cwd=tmp, env=ackenv)
        if r.returncode:
            fail("arm/" + name, r.stdout.decode(errors="replace").strip())
        else:
            verify_run(t, "arm/" + name, uf2, engine, 0,
                       want_text.replace("\\", "\\\\").replace("\n", "\\n"), 200000000)

    # Independent known answer from pico-sdk pad_checksum -s 0xffffffff.
    crc_fixture = os.path.join(tmp, "boot2-rom-seed.bin")
    with open(crc_fixture, "wb") as f:
        f.write(bytes(range(252)) + struct.pack("<I", 0xb454e2a8))
    r = run([sys.executable, t.crc, crc_fixture, "--verify"])
    if r.returncode:
        fail("boot2-rom-seed", r.stdout.decode(errors="replace").strip())
    else:
        ok("boot2-rom-seed", "Pico SDK checksum vector matches")

    # boot2 CRC and vector table of one image, and an independent UF2 decode
    out, err = build(t, "int main(void) { return 42; }\n")
    if out:
        uf2 = os.path.join(tmp, "check.uf2")
        run([t.aout2uf2, "-b", "0x10000000", "-B",
             os.path.join(t.plat, "boot2.bin"), "-r", out, uf2])
        img, base, fam = uf2_decode(open(uf2, "rb").read())
        b2 = os.path.join(tmp, "boot2.check")
        with open(b2, "wb") as f:
            f.write(img[:256])
        r = run([sys.executable, t.crc, b2, "--verify"])
        if r.returncode:
            fail("boot2", r.stdout.decode(errors="replace").strip())
        else:
            ok("boot2", "checksum ok, family 0x%08x" % fam)

        sp, pc = struct.unpack("<II", img[0x100:0x108])
        if base != 0x10000000 or (sp & 0xfff00000) != 0x20000000 or not pc & 1:
            fail("vectors", "base 0x%x sp 0x%08x pc 0x%08x" % (base, sp, pc))
        else:
            ok("vectors", "SP 0x%08x, reset 0x%08x" % (sp, pc))

        verify_serial(uf2)

        cbin = os.path.join(tmp, "check.bin")
        run([t.aout2bin, "-b", "0x10000000", "-B",
             os.path.join(t.plat, "boot2.bin"), "-r", out, cbin])
        raw = open(cbin, "rb").read()
        if img[:len(raw)] == raw:
            ok("uf2", "%d bytes decode to the same image as aout2bin" % len(raw))
        else:
            fail("uf2", "UF2 and aout2bin images differ")

        hexf = os.path.join(tmp, "check.hex")
        r = run([t.aout2hex, "-b", "0x10000000", "-B",
                 os.path.join(t.plat, "boot2.bin"), "-r", out, hexf])
        if not r.returncode and shutil.which("arm-none-eabi-objcopy"):
            hb = os.path.join(tmp, "check.hex.bin")
            r = run(["arm-none-eabi-objcopy", "-I", "ihex", "-O", "binary",
                     hexf, hb])
            if not r.returncode and open(hb, "rb").read() == raw:
                ok("hex", "Intel HEX round-trips to the same image")
            else:
                fail("hex", "Intel HEX does not round-trip")
        else:
            skip("hex", "arm-none-eabi-objcopy not installed")

    shutil.rmtree(tmp, ignore_errors=True)
    print()
    if failures:
        print("%d test(s) failed" % len(failures))
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
