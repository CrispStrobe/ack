# Decision record: the wide address model (PLAN P2-3 / W64-2)

Date: 2026-12-06. Branch `feat/wide-model-design`, base `efb40a6bd`.
Evidence: `doc/WIDE-MODEL-STAGES.md` (what exists and where it is 32-bit),
`doc/WIDE-MODEL-PROPOSAL.md` (options, per-stage cost, the expensive
places), `doc/WIDE-EM-SPEC.md` (the model as a checkable specification),
`tests/wide-model/` (a working slice and a specification gate),
`NOTES-WIDE.md` (exact commands and real output).

## Decision requested

May the wide-address model be **EM44 with an 8-byte pointer (`w=4, p=8`,
"EM44W")**, specified now and implemented in the sequence below, as the
model that x86-64/AArch64/win64 targets will be built on?

No backend work starts before this is answered. Nothing in this record is a
commitment to a delivery date.

## Recommendation

**Adopt EM44W (`w=4`, `p=8`).** Keep the EM word at 4 bytes; widen only the
EM address. Express the C model per platform descriptor: `-Vi4.4l8.8p8.8`
for Linux/macOS (LP64) and `-Vi4.4l4.4p8.8` for Windows (LLP64), the latter
after the one frontend change named below.

Reasons, in order of weight:

1. **It is the model the toolchain already understands.** `w=2, p=4` is
   shipped today (`plat/em24/descr`, `plat/minix68k/descr`);
   `util/ego/share/go.c:44-46` accepts `ps == 2*ws` and
   `util/ego/ra/ra_xform.c:94-115` has the two-word pointer path. 4/8 is
   the same relationship one step up rather than a new mechanism.
2. **No mnemonic, encoder or existing target changes.** Pointer operands
   are already a distinct class (`p` in `h/em_table.doc`; 32 of 145 rows).
   Widening it changes byte counts, not opcodes, so EM22/EM24/EM44 images,
   the peepholes, the ego descriptors and all 23 current platforms are
   untouched.
3. **All three target groups need an 8-byte pointer and none needs a
   64-bit `int`.** `w=8` would force `int` = 8 (`main.c:240` requires
   `int_size == word_size`), i.e. ILP64, which none of Linux x86-64,
   AArch64, macOS or Windows x64 uses.
4. **The change is confined to what "a pointer is one word" touches** —
   the object format's relocation kinds, the assembler/interpreter size
   gates, the C headers, and the new backends. Measured surface: `h/out.h`
   is included by 81 sources, `util/int` is 13.2 kLOC, `util/ass` 5.4 kLOC,
   `util/led` 5.7 kLOC, `util/ego` 25.6 kLOC.

## Options considered

| Option | Reaches the targets? | Cost | Main risk |
| --- | --- | --- | --- |
| **A. EM44W: `w=4`, `p=8`** | yes, all four ABI groups | model 8-12 engineer-weeks *(estimate)* + 6-10 per target *(estimate)* | the four shared-code surfaces below |
| B. "EM64": `w=8`, `p=8` | yes, same | higher: re-qualify every 32-bit image and runtime for a second word width, and `int` becomes 8 bytes | ILP64 matches no target in scope; doubles the test matrix |
| C. 32-bit pointers in a 64-bit process (x86-64 `x32`, AArch64 `ilp32`) | Linux x86-64/arm64 only | lower model cost, same backend cost | Windows x64 has no such ABI; both Linux ABIs are deprecated and absent from mainstream distributions |
| D. Do nothing; stay on 32-bit targets | no | zero | the three target groups stay unreachable by ACK output |

## Cost summary (estimates, not measurements)

Shared model work: spec and versioning ~2-3 days; `util/ass` 1 week;
`util/int` 1 week; `h/out.h` + `util/led` 2-3 weeks; `util/ego` 2 weeks;
peepholes 3-5 days; C frontend 1-2 weeks; libc/libpc/libm2 + per-OS `libsys`
2-4 weeks. Per backend: x86-64 and AArch64 5-8 weeks each; ELF64,
Mach-O-64 and PE32+ writers 1-2 weeks each. Qualification adds 20-30 %.

These are engineering judgements sized against the LOC counts above; they
are **not** measured velocities, and no prototype has been built.

## The four places that will hurt

1. **`h/out.h` consumers (81 files).** A wide flag and `RELO8` are a second
   code path in shared code (`util/led`, `modules/src/object`, `util/amisc`,
   `util/ceg`, and every per-target `as`/`ce`/`cv`/`dl`). Each needs a
   refusal test for the case it does not implement.
