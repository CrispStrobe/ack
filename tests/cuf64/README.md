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

`long-number-tokens.c` checks the C lexer's growing numeric buffer. A digit
after the former 256-byte limit distinguishes a halfway value from one that
rounds up in binary32 and binary64. The fixture also covers macro substitution,
line splices, exponent cancellation and long hexadecimal and octal spellings.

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
parser. It checks deterministic inputs/results at 24, 53, 62, and 64
mantissa bits, including both sides of exact halfway cases, up to 20,002
significant digits, exponent cancellation, malformed strings, enormous
exponent fields, target subnormals, signed zero, special interchange tokens,
and the internal exponent limits. The runner prints its exact case count. At 64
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
whitespace. It also accepts exactly `inf` and `nan`, with an optional sign,
for compiler/EM interchange. Incomplete exponents, trailing junk, hexadecimal
input, other special spellings, and NaN payload syntax give `FLT_NOFLT`.
These interchange tokens do not become new C source-number spellings.
The internal finite range remains limited to normalized exponents strictly
between -16384 and 16384. Underflow produces signed zero with `FLT_UNFL`;
overflow produces signed infinity with `FLT_OVFL`. Neither is represented by
a finite sentinel. Workspace grows with significant input length and conversion
work is quadratic. The C lexer grows its buffer for numeric tokens as needed.

The original decimal repair and its recorded case count are preserved in the
[2026-11-29 repair report](../../doc/REPAIRS-2026-11-29.md). The later
[IEEE repair](../../doc/IEEE-CONSTANTS-2026-11-30.md) extends special values and
zero signs without changing the finite round-to-odd contract. It does not
guarantee nearest rounding for a 64-bit target mantissa or qualify every
language's constant arithmetic. Modula-2 does not apply the C frontend's
target rounding pass.

## IEEE constants, signed zero, and comparisons

The C frontend represents infinity and quiet NaN explicitly. `<math.h>` supplies
float-typed `INFINITY` and `NAN` compiler constants, which support static
initialization for IEEE binary32/binary64 formats. Constant arithmetic retains
the sign of zero, including underflow, division, multiplication, and
widening/narrowing. Rounding occurs in the source type before conversion:
`(double)1.0e39f` is positive infinity; widening cannot recover its original
finite decimal value.

The compiler's canonical positive quiet NaNs have bits `0x7fc00000` and
`0x7ff8000000000000`. Negation may set their sign bit. Runtime hardware NaN
payloads are not promised to match the compiler's canonical representation.
Both zero signs compare equal. A NaN compares unequal to every value,
including itself, and all four ordered comparisons are false. A NaN is true
in a condition, while either zero sign is false.

`ieee-specials.c` is the target regression for this contract. It checks static
bit patterns, target overflow, casts, folding, and subsequent arithmetic;
volatile binary32/binary64 comparison matrices exercise both value and branch
contexts. Counted operands detect duplicate evaluation. Run it through the
[C runtime runner](../../scripts/check-c-runtime.sh) at default optimization
and `-O6` on linux386/linux68k. Fixture inclusion and a successful compilation
are not execution results: the [qualification record](../../doc/IEEE-CONSTANTS-2026-11-30.md#qualification)
identifies the exact verified revision and matrix.

Those two C platform routes opt into `-Vn1`, whose runtime helpers distinguish
unordered operands. Other frontends and targets retain the historical `cmf`
ABI. Shared `flt_arith` changes and EM emission alone do not qualify their
runtime comparisons. Floating-environment controls, signaling NaNs, payload
preservation, directed rounding, extra long-double precision, and complete
IEC 60559 conformance are outside this regression's scope.

### Native arithmetic, emission, and transport checks

```sh
python3 scripts/test-native-numerics.py --require-long-bits=64
python3 scripts/test-native-numerics.py --cflags="-m32 -msse2 -mfpmath=sse" --require-long-bits=32 --arithmetic-only
python3 scripts/test-ieee-emission.py --require-long-bits=64
python3 scripts/test-ieee-emission.py --cflags=-m32 --require-long-bits=32
python3 scripts/test-em-float-transport.py --ack-dir .obj/staging
```

The native arithmetic oracle now compares zero signs and special
classifications; it no longer discards negative-zero results or skips every
exceptional value. Deterministic exceptional cases accompany finite randomized
arithmetic. Tests run actual host processes; `--require-long-bits` verifies the
host `long` width. Use `--no-sanitize` only where UBSan is unavailable and record
that limitation. `--arithmetic-only` avoids the separate x86-64 printf adapter.

The host reference must evaluate `float` and `double` at their declared IEEE
precision (`FLT_EVAL_METHOD == 0`). On GCC x86-32, use the explicit SSE2 flags
above for this native test: its default x87 arithmetic can round first to a
64-bit significand and then to binary64, giving a one-ULP double-rounding error
even when the final variable is volatile. The process and `long` remain
32-bit. These options configure the host test oracle, not ACK's target output.
The test rejects excess-precision reference builds and includes exact-result
controls for the observed multiplication and division cases.

The emission test calls the shared `h/con_float` implementation and checks
independent expected bytes in all eight configured byte/word/long orders.
It covers both floating widths, signed special values, signed underflow,
midpoint neighbors, subnormal boundaries, target/internal overflow, malformed
strings, invalid sizes, and rejection by unsupported format adapters. The
IEEE path rounds to nearest, ties to even, before packing; this also protects
EM input that has not passed through the C constant folder.

The transport check uses the installed `em_encode` and `em_decode` programs.
Compact EM preserves its existing floating-argument tag; readable EM uses
explicitly signed tokens such as `+infF8`, `-nanF4`, and `-0.0F8`.
Bare `inf`, `nan`, `infF8`, and `nanF4` remain legal data labels. Tests include
round trips, malformed special spellings, and signed integer boundaries in
the compact decoder.

### Diagnostics and other consumers

The [frontend regression](../frontend/check.py) accepts and executes static
floating specials, and requires diagnostics for nonfinite integer casts,
non-IEEE `-Vm` special values, and unsupported special widths. Unevaluated
`sizeof` and discarded constant branches do not require an integer result.

Modula-2 callers now handle invalid conversion/arithmetic status and unordered
constant comparisons explicitly. The
[Modula-2 guard runner](../../scripts/test-m2-specials.py) checks their
diagnostics. This prevents new shared-library results from becoming silent
integer zero or incorrectly ordered constants; it is not general Modula-2
IEEE arithmetic or runtime qualification.

PDP floating emission rejects IEEE specials and canonicalizes zero to its
supported positive encoding; its historical finite rounding remains separate.
The unspecified host-format fallback rejects malformed input and nonfinite
values and continues to use host `strtod` for finite input. Neither adapter
inherits the IEEE emission guarantee merely because `flt_arith` can represent
infinity and NaN.
