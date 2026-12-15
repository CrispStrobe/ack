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

Replaying the original Algol hello and runtime fixtures requires the
additional floating-point helpers and syscall coverage they exercise. The
converter override and software objects apply to these preflights. The
installed target still uses its existing allocation and runtime.
