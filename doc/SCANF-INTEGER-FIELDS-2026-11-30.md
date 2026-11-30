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

## Evidence

Implementation checkpoints and qualification receipts will be linked here as
they are completed. An unchecked or pending result is not a pass.
