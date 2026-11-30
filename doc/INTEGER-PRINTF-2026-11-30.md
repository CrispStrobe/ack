# Integer printf fields — 30 November 2026

Status: implementation and qualification in progress on
`codex/integer-printf-20261130`, starting from
`126d56ecb2cf87861b05ce50e881b27622e0fb9c` (tree
`5024c7cb4018ac44eb1ae8e413ec74bf23d36adb`). This is a scoped continuation
of A4 in [PLAN.md](../PLAN.md); the earlier scanner and IEEE qualifications
retain their own revision boundaries.

## Scope and regression oracle

The ANSI C integer formatter silently clamps precision to 128 digits. A
production-source native probe shows that `%.129d` with value 7 emits and
returns 128 characters, and `%.256llu` with value 42 also emits and returns
128 characters. Integer precision is the minimum digit count, so the required
results are 128 zeroes followed by `7`, and 254 zeroes followed by `42`,
respectively; see [WG14 N1570, section 7.21.6.1](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n1570.pdf).
The signed-long path also negates a negative value before
converting to unsigned, which cannot represent the positive magnitude of
`LONG_MIN` in signed arithmetic.

The repair will keep the integer's actual digits in bounded storage and emit
precision padding directly through the output callback. The independent
oracle is a constructed expected byte sequence, total return count, `%n`
count, destination guards, and exact output-error behavior. Cover the
127/128/129 boundary and longer fields, decimal/octal/hexadecimal and ACK's
binary extension, supported length modifiers, signed extrema, explicit and
dynamic precision, field width, signs, prefixes, zero and left padding, and
zero values at zero precision. No allocation or recursion should grow with
the requested precision.

Required execution cells are C on `linux386` and `linux68k`, at default
optimization and `-O6`. Native checks must compile the production formatter
and integer conversion helpers with actual host type widths, both with and
without long-long support and floating formatting enabled. Linux actual
64-bit and 32-bit processes and macOS receive sanitizer checks. The actual
`msdos86` and `cpm` type models receive compile-only fixture controls.
Existing compiler, frontend, numeric, host, package, and DOS/CP/M comparison
gates remain required before integration.

## Boundaries

This work does not change floating formatting's retained precision limit,
the floating scanner's 512-character collection limit, runtime decimal
parsing, compiler token limits, or the supported format-specifier subset.
In particular, this repair does not add the missing `hh` modifier.
Requested precision and total output counts must remain representable by
the existing `int` API. It does not establish complete C99 conformance,
fresh DOS/CP/M guest execution, Windows installer execution, or a release.

## Evidence

The before/after fixtures, immutable implementation checkpoints, remote
qualification results, and remaining limitations will be recorded here as
they are verified. No pending gate is counted as a pass.
