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

The repair keeps the integer's actual digits in bounded storage and emits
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

The [minimal before/after receipt](audit/2026-11-30/printf/minimal-before-after.json)
replays the exact production formatter from baseline `126d56ecb` and
implementation checkpoint `29814fa0`, using one native probe with ASan and
UBSan. The baseline returns 128 for both requested precisions and terminates
on UBSan's signed `LONG_MIN` negation diagnostic. The implementation returns
129 and 256, respectively, and renders `LONG_MIN` correctly without a
sanitizer diagnostic. The [probe](audit/2026-11-30/printf/minimal.c) and raw
output/error records are retained with source hashes and commands.

An [independent native review](audit/2026-11-30/printf/native-review/receipt.json)
also passed 67,536 checks against host `snprintf` and exact output-callback
failure controls under ASan/UBSan on Linux LP64. Its
[reproducible probe](audit/2026-11-30/printf/native-review/differential.c)
covers valid standard integer formats, precision through 4,096 digits,
widths, signed/unsigned extrema, counts, and following arguments. This is
native integer formatter evidence, not target ABI or floating-conversion
qualification.

The [permanent regression](../tests/inttypes/printf-fields.c) has 291 target
checks with long-long support, and 242 without it. The native adapter adds
48 output-callback failure checks per configuration. The
[same-fixture native comparison](audit/2026-11-30/printf/printf-native-before-after.json)
records 159 failures among 311 field checks against the original formatter,
a separate `LONG_MIN` sanitizer failure, and all 1,258 checks passing across
the four repaired LP64 feature configurations. The
[native runner](../tests/inttypes/check-printf-native.py) accepts an immutable
`--formatter-source` and separate `--suite fields` / `--suite minimum`
arguments so these comparisons do not modify the production checkout.
Float-enabled native configurations test integer dispatch only; an aborting
float stub prevents substitution of host floating conversion. Actual target
floating width/sign controls are in the existing
[`printf-ll` fixture](../tests/printf/printf-ll.c).

The target runner requires exact fixture output before printing PASS. An
[isolated mock check](audit/2026-11-30/printf/gate-mock-validation.json)
confirmed that a wrong output with zero process status fails all four
affected cells and the overall gate. This validates the gate's control
flow only, separately from real compiler and target execution.

Remote qualification is pending. No pending gate is counted as a pass.
