#!/usr/bin/env python3
"""Check shared EM floating emission against exact IEEE byte patterns.

The expected bits are independent constants, including decimal midpoint
neighbors and subnormal boundaries. All eight target byte/word/long orders
are checked on the native host; this is not target execution qualification.
"""

import argparse
import itertools
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile


if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(0)


HARNESS = r"""
#include <stdio.h>
#include <stdlib.h>
#include "con_float"
int main(int argc, char **argv)
{
    char buf[8] = {0};
    int i, size, status;
    if (argc != 3) return 99;
    size = atoi(argv[1]);
    status = float_cst(argv[2], size, buf);
    printf("%u %d ", (unsigned)(sizeof(long) * 8), status);
    for (i = 0; i < size && i < 8; ++i)
        printf("%02x", (unsigned char)buf[i]);
    putchar('\n');
    return 0;
}
"""


# (size, decimal/interchange string, expected big-endian bits, return status)
CASES = [
    (4, "0.0", "00000000", 0),
    (4, "-0.0", "80000000", 0),
    (4, "+inf", "7f800000", 0),
    (4, "-inf", "ff800000", 0),
    (4, "nan", "7fc00000", 0),
    (4, "-nan", "ffc00000", 0),
    (4, "1.5", "3fc00000", 0),
    (4, "-1.5", "bfc00000", 0),
    (4, "1.000000059604644775390625", "3f800000", 0),
    (4, "1.000000059604644775390626", "3f800001", 0),
    (4, "1.000000178813934326171875", "3f800002", 0),
    (4, "1.4012984643248170709237295832899161312802619418765e-45", "00000001", 0),
    (4, "7.0064923216240853546186479164495806564013097093826e-46", "00000001", 0),
    (4, "7.0064923216240853546186479164495806564013097093825e-46", "00000000", 0),
    (4, "-7.0064923216240853546186479164495806564013097093825e-46", "80000000", 0),
    (4, "1.1754942807573642917278829910357665133228589927589904276829631184250030649651730385585324256680905818939208984375e-38", "00800000", 0),
    (4, "3.40282346638528859811704183484516925440e38", "7f7fffff", 0),
    (4, "3.40282356779733661637539395458142568448e38", "7f800000", 2),
    (4, "-1e99999", "ff800000", 2),
    (4, "-1e-99999", "80000000", 0),
    (8, "0", "0000000000000000", 0),
    (8, "-0e99999", "8000000000000000", 0),
    (8, "inf", "7ff0000000000000", 0),
    (8, " -inf ", "fff0000000000000", 0),
    (8, "+nan", "7ff8000000000000", 0),
    (8, "-nan", "fff8000000000000", 0),
    (8, "1.5", "3ff8000000000000", 0),
    (8, "18446744073709553665.0", "43f0000000000001", 0),
    (8, "1.00000000000000011102230246251565404236316680908203125", "3ff0000000000000", 0),
    (8, "1.00000000000000011102230246251565404236316680908203126", "3ff0000000000001", 0),
    (8, "4.9406564584124654417656879286822137236505980261432e-324", "0000000000000001", 0),
    (8, "2.4703282292062327208828439643411068618252990130717e-324", "0000000000000001", 0),
    (8, "2.4703282292062327208828439643411068618252990130716e-324", "0000000000000000", 0),
    (8, "-2.4703282292062327208828439643411068618252990130716e-324", "8000000000000000", 0),
    (8, "1.797693134862315708145274237317043567981e308", "7fefffffffffffff", 0),
    (8, "1e309", "7ff0000000000000", 2),
    (8, "-1e99999", "fff0000000000000", 2),
    (8, "-1e-99999", "8000000000000000", 0),
]

# A finite internal input can carry into infinity while rounding. The emitter
# must retain overflow status as well as the infinity bits in that case.
for _width, _infinity in ((4, "7f800000"), (8, "7ff0000000000000")):
    CASES.append((_width, str((1 << 16384) - (1 << 16330)) + ".0", _infinity, 2))


