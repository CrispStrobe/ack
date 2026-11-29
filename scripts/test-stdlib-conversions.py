#!/usr/bin/env python3
"""Run ACK's integer parsing code with host headers and boundary fixtures.

This validates the parsing algorithms independently of a target ACK build.
Target headers, integer widths and calling conventions still require the
linux386/linux68k runtime matrix. Set CC to choose a native C compiler.
"""

import os
from pathlib import Path
import shlex
import subprocess
import tempfile


def main():
    root = Path(__file__).resolve().parents[1]
    sources = ["strtol.c", "inttypes.c", "labs.c", "ldiv.c"]
    names = ["strtol", "strtoul", "strtoll", "strtoull", "strtoimax",
             "strtoumax", "labs", "llabs", "ldiv", "lldiv", "imaxabs", "imaxdiv"]
    build = root / ".obj"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="stdlib-conversions-", dir=build) as temp:
        exe = Path(temp) / "test"
        command = shlex.split(os.environ.get("CC", "cc")) + [
            "-std=c99", "-O1", "-g", "-fno-builtin", "-fsanitize=undefined",
            "-fno-sanitize-recover=all", "-D_EM_LLSIZE=8", "-D_EM_LSIZE=4",
        ]
        command += ["-D" + name + "=ack_audit_" + name for name in names]
        command += [str(root / "tests/inttypes/conversions.c")]
        command += [str(root / "lang/cem/libcc.ansi/core/stdlib" / name) for name in sources]
        command += ["-o", str(exe)]
        subprocess.run(command, check=True)
        subprocess.run([str(exe)], check=True, timeout=30)
    print("ACK integer conversion boundaries: PASS (native algorithms, UBSan)")


if __name__ == "__main__":
    main()
