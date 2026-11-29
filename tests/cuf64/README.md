# Numeric regression scope

`cuf64.c` is a passing regression suite for the i386 and m68020 Linux
platforms. It tests selected unsigned 64-bit conversions, both floating
widths, the zero-shift interval `[2^52, 2^53)`, and unsigned 32-bit boundaries.
Use the repository's C runtime runner to execute it at the recorded
optimization levels with a process timeout. Compilation alone cannot catch
the old i386 shift-counter hang or a wrong result width on the runtime stack.

`../printf/printf-ll.c` separately tests 64-bit formatting, `%lln`, alternate
octal precision, and hexadecimal zero padding. Neither fixture establishes
general C99 conformance or support for these operations on every ACK target.

## Decimal input rounding

`decimal-rounding.c` is a required passing runtime fixture. Its 26 binary64
constants, 18 binary32 constants, and two separate literal-expression checks
cover even and odd halfway cases, long significant tails, negative values,
decimal exponent scaling, subnormals, the normal/subnormal transition, and
large finite values. Compare emitted bit patterns on linux386/linux68k at
default optimization and `-O6`; compilation alone is insufficient.

The decimal constant `18446744073709553665.0` is exactly `2^64 + 2049`.
Adjacent binary64 numbers here are 4096 apart. The correctly rounded value
is `2^64 + 4096`, whose bits are `0x43f0000000000001`. A native audit of
`flt_str2flt()` followed by `flt_rnd(..., 53, -1022)` previously produced
`0x43f0000000000000`, one ULP too low. Dropping input digits before exponent
scaling had lost which side of the midpoint the value occupied. Adding a
sticky bit after that approximation could not recover the information.

The parser now retains an exact integer numerator and denominator until it
has extracted all 64 internal binary mantissa bits. A nonzero remainder sets
the lowest bit (round to odd). The subsequent target-precision rounding is
then correct for precisions up to 62 bits, including binary32 and binary64.
No host floating conversion or host-width `long` accumulator is involved.

After building ACK with the Linux platforms, reproduce the target-facing
case from the repository root:

```sh
export ACKDIR="$PWD/.obj/staging"
"$ACKDIR/bin/ack" -ansi -mlinux386 -o .obj/decimal-rounding tests/cuf64/decimal-rounding.c
timeout 30s qemu-i386 .obj/decimal-rounding
```

Exit 0 is the passing result; a nonzero exit identifies a failed bit-pattern
case. The original failure is the first static-data case and also appears as
a separate expression near the end of the fixture.

### Exact native oracle and scope

```sh
python3 scripts/test-decimal-conversion.py --require-long-bits=64
python3 scripts/test-decimal-conversion.py --cflags=-m32 --require-long-bits=32
```

The second command needs a compiler and runtime able to build and execute
32-bit host programs. The script does not substitute a simulated type width
for that qualification. On hosts without UBSan, use `--no-sanitize` and record
that limitation with the result.

The oracle uses Python integer/rational arithmetic, never a host floating
parser. It checks 4,692 deterministic inputs/results at 24, 53, 62, and 64
mantissa bits, including both sides of exact halfway cases, up to 20,002
significant digits, exponent cancellation, malformed strings, enormous
exponent fields, target subnormals, and the internal exponent limits. At 64
bits it checks the round-to-odd representation directly. Four allocation
controls check both workspace failures, cleanup, recovery, and zero without
workspace allocation. Two additional controls require a bounded diagnostic
failure in the shared EM emission adapter when either allocation fails.

The production caller inventory, including shared include templates, is:

| Call site | Allocation failure behavior |
| --- | --- |
| `lang/cem/cemcom.ansi/expr.c` | Fatal C frontend diagnostic |
| `lang/m2/comp/LLlex.c` | Fatal Modula-2 lexer diagnostic |
| `lang/m2/comp/LLmessage.c` | Fatal Modula-2 recovery diagnostic; its zero token normally allocates nothing |
| `h/con_float` | Fatal diagnostic before writing result bytes, shared by code generators, expanders, assemblers, and the historical interpreter adapter |

The remaining calls are the historical, unregistered
`modules/src/flt_arith/test.c` comparison program and the explicit oracle and
fault-injection harnesses. This inventory comes from a repository-wide search
for `flt_str2flt`, including headers and include templates, rather than only
the language source directories.

The parser accepts a complete decimal string with optional leading/trailing
whitespace. Incomplete exponents, trailing junk, hexadecimal input, `nan`,
and `inf` give `FLT_NOFLT`. Its internal range is still limited to normalized
exponents strictly between -16384 and 16384; underflow produces zero and
overflow produces the existing finite sentinel, not IEEE infinity. Workspace
grows with the significant input length and conversion work is quadratic;
the language frontends impose their own numeric-token length limits.

This repair does not add static IEEE special values, guarantee nearest
rounding for a 64-bit target mantissa, change the inherited zero-sign behavior,
or qualify every language's constant arithmetic. Modula-2 arithmetic does not
apply the C frontend's target rounding pass. Those remain separate scopes.
