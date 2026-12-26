# Integer stdio checks

## C coverage

| Target or host | Existing coverage |
| --- | --- |
| Linux i386 and m68k | [C runtime suite](../../scripts/check-c-runtime.sh) runs the [scanner](../../doc/SCANF-INTEGER-FIELDS-2026-11-30.md) and [formatter](../../doc/INTEGER-PRINTF-2026-11-30.md) field tests at default optimization and `-O6`. |
| MS-DOS 8086 and CP/M | The same suite compiles both field tests for 16-bit targets without `long long`. These checks stop at object files. |
| Linux ARM | [ARM smoke case](../../mach/arm/tests/exact64-stdio.c) checks casts, decimal and hex conversions, and `%lln`. The round-trip test below exercises the independent stdio switches on an ABI with eight-byte `long long`. |
| Win32 | [Target fixture](../win32/target-only/exact64-stdio.c) covers extrema, 2^53+1 and mixed hexadecimal arguments. |
| macOS AArch64 subset | [Console fixture](../wide-model/w5/console-long-long.c) checks mixed conversions in the bounded W5 runtime. |
| Host compiler | [Scanner](check-native.py) and [formatter](check-printf-native.py) compile ACK sources with host variadic arguments and optional sanitizers. |

## Linux ARM round trips

With `plat/linuxarm/+all` and the common tools staged, run

```sh
python3 tests/inttypes/check-stdio64.py --staging .obj/staging
```

The default runner is `qemu-arm`. Use `--runner` for another command.
At each optimization level the test first links against the installed
library. It then builds the formatter and scanner from source for all four
combinations of `ACKCONF_WANT_STDIO_FLOAT` and
`ACKCONF_WANT_STDIO_LONG_LONG`. It includes the public wrappers in
those builds so the callers and callees use the same ARM calling
convention. The test runs at default optimization and at `-O6`.

Python constructs the decimal inputs and the expected 16-digit hex
representations using integer arithmetic. The guest scans each line,
checks the next byte and the character count, and formats the result.
The driver compares all stdout bytes and requires a clean exit and empty
stderr. The cases include signed and unsigned limits, values surrounding
2^32 and 2^53, an isolated sign, and an incomplete hex prefix.

Disabling long-long stdio leaves the C type available. The scanner
returns zero assignments for `%lld`. Both formatter variants handle
the second `l` as an unknown conversion, so `x%lln` emits `xln` and
leaves the destination untouched. These are ACK configuration checks.
They make no claim about out-of-range assignments or other libraries.
