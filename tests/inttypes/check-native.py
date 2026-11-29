#!/usr/bin/env python3
"""Check ACK integer headers and the actual scanf parser on the host."""

import os
from pathlib import Path
import shlex
import struct
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]


def run(command, **kwargs):
    print("+ " + shlex.join(map(str, command)), flush=True)
    subprocess.run(list(map(str, command)), check=True, timeout=60, **kwargs)


def main():
    cc = shlex.split(os.environ.get("CC", "cc"))
    with tempfile.TemporaryDirectory(prefix="ack-inttypes-") as directory:
        binary = Path(directory) / "scanf"
        sizes = ["-D_EM_WSIZE=" + str(struct.calcsize("i")),
                 "-D_EM_LSIZE=" + str(struct.calcsize("l")),
                 "-D_EM_PSIZE=" + str(struct.calcsize("P")), "-D_EM_LLSIZE=8"]
        run(cc + ["-std=c99", "-g", "-O1", "-fsanitize=address,undefined",
                  "-fno-sanitize-recover=all", "-DNATIVE_SCANF", "-DACKCONF_WANT_STDIO=1",
                  "-DACKCONF_WANT_STDIO_FLOAT=0"] + sizes + [
                      ROOT / "tests/inttypes/scanf.c", ROOT / "tests/inttypes/native-scanf.c",
                      ROOT / "lang/cem/libcc.ansi/core/scanf/doscan.c", "-o", binary])
        # This regression concerns bounds/undefined behavior. LeakSanitizer is
        # unavailable in some ptraced runners, and this scanner allocates nothing.
        run([binary], env=dict(os.environ, ASAN_OPTIONS="detect_leaks=0"))

        for word, long_, pointer, longlong in ((4, 4, 4, 8), (2, 4, 2, 0), (4, 8, 4, 0)):
            run(cc + ["-std=c99", "-pedantic-errors", "-fsyntax-only",
                      "-D_EM_WSIZE=" + str(word), "-D_EM_LSIZE=" + str(long_),
                      "-D_EM_PSIZE=" + str(pointer), "-D_EM_LLSIZE=" + str(longlong),
                      "-I" + str(ROOT / "lang/cem/libcc.ansi/headers"),
                      ROOT / "tests/inttypes/limits.c"])
    print("ACK integer header configurations and native scanf checks passed")


if __name__ == "__main__":
    main()
