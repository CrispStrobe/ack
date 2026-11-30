#!/usr/bin/env python3
"""Check decimal conversion against exact integer/rational arithmetic.

The oracle never converts a decimal string through a host floating type.
Use --cflags=-m32 --require-long-bits=32 to qualify a 32-bit host build.
"""

import argparse
from fractions import Fraction
import os
from pathlib import Path
import random
import re
import shlex
import subprocess
import sys
import tempfile


if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(0)


HARNESS = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "flt_arith.h"
int main(void)
{
    char line[65536];
    printf("long-bits %u\n", (unsigned)(sizeof(long) * 8));
    while (fgets(line, sizeof(line), stdin)) {
        flt_arith e;
        char *s, *end;
        int bits = (int)strtol(line, &s, 10);
        int emin = (int)strtol(s, &s, 10);
        int status;
        if (*s++ != '\t') return 2;
        end = strchr(s, '\n');
        if (!end) return 3;
        *end = 0;
        flt_status = FLT_OVFL; /* a prior operation must not taint parsing */
        flt_str2flt(s, &e);
        status = flt_status;
        if (!status) flt_rnd(&e, bits, emin);
        printf("%d %d %d %08lx%08lx\n", status, (int)e.flt_sign,
            (int)e.flt_exp, (unsigned long)e.flt_mantissa.flt_h_32,
            (unsigned long)e.flt_mantissa.flt_l_32);
    }
    return ferror(stdin) ? 4 : 0;
}
"""


ALLOCATION_SUPPORT = r"""
#include <stdio.h>
#include <stdlib.h>
#include <stddef.h>
static int fail_at, calls, live;
static void *decimal_test_calloc(size_t count, size_t size)
{
    void *p;
    if (++calls == fail_at) return NULL;
    p = calloc(count, size);
    if (p) live++;
    return p;
}
static void decimal_test_free(void *p)
{
    if (p) live--;
    free(p);
}
#define calloc decimal_test_calloc
#define free decimal_test_free
#include "flt_str2fl.c"
#undef calloc
#undef free
"""


ALLOCATION_HARNESS = ALLOCATION_SUPPORT + r"""
int main(void)
{
    flt_arith e;
    int attempt;
    for (attempt = 1; attempt <= 2; attempt++) {
        fail_at = attempt; calls = 0;
        flt_str2flt("18446744073709553665.0", &e);
        if (flt_status != FLT_NOMEM || live || e.m1 || e.m2) return attempt;
    }
    fail_at = 0; calls = 0;
    flt_str2flt("18446744073709553665.0", &e);
    if (flt_status || live || calls != 2) return 3;
    fail_at = 1; calls = 0;
    flt_str2flt("0e999999999999999999999999999999999", &e);
    if (flt_status || live || calls) return 4;
    puts("Decimal allocation controls: 4 passed");
    return 0;
}
"""


EM_ALLOCATION_HARNESS = ALLOCATION_SUPPORT + r"""
#define IEEEFLOAT
#define FL_MSL_AT_LOW_ADDRESS 0
#define FL_MSW_AT_LOW_ADDRESS 0
#define FL_MSB_AT_LOW_ADDRESS 0
#include "con_float"
int main(int argc, char **argv)
{
    char bytes[8];
    fail_at = argc > 1 ? atoi(argv[1]) : 1;
    float_cst("1.25", 8, bytes);
    return 99; /* a conversion workspace failure must never reach emission */
}
"""


DECIMAL = re.compile(r"\s*([+-]?)([0-9]*)(?:\.([0-9]*))?(?:[eE]([+-]?[0-9]+))?\s*\Z", re.ASCII)


def parse_exact(text):
    match = DECIMAL.fullmatch(text)
    if not match or not (match[2] or match[3]):
        return None
    fraction = match[3] or ""
    digits = (match[2] + fraction).lstrip("0")
    negative = int(match[1] == "-")
    if not digits:
        return negative, Fraction(0)
    exponent = int(match[4] or "0") - len(fraction)
    # Avoid constructing an enormous power for deliberately gigantic exponents.
    order = len(digits) + exponent - 1
    if order > 5000:
        return negative, "overflow"
    if order < -5000:
        return negative, "underflow"
    numerator = int(digits)
    value = (Fraction(numerator * 10**exponent) if exponent >= 0
             else Fraction(numerator, 10**-exponent))
    return negative, value


def floor_log2(numerator, denominator):
    exponent = numerator.bit_length() - denominator.bit_length()
    if exponent >= 0:
        if numerator < denominator << exponent:
            exponent -= 1
    elif numerator << -exponent < denominator:
        exponent -= 1
    return exponent


def reference(text, bits, emin):
    special = re.fullmatch(r"\s*([+-]?)(inf|nan)\s*", text, re.ASCII)
    if special:
        return (0, int(special[1] == "-"), -32768,
                1 << 62 if special[2] == "nan" else 0)
    parsed = parse_exact(text)
    if parsed is None:
        return (8, None, None, None)
    negative, value = parsed
    if value == "overflow":
        return (1, negative, -32768, 0)
    if value == "underflow":
        return (2, negative, 0, 0)
    if not value:
        return (0, negative, 0, 0)
    n, d = value.numerator, value.denominator
    exponent = floor_log2(n, d)
    if exponent >= 16384:
        return (1, negative, -32768, 0)
    if exponent <= -16384:
        return (2, negative, 0, 0)
    if bits == 64:
        unit = exponent - 63
    else:
        unit = max(exponent, emin) - bits + 1
    if unit < 0:
        n <<= -unit
    else:
        d <<= unit
    q, r = divmod(n, d)
    if bits == 64:
        q |= bool(r)  # 64-bit internal result rounds to odd, not to nearest.
    elif 2 * r > d or (2 * r == d and q & 1):
        q += 1
    if not q:
        return (0, negative, 0, 0)
    size = q.bit_length()
    exponent = unit + size - 1
    if exponent >= 16384:
        return (0, negative, -32768, 0)
    return (0, negative, exponent, q << (64 - size))


def decimal_of_dyadic(value):
    """Render a nonnegative rational whose denominator is a power of two."""
    assert value >= 0 and value.denominator & (value.denominator - 1) == 0
    places = value.denominator.bit_length() - 1
    if not places:
        return str(value.numerator) + ".0"
    digits = str(value.numerator * 5**places).rjust(places + 1, "0")
    return digits[:-places] + "." + digits[-places:]


def pow2(exponent):
    return Fraction(1 << exponent) if exponent >= 0 else Fraction(1, 1 << -exponent)


def cases():
    result = []

    def add(text, bits=53, emin=-1022):
        result.append((bits, emin, text))

    common = ["0", "-0.0", "+0e9999999999999999999999999", "0e-999999999999999999999",
              "1", "+.5", "1.", "  -1.25e+2  ", "0.1", "1.234567890123456789",
              "18446744073709553663.0", "18446744073709553664.0",
              "18446744073709553665.0", "18446744073709557759.0",
              "18446744073709557760.0", "18446744073709557761.0",
              "1e4931", "1e4932", "1e4933", "1e-4931", "1e-4932", "1e-4933",
              "1e2147483647", "1e2147483648", "1e-2147483648", "1e-2147483649",
              "1e9999999999999999999999999999999", "-1e9999999999999999999999999999999",
              "1e-9999999999999999999999999999999",
              "-1e-9999999999999999999999999999999",
              "inf", "+inf", "-inf", "nan", "+nan", "-nan", "  -nan  "]
    for bits, emin in [(24, -126), (53, -1022), (62, -16383), (64, -16383)]:
        for text in common:
            add(text, bits, emin)
        for exponent in ([-149, -148, -127, -126, -1, 0, 1, 63, 64, 126, 127]
                         if bits == 24 else
                         [-1074, -1073, -1023, -1022, -149, -126, -1, 0, 1, 63, 64, 1022, 1023]):
            # Both parity choices, a carry into the next binade, and a tail much
            # smaller than the internal 64-bit mantissa can retain directly.
            for mantissa in [1 << (bits - 1), (1 << (bits - 1)) + 1, (1 << bits) - 1]:
                midpoint = Fraction(2 * mantissa + 1, 2) * pow2(exponent - bits + 1)
                epsilon = pow2(exponent - bits - 90)
                for value in (midpoint - epsilon, midpoint, midpoint + epsilon):
                    text = decimal_of_dyadic(value)
                    add(text, bits, emin)
                    add("-" + text, bits, emin)
        # Half the smallest subnormal, and the normal/subnormal transition.
        quantum = pow2(emin - bits + 1)
        for midpoint in (quantum / 2, quantum * Fraction(3, 2),
                         pow2(emin) - quantum / 2):
            for delta in (-quantum / 2**100, Fraction(0), quantum / 2**100):
                text = decimal_of_dyadic(midpoint + delta)
                add(text, bits, emin)
                add("-" + text, bits, emin)

    for exponent in (-16385, -16384, -16383, 16382, 16383, 16384):
        add(decimal_of_dyadic(pow2(exponent)), 64, -16383)
        add("-" + decimal_of_dyadic(pow2(exponent)), 64, -16383)
    for exponent in (-16383, 16383):
        value = ((1 << 64) - 1) * pow2(exponent - 63)
        add(decimal_of_dyadic(value), 64, -16383)
    # Very long significands and decimal exponent cancellation.
    for count in (1000, 10000, 20000):
        add("1" + "0" * count + "1e-" + str(count + 1), 64, -16383)
        add("1" + "0" * count + "e-" + str(count), 53, -1022)
        add("0." + "0" * count + "1e" + str(count + 1), 53, -1022)
    rng = random.Random(0xDEC1A1)
    for i in range(1200):
        length = rng.choice((1, 8, 17, 19, 20, 38, 90, 200, 700))
        digits = str(rng.randrange(1, 10)) + "".join(str(rng.randrange(10)) for _ in range(length - 1))
        order = rng.randrange(-400, 400)
        text = ("-" if rng.randrange(2) else "") + digits + "e" + str(order - length + 1)
        for bits, emin in ((24, -126), (53, -1022), (64, -16383)):
            add(text, bits, emin)
    for text in ("", " ", "+", "-", ".", "+.", "e1", "1e", "1e+", "1e-",
                 "1..0", "1.2.3", "1e1e2", "1x", "1.0f", "NaN", "INF", "0x1p0",
                 "infinity", "nan(payload)", "-nanx", "+in", "nan 1",
                 "--1", "1 2", "1e999999999999999999x", "\xff", "1\xff"):
        add(text)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--cflags", default="")
    parser.add_argument("--require-long-bits", type=int, choices=(32, 64))
    parser.add_argument("--case", action="append", help="check only these decimal strings")
    parser.add_argument("--no-sanitize", action="store_true", help="for hosts without UBSan, such as MSYS2")
    args = parser.parse_args()
    root = args.source.resolve()
    build = root / ".obj"
    build.mkdir(exist_ok=True)
    arithmetic = root / "modules/src/flt_arith"
    fixtures = ([(bits, emin, text) for text in args.case
                 for bits, emin in ((24, -126), (53, -1022), (64, -16383))]
                if args.case else cases())
    with tempfile.TemporaryDirectory(prefix="decimal-exact-", dir=build) as directory:
        temp = Path(directory)
        harness = temp / "harness.c"
        harness.write_text(HARNESS)
        exe = temp / "decimal"
        sources = sorted(p for p in arithmetic.glob("*.c") if p.name not in {"test.c", "ieeetest.c"})
        cc = shlex.split(os.environ.get("CC", "cc"))
        common = cc + ["-std=c99", "-O1", "-g"]
        if not args.no_sanitize:
            common += ["-fsanitize=undefined", "-fno-sanitize-recover=all"]
        common += shlex.split(args.cflags)
        common += ["-I" + str(arithmetic), "-I" + str(root / "modules/h")]
        command = common + [str(harness)]
        command += [str(p) for p in sources] + ["-o", str(exe)]
        subprocess.run(command, check=True, timeout=60)
        data = "".join(f"{bits}\t{emin}\t{text}\n" for bits, emin, text in fixtures).encode("latin1")
        run = subprocess.run([str(exe)], input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
        if run.stderr:
            sys.stderr.write(run.stderr.decode("utf-8", "replace"))
        run.check_returncode()
        lines = run.stdout.decode("ascii").splitlines()
        long_bits = int(lines[0].split()[1])
        if args.require_long_bits and args.require_long_bits != long_bits:
            raise SystemExit(f"Expected a {args.require_long_bits}-bit long host; got {long_bits}")
        if len(lines) - 1 != len(fixtures):
            raise SystemExit(f"Incomplete result stream: {len(lines) - 1} of {len(fixtures)}")
        failures = 0
        for (bits, emin, text), line in zip(fixtures, lines[1:]):
            status, sign, exponent, mantissa = line.split()
            got = (int(status), int(sign), int(exponent), int(mantissa, 16))
            want = reference(text, bits, emin)
            if (got[0] != want[0]) or (want[0] != 8 and got != want):
                if failures < 12:
                    sample = text if len(text) < 100 else text[:80] + f"... ({len(text)} characters)"
                    print(f"FAIL p={bits} emin={emin} {sample!r}: expected {want}, got {got}")
                failures += 1
        if failures:
            raise SystemExit(f"Decimal exact oracle: {failures} failures in {len(fixtures)} cases ({long_bits}-bit long)")
        sanitizer = "no sanitizer" if args.no_sanitize else "UBSan"
        print(f"Decimal exact oracle: {len(fixtures)} cases passed ({long_bits}-bit long, {sanitizer})", flush=True)
        if not args.case:
            allocation = temp / "allocation.c"
            allocation.write_text(ALLOCATION_HARNESS)
            allocation_exe = temp / "allocation"
            command = common + [str(allocation)]
            command += [str(p) for p in sources if p.name != "flt_str2fl.c"]
            command += ["-o", str(allocation_exe)]
            subprocess.run(command, check=True, timeout=60)
            subprocess.run([str(allocation_exe)], check=True, timeout=30)
            em_allocation = temp / "em-allocation.c"
            em_allocation.write_text(EM_ALLOCATION_HARNESS)
            em_allocation_exe = temp / "em-allocation"
            command = common + ["-I" + str(root / "h"), str(em_allocation)]
            command += [str(p) for p in sources if p.name != "flt_str2fl.c"]
            command += ["-o", str(em_allocation_exe)]
            subprocess.run(command, check=True, timeout=60)
            for fail_at in (1, 2):
                run = subprocess.run([str(em_allocation_exe), str(fail_at)],
                                     capture_output=True, text=True, timeout=30)
                diagnostic = "not enough memory to convert floating point constant"
                if run.returncode != 1 or diagnostic not in run.stderr:
                    raise SystemExit(f"EM allocation failure {fail_at} was not diagnosed: "
                                     f"{run.returncode} {run.stdout!r} {run.stderr!r}")
            print("EM decimal allocation controls: 2 passed")


if __name__ == "__main__":
    main()
