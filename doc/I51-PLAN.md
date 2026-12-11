# 8051 / STC family plan

Status: 2026-12-02. The native backend, platforms, runtimes, assembler lane, Keil input, browser build and the ACK/emu8051 debug-symbol flow are implemented. Remaining work is the optional ucsim-stc parity and the external M6 integration.
Companion to [BRICKWRIGHT-PLAN.md](BRICKWRIGHT-PLAN.md), whose earlier baseline
predates this fork's 8051 target. This plan records the implemented native
route, its qualification boundaries, and the remaining integration with the
SDCC routes in [`stc-compiler`](https://github.com/CrispStrobe/stc-compiler).


> **Status 11 December 2026:** see the checkpoint at the top of
> [PLAN.md](../PLAN.md) for current SDCC parity, the release state and the
> next executable tasks (R-1..R-6, O-1).

## Shared-toolchain continuation — 3 December 2026

The [canonical shared roadmap](SHARED-TOOLCHAIN-ROADMAP.md) extends this plan
without changing the qualified i51 ABI, clean-room policy, M0–M6 history or
outstanding physical-board and external ucsim/editor gates. All tasks in this
continuation remain planned. ACK owns backend/runtime work; Cowgol/CrispBASIC
own their emitted code and language semantics; machine/service consumers own
their adoption evidence.

- [ ] SC01/SC08: expose exact chip, flash/idata/xdata/code spaces, integer/
  pointer/binary32 widths, runtime/profile restrictions and separate compile,
  emulated and physical evidence through the common catalog/status adapters.
- [ ] SC02: bind existing console/timing and part facts to the shared session/
  GPIO contract. Verify pin latches/read semantics, UART/timer ownership,
  interrupts, unsupported services and deterministic trace expectations.
- [ ] SC03: compare i51's linker-proven static frames/overlay selection with
  Cowgol workspace/liveness analysis. Measure worst-case stack and main/ISR
  overlap; preserve frame fallback or refusal for recursion, indirect calls,
  coroutines, interrupt nesting and resource exhaustion. CrispBASIC ownership
  and error unwinding must remain correct before any storage reuse.
- [ ] SC04/SC05/SC07: retain deterministic providers, complete compiler/runtime
  identity, package roles/notices and exact downstream receipts. Optional
  black-box references do not become production dependencies by implication.
- [ ] SC06: adapt existing `-Gline`, i51 map `space` fields and spec-004 symbols
  to the shared debugger protocol, including optimized/static locals and
  interrupt frames. Preserve current emu8051 checks; optional ucsim parity and
  editor integration still need their own evidence.
- [ ] EM01/EM02/EM03/EM06: select an i51-compatible external EM profile only
  after full EM44/Linux i386 pilots. Qualify Cowgol and compact CrispBASIC
  startup, checked/wrapping arithmetic, helper ABI and memory use with actual
  i51 outputs. EM04 rich BASIC is conditional on measured runtime capacity.
- [ ] EM05: extend the canonical Wasm compiler/package and compatibility
  adapters only with required EM stages, runtime identities and lifecycle
  tests; an emitted HEX image is separate from application execution.
- [ ] W64-1/W64-4: audit and add exact signed/unsigned64 helper operations,
  conversions, loads/stores, calls/results and serialization for existing
  small models where feasible. Preserve 16-bit pointers, SFR/code windows,
  binary32 policy and stack/data budgets. Reject programs that cannot fit.
- [ ] W64-2/W64-3: keep new wide-address models and Linux native64 backends
  separate; they do not widen an 8051's physical memories or change this ABI.

**Dependencies and done:** SC01/EM01 contract first, W64-1 arithmetic/helpers
before wide consumer adoption. Source-bound native/Wasm byte comparisons and
CPU execution must cover minimum/maximum values, overflow/traps, bad pointers,
stack/heap limits, reentrancy/interrupt overlap and unsupported services.
Report code/data/cycle cost on named parts. A larger arithmetic type or a
passing emulator cannot close the existing level-5 physical-board gate.

## Desktop/full-EM follow-up — 3 December 2026

At main `bb0d1663938393261f4fec6c9434c8d1d2c0e217`, public EM22/EM44
ingress/runner and instruction budgeting are merged. The i51 floating
performance work #131 and subsequent size-gap work #142 are also merged;
their per-revision measurements remain in M3 below. Open #134's native
long-long repairs and #143's assembler-reference checks remain separate
candidates. Use the
[current inventory](../PLAN.md) before overlapping implementation.

- [ ] SC04/SC05/SC07/SC08: include the qualified i51 compiler, assembler,
  part data and runtime in each advertised desktop SDK. Exercise actual
  extracted SDK output and its existing execution controls; porting the host
  to Apple Silicon/Windows does not alter chip pointers, SFRs or binary32.
  Inventory the existing SDCC-built compact-VM route separately from native
  ACK output and black-box references. Any replacement with a normal
  MIT/BSD/Apache production path requires equivalent behavior and budget gates.
- [ ] EM01/EM05 and SC02/SC06: preserve the compact EMVM's MCU memory and
  UART/service contract when publishing a shared full desktop/Wasm runner.
  Reuse common byte-I/O/debug/session pieces only where measured to fit; full
  file/clock/debug features do not become mandatory MCU payload. Keep i51
  address spaces, optimized/static-frame locations and ISR context explicit.
- [ ] W64-1/W64-4 and SC03: exact64 helpers must preserve current 16-bit
  pointer/resource bounds, main/ISR safety and selected checked/wrapping
  semantics. Prove signed minima, unsigned limits, conversions and call-clobber
  behavior with native/Wasm artifacts and named-part code/RAM/stack/cycle
  measurements. Refuse infeasible programs rather than silently truncate.
- [ ] EM06/W64-2/W64-3: modern Linux/macOS/Windows targets and conditional
  RP2350/Pico 2 are separate ISA/ABI/board projects. RP2350 requires its own
  Cortex-M33 versus Hazard3 architecture choice and boot/peripheral/runtime
  proof; neither it nor 64-bit addresses is an i51 profile extension.

**Acceptance:** the existing native i51/compact profiles and failure controls
remain passing at exact source; every new compiler-host package is installed
and exercised independently. Full-interpreter releases, SDK build success and
emulated fixtures do not satisfy physical-board or optional ucsim/editor work.

## Goal and non-goals

Goal: ACK's languages (ANSI C, Pascal, Modula-2, ACK BASIC) produce flashable
Intel HEX for the STC 8051 parts already served by SDCC
(`stc12c5a60s2`, `stc12c5a16s2`, `stc15f2k60s2`, `stc15w408as`, `stc89c52`,
`stc89c52rc`, generic `mcs51`), and for the Z80 bench machine, with tooling
comparable to the SDCC route: assembler lane, Keil C51 input, listings and
debug symbols, and a browser build.

Non-goals:

- Replacing SDCC in any consumer before an ACK route has passed the
  qualification ladder below. SDCC routes stay the reference and stay live.
- Mixing ACK and SDCC object files. ACK has its own object format; the two
  toolchains meet only at Intel HEX and at source level.
- C99 parity. ACK's C is ANSI-era; differences are documented, not hidden.

## Facts the design starts from

| Fact | Consequence |
| --- | --- |
| EM assumes one flat data address space with stack-addressed locals. | Data, stack and heap live in **xdata** (like SDCC `--model-large --stack-auto --xstack`). The idata hardware stack holds return addresses only. |
| The 8051 has separate code, data/idata, xdata and SFR spaces. | Pointers are 16-bit xdata pointers. Constants in flash need a separate, explicit read path (`MOVC`), not generic pointers. |
| ACK C has no `__sfr`, `__sbit`, `__interrupt`, `__code`. | SFR access and interrupts need a convention the backend recognises (M3.4). |
| Smallest on-chip xdata among targets: 256 B (`stc89c52`, `stc15w408as`). | Those parts get a reduced profile or are VM/native "tiny" only; 1 KB+ parts are the first target. |
| An EM interpreter runs 10–50× (factor, not percent) slower than native code. Estimate, to be measured in M2. | The VM is a bring-up and teaching route; timing-critical peripherals need the native backend. |
| `plat/em22` already emits EM load files; `util/int` is an EM interpreter in C. | M2 can reuse both rather than invent a bytecode. |
| `plat/cpm` uses the `i80` `ncg` backend and runs on a Z80. | A Z80 bench platform is a new platform on an existing backend (M1). |
| ACK is BSD-licensed. | A browser build can ship inside BSD/MIT applications; no separate GPL distribution as for SDCC. |

## The SDCC surface to match

What the STC / 8051 repositories do with or around SDCC today, surveyed
2026-11-30, and what an ACK route must honour to be a drop-in. Repository
names refer to the table in each repository's README ("Related
repositories").

| Area | Today (SDCC) | Where | ACK must |
| --- | --- | --- | --- |
| Part IDs and limits | `stc12c5a60s2`, `stc12c5a16s2`, `stc15f2k60s2`, `stc15w408as`, `stc89c52(rc)`, `mcs51`; per-part `--iram-size/--xram-size/--code-size` | stc-compiler (service), lab (Makefile), brickwright (browser table) | accept the same IDs and limits; fail an image that overflows. The three tables disagree today (e.g. `stc15w408as` xdata); reconcile before copying. |
| Front ends | C; Keil C51 translated to SDCC dialect; block pseudocode emitting `__sfr __at`, `__sbit`, `__interrupt(N)`, `<stc12.h>`/`<8052.h>` names | stc-compiler | provide its own SFR / bit / interrupt convention (M3.4) and an emitter mode for it; Keil input via a second translator mode (M5.3) |
| Runtime | stock SDCC crt0/gsinit, small model; interrupt vectors at `0x03 + 8·N` (PCA at `0x3B`); scheduler state (`bw_ms`, `<task>_state`, `<task>_until`) in internal RAM | SDCC; emu8051-stc spec 008; stc-compiler emitter | keep the vector table and the timer-tick / UART / PCA interrupt sources; expose the scheduler variables at known addresses |
| Output | Intel HEX from address 0 (`packihx`), `.bin` (`makebin`), `.mem` size report | stc-compiler, lab | emit Intel HEX from 0; a size report in place of `.mem` |
| Debug data | listing `{asm, lineMap, format, v:1}` from `.rst`; spec-004 symbols JSON from the linked `.cdb`; Z80 from `.map`/`.lst`/`.sym` | stc-compiler (`listing.py`, `stc_symtab.py`), brickwright (browser) | produce the same listing and spec-004 JSON from ACK's own listing and symbol map (M5.2). The emulators read only HEX + spec-004 JSON, never SDCC files. |
| Response shape | `success`, `base64`, `errors[{line, message}]`, `log`, `toolchain` | stc-compiler REST | same shape, with ACK provenance (M6.1) |
| Browser compile | SDCC 4.5.0 as WASM (four stages, `runtime.json`), byte-identical to native; driven by brickwright | sdcc-wasm, emu8051-stc (build workflow), brickwright | an ACK WASM build returning the same result shape (M5.4); being BSD it need not be distributed separately |
| Assembler lane | `sdas8051` syntax; `.lst`/`.sym` parsed into debug stages | stc-compiler | optional: accept a documented sdas8051 subset (M5.1) |
| Flashing | stcgal, stcbsl, WebSerial flashers | lab, stc-compiler, emu8051-stc | nothing beyond Intel HEX: flashers are toolchain-neutral |
| Verification | HEX into emu8051-stc and ucsim-stc; differential traces; bench ledger | emu8051-stc, ucsim-stc, lab | the qualification ladder below, with both STC simulators |

Versions: the hosted service builds with SDCC 4.0.0 (host glibc), the
bench and the browser with 4.5.0. A comparison against "SDCC" must name
the version it used; the parity receipts here record it.

Can stay SDCC-only: the Keil C51 route as it stands, the sdas8051 lane and
its parsers, the `.cdb`/`.rst`/`.mem` parsers, the sdcc-wasm distribution
and its byte-identity acceptance, and the SDCC Z80 routes (M1 adds an ACK
Z80 platform beside them, not in place of them).

## Qualification ladder (applies to every milestone)

Same evidence rules as BRICKWRIGHT-PLAN: each level is separate evidence and a
lower level never implies a higher one.

1. **Build** — the compiler/runtime builds in CI from a pinned commit.
2. **Compile receipt** — fixture source hash, command, compiler identity,
   output hash.
3. **Emulator run** — the HEX runs on the STC models of `emu8051-stc` and
   `ucsim-stc` and its observable I/O trace (port writes, UART bytes)
   matches the expected trace on both.
4. **Differential** — the same C fixture built with SDCC and with ACK produces
   the same I/O trace. This is the parity gate.
5. **Hardware** — the HEX runs on the real part, flashed by the existing
   tooling, with a recorded observation.

Fixtures in this repository are our own, licence-clean, deterministic
programs. A route is advertised to editors only after level 5.

## Milestones

Each milestone is one or more PRs with its own Definition of Done (DoD).
M1 and M2 are independent of each other and of M3.

### M0 — This plan

- DoD: plan merged; cross-repo responsibilities agreed (table at the end).

### M1 — `plat/z80bench`

New platform on the `i80` backend for the Z80 bench machine: ROM
`0x0000-0x7FFF`, RAM `0x8000-0xFFFF`, I/O via port 0 (OUT latch, IN buffer),
matching stc-compiler's `z80` target contract.

- M1.1 `descr`, `boot.s` (stack, data copy, BSS clear, call `_main`, halt
  loop), `libsys` with stdout/stdin on the bench port; binary output at the
  bench ROM base.
- DoD: CI builds it; C, Pascal and Modula-2 integer fixtures reach level 3
  on the bench emulator with an expected port trace; one level-4 comparison
  against SDCC `-mz80` for a C fixture; README states integer-only and
  ACK BASIC status explicitly.
- Result (first PR): upstream core, bugs and m2 sets (56 tests) pass on the
  host runner; C, Pascal, Modula-2 and ACK BASIC fixtures match their
  expected traces on two emulator cores; two C fixtures match SDCC `-mz80`
  on a Z80 core. Not yet run on the physical bench (level 5).

### M2 — EM virtual machine on the 8051

ACK compiles to `em22`; a VM written in C is built **with SDCC** once per part
and executes the EM image from flash.

- M2.1 Feasibility: measure `util/int` size and its assumptions (host I/O,
  allocation, 32-bit types). Decide port vs. a minimal interpreter written
  for the 8051. DoD: a short decision record with sizes.

#### M2.1 decision record (2026-11-30)

**Do not port `util/int`; write a minimal interpreter for the 8051.**
`util/int` is ~11,200 lines, has no build rule in this tree, copies the
whole program text into `malloc`'d RAM, uses 32-bit `long` for every EM
address and size, and keeps a shadow byte per memory byte for checking.
None of that fits 256 B–1.75 KB of xdata. The new interpreter fixes word
and pointer size at 2, executes the EM text in place from code memory,
and keeps EM data, heap and stack in xdata.

**Prerequisite found and fixed: `em22` linked whole libraries.** `em_ass`
loads an archive member selectively only when the member carries a
library message, which `em_opt` inserts under `-O -LIB`; `em22` libraries
were built without it, so every program received all of libc. With `-LIB`,
a second defect appeared: `em_ass` scanned each archive once, so a member
needed only by a later member went unresolved. Both are fixed in this
step (library-only `-O -LIB` for EM plats in `build/ack.py`; `em_ass`
rescans an archive until a pass loads nothing new;
`scripts/test-em-ass-archive.py` fails on the old behaviour).

`em22` image sizes, from the e.out header (`text` = EM code bytes,
`data` = initialised data and BSS):

| Program | Before: file / text / data | After: file / text / data |
| --- | --- | --- |
| C, `write()` only (no stdio) | 40,846 / 29,454 / 8,094 | 198 / 102 / 86 |
| C, `printf` | 40,816 / 29,432 / 8,094 | 11,371 / 7,772 / 2,546 |
| Pascal, `writeln` | link failed | 2,605 / 1,120 / 2,174 |
| Modula-2, `InOut` | 71,336 / 53,302 / 19,550 | 9,805 / 7,660 / 4,702 |
| ACK BASIC, `PRINT` | 47,813 / 34,106 / 12,034 | 17,216 / 11,492 / 4,346 |

Consequences for the DoDs below:

- EM text fits comfortably in 60 KB of flash next to the interpreter.
- **Data, not code, is the limit.** On `stc12c5a60s2` (1 KB xdata, before
  any EM stack) only stdio-free C fits today. Pascal, Modula-2, BASIC and
  `printf` need their runtime data reduced (buffers, tables) or a part
  with more xdata; that becomes M2.2b. M2.2's Pascal fixture is therefore
  moved to M2.2b.
- No interpreter in the tree can run `em22` images, so the VM's host build
  is also the first runtime check of these images. Its oracle is the native
  `z80bench` build of the same source: identical output is required.

- M2.2b Runtime data budget: measure what occupies `data` for each
  language runtime and make the large items configurable for the VM
  platform. DoD: a Pascal fixture runs at level 3 within 1 KB of xdata,
  or the record states the smallest xdata size each runtime needs.
  Measured 2026-11-30 (EM `bss`/`con`/`rom` per linked module):

  | Program | Data | Largest contributors |
  | --- | --- | --- |
  | Pascal, `writeln` | ~2.3 KB | `output` file record 1,064 B (a fixed 1 KB buffer, `PC_BUFLEN` in `lang/pc/include/pc_file.h`, compiled into every program); runtime error messages 1,166 B (`libpascal` `catch`) |
  | C, `printf` | ~2.2 KB | floating-point conversion tables 1,374 B (`ext_comp`), linked although em22 has no floating point; `doprnt` 612 B |

  Candidate changes, cheapest first: a platform for the VM (derived from
  em22) that sets `ACKCONF_WANT_STDIO_FLOAT 0` as the i80 platforms do;
  numeric instead of text Pascal runtime errors there; a per-target Pascal
  file buffer size (compiler and runtime agree on it today through one
  header, so this needs a compiler option); and placing EM `rom` data in
  code memory, which the e.out format does not currently distinguish from
  initialised data.

  Result (2026-11-30): a platform for the VM, `emvm` (em22 code;
  `ACKCONF_WANT_STDIO_FLOAT 0`; `ACKCONF_WANT_RUNTIME_ERROR_TEXT 0`, which
  reports Pascal, Modula-2 and BASIC runtime errors by number;
  `PC_BUFLEN` 64 with the Pascal compiler's new `-B64`, which sizes file
  records for the target instead of the host; Modula-2 `Streams` buffers
  64 via `ACKCONF_M2_BUFSIZ`). Defaults are unchanged on every other
  platform; `em22` keeps its full runtimes.

  | Program | em22 data | emvm data | STC12 (768 B for EM) | STC15F2K60S2 (1,536 B) |
  | --- | --- | --- | --- | --- |
  | C, `write` | 86 | 86 | runs | runs |
  | C, `printf` | 2,546 | 482 | — | — |
  | Pascal | 2,174 | 192 | **runs** | runs |
  | Modula-2 | 4,702 | 1,014 | no-mem | **runs** |
  | ACK BASIC | 4,346 | 1,022 | no-mem | **runs** |

  "Runs" = the fixture's trace matches the native z80bench build, on
  emu8051-stc. Smallest part per language today: C and Pascal fit the
  STC12's 1 KB of xdata; Modula-2 and BASIC need about 1 KB of data plus
  stack, so the STC15F2K60S2 (or moving the VM's own state out of xdata).
- M2.2 VM core: EM image in code memory, EM stack and heap in xdata,
  integer instruction set, traps reported over UART. One portable C source,
  built for the host (test runner) and with SDCC for the part. DoD: host
  build runs a C fixture with the same output as its native `z80bench`
  build; SDCC build runs it at level 3 on `stc12c5a60s2`; code size and
  xdata use recorded.
- Result (2026-11-30): `util/emvm`. The host build passes the upstream
  core, bugs and m2 sets as the `em22` test runner (`core/cii` skipped:
  `em_ass` rejects that source independently of this work) and gives the
  native `z80bench` trace for C, Pascal, Modula-2 and ACK BASIC fixtures.
  The SDCC build for the STC12 (17 KB flash, 959 of 1024 bytes xdata with
  768 bytes of EM memory) gives the same trace for the C fixtures on
  CrispStrobe/emu8051-stc (in CI, pinned) and on ucsim's 8052 model.
  ucsim-stc's STC12 model does not transmit on UART1 with Timer 1 baud
  (TI never sets), so that run is not yet usable. Pascal, Modula-2 and
  BASIC report `no-mem` on the STC12: their data needs 2.2–4.7 KB (M2.2b).
- M2.3 Native procedures: a fixed table of EM procedures implemented in the
  VM (pin read/write, ADC, UART, delay, timer tick), declared by a header per
  language. DoD: blink and button fixtures at level 5.
- M2.4 Packaging: tool that combines VM HEX + EM image into one HEX per part.
  DoD: reproducible output hash across two CI runs.
- M2.5 Speed: measured slowdown vs. SDCC native on three fixtures, published
  as a number, replacing the estimate above.
- Licensing note: the VM is compiled by SDCC, whose runtime library carries a
  linking exception; the VM source itself stays BSD.

### M3 — Native `i51` backend and STC platforms

The main route. Split into small, separately reviewable steps.

- **M3.1 ABI record** (`mach/i51/README`): word/pointer sizes (w=2, p=2),
  register use, calling convention, frame layout in xdata, which registers
  the runtime reserves, choice of `ncg` vs `mcg`. DoD: reviewed doc; no code.
  Written 2026-11-30 (`ncg`; EM stack and data in xdata; return addresses
  on the hardware stack; SFRs through a reserved xdata window). **Done**
  2026-12-01: reviewed against the implementation and brought up to date
  -- the direct translator and register-allocating path instead of
  `ncg`, return values in `.fra`, the file-local register conventions,
  held stack items, the per-platform stack limits (`.stacktop`,
  `.isrtop`, `.minstack`, `.stkgap`), RELO8051A, the SETB/CLRB/GETB bit
  convention, the startup check and exit status. The reviewed limits
  retain the repaired 32-byte interrupt stack on the two small parts;
  their heap gap remains 16 bytes (see the
  [PR91 integration review](PR91-INTEGRATION-REVIEW-2026-12-01.md)).
- **M3.2 Assembler** `mach/i51/as`: full 8051 instruction set, relocations for
  `AJMP/ACALL` 11-bit, `LJMP/LCALL`, relative branches, bit addresses.
  DoD: round-trip test — every opcode assembled and compared byte-for-byte
  against a reference encoding table; disassembly of output matches source.
  Result 2026-11-30: `mach/i51/as`; `scripts/test-i51-as.py` (in CI)
  assembles one instance of every form, all 255 opcodes, byte-identical
  to sdas8051 (AJMP/ACALL against the Intel encoding, since sdas lists
  them before linking), and checks long-branch expansion. Since M5.1,
  AJMP/ACALL to relocatable targets link through `led`'s RELO8051A; since
  M5.2, the test also disassembles its output with
  `scripts/i51-debuginfo.py` and assembles that again, byte-identical.
  **Done**.
- **M3.3 Code generator**, integer-only first: EM ops for 1/2/4-byte
  integers, calls, frames, xdata loads/stores, `libem` helpers for
  multiply/divide/shifts. DoD: EM test suite (`emtest`) integer subset passes
  in the emulator; any skipped test listed with reason.
  Result 2026-11-30: a direct EM-to-8051 translator (`mach/i51/be`) and a
  runtime in 8051 assembly (`mach/i51/libem`) instead of an ncg table
  (`mach/i51/README`, section 5). On emu8051-stc, `scripts/i51-suite.py`
  runs the core, bugs and m2 plat sets: all 53 that fit pass on the STC12
  and all 54 on the STC15; `core/bss` (an 18 KB array), `m2/SemaTest`
  (8 KB coroutine stacks) and, on the STC12, `m2/StringTest` report
  no-mem, as expected. `core/cii`, which `em_ass` cannot assemble, passes
  here. The C and Pascal fixtures match the native z80bench trace on the
  STC12; Modula-2 and BASIC need the STC15. Modula-2's `InOut` formats
  numbers into a 256-byte buffer and passes it by value to `WriteString`,
  so printing one integer took about 560 bytes of stack;
  `ACKCONF_M2_NUMBUF` (default 256, 32 on emvm/stc12/stc15) bounds it.
- **M3.4 Hardware access convention**: SFR and bit access without language
  extensions. Proposal: constant-address loads/stores in a reserved range
  are lowered to direct SFR `MOV`/`SETB`/`CLR`; per-part headers define named
  macros over that range. Interrupts: platform vector table dispatches to
  fixed-name C functions with full register save. DoD: headers generated (not
  hand-written) from part data taken clean-room from the parts' datasheets
  (no compiler headers as a source); vectors at `0x03 + 8·N` per the
  datasheets (PCA at `0x3B`), with Timer 0, UART and PCA sources; a fixture
  per mechanism at level 3; an interrupt-driven timer fixture at level 5.
  Result 2026-11-30 (level 3): `mach/i51/be` turns a byte load or store
  through a constant address in 0xFF80..0xFFFF into MOV direct; other
  accesses into the window trap EMEMFLT. Vector tables (10 vectors on the
  STC12, 13 on the STC15) call `isr_*` C functions, which run on their own
  EM stack with the machine and runtime state saved; undefined handlers
  link to empty ones. `<stc12.h>`/`<stc15.h>` are generated from
  `mach/i51/parts`, which two independent clean-room extractions took
  from STC's datasheets, page-cited (`mach/i51/parts/README`).
  `mach/i51/tests` (`sfr.c`, `irq.c`) pass on both parts in emu8051-stc;
  `irq.c` fails if the context save drops scratch registers. Not yet on
  hardware.
- **M3.5 Platform** `plat/stc12`: `boot.s` (SP, xdata clear, data init from
  code, `_main`), linker layout, Intel HEX output, `libsys` UART console.
  DoD: blink at level 5; HEX loads in the existing flashing tools unchanged.
  Status 2026-11-30: `plat/stc12` exists (boot, UART1 console, `aslod -x`
  Intel HEX, data at xdata 0x0010, a no-mem check at reset); level 3 only.
  Interrupt vectors since M3.4. Update 2026-11-30: `mach/i51/examples`
  (`blink.c` on P1.0, `hello.c` on UART1) pass in emu8051-stc on both
  parts (`scripts/i51-examples.py`, CI); the HEX loads unchanged in
  stcgal's reader and in stc-compiler's WebSerial flasher
  (`scripts/test-i51-hex-loaders.py`). Level 5 (the bench run) is the
  remaining DoD item; `mach/i51/examples/README` has the procedure.
- **M3.6 Remaining parts**: `stc15`, `stc89`, generic `mcs51`; memory sizes
  per part, a reduced profile for 256-byte xdata parts. DoD: one part table
  agreed with stc-compiler, the lab and brickwright (they differ today), and
  used by every ACK platform; per part, a fixture at level 3; at least one
  level-5 result per family.
  Status 2026-11-30: `plat/stc15` (STC15F2K60S2, 1792 bytes of xdata) and
  `plat/stc89` (STC89C52RC, 12T, 256 bytes of xdata, 8 KB) at level 3.
  STC89 part data from two clean-room extractions of its datasheet; its
  boot.s, like the others', is generated from the part data
  (`scripts/gen-i51-boot.py`). On emu8051-stc the STC89 passes all 43
  plat tests that fit (15 do not fit 8 KB / 256 bytes); blink and hello
  pass on all three parts, and blink lights an LED through a 1 kOhm
  resistor in bw-board's circuit model (about 3 mA, alternating). Part
  table: `mach/i51/parts/README`; it agrees with stc-compiler, the lab and
  brickwright except brickwright's STC15W408AS xdata (512 vs 256, now
  fixed there). Then `plat/stc15w` (STC15W408AS, 8 KB, 256 bytes of xdata,
  no Timer 1: the console UART runs from Timer 2) and `plat/mcs51` (a
  generic 8052 with 32 KB of external RAM; part data from Intel's MCS-51
  user's manual), both from two clean-room extractions each. On
  emu8051-stc the STC15W408AS passes all 43 plat tests that fit, the
  generic 8052 57 of 58 (SemaTest, Modula-2 coroutines, stops with
  EMEMFLT: M3.8); blink, hello and the bw-board LED check pass on all five
  platforms. Open: the level-5 bench runs.
  Pascal on the 256-byte parts (2026-12-01):
  [PR #91](https://github.com/CrispStrobe/ack/pull/91) adds
  `ACKCONF_PC_FLATWRITE` on all i51 platforms, allowing `_wrs` and `_wsi`
  to copy characters without the `_wss`/`_wstrin` call chain. It reports
  reducing a string writeln's EM-stack need from 72 to 57 bytes. The
  per-platform `.stkgap` is 16 on stc89/stc15w and 32 elsewhere; the two
  small parts use a one-byte Pascal buffer (`PC_BUFLEN`, `-B1`).
  The earlier reported spare stacks of 36/6 bytes used a 16-byte
  interrupt reserve. The [integration review](PR91-INTEGRATION-REVIEW-2026-12-01.md)
  reproduces caller-argument corruption with that reduced reserve; this
  branch retains 32 bytes and a link-time DATA+BSS limit of `0xb0`.
  The pre-code-window combined suites pass with that layout, with their
  explicit capacity exclusions retained in the source-bound receipts.
  Since PR #96, M3.7's code window places eligible string constants and
  other `rom` data in flash on these two parts. Its original branch reports
  hello.p using 46 rather than 131 bytes of xdata. Those measurements and
  capacity promotions require fresh qualification with this branch's
  preserved interrupt reservation and portable output path; see
  [the reconciliation record](WASM-CODE-MEMORY-RECONCILIATION-2026-12-01.md).
- **M3.7 Constants in flash**: a library read path (`code_read8/16`,
  string helpers) for tables in code memory. DoD: lookup-table fixture at
  level 4.
  Status 2026-11-30: `<i51code.h>` (on every i51 platform):
  `CODE_TABLE(type, name)` declares `name__code`, which mach/i51/be
  places in code memory (no xdata, no copy at reset); `CODE_READ8/16` and
  `code_memcpy` read it with MOVC. The parity fixture `table.c` reads a
  byte and a word table this way and passes in every column (on the other
  targets the macros are plain array reads); its tables take 0 bytes of
  xdata on i51, 96 as plain `const` arrays.
  Code window (2026-12-01; mach/i51/README, sections 2 and 9): on stc89
  and stc15w EM `rom` data lives in code memory without any source
  change. be -c puts a data object that is wholly `rom` and has only
  numeric labels (C: string literals, floating constants, switch
  tables; Pascal, Modula-2, BASIC also descriptors and case tables)
  into .rom, which aslod stores in flash after the code; EM addresses
  0x8000 + c name code byte c. A known address is read with MOVC; a
  pointer that may lie in the window tests DPH bit 7 where the SFR
  window test was (no larger in user code), and in the window .cwin
  copies the bytes to the free xdata below the EM stack pointer for the
  MOVX that follow; libraries (be -l) call .cwchk (3 bytes per load);
  libem's readers (loi n, blm, lil, lof, ldf, csa/csb, lar/sar/aar,
  rck, write) test the same bit. Checked stores into the window trap
  EMEMFLT; objects named by a store or gto stay in xdata.
  Not on stc12/stc15 (.rom must end below code address 0x7F80, which
  a program over 32 KB would pass) nor mcs51 (external memory at
  0x8000). Measured on stc89 over the sweep's tests (both passing, 33):
  xdata (data + BSS) 2196 -> 1582 bytes (-28%), HEX 66021 -> 68826
  (+4.2%: 59 bytes of .cwchk/.cwin, 16 of .rdb when write is linked,
  and 3 bytes per load in the libraries), cycles -0.1% (no string copy at reset); hello.c 106
  -> 70 bytes of xdata, hello.p 131 -> 46. bug-157-i80-varargs and
  floats/constfold now fit both 256-byte parts. Every test of the plat
  suite also passes on an emulator that stops on any MOVX write at
  0x8000 or above, so no runtime writes `rom` data. stc12 is
  unchanged (doc/I51-PARITY.md).
- **M3.8 Parity sweep**: differential (level 4) over the shared C fixture set.
  Status 2026-11-30: `scripts/i51-sweep.py` builds every C test of the
  plat suite, the parity fixtures and the i51 tests with ACK and with SDCC
  `-mmcs51 --model-large` (same memory limits, SDCC's side through a small
  test library in `scripts/i51-sweep/`), runs both on emu8051-stc and
  writes `doc/I51-PARITY.md`: result with reason, bytes and cycles per
  test. On stc12 ACK passes 32 of 33 (bss: too large for 1 KB, as for
  SDCC), SDCC 26 (no brk/sbrk, no fcntl.h, no struct passing, calloc
  too large). Where both pass, ACK's images are 3.7x SDCC's size and
  5.8x its cycles; the empty program alone is 3951 bytes against 733.
  CI runs the sweep and fails on any ACK regression.
  Size/speed gate (2026-12-10): `scripts/i51-baseline.py` compares the
  sweep's `--json` output and the M4 language matrix's image sizes with
  the checked-in `tests/i51/baseline.json`. CI fails when a test grows by
  more than 8 bytes, slows by more than 0.5% (and 64 cycles), stops
  passing, or newly becomes larger than SDCC. To accept a change on
  purpose, download the run's `ack-i51-baseline-<sha>` artifact into
  `.obj/` and commit the result of
  `python3 scripts/i51-baseline.py --sweep .obj/i51-sweep.json
  --languages .obj/i51-languages/qualification.json --update`
  with the change; the failing CI step prints this command. A PR that
  trades size for speed (or the reverse) on purpose therefore carries its
  own baseline update: push once, let the gate fail, regenerate from that
  run's artifact, commit `tests/i51/baseline.json`, and say in the PR why
  the numbers moved. The gate accepts any shrink or speed-up silently, so
  refresh the baseline after improvements too, or later growth back to
  the old numbers goes unnoticed. If main moves while such a PR is open,
  regenerate after rebasing.
  Fixed on the way: Modula-2 coroutines (SemaTest) stopped with EMEMFLT
  on i51. TRANSFER saves and restores the EM stack only, but i51 keeps
  return addresses on the 8051 stack in idata; topsize/topsave/topload
  now save that too (`mach/i51/libem/hwstack.s`). SemaTest passes on
  `plat/mcs51`, the only platform with room for it.
  DoD: published pass/fail table with the failure reason for every non-pass;
  code size and cycle counts vs. SDCC recorded.
- **M3.9 Optimisation**: peephole table, register reuse; only driven by M3.8
  numbers. DoD: measured improvement, no parity regression.
  Status 2026-11-30, first round (runtime only, no code generator change):
  - The runtime is split into one object per routine at build time
    (`mach/i51/libem/split.py`), so led links only what a program uses:
    the empty program went from 3951 to 2772 bytes, every test lost about
    1 KB.
  - A cycle profile (`emu8051-run -P`, `scripts/i51-profile.py`) showed
    over half the cycles in the 16-bit stack primitives and a fifth in
    procedure entry and return. Inlining loads and stores in the hot
    routines, a one-pass frame header in `.pro`, and fast paths for
    2-byte return values took `intops` from 1.48M to 1.16M cycles.
  - Sweep against SDCC (tests both pass): size 3.69x -> 2.93x, cycles
    5.80x -> 4.60x. No parity regression.
  Second round, the code generator: a held top of stack. A 2-byte load
  (loc, lol, loe, lfr 2) whose value the next instruction consumes leaves
  it in R6:R7 instead of the EM stack in xdata; stores, compare-and-branch,
  2-byte add/subtract/multiply/shift and ret 2 take it from there, and
  arithmetic results stay held. Runtime routines learn of it through two
  bits (HIN: the top item is in R6:R7; HOUT: leave the result there);
  interrupts and unignored traps clear them. Sweep: cycles 4.60x -> 4.36x
  SDCC's; size 2.93x -> 3.00x (the runtime's held-value paths add 53
  bytes to every program).
  Found on the way, not caused by M3.9: sums.bas on stc15 already ran out
  of memory on main (a 512-byte BASIC buffer leaves the EM stack a few
  bytes short of the 32-byte gap above the heap); the parity check counts
  no-mem as a non-failure, so it went unnoticed.
  Third round, locals in idata: the translator buffers each procedure;
  a leaf (no calls, no local's address, no other frame, at most 16 bytes
  of locals) keeps its locals in idata 0x30..0x3F, shared by all leaves
  and saved by .isave, so a local load or store is one MOV and inl/del/
  zrl are inline. .push16 decrements SP with one add. A leaf loop such
  as blink's delay runs 3.2x faster (its default DELAY is recalibrated
  for 0.5 s); the sweep, whose tests are mostly not leaves, moves to
  cycles 4.31x and size 3.05x SDCC's (.isave now saves 16 more bytes).
  Fourth round, frameless leaves: a leaf copies its arguments from the
  EM stack into the idata block after its locals and keeps the entry SP
  there; it builds no frame (no .pro, no .unwind), its arguments are MOVs
  like its locals, and ret restores the SP and returns. Limits: locals,
  arguments and the saved SP within 16 bytes; ret of 0 or 2 bytes. Sweep:
  cycles 4.27x, size 3.07x SDCC's.
  Found: on the 256-byte parts core/calloc used to stop with a stack
  overflow; with less stack it now reaches calloc(1, 1), which fails for
  lack of heap, and malloc then hangs on the exhausted heap. Skipped on
  those parts in CI. Cause, found later: not malloc but this round --
  sbrk's trap handler (no locals, no calls) became a frameless leaf, and
  its rtt unwound a frame that did not exist, corrupting LB and SP on
  every caught trap. Procedures with rtt are no longer leaves; calloc
  on those parts is again a plain no-mem, and the CI skip is gone.
  Fifth round, register arguments: mach/i51/be reads the whole file
  before emitting, so every call of a procedure that is not exported and
  whose address is never taken is in view. A frameless leaf with one
  2-byte argument, all of whose calls are followed by asp 2, takes its
  argument in R6:R7 (often already there, as the held top of stack) and
  returns its result there too: the caller neither pushes the argument,
  nor pops it (asp), nor fetches the result (lfr). inc and dec work on
  the held value. Exported procedures keep the EM convention, so
  separately compiled code is unaffected. Sweep: cycles 4.19x SDCC's,
  size 3.07x.
  Sixth round: such leaves may take 4 bytes of arguments, the second
  word in R4:R5 (the caller pops it with .pop45); every call must drop
  exactly the callee's argument bytes. .loi2 (a word through a pointer)
  takes its address from and leaves its result in R6:R7. The sweep does
  not move (none of its tests has a static two-argument leaf or a .loi2
  feeding arithmetic); code like "s = mac(s, p[i])" in a loop does.
  Seventh round, a two-deep held stack: most remaining pushes were the
  first operand of an expression, forced out when the second was loaded.
  Now a second load moves R6:R7 down to R4:R5; compare-and-branch,
  2-byte arithmetic and shifts take both operands from registers (bit
  HIN2), anything else pushes R4:R5 first (.push45). Address loads
  (lae, lpi) are held loads too. Per test against the previous round: 7
  faster (to -9.5%), 6 slightly slower (to +1.0%, among them intops,
  most of the summed cycles), 13 unchanged; blink's delay loop -30% (its toggle is now about
  0.35 s at the default DELAY, the most a 16-bit DELAY gives). Sweep
  aggregate 4.20x cycles, 3.09x size.
  Not done, on purpose: register arguments for non-leaf procedures (the
  frame needs the argument in memory, so the push only moves to the
  callee, and .unwind overwrites R6:R7, so the result cannot stay
  there either), and idata frames for non-leaf procedures (a file-local
  procedure that calls out of the file, or is reached from an interrupt
  handler, can be re-entered; proving it cannot needs the whole
  program).
