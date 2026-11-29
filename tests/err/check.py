#!/usr/bin/env python3
"""Check exact stderr and exit status for ACK's four-function err/warn subset.

--native checks the algorithm with the host C compiler, injecting an errno
change after vfprintf. --ack checks the target ABI at default optimization and
-O6, using a bounded runner. Neither mode claims complete BSD compatibility.
"""

import argparse
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]
CASES = {
    "w": (0, "warn test 42: No such file or directory\n"
          "warnx test 43\nNo such file or directory\n\n"
          ": No such file or directory\n\n"),
    "e": (7, "err test 44: No such file or directory\n"),
    "x": (7, "errx test 45\n"),
    "0": (0, "zero err: No such file or directory\n"),
    "1": (0, "zero errx\n"),
    "n": (7, "No such file or directory\n"),
    "m": (7, "\n"),
    "s": (7, ": No such file or directory\n"),
    "t": (7, "\n"),
}


def run(command, log, env, cwd=None):
    command = list(map(str, command))
    try:
        result = subprocess.run(command, cwd=cwd, text=True,
                                capture_output=True, timeout=60, env=env)
    except subprocess.TimeoutExpired as failure:
        # TimeoutExpired may contain bytes even when text=True was requested.
        def decoded(value):
            return value.decode(errors="replace") if isinstance(value, bytes) else value or ""
        log.write_text("+ " + shlex.join(command) + "\nTIMEOUT after 60 seconds\n"
                       + "stdout:\n" + decoded(failure.stdout)
                       + "stderr:\n" + decoded(failure.stderr))
        raise
    log.write_text("+ " + shlex.join(map(str, command)) + "\n"
                   + "exit: " + str(result.returncode) + "\n"
                   + "stdout:\n" + result.stdout + "stderr:\n" + result.stderr)
    return result


def require_success(result):
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)


def check_cases(command, directory, env):
    failures = []
    for mode, (status, stderr) in CASES.items():
        result = run(command + [mode], directory / ("err-" + mode + ".log"), env)
        if result.returncode != status or result.stdout or result.stderr != stderr:
            failures.append("mode " + mode + ": expected " + repr((status, "", stderr))
                            + ", got " + repr((result.returncode, result.stdout,
                                               result.stderr)))
    if failures:
        raise RuntimeError("\n".join(failures))
    return len(CASES)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--native", action="store_true")
    group.add_argument("--ack", type=Path)
    parser.add_argument("--platform", choices=("linux386", "linux68k"))
    parser.add_argument("--runner", help="e.g. qemu-i386 or qemu-m68k")
    parser.add_argument("--source", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.ack and (not args.platform or not args.runner):
        parser.error("--ack requires --platform and --runner")
    root = args.source.resolve()
    fixture = root / "tests/err/err.c"
    output = (args.output or root / ".obj/c-runtime" /
              ("native" if args.native else args.platform) / "err").resolve()
    output.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, LC_ALL="C")
    count = 0
    if args.native:
        cc = shlex.split(os.environ.get("CC", "cc"))
        flags = ["-std=c99", "-g", "-O1", "-fsanitize=undefined",
                 "-fno-sanitize-recover=all"]
        with tempfile.TemporaryDirectory(prefix="err-native-", dir=output) as tmp:
            tmp = Path(tmp)
            include = tmp / "include"
            include.mkdir()
            shutil.copyfile(root / "lang/cem/libcc.ansi/headers/err.h", include / "err.h")
            clobber = tmp / "clobber.c"
            clobber.write_text(
                "#include <errno.h>\n#include <stdio.h>\n#include <stdarg.h>\n"
                "int ack_test_vfprintf(FILE *f, const char *s, va_list ap)\n"
                "{ int n = vfprintf(f, s, ap); errno = EACCES; return n; }\n")
            obj = tmp / "err.o"
            require_success(run(cc + flags + ["-I" + str(include),
                "-Dvfprintf=ack_test_vfprintf", "-c",
                root / "lang/cem/libcc.ansi/core/misc/err.c", "-o", obj],
                output / "compile-implementation.log", env))
            binary = output / "err-native"
            require_success(run(cc + flags + ["-I" + str(include), fixture,
                clobber, obj, "-o", binary], output / "compile-fixture.log", env))
            count += check_cases([binary], output, env)
        print(str(count) + " err/warn native checks passed (UBSan; errno injection)")
    else:
        ack = args.ack.resolve()
        env["ACKDIR"] = str(ack.parent.parent)
        for flags, label in (([], "unoptimized"), (["-O6"], "optimized")):
            directory = output / label
            directory.mkdir(exist_ok=True)
            binary = directory / "err"
            # ACK retains the object before linking; keep it with this case.
            require_success(run([ack, "-m" + args.platform, "-ansi"] + flags +
                ["-o", binary, fixture], directory / "compile.log", env, cwd=directory))
            count += check_cases(shlex.split(args.runner) + [binary], directory, env)
        print(str(count) + " err/warn target checks passed on " + args.platform)


if __name__ == "__main__":
    main()
