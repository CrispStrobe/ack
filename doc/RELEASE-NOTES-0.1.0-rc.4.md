# ACK 0.1.0-rc.4 — draft release notes

ACK 0.1.0-rc.4 fixes several errors that made the compiler produce wrong code,
and adds targets for the ATmega328P and three Cortex-M boards. Rebuild
programs that were built with rc.3 if they use `-O3` or `-O4`, assign structs
of a few bytes in C, or run on ARM, MIPS, PowerPC or the 68000 family.

## Compiler errors fixed since rc.3

These errors are also in rc.3.

- **`-O4`, all targets:** if the result of a function was not used and the
  call was put in line, the result stayed on the stack.
- **`-O3`, all targets:** two variables could get the same register while both
  were in use.
- **`-O3`, all targets:** a `switch` in code that cannot be reached stopped
  the compiler or left undefined labels.
- **ARM:** `%` with a negative dividend, adding a large negative constant, and
  `&`, `|` and `^` with a large constant gave wrong results. Some code with a
  shifted operand did not assemble.
- **ARM:** at every level, `*p--` and a pointer that moves by more than one
  element read and wrote the wrong places. Multiplication by 12 was wrong for
  negative and large numbers, and division by a negative constant lost its
  sign. A member more than 4095 bytes into a structure did not assemble.
- **ARM and 68000 family:** a function that returns a `long long` could return the
  same half twice.
- **All targets, C:** an assignment of a struct of one byte (or another size
  below a word) copied nothing or crashed the program.
- **All targets, `-O3` and higher:** after a copy of a struct of two words,
  the program could use the old value of a member.
- **All targets, `-O2` and higher:** the compiler stopped at a function with
  more than 500 labels and at a file with more than 1000 functions.
- **PowerPC:** at every level, the program could use the old value of a member
  after a copy of a larger struct, or of an integer in a union after a
  `double` was stored there.
- **68000 family:** some calculations with `long long` used an old value of a
  register, or a comparison left out its test.
- **PowerPC:** at every level, a branch that compares an unsigned number with a
  constant from 0xffff8000 up used the wrong constant.
- **All targets:** a `volatile` local variable could be kept in a register. It
  now stays in memory, so such code can be slightly larger.
- **MIPS and Thumb, `-O2` and higher:** if two values of an expression were
  still needed after a condition with two equal results, the program could use
  the first value for both.
- **MIPS and Thumb:** programs with an unreachable `switch` did not link.

The MC6800 assembler and code generator, Pascal names that C also uses, the
`ack` driver, sets in the EM interpreter and constants in C were also corrected.

## New targets

- `ack -matmega328p` compiles integer C for the Arduino Uno R3 and classic
  Nano, with a small C library and output on the UART. **This target is
  experimental.** It has been tested in the simulators avr8js and simavr, and
  not on a board. It has no floating point, heap, files or input. See the
  [ATmega328P guide](../plat/atmega328p/README.md).
- `stm32f1`, `stm32f2` and `microbit1` build flash images that are tested in
  QEMU.

## Changed: names in AVR assembly

C names now start with `_` in AVR assembly, as on the other targets. Assembly
files that define or use a C function or variable must add the prefix: `foo` in
C is `_foo` in assembly. Without it they do not link.

## Package verification

The compiler reports `0.1.0-rc.4`. Download `SHA256SUMS` with the assets you
use and verify the downloaded files. The [release guide](RELEASING.md) covers
host requirements, extraction and runtime checks. See the
[changelog](../CHANGELOG.md) for source changes.
