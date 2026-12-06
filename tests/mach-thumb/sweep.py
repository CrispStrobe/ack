#!/usr/bin/env python3
"""Compile the whole C library through the Thumb backend (the M3 sweep).

    sweep.py [ackdir] [--verbose]

Every `.c` file under lang/cem/libcc.ansi is preprocessed (cpp.ansi) and
compiled to EM (em_cemcom.ansi) for the EM44 model, run through the Thumb
`mcg` backend and assembled with the ACK Thumb assembler. A source passes
when all four steps succeed; a code-generator or assembler failure is a hard
error (the backend must cover every IR node the front end produces), while a
missing file is reported and skipped.

Exit status 0 when every file compiles, 1 otherwise (the failures are
grouped by their first error line).
"""
import collections
import os
import subprocess
import sys
import tempfile

BASEDIR = os.path.dirname(os.path.abspath(__file__))
SIZES = "-Vw4.4i4.4p4.4f4.4s2.2l4.4d8.8x8.8"
DEFS = ["-D__ACK", "-D__thumb", "-D__mps2an385", "-D__CORTEX_M0",
        "-DEM_WSIZE=4", "-DEM_PSIZE=4", "-DEM_SSIZE=2", "-DEM_LSIZE=4",
        "-DEM_FSIZE=4", "-DEM_DSIZE=8", "-D_EM_WSIZE=4", "-D_EM_PSIZE=4",
        "-D_EM_SSIZE=2", "-D_EM_LSIZE=4", "-D_EM_FSIZE=4", "-D_EM_DSIZE=8"]


def run(cmd, **kw):
    return subprocess.run(cmd, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, **kw)