def ordered(hexadecimal, order):
    data = bytes.fromhex(hexadecimal)
    long_order, word_order, byte_order = order
    if not byte_order:
        data = b"".join(data[i:i + 2][::-1] for i in range(0, len(data), 2))
    if not word_order:
        data = b"".join(data[i + 2:i + 4] + data[i:i + 2]
                        for i in range(0, len(data), 4))
    if len(data) == 8 and not long_order:
        data = data[4:] + data[:4]
    return data.hex()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--cflags", default="")
    parser.add_argument("--require-long-bits", type=int, choices=(32, 64))
    parser.add_argument("--no-sanitize", action="store_true")
    args = parser.parse_args()
    root = args.source.resolve()
    build = Path(__file__).resolve().parents[1] / ".obj"
    build.mkdir(exist_ok=True)
    cc = shlex.split(os.environ.get("CC", "cc"))
    flags = ["-std=c99", "-O1", "-g"] + shlex.split(args.cflags)
    if not args.no_sanitize:
        flags += ["-fsanitize=undefined", "-fno-sanitize-recover=all"]
    arithmetic = root / "modules/src/flt_arith"
    includes = ["-I" + str(arithmetic), "-I" + str(root / "modules/h"),
                "-I" + str(root / "h")]
    sources = sorted(p for p in arithmetic.glob("*.c")
                     if p.name not in {"test.c", "ieeetest.c"})
    failures = []
    checked = 0
    with tempfile.TemporaryDirectory(prefix="ieee-emission-", dir=build) as name:
        temp = Path(name)
        harness = temp / "harness.c"
        harness.write_text(HARNESS)
        objects = []
        for source in sources:
            obj = temp / (source.stem + ".o")
            subprocess.run(cc + flags + includes + ["-c", str(source), "-o", str(obj)],
                           check=True, timeout=60)
            objects.append(str(obj))

        def compile_variant(name, defines, shared=True):
            executable = temp / (name + (".exe" if os.name == "nt" else ""))
            subprocess.run(cc + flags + includes + defines + [str(harness)]
                           + (objects if shared else []) + ["-o", str(executable)],
                           check=True, timeout=60)
            return executable

        def run(executable, size, text):
            return subprocess.run([str(executable), str(size), text], text=True,
                                  capture_output=True, timeout=10)

        for order in itertools.product((0, 1), repeat=3):
            executable = compile_variant("ieee-" + "".join(map(str, order)), [
                "-DIEEEFLOAT", "-DFL_MSL_AT_LOW_ADDRESS=" + str(order[0]),
                "-DFL_MSW_AT_LOW_ADDRESS=" + str(order[1]),
                "-DFL_MSB_AT_LOW_ADDRESS=" + str(order[2])])
            for size, text, hexadecimal, status in CASES:
                result = run(executable, size, text)
                checked += 1
                fields = result.stdout.split()
                want = [str(status), ordered(hexadecimal, order)]
                if (result.returncode or len(fields) != 3 or fields[1:] != want
                        or (args.require_long_bits and fields[0] != str(args.require_long_bits))):
                    failures.append(f"IEEE {order} size={size} {text!r}: "
                                    f"got {result.stdout.strip()!r}, status {result.returncode}; want {want}")
            for invalid in ("", "+", "1e", "infjunk", "nan(payload)", "1.0f", "INF", "NAN"):
                result = run(executable, 8, invalid)
                checked += 1
                if result.returncode == 0 or "invalid floating point constant" not in result.stderr:
                    failures.append(f"IEEE {order} did not diagnose invalid input {invalid!r}")
            result = run(executable, 3, "1.0")
            checked += 1
            if result.returncode or result.stdout.split()[1] != "1":
                failures.append(f"IEEE {order} did not reject invalid size")

        for kind, defines, shared in (("pdp", ["-DPDPFLOAT"], True), ("host", [], False)):
            executable = compile_variant(kind, defines, shared)
            for text in ("inf", "-inf", "nan", "-nan"):
                for size in (4, 8):
                    result = run(executable, size, text)
                    checked += 1
                    if result.returncode == 0 or "not supported by target floating point format" not in result.stderr:
                        failures.append(f"{kind} size={size} did not reject {text!r}")
            for text in ("", "+", "1junk", "1e"):
                result = run(executable, 8, text)
                checked += 1
                if result.returncode == 0 or "invalid floating point constant" not in result.stderr:
                    failures.append(f"{kind} did not diagnose invalid input {text!r}")
            result = run(executable, 8, "1e99999")
            checked += 1
            if result.returncode == 0 or "not supported by target floating point format" not in result.stderr:
                failures.append(f"{kind} emitted an unrepresentable overflow")
            if kind == "pdp":
                for size in (4, 8):
                    for text in ("0", "-0", "-1e-99999"):
                        result = run(executable, size, text)
                        checked += 1
                        if result.returncode or result.stdout.split()[1:] != ["0", "00" * size]:
                            failures.append(f"PDP size={size} emitted reserved zero for {text!r}")
                result = run(executable, 4, "1.0")
                checked += 1
                if result.returncode or result.stdout.split()[1:] != ["0", "80400000"]:
                    failures.append("PDP finite 1.0 changed")
                for size in (4, 8):
                    for text in ("-1e-100", "7.346839692639296924804603357639035486e-40"):
                        result = run(executable, size, text)
                        checked += 1
                        if result.returncode or result.stdout.split()[1:] != ["0", "00" * size]:
                            failures.append("PDP finite target underflow did not become positive zero")
    if failures:
        for failure in failures[:16]:
            print("FAIL:", failure)
        raise SystemExit(f"IEEE emission: {len(failures)} of {checked} checks failed")
    print(f"IEEE emission: {checked} checks passed (8 byte orders, malformed input, unsupported formats)"
          + (" (no sanitizer)" if args.no_sanitize else " (UBSan)"))


if __name__ == "__main__":
    main()
