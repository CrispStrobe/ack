#!/usr/bin/env python3
"""Register-pressure regressions for mcg (the shared code generator).

    run-tests.py [ackdir]

ackdir is the work tree that holds `.obj/nat` (default: two directories above
this script).  Each case is a C source compiled to EM44 by the C front end and
then run through `mach/thumb/+mcg/mcg` and the Thumb assembler; the Thumb
table is the tightest register budget in the tree (six allocatable integer
registers), so it is where the allocator's spill/reload behaviour is tested.

Cases:

  pressure   a C function with one more value live across a loop join than
             there are registers.  Before the fix mcg died in
             hop_render() with "vreg N still in stacked hreg ...".
  phi        the C library's `printf` core, doprnt.c.  Before the fix it died
             in allocate_phi_hreg() with "no register available for phi value".
             It is not minimal -- the phi path needs more than six values live
             on entry to a merge block, and the smaller shapes that reach it
             trip the spill/reload bug first (see NOTE below).

Each case has a "<case>.expect" file holding either

    pass
    fail: <substring that the failure message must contain>

and an optional "<case>.before-fix" file with the output the pre-fix generator
produced, kept as the reproduction record.

Exit status: 0 all pass, 1 a case failed, 77 the tools are not built.
"""
import os
import shutil
import subprocess
import sys
import tempfile

BASEDIR = os.path.dirname(os.path.abspath(__file__))
ACKDIR = os.path.abspath(os.path.join(BASEDIR, "..", "..", ".."))
SIZES = "-Vw4.4i4.4p4.4f4.4s2.2l4.4d8.8x8.8"
DEFS = ["-D__ACK", "-D__thumb", "-D__mps2an385", "-D__CORTEX_M0",
        "-DEM_WSIZE=4", "-DEM_PSIZE=4", "-DEM_SSIZE=2", "-DEM_LSIZE=4",
        "-DEM_FSIZE=4", "-DEM_DSIZE=8", "-D_EM_WSIZE=4", "-D_EM_PSIZE=4",
        "-D_EM_SSIZE=2", "-D_EM_LSIZE=4", "-D_EM_FSIZE=4", "-D_EM_DSIZE=8"]

CASES = [
    ("pressure", os.path.join(BASEDIR, "pressure.c"),
     "five locals, seven live values across the loop join"),
    ("phi", os.path.join(ACKDIR, "lang/cem/libcc.ansi/core/printf/doprnt.c"),
     "the printf core, doprnt.c"),
]

failures = []


def run(cmd, **kw):
    return subprocess.run(cmd, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, **kw)


def find_obj():
    for obj in (".obj/nat", ".obj"):
        path = os.path.join(ACKDIR, obj)
        if os.path.exists(os.path.join(path, "staging/lib/ack/em_cemcom.ansi")):
            return path
    return None


def make_include_overlay(tmpdir):
    """The C library headers want <ack/plat.h> and friends; a real platform
    installs them, and these are the minimum a bare-metal Thumb target
    needs.  Same overlay as tests/mach-thumb/sweep.py."""
    inc = os.path.join(tmpdir, "inc")
    os.makedirs(os.path.join(inc, "ack"))
    os.makedirs(os.path.join(inc, "sys"))
    files = {
        "ack/plat.h": "#ifndef _ACK_PLAT_H\n#define _ACK_PLAT_H\n"
                      "#define ACKCONF_WANT_EMULATED_TIME 0\n"
                      "#define ACKCONF_WANT_STANDARD_SIGNALS 0\n"
                      "#define ACKCONF_WANT_STANDARD_O 0\n#endif\n",
        "sys/types.h": "#ifndef _SYS_TYPES_H\n#define _SYS_TYPES_H\n"
                       "typedef int pid_t;\ntypedef int mode_t;\n"
                       "typedef long time_t;\ntypedef long suseconds_t;\n#endif\n",
        "ack/signal.h": "#ifndef _ACK_SIGNAL_H\n#define _ACK_SIGNAL_H\n"
                        "typedef int sig_atomic_t;\n#define SIGINT 2\n"
                        "#define SIGILL 4\n#define SIGABRT 6\n#define SIGFPE 8\n"
                        "#define SIGSEGV 11\n#define SIGTERM 15\n"
                        "#define SIG_DFL ((void (*)(int))0)\n"
                        "#define SIG_IGN ((void (*)(int))1)\n#endif\n",
        "ack/fcntl.h": "#ifndef _ACK_FCNTL_H\n#define _ACK_FCNTL_H\n"
                       "enum { O_ACCMODE = 3, O_RDONLY = 0, O_WRONLY = 1,\n"
                       "       O_RDWR = 2, O_CREAT = 0100, O_EXCL = 0200,\n"
                       "       O_TRUNC = 01000, O_APPEND = 02000 };\n#endif\n",
    }
    for name, text in files.items():
        with open(os.path.join(inc, name), "w") as f:
            f.write(text)
    return inc


