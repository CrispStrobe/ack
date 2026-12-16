# MINIX68K Algol allocation and binary64 preflight

The Darwin ARM64 SDK from rehearsal `31da8062` regenerated the two original
Algol runtime binaries at `-O0` and `-O1`. Each matched the previous native,
Node and Chromium artifact hash. The default 65,536-byte allocation leaves
460 bytes after text, data and BSS. The bounded runner requires at least
4,096 bytes for its stack. [Historical SDK build](https://github.com/CrispStrobe/ack/actions/runs/49128376124).

Passing `'=16384'` to the SDK's existing `minix68k/cv` changed only the
32-bit allocation word in the image. Total allocation rose to 81,460 bytes,
leaving 16 KiB for stack and heap after the loaded segments. The runner
loaded the resulting binaries and applied 2,432 relocations. The original
runner stopped at an unsupported syscall after 454 guest instructions.
The runner from #388 handled the additional console and SIGNAL cases and
reached the CPU exception vector at address `0x2c` after 17,274 instructions
at both optimization levels. The vector is the base 68000's F-line
exception. Each run produced empty stdout and stderr and no guest exit.
[Console runner PR](https://github.com/CrispStrobe/ack/pull/388).

A separate C canary compiles runtime double addition, subtraction,
multiplication, division, negation and comparison to six EM binary64
operations at both optimization levels. Its four executions stop at the
same exception after 65 instructions at load bases `0x10000` and `0x30000`.
It gives a smaller oracle for testing a base-68000 software implementation.
[Raw preflight results and source hashes](audit/2026-12-15/minix68k-allocation-and-binary64.json).

Linking that canary explicitly with six base-68000 assembly adapters and the
historical integer kernels passed all four executions in 6,787 guest
instructions per run. Each guest exited zero and emitted the exact 41-byte
record with empty stderr. The quotient `-6.5 / 3.0` matched binary64 word
`c001555555555555`. Flipping its least significant bit caused the output
oracle to reject the successful run. The linked symbol inventory verified
that the 68881 archive member stayed out of the canary.
[Overlay source](https://github.com/CrispStrobe/ack/commit/20043a3db) ·
[Overlay observations](audit/2026-12-15/minix68k-binary64-software-overlay.json).

## Original Algol fixtures with the software overlay

The Algol link needs signed conversions `.cif8` and `.cfi` and exponent
and fraction extraction `.fef8` in addition to the six arithmetic canary
helpers. A C probe checked both signed integer widths, negative fraction
truncation, and `frexp` output and adjacent exponent storage. All four
executions at `-O0` and `-O1` and both load bases matched the independent
42-byte oracle.

In the earlier SDK, both original Algol fixtures reached `ECASE` after
the nine software helpers were supplied. The older `liba68s.a` used the
broken 32-bit initializer path to write an eight-byte nil at the start of
its CASE tables. The base-68000 dispatch helper read the extra word as part
of a `0..0` table range. Using `liba68s.a` from the exact #389 Linux SDK
corrected the table layout. The experiment used the historical Darwin
driver, the #389 guest archive, and a private copy of `libem.a` with the
hardware member removed. [Exact #389 artifact build](https://github.com/CrispStrobe/ack/actions/runs/49494608714).

Hello and runtime each passed at `-O0` and `-O1` and both load bases, with
exit zero and empty stderr. The runtime program reported 18 checks and
zero failures. Changing the first arithmetic check to expect the wrong
sum still exited zero, but emitted an explicit failure and was rejected
by the exact output oracle. [All execution results and package identities](audit/2026-12-15/minix68k-algol-software-overlay.json).

The next gate is a source-built target with an explicit base-68000
software runtime and allocation route, followed by equivalent native,
Node and browser compiler and guest runs. The converter override and
software objects currently apply to the native preflights.
