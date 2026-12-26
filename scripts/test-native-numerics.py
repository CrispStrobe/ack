#!/usr/bin/env python3
"""Repeat native floating-arithmetic and integer-formatting audit checks.

These checks run repository implementations with the native C compiler.
The printf adapter uses the x86-64 Microsoft pointer-based va_list to match
ACK's pointer-based traversal; it is an algorithm check, not an ACK ABI
qualification. The separate target runtime suite remains required.
"""

import argparse
import os
from pathlib import Path
import platform
import shlex
import subprocess
import tempfile


PRINTF_HARNESS = r"""
#include <stdarg.h>
#include <string.h>
extern int (*_doprnt_put)(int);
extern int _vfprintf(const char *, va_list);
static char buf[256], *p;
static int put(int c) { *p++ = c; return 0; }
static __attribute__((ms_abi)) int format(const char *fmt, ...)
{
    va_list ap;
    int n;
    p = buf;
    _doprnt_put = put;
    __builtin_ms_va_start(ap, fmt);
    n = _vfprintf(fmt, ap);
    __builtin_ms_va_end(ap);
    *p = 0;
    return n;
}
int main(void)
{
    int failures = 0;
    long long n = -1;
    format("%#llo", 0ULL);
    if (strcmp(buf, "0")) failures |= 1;
    format("%#.3llo", 1ULL);
    if (strcmp(buf, "001")) failures |= 2;
    format("%#06llx", 0ULL);
    if (strcmp(buf, "000000")) failures |= 4;
    format("%lld", (-9223372036854775807LL - 1));
    if (strcmp(buf, "-9223372036854775808")) failures |= 8;
    format("1234567%lln", &n);
    if (n != 7) failures |= 16;
    return failures;
}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path,
                        default=Path(__file__).resolve().parents[1])
    parser.add_argument("--cflags", default="")
    parser.add_argument("--require-long-bits", type=int, choices=(32, 64))
    parser.add_argument("--no-sanitize", action="store_true")
    parser.add_argument("--arithmetic-only", action="store_true")
    args = parser.parse_args()
    root = args.source.resolve()
    build = root / ".obj"
    build.mkdir(exist_ok=True)
    cc = shlex.split(os.environ.get("CC", "cc"))
    flags = ["-std=c99", "-g", "-O1"] + shlex.split(args.cflags)
    if not args.no_sanitize:
        flags += ["-fsanitize=undefined", "-fno-sanitize-recover=all"]
    mode = "no sanitizer" if args.no_sanitize else "UBSan"
    with tempfile.TemporaryDirectory(prefix="numeric-native-", dir=build) as temp:
        temp = Path(temp)
        arithmetic = root / "modules/src/flt_arith"
        sources = sorted(p for p in arithmetic.glob("*.c")
                         if p.name not in {"test.c", "ieeetest.c"})
        exe = temp / "ieeetest"
        command = cc + flags + ["-I" + str(arithmetic), "-I" + str(root / "modules/h"),
                                str(arithmetic / "ieeetest.c")]
        command += [str(p) for p in sources] + ["-lm", "-o", str(exe)]
        subprocess.run(command, check=True)
        subprocess.run([str(exe), "200000", str(args.require_long_bits or 0)],
                       check=True, timeout=60)
        print(f"ACK native floating arithmetic: PASS ({mode})", flush=True)

        if args.arithmetic_only:
            return

        if platform.machine().lower() not in {"x86_64", "amd64"}:
            print("Native printf adapter not run: requires x86-64; use target runtime tests.")
            return
        include = temp / "include"
        include.mkdir()
        (include / "stdarg.h").write_text(
            "typedef __builtin_ms_va_list va_list;\n"
            "#define va_arg(ap,t) __builtin_va_arg(ap,t)\n")
        (include / "stdio.h").write_text(
            "#include <stddef.h>\n"
            "typedef struct __iobuf FILE;\n"  # doprnt.h names the stream type
            "extern char *_i_compute(unsigned long, int, char *, int);\n")
        harness = temp / "printf-harness.c"
        harness.write_text(PRINTF_HARNESS)
        printf = root / "lang/cem/libcc.ansi/core/printf"
        exe = temp / "printf-integer"
        command = cc + flags + [
            "-fno-builtin", "-DACKCONF_WANT_STDIO=1", "-DACKCONF_WANT_STDIO_FLOAT=0",
            "-DACKCONF_WANT_STDIO_LONG_LONG=1",
            "-D_EM_LLSIZE=8", "-D_EM_WSIZE=4", "-D_EM_PSIZE=4", "-I" + str(include),
            str(harness), str(printf / "doprnt.c"), str(printf / "icompute.c"),
            "-o", str(exe),
        ]
        subprocess.run(command, check=True)
        subprocess.run([str(exe)], check=True, timeout=30)
        print(f"ACK native printf integer algorithm: PASS (five checks, {mode})")


if __name__ == "__main__":
    main()