def compile_case(tools, src, workdir):
    """cpp -> cem -> mcg.  Returns (ok, output text)."""
    libc_root = os.path.join(ACKDIR, "lang/cem/libcc.ansi")
    inc = make_include_overlay(workdir)
    includes = ["-I" + os.path.join(libc_root, "headers"),
                "-I" + inc,
                "-I" + os.path.join(ACKDIR, "plat/mps2an385/include"),
                "-I" + os.path.dirname(src)]

    i = os.path.join(workdir, "a.i")
    m = os.path.join(workdir, "a.m")
    s = os.path.join(workdir, "a.s")

    with open(src, "rb") as f:
        r = run([tools["cpp"]] + DEFS + includes, stdin=f)
    if r.returncode:
        return False, r.stdout.decode(errors="replace")
    with open(i, "wb") as f:
        f.write(r.stdout)

    r = run([tools["cem"], SIZES, i, m])
    if r.returncode:
        return False, r.stdout.decode(errors="replace")

    r = run([tools["mcg"], "-o", s, m])
    out = r.stdout.decode(errors="replace")
    if r.returncode:
        return False, out

    r = run([tools["as"], "-", "-o", os.path.join(workdir, "a.o"), s])
    if r.returncode:
        return False, r.stdout.decode(errors="replace")
    return True, out


def expectation(name):
    path = os.path.join(BASEDIR, name + ".expect")
    with open(path) as f:
        return f.read().strip()


def main(argv):
    global ACKDIR
    if len(argv) > 1:
        ACKDIR = os.path.abspath(argv[1])

    obj = find_obj()
    if not obj:
        print("missing tools (build .obj/nat first)")
        return 77
    tools = {
        "cpp": os.path.join(obj, "staging/lib/ack/cpp.ansi"),
        "cem": os.path.join(obj, "staging/lib/ack/em_cemcom.ansi"),
        "mcg": os.path.join(obj, "mach/thumb/+mcg/mcg"),
        "as": os.path.join(obj, "mach/thumb/+as/as"),
    }
    missing = [p for p in tools.values() if not os.path.exists(p)]
    if missing:
        print("missing tools (build them first): " + ", ".join(missing))
        return 77

    for name, src, what in CASES:
        workdir = tempfile.mkdtemp()
        ok, out = compile_case(tools, src, workdir)
        want = expectation(name)
        # The generator's own path varies with the build tree; compare only
        # the message.
        text = "\n".join(line.split("mcg: ", 1)[-1] for line in out.splitlines()
                         if line.strip())
        if want == "pass":
            if ok:
                print("PASS %-9s %s" % (name, what))
            else:
                print("FAIL %-9s %s: %s" % (name, what, text))
                failures.append(name)
        else:
            needle = want.split("fail:", 1)[1].strip()
            if ok:
                print("FAIL %-9s expected a failure (%r), generator succeeded"
                      % (name, needle))
                failures.append(name)
            elif needle in text:
                print("PASS %-9s reproduced: %s" % (name, needle))
            else:
                print("FAIL %-9s expected %r, got: %s" % (name, needle, text))
                failures.append(name)
        shutil.rmtree(workdir, ignore_errors=True)

    print()
    if failures:
        print("%d failed" % len(failures))
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
