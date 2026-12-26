#!/usr/bin/env python3
"""Check ACK's actual integer formatter with native varargs and sanitizers.

Use --formatter-source with an immutable saved doprnt.c and --suite fields or
minimum to reproduce the old precision cutoff and signed-minimum overflow
without modifying the checked-out production source.
"""

import argparse
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]


def run(command, **kwargs):
    print("+ " + shlex.join(map(str, command)), flush=True)
    try:
        return subprocess.run(list(map(str, command)), check=True, timeout=60, **kwargs)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        for output, stream in ((error.stdout, sys.stdout), (error.stderr, sys.stderr)):
            if output:
                if isinstance(output, bytes):
                    output = output.decode(errors="replace")
                print(output, end="", file=stream, flush=True)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cflags", default="")
    parser.add_argument("--require-long-bits", type=int)
    parser.add_argument("--no-sanitize", action="store_true")
    parser.add_argument("--formatter-source", type=Path,
                        default=ROOT / "lang/cem/libcc.ansi/core/printf/doprnt.c")
    parser.add_argument("--suite", choices=("all", "fields", "minimum"), default="all")
    args = parser.parse_args()
    formatter = args.formatter_source.resolve(strict=True)
    cc = shlex.split(os.environ.get("CC", "cc")) + shlex.split(args.cflags)
    build = ROOT / ".obj"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="printf-native-", dir=build) as directory:
        directory = Path(directory)
        probe = directory / "sizes.c"
        probe.write_text('#include <stdio.h>\nint main(void) { '
                         'printf("%u %u %u\\n", (unsigned)sizeof(int), '
                         '(unsigned)sizeof(long), (unsigned)sizeof(void*)); return 0; }\n')
        run(cc + [probe, "-o", directory / "sizes"])
        result = run([directory / "sizes"], capture_output=True, text=True)
        word, long_, pointer = map(int, result.stdout.split())
        if args.require_long_bits and 8 * long_ != args.require_long_bits:
            raise RuntimeError("native long width does not match requested configuration")
        print(f"Native integer formatter ABI: int={word}, long={long_}, "
              f"pointer={pointer} bytes", flush=True)
        sizes = [f"-D_EM_WSIZE={word}", f"-D_EM_LSIZE={long_}",
                 f"-D_EM_PSIZE={pointer}"]
        sanitizers = ([] if args.no_sanitize else
                      ["-fsanitize=address,undefined", "-fno-sanitize-recover=all"])
        counts = {"all": (339, 290), "fields": (311, 270), "minimum": (28, 20)}
        for longlong in (8, 0):
            for floating in (0, 1):
                binary = directory / f"printf-fields-ll{longlong}-float{floating}"
                run(cc + ["-std=c99", "-g", "-O1", "-fno-builtin", "-DNATIVE_PRINTF",
                          "-DACKCONF_WANT_STDIO=1", "-DACKCONF_WANT_STDIO_LONG_LONG=1",
                          f"-D_EM_LLSIZE={longlong}",
                          f"-DACKCONF_WANT_STDIO_FLOAT={floating}",
                          '-DACK_FORMATTER_SOURCE="' + str(formatter) + '"',
                          "-I" + str(ROOT / "lang/cem/libcc.ansi/core/printf")]
                    + sanitizers + sizes + [
                        ROOT / "tests/inttypes/printf-fields.c",
                        ROOT / "tests/inttypes/native-printf.c",
                        ROOT / "lang/cem/libcc.ansi/core/printf/icompute.c", "-o", binary])
                command = [binary] + ([] if args.suite == "all" else [args.suite])
                result = run(command, cwd=directory, capture_output=True, text=True,
                             env=dict(os.environ, ASAN_OPTIONS="detect_leaks=0"))
                print(result.stdout, end="", flush=True)
                expected = ("ACK integer printf fields: "
                            + str(counts[args.suite][0 if longlong else 1])
                            + " checks passed\n")
                if result.stdout != expected or result.stderr:
                    raise RuntimeError(f"unexpected formatter output: {result!r}")
        if args.suite == "all" and formatter == parser.get_default("formatter_source").resolve():
            # A compiler with long long can still opt out of ll in stdio.
            for floating in (0, 1):
                binary = directory / f"no-ll-float{floating}"
                run(cc + ["-std=c99", "-g", "-O1", "-fno-builtin", "-DNATIVE_PRINTF",
                          "-DACKCONF_WANT_STDIO=1", "-D_EM_LLSIZE=8", "-DACKCONF_WANT_STDIO_LONG_LONG=0",
                          f"-DACKCONF_WANT_STDIO_FLOAT={floating}"]
                    + sanitizers + sizes + [
                        ROOT / "tests/inttypes/stdio64.c", ROOT / "tests/inttypes/native-printf.c",
                        ROOT / "lang/cem/libcc.ansi/core/printf/icompute.c", "-o", binary])
                run([binary], cwd=directory)
            binary = directory / "printf-lean-bounds"
            run(cc + ["-std=c99", "-g", "-O1", "-fno-builtin", "-DNATIVE_PRINTF",
                      "-DACKCONF_WANT_STDIO=1", "-D_EM_LLSIZE=0",
                      "-DACKCONF_WANT_STDIO_FLOAT=0"]
                + sanitizers + sizes + [
                    ROOT / "tests/inttypes/printf-lean-bounds.c",
                    ROOT / "tests/inttypes/native-printf.c", "-o", binary])
            run([binary], cwd=directory)
    print("ACK native integer printf field checks passed")


if __name__ == "__main__":
    main()
