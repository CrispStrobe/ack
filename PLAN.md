# ACK development plan

Open work on ACK and its integration boundaries. [HISTORY.md](HISTORY.md)
records delivered work and dated verification. [Target support](doc/TARGET-SUPPORT.md)
describes current availability. The [shared roadmap](doc/SHARED-TOOLCHAIN-ROADMAP.md)
owns cross-project dependencies.

## Execution rules

- Claim one named task here before coding. Add the owner, branch or PR, and
  the next verification step. Use a separate worktree. Remove the claim
  when it is released or move its evidence to HISTORY.md when it lands.
- Identify the affected compiler host, language, EM model, output target
  and execution profile. Record independent receipts for compilation,
  linking, emulator or OS execution, browser execution and physical boards
  where applicable.
- Give code fixes a regression that fails before and passes after. Bind
  evidence to the exact source and artifacts. Check the push-event C/C++ CI
  on the tested PR head and the relevant runtime gates before integrating.
  Retarget dependent PRs before deleting a merged base. Refresh old PRs
  that predate a gate they rely on.
- Keep routine CI to the build and smoke cases. Record larger corpus and
  performance runs separately. Use `[skip ci]` for documentation-only
  commits. Preserve release tags and original receipts. Treat SDCC, Keil,
  sdas and ASEM-51 as black-box references.

## Audit lanes

Use the [audit workflow](doc/AUDIT-WORKFLOW.md) for comparison, failure
controls and receipts. Claim one target or profile at a time.

- [ ] **AUD-PR — Review the next compiler or runtime change.** Pick one
  incoming PR or recent merge. Read the affected callers, reproduce one
  baseline case, verify candidate and applicable combined-tree output, and
  identify the exact hosted checks. Close with an integration decision or
  one reproducible defect and its smallest regression.
- [ ] **AUD-SDK — Audit one published SDK or runner asset.** Select a tag,
  host and package from R-1/B3. Verify the original download, hide staging,
  relocate the installed tools, and check compile/link/run and one relevant
  refusal. Close with source, manifest, archive and runner identities and
  the result for that specific host and profile.
- [ ] **AUD-EMU — Compare one additional emulator path.** Select a board and
  one uncovered oracle pairing from T-S6. Run the same ACK image through
  both engines, compare initialized RAM, exact UART and terminal status,
  and verify a deliberate failure or reset. Record format conversions,
  machine configuration and timing limits. Follow T-S6-LabWired for
  semihosting pin changes.
- [ ] **AUD-CODE — Verify one downstream Code or circuit route.** Select the
  next CrispWright/Brickwright route that is ready to test. Record the
  supplier, runner and profile IDs. Compare linked bytes, source edit and
  reload, and the result on the actual guest. Reject a mismatched runner.
  Close with a source-bound receipt and one narrowly scoped follow-up for
  any remaining provider or machine-model gap.

## Release and host qualification

- [ ] **R-1 / P1-1 — Qualify the next SDK source.** Select an exact main
  revision. Extract the published Linux x86-64, macOS arm64 and x86-64,
  and Windows x64 packages outside staging in clean environments. Check
  paths with spaces, `ACKDIR`, native compile/link/run, relocation and
  supported host dependencies. On Windows include install, launch,
  PE32 exit 42 and silent uninstall, then record CP/M and full EM limits.
  Reuse [release recipes](doc/RELEASING.md) and qualify the actual package
  per cell. Keep compiler-host support and native output targets distinct.
- [ ] **R-2 — Backfill release assets when needed.** Publish passing
  packages with an explicit missing-asset list if a runner is starved.
  Dispatch only missing platforms against the original tag. Verify each
  downloaded backfill against its manifest and updated `SHA256SUMS`.
  Preserve previous asset entries and report the exact available set.
- [ ] **B3 / SC04 / SC05 / SC08 — Close distribution evidence.** Automate
  per-package source/bootstrap identity, generated files, shipped and
  runtime dependencies, notices, file inventories, reproducibility
  measurements and generated capability rows. First verify one clean Linux
  rebuild and cold offline Wasm installation. Audit any proposed permissive
  replacement by component and preserve optional reference toolchains.