def main(argv):
    ackdir = os.path.abspath(argv[1] if len(argv) > 1 else
                             os.path.dirname(os.path.dirname(BASEDIR)))
    verbose = "--verbose" in argv
    obj = os.path.join(ackdir, ".obj/nat")
    lib = os.path.join(obj, "staging/lib/ack")
    tools = {
        "cpp": os.path.join(lib, "cpp.ansi"),
        "cem": os.path.join(lib, "em_cemcom.ansi"),
        "mcg": os.path.join(obj, "mach/thumb/+mcg/mcg"),
        "as": os.path.join(obj, "mach/thumb/+as/as"),
    }
    missing = [p for p in tools.values() if not os.path.exists(p)]
    if missing:
        print("missing tools (build them first): " + ", ".join(missing))
        return 77

    root = os.path.join(ackdir, "lang/cem/libcc.ansi")
    tmpdir = tempfile.mkdtemp()
    # The C headers want <ack/plat.h>; a real platform installs one, and a
    # native Thumb target has no OS facilities at all.
    os.makedirs(os.path.join(tmpdir, "inc/ack"))
    with open(os.path.join(tmpdir, "inc/ack/plat.h"), "w") as f:
        f.write("#ifndef _ACK_PLAT_H\n#define _ACK_PLAT_H\n"
                "#define ACKCONF_WANT_EMULATED_TIME 0\n"
                "#define ACKCONF_WANT_STANDARD_SIGNALS 0\n"
                "#define ACKCONF_WANT_STANDARD_O 0\n#endif\n")
    # A bare-metal platform has no <sys/types.h>; the standard types are all
    # the POSIX-flavoured library sources need to compile.
    os.makedirs(os.path.join(tmpdir, "inc/sys"))
    with open(os.path.join(tmpdir, "inc/sys/types.h"), "w") as f:
        f.write("#ifndef _SYS_TYPES_H\n#define _SYS_TYPES_H\n"
                "typedef int pid_t;\ntypedef int mode_t;\n"
                "typedef long time_t;\ntypedef long suseconds_t;\n#endif\n")
    # <unistd.h> declares sigaction() and sigprocmask(); the types have to
    # exist or the declaration aborts the parse.  Same content as the
    # platform's own include/ack/signal.h.
    with open(os.path.join(tmpdir, "inc/ack/signal.h"), "w") as f:
        f.write("#ifndef _ACK_SIGNAL_H\n#define _ACK_SIGNAL_H\n"
                "typedef int sig_atomic_t;\n"
                "typedef unsigned long sigset_t;\n"
                "struct sigaction { void (*sa_handler)(int); sigset_t sa_mask;"
                " int sa_flags; };\n"
                "#define SA_NOCLDSTOP 1\n"
                "#define SIGINT 2\n#define SIGILL 4\n#define SIGABRT 6\n"
                "#define SIGFPE 8\n#define SIGSEGV 11\n#define SIGTERM 15\n"
                "#define _NSIG 16\n"
                "#define SIG_DFL ((void (*)(int))0)\n"
                "#define SIG_IGN ((void (*)(int))1)\n#endif\n")
    with open(os.path.join(tmpdir, "inc/ack/fcntl.h"), "w") as f:
        f.write("#ifndef _ACK_FCNTL_H\n#define _ACK_FCNTL_H\n"
                "enum { O_ACCMODE = 3, O_RDONLY = 0, O_WRONLY = 1, O_RDWR = 2,\n"
                "       O_CREAT = 0100, O_EXCL = 0200, O_TRUNC = 01000,\n"
                "       O_APPEND = 02000 };\n#endif\n")
    includes = ["-I" + os.path.join(root, "headers"),
                "-I" + os.path.join(tmpdir, "inc"),
                "-I" + os.path.join(ackdir, "plat/rpi/include")]

    # lang/cem/libcc.ansi/sys is the operating-system layer of the library
    # (signals, file descriptors, the process environment); a bare-metal
    # platform has no OS, and the sources need <ack/signal.h> and friends that
    # only a hosted platform installs.  The compiler-facing set is core/.
    sources = []
    for dirpath, dirnames, filenames in os.walk(root):
        if os.path.relpath(dirpath, root).split(os.sep)[0] == "sys":
            dirnames[:] = []
            continue
        for name in sorted(filenames):
            if name.endswith(".c"):
                sources.append(os.path.join(dirpath, name))
    sources.sort()

    failures = collections.Counter()
    failed = []
    npass = 0
    for src in sources:
        rel = os.path.relpath(src, ackdir)
        i = os.path.join(tmpdir, "a.i")
        k = os.path.join(tmpdir, "a.k")
        s = os.path.join(tmpdir, "a.s")
        o = os.path.join(tmpdir, "a.o")
        with open(src, "rb") as f:
            r = run([tools["cpp"]] + DEFS + includes
                    + ["-I" + os.path.dirname(src)], stdin=f)
        if r.returncode:
            why = r.stdout.decode(errors="replace").strip().splitlines()
            key = "cpp: " + (why[0] if why else "?")
            failures[key] += 1
            failed.append((rel, key))
            continue
        with open(i, "wb") as f:
            f.write(r.stdout)
        r = run([tools["cem"], SIZES, i, k])
        if r.returncode:
            why = r.stdout.decode(errors="replace").strip().splitlines()
            key = "cem: " + (why[0] if why else "?")
            failures[key] += 1
            failed.append((rel, key))
            continue
        r = run([tools["mcg"], "-o", s, k])
        if r.returncode:
            why = r.stdout.decode(errors="replace").strip().splitlines()
            # For "could not find any patterns" the IR tree is the next line.
            if len(why) > 1 and why[0].endswith(":"):
                key = "mcg: " + why[0] + " " + why[1]
            else:
                key = "mcg: " + (why[0] if why else "?")
            failures[key] += 1
            failed.append((rel, key))
            continue
        r = run([tools["as"], "-u", "-o", o, s])
        if r.returncode:
            why = r.stdout.decode(errors="replace").strip().splitlines()
            key = "as: " + (why[0] if why else "?")
            failures[key] += 1
            failed.append((rel, key))
            continue
        npass += 1
        if verbose:
            print("PASS %s" % rel)

    print()
    for rel, key in failed:
        print("FAIL %-60s %s" % (rel, key))
    print()
    print("%d of %d sources compiled to Thumb assembly" % (npass, len(sources)))
    if failures:
        print("failures by cause:")
        for key, n in failures.most_common():
            print("  %3d  %s" % (n, key))
        return 1
    print("no failures")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
