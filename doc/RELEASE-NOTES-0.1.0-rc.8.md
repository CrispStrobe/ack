# ACK 0.1.0-rc.8 — draft release notes

ACK 0.1.0-rc.8 fixes several errors that made the compiler produce wrong code,
one of them on every target. It also adds floating point for ARM and Cortex-M.

Rebuild programs that were built with rc.7 or earlier if they

- were built with `-O2` or higher, on any target;
- use `long long` with `double` or `float` on x86, or `long long` on the 68000
  family;
- use `signal()` on a Linux target, or can compare with a NaN on ARM, MIPS or
  PowerPC;
- run on a Raspberry Pi Pico or another Cortex-M board.

## Compiler errors fixed

All of these are in rc.7.

- **All targets, `-O2` and higher:** a function could get wrong arguments if one
  of them is calculated from `short` values but is always 0, as in
  `f(x, (s * 0) & t)`.
- **x86, all levels:** `(long long)d` for a `double` or `float` gave a wrong
  value: `(long long)3000000000.0` was 0x4080047880000000. The other direction
  did not compile. ARM did not compile a conversion of `long long` to `float`,
  and the 68020 none of them.
- **68020, all levels:** `(long long)*p++` moved the pointer twice. An `int`
  that became a `long long` could get a wrong upper half.
- **Linux targets:** a program ended when it got a signal that it had a handler
  for with `signal()`.
- **ARM, MIPS and PowerPC:** comparisons with a NaN gave wrong answers, or ended
  the program on ARM.
- **ARM:** a program did not link if a `static` function had a name of eight or
  more characters that started with a capital letter.
- **8080:** the product of two numbers that both need more than 8 bits was
  wrong. ACK's own division of pointer differences uses such products now.
- **Cortex-M, all levels:** `longjmp()` ended in a fault.

## Raspberry Pi Pico

Images from earlier releases cannot start on a real Pico: the first 256 bytes
did not match what its ROM expects. The serial port would have run at a wrong
speed. The simulators do not check either. Both are corrected to the RP2040
documentation, but **no image has been tried on a board yet**.

## New

- Floating point in C for ARM and Cortex-M, without a coprocessor, and
  `long long` for Cortex-M.
- An optimizer for Cortex-M: see the
  [notes on the Thumb back end](../NOTES-THUMB.md).
- `-fregister-arguments` for `linuxarm` passes up to four words of arguments in
  registers. It is off by default. Assembly functions need a second entry for
  it: see the [notes on ARM](../NOTES-ARM.md).

## Tested

The programs run in QEMU and other emulators, and are compared with GCC. None of
the targets for boards has been tested on a board: ATmega328P, RP2040,
micro:bit and STM32. The ATmega328P target is experimental and has no floating
point, heap, files or input.

## If you come from rc.3 or earlier

C names start with `_` in AVR assembly since rc.5: `foo` in C is `_foo` in
assembly. An assembly function that C calls must also keep the values of r2 to
r5 and r10 to r15. The [changelog](../CHANGELOG.md) lists what else has changed.

## Package verification

The compiler reports `0.1.0-rc.8`. Download `SHA256SUMS` with the assets you
use and verify the downloaded files. The [release guide](RELEASING.md) covers
host requirements, extraction and runtime checks.