- [ ] **B3-hosts — Add remaining desktop host cells.** Qualify Linux
  AArch64 and Windows ARM64 independently for build, installation,
  relocation and execution. Finish macOS full-runtime qualification and
  add signed package verification when the signing route is chosen. Keep
  app, SDK and standalone interpreter receipts separate.
- [ ] **R-WIN32 — Close Win32 runtime gaps.** Give `unlink` and
  `gettimeofday` explicit behavior, then run file-removal and time/error
  controls on Windows. Track the full Windows EM interpreter port under
  P0-7.
- [ ] **HP-6 — Audit remaining host-width conversions.** Choose one
  unchecked pointer, file-position or target-constant conversion outside
  completed object I/O and EGO reader paths. Reproduce the failure on the
  affected width, then verify exact output and refusal on long32, long64
  and wasm32 where applicable. Use the
  [host portability plan](doc/HOST-PORTABILITY-PLAN.md).
  - *In progress (Antigravity, branch `improve/post-519-hardening`, base `main` `cf4c990dd`)*:
    Completed host-width, bounds/OOM, bitfield-sign, and `strict()` warning
    hardening across `modules/src/{em_code,read_em,em_mes}` and
    `util/{ack,opt,led}` (verified on GCC ASan+UBSan+`-Werror` and Clang
    `-Werror`, plus `test-host-{widths,symbols,images}.py` and `em_encode`/
    `em_decode` ASan regressions). Next targets: `util/ass`, `mach/proto/as`,
    `util/ego`, and frontends `lang/{cem,m2,pc}`.
- [ ] **ARCH-185 — Decide archive format extensions.** Inventory the
  readers of the signed 32-bit mtime, uid/gid and 14-byte name fields.
  Compare preserving current limits with a versioned encoding. Write the
  compatibility decision before implementation. Gate any format change
  on old/new readers, legacy negative dates, dates beyond 2038 and a
  long-name collision check.

## P0 — Runtime and consumer gates

### P0-3. Package and hand off Pascal target routes (ACK-PAS-03)

- [ ] **PAS-03-DOS86 — Qualify a Pascal provider with its DOS86 guest.**
  Build a versioned package and run the same linked program in native and
  cold offline browser environments. Check exact image/output/status,
  source/runner digests, missing or incompatible guest refusal and SB3
  save/reopen after a source edit.
- [ ] **PAS-03-I51 — Qualify one bounded 8051 provider.** Start with STC12.
  Compare the published image with the extracted SDK, replay exact UART
  and exit behavior, record flash and stack limits, and check unsupported
  profile and missing-runner refusals before extending to another part.
- [ ] **PAS-04-next — Extend debug support one profile at a time.** Select
  the next frontend or execution profile after unoptimized EM44 Pascal.
  Reuse source/image binding and the existing step/frame API. Require
  line/step/value parity, stale-map refusal and clean restart after cancel.

### P0-5. Finish exact signed/unsigned 64-bit values (W64-1)

- [ ] **W64-1-stdio — Qualify remaining formatted I/O cells.** Inventory
  the existing C results, then select an uncovered language/target ABI.
  Check signed minimum, unsigned maximum and values around 2^53 with an
  integer oracle, exact scan/print round trips, malformed input, and
  enabled/disabled float and long-long controls.
- [ ] **W64-1-transport — Extend exact serialization beyond the binary
  fixture.** Select one typed JSON or consumer route. Round-trip signed
  and unsigned values as decimal strings and exact eight-byte records.
  Reject rounded or malformed values, extra/truncated data and stale
  files on runner reuse. Keep EM24 public refusal explicit where relevant.
- [ ] **W64-1-capacity — Specify and test small-target limits.** Pick the
  first uncovered EM22/24 or compact target operation. Verify a bounded
  helper or an explicit refusal, with plain and optimized images, exact
  byte/stack oracles, trap order and returning-handler behavior as
  applicable. Track frontend admission separately from raw EM support.

### P0-6. Expand DOS and MINIX execution coverage (SC07)