- **M3.11 Register allocation** (doc/I51-REGALLOC.md): a second code
  path in mach/i51/be, per procedure.
  R1, 2026-11-30: the runtime's clobber table (`mach/i51/libem/CLOBBERS`,
  checked against the sources by `scripts/i51-clobbers.py --check`), the
  new path present but off (`I51_RA`), the differential fuzz test
  `scripts/i51-fuzz.py` (40 programs: 37 agree, 3 have no reference
  because em22 traps). Images unchanged except core/brk and
  core/calloc: procedures with `rtt` are no longer frameless leaves (a
  trap handler unwinds a frame). Also fixed: em_pc overran a buffer on
  long file names in line directives (newdispose and pascalsets failed
  to build in deep checkouts).
  R2: the second path on by default: a compile-time model of the EM
  stack keeps temporaries in registers and emits 16-bit arithmetic,
  logic, compares, branches, loads and stores inline (details in
  doc/I51-REGALLOC.md). Sweep: cycles 4.20x -> 2.79x SDCC's, size 3.09x
  -> 2.72x; all 33 tests faster (-8% to -74%), 3 larger (structcopy
  +14%, calloc +7%, bug-157 +3%), the empty program 2916 -> 2599 bytes.
  R3: no change (leaves already keep variables in idata since the third
  M3.9 round). R4: a callee-saved variable pool in idata 0x40..0x4F (the
  hardware stack moves to 0x50), frameless "light" procedures with
  register arguments, temporaries kept on the hardware stack across
  calls, and one-word merge labels in R6:R7. Sweep: cycles 2.79x ->
  1.34x SDCC's, size 2.72x -> 2.68x; intops -67%, table -24%; setjmp
  +2.3% cycles, +2.8% size (it saves the whole pool); nothing else
  slower or larger. Depth of recursion: each light procedure frame
  takes 2 more hardware stack bytes per variable.
  R5: a peephole pass over the second path's output; interrupt vector
  stubs emitted by be with each C handler (`.vec_<name>`, default
  `reti` from libem), so programs without handlers link no
  .isave/.irestore; exit/read/write called directly instead of through
  .mon. Sweep: size 2.68x -> 2.21x SDCC's, cycles 1.34x -> 1.30x;
  every test smaller and none slower; the empty program 1954 bytes.
  Size rounds (2026-11-30/12-01), measured on the same sweep:
  1. libem pieces split at labels reached by LJMP/LCALL; .asp2/.asp4.
     Size 2.21x -> 2.07x; the empty program 1787 bytes.
  2. An SJMP from one libem piece into a non-adjacent one becomes an
     LJMP instead of merging everything between (one SJMP linked 36
     frame routines into every program). 2.07x -> 1.77x; empty 1409.
  3. A smaller .start (one idata clear loop, one data/BSS pass) and
     .trap; .asp6 and .aspa; 16-bit shifts by 4..7 and 12..15 inline;
     bare procedures (no locals, no frame access: no .pro, RET);
     frame addresses as a model item; SFR-window checks dropped for
     pointers with a known bound below 0xFF80 (a data label or frame
     address plus a byte, or a value ANDed with a constant).
     1.77x -> 1.65x, cycles 1.30x -> 1.29x; empty 1258.
  4. write/read/_exit in assembly (libem/mon.s) instead of
     plat/em/libsys's EM versions; pool save and restore in helpers
     (.prop, .poolld, .unwp); arguments used 3 times get a pool slot;
     a peephole storing A straight into a pool slot, DPTR or .fra
     where the code generator marks a register's last use. 1.65x ->
     1.51x, cycles 1.29x -> 1.09x (intops -20%, table -30%: writes
     were most of their overhead); empty 1079 bytes (SDCC: 733).
  5. (2026-12-01) SFR operations as single instructions: "P1 |= 1",
     "P1 &= ~m", "P1 ^= m" and SETB/CLRB become orl/anl/xrl direct or
     setb/clr/cpl (a port then reads its latch, not the pins), and a
     GETB test jb/jnb; the runtime libraries are compiled without the
     SFR window checks (be -l under ack -LIB): puts on stc12 9967 ->
     9177 bytes, printf("%d") 16168 -> 15006; float division computes
     26 quotient bits instead of 32 (floatbench -2.5% cycles). aslod -m
     refuses at link time an image whose data and BSS reach the EM stack,
     and em_pc -b records only the source's base name on i51, so a long
     path no longer changes a Pascal program's data.
  6. The C runtime (lang/cem/libcc.ansi; no code generator change). C
     starts in assembly (head_i51.s): main gets .start's arguments,
     and exit() needs no frame. exit() reaches the atexit functions
     and stdio's cleanup through hooks that only atexit() and a
     buffering stream set (on every platform), so a program links
     neither unless it uses them; ACKCONF_ATEXIT_MAX (default 32) is
     4 here. stdio is the console's: ACKCONF_WANT_STDIO_BUFFERING 0
     makes every stream unbuffered (no malloc, nothing at exit; putc
     is a call of __flushbuf, one write() per character; setvbuf can
     only select _IONBF), and stdin, stdout and stderr are separate
     objects. printf without float and long long conversions uses an
     integer-only formatter (doprnt.c: one procedure, if-chains
     instead of switches, whose case tables are xdata here, digits
     without recursion; its output is compared with the full one's on
     the host), with a 34-byte instead of a 136-byte buffer; printf
     calls it without vfprintf. Code/xdata bytes on stc89, ACK -O
     against SDCC 4.2 --model-large (before: after round 5):
       empty             860/70  -> 361/6    (SDCC 106/0)
       puts              9167/172 (too large) -> 1271/31  (SDCC 252/3)
       printf("%d")      14988/472 (too large) -> 5263/71 (SDCC 2893/57)
     (stc12: 20 bytes more each, its vector table.) Sweep: every test
     that links the C runtime 2-14% smaller and faster, none else
     changed; size 1.47x -> 1.44x SDCC's, cycles 1.82x -> 1.81x.
     core/setjmp, bug-157 and bug-164 now run on stc89 and stc15w, and
     mach/i51/tests/stdio.c (printf, puts, setvbuf) on all
     five. SDCC's sizes are not reached: what remains is the code
     generator's density (the formatter alone is about 3 KB), the
     runtime every procedure with a frame links (.pro, .unwind, .trap
     and the push/pop helpers, about 350 bytes), the 62-byte vector
     table and .start (147). On the 256-byte parts printf needs about
     100 bytes of EM stack (frames save the variable pool).
  Every test is smaller after each round; cycles are equal or lower
  for all but core/setjmp (+1.3% in round 4: it saves the whole pool,
  now in a loop) and core/bss (a no-mem stop at reset, +256 clocks for
  the idata clear). Not done: a cheaper form of the remaining window
  checks (a call is 5 bytes smaller and 4 cycles slower; left inline),
  and using DPL/DPH directly as an operand of a label or frame address
  in arithmetic.
