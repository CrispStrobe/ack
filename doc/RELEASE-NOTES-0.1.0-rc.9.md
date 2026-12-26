# ACK 0.1.0-rc.9 — draft release notes

ACK 0.1.0-rc.9 fixes seven errors that made the compiler produce wrong code. All
of them are in rc.8, so **use rc.9 instead of rc.8**, and rebuild C programs that
were built with rc.8 for

- ARM or Cortex-M;
- x86 or the 68000 family;
- PowerPC, at `-O3` or higher;
- any target, if they use the constant described at the end of the list below.

Some of the errors are older than rc.8, as the list shows. Programs that were
built with rc.7 or earlier are also affected by the errors in the
[notes for rc.8](RELEASE-NOTES-0.1.0-rc.8.md).

## Compiler errors fixed

- **ARM:** `i--` and `i++` of a variable whose address is taken could give the
  old value where the variable is used next. This error is in rc.5 and later.
- **ARM, `-O1` and higher:** arguments of a function could change places. This
  error is new in rc.8.
- **Cortex-M:** `x * x`, `x / x` and `x % x` of a `long long` could be wrong.
  This error is new in rc.8.
- **x86:** an argument of a function could be overwritten when an `int` before
  it becomes a `long long`. This error is in rc.3 and later.
- **68000 family:** an `unsigned short` above 32767 divided by a power of two
  was wrong: `65535 / 2` was 32768. This error is in rc.3 and later.
- **PowerPC, `-O3` and higher:** a function could get a `float` in place of a
  `double`.
- **All targets with `long long`:** the constant `-(-2147483647 - 1)` had the
  wrong sign as a `long long`.

## New

- Cortex-M code passes up to four words of arguments in registers when a
  function calls another one in the same file. Assembly functions and calls to
  other files work as before: see the
  [notes on the Thumb back end](../NOTES-THUMB.md).

## Tested

New random C programs with conversions and `setjmp()` found these errors. They
are now part of the tests, and are compared with GCC. The programs run in QEMU
and other emulators. None of the targets for boards has been tested on a board:
ATmega328P, RP2040, micro:bit and STM32. The ATmega328P target is experimental
and has no floating point, heap, files or input.

## If you come from rc.3 or earlier

C names start with `_` in AVR assembly since rc.5: `foo` in C is `_foo` in
assembly. An assembly function that C calls must also keep the values of r2 to
r5 and r10 to r15. The [changelog](../CHANGELOG.md) lists what else has changed.

## Package verification

The compiler reports `0.1.0-rc.9`. Download `SHA256SUMS` with the assets you
use and verify the downloaded files. The [release guide](RELEASING.md) covers
host requirements, extraction and runtime checks.