- [ ] **MINIX-host — Replay the published MINIX68K profile in remaining
  supported browser engines.** Use the tagged compiler, runner and 28-cell
  soft-float fixture set. Check image hashes, stdout and status, including
  Fortran and Algol at both optimization levels. Retain engine-specific
  failures. Use the [execution plan](doc/WASM-REMAINING-EXECUTION-PLAN.md).
- [ ] **DOS-x87 — Close the remaining DOS floating run gap.** Diagnose
  CWSDPMI/x87 behavior for guarded Algol and BASIC floating fixtures.
  Run both normal and nonzero child exits, compare exact output and keep
  loader, missing-x87 and unsupported-environment controls distinct.
  Use the [DOS386 plan](doc/WASM-DOS386-MATRIX-PLAN.md) and
  [DOS86 plan](doc/WASM-DOS-MATRIX-PLAN.md).

### P0-7. Complete the full-runner host and session contract (SC02/SC06)

- [ ] **SC02-session — Publish one versioned native/Wasm contract.**
  Inventory existing deadline, quota, clock and file adapters. Bind
  profile/image/runtime/session negotiation to the same fixtures, then
  verify blocked I/O termination, bounded file/terminal/clock operations,
  cancel while paused and fresh-run recovery across native and packaged
  Node/Chromium. Keep compact EMVM separately bounded.
- [ ] **SC02-Windows — Port the remaining native Windows services.**
  Implement the selected full-runner file/process/deadline adapter and run
  the same quota, EOF and termination fixtures on Windows. Qualify Apple
  Silicon installed full-runner coverage in its own package cell.

## P1 — Qualification, catalogs and consumers

- [ ] **P1-2 / C1–C2 — Generate the capability catalog.** Extend
  `wasm/targets.json` with dialect, compiler host, ISA/OS/board, ABI,
  widths, runtime dependencies and resource limits. Attach independent
  acceptance/link/execute receipts and exclusions. Version schema and
  artifact paths. Adapt one Cowgol and one CrispBASIC row without changing
  their route IDs or conflating logical-board profiles with firmware.
- [ ] **P1-3 / C3 — Fill runtime matrix cells.** Choose a missing cell
  on a qualified machine. Add scalar, string, file and calling-convention
  cases against exact output for C, Pascal, Modula-2 or ACK BASIC. Separate
  compile, link and execute denominators, retain CP/M negative controls,
  and gate consumer pin updates on that consumer's own tests.
- [ ] **P1-4 / F1 — Finish external EM stage receipts.** Exercise textual
  `.e` to compact module to image and the EM-to-native path through the
  documented [external EM interface](doc/EXTERNAL-EM.md). Compare EM44
  and Linux i386 first, specify EM22/24 compatibility, and verify
  artifacts and missing-runtime refusals in native, Node and the remaining
  supported browser engines with offline assets.
- [ ] **P1-4 / F2–F3 — Add one direct producer at a time.** Coordinate a
  Cowgol typed EM emitter preserving static workspace and recursion rules.
  Separately qualify CrispBASIC's compact C89/EM44 checked32 bridge with
  early unsupported-feature refusals. Defer rich lowering until its
  exact64, float, string, array and error contracts pass independently.
- [ ] **P1-4 / EM06 — Qualify mixed-language native calls.** Choose one
  profile and run calls in both directions with explicitly documented
  startup, data ownership, error propagation and ABI controls.
- [ ] **P1-5 / W64-4 — Adopt exact values in consumers.** Choose one
  Cowgol or CrispBASIC operation and verify exact cross-model results
  and serialization against W64-1 oracles. Keep compact signed32 as
  a separate route.
- [ ] **P1-6 / E3 — Qualify mobile and embedded webviews.** Name one
  device, OS and host application per cell. Exercise offline install,
  compile/run, restart and unsupported-runner refusal. Record the engine,
  package digest and resource limit for the actual device.
- [ ] **P1-7 / D1–D2 — Make corpora reproducible.** Produce regenerable
  inventories with source rights, deduplication, pins and flags. Reduce
  one priority C failure through link and execution, then qualify one
  small licensed corpus each for Pascal, Modula-2 and BASIC. Separate
  dialect, missing library, resource, build and wrong-output failures.