- **M3.10 Floating point**: done (2026-12-01). float, double and Pascal
  real are IEEE-754 binary32 (double is 4 bytes, as with SDCC's 8051
  targets); libem/float.s implements adf sbf mlf dvf ngf cmf fif fef zrf
  cif cuf cfi cfu cff, written from the standard: round to nearest even,
  denormals flushed to zero, inf/NaN propagated, x/0 = inf without a
  trap (mach/i51/README section 10). Integer-only programs link none of
  it: every integer test has the same size and cycles as before. printf
  and scanf with %e %f %g are opt-in (ack -fp, libfp.a: about 19 KB of
  code and 0.8 KB of data, so for the parts with enough xdata).
  Fixtures: mach/i51/tests/float.c (arithmetic, ties, zeros, overflow,
  underflow, NaN, conversions both ways, modf/frexp/ldexp), floatbench.c
  (a workload with a host-computed checksum), floatio.c (-fp; mcs51) and
  tests/plat/floats, on all five platforms where they fit;
  scripts/i51-float-diff.py checks + - * /, comparisons and conversions
  bit for bit against exact binary32 arithmetic on random operands
  (160,000 results, no difference). Against SDCC 4.2.0 on stc12, per
  operation including the EM stack traffic: add 372 / 246 cycles, mul
  543 / 267, div 1921 / 1239, long->float 422 / 218, float->long
  810 / 435, compare 546 / 200; floatbench 4826 / 3862 bytes and
  1.13M / 0.47M cycles. Since then the second code path keeps 4-byte
  values in R4..R7 and R0..R3 (doc/I51-REGALLOC.md): floatbench 4850
  bytes and 0.88M cycles. Open: the rest of the cycle gap is in the
  routines themselves (unpacking, the multiply and divide loops), NaN
  comparisons are not unordered (cmf gives 1).