2. **The frontend's size invariants.** `main.c:232-237` requires
   `pointer_size == int_size` or `== long_size`; Windows x64
   (`int 4, long 4, ptr 8`) matches neither, so `pa_type` must be allowed
   to be `lnglng`, and `arith.c`/`ch3bin.c`/`blocks.c` need review for the
   new live cases. Also `struct`/`union` alignment must reach 8 bytes.
3. **No 8-byte-address backend exists.** `util/ncgg` reads `EM_PSIZE` and
   never uses it (`subr.c:235-236`, `var.c:20`); i386 cannot widen pointers
   honestly. x86-64 and AArch64 are new backends, not ports — the dominant
   cost, and not reducible by the model decision.
4. **Each OS is its own ABI deliverable.** ELF64, Mach-O 64 with ad-hoc
   signature, PE32+ with 8-byte IAT slots and `.pdata`/`.xdata`; per-OS
   `libsys`, startup and `setjmp`.

## Sequencing (what would actually be done, in order)

1. `h/out.h` + `RELO8` + `HF_WIDE` (done, inert: this branch) and the
   `stdint.h` 8-byte-pointer branch (done, inert: this branch).
2. `util/ass` and `util/int`: accept `p=8` behind `HF_WIDE`; a round-trip
   test that loads and runs a hand-written `mes 2,4,8` image.
3. `util/led`: `RELO8` read/write with 64-bit `valu`, overflow diagnostics.
4. C frontend: `pa_type` for LLP64, alignment, pointer-difference width.
5. libc: `size_t`, `sbrk`, `printf` length modifiers (`ll`, `z`); libpc and
   libm2 re-qualified, not rewritten.
6. x86-64 backend and `plat/linuxamd64`; then ELF64 writer.
7. AArch64 backend and `plat/linuxarm64`; then macOS arm64 (Mach-O 64).
8. win64 (PE32+), reusing x86-64 code selection with a different ABI.

W64-1 gaps measured on this branch base (`CII` with an 8-byte operand,
`MLI/DVI/RMI 8`, `SLI 8`, `printf("%lld")`) are independent of the model
and should land in parallel: a wide model does not make those work, and
they limit what "64-bit C program" can mean even after it does.

## What would have to be true to pick Option B (`w=8`)

Pick `w=8` instead if any of these becomes true:

* the required C model is genuinely ILP64 — i.e. the owner wants
  `int` = 64 bits on the new targets; no target in scope does;
* EM images are being replaced or forked anyway, so re-qualifying every
  32-bit target for a second word width is free;
* a target in scope cannot address memory with 4-byte words/indexes (none
  of x86-64, AArch64, PE32+ is like that).

## What this record does not claim

* No wide image has been emitted, linked or executed. The two header
  changes are inert; `tests/wide-model/spec-check.py` proves only that they
  parse and are numbered consistently.
* No backend prototype exists, so the per-backend estimates are judgement.
* The 4 GB image cap for wide images is a choice, not a measurement of what
  the format could do.
* The slice runs on the **current 32-bit pointer model**; it demonstrates
  64-bit values, not a 64-bit address space.

## Decision taken (6 December 2026)

**Adopted: EM44W (`w=4`, `p=8`)**, in the sequence W1–W9 of
`doc/WIDE-MODEL-TASKS.md`, and **not started until the work in flight lands**
(the 6502, Z80, Windows x86, target-matrix, ARM, em_pc dialect, RP2040 and
mcg-allocator pull requests). The reason is practical, not technical: this
model touches `h/out.h`, `util/led`, `util/ass`, `util/int` and `util/ego`,
which is exactly what those branches also touch, so starting now would
convert every one of them into a merge conflict.

Two conditions attached to the adoption:

1. **W1 is a gate.** A hello + printf program with 8-byte pointers on
   AArch64 Linux, running under `qemu-aarch64`, before any multi-week
   commitment. If the spike fails, the estimate in this record is wrong and
   the owner is asked again with the measurements in hand.
2. **The expensive estimate stays an estimate** until W1 reports. The
   8–12 weeks for the model and 6–10 per target are judgements from file
   sizes; W1 is what converts them into a measurement.

`doc/WIDE-MODEL-TASKS.md` is the operative list: what each item produces, what
must be true before it starts, and the check that ends it.

The [W1 execution spike](../tests/wide-model/w1/README.md) now passes locally:
ACK-origin `printf` formats data through a relocated pointer above 4 GiB
under Linux `qemu-aarch64`. The prototype's restricted lowering and external
ELF tools do not measure the cost of the production object format, optimizer,
or backends. Keep the existing planning ranges unvalidated; review W2
separately rather than treating this receipt as native64 qualification.