- [ ] **P1-8 / H1–H2 — Pilot a shared application ABI.** Define versioned
  fixed-width types, ownership, errors and capability discovery. Run an
  identical console/clock/file fixture through C, Pascal, Modula-2 and
  BASIC on one hosted and one retro target. Check EOF, quota, deadline,
  concurrent sessions, cancellation and recovery. Then compare Cowgol
  `bw_*` and CrispBASIC GPIO/read/latch/clock semantics using independent
  traces before adding GPIO or graphics bindings.
- [ ] **P1-9 / A4 — Reduce the next C library compatibility failure.**
  Select one remaining integer or floating I/O case from the
  [runtime audit](doc/audit/2026-12-15/c-runtime-linux-local.json) or a new
  reproducer. Require exact reference output and malformed-input controls
  on Linux i386 and m68k at default optimization and `-O6`.
  - *In progress (Antigravity, branch `improve/post-519-hardening`, base `main` `cf4c990dd`)*:
    Verified `signal()`/`raise()` (`mach/arm/tests/signals.c`) and IEEE NaN
    ordering (`tests/plat/nan-order/nan-order,c,.c`) across `linux386`,
    `linux68k`, `linuxarm`, and `linuxmips` at `-O0`/`-O4`/`-O6`, and fixed
    negative-zero loss in `libcc.ansi` `strtod()`/`sscanf()` (`ext_comp.c`)
    with `tests/cuf64/strtod-negzero.c` wired into `scripts/check-c-runtime.sh`.
    Next: audit remaining `libcc.ansi` `printf`/`scanf` and `math` edge cases
    across Linux targets (including `linuxppc`) and 16-bit targets (`msdos86`/`cpm`).

### P1-10. Turbo51 and i51

- [ ] **T51-2 — Narrow remaining trap dependencies.** Check the current
  Example 4 map against the [trap linkage audit](doc/TURBO51-TRAP-LINKAGE.md).
  Target a still-reachable checked path only when its preconditions can be
  proved. Preserve mixed-object checks and the indirect SFR guard. Compare
  map, size, cycles and exact output across the five targets.
- [ ] **T51-3 — Qualify the direct writer compiler route.** First prove the
  file address and literal address space before selecting the short writer
  for a nonempty string of at most 255 bytes. Retain the general path for
  unproven operands. Verify exact UART, current buffer byte, reassignment,
  formatted/mixed output, both flush ABIs and absolute SFR-window refusal.
  The size gate is under 600 bytes for compiled STC12 HelloWorld. Measure
  cycles and include code-window controls for STC89 and STC15W.
- [ ] **T51-4 — Design the storage mode for Examples 3 and 7.** Requires
  maintainer approval before implementing the storage redesign. Specify
  bit Booleans, IDATA globals, static parameters, `MemIDATA`/`MemXDATA`
  and absolute placement across em_pc, i51 codegen and the linker. The
  implementation gate is both examples unchanged in emu8051, regression
  fixtures, and byte-identical ordinary Pascal output without `-T`.
- [ ] **T51-5 — Pilot packed Turbo51 records.** Qualify three-byte
  `SizeOf` for three-byte records under `-T`, including variants and
  set/stack regressions on STC89 and STC15W. Preserve regular Pascal layout.
- [ ] **O-1 — Reduce one i51 runtime footprint.** Pick a measured float,
  printf or language-floor hotspot. Require the size/runtime gate, refresh
  `tests/i51/baseline.json` from the exact run, then regenerate
  `doc/I51-PARITY.md` and any changed SDCC comparison figures. A physical
  STC claim requires a separate board receipt with recorded part and clock.

## P2/P3 — New outputs and target qualification

### Target infrastructure

- [ ] **T-S1 — Add a missing common fixture cell.** Choose one target and
  language in the [runner inventory](tests/targets/runners.json). Compare
  reproducible image bytes, 42-to-48 edit, exact I/O, ROM/RAM, cycles and
  high-water stack. Add one bounded matrix smoke test.
- [ ] **T-S2 / T-S3 — Add one needed writer or relocation.** Tie it to a
  concrete platform ABI. For a writer, verify metadata and refusal cases
  with an independent reader. For a relocation, link two modules at two
  positions, check exact bytes and reject overflow or unsupported forms.
  Native64 writers and relocations belong to their W5–W9 slices.
