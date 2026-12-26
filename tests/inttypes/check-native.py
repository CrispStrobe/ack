#!/usr/bin/env python3
"""Check ACK integer headers and the actual scanf parser on the host."""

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
        # Captured fixture failures must retain their case IDs and sanitizer
        # diagnostics in CI logs, including output produced before a timeout.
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
    args = parser.parse_args()
    cc = shlex.split(os.environ.get("CC", "cc")) + shlex.split(args.cflags)
    build = ROOT / ".obj"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="inttypes-native-", dir=build) as directory:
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
        print(f"Native scanner ABI: int={word}, long={long_}, pointer={pointer} bytes",
              flush=True)
        sizes = [f"-D_EM_WSIZE={word}", f"-D_EM_LSIZE={long_}",
                 f"-D_EM_PSIZE={pointer}"]
        sanitizers = ([] if args.no_sanitize else
                      ["-fsanitize=address,undefined", "-fno-sanitize-recover=all"])
        renames = ["-D" + name + "=ack_test_" + name
                   for name in ("strtol", "strtoul", "strtoll", "strtoull")]
        libc = ROOT / "lang/cem/libcc.ansi"
        decimal = directory / "ext_comp.o"
        run(cc + ["-std=c99", "-g", "-O1", "-fno-builtin",
                  "-idirafter", libc / "headers",
                  "-idirafter", ROOT / "plat/linux/include"]
            + sanitizers + [libc / "core/stdlib/ext_comp.c", "-c", "-o", decimal])
        for longlong in (8, 0):
            for floating in (0, 1):
                fixtures = [
                    ("inttypes/scanf", "ACK integer scanf regressions ok\n"),
                    ("inttypes/scanf-fields", "ACK integer scanf fields: "
                     + str(1324 if longlong else 1288) + " checks passed\n"),
                ]
                if floating:
                    fixtures.append(("cuf64/scanf-decimal", ""))
                for fixture, expected in fixtures:
                    binary = directory / f"{Path(fixture).name}-ll{longlong}-float{floating}"
                    run(cc + ["-std=c99", "-g", "-O1", "-fno-builtin", "-DNATIVE_SCANF",
                              "-DACKCONF_WANT_STDIO=1", "-DACKCONF_WANT_STDIO_LONG_LONG=1",
                              f"-D_EM_LLSIZE={longlong}",
                              f"-DACKCONF_WANT_STDIO_FLOAT={floating}"]
                        + sanitizers + sizes + renames + [
                            ROOT / f"tests/{fixture}.c",
                            ROOT / "tests/inttypes/native-scanf.c",
                            libc / "core/scanf/doscan.c",
                            libc / "core/stdlib/strtol.c"]
                        + ([decimal, "-lm"] if floating else []) + ["-o", binary])
                    # FILE fixtures run in this private directory; no /tmp is
                    # required. LeakSanitizer is unavailable in some runners.
                    result = run([binary], cwd=directory, capture_output=True, text=True,
                                 env=dict(os.environ, ASAN_OPTIONS="detect_leaks=0"))
                    print(result.stdout, end="", flush=True)
                    if result.stdout != expected or result.stderr:
                        raise RuntimeError(f"unexpected {fixture} output: {result!r}")

        for word, long_, pointer, longlong in ((4, 4, 4, 8), (2, 4, 2, 0), (4, 8, 4, 0)):
            run(cc + ["-std=c99", "-pedantic-errors", "-fsyntax-only",
                      "-D_EM_WSIZE=" + str(word), "-D_EM_LSIZE=" + str(long_),
                      "-D_EM_PSIZE=" + str(pointer), "-D_EM_LLSIZE=" + str(longlong),
                      "-I" + str(ROOT / "lang/cem/libcc.ansi/headers"),
                      ROOT / "tests/inttypes/limits.c"])
    print("ACK integer header configurations and native scanf checks passed")


if __name__ == "__main__":
    main()
