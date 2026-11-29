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

## Open decimal rounding defect

`decimal-rounding.c` is a **known failing diagnostic**, excluded from the
passing suite until the decimal conversion algorithm is repaired. Do not
interpret its exclusion as a correctness pass.

The decimal constant `18446744073709553665.0` is exactly `2^64 + 2049`.
Adjacent binary64 numbers here are 4096 apart. The correctly rounded value
is `2^64 + 4096`, whose bits are `0x43f0000000000001`. A native audit of
`flt_str2flt()` followed by `flt_rnd(..., 53, -1022)` instead produces
`0x43f0000000000000`, one ULP too low. The prior large-literal repair
prevents accumulator wrap but does not establish correct rounding of long
decimal strings near a binary midpoint.

After building ACK with the Linux platforms, reproduce the target-facing
case from the repository root:

```sh
export ACKDIR="$PWD/.obj/staging"
"$ACKDIR/bin/ack" -ansi -mlinux386 -o .obj/decimal-rounding tests/cuf64/decimal-rounding.c
timeout 30s qemu-i386 .obj/decimal-rounding
```

Exit 1 demonstrates this defect; exit 0 is the desired result. A complete
repair should cover both sides of exact halfway cases, long mantissas,
decimal exponents, subnormals, and overflow on 32-bit and 64-bit hosts,
using an exact reference. Preserve this diagnostic in the required runtime
suite once the repair lands.