- [ ] **T-S4 — Pilot shared soft float.** Select one FPU-less target and
  qualify single-precision helper ABI against exact IEEE golden vectors,
  including boundary/refusal cases and flash/stack cost. Add double and
  other 6502, Z80, AVR, Cortex-M0 or Xtensa cells separately.
- [ ] **T-S5 — Document an `mcg` backend starting point.** Extract
  instruction selection, register, ABI and frame conventions from the
  maintained PowerPC or MIPS backend. Validate the guide against a
  minimal new backend fixture and independently assembled bytes.
- [ ] **T-S6 — Complete the runner inventory and VPS install recipes.**
  Add versioned setup and a quick replay for one uncovered oracle from
  QEMU user/system, rp2040js, avr8js/simavr, bw-board, LabWired, Renode
  or Wine. Then qualify additional board-specific differential fixtures.
  Include exact exit, UART and a reset or early-failure control.
- [ ] **T-S6-LabWired — Land and pin the semihosting interface.** Triage
  the failed board, performance, formatting, feature-off and browser
  checks on fork [PR #320](https://github.com/CrispStrobe/labwired-core/pull/320).
  Separate runner problems from source failures. Require clean exact-head
  checks and a compatible Wasm artifact before changing the ACK pin.
  Replay exact status for `SYS_EXIT_EXTENDED`, halt, and reset through
  the QEMU/LabWired firmware comparison on the pinned revisions.
- [ ] **T-S6-upstream — Reconcile LabWired upstream in isolation.** Inventory
  upstream changes against the fork's current pin and semihosting patch.
  Stage one compatible batch on a fork branch, compare feature-on/off,
  native, Wasm, board and throughput results, then update ACK only after
  the pinned end-to-end replay passes.
- [ ] **SC03 — Pilot firmware stack budgets.** Compare an i51 static
  linker proof and a Cowgol workspace/liveness proof for one main/ISR
  overlap fixture. Record measured stack and reject an over-budget build.

### Embedded, retro and emulator lanes

- [ ] **T-AVR — Qualify the ATmega328P platform on boards.** The integer C
  platform is in the default build and in releases from 0.1.0-rc.6, marked
  experimental. An extracted copy passes in avr8js and simavr, and random C
  programs match avr-gcc. [AVR notes](NOTES-AVR.md) sections 17 to 23 have the
  measurements. Remaining, in order:
  1. Boot a physical Uno R3 and Nano: startup, UART output and reset.
  2. Shorten calls and jumps between modules in the linker. They are most of
     the flash that could still be saved.
  3. ATmega2560 memory, vectors and peripheral mapping. Coordinate soft float
     with T-S4.
- [ ] **T-THUMB — Qualify the next Cortex-M board.** Pick one of STM32F030,
  STM32F411 or micro:bit v2. Specify flash/SRAM, reset vectors, startup,
  IRQ and UART. Run a matching emulator image with dirty RAM and exit
  checks. Track a Pico BOOTSEL cold boot separately from RP2040 emulator
  receipts. Survey PyBadge only with a specific chip and loader.
- [ ] **T-6502 / P2-5 — Extend Eater profiles.** Run the common edit,
  Pascal and CrispLib CRC probes on two CPU cores with stop/reset and
  ROM/RAM/cycle/stack records. Verify the current Brickwright ACK Code
  supplier, then pilot Modula-2 or BASIC separately. Qualify any KIM-1,
  CP/M-65, Apple II or C64 route with its own image and memory map.
- [ ] **T-Z80 — Select a Spectrum or MSX pilot.** Inventory the existing
  Z80 backend and loader assumptions. Specify the new machine's image,
  entry, memory, console and exit contract. Require a reproducible output
  and byte-exact guest replay before claiming any language cell.
- [ ] **T-ARM — Scope a bare Raspberry Pi pilot.** Select board and ARM
  mode, then document image/boot protocol, UART, memory and exception
  handoff. Require a minimal guest execution and preserve the independent
  Linux EABI and VideoCore routes.
- [ ] **T-RV32 — Scope one RV32 firmware pilot.** Choose ESP32-C3, Pico 2
  Hazard3 or CH32V, then freeze ISA subset, ABI, linker map and execution
  oracle. Qualify one integer `mcg` path to ELF/image, independently
  checked relocation bytes and guest UART/exit before adding libraries.
- [ ] **T-XTENSA — Identify an ESP8266 LX106 execution oracle.** Select a
  firmware loader and oracle for the LX106, record the image and ABI
  proof, and require a verified hello before codegen. Keep LX6/LX7 and
  differing ESP32 variants as separate cells.

<a id="nes-and-amiga-native-compilation--14-december-2026"></a>

### NES and Amiga native compilation

- [ ] **NES-06a — Freeze the mapper-0 contract.** With RETRO-00 and
  NES-02, select NROM geometry and confirm 2 KiB RAM, zero-page, stack,
  decimal mode and IRQ budgets for the existing 2A03 diagnostic.
  Record libc exclusions and the original fixture's emulator contract.
- [ ] **NES-06b — Deliver the bounded C NROM platform.** Add `plat/nes`,
  reset/NMI/IRQ, RAM startup, minimal runtime and iNES writer. Verify
  exact header/vectors, two modules, dirty BSS, stack canaries, native/Wasm
  byte identity and 42-to-48 emulator RAM output. Reject malformed or
  oversized images. Qualify Pascal, then other languages independently.
- [ ] **AMIGA-02a/b — Freeze the bare 68000 boot handoff.** With the ROM
  owner, specify load/entry/vectors, stack alignment, memory, mailbox or
  console and exit. Reuse ACK's m68k4 and the Musashi preflight. Compare
  two-module C output, dirty BSS, arithmetic, invalid instruction/image
  and bounded stop. Verify fixed load or two relocations as declared,
  compare native/Wasm bytes, then run real OCS boot after AMIGA-01/05.
- [ ] **AMIGA-03 — Produce and execute a genuine AmigaOS HUNK.** After
  the bare contract and compatible ROM/OS, implement validated
  CODE/DATA/BSS, relocation/symbol records and Exec/DOS calling ABI.
  Run two modules at two bases on the admitted OS and check bad records,
  missing services and CPU mismatch. Qualify languages per ABI.
- [ ] **RETRO-02/04 — Qualify Brickwright's artifact and debug handoff.**
  Bind relocated symbols, segment/bank metadata and source maps to each
  image. Test interrupt/call stepping, stale-map refusal and bounded stop.
  Qualify BASIC/Logo-generated C89 and CrispLib adapters separately with
  explicit width refusals, licenses, suppliers and resource measurements.
- [ ] **AMIGA-09 — Evaluate broader Amiga runtime after the HUNK gate.**
  Select one additional library or frontend, document ROM/OS provenance
  and available original or permitted startup sources, then run its
  workload within verified ABI and memory limits.

### Wide models and conditional platforms

- [ ] **W64-2 / W2 — Finish the versioned address model.** Specify the next
  wide word/pointer combination, object/image offsets and relocations,
  compatible EM22/24/44 readers and bounded browser memory. Use the
  [wide model tasks](doc/WIDE-MODEL-TASKS.md) and
  [interpreter audit](doc/WIDE-EM-INTERPRETER-AUDIT.md). Require round-trip
  versioned images, old-reader controls and out-of-range refusal.
- [ ] **W64-3 / W5–W9 — Qualify native64 one ABI at a time.** Run the
  current-source opt-in Apple Silicon console in hosted and relocated
  installed environments before promotion. Independently pilot Linux
  AArch64 and x86-64, then Intel macOS and Windows x64 after their model
  and backend gates. Use distinct ABI, runtime, header, loader and
  execution receipts. Treat owned ELF64/PE32+/Mach-O writers, signing,
  Windows ARM64, universal packaging and GUI/foreign-library interop
  as separate increments.
- [ ] **P2-4 — Scope conditional ports when a consumer is named.** Open
  one feasibility task per request for Linux RV64, FreeBSD, Pico 2 M33
  or Hazard3, Atari ST, Mega Drive or a dormant backend. Require a named
  owner, real workload, ABI/loader/device contract, dependency inventory
  and an independent execution oracle before implementation.
