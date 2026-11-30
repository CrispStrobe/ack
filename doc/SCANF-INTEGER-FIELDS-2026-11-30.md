# Integer scanf fields — 30 November 2026

Status: implementation in progress; qualification is not yet complete.

This is the next scoped A4 repair in [PLAN.md](../PLAN.md). It starts from
`5ae409d220c5af8ed5e9cad5291fbf6a59e7e54b`, including PR #19's MIPS conversion
repair and the concurrent hardware-roadmap documentation. The earlier IEEE
qualification remains recorded separately.

## Scope and regression oracle

The ANSI C runtime's integer scanner currently buffers at most 512 input
characters. Both an omitted field width and an explicit width above 512 are
silently reduced to that limit. Long leading-zero fields can therefore return
a successful conversion with the wrong value, wrong `%n`, and unread numeric
input. The affected conversions are `%d`, `%i`, `%u`, `%o`, `%x`, `%X`, `%p`,
and ACK's existing `%b` extension, including assignment suppression and the
supported integer length modifiers.

The implementation will consume the complete integer field while retaining a
bounded canonical spelling for the existing integer conversion routines.
Leading zeroes do not require storage; after more significant binary digits
than the widest supported integer can hold, overflow is already certain.
This preserves existing integer conversion/range behavior without allocation
or an input-length buffer. Field widths and consumed-character counts need a
counter wider than a 16-bit `int`. Explicit widths must stop collection without
reading the following character; an omitted width must not introduce another
fixed collection limit.

The independent oracle is a fixture's known representable integer value,
literal input length, assignment count, destination guards, and exact next
unread byte. The fixture runs through both string and actual file input.
Boundary cases include 511/512/513 characters, thousands of leading zeroes,
width boundaries, signed/base-prefixed forms, suppression, whitespace, EOF,
and incomplete prefixes. Suppressed oversized fields are tested without
assigning an unrepresentable value. Assigned out-of-range `scanf` inputs are
not treated as portable C conformance controls.

Required execution cells are C on `linux386` and `linux68k`, at default
optimization and `-O6`, plus the actual scanner built with host headers and
sanitizers. The no-long-long path and the `msdos86`/`cpm` target builds receive
separate compile/native controls; they do not establish fresh DOS/CP/M guest
execution. Relevant existing build, runtime, frontend, package, and
DOS/CP/M comparison gates remain required. Evidence must identify the exact
candidate, fixture content, commands, failures before repair, and results.

## Boundaries

This repair does not remove the floating scanner's 512-character buffer,
change runtime floating-point decimal parsing, or remove compiler token
limits. It does not add complete C99 scanning, locale extensions, a new
integer overflow contract, or a release/version tag. Broader A4 integer work
and the other open roadmap lanes remain separate.

Explicit widths are accumulated in the widest supported unsigned integer
counter (`unsigned long long` where available, otherwise `unsigned long`).
An explicit width larger than that type can represent saturates at its maximum
instead of wrapping to a small number. An omitted integer width is unrestricted
by that counter. As with other scanning, a `%n` destination must be able to
represent the consumed count.

Incomplete hexadecimal input items, such as `0xZ`, consume the `0x` prefix
and fail the conversion while leaving `Z` unread. A width of one instead
completes the initial zero and leaves `x` unread. This follows the input-item
and matching-failure rules in [WG14 N1570, section 7.21.6.2](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n1570.pdf).
The string wrapper also returns bytes as unsigned values, so an input byte
`0xff` cannot be confused with EOF.

## Implementation checkpoint

The [collector](../lang/cem/libcc.ansi/core/scanf/doscan.c) uses a separate
integer buffer bounded by the widest type's bit count plus sign/terminator
space. It leaves the floating buffer unchanged. The
[regression](../tests/inttypes/scanf-fields.c) includes string and real-file
routes, exact-width controls, suppressed oversized integers, high input bytes,
and a generated 70,000-zero field with `%ln`.

The [native runner](../tests/inttypes/check-native.py) now compiles the actual
production string/file wrappers and integer conversion routines, with renamed
symbols for the host ABI. It checks both enabled/disabled long-long support
and enabled/disabled floating scanning. A compiled size probe verifies the
actual native ABI, including the separate Linux `-m32` invocation. Each
configuration requires exact output: 1,324 field checks with long long or
1,288 without it, plus the existing modifier fixture and header controls.

The [target gate](../scripts/check-c-runtime.sh) adds this fixture to the
linux386/linux68k execution matrix at both optimization settings and compiles
it under the actual msdos86/cpm type models. The latter cells are compile-only.
Linux 64-bit/32-bit and macOS native scanner gates run with ASan and UBSan;
Windows still validates target libc through its full compiler build.

## Evidence

The [reproducible native before/after receipt](audit/2026-11-30/scanner/README.md)
uses immutable baseline `5ae409d2` and implementation checkpoint `d8952999`.
The baseline fails 611 of the new fixture's 1,324 checks; the candidate passes
all 1,324. Both compile the actual production scanner, wrappers, and integer
conversion routines with ASan and UBSan. The standalone minimized case
separately records the original truncation and repaired result.

The branch subsequently merged current main `efdc535a`, preserving the
concurrent Pascal repair (PR #20) and BASIC repair (PR #21) with their original
histories. The expanded frontend gate now requires 20 positive executions and
50 rejections across the two execution targets. Final remote qualification
must cover this integrated source. Pending results are not passes.

Local LP64 native checks currently pass in all four long-long/floating feature
configurations. A minimized baseline control returns `value=0`, `count=512`,
and next character `0` for 600 zeroes followed by `1Z`; the required result is
`value=1`, `count=601`, and `Z`. Remote results are being collected. The local full build could not initialize the nested
Bubblewrap sandbox in this environment; no sandbox policy was disabled.