- **M3.12 Variables in internal RAM**: done (2026-12-01; mach/i51/README,
  sections 2 and 4). mach/i51/be reads the whole file, so it sees every
  reference to a data object; one whose references are all loe ste ine
  dee zre lde sde, or lae directly followed by loi/sti of 1, 2 or 4
  bytes, at constant offsets inside it, with no address of it in data
  and no exa (C: file statics and static locals whose address is never
  taken) moves to idata -- the most referenced per byte first, up to 24
  bytes per file; none in the libraries (be -l) or with be -x (ack
  -Rbe-x). A name ending in `__idata` (`IDATA(name)` in <i51code.h>)
  moves in every file that names it, exported or not; taking its
  address stops the compiler. References become MOV direct (a word
  load 4 bytes instead of MOV DPTR + .loe, ine an inline inc with
  carry); a peephole folds "x += K", "c++", "c |= M" on such a
  variable into inc/dec/orl/anl/xrl/add on the address itself;
  4-byte variables go through .ldi4/.sdi4. Layout: sections .idata
  (initialised) and .ibss after libend's .end, linked at IDATA0 = 0x50
  (descr -b5:0x50); a lone bss shrinks to the bytes accessed (a char
  is one byte). start.s clears idata up to endibss, copies .idata's
  values from code memory (aslod writes them after DATA's; 16 bytes of
  startup code) and starts the hardware stack at endibss; hwstack.s
  (coroutines) uses endibss. aslod -i 0x90 refuses programs whose idata
  variables pass 0x8F (0x80 since M3.13: MOV direct reaches the SFRs
  from there), and .pro now traps ESTACK when a body's hardware
  SP would pass HWMAX = 0xDF (6 bytes, 3 cycles per framed call) -- there
  was no hardware-stack check before. i51-debuginfo.py reports these
  variables in space "iram" (the M5.2 scheduler's bw_ms and task states
  are file statics, so they land there; test-i51-debuginfo.py checks
  it). Found on the way: libobject's wr_outsect wrote the bytes of a
  section above 2 to the wrong place when the section before it had a
  part of its own (0 or 1) -- no back end had data in two shared
  sections before; fixed for all.
  Measured (fixtures: mach/i51/tests/idata.c, and irq.c's handler now
  counts in a file static too): idata.c on stc12 3113 -> 2965 bytes
  (-4.8%), 15616 -> 14912 cycles, xdata 142 -> 117 bytes; floatbench
  (one static uint32_t) -0.4% cycles, +20 bytes; on stc89, over the 36
  sweep tests that pass there, xdata 1943 -> 1916 bytes and code -168
  bytes against be -x. The sweep moves little (same 32 tests: size
  1.46x -> 1.48x SDCC's, cycles 1.82x -> 1.81x): its fixtures use
  exported globals, which other files could reach, so they stay in
  xdata, and every program pays the copy loop and the .pro check
  (+25 bytes; the empty test 1079 -> 1104). Not done: moving exported globals automatically (only
  the linker sees all users; a link-time check of 16-bit relocations
  against .idata symbols would make it safe), and a bit-addressable
  area for flags.

- **M3.13 Static frames**: done (2026-12-02; mach/i51/README, section 4;
  mach/i51/be/ovl.h, util/led/ovl.c). A procedure that needs an EM frame
  is emitted twice, a static variant and the frame variant, and the
  linker keeps one. The static variant keeps the front end's word
  register candidates in an idata block (MOV direct, as the pool), its
  other locals in an xdata block ("MOV DPTR,#block+k" instead of "MOV
  DPTR,#k; LCALL .lbadd"), copies its arguments there at entry (or, if
  it takes an argument's address -- varargs -- reaches them in place
  through the entry SP), saves nothing and returns with RET. led -O
  reads the whole program before linking it, choosing archive members as
  the link will, builds the call graph (be's procedures and thunks are
  units, any other module one unit that may call every procedure whose
  address is taken), and keeps a static variant only for a procedure in
  no cycle, that cannot reach a coroutine switch (topsave/topload and
  top_save/top_load copy the EM stack: Occam's PAR forks that way, which
  test-occam-i51.py caught when the first version relied on the cycles
  alone) and that the program or the interrupt handlers reach, not
  both; every other procedure, and every procedure in a link without
  -O, keeps its frame. Blocks overlay along the graph (procedures live together
  never share a byte; the handlers' blocks follow the program's): xdata
  ones at the start of bss, idata ones from 0x50 with the idata
  variables after them, all below 0x80 -- which also fixes the idata
  limit: aslod -i was 0x90, but MOV direct reaches the SFRs from 0x80,
  so variables there read P0, SP, DPL... (now refused at link time). led
  deletes the variant not kept and the thunks only it called; a case
  table both variants share points into the one kept; the outliner
  counts a run in a procedure's two variants once. Where the static
  variant is larger (its addresses are its own, so it shares fewer
  runs), led counts the image both ways and keeps the smaller, the frame
  routines (.pro, .unwind, the pool routines) included only if a frame
  stays. scripts/i51-debuginfo.py's map says where each procedure's
  locals are; mach/i51/tests/frames.c and recurse.c check static frames,
  their overlay and capacity fallback, varargs, recursion (direct,
  mutual, through a pointer) and longjmp on all five platforms.
  Measured (stc12 sweep, CI): over the 33 tests both compilers passed
  before, ACK's images are 1.01x SDCC's size (1.15x before) and take
  1.46x its cycles (1.49x); 51484 -> 45204 bytes (-12.2%), none larger,
  and 16 of them now at or below SDCC's size; the empty program 895 ->
  714 bytes (SDCC: 733) -- it links no frame routines any more. Over all
  43 tests ACK passed before, 83510 -> 75468 bytes. Cycles: 18 tests
  faster (structcopy -42%, utf8 -32%, calloc -32%, wide -25%), 3 the
  same; 21 that run few procedures take 64 or 128 more (the startup
  clears the static blocks, in idata and bss), bug-164 1152 more (its
  128-byte local array is now a static block it clears). frames.c is
  1.15x SDCC's size; SDCC fails recurse.c (its locals are static unless
  --stack-auto).
  Not done: placing the idata blocks in the variable pool's 0x40..0x4F
  when no frame stays; overlaying the arguments of exported procedures
  with the caller's pushes (an ABI change, the next item).

- **M3.14 Register arguments for exported procedures**: measured, not
  done (2026-12-02). Over the 47 linked sweep images (108,558 bytes)
  after M3.13 the stack-argument machinery is 358 calls of the asp
  routines (~1,200 bytes), 1,281 calls of the push routines and 122
  argument copies at entry (~850 bytes). Registers would take the first
  two argument words only (the rest stay pushed and dropped), need a
  second entry point in every exported procedure (pointers and assembly
  keep the stack convention: 3 to 9 bytes each), and every C-callable
  assembly routine would need a register entry -- or more link-time
  rewriting in led to fall back where one is missing. Net about 1,000 to
  1,500 bytes, 1 to 1.5% of the image, for an ABI change: not worth it
  now.
- **M3.15 Constant folding**: done (2026-12-02; mach/i51/be/fold.h).
  ego never ran its -O3 phases on i51: em_ego took a bare -O (ack
  passes "-O -O3" as two flags) with the next argument as its level, so
  "-O -O3" ran -O2's phases, and common subexpressions and constant
  propagation need a machine description, which i51 lacked. Now em_ego
  takes a bare -O without an argument, util/ego/descr/i51.descr (the
  2-byte cost tables, no registers to allocate) is passed by the five
  descrs, and the C front end marks a short of word size as a register
  candidate like an int (on every target; on i51 uint16_t and int16_t
  variables can then live in the pool and ego tracks them across calls).
  be folds what ego leaves: words and longs through arithmetic, logic,
  shifts, comparisons and conversions as the runtime computes them,
  branches on known values (the code a known branch skips goes), dead
  stores to locals, calls of trivial procedures of the file (a load or
  constant returned) and the static procedures nothing calls any more;
  a procedure left without locals is bare instead of a leaf. The fold
  stops at anything that would trap (division by zero, shifts out of
  range). Measured (stc12 sweep, CI): foldoverflow 1695 -> 724 bytes
  (SDCC 742), foldcii 1726 -> 1387 (1025), table -107, calloc -57; over
  the 34 tests both compilers passed before, ACK's images go from 1.02x
  to 0.99x SDCC's size and 1.45x to 1.44x its cycles. bug-203 (which
  exercises ego's strength reduction, now actually run) is 32 bytes
  larger and a third faster; nothing else is larger.
  mach/i51/tests/fold.c checks the folds at -O3 against the runtime's
  results on all five platforms.
