#!/usr/bin/env python3
"""Regression tests for plat/microbit1 (micro:bit v1 bare-metal, tree/fork). """

import os
import shutil
import struct
import subprocess
import sys
import tempfile

BASEDIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(BASEDIR))
QEMU = "qemu-system-arm"
MACHINE = "microbit"

failures = []
skipped = []


def run(cmd, timeout=60, **kw):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout, **kw)


def ok(name, msg=""):
    print("PASS %-12s %s" % (name, msg))


def fail(name, msg):
    print("FAIL %-12s %s" % (name, msg))
    failures.append(name)


def skip(name, why):
    print("SKIP %-12s %s" % (name, why))
    skipped.append(name)


def have(tool):
    return shutil.which(tool) is not None


class Tools:
    def __init__(self, ackdir):
        self.ackdir = ackdir
        obj = os.environ.get("ACKMATRIX_OBJ") or os.path.join(ackdir, ".obj/nat")
        if not os.path.isdir(obj):
            obj = os.path.join(ackdir, ".obj")
        self.obj = obj
        self.stage = os.path.join(obj, "staging")
        self.ack = os.path.join(self.stage, "bin/ack")
        self.plat = os.path.join(self.stage, "share/ack/microbit1")
        self.env = dict(os.environ, ACKDIR=self.stage)

    def missing(self):
        return [p for p in (self.ack, os.path.join(self.plat, "boot.o"),
                            os.path.join(self.plat, "libc.a")) if not os.path.exists(p)]


def compile(tools, tmp, name, source):
    src = os.path.join(tmp, name + ".c")
    out = os.path.join(tmp, name + ".bin")
    with open(src, "w") as f:
        f.write(source)
    r = run([tools.ack, "-mmicrobit1", "-o", out, src], env=tools.env)
    if r.returncode:
        raise RuntimeError("ack failed on %s:\n%s" % (name, r.stdout.decode(errors="replace")[-500:]))
    return out


def run_qemu(image):
    return run([QEMU, "-M", MACHINE, "-display", "none", "-monitor", "none",
                "-serial", "none", "-semihosting-config", "enable=on,target=native",
                "-kernel", image])


def main():
    ackdir = sys.argv[1] if len(sys.argv) > 1 else ROOT
    tools = Tools(os.path.abspath(ackdir))
    if tools.missing():
        print("SKIP %-12s missing built platform files: %s" % ("microbit1", ", ".join(tools.missing())))
        return 77
    if not have(QEMU):
        print("SKIP %-12s qemu-system-arm not installed" % "microbit1")
        return 77
    tmp = tempfile.mkdtemp()
    try:
        # The vector table must be at the flash base, with initial SP in SRAM
        # and a Thumb reset vector in flash.
        image = compile(tools, tmp, "c42", "int main(void) { return 42; }\n")
        data = open(image, "rb").read()
        if len(data) < 64:
            fail("vectors", "image too short (%d bytes)" % len(data))
            return 1
        sp, reset = struct.unpack_from("<II", data, 0)
        if sp != 0x20004000:
            fail("vectors", "initial SP is 0x%08x (want 0x20004000)" % sp)
        elif (reset & 1) == 0 or (reset & 0xff000000) != 0x00000000:
            fail("vectors", "reset vector is 0x%08x" % reset)
        else:
            ok("vectors", "SP 0x%08x, reset vector 0x%08x at flash base" % (sp, reset))

        r = run_qemu(image)
        if r.returncode == 42:
            ok("c42", "exit status 42")
        else:
            fail("c42", "exit status %d (want 42): %r" % (r.returncode, r.stdout.decode(errors="replace")[-300:]))

        image = compile(tools, tmp, "c48",
                        "int f(int a, int b) { return a * b; }\n"
                        "int main(void) { return f(6, 8); }\n")
        r = run_qemu(image)
        if r.returncode == 48:
            ok("c48", "exit status 48")
        else:
            fail("c48", "exit status %d (want 48)" % r.returncode)

        source = """#include <stdio.h>
int data_val = 42;
int bss_val;
int main(void)
{
	int i, sum = 0;

	printf("hello from microbit1\\n");
	printf("int %d hex %x\\n", 42, 0xbeef);
	for (i = 0; i < 3; i++)
		sum += i;
	printf("sum %d data %d bss %d\\n", sum, data_val, bss_val);
	return 42;
}
"""
        expected = ("hello from microbit1\nint 42 hex beef\nsum 3 data 42 bss 0\n")
        image = compile(tools, tmp, "printf", source)
        r = run_qemu(image)
        got = r.stdout.decode(errors="replace").replace("\r\n", "\n")
        if r.returncode != 42:
            fail("printf", "exit status %d (want 42): %r" % (r.returncode, got))
        elif got != expected:
            fail("printf", "output %r (want %r)" % (got, expected))
        else:
            ok("printf", "data copy, BSS clear and semihosting console output")
    except Exception as e:
        fail("run", str(e))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
