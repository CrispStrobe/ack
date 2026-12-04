#!/usr/bin/env python3
"""Exercise the actual em_ass wide-decimal parser with a Python integer oracle.

This isolates malformed compact strings (including embedded NUL), which a
readable-EM lexer may reject before reaching em_ass. It complements complete
encode/assemble/load/run tests; it does not qualify an EM image or interpreter.

python3 tests/wide-integers/initializer-unit.py --output .obj/em64-parser
python3 tests/wide-integers/initializer-unit.py --cflags=-m32 \
    --require-long-bits 32 --output .obj/em64-parser32
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import shlex
import subprocess

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "util/ass/assci.c"

PREAMBLE = r"""
#include <stdint.h>
#include <inttypes.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define DATA_ICON 6
#define DATA_UCON 7
static char string[4096];
static int strlngth;
static int errors;
static void error(const char* format, ...)
{
    (void)format;
    errors++;
}
"""

MAIN = r"""
static int hex_digit(char c)
{
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    return -1;
}

int main(int argc, char** argv)
{
    uint64_t value = UINT64_C(0x123456789abcdef0);
    size_t i, length;
    bool accepted;
    int header;

    if (argc == 2 && strcmp(argv[1], "--host-width") == 0)
    {
        printf("%u\n", (unsigned)(sizeof(long) * 8));
        return 0;
    }
    if (argc != 3 || (strcmp(argv[1], "I") && strcmp(argv[1], "U")))
        return 2;
    header = argv[1][0] == 'I' ? DATA_ICON : DATA_UCON;
    length = strlen(argv[2]);
    if (length % 2 || length / 2 > sizeof(string))
        return 2;
    for (i = 0; i < length; i += 2)
    {
        int high = hex_digit(argv[2][i]);
        int low = hex_digit(argv[2][i + 1]);
        if (high < 0 || low < 0) return 2;
        string[i / 2] = (char)((high << 4) | low);
    }
    strlngth = (int)(length / 2);
    accepted = parse_wide_initializer(header, &value);
    if (accepted)
    {
        if (errors) return 3;
        printf("accepted:%016" PRIx64 "\n", value);
    }
    else
    {
        /* Rejected input must not expose a partially parsed result. */
        if (errors != 1 || value != UINT64_C(0x123456789abcdef0))
            return 3;
        puts("rejected");
    }
    return 0;
}
"""


def cases():
    result = []
    mask = (1 << 64) - 1

    def valid(kind, value, spelling=None):
        data = str(value).encode("ascii") if spelling is None else spelling
        result.append((kind, data, "accepted:%016x\n" % (value & mask)))

    def invalid(kind, data):
        result.append((kind, data, "rejected\n"))

    for value in (-(1 << 63), -(1 << 63) + 1, -(1 << 53) - 1,
                  -(1 << 53), -(1 << 32), -1, 0, 1, (1 << 31) - 1,
                  1 << 31, (1 << 32) - 1, 1 << 32, (1 << 53) - 1,
                  1 << 53, (1 << 53) + 1, (1 << 63) - 2, (1 << 63) - 1):
        valid("I", value)
    for value in (0, 1, (1 << 31) - 1, 1 << 31, (1 << 32) - 1,
                  1 << 32, (1 << 53) - 1, 1 << 53, (1 << 53) + 1,
                  (1 << 63) - 1, 1 << 63, (1 << 63) + 1,
                  (1 << 64) - 2, (1 << 64) - 1):
        valid("U", value)
    valid("I", 0, b"-0")
    valid("I", -1, b"-0001")
    valid("I", 0, b"0" * 4096)
    valid("U", 1, b"0" * 4095 + b"1")
    for kind in ("I", "U"):
        valid(kind, 0, b"+0000")
        valid(kind, 9007199254740993, b"+009007199254740993")
        for data in (b"", b"+", b"-", b"--1", b"+-1", b"++1",
                     b"1x", b"1\x00x", b"\x000", b"0x01", b"1e3",
                     b" 1", b"1 ", b"1\t", b"1\n", b"1.0", b"\xff",
                     "\u0661".encode("utf-8"), b"0" * 100 + b"x"):
            invalid(kind, data)
    for value in (1 << 63, -(1 << 63) - 1, 1 << 64, -(1 << 64), 10 ** 70):
        invalid("I", str(value).encode("ascii"))
    for data in (b"-0", b"-1", b"-9223372036854775808",
                 b"18446744073709551616", str(10 ** 70).encode("ascii")):
        invalid("U", data)

    rng = random.Random(0x454D3634)
    for unused in range(128):
        bits = rng.getrandbits(64)
        valid("U", bits)
        valid("I", bits if bits < (1 << 63) else bits - (1 << 64))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cc", default=os.environ.get("CC", "cc"))
    parser.add_argument("--cflags", default="")
    parser.add_argument("--require-long-bits", type=int, choices=(32, 64))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    source = SOURCE.read_text()
    start = source.index("static bool parse_wide_initializer(")
    end = source.index("\nstatic void extvcon(int header)", start)
    body = source[start:end]
    harness = PREAMBLE + "\n" + body + "\n" + MAIN
    c_source = output / "initializer-parser.c"
    executable = output / ("initializer-parser.exe" if os.name == "nt" else "initializer-parser")
    c_source.write_text(harness)
    command = (shlex.split(args.cc) + shlex.split(args.cflags)
               + ["-std=c99", "-Wall", "-Wextra", "-Werror", "-O2",
                  str(c_source), "-o", str(executable)])
    build = subprocess.run(command, capture_output=True, timeout=120)
    report = {
        "schemaVersion": 1,
        "scope": "actual em_ass wide-decimal parser; no image/runtime claim",
        "source": "util/ass/assci.c",
        "sourceSha256": hashlib.sha256(source.encode()).hexdigest(),
        "harnessSha256": hashlib.sha256(harness.encode()).hexdigest(),
        "build": {"command": command, "status": build.returncode,
                  "stdout": build.stdout.decode(errors="replace"),
                  "stderr": build.stderr.decode(errors="replace")},
        "cases": [],
    }
    passed = build.returncode == 0
    if passed:
        width = subprocess.run([str(executable), "--host-width"], capture_output=True,
                               text=True, timeout=10)
        report["hostLongBits"] = int(width.stdout) if width.returncode == 0 else None
        report["hostWidthMatches"] = (width.returncode == 0 and
                                     (args.require_long_bits is None or
                                      report["hostLongBits"] == args.require_long_bits))
        passed = report["hostWidthMatches"]
        for kind, data, expected in cases():
            run = subprocess.run([str(executable), kind, data.hex()],
                                 capture_output=True, text=True, timeout=10)
            ok = run.returncode == 0 and run.stdout == expected and not run.stderr
            report["cases"].append({"kind": kind, "inputHex": data.hex(),
                                    "expected": expected, "stdout": run.stdout,
                                    "stderr": run.stderr, "status": run.returncode,
                                    "pass": ok})
            passed = passed and ok
    report["pass"] = passed
    report_path = output / "qualification.json"
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print("%s: %d parser cases; host long %s bits; %s" %
          ("PASS" if passed else "FAIL", len(report["cases"]),
           report.get("hostLongBits", "unbuilt"), report_path))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