- **M3.16 Local arrays initialised with an odd size**: done (2026-12-02;
  lang/cem/cemcom.ansi/code.c, all targets). `char s[] = "abc..."` of a
  size that is not a word multiple was loaded onto the stack and stored
  back, each with a byte loop. The C front end now copies the words with
  one blm and the odd bytes after them with loi/sti, when the local is
  word aligned (a local whose size the initialiser gives is allocated so).
  Measured (stc12 sweep, CI): utf8 1100 -> 1013 bytes (SDCC 866) and
  4224 -> 3008 cycles, wide 1070 -> 933 (910) and 3520 -> 2624 (now
  below SDCC's 2688); tests/plat/core/localinit checks sizes 3 to 9 and
  the neighbouring locals on every target (1835 bytes, SDCC 1316: its
  known-size odd local still takes the old path).
- **M3.17 Float runtime cycles**: done (2026-12-03; mach/i51/libem/float.s,
  arith4.s). Division is a restoring division with the remainder in
  R1..R3. Most steps are decided by comparing the high bytes alone, and
  the quotient is collected a byte at a time. The dividend is scaled
  first so that the first quotient bit is 1, and a 25th step gives the
  round bit (before: 26 steps on .t8...tb, then a 6-bit realignment).
  Multiplication adds one row of MUL AB products for each nonzero byte
  of b, and swaps the operands when only a has a significand of 8 bits
  or fewer (0.5, small integers), so one row is enough. .fpk returns
  early when the significand is already normalised, counts its shifts
  instead of decrementing the exponent each time, and rounds by
  incrementing in place. The register forms unpack b straight from
  R0..R3, with no exchange and copy. In arith4.s, .mul32 multiplies row
  by row with MUL AB (10 byte products instead of 32 shift-and-add
  steps), and .shr4 shifts whole bytes before single bits (h >> 31 in
  floatbench). Results stay bit-exact: i51-float-diff passes, and so
  does a variant with significands masked to 8 or 16 bits, which
  exercises the short rows. Measured (stc12, CI): floatbench
  4010 -> 4079 bytes (SDCC 3862) and 840768 -> 574784 cycles
  (SDCC 466880): 1.80x -> 1.23x SDCC's cycles, 1.04x -> 1.06x its size;
  the same cycles on stc15 (4037 -> 4106 bytes). float.c 6897 -> 6977
  bytes, 73856 -> 66944 cycles; floatio (mcs51, -fp) 26173 -> 26254
  bytes, 45.8M -> 43.1M clocks; mulminus1 998 -> 976 bytes, 5056 -> 3264
  cycles; intops 168384 -> 157248 cycles; andbool +23 bytes (.shr4). Over
  the sweep, ACK's images stay at 1.00x SDCC's size (49882 -> 49969 bytes
  against 49867) and take 1.12x its cycles (1.44x before).
  Not done: floatbench still takes 1.23x SDCC's cycles. About 250K of
  its 575K cycles are spent outside the float runtime (EM stack traffic,
  .xcopy, .ld32b, .sfarg), and division alone takes 104K. An unrolled
  24x24 multiply would save about 28K cycles but was left out because it
  costs about 75 bytes.

- **M3.18 Per-test size gaps**: done (2026-12-03). Measured (stc12
  sweep, CI): over the 36 tests both compilers passed before, ACK's
  images go from 1.00x to 0.95x SDCC's size (49969 -> 47524 bytes
  against 49867) and from 1.12x to 1.05x its cycles; 19 of them are now
  at or below SDCC's size (16 before).
  - lang/cem/cemcom.ansi/idf.c: locals larger than a word are word
    aligned, so a known-size initialised array (char k7[7] = "xyz")
    takes the M3.16 blm copy too.
  - mach/i51/be/fold.h: the branch folds of M3.15 never fired (be reads
    a branch's label as a constant); they now do, labels nothing jumps
    to any more go, and a trivial procedure whose branch folded is
    inlined. A long expression of which a conversion keeps only the low
    word or byte is computed in words (widenings go, long constants and
    loads become word ones, adi ... xor of 4 become ones of 2). Signed
    division and remainder of negative constants fold (the runtime
    truncates toward zero). cms 2 tested only for zero is an xor 2.
  - mach/i51/be/ra.h: a long shifted by a constant of 8 or more moves
    whole bytes inline and calls the bit loop for the rest; .shr4 is a
    bit loop again (M3.17's byte step cost every program 23 bytes).
    4-byte idata variables are loaded and stored with MOV direct in the
    register path (before: .ldi4/.sdi4 and the stack forms).
  - mach/i51/libem: .csa and .csb no longer link each other; .blmf, a
    forward-only copy, for blm from a data label to a local or another
    label; .xcopy counts with DJNZ.
  - lang/cem/libcc.ansi/i51/strcmp.s: strcmp in 54 bytes (189 in C).
  - mach/i51/tests/narrow.c checks the narrowing and every constant long
    shift count; fold.c gains negative divisions.
  Per test (bytes, cycles; SDCC in brackets): localinit 1835 -> 1327
  (1316), 10304 -> 7296; foldcii 1387 -> 1022 (1025), 4032 -> 3072;
  andbool 2096 -> 1847 (1762), 6080 -> 5248; floatbench 4079 -> 3928
  (3862), 574784 -> 526592 (466880); fold.c 1067 -> 776 (816); idata
  2118 -> 1779 (1478), 12800 -> 11008; csa 1189 -> 1124 and csb 1197 ->
  1117 (948); utf8 1013 -> 961 (866); wide 933 -> 848 (910); frames
  3412 -> 3243 (2956).
  Not done: setjmp (1.26x: longjmp and .blm in libc), idata (1.20x),
  csa/csb (1.18x: the EM case runtime against inline tables), frames
  and andbool (1.15x), utf8 (1.11x). A looped .fm8 or product clear in
  float.s would save 5 to 18 bytes for 9K to 17K cycles: left out.

- **M3.19 More per-test size gaps**: done (2026-12-03). Measured (stc12
  sweep, CI): over the 37 tests both compilers passed before, ACK's
  images go from 0.85x to 0.82x SDCC's size (52369 -> 50481 bytes
  against 61942) and from 1.08x to 1.07x its cycles (963136 -> 949120
  against 890304); 26 of them are now at or below SDCC's size (20
  before). With the new cases.c, 38 tests: 0.83x and 1.07x (the table
  in doc/I51-PARITY.md). No test grows but narrow (+1 byte, thunks); no test takes
  more cycles.
  - mach/i51/be/case.h, ra.h: "lae .D<n>; csa 2" or "csb 2" on a rom
    descriptor nothing else names, with a default and at most 12 other
    targets, is a compare chain: the high byte once per group of values
    that share it, then the low byte by XOR with the difference to the
    value before, "jz" to the target. The descriptor is not emitted and
    no case runtime is linked. A rom of one code label that is loaded
    (cemcom's resume address for __setjmp) is the label's address.
  - lang/cem/libcc.ansi/i51/setjmp.s: __setjmp and longjmp in assembly
    (97 bytes; setjmp.e took 178 and linked .blm and .gto). No
    frame: the buffer keeps the resume address, SP, LB and the hardware
    SP, and longjmp restores them itself. head_i51.s no longer stores the
    hardware SP in .start's frame for .gto (11 bytes in every C program
    with main).
  - mach/i51/be/ra.h: file variables in idata and .fra are model items
    read where they are used (VL with a symbol), and read before any
    instruction that may store or call. An add, subtract or logic result
    that is only stored as a byte computes the low byte. A label plus a
    value adds the label's bytes from DPTR. teq/tne/tlt/tge work on any
    word (!x no longer links .teq and .cmp32). xor/and/or 4 put a
    constant on top. "lde X; dup 4; cmf 4" loads X twice instead of
    linking .dup4 and the block copy.
  - Peephole: a move into R0..R5 that nothing reads before the next EM
    label, a jump to one, the next move into it or (R0..R3) a C call
    goes; "mov rN,a ... mov a,rN" with constant loads between (the old
    rule for the adjacent pair never fired: wrong offsets); the dead-move
    fold also stores into idata variables.
  - Thunks: an entry inside a longer thunk only if that thunk stays
    whenever its new callers do; led keeps or drops a thunk whole, and a
    frame variant's thunk could link frame routines into a program whose
    procedures all kept their static variants.
  - util/led/ovl.c: when choosing static or frame variants, runtime
    modules that only variants call count like thunks.
  - mach/i51/tests/cases.c checks the case shapes (dense, sparse, several
    high bytes, negative, a char index, a constant index, a table left to
    the runtime), the byte sums, lazy reads around calls and setjmp.
  Per test (bytes, cycles; SDCC in brackets): setjmp 2096 -> 1676
  (1670), 23232 -> 17600 (8704); idata 1779 -> 1680 (1478); csa 1124 ->
  937 and csb 1117 -> 948 (948), 5120 and 5696 -> 3008 (2688); frames
  3243 -> 3211 (2956); andbool 1847 -> 1823 (1762); utf8 961 -> 917 (866);
  bug-62 1083 -> 981 (1004); doublecmp 1288 -> 1079 (1183), 4928 -> 4160
  (3008); localinit 1327 -> 1274 (1316); recurse 2219 -> 1799 (1838).
  Not done: register arguments for exported procedures (an ABI change,
  deferred). Still above SDCC: frames (1.09x: frames that must stay,
  .prop's checks), idata (1.14x: long arithmetic through the runtime),
  andbool and utf8 (1.03x, 1.06x), from_ui_to_d (1.06x: .fcmf; an
  equality-only routine saved 64 bytes there but cost 55 where both
  compares are linked: left out), floatbench, bug-164, bug-310 (C startup
  and exit, 20 bytes), volatile, setjmp (6 bytes: a setjmp target saves
  all 16 pool bytes). Cycles: setjmp (2.0x, the frame and pool copy of
  the target), narrow (1.79x), table (1.58x), intrem (1.44x).
- **M3.20 Cycles first, then size**: done (2026-12-03). Measured (stc12
  sweep, CI): over the 38 tests both compilers pass, ACK's images go from
  1.07x to 1.00x SDCC's cycles (959040 -> 893120 against 896064) and stay
  at 0.82x its size (53110 -> 53005 bytes against 64302); 27 of them are
  at or below SDCC's size (26 before).
  - mach/i51/be/ra.h, lang/cem/libcc.ansi/i51/setjmp.s: __setjmp keeps
    the 16 pool bytes in the jmp_buf (23 bytes on i51, setjmp.h) and
    longjmp puts them back, so a procedure that calls setjmp saves only
    the pool slots it uses, not the whole pool on every call, and its
    word arguments may live there (the C front end gives it no register
    messages). lil/sil on a pool variable go through the pointer in the
    pool instead of .lil/.sil on the frame.
  - A multiply by a byte constant with values live in registers below is
    two MUL AB (.mul16 would push them); code_read8/code_read16 are MOVC
    in place; cms 4 against 0 ORs the bytes; minus a 4-byte constant is
    .adi4 with its negative (one routine less to link).
  - libem: .sl4/.sr4i/.sr4u (long shifts by a run-time count) move whole
    bytes before the bit loop; .udiv16 divides a byte by a byte with DIV
    AB.
  - mach/i51/tests/hot.c checks these paths (SDCC fails it: its
    functions are not reentrant without --stack-auto; too large for
    stc89 and stc15w).
  Per test (bytes, cycles; SDCC in brackets): setjmp 1676 -> 1640
  (1670), 17600 -> 11712 (8704); narrow 4846 -> 4876 (12075), 69440 ->
  46592 (38720); table 934 -> 778 (1318), 22592 -> 11264 (14272); intrem
  1356 -> 1368 (1585), 9152 -> 4032 (6336); intdiv 9152 -> 4032; bytediv
  5120 -> 2944; frames 10112 -> 9280 (8576); intops 156032 -> 147584;
  floatbench 3913 -> 3879 (3862), 526016 -> 521408; idata 1680 -> 1654
  (1478). Costs: the shift and divide fast paths add 12 to 30 bytes where
  linked (andbool 1823 -> 1840, volatile 1300 -> 1314, intops 2250 ->
  2293); cases and recurse take 512 and 256 more cycles (their setjmp
  copies the pool, and the bigger jmp_buf is cleared at reset).
  Not done: register arguments (deferred). A faster data copy and BSS
  clear in .start saved 130 to 500 cycles per test but cost 18 bytes in
  every program: left out. Still above SDCC in cycles: cases (1.81x),
  doublecmp, from_si_to_d, localinit, andbool, from_ui_to_d (1.3x to
  1.4x, mostly .start's data copy, strcmp, conversions), setjmp (1.35x),
  intshift (1.29x). In size: idata (1.12x, long compares through
  .cms4), frames (1.09x), utf8 (1.06x), from_ui_to_d (1.06x), bug-164,
  andbool, bug-310 (C startup and exit), volatile.
- **M3.21 Every test at SDCC's size, then cycles**: done (2026-12-03).
  Measured (stc12 sweep, CI): over the 38 tests of M3.20, ACK's images
  go from 0.82x to 0.80x SDCC's size (53005 -> 51501 bytes against
  64302) and from 1.00x to 0.96x its cycles (893120 -> 862080 against
  896064); 35 of them are at or below SDCC's size (27 before). With
  the new test (peep.c, which SDCC also passes) the sweep counts 39.
  - mach/i51/libem/start.s: on the STC12 and STC15 the data copy keeps
    the source in the second data pointer (AUXR1.DPS) instead of
    saving and reloading DPTR for every byte, and both loops test at
    the bottom: 16 bytes less in every program and the empty test
    2304 -> 1728 cycles. Other parts keep the one-pointer loop.
  - mach/i51/be (peephole, ra.h): registers R0..R5 followed through
    jumps to the peephole's own labels and past runtime calls that
    read none of them; an instruction that only sets A (and the carry)
    goes when both are set again before any read, or at an EM label;
    stores into a static variant's or a leaf's own variables before
    its ret go; a word in RAM plus or minus one is inc/dec with a
    carry test, plus a byte the low byte's add and jnc around inc
    (outside the library, whose plain sequences are shared as thunks);
    known zero registers fold into clr a; a register that only carries
    a byte from one direct address to another is dropped.
  - ldc K; cms 4; zeq/zne compares the bytes with cjne while a file
    has at most five such compares (more cost more than .cms4); float
    equality against a constant compares bits: against 0 every byte
    but the sign, against another finite value like a long when no
    .cmf4 is left in the file (NaN and infinite constants keep .cmf4).
  - Short copies from a data label (blm of 1 to 255 bytes to a local
    or another label) go through .bcopy (DPTR, R2:R3, R1) instead of
    pushing both addresses for .blmf, .pop16 and .xcopy; an array of
    odd size initialised from a string is one blm. A leaf takes three
    or more argument bytes with .sfargi instead of an unrolled copy. A
    long made from a word known not to be negative gets a zero high
    word.
  - mach/i51/tests/peep.c checks these paths.
  Per test (bytes, cycles; SDCC in brackets): utf8 917 -> 822 (866),
  2944 -> 2112; from_ui_to_d 1198 -> 1016 (1133), 3776 -> 2496 (2880);
  from_si_to_d 1226 -> 1050 (1226), 4544 -> 2944 (3264); andbool 1840
  -> 1762 (1762), 5248 -> 4288 (3968); volatile 1314 -> 1270 (1285);
  bug-164 775 -> 741 (741); bug-310 753 -> 731 (733); localinit 1274 ->
  1154 (1316), 7232 -> 5312 (5440); idata 1654 -> 1616 (1478); frames
  3223 -> 3197 (2956); cases 2624 -> 2600 (2360), 10432 -> 9344 (5760);
  intshift 4288 -> 3584 (3328); doublecmp 4160 -> 3456 (3008). Every
  test is smaller and no slower than before.
  Not done: register arguments (deferred). Still above SDCC in size:
  idata (1.09x: many small word and long operations on variables in
  idata), frames (1.08x: procedures that keep frames by design) and
  cases (1.10x: main has a frame because it calls setjmp, and setjmp
  and longjmp are larger). In cycles: cases (1.62x, the same frame and
  setjmp), narrow (1.18x), doublecmp (1.15x, .cmf4 on two variables),
  setjmp (1.14x), floatbench (1.11x), intshift and andbool (1.08x)
  and the new peep.c (1.76x: its loops on words in a static variant's
  block). Clearing only the runtime state and .ibss at reset (not the
  leaf, pool and static frame blocks) would save about 150 cycles per
  program but costs 9 bytes in each: left out.
- **M3.22 Frames, idata and loops**: done (2026-12-04). Measured
  (stc12 sweep, CI): over the 40 tests both compilers passed before
  (M3.21's 39 and intdivmin), ACK's images go from 0.80x to 0.79x SDCC's
  size (55642 -> 54783 bytes against 69620) and from 0.96x to 0.93x its
  cycles (901120 -> 870080 against 935168); 38 of them are at or below
  SDCC's size (37 before). With the new loops.c the sweep counts 41
  (0.79x, 0.93x).
  - mach/i51/be/fold.h: a local word or byte stored once from a
    constant in a procedure's entry code, and otherwise only read,
    becomes the constant ("int k = 3;"; ego does it at -O2 and up), and
    so does a word of data nothing writes ("static int* const p = &x;").
  - mach/i51/be/ovl.h: a static variant keeps its byte locals (every
    access one byte, no address taken) in its idata block after the
    word variables, and a byte access to an argument reads the
    argument's word in place, so char parameters no longer keep the
    arguments on the EM stack behind the entry SP.
  - mach/i51/be (peephole, be.c): a loop with its test at the top takes
    it to the bottom (one jump a pass, not two); outlining leaves short
    loops (30 lines) alone and takes runs of up to 18 lines; a thunk
    ending in a runtime call jumps to it; the window test of a pointer
    is a call of .dpwin (3 bytes, not 8); a word in RAM minus one or a
    byte is dec/jnc in place, and at the end of a short loop plus or
    minus one too (the liveness of A and C now passes sjmp/ljmp to an
    EM label: a prefix compare matched one byte too many); idata
    variables the file never accesses as volatile (cemcom.ansi's nop)
    lose stores a later store replaces and reads right after their
    store; a register's reload of what it just stored goes; mov rN,X;
    mov a,rN is mov a,X; constant A arithmetic folds; a constant pushed
    before a jump to a label that pops it passes in R6:R7. The line
    labels of -Gline are kept beside the peephole's lines, so they
    change no code.
  - libem: on the STC12 and STC15 .xcopy, .bcopy and .sfarg keep the
    source in one data pointer and the destination in the other
    (AUXR1.DPS), and .isave/.irestore keep the data pointer a handler
    does not see; the bit loops of the shifts and rotates (.sl4, .sli2,
    .sri2, .sru2, .rol2, .ror2, .rol4, .ror4) count with DJNZ, a left
    shift doubles with ADD; one call flushes a subnormal and tests for a
    NaN before a float compare.
  - mach/i51/tests/loops.c checks these paths; irq.c copies blocks in
    the handler and in main at once.
  Per test (bytes, cycles; SDCC in brackets): frames 3197 -> 2770
  (2956), 8640 -> 7616 (8576); cases 2600 -> 2486 (2360), 9344 -> 8384
  (5760); idata 1616 -> 1561 (1478), 9856 -> 8896 (13184); peep 2740 ->
  2712 (2804), 31936 -> 23552 (18112); narrow 4832 -> 4794 (12075),
  45760 -> 43968 (38720); floatbench 519488 -> 502912 (466880);
  doublecmp 1057 -> 1050 (1183), 3456 -> 3392 (3008); andbool 1762 ->
  1734 (1762), 4288 -> 4224 (3968); localinit 5312 -> 4992 (5440);
  bug-62 959 -> 914 (1004). Costs: setjmp takes 192 more cycles (9920
  -> 10112 against 8704: its pointer tests are calls now) and bug-203
  64 more; bytediv 6 more bytes (1081 -> 1087), table 4, floatbench 1
  (outlining shares less); a program with interrupt handlers on the
  STC12 and STC15 takes 20 bytes more for the second data pointer.
  Not done: register arguments (deferred). Still above SDCC in size:
  idata (1.06x: long operations on idata through R4..R7 and the
  runtime) and cases (1.05x: main's frame for setjmp). In cycles: cases
  (1.46x), peep (1.30x: words in a static variant's block, not
  registers), setjmp (1.16x), doublecmp (1.13x, .cmf4 on two
  variables), narrow (1.14x, the bit loops of shifts by a run-time
  count), floatbench (1.08x, .fdiv), intshift (1.08x), andbool (1.06x);
  in the small tests .start (data copy and idata clear) is a third of
  the cycles. Tried and left out: the inline pointer test in short
  loops again (5 bytes in every program: writehex's loop), .lbn for
  frame offsets (the routine costs more than the byte a site saves),
  no outlining in loops of any length (300 bytes more).
- **M3.23 Reset, setjmp locals and longs in idata**: done (2026-12-09;
  round 6, #156 in #168). Measured (stc12 sweep, CI at 1cec7bc96): over
  the 41 tests both compilers passed in M3.22, ACK's images go from
  57774 to 57683 bytes against SDCC's 72762 (0.79x either way) and its
  cycles from 901312 to 892160 against 966848 (0.93x -> 0.92x); 39 of
  them are at or below SDCC's size, as before. With the new tests the
  sweep has ACK passing 58 of 60 and SDCC 44; over the 44 both pass,
  0.80x the size and 0.92x the cycles. The empty test is 685 bytes and
  1536 cycles (686, 1728).
  - libem/start.s: reset no longer clears idata from 0x01 to the
    hardware stack. It clears 0x16..0x2F (trap handler and mask,
    scratch, HIN/HOUT/HIN2) in an 8-byte loop and the uninitialised
    idata variables (.ibss) in the loop that copies the initialised
    ones; the data copy counts its bytes in R5:R4 with two DJNZ
    (DATA0 in i51.h: 0x10, or 2 on the STC15W and STC89) and switches
    AUXR1.DPS with INC/DEC. Moving the trap state to xdata BSS was
    tried and reverted: its 4 bytes put the stc12 Occam channels test
    over its stack limit.
  - mach/i51/be (be.c, ra.h): a procedure that calls setjmp keeps its
    word locals in the pool, as its word arguments before; a local the
    front end marks volatile (its nop after the access, noted before
    folding) stays in the frame, and a nop after no access keeps every
    argument and local there. A local's address used at once by one
    load or store covers that many bytes; any other use keeps every
    word above it in the frame. With #150's rule, a procedure with a
    volatile access keeps its arguments in the frame; its word locals
    go by the access each nop follows.
  - mach/i51/be/ra.h: a long in idata changed by a constant (and, ior,
    xor, adi, sbi 4, ngi 4) is changed in place with anl/orl/xrl
    direct,#c or through A byte by byte, not loaded into R4..R7 and
    stored back; a sum carries into the high bytes with INC up to the
    first byte that does not wrap. A kept result (dup 4) is read back.
  - Tried and reverted: loading a signed compare's right high byte into
    B once before a rotated loop. A jump into the body bypassed it and
    reached the back-edge test with a stale B; the full test stays at
    the bottom, and mach/i51/tests/loopentry.c enters such loops both
    ways across the signed limits.
  - New tests: reset.c (restart with dirty variables), setjmplocal.c,
    idata4.c (longs in idata, values from another procedure so neither
    compiler folds them), loopentry.c; #150's setjmpvolatile.c is in
    the sweep now too.
  Per test (bytes, cycles; SDCC in brackets): cases 2486 -> 2449
  (2360), 8384 -> 7104 (5760); idata 1561 -> 1546 (1478), 8896 -> 8768
  (13184); hot 4765 -> 4746 (5858), 134080 -> 133568 (208640); frames
  7616 -> 7296 (8576) cycles; every program 1 byte and 192 to 320
  cycles less at reset. No test grew. Still above SDCC in size: idata4
  (1.07x), idata (1.05x), cases (1.04x), reset (1.01x). In cycles:
  peep (1.29x), cases (1.23x), setjmp (1.13x), narrow (1.13x),
  setjmpvolatile (1.09x), floatbench (1.08x), doublecmp (1.06x),
  andbool and intshift (1.02x). Not done: register arguments (a
  separate lane).
  Re-baseline on main at 97562156e (448 commits after round 6): no i51
  source changed; the C/C++ CI's i51 suite fails one test, stc12
  core/newdispose (": error number 17", EHEAP), from #237 (Pascal Wave
  12). lang/pc/comp/main.c now builds SysUtils' TFormatSettings in every
  non-strict program, and its ArraySizes calls emit six array
  descriptors (42 bytes of data, newdispose's data section 26 -> 68),
  which leaves NEW no room on the stc12. The fix belongs in the Pascal
  front end (build the type only for `uses sysutils`, or emit its
  descriptors on use). The later i51 steps (float, clobbers, fuzz,
  debug info, assembler checks, parity sweep) were skipped there; the
  numbers above are from the last green run, which differs from 97562156e
  only in #237.
- **M3.24 Register arguments for exported procedures**: done (2026-12-09;
  M3.14's deferred ABI change). Measured (stc12 sweep, locally with the
  CI artifact of 1cec7bc96 and the libraries rebuilt): over the 44 tests
  both compilers pass, ACK's images go from 61671 to 60599 bytes (-1.7%,
  0.80x -> 0.79x SDCC's) and its cycles from 903360 to 901184 (-0.24%,
  0.92x); over all 58 tests ACK passes, 100338 -> 98980 bytes (-1.4%)
  and 14804032 -> 14799232 cycles. The empty test is 667 bytes (685).
  - ABI (mach/i51/README section 4): a direct call that drops 2 or 4
    argument bytes of an exported or external procedure passes them in
    R6:R7 and R4:R5 to .R2_<name> or .R4_<name> (by the asp: the
    callee may read more, from the EM stack); _<name> keeps the EM convention for
    pointers, assembly and everything else. The register entry is an
    alias, native (leaves and light procedures, which now may be
    exported), the static variant's own (stores into its block; the frame
    variant gets a tail that led moves the entry to), or a push of the
    registers by .rfrm2/.rfrm4 right before _<name> (varargs, an
    argument's address, LB or SP in the open, more than 4 bytes). The
    result stays in .fra.
  - util/led/ovl.c: pass 0 notes which entries a relocation reaches;
    pass 1 drops the unused one's prefix (argument loads, lcall .rfrmN,
    the .OR_ tail) and moves the register entries to the kept variant
    (or forgets them with the tail when nothing reaches them: the first
    CI run failed there, on the Occam runtime). top_size and topsize
    keep the EM entry: they measure the hardware stack under them.
    led's choice between the variants counts a variant's size without
    the entry code pass 1 then drops (the static variant's argument
    loads, the frame variant's .OR_ tail).
  - mach/i51/be: the outliner may end a thunk with a register-entry call
    (it jumps to it, so the callee runs without a thunk's return
    address); strcmp has a register entry.
  - Tests: mach/i51/tests/regargs.c (every kind of entry, direct and
    through pointers, varargs, &arg, recursion, setjmp, the assembly
    strcmp), regargirq.c (the same procedures from a Timer 0 handler and
    the program at once, so they keep their frames). i51-fuzz agrees
    (38/38).
  Per test: every image smaller except stdio (+12 bytes, 4620 -> 4632:
  __flushbuf keeps its frame variant and links .rfrm4; 832 cycles
  fewer); cycles: brk, sfr and setjmpvolatile +64 (one tick of the
  count), the most
  saved setjmp -960, stdio -832, calloc -704, bug-157 -640. The
  measured gain is about what M3.14 estimated, only with led dropping the
  entries a program does not use; without that the sweep grew 1.6%. Not
  done: returning results in R6:R7 across files (.unwind clobbers them,
  and a caller cannot know which kind of entry it reaches).
- **M3.26 Section gc: led deletes unreferenced procedures**: done
  (2026-12-09). led linked an object or archive member whole, so a
  program that called one procedure of a member got all of them (and
  every helper they named). With -O (the i51 descrs), util/led/ovl.c now
  also deletes every unit of be's text (a procedure, a case table or a
  thunk: the .OU<n> cuts M3.13 already makes) that no root reaches
  through references of any kind: calls, jumps, an address taken in code
  or data, section-relative addends. Roots: .start and main, the units the
  interrupt vectors name (.vec_<name>), -u names, every unit not be's
  (assembly and the runtime, linked whole), anything data or code outside
  a unit refers to (a function pointer in an initialised table), and
  every unit of a module with a text reference led cannot follow. Pass 1
  cuts the dead units like a variant not kept (bytes, relocations, names;
  the .O?_ markers of a deleted procedure go too), so the archive members
  only dead code named are no longer linked; a name a module only
  `.define`s (no relocation) for deleted code is forgotten rather than
  left undefined. Dead procedures take no static block and do not force
  the EM frame routines in (choose ignores them). `led -k` keeps every
  procedure; `led -r` links and other targets are unchanged (no -O).
  Data stays: be's data sections are not cut into items (EM allows
  `lae label+k` past a label), so data only dead code named is still
  linked -- M3.28 does that.
  Measured locally with the CI artifact of fb42b006a and em_led rebuilt
  (main's ovl.c without and with this change; libraries before M3.24):
  stc12 sweep, all 60 passing tests: 107295 -> 105244 bytes (-1.9%);
  over the 50 both compilers pass 75862 -> 73811 (0.82x -> 0.80x SDCC's
  92433). Eight tests shrink (-278 for each test that links test.c but
  never calls fail/writehex: _dummy, negunsigned, foldoverflow, fold,
  bug-164, bug-310; float-subnormal -253; gc -130), none grows, no cycle
  count changes. Language matrix (test-i51-languages, 75 passing cells):
  284058 -> 218696 bytes (-23%): C 0, Pascal -2.2%, Modula-2 -38.6%, BASIC
  -28.3%, Occam -27.5% (stc12: BASIC console 17929 -> 7959, Modula-2
  empty 4861 -> 3656, Occam console 7107 -> 5180). One cell's bss end
  moves by 2 bytes (stc15 Modula-2 console, 1312 -> 1314: the frame choice
  over the smaller program keeps one more static block). The Occam
  matrix (194 cells), i51-suite stc12/stc89, debuginfo, interrupt-stack
  and memory-limit checks give the same results as before.
  - Tests: mach/i51/tests/gc.c (unused global, static and a chain only
    they call; a procedure whose address is taken in code, two only in an
    initialised table; data) and scripts/test-i51-gc.py (a library member
    of four procedures of which one is called, plus gc.c: anm must show
    the used ones and not the others, and each image must run), in CI.

- **M3.29 Float runtime size**: done (2026-12-09; mach/i51/libem/float.s).
  float.s was already one library member per routine (M3.9's split.py,
  41 members), so a program links only the operations it uses; this
  shrinks the members themselves. Measured (stc12 sweep, locally with the
  CI toolchain of fb42b006a and the float members rebuilt): float
  6875 -> 6744 bytes (-131), floatbench 3835 -> 3713 (-122; 0.99x ->
  0.96x SDCC's size), float-subnormal -57, constfold -85, the four
  conversion tests -19 to -25, doublecmp -9; nothing else changes. Over
  the 59 tests ACK passes, -492 bytes. Cycles: floatbench 502656 ->
  491968 (-2.1%), float -2.0%, constfold -3.5%, doublecmp -4.0%;
  from_d_to_si +128 and from_d_to_ui +64 (see below). The float members
  that floatbench links went from about 1330 to about 1210 bytes.
  - Shared code: .fzero and .finf set the exponent and fall into the
    packing tail of .fpk; .fcv4 and .fcfi negate with arith4's .neg4567;
    .fsign and .fmovb are inlined (one or two users each).
  - .fadd keeps "the signs differ" in SIGNB from the start (one test
    instead of three XORs, and the operand swap no longer swaps the
    signs), ORs the bits shifted out of b into bit 0 of its round byte
    as it shifts (no separate sticky flag), and drops a's round byte,
    which is always 0. .fdiv folds a < b into the exponent with the
    borrow and lets the loop's own doubling produce the first bit.
    .fcmf compares high bytes first with CJNE. Byte shifts use XCH
    chains.
  - .fcfi converts as (M << 8) >> (158 - E): one right shift instead of
    a left and a right one, 137 -> 104 bytes (with .cfi2r and .cfi4r).
    It costs one more byte step for small values: from_d_to_si and
    from_d_to_ui take 64-128 cycles more (4 or 5 conversions); |x| < 1
    returns 0 at once.
  - Not taken: .fbinr through .fxch and .fbins (-28 bytes) cost
    floatbench 6.5% cycles; M3.17's direct unpacking stays.
  - Results are bit-identical to before, NaN payloads included: the raw
    output of i51-float-diff (2000 pairs, seed 7, -O and without; 6000
    pairs, seeds 11 and 12) is byte for byte the same, and so is a
    hash over 3000 float <-> int/long conversions of exponents around
    the integer range and 4000 + - * / of operands with close exponents.
  - scripts/i51-clobbers.py now reads a bit operand (SETB, CLR, CPL,
    MOV bit,C, JBC) as the byte that holds the bit; setb on bit 0x18
    (.t3 bit 0) had counted as a write of .trp. CLOBBERS only shrinks:
    .adf4/.sbf4 no longer write .t0 or PSW, .cmf4 not R0..R2.
  - stc89 and stc15w: float.c (7076 -> 6945 and 7114 -> 6983 bytes) and
    floatbench (4168 -> 4046 and 4206 -> 4084) already fit and pass
    there before this change. floatio fits on no part (about 20 KB on
    the 8 KB parts; on stc12 its data overflows RAM): that is printf's
    float formatting, M3.27.

- **M3.27 Small printf, floats only when used**: done (2026-12-09).
  Measured (locally, the CI toolchain of fb42b006a with the changed
  compiler and library members rebuilt; bytes in the HEX file, cycles
  to the end of the run), before -> after:

  | test | stc12 | stc15 | stc89 | stc15w |
  |---|---:|---:|---:|---:|
  | i51/stdio bytes | 4620 -> 4432 | 4647 -> 4459 | 4961 -> 4751 | 4999 -> 4789 |
  | i51/stdio cycles | 28480 -> 29376 | 28480 -> 29376 | 469568 -> 482432 | 30016 -> 30848 |
  | i51/printint bytes | 6254 -> 6070 | 6281 -> 6097 | 6611 -> 6405 | 6649 -> 6443 |
  | i51/printint cycles | 515840 -> 525184 | 515840 -> 525184 | 8132608 -> 8255808 | 539200 -> 547008 |
  | i51/printflt | wrong -> 8558 | wrong -> 8585 | wrong -> too large | wrong -> too large |

  printf("%d\n", 42) alone: 3883 -> 3695 bytes (stc12). Before, a
  program printing floats without -fp silently printed nothing for
  %e %f %g (printflt linked, 5089 bytes, and failed), and with -fp it fit
  no STC part (stc12: data to 0x8d0; stc89: 24.6 KB of code). Now
  printf("%f %d\n", x, 42) is 7215 bytes on stc12, 7535 on stc89 and
  7573 on stc15w, and runs there -- with about 16 bytes of xdata left
  for the program's own data on those 256-byte parts (more and the EM
  stack overflows, 0xED); printflt itself (its table, sprintf, the test
  library) is 9.2 KB, so it is no-mem on the 8 KB parts. Integer-only
  programs take 10 bytes more xdata than before (the formatter's state
  is static). The
  stc12 sweep differs from the one before only in these tests (every
  other row the same bytes and cycles); mcs51 passes all three
  (printflt 408M cycles: the float conversions are exact, by byte
  arithmetic, and quadratic in the digits of 1e38).
  - lang/cem/libcc.ansi/i51/doprnt.c replaces core/printf/doprnt.c on
    the i51 platforms: the integer formatter (flags, width, precision,
    *, h, l, %d %i %u %o %x %X %p %b %c %s %n), with every character put
    through one counting procedure (_doprnt_out) instead of tested at
    each call. %e %f %g %E %F %G call _doprnt_flt() with the item in
    _doprnt_fa (bytes 20..29 of the digit buffer).
  - core/printf/fltfmt.c (libfp.a): an exact conversion of the IEEE
    single (m * 2^e as a 20-byte fixed-point number in the formatter's
    digit buffer; the integer part divided by 10, the fraction
    multiplied by 10), rounding to nearest with ties to even like
    glibc, inf/nan, two passes (round, then put) and no digit buffer.
    No float routine is linked. Its locals are static, its arguments
    and number share the formatter's digit buffer, and the digits are
    put in _doprnt_flt itself: with EM frames and separate buffers, the
    256-byte-xdata parts ran out of EM stack (status 0xED). fltstub.c (libc.a): the
    same name, printing nothing.
  - Selection: cemcom.ansi -F (new; the i51 descrs pass it through
    CEM_PLAT_F in lib/descr/fe) notes a floating argument, and a
    pointer to one, in the variadic part of a call with a prototype,
    and ends the file with a rom word naming _doprnt_flt (and _doscan).
    The descrs link libfp.a (now only fltfmt.o and the float-capable
    doscan.o) ahead of libc.a always, so the reference takes the real
    member; a program without one has nothing undefined when libfp.a is
    searched (archives are searched in order) and gets the stub from
    libc.a. Cost: 2 bytes of rom in each such file. A program that
    passes floats to a variadic function but prints none still links
    fltfmt.o. ack -fp now means -u __doprnt_flt -u __doscan; ack -nofp
    leaves libfp.a out (no float conversions even when floats are
    passed). The other targets: -F is not passed, and their EM output
    is the same byte for byte (checked on pc86, linux386 and cpm).
  - vsnprintf (all targets): wrote len characters and the '\0' only if
    there was room; now at most len - 1 and always the '\0' (C99).
    printint found it.
  - Tests: mach/i51/tests/printint.c (glibc's strings for flags, width,
    precision, *, %ld %lu %lx %lo %b %c %s %n, snprintf truncation, a
    program that fits the 8 KB parts with no float code) and printflt.c
    (23 cases, generated with glibc for the same single values:
    rounding ties, 9.9996 to "10", FLT_MAX by %.0f, the smallest
    subnormal, -0, inf, nan, %g's trimming and '#'; linked without -fp).
  Tried and dropped: table-driven flag and conversion parsing (+48
  bytes: the be's compare chains are smaller than table loops), a
  byte-wise division instead of the 32-bit one (+76 bytes, though 24%
  fewer cycles). Not done: the formatter in assembly (it is still about
  1.4 KB of the 4.4 KB stdio test).
- **M3.25 Round 7: loop setup and leaf entries**: done (2026-12-09).
  Measured (stc12 sweep, locally with the CI artifact of 32bf8cac5, the
  tree of main at #248, and stc12's C libraries rebuilt): over the 44
  tests both compilers passed before this round, ACK's images go from
  60599 to 60417 bytes (-0.3%, 0.790x -> 0.787x SDCC's) and its cycles
  from 901184 to 898816 (0.921x -> 0.919x). With the new test
  loophoist.c (both compilers pass it), 45 tests: 62820 -> 62614 bytes
  (0.795x -> 0.793x), 1049664 -> 1043968 cycles (0.982x -> 0.977x). No
  test grows or slows; peep 23296 -> 21696 cycles (1.29x -> 1.20x
  SDCC's), cases 7104 -> 6720 (1.23x -> 1.17x), andbool 4032 -> 3904.
  - mach/i51/be/ra.h, rotate_loop: the signed test's "mov a,X; xrl
    a,#0x80; mov 0xf0,a" runs once before a rotated loop when the body
    changes neither X nor B and calls nothing -- M3.17's hoist, which
    d7f1b1af9 reverted because a jump into the body skipped it. Now it
    also needs that no line outside the loop names Lh or a label of the
    body (loopentry.c keeps the full test). A volatile limit stays in
    xdata and is read each pass (#150's rule).
  - mach/i51/be/be.c: a leaf whose EM stack is provably back at its
    entry depth at every ret (ovl_balanced, as for static variants) no
    longer saves the EM SP at entry and restores it at ret: 12 bytes
    and 8 cycles per leaf call less. Leaves that cannot be proven
    balanced keep the save.
  - Tests: mach/i51/tests/loophoist.c (a hoisted test with branches in
    the body, a multiply that keeps it in the loop, leaves with a
    switch, several returns, long and float arithmetic called in a
    loop). i51-fuzz 38/38; the stc12, stc89 and stc15w suites and the
    language matrix pass.
  - Tried and dropped: a counted BSS clear at reset (-70..140 cycles per
    program, +7 bytes each); a peephole for "mov rX,a ... mov a,rX; mov
    rY,a" with rX dead (-33 bytes over the sweep, but intshift +18 and
    setjmp +12 as outlined runs stop matching).
  - Open: idata (1514 vs 1478) and cases (2396 vs 2360) stay 1.02x
    SDCC's size; the remaining cycle outliers are runtime-bound (narrow:
    .shr4/.sl4 bit loops; floatbench: .fdiv; setjmp: the 16-byte pool
    copy).
  - BASIC headroom on stc89/stc15w (back end only): unchanged by this
    round -- the console cell's data ends at 0xaf against 0xb0 (1 B),
    the EM stack about 33 B; the leaf SP save sat in idata, not in that
    RAM. Runtime-side savings are I51-LANGUAGES' work.
- **M3.30 printf's float conversions in assembly**: done (2026-12-09).
  lang/cem/libcc.ansi/i51/fltfmt.s replaces core/printf/fltfmt.c in
  libfp.a, with the same output. The method is the same (the exact
  fixed-point number, digits by dividing or multiplying it by 10, ties
  to even), with three changes for size: the number is in internal RAM
  (0x30..0x43, the leaf block and the start of the pool) and each digit
  is made from a fresh copy of it, so nothing but the pool -- saved on
  entry on the hardware stack, 16 bytes -- has to live across
  _doprnt_out(); positions are bytes (200 + the decimal position; every
  digit below -149 is 0); and division by 10 is two DIV ABs a byte, with
  no long arithmetic from libem.
  Measured (stc12, emu8051-stc; toolchain 07aa0be with M3.27's libc
  members rebuilt): the conversion linked into printflt costs 968 bytes
  instead of 3551 (the C member and the libem long routines it pulls
  in): printflt 8408 -> 5825 bytes, 25.0M -> 2.40M cycles;
  printf("%f %d\n", x, 42) 7739 -> 5295 bytes (stc89 8100 -> 5706,
  stc15w 8138 -> 5744), 83008 -> 32448 cycles. It uses no xdata (the C
  version had about 20 bytes of statics).
  - mach/i51/tests/printfltx.c: 77 cases with glibc's strings, the table
    in code memory, so it runs on every part (stc89 and stc15w
    included): precision 0..9 for %f %e %g %#g, ties and carries out,
    zeroes and -0, FLT_MAX, FLT_MIN, the smallest subnormal, %.30f,
    %.40e, widths and flags. The stub fails it.
  - Checked against glibc beyond the tests: 2,040 random cases (formats
    with every flag, widths to 50, precisions to 200; edge, random and
    near-1 values), on mcs51. The only differences are glibc's own:
    %#g of a value that rounds up to the next power of ten (glibc
    "1.e+06"; this one and the C version both "1.00000e+06").
- **Console output path and fltfmt.s size**: done (2026-12-10).
  Every character printf puts went _doprnt_out -> _vfprintf_putc ->
  __flushbuf -> write(), three C procedures with frames. Now each of
  the three is in assembly (lang/cem/libcc.ansi/i51/doprnto.s,
  vfputc.s, flushbuf.s), frameless, with the same tests and results:
  __flushbuf's checks of the stream, _IOERR when write() falls short,
  EOF, printf's count and -1 after an error; the byte still goes
  through write() (its register entry .R6_write), so a program that
  defines write() still gets all of stdio's output. printf's count is
  in idata (_doprnt_nr__idata). .R6_write counts the bytes with DJNZ.
  fltfmt.s: 1204 -> 1156 bytes (the single-use routines inline, one
  "inf"/"nan" string cased by a mask, shared x10/x100 steps), the
  same speed. Measured (stc12, emu8051-stc, the C/C++ CI artifact of
  85e8d33 with the changed members rebuilt): emulator cycles per
  character printf("%s") 881 -> 322, printf(literal) 843 -> 251,
  putchar 248 -> 215, fputs 226 -> 193, write 32 -> 24; sweep
  printint 220800 -> 193344 cycles and 6123 -> 5848 bytes, stdio
  17152 -> 10112 and 4562 -> 4287, printflt 254464 -> 227456 and
  6167 -> 6125, printfltx 1036992 -> 939520 and 7072 -> 7030; no test
  bigger or slower; language matrix C console 3905 -> 3677 bytes and
  9472 -> 6592 cycles, BASIC console 3319 -> 3291 and 9088 -> 8832.
  Output byte-identical with the previous build: printfltx, a stdio
  flag/return-value test, and 32000 random %e %f %g formats and
  values on stc12 (2000 each on stc15, stc89, stc15w).
- **M3.25 Register arguments of six bytes and more**: done (2026-12-09;
  M3.24's exclusions). Measured (stc12 sweep, locally with the CI
  artifact of 07aa0be08 and the libraries rebuilt): over the 44 tests both
  compilers pass, ACK's images go from 60599 to 58363 bytes (-3.7%) and
  its cycles from 901184 to 879552 (-2.4%); over all 60 tests ACK
  passes, 104723 -> 102261 bytes (-2.35%) and 19983872 -> 19958848
  cycles (-0.13%). The empty test is 609 bytes (667): the test library's
  write(1, buf, n) now reaches a native .R6_write.
  - ABI (mach/i51/README section 4): a third entry .R6_<name> takes the
    third word in R2:R3; a call that drops 6 bytes calls it and drops
    nothing, one that drops more calls it and drops the rest afterwards.
    Natives (leaves and light procedures reading 6 bytes) and static
    variants copying 6 bytes take R2:R3 directly; .R2_/.R4_ of such a
    body load the missing words and jump to .R6_; .rfrm6 and .xarg6
    are new in libem/regarg.s. libem/mon.s gives write and read native
    .R4_/.R6_ entries; strcmp gets .R6_strcmp.
  - util/led/ovl.c knows .R6_ as a register entry (up to four entry
    positions per procedure).
  - Tests: mach/i51/tests/regargs6.c (every kind of entry with 6 and 8
    bytes, direct and through pointers, a long result, varargs, &arg,
    recursion, arguments computed from calls, write, memcpy, memset).
  Per test: every image smaller except structcopy (+83: struct-returning
  procedures of 6 bytes get adapters the outliner shares), bug-157
  (+67, varargs through .rfrm6), float (+85, frexp/modf take &arg and
  go through .rfrm6), bug-62 (+5), regargs (+4). Not done: returning
  32-bit results in registers across files (as M3.24: .unwind and the
  callee kind).
- **M3.28 Data gc: led deletes unreferenced data**: done (2026-12-09).
  M3.26 left data whole, because led cannot tell the label a reference
  inside a module was written against: the assembler makes it relative to
  the section, and EM addresses past a label (a one-past-the-end pointer,
  `lae a-4` for an array whose first index is not 0, and em_opt merging
  the loads of adjacent constants into `lae .5; blm 16` across four
  labels). Now be says it (mach/i51/be/dgc.h): it records the bytes each
  EM access of a data label reaches (loe/ste 2, lde/sde 4, lae followed by
  adp, loi/sti/blm n, lof/ldf, loc n; bls), before it folds anything, and
  the offsets the final assembly writes after each label (after the
  peephole pass), and for every label of its own data addressed outside
  [L, L + its item's size) emits `.OGa<i> = L+lo` and `.OGb<i> = L+hi`;
  `.OGX = 1` says a module has this. With -O, led cuts the .rom, .data,
  .bss, .idata and .ibss of such a module into items at its labels (data
  before the first label is not an item and stays), joins the items each
  .OGa/.OGb range touches into a group (one stays, all stay), and treats
  every item as a node of M3.26's graph: a reference from a kept unit or
  item keeps it; a reference from data or assembly that is not be's, or
  from text outside the units, a -u name, and a reference led cannot read
  (not a 2-byte one into xdata, or past the section) keep it (the last
  for all of the module's data). A reference by name from another module
  keeps every item from the name to where its addend lands. Pass 1 cuts
  the dead items like dead units (bytes, sizes, relocations there, names
  there; section-relative addends, including the code window's +0x8000
  ones and the 1-byte idata ones, move down), so a procedure or archive
  member only dead data named goes too. Modules without .OGX (assembly,
  objects of an older be) keep their data whole; led -k keeps everything.
  Measured locally with the CI artifact of fb42b006a, every i51 platform's
  libraries rebuilt with this be, base em_led = M3.26's: stc12 sweep, the
  60 tests both pass: 98748 -> 98483 bytes (-0.3%; the initialised data is
  in the HEX), xdata used (endbss) over all 64: 25459 -> 25109 (-1.4%);
  no test larger, none slower (14 faster: less to copy at reset).
  Language matrix (75 cells): 218696 -> 216553 bytes (-1.0%), xdata used
  22888 -> 17241 (-24.7%): C 0, Pascal -6.1%, Modula-2 -34.6%, BASIC -16.0%,
  Occam -53.2% (stc12 consoles: Pascal 0x271 -> 0x253, BASIC 0x564 ->
  0x483, Occam 0x152 -> 0x105); stc12 Modula-2 console now fits (was
  no-mem), as does m2/StringTest of i51-suite stc12. Occam matrix (194
  cells), i51-suite stc12/stc89/stc15w, i51 examples on the five
  platforms, debuginfo (-Gline map), interrupt-stack and memory-limit
  checks: the same results or better.
  - Tests: mach/i51/tests/gcdata.c (an unused global, bss array and
    static; data and a string literal only an unused procedure names; an
    array addressed only one past its end, one only below its start: both
    kept and read back) in the sweep and i51-suite, and its anm/HEX checks
    in scripts/test-i51-gc.py (which fails against M3.26's led).
  - Limit: an access whose reach be cannot see in the EM or the
    assembly (a pointer walked at run time from one label into the next,
    which C does not allow and the front ends do not emit) is not
    detected; peep.c's merged float constants were the one case met.
- **M3.31 Round 8: long arguments, long shifts, loop tests**: done
  (2026-12-10). Measured (stc12 sweep, locally with the CI artifact of
  c12473fd5, the tree of main at #259, be and libem rebuilt): over the 47
  tests both compilers pass, ACK's images go from 59973 to 59670 bytes
  (0.735x -> 0.731x SDCC's) and its cycles from 1008000 to 910912
  (0.938x -> 0.847x). No test slows. loophoist 144704 -> 89728 cycles
  (1.60x -> 0.99x SDCC's), narrow 43456 -> 34816 (1.12x -> 0.90x), peep
  21312 -> 19072 (1.18x -> 1.05x; most of the rest is .start),
  floatbench 490752 -> 461248 (1.05x -> 0.99x). Larger: floatbench +79
  bytes, float +42, intops +33, hot +13, volatile +7 (all still below
  SDCC's).
  - mach/i51/be/ovl.h: a static variant keeps 4-byte arguments in its
    idata block too (.sfargi, no longer .sfarg to xdata as soon as one
    argument is a long), and long locals whose every access is ldl/sdl
    at their offset, after the words, in two adjacent slots; ldl/sdl of
    them become lde/sde of .Oi_<name> (MOV direct when in registers,
    else .ldi4/.sdi4); ra.h makes lazy reads of the slots first.
  - ra.h: ret 4 of a static variant with the value in R4..R7 calls
    .frar instead of push32 + .sdi4 (also, by the peephole, on a path
    that reaches a shared ret); a long shift by a count in xdata with
    another long in registers below (a compare of two shifts) keeps that
    one in R0..R3 and lets the runtime read the count (.sli4x .sri4x
    .sru4x) instead of spilling both to the EM stack; a rotated loop's
    "inc X; mov a,X; jnz L" jumps past the test's reload of X.
  - libem: .adi4r/.sbi4r/.adi4s/.sbi4s add and subtract register to
    register (no copy to .t4); .ldi4 is unrolled; the long shifts count
    in B, so R0..R3 stay (.sl4 .sr4i .sr4u still take R2: objects of an
    older be link unchanged).
  - Tried and dropped: four bits at once (SWAP) in the shift loops
    (narrow -2000 cycles, +45 bytes per direction in every program that
    shifts longs); an unrolled .sdi4.
### M4 — Language matrix on `i51`

Pascal, Modula-2 and ACK BASIC on `plat/stc12`, same cell discipline as the
DOS/CP-M matrix in BRICKWRIGHT-PLAN.

- DoD: per language, one integer fixture at level 3 and one at level 5;
  runtime size per language recorded; failures retained.
  Status 2026-12-09 (level 3): `scripts/test-i51-languages.py` (CI) runs
  C, Pascal, Modula-2, BASIC and Occam on stc12, stc15, stc89 and stc15w
  (empty, self-checking integer fixture with a negative control, console
  `sums`). All 20 integer cells pass. Console failed as no-mem in five
  retained cells: Modula-2 on stc12 (data ended at 0x4a0 against 0x320),
  and Modula-2 and BASIC on the 8 KB parts (code). Runtime floors on stc12
  were 3,095 B for Pascal, 4,861 B for Modula-2, 3,182 B for BASIC and
  1,777 B for Occam.
  Update 2026-12-09: all 80 cells pass. Modula-2 on i51 (plat.h) leaves
  out the Unix signal mapping, InOut writes and reads file descriptors
  0/1/2 directly instead of through Streams and Traps, and Streams no
  longer links Storage; FIF and FEF moved from EM.e to their own member (EMfloat.e), so EM's other
  procedures no longer link the float runtime. BASIC's library is split so
  that INKEY$, OPEN/EOF and float PRINT are separate members, integer PRINT
  formats without printf, and the 8 KB parts have no user file channels.
  Modula-2 console: 7,849 B on stc12 (data end 443 B), 7,920 B on stc89;
  BASIC console 7,669 B on stc89. Modula-2 floor on stc12: 1,791 B.
  Update 2026-12-09 (runtime floors): Pascal's exit flushes the written
  files without closing them and links no file closing (`ACKCONF_PC_EXIT_FLUSH`),
  `_ini` is compacted and integer writes no longer link `_wstrin`;
  BASIC's `io.c`/`file.c` are split so PRINT links no input, CLOSE or
  stdio buffer code, and stc12/stc15 use the EM trap dispatch. Empty
  program on stc12: Pascal 3,050 -> 2,095 B, BASIC 3,191 -> 2,290 B;
  BASIC console on stc89 7,532 -> 3,982 B with 41 B of data headroom
  (was 1 B). CI guards the floors (`FLOOR_LIMIT`).
  Table and size breakdown: [I51-LANGUAGES.md](I51-LANGUAGES.md). Level 5 is pending hardware.
  are 3,095 B for Pascal, 4,861 B for Modula-2, 3,182 B for BASIC and
  1,777 B for Occam. Table and size breakdown:
  [I51-LANGUAGES.md](I51-LANGUAGES.md). Level 5 is pending hardware.
  Occam runtime split (2026-12-09): the console channels no longer link
  the scheduler, and the startup is EM with initialised data. On stc12 the
  empty program goes from 1,777 to 939 B, integer from 2,301 to 1,553 B and
  console from 7,107 to 2,148 B. `test-occam-i51.py` passes all 194 cells.
  The empty Occam floor is gated at 1,100 B (`FLOOR_LIMIT`).

### M5 — Tooling parity with the SDCC route

- **M5.1 Assembler syntax**: accept the sdas8051 subset used by existing
  assembly users (directives, local labels, expressions), or provide a
  converter. DoD: the documented subset assembles to the same bytes as
  sdas8051 for a fixture set.
  Status 2026-11-30: `scripts/sdas2ack.py` converts the documented
  sdas8051 subset (labels incl. `::` and `n$`, `.area`, `.org`, `.globl`,
  `.equ`/`=`, `.db`/`.dw`/`.ascii`/`.asciz`/`.ds`, sdas8051's number and
  bit notation) and refuses anything else. `scripts/test-sdas2ack.py`
  (CI) assembles six MIT-licensed 8051 lab programs, as Brickwright's
  assembler lane ships them, and a feature fixture with both toolchains:
  all byte-identical. New in the toolchain for it: AJMP/ACALL to a
  relocatable label (relocation RELO8051A; the linker checks the 2 KB
  page at the final address), a big-endian `.dw` in the i51 assembler,
  and `scripts/i51-aout2ihx.py` (sections at their own bases, for .org
  areas). Limit: AJMP/ACALL only within one .org area; at most three.
  Then the dialect most 8051 teaching code is written in, Intel ASM51 /
  Keil A51: `scripts/asm51toack.py` (ORG/END, 0FFH numbers, DB strings,
  EQU/SET/DATA/BIT, SBIT, $ controls, HIGH/LOW and the word operators,
  predefined 8052 SFR, bit and pin names from the clean-room part data).
  ORG areas go in one section, padded until each area starts at its ORG;
  relative branches are emitted in their short form, as ASM51 does, so
  the assembler cannot widen them. Against ASEM-51 V1.3 (a local
  reference, not part of the repository), 66 of the 69 MIT programs it
  assembles cleanly come out byte-identical; the other three have
  overlapping ORG areas (2) or use an AT89C52-only register (1).
  `scripts/test-asm51toack.py` (CI) checks the 66 against ASEM-51's
  images kept beside them.
  Front end 2026-12-03: `scripts/i51asm` runs either converter, or ACK's
  own syntax, through `as`, `em_led` and `i51-aout2ihx.py` in one command
  (syntax auto-detected where unambiguous; .hex/.bin; listing and map);
  `scripts/test-i51asm.py` (CI) requires the same bytes over both fixture
  sets. User doc: [I51-ASM.md](I51-ASM.md).
  Cross-check 2026-12-03: with `--asm51 PATH` the three converter tests
  also assemble every fixture with the independent clean-room asm51
  (pinned commit, built in CI) and require ACK image == asm51 image ==
  stored reference; all 69 ASM51 images, 28 macro controls and 7 sdas
  fixtures agree three ways.
- **M5.2 Listings and symbols**: `as` listing with addresses and bytes; `led`
  symbol map. DoD: ACK builds yield the listing `{asm, lineMap, format, v:1}`
  and the spec-004 symbols JSON (including `bw_ms`, `<task>_state`,
  `<task>_until`) that the SDCC route produces for the same pseudocode
  fixture; emu8051-stc and ucsim-stc load them; the debugger steps an ACK
  build.
  Status 2026-11-30, the ACK half: `ack -Gline -NL` makes mach/i51/be put
  a label where each source line's code begins (no code added; -NL, the
  front end's line numbers, does change the image, like SDCC's --debug,
  and keeps the file name in xdata). `scripts/i51-debuginfo.py` turns the
  linked image into the `{asm, lineMap, format: "ack", v: 1}` listing (a
  disassembly with the source interleaved) and an address map (lines,
  code symbols, data symbols in `xram`). `scripts/test-i51-debuginfo.py`
  (CI, stc12 and stc89) checks that -Gline adds no code, that the map
  agrees with the image, and that every mapped line address is executed.
  The disassembler agrees with emu8051-stc's on the length of all 256
  opcodes.
  External service progress and pending consumers, 2026-12-01:
  [stc-compiler PR #28](https://github.com/CrispStrobe/stc-compiler/pull/28)
  at head `578f1a5daecd6c945b2b3b478e878d69b4cefc81` was merged as
  `b440565aea841e81a8fa4a37a03cef9ddc438631` on 2026-12-01. It
  adds ACK listings and spec-004 symbols to the service's disassembly and
  symbol responses, translates the pseudocode emitter's SDCC keywords via
  Keil syntax and `keil2ack`, and records task globals and `bw_ms` in
  `xram`. The PR reports 31 end-to-end checks and nine matching scheduler
  yields on emu8051-stc and ucsim, including state and time comparisons
  with SDCC; these external branch results have not been rerun here.
  Consumer update, 2026-12-01: emu8051-stc PR #5 adds `space` selection
  to `load-symbols.mjs` for `bw_ms` and task state/until, so the ACK
  placement is no longer read as internal RAM. stc_symtab emits the
  space with each scheduler address; code breakpoints and explicit
  memory reads work.
  End-to-end, 2026-12-02: with the current ACK staging tree and the
  emu8051-stc WASM build, `stc-compiler/scripts/test-ack-debug.py`
  passes **22 checks, 0 failures**. The current ACK allocator places the
  scheduler statics in `iram`; the test and loader now follow the
  emitted `space` rather than assuming `xram` (stc-compiler PR #30).
  The separate ucsim-stc path and the spec-004 prose update remain
  external.
- **M5.3 Keil C51 input**: the Keil translator gets an ACK output mode using
  the M3.4 convention instead of SDCC keywords. DoD: translator test suite
  passes in both modes; compile-success rate on a Keil benchmark reported
  for both toolchains.
  **Done** (stc-compiler `keil2ack.py`, `language: "keil"` on the ACK
  route): Keil `sbit`/`sfr`/`bit`, memory-space keywords, `_at_`,
  `interrupt N` (per-platform vector names) and `<intrins.h>` map onto the
  M3.4 convention. The external benchmark reported in
  [PR #88](https://github.com/CrispStrobe/ack/pull/88) records 540 (90%) SDCC
  and 500 (83%) ACK compile successes among 597 Keil projects. These are
  historical service-integration results, not a rerun against the combined
  Wasm compiler or a claim that those projects execute.
- **M5.4 Browser compatibility route**: the i51/Z80 interface introduced by
  PR #81 is backed by the canonical multi-target Wasm compiler. Its legacy
  single-source request/result shape, build command and browser demo remain;
  the compiler driver, stage execution, manifest and offline inventory are
  shared with the 148-pair candidate. Bounded defines preserve actual driver
  arguments and source line numbers. [WASM-I51.md](WASM-I51.md) describes the
  compatibility API and migration. The old PR's 43 successful / 11 shared
  rejection survey remains historical; the replacement gate requires 96
  positive byte comparisons per host, separately named error/lifecycle
  controls and actual demo/worker wiring. DoD: final Node and three-engine
  gates pass against the same immutable package, with source, artifact and
  runtime identities recorded in the completion report.

### M6 — Service and editor integration

Owned outside this repository; listed for sequencing.

- M6.1 stc-compiler: optional `toolchain: "ack"` for 8051/Z80 targets with
  allowlisted language field, provenance in the response, SDCC remaining
  the default. DoD: the same response shape (`success`, `base64`,
  `errors[{line, message}]`, `log`, `toolchain`) plus a size report; API
  tests + real-compiler tests; `/health` reports the ACK identity.
- M6.2 Brickwright: route labels and readiness generated from capability
  data; a browser ACK build (M5.4) returns the same result shape as the
  sdcc-wasm path; a route enabled only at level 5.

## Cross-repository responsibilities

| Repository | Owns |
| --- | --- |
| `ack` (this fork) | M1–M5.1, M5.4: backend, platforms, runtimes, VM, fixtures, receipts |
| `stc-compiler` | M5.2 parsers, M5.3 translator mode, M6.1 service route, generated SFR facts shared with M3.4 |
| `emu8051-stc` | Emulator I/O tracing used at levels 3–4 |
| `stc12c5a60s2-lab` | Level-5 bench runs and their records |
| `brickwright` | M6.2 |

## Risks

- xdata-only data model costs speed and code size versus SDCC's overlaid
  data model; M3.8 will show by how much.
- 256-byte xdata parts may only fit tiny programs on either route.
- ACK BASIC and floating-point runtime gaps already seen on CP/M are expected
  here too; they stay reported failures, not omissions.
