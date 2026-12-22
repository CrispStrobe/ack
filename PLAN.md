# ACK development plan

## NES and Amiga native compilation — 14 December 2026

Advance the existing T-NES and T-68K entries; see the [shared NES/Amiga roadmap](https://github.com/CrispStrobe/brickwright/blob/main/docs/NES-AMIGA-ROADMAP.md) for dependencies and downstream gates. **New target tasks open.** Do not redo the merged mach/6500 revival, byte-half relocations, a65lod or Eater work: [NOTES-6500.md](NOTES-6500.md), current README and WASM catalog supersede the older P2-5 initial-state narrative. Eater currently advertises C/Pascal; Linux68000 advertises C/Pascal/Modula-2. Linux/MINIX68K runners already reuse Musashi; keep their loader/syscall contracts distinct. Use the existing SC01 data models, SC05 packaging/license and SC06 debugger work.

- [ ] **NES-06a — T-NES feasibility (P1; RETRO-00, NES-02).** Inventory actual mach/6500 instruction selection, zero-page pseudo registers, hardware/software stack, 16-bit word/32-bit helpers and decimal-mode assumptions. Use original bounded fixture on Ricoh 2A03, not Eater VIA. Measure 2 KiB CPU RAM constraints and choose explicit NROM geometry; preserve failures if general libc will not fit.
- [ ] **NES-06b — T-NES platform.** Add proposed plat/nes startup/reset/NMI/IRQ, RAM initialization, controller or agreed test result, separate platform libraries and iNES writer reusing a65lod/relocation tests where appropriate. C first; 42->48 source edit, two linked modules, exact header/vectors, initialized data/BSS, bounds, stack canaries and correct IRQ/decimal behavior. Native and WASM SDK byte comparison and actual NES emulator replay; reject malformed or overbudget images. Add Pascal only after its runtime and memory tests, then Modula-2, BASIC and other frontends individually if viable.
- [ ] **AMIGA-02a — Base-68000 bare platform (P0; RETRO-00).** Reuse mach/m68k4 and existing Musashi generator/disassembly/CPU hooks from plat/linux68k/emu and MINIX pilot. Freeze actual ACK data model, calling convention, register/stack alignment and load/entry/vector/interrupt contracts with ROM owner. Implement startup, bounded byte output or agreed mailbox and termination; no Linux syscall or MINIX message adapter. Use independent 68000 CPU-only runner, separately audit Musashi/SoftFloat selected notice closure; do not replace vAmiga/Moira.
- [ ] **AMIGA-02b — Bare artifact and runtime.** Emit documented bare image/boot-loader artifact, companion symbols and loader validation; compare original 42->48 C, multi-module data/relocation, BSS in dirty RAM, signed/unsigned arithmetic, invalid instruction/image and bounded execution. Relocatable tests at two addresses; static image declared fixed. Native/WASM bytes, Musashi CPU execution, then real boot/OCS full-system replay (AMIGA-01/05); add Pascal and Modula-2 in separately measured cells. Full system and CPU-only receipts distinct.
- [ ] **AMIGA-03 — Actual AmigaOS HUNK (P1; AMIGA-02, compatible ROM/OS in AMIGA-05).** Implement validated CODE/DATA/BSS + relocation/symbol records, shared converter fixture contract for other compilers, correct loader/endian/alignment/Exec and DOS library calling ABI, startup/exit/runtime calls. Test two modules and two relocated bases, reject malformed HUNK/unhandled relocation, CPU mismatch and missing OS services; run actual HUNK on admitted OS. No `amigacpm`, TOS or Linux ELF relabel. Expand C/Pascal/Modula-2 and other frontends by separately qualified runtime/ABI, not historical presence.
- [ ] **RETRO-02/04 — Metadata and release.** Bind source/target/artifact and relocated line/segment/bank symbols to exact output; adapt existing SC06 and Brickwright Code debugger, no new protocol. Step over actual calls/interrupts, stale-map refusal and bounded stop. Test compact BASIC/Logo-generated C89 and CrispLib ABI adapters as independent consumers, including fixed-width requirements; reject unsupported C99/int64 rather than silently narrowing. Record native/WASM compiler equality, program sizes and RAM/cycles/stack, exact licenses and supplier pin; hardware and browser guest execution separate.
- [ ] **AMIGA-09 — OS/runtime expansion (P2).** Broader HUNK libraries, additional languages and interpreted profiles only after real ABI and resource proof. Coordinate independent original minimal ROM startup with AMIGA-05; AROS APL or experimental Kickstart replacements need provenance and permission review, no proprietary ROM assets.

**DoD:** each named platform/language/optimization/profile row earns actual guest execution and negative controls; no blanket target claim. Keep the existing hosted release, EM, native64 and portable host work independent.

The [NES backend and RAM inventory](doc/NES-6500-SOURCE-INVENTORY.md)
records 6500 code generation, stack layout and relocation costs. Its
[2A03 diagnostic](doc/NES-6500-SOURCE-INVENTORY.md#cpu-model-feasibility-replay--15-december-2026)
replayed the two-module C result change from 42 to 48 with 16 and 32 KiB
PRG images and exercised six rejection controls.
The [Amiga 68000 preflight](doc/AMIGA-68000-CPU-PREFLIGHT.md) records the
fixed-address two-module CPU diagnostic. RETRO-00 still owns platform
contracts, and the NES-02 and Amiga full-system gates remain open.

Updated 14 December 2026. This is the forward plan. Delivered work, revisions
and evidence are in [HISTORY.md](HISTORY.md). The canonical cross-project
scope is the [shared toolchain roadmap](doc/SHARED-TOOLCHAIN-ROADMAP.md); this
file maps it to ACK's current priorities and scoped tasks.

## Checkpoint — 14 December 2026 (read this first)

This section is the hand-off point. A fresh agent should be able to act from
it alone; the rest of this file is the longer-range plan.

### Active claims — 19 December 2026

**ATmega328P ACK driver prototype under review (Hermes and Codex).**
One opt-in ACK driver command produces Intel HEX for an integer-only C
fixture. AVR8js and simavr verify startup memory, exact UART output and exit
at the linked terminal. The target matrix runs the same probe.
Default platform installation, full libc, soft float and ATmega2560 remain
open. Hermes is checking raw AVR divide and remainder helper ABI coverage
for the zero-divisor and signed-overflow cases.

**LabWired classic ESP32 throughput completed (Codex, 2026-12-21).**
[LabWired #323](https://github.com/CrispStrobe/labwired-core/pull/323)
merged at `390f0529f`. The rotated batch now coalesces the trailing
partial iteration. At the same batch width, all three classic ESP32
workloads fell from 2.30 to about 1.58 host instructions per guest step.
[Linux Core Perf](https://github.com/CrispStrobe/labwired-core/actions/runs/50779356219)
passed on `ccdc7346d` with the existing thresholds. The event-scheduler
suite passed 6,954 tests locally. Replay of the retained ESP32 CI firmware
matched stepped CPU state, stack data and cycles at five instruction budgets
up to 1,200,000.

**Release and provider qualification (Codex, 2026-12-21).** The
[published rc.3 release](https://github.com/CrispStrobe/ack/releases/tag/v0.1.0-rc.3)
has all 20 assets. Their sizes and SHA-256 digests match GitHub's release
inventory, and every entry in `SHA256SUMS` passed. The
[packaged Linux SDK replay](https://github.com/CrispStrobe/ack/actions/runs/50778677217)
passed all 28 MINIX68K executions and matched the retained guest image
hashes. The runner was built from the release tag; the compiler was
extracted from the published archive.

CrispWright's EM44 Code checksum ran with the installed `2c25cc73` pin
and the rc.3 Wasm archive. The C89 provider printed 10673 before the edit
and 14736 after saving and reopening the edited SB3 in Chromium.
[CrispWright #2936](https://github.com/CrispStrobe/crispwright/pull/2936)
restored byte identity to the existing sb3-creator pin and merged at
`77437acaa`. The EM22 Code route
[CrispWright #2934](https://github.com/CrispStrobe/crispwright/pull/2934)
merged at `8a518158f`.
The separate CP/M console route
[CrispWright #2935](https://github.com/CrispStrobe/crispwright/pull/2935)
merged at `21836678c`. Both provider routes compared
linked outputs with the extracted native compiler, passed the SB3 replay,
and refused execution without the matching packaged runner.
The CP/M console now has its own Code matrix ID, while the Z80 simulator
keeps its existing ID. The revised head passed 1,223 source tests,
11 toolbar tests and live Chromium replay with both the installed pin
and the rc.3 package.
[Production CI](https://github.com/CrispStrobe/crispwright/actions/runs/50806274158/job/156825334091)
passed on `189933c427`, including the live language matrix check.

**AVR integer division completed (Codex, 2026-12-21).**
[#489](https://github.com/CrispStrobe/ack/pull/489) merged at
`22c1212c1` after [full push CI](https://github.com/CrispStrobe/ack/actions/runs/50779080742)
passed on the tested head. The linked C regression and 520 direct helper
comparisons passed in avr8js and simavr. The independent simavr runner
[landed in #490](https://github.com/CrispStrobe/ack/pull/490)
at `fb3ec516b`.

T51-3 remains open. The rc.3 SDK replay covered five 8051 targets.
Two of the 65 fixture cases are excluded by their target declarations. The original STC12 HelloWorld measured 1157 bytes and
7808 cycles. A guarded assembly prototype for direct writes and Assign
measured 724 bytes and 2688 cycles with identical output. It covered the
HelloWorld calling sequence. The size target remains under 600 bytes,
with separate controls for formatted writes and mixed files.
[ACK #491](https://github.com/CrispStrobe/ack/pull/491) merged at
`2ba1913e2` after [full push CI](https://github.com/CrispStrobe/ack/actions/runs/50786694031)
passed on the tested head. It tail-calls the trap and driver-flush ABI entries. With the new compiler and
rc.3 libraries, HelloWorld ran in 7616 cycles and used 1138 bytes.
The driver fixture used 2338 bytes and 37312 cycles. All 63 applicable
Turbo51 fixture runs passed. Separate mixed-output and trap ABI
comparisons also matched rc.3. Relinking the guarded direct-write prototype
with the #491 compiler and rc.3 libraries used 677 flash bytes and
2,688 cycles with identical UART output. A second prototype with
statically known XDATA operands used 592 bytes and 2,560 cycles.
It omits address-window checks at those sites. A file declared
`absolute $ff80` traps with the guarded build but prints with the
unguarded one. The raw XDATA loads also return zeroes for literals
on STC89 and STC15W. Using a code-memory read for this literal
restored output on both parts, with static prototype sizes of 605
and 643 bytes respectively. Compiler selection needs to prove the
file address and the string's address space, and retain the general
path for unproven operands. Neither prototype is a compiler route.

**AVR division helper boundary regression under review (Hermes and Codex).**
The AVR runtime suite directly checks zero divisors, signed minimum divided
by minus one, and stack balance for the four 32-bit helpers. The fixture
passed in avr8js and simavr.

**HP-6 transformation priority widths completed (Codex, 2026-12-20).**
Descriptor and `-Rphase:n` priorities retain their signed integer range.
The driver sums priorities in 64 bits before comparing paths. Four
EM44 cases linked and ran, including priority 65536 through both inputs
and a path with two `INT_MAX` priorities. Six out-of-range values
across both inputs were rejected on native macOS and wasm32. The native
optimizer suite also passed with UBSan.

**HP-6 optimizer level storage completed (Codex, 2026-12-20).**
Optimizer levels retain their integer width through phase selection.
`-O65536` matched `-O4` in three live EM44 inlining fixtures.
A descriptor level of 65536 selected its optimizer at the exact
threshold. All three descriptor range refusals passed on native macOS
and wasm32, and the native optimizer suite also passed with UBSan.

**HP-6 driver option widths completed (Codex, 2026-12-20).**
The ACK driver checks the numeric range of `-O` and `-v` and the
accumulated verbosity. Eight accepted forms and nine range refusals
passed on macOS and wasm32. The instrumented native driver passed the
same controls, and the full EM22/EM44 optimizer suite passed locally.

**T-S6 Cortex-M oracle completed (Codex, 2026-12-20).** The
[LabWired comparison](tests/cortex-m/run-labwired.mjs) builds the same
ACK fixture for each of micro:bit v1, STM32F1 and STM32F4 and compares
QEMU and LabWired. All six interpreter and JIT-enabled runs passed with
the local engine at `eb76403a` and cw-board at `5d479028`. The broader
runner inventory and VPS install recipes remain open.

**T-S3 Thumb literal-pool alignment completed (Codex, 2026-12-20).**
Thumb objects now declare word alignment so a short assembly object
leaves the next module's PC-relative instructions aligned. The
two-object fixture matched GNU's linked bytes and returned 42 in QEMU.
The full Thumb suite and live micro:bit v1, STM32F1, STM32F4 and RP2040
matrix checks passed.

**Cortex-M and integration audit completed (Codex, 2026-12-20).**
[#470](https://github.com/CrispStrobe/ack/pull/470) and the archive test
repair [#471](https://github.com/CrispStrobe/ack/pull/471) are merged.
See the [Cortex-M and CrispWright audit](doc/audit/2026-12-20/cortex-m-integration.md)
for the QEMU, LabWired, AVR and archive evidence and follow-up integration
gates. Hermes retains the target expansion lanes.

**AVR lane claim (Hermes, updated 2026-12-21).** Target expansion: `microbit1` and
`stm32f1` landed as PR #470 (merged `a9bbd8e6d`). This receipt also records the
closure of #464 (superseded by #468/#469) and the merge of #461 and #462.
[PR #485](https://github.com/CrispStrobe/ack/pull/485) is merged as the AVR
compiler candidate. The assembler, relocation and mcg checks pass, and the ACK
and avr-gcc skeleton images both return 42 in avr8js; the ATmega328P
startup/UART replay also passes. The AVR C runtime sweep code-generates 152 of
181 EM22 objects (the 29 failures are float/double). A linked probe checks
32-bit add, subtract, AND, OR and XOR in avr8js and passes. The `.bls4`
block-move helper is now implemented: the missing-helper link failure was
reproduced, and the linked setjmp/longjmp fixture returns 42 in avr8js
(305 instructions; see NOTES-AVR.md section 15 and `mach/avr/tests/run.sh`).
Platform/driver integration, 32-bit divide/modulo and soft float remain
separate tasks.

**rc.3 published (Codex, 2026-12-21).** The
[release workflow](https://github.com/CrispStrobe/ack/actions/runs/50660678422)
published source `792d96093`. The
[MINIX68K source-matched replay](doc/audit/2026-12-20/minix68k-rc3.json)
passed 28 cases each on native ACK, Node and Chromium. The
[packaged Linux replay](https://github.com/CrispStrobe/ack/actions/runs/50778677217)
repeated 28 cases using the downloaded compiler.

**Archive replacement and output fixes completed (Codex, 2026-12-20).**
[#469](https://github.com/CrispStrobe/ack/pull/469) merged at `a40bb199c`.
`aal r` and `aal ru` keep an existing member when its replacement source
cannot be opened. A short read aborts the rebuild and preserves the
original archive. `aal p` can print multiple members in one invocation.
The exact merge tree passed 27 archive controls and the STM32F4 QEMU
matrix. An injected short read preserved the original archive byte-for-byte.

**Archive date bounds completed (Codex, 2026-12-20).**
[#468](https://github.com/CrispStrobe/ack/pull/468) merged at `d8469b6ba`.
Archive writes and `aal -u` now clamp dates to the existing signed 32-bit
range. Legacy negative dates retain their encoding. The exact merge tree
passed 25 local archive controls, 84 compact-library controls, and the
STM32F4 QEMU matrix. The author closed [#464](https://github.com/CrispStrobe/ack/pull/464)
as superseded. Exact post-2038 timestamps still require a format decision.

**Tooling and STM32F4 follow-ups completed (Codex, 2026-12-20).**
[#466](https://github.com/CrispStrobe/ack/pull/466) restored the release-note
link test. [#462](https://github.com/CrispStrobe/ack/pull/462) corrected the
tool manual pages. [#465](https://github.com/CrispStrobe/ack/pull/465) added
STM32F4 after local and hosted QEMU qualification.
[#467](https://github.com/CrispStrobe/ack/pull/467) fixed the `aal -u`
comparison. It passed 22 archive controls on the integration tree and
the [hosted quick check](https://github.com/CrispStrobe/ack/actions/runs/50577096103).

**Active claims receipt (Hermes, 2026-12-19).** Status of the lanes claimed
earlier today:

- **MC6800 follow-ups:** #333 landed as PR #459 (merged `87f150e51`);
  #332 was already fixed by the merged #450 MC6800 port, and its sample
  generates the byte-order reorder sequence with the staged e6800 tools.
- **Linux libsys termios bindings:** #127 was already implemented by
  `84ef80047` on main (`plat/linux/include/termios.h`,
  `plat/linux/libsys/termios.c`, `tests/posix/linux-headers.c`); no new
  code was needed.
- **C/Pascal linker correctness:** #38 landed as PR #460 (merged
  `ec260ff3a`); #43 is PR #461 (merged `3c93d7d83`, Pascal malloc/free
  runtime names).
- **Tooling and housekeeping:** #190 and #201 are documented in PR #462
  (merged); #339 was already covered by the build prerequisites in
  `doc/WORKFLOWS.md`; #185 date/replacement work landed as #468/#469 and #464
  was closed as superseded. The uid/gid and 14-character name-width parts of
  #185 remain a separate archive-format decision.

No other lane claim remains; another agent may take the remaining #185
archive-format decision if one is agreed.

### Active lanes — 15 December 2026

| Lane | Current evidence and next gate |
| --- | --- |
| R-1 SDK release | [Attempt 4](https://github.com/CrispStrobe/ack/actions/runs/49237808513/attempts/4) retries the missing macOS arm64 job and its dependent staging on fixed source `891e676b`. A [successful run on the same runner label](https://github.com/CrispStrobe/ack/actions/runs/49490856269/job/152356894056) justified the retry. GitHub cancelled the Apple Silicon job without assigning a runner. The [dependent stage](https://github.com/CrispStrobe/ack/actions/runs/49237808513/job/152596981787) was still queued. Complete staging and the original-artifact audit remain open. GitHub reports that the repository's immutable releases setting is disabled. |
| P0-2/3 Pascal provider | The updated [#394](https://github.com/CrispStrobe/ack/pull/394) package passed native ACK, Node and cold offline Chromium. The [original artifact](https://github.com/CrispStrobe/ack/actions/runs/49596515310/artifacts/16921157026) matched all 219 package files, seven execution records and the missing-runner control. [#394 merged](https://github.com/CrispStrobe/ack/commit/aba1af43f) and the immutable release remains pending. |
| P0-3 CP/M provider | The updated [#399](https://github.com/CrispStrobe/ack/pull/399) package passed both EM22 and CP/M provider qualification. The [original artifact](https://github.com/CrispStrobe/ack/actions/runs/49596522188/artifacts/16919659061) matched all 219 package files and seven execution records per profile. Its exact source passed the [Linux push run](https://github.com/CrispStrobe/ack/actions/runs/49595973190). Both provider profiles are merged. Verify their published packages and downstream pins independently. |
| P0-4 Pascal debugging | [#391](https://github.com/CrispStrobe/ack/pull/391) carries source/provider/image binding, nested and include line stops, stepping, cancellation, and stale map refusal. The [exact Linux push](https://github.com/CrispStrobe/ack/actions/runs/49507917349) passed all 130 steps at `2ea1f404`. The [packaged Wasm gate](https://github.com/CrispStrobe/ack/actions/runs/49507925801) passed on a merge preview whose tree is identical to that head. |
| P0-5 exact64 | The `891e676b` SDK admitted eight-byte C `long long` for Linux i386 and Linux68K and explicitly refused it for EM22/24/44, CP/M, MCS51 and Eater 65C02. A narrow `unsigned long` control compiled for all eight targets. The current Apple Silicon LP64 formatter and scanner passed the existing ASan/UBSan tests with long long and floating I/O independently enabled and disabled. This covers C admission and host runtime source; target formatting and other language mappings retain separate gates. [#434](https://github.com/CrispStrobe/ack/pull/434) merged the guest binary-file transport tests. |
| P0-6 DOS386 | [CrispWright #2800](https://github.com/CrispStrobe/crispwright/pull/2800) merged the exact FreeDOS child-status and output checks. Keep the fixture receipts tied to their downstream revision. |
| P0-6 MINIX68K | [#395](https://github.com/CrispStrobe/ack/pull/395) merged. The opt-in base-68000 software floating-point profile passed the [exact Linux push](https://github.com/CrispStrobe/ack/actions/runs/49594009517) and the [pinned Wasm run](https://github.com/CrispStrobe/ack/actions/runs/49594010892). |
| P0-7 EM host I/O | [#392](https://github.com/CrispStrobe/ack/pull/392) validates the requested destination before host reads. The published baseline consumes a queued byte before rejecting the request. The candidate passed 73 EM22, 73 EM24, and 76 EM44 native macOS/Node-Wasm controls. [#397](https://github.com/CrispStrobe/ack/pull/397) adds package version and manifest-pin checks, bounded file results, and blocked-read restart controls. Its local replay passed all 58 request controls and the Node and Chromium linked-image suites. The exact-source hosted replay remains open. |
| P0-7 frame inspection | [#400](https://github.com/CrispStrobe/ack/pull/400) merged after the [exact Linux push](https://github.com/CrispStrobe/ack/actions/runs/49533034417/attempts/2) and the [identical-tree Wasm merge preview](https://github.com/CrispStrobe/ack/actions/runs/49533172825) passed. It reads up to 64 current-frame local bytes at a line stop and marks undefined bytes. Named and typed values still need source-map support. |
| P1-9 C number handling | [#402](https://github.com/CrispStrobe/ack/pull/402) merged after its Linux guest gate passed. The runtime exponent, streaming decimal scanner, long C token and exact decimal formatter branches each passed local Linux i386 and m68k execution at default optimization and `-O6`. The [local replay](doc/audit/2026-12-15/c-runtime-linux-local.json) records 44 candidate runs and six baseline failures. All four hosted Linux guest gates passed. [#409](https://github.com/CrispStrobe/ack/pull/409) adds integer formatter bounds, verified on EM22 and CP/M. |
| P1-10 Turbo51 | [#403](https://github.com/CrispStrobe/ack/pull/403) uses a bounded remainder for positive-bound Turbo51 Random. In the local overlay, STC12 Example 4 fell from 1,714 to 1,614 bytes and omitted .trap. The lean benchmark took 220,352 cycles instead of 240,384, with identical output. All five part replays passed. The checked mixed-object path remains available, and exact-source CI is pending. |
| P1-2 linked image evidence | [#398](https://github.com/CrispStrobe/ack/pull/398) checks EM and Linux ELF32 headers before running matrix outputs. Its local gate accepted 27 original outputs and rejected 55 header mutations. The [exact Linux gate](https://github.com/CrispStrobe/ack/actions/runs/49529778108/attempts/2) passed, and the [hosted Wasm matrix](https://github.com/CrispStrobe/ack/actions/runs/49634109012) is queued. |
| HP-6 host portability | [#393](https://github.com/CrispStrobe/ack/pull/393) checks LLgen temporary action positioning and close failures. All five regenerated parser outputs matched the baseline. Injected tell, seek, and close failures produced diagnostics and clean exit on Apple Silicon. Full Linux push qualification is pending. |
| AMIGA-02a CPU preflight | The [reset-vector replay](doc/AMIGA-68000-CPU-PREFLIGHT.md#reset-vector-cpu-replay--15-december-2026) exercised four cases through the 68000 reset, startup, and completion path and rejected six negative controls. The ROM/loader artifact and agreed machine handoff still gate the bare platform. |

The [Pascal package audit](doc/audit/2026-12-15/pascal-updated-packages.json)
records the producer jobs, original artifacts, source and manifest hashes,
hosted execution receipts, and a fresh local offline Chromium replay of each
downloaded package.

The [P0-7 input fixture](https://github.com/CrispStrobe/ack/commit/6f92bf09fb00fafa3cfedf3d9033ab181af6c43f)
also passed a local Apple Silicon blocked-read deadline and fresh-run check.
The same EM44 image received byte `ff` exactly and recognized EOF in Node and
Chromium with the Wasm runner from the #386 merge-preview artifact. The preflight used the
rehearsal compiler and two runner revisions. The shared package and session
gate still needs one source revision.

### Where we stand

- **Modern native64 output remains separate from compiler-host SDKs.** W6
  x86-64, W7 Windows x64/PE32+ and W8b Intel macOS are not implemented on
  current main. Apple Silicon has an opt-in draft console prototype
  ([#265](https://github.com/CrispStrobe/ack/pull/265)), not a merged general
  native C target. The [W5–W9 desktop slices](doc/WIDE-MODEL-TASKS.md#native64-desktop-implementation-slices-open-unless-cited-as-qualified)
  contain source/runtime/ABI/output DoDs. Modern graphical Brickwright and
  CrispBASIC applications use an independent C99/Clang/SDL route.
- **HP-6 object-size totals integrated.**
  [#376](https://github.com/CrispStrobe/ack/pull/376) merged at `fa73ddde`
  after reviewed head `d0ab24ad` passed all 128 full push steps. `asize`
  now preserves unsigned section totals independently of host `long`.
  The [qualification](doc/audit/2026-12-14/asize-qualification/README.md)
  retains 13 exact outputs per tested profile, eight original long32
  failures, Linux/Intel Mac/Windows/wasm32 receipts and a fresh replay of
  the downloaded Linux SDK tool. Apple Silicon was cancelled without an
  assigned runner or executed steps. The frozen `891e676b` SDK predates this fix.
- **Retry-aware SDK artifact verification integrated.**
  [#377](https://github.com/CrispStrobe/ack/pull/377) merged at `1848702f`
  after reviewed head `56666d47` passed all 127 full push steps. The
  [integration record](doc/audit/2026-12-14/sdk-retry-artifact-integration/integration.json)
  retains 28 regression checks and unchanged implementation bytes in the
  combined merge. The [verifier guide](doc/SDK-ARTIFACT-PROVENANCE.md)
  closes R-1's duplicate-name tooling gap using explicit original artifact,
  producer-job and upload-step identities. It continues to refuse both
  actual failed rc1 attempts and partial stages; complete packages and
  version-tag publication remain open.
- **i51/STC backend vs SDCC 4.2.0** (`-mmcs51 --model-large`, stc12, emulator):
  ACK passes 69 of 71 parity tests, SDCC 49. Over the 49 both pass, ACK images
  are 0.72x SDCC's size and take 0.78x its machine cycles
  ([doc/I51-PARITY.md](doc/I51-PARITY.md), regenerated from main at
  `0d461b4b0`). ACK is at or below SDCC's size on every test both pass.
- **Language floors on stc12** (`scripts/test-i51-languages.py`, `FLOOR_LIMIT`):
  Pascal ~1.86 KB, BASIC ~1.86 KB, Modula-2 ~1.54 KB, Occam ~0.93 KB.
- **CI gate:** `tests/i51/baseline.json` + `scripts/i51-baseline.py` fail a PR on
  >8 B growth per test, >0.5 % and >64-cycle slowdown, a lost pass, ACK larger
  than SDCC, or language image growth. Main is green with the baseline from
  `0d461b4b0` (after #273 ROM data in code memory and #282 shared `__writec`).
- **Release pipeline** (`.github/workflows/release.yml`, merged in #280):
  - A `v*` tag matching `util/ack/version.h` (now `0.1.0-rc.1`) builds Linux
    x86_64, a Windows x86_64 installer, macOS x86_64 (`macos-15-intel`) and
    macOS arm64 (`macos-15`), the Wasm compiler bundles, and runs
    `target-matrix.yml`.
  - **Required for publish:** source, Linux, Windows, Linux/Windows target
    jobs. **Optional:** both macOS builds, macOS targets, Wasm. Missing assets
    are listed in the release body. [#329](https://github.com/CrispStrobe/ack/pull/329)
    merged at `0212fd25`. It stages the Linux matrix before hashing and
    preserves unrelated checksums when adding assets.
  - `workflow_dispatch` without `tag` = full dry run, publishes nothing.
    With `tag=vX` and `platforms=...` it builds those platforms from the tag
    and uploads them to the existing release (`gh release upload --clobber`),
    merging `SHA256SUMS`.
  - The [earlier rehearsal](https://github.com/CrispStrobe/ack/actions/runs/48717133954)
    passed the required jobs, Intel Mac builds, Mac targets and Wasm.
    The Apple Silicon build failed. See R-3 for the subsequent fix.
  - [#333](https://github.com/CrispStrobe/ack/pull/333) merged at `77307c1b`.
    Its [candidate rehearsal](https://github.com/CrispStrobe/ack/actions/runs/49014391829)
    completed all native and Wasm packages, all three target jobs and staging
    at `81b5c7ce`. All 18 staged checksums and both relocated macOS SDKs
    are [verified](HISTORY.md#2026-12-12--completed-release-rehearsal-and-macos-archives).
    That revision predates the installed Linux checker and release-note staging.
- **Current rc1 candidate integrated at `891e676b`; complete package qualification blocked by GitHub arm64 capacity.**
  [#373](https://github.com/CrispStrobe/ack/pull/373) merged at `463584f6`,
  with exactly candidate tree `06c3fa36e86f3a44ef155035c48090ca208c4cd8`.
  The [integration record](doc/audit/2026-12-14/release-candidate-891e676b.json)
  verifies all six increments after `31da8062` and all 126 successful full
  push steps before merge. The [actual release Linux SDK](doc/audit/2026-12-14/linux-sdk-891e676b-replay.md)
  passes 4,440 conversion checks, 74 PE32 cases and 126 fresh C compilations
  and executions. The [package rehearsal](https://github.com/CrispStrobe/ack/actions/runs/49237808513)
  completed two failed attempts: Apple Silicon was cancelled twice without
  an assigned runner or steps. GitHub's original and retry annotations report
  hosted-runner acquisition failure, an internal server error and arm64
  capacity constraints. The other native packages, Wasm, all three target
  jobs and both partial staging jobs passed. The [blocked closeout](doc/audit/2026-12-14/rc1-891e676b-packages/reports/blocked-closeout.json)
  retains both attempts and both same-named partial staged artifacts. Each
  has 16 payloads and explicitly omits arm64; complete qualification remains open.
  The [fresh release Wasm Node replay](doc/audit/2026-12-14/rc1-891e676b-node/README.md)
  also passes 2,910 EM22/44 executions, 1,506 explicit unexecuted EM24 refusals,
  25 controls and 1,569 core-bearing fixture checks. Browser evidence retains
  its original implementation source. Keep the candidate branch fixed. The
  [current handoff](doc/audit/2026-12-14/release-publication-891e676b.md)
  separates completed source/installed checks from pending complete package
  qualification and the authenticated version-tag interface.
- **Historical corrected rc1 rehearsal qualified at `31da8062`.**
  [#357](https://github.com/CrispStrobe/ack/pull/357) selects revision
  `31da8062daf7d07aa9103a64e17cd454a1e29b34`, tree
  `a3f08e80ffbb4338e3264e9857b6d23274a2ac5b`, on the fixed branch
  `ci/release-rehearsal-rc1-31da8062`. It includes #352, #353 and #355,
  updates the release notes, and restores Intel macOS dependency installation
  from the runner image's exact Homebrew snapshot. Its
  [full push C/C++ CI](https://github.com/CrispStrobe/ack/actions/runs/49128190319)
  passed all 124 Linux steps. The
  [new rehearsal](https://github.com/CrispStrobe/ack/actions/runs/49128376124)
  passed all package, target and staging jobs. The
  [complete downloaded audit](doc/audit/2026-12-13/release-rehearsal-31da8062-complete.json)
  verifies all 19 staged checksums, four native packages, both Wasm archives,
  rendered notes, target receipts and 48 original relocated executions.
  All seven original ZIP digests and 1,850 extracted files are verified.
  The [integration record](doc/audit/2026-12-13/release-candidate-31da8062.json)
  binds #357's merge `70bb4831` to exactly this tree. The actual release
  Linux SDK passes 144 ELF32 cases, 48 AVR cases and 336 signed-remainder
  checks/images. Keep this branch fixed. The later PE32 correction #359 and
  conversion increments #361, #363, #365, #368 and #371 are included in the
  current `891e676b` candidate; its complete package rehearsal remains
  required before SDK publication. No SDK tag
  is published. The [publication handoff](doc/audit/2026-12-13/release-publication-31da8062.md)
  needs an authenticated interface supporting tag creation, then verification
  of the tag workflow's newly built downloads. Authorization is already present.
- **Historical `a10a6085` package rehearsal retained.**
  The audited revision is `a10a60854d286d69be0cd4cef9a474de8de422db`,
  tree `9834a041f4f6713aec88b85035db3b198db9319f`, on the fixed branch
  `ci/release-rehearsal-rc1-a10a6085`. Its exact-source full push CI and
  [complete rehearsal](https://github.com/CrispStrobe/ack/actions/runs/49099645387)
  passed. The [completed audit](doc/audit/2026-12-13/release-rehearsal-a10a6085-complete.json)
  verifies all 19 staged checksums, four native packages, both Wasm archives,
  rendered release notes, all three target receipts and 48 original native
  relocated executions. No optional package was missing. The original release
  Linux SDK replays retain 57 `a65lod` and 139 `aslod` passing cases.
  See the [delivery record](HISTORY.md#2026-12-13--complete-frozen-rc1-rehearsal-qualified)
  and [historical checkpoint and follow-up](doc/audit/2026-12-13/release-publication-a10a6085.md).
  This source predates signed remainder #352, the ELF32 correction #353 and
  the AVR converter correction #355. It retains the old ELF32 boundary
  defects and `aihexlod` symbol-table overflow and buffered-output failures.
  The corrected source above contains all three changes. Preserve the
  historical branch and its original receipts.
  No version tag or SDK release has been published. Tag creation also needs
  an authenticated interface that supports tags; the earlier session's
  connector supported branch publication only, Git had no push credentials,
  and the fallback browser was signed out.
- The standalone [Wasm publication run](https://github.com/CrispStrobe/ack/actions/runs/49020155229)
  passed and published [the package at `77307c1b`](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-77307c1b76adce6d862971824382d7783385637c).
  No `v0.1.0-rc.1` SDK tag has been pushed.
- [#338](https://github.com/CrispStrobe/ack/pull/338) merged at `4b88a0ae`
  after its full [push build](https://github.com/CrispStrobe/ack/actions/runs/49017387408)
  passed. The [release workflow on the merge](https://github.com/CrispStrobe/ack/actions/runs/49021738977)
  correctly skipped ordinary main-branch work. The standalone
  [target matrix](https://github.com/CrispStrobe/ack/actions/runs/49021738956)
  passed Linux, Intel macOS and Windows.
- [#337](https://github.com/CrispStrobe/ack/pull/337) merged at `eaa444ef`
  after its full [push C/C++ CI](https://github.com/CrispStrobe/ack/actions/runs/49017810726)
  passed at `e98fbc8e`. The actual SDK's installed runtime checker detected
  all ten missing-libconfig failures and passed all 104 tools with the
  library available. Its two optimized EM44 smoke runs passed. See the
  [downloaded SDK evidence](HISTORY.md#2026-12-12--release-tooling-merged-and-compiler-candidates-pending).
- [#339](https://github.com/CrispStrobe/ack/pull/339) merged at `ceb0b716`
  after its full [push C/C++ CI](https://github.com/CrispStrobe/ack/actions/runs/49018078293)
  passed at `12dcef13`. Staging includes the reviewed release notes in
  the checksum inventory, and publication uses the verified notes file.
- **P0-5 integrated:** [#344](https://github.com/CrispStrobe/ack/pull/344)
  merged at `4d2e813f`, then [#346](https://github.com/CrispStrobe/ack/pull/346)
  at `f58cee90`. Full EM22/24/44 now execute `MLI 8` and `SLI 8`.
  Their exact PR heads passed full push C/C++ CI, native long32/long64
  and pinned Wasm/browser qualification. See the [integration record](HISTORY.md#2026-12-13--signed-multiplication-and-left-shift-integrated).
- **P0-5 signed conversion integrated:** [#347](https://github.com/CrispStrobe/ack/pull/347)
  merged at `6f6384da` after the combined head `c3b64bf9` passed its
  [full push gate](https://github.com/CrispStrobe/ack/actions/runs/49075243587).
  `CII` preserves subword sources, signed bounds, conversion traps and
  optimizer stack effects. The earlier standalone receipts remain separate.
  The combined [local preflight](doc/audit/2026-12-13/em64-combined-integration.json)
  passes 2,128 checks over 1,686 images, and the new
  [native long32/long64 run](https://github.com/CrispStrobe/ack/actions/runs/49075248273) passed.
  The [hosted audit](doc/audit/2026-12-13/em64-hosted-integration.json) verifies
  the exact source trees, image identities and all eight successful public
  Node/three-browser exact64 steps separately from the wider Wasm workflow.
- **P0-5 signed division integrated:** [#349](https://github.com/CrispStrobe/ack/pull/349)
  merged at `59ad1349` after head `9b237080` passed the full push build,
  native long32/long64 checks and all nine public exact64 replay steps.
  `DVI 8` truncates toward zero and preserves checked overflow, masking,
  returning handlers and first-trap behavior. The [delivery record](HISTORY.md#2026-12-13--signed-division-and-6502-image-writer-qualification)
  retains source identities and the separate local/hosted scopes.
- **P0-5 signed remainder integrated:** [#352](https://github.com/CrispStrobe/ack/pull/352)
  merged at `0d778e24` after exact head `dc8c431b` passed the full push build,
  native long32/long64 and all ten public exact64 replay steps. The
  [integration audit](doc/audit/2026-12-13/em64-rmi-integration.json) retains
  345 checks and 336 image hashes per native host, source identities and the
  separate browser-step scope. Full native EM22/24/44 supports `RMI 8`;
  hosted execution is EM22/44. Later conversion increments are recorded
  below; exact serialization remains open.
- **HP-6 6502 writer integrated:** [#350](https://github.com/CrispStrobe/ack/pull/350)
  merged at `1e160f37` after corrected head `76f563f8` passed its full push
  build and [114 matching image cases on all five hosts](doc/audit/2026-12-13/a65lod-five-hosts.json).
  `a65lod` now checks numeric inputs and 16-bit window limits before creating
  output, and writes valid Intel HEX checksums at nonzero bases. All 57
  converter cases also pass against the [actual installed Linux SDK](doc/audit/2026-12-13/a65lod-installed-sdk-76f563f8.json).
- **HP-6 flat/i51 limits integrated:** [#351](https://github.com/CrispStrobe/ack/pull/351)
  merged at `1172fc86`, with exactly the qualified `a10a6085` tree.
  The [profile acceptance](doc/audit/2026-12-13/aslod-profile-acceptance.json)
  compares all 139 case results across the actual Linux SDK, local Linux
  fatal UBSan, Windows LLP64, both Macs and wasm32. The
  [downloaded SDK audit](doc/audit/2026-12-13/aslod-installed-hosted.json)
  also verifies all 45 i51 boundary cases and five platform contracts.
  The [completed hosted source matrix](doc/audit/2026-12-13/aslod-five-hosts-complete.json)
  now verifies all five artifact digests and 695 matching checks, including
  the final Linux fatal-UBSan job. The original four-host checkpoint is retained.
- **HP-6 reader acceptance complete:** the [five-host audit](doc/audit/2026-12-13/ego-five-hosts.json)
  verifies 84 EGO archive-reader cases each on Linux, wasm32, both Macs and
  Windows. The broader unchecked host conversion audit remains open.
- **HP-6 ELF32 limits integrated:** [#353](https://github.com/CrispStrobe/ack/pull/353)
  merged at `b03cb7a6` after exact head `4b2a418f` passed all 122 full
  push CI steps. The [five-host audit](doc/audit/2026-12-13/aelflod-five-hosts.json)
  verifies 144 matching cases per host (720 total), and the
  [actual packaged Linux SDK](doc/audit/2026-12-13/aelflod-installed-sdk.json)
  passes a fresh replay of all 144 cases. This closes the converter increment;
  the broader host conversion audit and frozen SDK candidate remain separate.
- **HP-6 AVR converter integrated:** [#355](https://github.com/CrispStrobe/ack/pull/355)
  merged at `457a003f` after exact head `0e54f40b` passed all
  124 [full push CI steps](https://github.com/CrispStrobe/ack/actions/runs/49119055402).
  The [five-host audit](doc/audit/2026-12-13/aihexlod-five-hosts.json) passes
  47 cases per host (235 total), with 46 identical common case dictionaries
  and one correct host-width difference. The [actual Linux SDK](doc/audit/2026-12-13/aihexlod-installed-sdk.json)
  passes a fresh 48-case replay, including buffered stdout failure.
  Unused symbol tables no longer overflow a fixed array; flash/seek limits
  are checked before output replacement and stream errors fail. The
  [integration receipt](doc/audit/2026-12-13/aihexlod-integration.json)
  binds the reviewed head, CI checkout and merge to the same complete tree.
  This correction is outside the historical `a10a6085` SDK checkpoint.
- **HP-6 PE32 converter integrated:** [#359](https://github.com/CrispStrobe/ack/pull/359)
  merged at `f17f98d7` after final head `720a039e` passed the full
  push build, all five host profiles and native Windows execution.
  The [five-host audit](doc/audit/2026-12-13/apelod-five-hosts.json) verifies
  73 cases per host (365 total), with one expected file-position diagnostic
  difference. The [actual Linux SDK](doc/audit/2026-12-13/apelod-installed-sdk.json)
  passes 74 converter cases, matching hosted installed and fatal-UBSan
  reports; six historical controls retain the original failures and valid
  output bytes. All [13 native Windows programs](doc/audit/2026-12-13/apelod-windows-target.json)
  match their recorded output and exit status. Preserve checked layout
  limits, declared section offsets, destination protection and seekable
  temporary files for standard streams. This is later than the frozen
  `31da8062` rehearsal and is absent from its archives.
- **P0-5 unsigned-to-signed conversion integrated:** [#361](https://github.com/CrispStrobe/ack/pull/361)
  merged at `19300159` after the reviewed head passed all 126 full
  push steps, both native long-width profiles and all 11 pinned public
  Node/three-browser exact64 gates. The [native audit](doc/audit/2026-12-13/em64-cui-native.json)
  verifies 891 checks per host, 804 identical candidate images and 792
  runtime contracts. The [actual Linux SDK](doc/audit/2026-12-13/em64-cui-installed-sdk.json)
  passes a fresh 804-check replay. The [public gate receipt](doc/audit/2026-12-13/em64-cui-wasm.json)
  records all 11 completed required steps. The [original public-artifact audit](doc/audit/2026-12-13/em64-cui-wasm-followup.md)
  is complete: the original ZIP, exact source/package identities and every
  per-engine result verify. Each engine passes 517 EM22/44 executions, 275
  explicit EM24 refusals and four controls. The broader workflow passed;
  safe retained reports preserve original hashes and core-removal receipts.
  Preserve independent whole-word width validation, equal-width overflow,
  masked low-bit results, returning handlers and function-result invalidation.
  The [CIU follow-up](doc/EM64-MIXED-CONVERSIONS-PLAN.md#ciu-checkpoint) is
  now integrated separately with raw zero extension, the frontend's
  CII-before-CIU widening, independent width checks and the optimizer guard.
  Default C long-long admission remains separate.
- **HP-7 receipt set complete:** the [four-native-host audit](doc/audit/2026-12-13/hp7-four-consumers.json)
  covers 1,698 comparisons and 441 image executions at checkout `01ed30f4`.
  The Apple Silicon consumer and original Linux reference passed fresh replay;
  Intel Mac and Windows retain their earlier verified receipts. Windows is
  EM44-only; Linux and both Macs include CP/M.
- **P0-5 signed-to-unsigned conversion integrated:**
  [#363](https://github.com/CrispStrobe/ack/pull/363) merged at `fb95991a`
  after reviewed head `4160067e` passed all 126 full push steps, both
  native long32/long64 profiles and all 12 pinned public exact64 gates.
  The [integration record](doc/audit/2026-12-13/em64-ciu-integration.json)
  verifies the exact qualified tree. The [native audit](doc/audit/2026-12-13/em64-ciu-corrected-native.json)
  covers 768 checks per host, 693 identical images and 681 explicit-mask
  contracts. The [actual Linux SDK](doc/audit/2026-12-13/em64-ciu-installed-corrected-sdk.json)
  passes a fresh 693-image replay and 12 C frontend controls. The
  [public gate receipt](doc/audit/2026-12-13/em64-ciu-corrected-public-gates.json)
  records all 12 successful required steps. The [completed public audit](doc/audit/2026-12-14/em64-ciu-corrected-public-followup.md)
  verifies the original package, all 693 native fixtures and 681 contracts
  per engine, including exact masks in every fatal core. The
  [operation guide](doc/EM64-SIGNED-TO-UNSIGNED-CONVERSIONS.md) retains the
  raw widening policy, optimizer repair, original failed core oracle and
  corrected per-fixture mask checks.
- **P0-5 integer-to-floating conversion integrated.**
  [#365](https://github.com/CrispStrobe/ack/pull/365) merged at `830b4c61`.
  The [implementation guide](doc/EM64-INTEGER-FLOAT-CONVERSIONS-PLAN.md)
  covers single rounding for signed and unsigned inputs through eight bytes,
  independent width checks and preservation of invalid CIF diagnostics.
  The [integration record](doc/audit/2026-12-14/em64-integer-float-integration.json)
  ties the reviewed source to all 126 full push steps, 1,122 checks on each
  native host width, 936 installed images, 12 C frontend controls and 13
  public exact64 steps. The [original public-artifact audit](doc/audit/2026-12-14/em64-integer-float-public-followup.md)
  verifies all four engines, 2,496 EM22/44 executions, 1,248 EM24 refusals
  and 1,704 fatal cores against the same source and native fixtures.
  The wider Wasm workflow also passed. The [floating-source plan](doc/EM64-FLOAT-CONVERSIONS-PLAN.md)
  retains the original observations and the separately qualified CFF and
  CFI/CFU contracts.
- **P0-5 floating-width conversion integrated.**
  [#368](https://github.com/CrispStrobe/ack/pull/368), merged at `da9a666d`,
  validates CFF widths independently, defines binary32/binary64 rounding and NaN behavior, and
  preserves invalid-width errors and signalling-NaN round trips through both
  compact optimizers. The [qualification](doc/audit/2026-12-14/em-cff-qualification.md)
  binds the reviewed tree to all 126 full push steps, 927 checks on each native
  host width, a fresh 816-case installed-SDK replay and 14 required public
  exact64 steps. Native EM24 execution and public EM24 refusal remain distinct.
  The [completed original public-artifact audit](doc/audit/2026-12-14/em-cff-public-followup.md)
  verifies all four engines, 2,176 EM22/44 executions, 1,088 EM24 refusals
  and 1,128 returned cores. The broader Wasm workflow also passed. Safe
  ledgers retain original hashes, exact mask/FRA/stack/warning contracts
  and the independently checked post-merge PR provenance.

- **P0-5 floating-to-integer conversions integrated.**
  [#371](https://github.com/CrispStrobe/ack/pull/371) merged at `2efed95d`
  after reviewed head `5438a910` passed all 126 full push steps, both native
  host-width gates and all 15 required public exact64 steps from
  [run 49227404325](https://github.com/CrispStrobe/ack/actions/runs/49227404325)
  (required-step result: `success`). The
  [qualification](doc/audit/2026-12-14/em-float-int-qualification.md) binds
  the reviewed and merged trees, 1,320 checks per native host, 1,191 matching
  candidate images and a fresh 1,191-case installed-SDK replay. The actual
  installed SDK also passes [126 fresh C controls](doc/audit/2026-12-14/em-float-int-installed-sdk-retained.json):
  96 ordinary executions, six deliberately wrong expectations and 24
  executions with conversion errors unmasked. `CFI` truncates before signed
  range checks; masked/unchecked CFI and CFU produce finite low-bit results
  or nonfinite zero. Invalid widths refuse before operand access, and a
  returning conversion handler resumes without a result. Public EM22/44
  execution and EM24 refusal retain separate contracts. The
  [completed original public-artifact audit](doc/audit/2026-12-14/em-float-int-public-followup.md)
  verifies all four engines, 3,108 executions, 1,656 EM24 refusals and
  1,392 returned cores. The broader workflow passed. Safe ledgers retain
  exact source/package identities, masks, stack/FRA states and warning
  contracts; 22 deliberately altered evidence controls are rejected.

### Known limitations (go in the release notes)

- The [Windows console tests](HISTORY.md#2026-12-12--windows-console-programs)
  cover 13 PE32 programs. Native 64-bit Windows output remains separate.
- Packages and installer are unsigned. The Windows install path must not
  contain spaces. `em_int` is not built on Windows.
- STC programs are verified in the emulator only, not on hardware.
- win32 libc `unlink`/`gettimeofday` are stubs.

### Executable tasks

Each task is one PR unless noted. Verify through GitHub CI (download the
`ack-linux-<sha>` artifact, use `ACKDIR=… AB_SANDBOX=no`); do not run full ACK
builds locally. Merge only when the push-event "C/C++ CI" run on the PR head
is green.

**R-1. Qualify and publish v0.1.0-rc.1 with PE32 and the later conversions** —
*891e676b source/runtime evidence integrated; complete package qualification blocked; version tag pending*

- The fixed current candidate is `891e676b8a97a133aae49a0d0fa030cb2c0bb7a4`,
  tree `06c3fa36e86f3a44ef155035c48090ca208c4cd8`, on
  `ci/release-rehearsal-rc1-891e676b`. [#373](https://github.com/CrispStrobe/ack/pull/373)
  merged at `463584f6` with the same tree after all 126 full push steps
  passed. Its [fresh release SDK replay](doc/audit/2026-12-14/linux-sdk-891e676b-replay.md)
  qualifies all six later increments locally; [#374](https://github.com/CrispStrobe/ack/pull/374)
  integrates the original CFI public audit and fresh Linux/Node evidence.
  All three attempts of [rehearsal 49237808513](https://github.com/CrispStrobe/ack/actions/runs/49237808513)
  ended with an unassigned arm64 cancellation. The [third staged artifact audit](doc/audit/2026-12-15/rc1-attempt3-partial-stage.json)
  verifies all 16 available payloads and the omission of the three arm64
  compiler files. Preserve the original records and partial-package
  observations. Resume arm64
  only after hosted capacity recovers, then require complete final staging
  and audit the actual packages, relocation and target receipts.
- The retry legitimately produced two artifacts with the same staged name.
  The frozen download verifier rejects duplicate upstream names. The new
  [retry-aware verifier](doc/SDK-ARTIFACT-PROVENANCE.md) retains complete
  original artifact/job/attempt listings and requires explicit artifact IDs
  tied to original successful upload steps and canonical latest executions.
  Its successful result still requires all seven downloads, the complete
  19-payload stage and the unchanged semantic package audit. The verifier
  is qualified by [#377's source-bound checks](doc/audit/2026-12-14/sdk-retry-artifact-integration/integration.json).
  Use it after the actual complete package set exists, or perform a new
  clean rehearsal at the same frozen source. Never silently filter or rename
  original records to obtain a passing result. See the
  [current handoff](doc/audit/2026-12-14/release-publication-891e676b.md).

- The later `asize` reporting correction #376 is on main and is absent
  from the frozen `891e676b` candidate. Keep that branch and its receipts
  fixed. An SDK intended to include this correction needs a new explicitly
  selected source and qualification of its actual package bytes.

- Preserve historical revision `a10a60854d286d69be0cd4cef9a474de8de422db`
  (tree `9834a041f4f6713aec88b85035db3b198db9319f`) and its fixed rehearsal
  branch. Its [full push build](https://github.com/CrispStrobe/ack/actions/runs/49096412791)
  passed all 120 Linux steps. The [completed rehearsal audit](doc/audit/2026-12-13/release-rehearsal-a10a6085-complete.json)
  and [native completion audit](doc/audit/2026-12-13/release-native-a10a6085-complete.json)
  remain evidence for that source and its original packages.
- The last complete rehearsal revision is `31da8062daf7d07aa9103a64e17cd454a1e29b34`,
  tree `a3f08e80ffbb4338e3264e9857b6d23274a2ac5b`, on immutable branch
  `ci/release-rehearsal-rc1-31da8062`. It contains #352, #353 and #355 and
  updated release notes. The
  [historical checkpoint and follow-up](doc/audit/2026-12-13/release-publication-a10a6085.md)
  records why the old source is no longer the next tag target. Both source
  branches and their receipts retain their original identities.
- The source's full push CI passed all 124 steps, and the
  [complete rehearsal audit](doc/audit/2026-12-13/release-rehearsal-31da8062-complete.json)
  verifies native packages, runtime/relocation receipts, target results, Wasm
  inventories, rendered notes and all 19 staged checksums. The
  [download provenance audit](doc/audit/2026-12-13/release-artifact-downloads-31da8062.json.gz)
  binds the seven original API records, ZIPs and extracted trees to the exact
  source/run. All optional packages are present. These are rehearsal bytes;
  subsequent version-tag builds require their own download verification.
- [#359](https://github.com/CrispStrobe/ack/pull/359) adds a later PE32
  converter correction. Its full push, five-host, installed Linux SDK and
  native Windows receipts qualify that increment, not a new complete SDK
  release. [#361](https://github.com/CrispStrobe/ack/pull/361) also adds exact
  unsigned-to-signed conversions after this rehearsal. Its native, public
  Wasm and actual Linux SDK gates qualify that increment. The later
  [CIU increment #363](doc/EM64-SIGNED-TO-UNSIGNED-CONVERSIONS.md) likewise
  has its own full push, native, public and installed-SDK qualification.
  The candidate also contains [#365](doc/EM64-INTEGER-FLOAT-CONVERSIONS-PLAN.md),
  [#368](doc/EM-FLOAT-CONVERSIONS.md) and
  [#371](doc/EM-FLOAT-INTEGER-CONVERSIONS.md).
  Current candidate `891e676b` contains all six increments
  (#359, #361, #363, #365, #368 and #371) and updated release notes. Complete
  and audit its package rehearsal. Keep all three candidate branches fixed.
  The next version tag must use the newly qualified source; the
  `31da8062` archives contain none of those six increments.
- After the new candidate is qualified, create the unused immutable version
  tag at its exact revision through authenticated Git. The repository and
  version tag were checked through the current `gh` session. Maintainer
  authorization was already given.
- The tag workflow rebuilds all packages under tag-based filenames. Require
  its source, Linux, Windows and target gates; download the published files,
  verify the complete `SHA256SUMS`, manifests, source/version and Linux runtime.
  Rehearsal hashes cannot qualify those newly built bytes. Attach all optional
  assets that pass; list any missing ones in the release body and handle R-2.

**R-2. Backfill missing release assets**
- Steps: for each asset named missing in R-1, run `release.yml` via
  `workflow_dispatch` with `tag=v0.1.0-rc.1` and `platforms=<missing>`.
- DoD: the asset and its line in `SHA256SUMS` are on the release; the
  checksum verifies; old entries are kept.

**R-3. Verify the macOS arm64 release archive** — *complete for corrected rehearsal*

The [completed corrected rehearsal](doc/audit/2026-12-13/release-rehearsal-31da8062-complete.json)
verifies both Mac archives at `31da8062`: all 927 installed entries per
package, version `0.1.0-rc.1`, and 16 original native executions per Mac with
staging hidden. See the [delivery record](HISTORY.md#2026-12-13--corrected-rc1-rehearsal-qualified).
The historical `a10a6085` receipts retain their own source and package scope.
R-1 retains verification of the newly built published archives.

**R-4. Native Windows console programs — complete for the 13 fixtures**
- The [PR and merged jobs](HISTORY.md#2026-12-12--windows-console-programs)
  both passed. Keep the native gate mandatory, including the minimal
  `return42` program. The full Windows EM interpreter remains separate.

**R-5. Pascal unit programs and standard files — complete for the tested profiles**
- [The linker checks](HISTORY.md#2026-12-12--em-diagnostics-and-linker-portability)
  and [the unit fixes](HISTORY.md#2026-12-12--pascal-unit-frames) are
  merged. [#331](https://github.com/CrispStrobe/ack/pull/331) merged
  at `bb3c3460`. The [nested unit check](HISTORY.md#2026-12-12--pascal-units-and-dos386)
  passed all 16 combinations including compact EMVM.

**R-6. Qualify the opt-in AArch64 preview**
- [#265](https://github.com/CrispStrobe/ack/pull/265) merged the Apple
  Silicon console preview. Build it explicitly in a separate object tree
  per the [W5 test guide](tests/wide-model/w5/README.md). The default SDK
  excludes this target.
- [#312](https://github.com/CrispStrobe/ack/pull/312) was superseded by the
  preview. The [source audit](doc/audit/2026-12-13/r6-supersession.json)
  retains the comparison.
- The [AArch64 workflow](.github/workflows/w5-aarch64.yml) can now be
  dispatched from the default branch. The `ci:aarch64` PR label requests
  Linux. Current-source hosted Apple Silicon, installed package relocation
  and promotion remain separate [native64 gates](doc/WIDE-MODEL-TASKS.md).

**Compiler diagnostics and host portability** — [scoped plan](doc/HOST-PORTABILITY-PLAN.md)

- Continue HP-6's unchecked host-pointer, file-position and target-constant
  conversion audit outside the completed object I/O and EGO reader paths.
  The [five-host EGO audit](doc/audit/2026-12-13/ego-five-hosts.json) closes the
  last pending reader profile; the [four-native-host HP-7 receipt set](doc/audit/2026-12-13/hp7-four-consumers.json)
  closes the Apple Silicon replay. Preserve their exact source and package
  identities when extending coverage. [Delivery history](HISTORY.md#2026-12-13--ego-reader-and-host-replay-acceptance-completed)
  retains the completed comparisons, sanitizer scope and earlier receipts.
- Preserve the direct-multiply and wrapping-EGO workload results independently,
  without a timing threshold. Retain the [historical patch attribution](doc/HOST-PORTABILITY-PLAN.md#source-and-license)
  and the existing black-box rules for other toolchains.

**O-1. Keep shrinking/speeding the i51 runtime** (ongoing)
- Targets with the most headroom are the float/printf tests and the language
  floors. Every PR must pass the gate and refresh `tests/i51/baseline.json`
  from its run's `ack-i51-baseline-<sha>` artifact:
  `python3 scripts/i51-baseline.py --sweep <dir>/i51-sweep.json --languages <dir>/i51-languages/qualification.json --update`.
- After a merge that moves the numbers, regenerate `doc/I51-PARITY.md` from
  main's sweep (`markdown()` in `scripts/i51-sweep.py`) and the SDCC figures in
  `CHANGELOG.md`, as a `[skip ci]` commit.
- DoD per PR: gate green, baseline refreshed, parity doc updated.
- The [13 December measured refresh](doc/audit/2026-12-13/em64-ciu-i51-refresh.json)
  updates nine smaller size measurements from verified run `49161746714`.
  Companion data head `1a9231a2` passed all 126 Linux steps of
  [full push 49165769980](https://github.com/CrispStrobe/ack/actions/runs/49165769980).
  The [original-artifact audit](doc/audit/2026-12-13/em64-ciu-i51-integration.json)
  confirms the 71-case/62-cell baseline and all 82 language cells including
  20 negative controls. The normal gate reports no change; regenerated
  parity matches the tracked document exactly.

### Working rules that bit us

- The i51 gate only runs if the PR branch contains it: rebase old PRs onto
  main before trusting a green result (#273 merged green and broke main).
- Stacked PRs close when their base branch is deleted on merge; retarget to
  `main` first.
- The CI queue is shared: push rarely, use `[skip ci]` for doc-only commits,
  cancel superseded runs.
- Clean-room: SDCC, Keil, sdas and ASEM-51 are black-box only; never read or
  redistribute their sources.

## Goal and boundaries

ACK is a multi-language compiler toolchain for retrocomputers, modern hosts
and embedded targets. Improve the shared ACK infrastructure so C, Pascal,
Modula-2, ACK BASIC, Fortran, Occam and Algol benefit together. Preserve the
historical manuals and attribution. The native `ack` driver is the supported
command-line interface; integration helpers qualify that driver rather than
replace it.

Keep these dimensions separate in every claim: compiler host, emitted
ISA/OS/board, EM model, interpreter profile, application route, and physical
hardware. A successful build is not a release claim. Mobile, native64, wide
addresses and new boards each need their own qualification.

## Baseline — 5 December 2026

**Delivered and usable**

- Native driver, frontends, backends and runtimes build on Linux, macOS and
  Windows; Linux packages and a Windows installer are produced from `main`.
- The hosted Wasm compiler covers seven language families, 148
  language/platform pairs and 23 targets at `-O0`/`-O1`, with native-byte
  comparison in Node and three browser engines.
- DOS86 and DOS386 execution matrices are qualified and merged; CP/M programs
  run in a bounded worker; the editor runs CP/M and linked EM22/EM44 images.
- Full EM runs EM22/24/44 natively and EM22/44 through the public Wasm runner.
  External EM22/EM44 ingress, mixed C/EM links, instruction budgets and
  source-line stops work.
- Full EM supports exact64 initializers, comparisons, unsigned arithmetic,
  logical shifts and installed divide/remainder traps.
- A released EM44 Pascal standalone package is verified offline; the Pascal
  C89 provider and its release are in progress.

**Open gates**

- Pascal C89 provider, versioned release handoff and source mapping.
- Signed exact64 arithmetic and shifts, conversions, wide models and native64.
- Post-merge requalification of the changed DOS loader and the full MINIX68K
  execution matrix.
- Bounded full-runner host operations and a versioned session/debug API.
- Installable six-host SDK/runner/application releases.
- Complete capability catalog, four-language runtime matrix and corpus
  baselines.
- External EM publication, Cowgol/CrispBASIC producers, rich lowering.
- Mobile/webviews, additional boards and shared application ABI.

## Execution rules

- Each step is one reviewable PR or a short chain of dependent PRs.
- Before coding, name the affected language/platform cells and the regression
  oracle. Save checkpoints to a remote branch. Integrate only after the
  relevant gates pass.
- Do not rewrite shared history or move released tags.
- When a task finishes: move its evidence to `HISTORY.md`, remove it from this
  file, and update the affected capability/evidence document.
- **Definition of done:** scoped implementation; a regression that fails
  before and passes after for behavior fixes; applicable build/runtime checks;
  documented behavior and limits; evidence bound to the reviewed revision;
  clean integration on `main`; remote head verified. Preserve useful failure
  receipts.

## P0 — current milestone

### P0-2. Qualify the EM22 CrispLib Pascal provider (ACK-PAS-02)

The [EM44 Pascal profile and provider](HISTORY.md#2026-12-15--em44-pascal-provider-package-replayed-offline)
are delivered. [#399](https://github.com/CrispStrobe/ack/pull/399) landed the
independently qualified EM22 route. Publication and downstream adoption
retain their own checks under P0-3.

### P0-3. Package and hand off Pascal target routes (ACK-PAS-03)

The [published EM44 package and replay commands](doc/WASM.md#released-em44-c89-provider)
identify the source revision, ZIP and runner by digest. Chromium produced the
same linked bytes and outputs as the release's native and worker receipts
after a clean-cache install and disconnected restart.

- [x] Qualify and merge the EM22 and CP/M Pascal provider builds in
      [#399](https://github.com/CrispStrobe/ack/pull/399).
- [x] Verify the published EM22 and CP/M provider receipts and their manifest
      digest in the [9f1cefae Wasm release](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-9f1cefae05848c424b7c24f94786d15487ec9ae2).
      Each profile has seven recorded executions, cold offline Chromium
      replay and a missing-runner refusal.
- [x] Verify EM44 in CrispWright with the installed ACK `2c25cc73` pin
      and the published rc.3 Wasm archive. Chromium reproduced the linked
      checksum, edit and SB3 reopen, and offline installation refused a
      missing EM interpreter.
- [x] Land the EM22 Code promotion in
      [CrispWright #2934](https://github.com/CrispStrobe/crispwright/pull/2934).
      The rc.3 package passed native/worker comparison, cold Chromium
      execution, SB3 reopen, and missing-interpreter refusal.
- [x] Land the CP/M Code promotion in
      [CrispWright #2935](https://github.com/CrispStrobe/crispwright/pull/2935).
      The rc.3 package passed native/worker comparison, cold Chromium
      execution, SB3 reopen, and missing-runner refusal.

**Gate:** per row, verify release asset digests and source/fixture/runner hashes,
native-vs-hosted comparison, output/status and a missing/incompatible-asset
refusal. Start with EM44; then EM22 and CP/M, one row at a time. DOS86 needs
its guest; the filename alone must not select a runner. For 8051, preserve the
measured STC profiles and memory limits.

### P0-4. Pascal source mapping and bounded debug pilot (ACK-PAS-04)

- [x] Map the caller, nested procedure and composed include to distinct
      file spans, bound to source, provider, options and linked image.
- [x] Verify break and continue, step into/over/out, frame identification,
      scalar local and direct-call parameter values, cancellation and restart.
- [x] Refuse stale source/maps and unsupported optimization levels.

The released rc.3 Wasm package and extracted Apple Silicon SDK passed
`tests/wasm/pascal-debug.mjs` and
`tests/wasm/pascal-debug-transport.mjs`. They compare native and packaged
line stops and budgets and check stale maps, value bounds and clean recovery.

### P0-5. Finish exact signed/unsigned 64-bit values (W64-1)

- [x] Integrate logical shifts (#181), unsigned conversions (#182), signed
      add/subtract/negate (#185), rotates (#186) and arithmetic right shift
      (#187). The existing exact64 suites also passed in the full local
      six-command replay for the corrected signed-multiply candidate #344.
- [x] Integrate signed multiplication (#344, `4d2e813f`) and signed left
      shift (#346, `f58cee90`) after full push, native long32/long64 and pinned
      browser qualification. Preserve checked overflow, masked recovery and
      negative-count decoding.
- [x] Integrate signed conversion (#347, `6f6384da`) after the combined
      full push and native-width gates. Preserve narrowing traps, subword
      sources and optimizer stack effects.
- [x] Integrate signed division (#349, `59ad1349`) after the full push,
      native long32/long64 and pinned Node/three-browser exact64 gates.
      Preserve truncation toward zero, overflow and zero-divisor policy,
      masked recovery, returning handlers and optimizer trap ordering.
- [x] Integrate signed remainder (#352, `0d778e24`) after the full push,
      native long32/long64 and pinned public Node/three-browser gates.
      Preserve dividend-sign results, zero-divisor policy and the defined
      narrow `INT32_MIN rem -1` result on an actual long32 host.
- [x] Integrate unsigned-to-signed CUI (#361, `19300159`) after full
      push, native long32/long64 and pinned public Node/browser gates. Preserve
      independent whole-word width validation, checked destination limits,
      low-bit masked results and resumable traps. See the
      [operation guide](doc/EM64-UNSIGNED-TO-SIGNED-CONVERSIONS.md).
- [x] Download and independently audit the original CUI Node/browser artifact
      from Wasm run `49148698820`. The [completed follow-up](doc/audit/2026-12-13/em64-cui-wasm-followup.md)
      binds original ZIP, source/package/image identities and every result;
      each engine passes 517 executions, 275 EM24 refusals and four controls.
      Published copies omit core payloads while retaining original hashes
      and explicit transformation receipts.
- [x] Integrate the [CIU implementation](doc/EM64-SIGNED-TO-UNSIGNED-CONVERSIONS.md)
      (#363, `fb95991a`) after the exact head's full push build, native
      long32/long64 and all 12 pinned public gates. It preserves raw zero
      extension and the frontend's existing CII-before-CIU signed widening, validates widths
      independently, and restricts the CIU-to-LDC fold to destinations of at
      most four bytes. Raw-EM/C controls, actual SDK replay and exact public
      core-mask validation pass; the original oracle failure remains retained.
- [x] Audit the [original corrected CIU artifact](doc/audit/2026-12-14/em64-ciu-corrected-public-followup.md)
      from run `49161755702`. Node and all three browsers each passed 448
      executions, 233 EM24 refusals and five controls. All 936 fatal cores
      were checked, including 72 with the conversion mask set.
- [x] Integrate [CIF/CUF](doc/EM64-INTEGER-FLOAT-CONVERSIONS-PLAN.md)
      (#365, `830b4c61`) for 2/4/8-byte whole-word sources and binary32/64
      results. Round once to nearest with ties to even. Restrict the CIF
      zero fold to valid destinations. The [public gate receipt](doc/audit/2026-12-14/em64-integer-float-public-gates.json)
      covers all 13 required Node and three-browser steps.
- [x] Audit the original [public CIF/CUF artifact](doc/audit/2026-12-14/em64-integer-float-public-followup.md)
      from run `49177363062`. Each engine passes 624 executions, 312 EM24
      refusals and five controls. All 1,704 fatal cores, including 96 with
      the conversion mask set, are verified. Safe ledgers retain original
      hashes and omit core bodies; the wider workflow passed.
- [x] Repair [CFF width checks and optimizer agreement](doc/EM64-FLOAT-CONVERSIONS-PLAN.md#cff-width-checks-and-optimizer-agreement)
      in #368. The [implementation](doc/EM-FLOAT-CONVERSIONS.md) preserves
      illegal-width traps, defines IEEE rounding and NaN behavior, and
      retains signalling-NaN round trips. The [qualification](doc/audit/2026-12-14/em-cff-qualification.md)
      verifies the exact head's full push, both native host widths, actual
      installed SDK and all 14 public Node/three-browser gates.
- [x] Audit the [original CFF public artifact](doc/audit/2026-12-14/em-cff-public-followup.md)
      from successful Wasm run `49211987159`. All four engines pass 2,176
      EM22/44 executions, 1,088 EM24 refusals and 20 controls. Every one of
      the 1,128 returned cores passes exact image/register checks; safe
      ledgers preserve hashes and omission inventories. The wider workflow
      passed; the original run's empty PR association is independently bound
      through the complete PR response and exact Git parent/tree checks.
- [x] Integrate the [CFI/CFU contract](doc/EM-FLOAT-INTEGER-CONVERSIONS.md)
      (#371, `2efed95d`) after the reviewed head's full push, both
      native host widths, fresh installed-SDK replay and all 15 public gates
      from run `49227404325` (`success`). The
      [qualification](doc/audit/2026-12-14/em-float-int-qualification.md)
      retains 1,320 checks per native host, 1,191 shared candidate images
      and 126 fresh installed C controls. Preserve truncation before signed
      range checks, finite low-bit recovery, nonfinite zero recovery, CFU's
      unchecked semantics and returning-handler consumption without a result.
- [x] Audit the [original CFI/CFU public artifact](doc/audit/2026-12-14/em-float-int-public-followup.md)
      from successful run `49227404325`. The original ZIP, source/package
      and fixture identities, every per-engine result and all 1,392 returned
      cores verify. Each engine passes 777 executions, 414 EM24 refusals
      and five controls. Keep the earlier required-step receipt unchanged;
      safe retained evidence omits core bodies and raw diagnostic bytes.
- [ ] Qualify formatted I/O, exact serialization and small-target capacity
      refusals for the supported operations.
- [ ] After R-1 package qualification, qualify one bounded exact64 binary-file
      transport path. The current transport fixtures cover initialization,
      loads/stores and call results; the public harness has no per-fixture
      input-file/expected-output-file contract. Extend
      `tests/wide-integers/em64-values.py`, `scripts/test-wasm-em64.py` and
      `tests/wasm/em64-values.mjs` using the existing byte-file API. Use
      explicit eight-byte little-endian records, signedness metadata and
      decimal-string/raw-byte oracles across zero, one, minus one,
      signed/unsigned limits,
      32-bit and 53-bit boundaries, and a mixed-byte pattern. The guest must
      read, perform an already-qualified operation or comparison, and write
      predicted bytes; unchanged host-file passthrough is insufficient.
      Require exact file sets/lengths/bytes and native EM22/24/44 through
      plain assembly and both compact optimizers, then Node/three-browser
      EM22/44 replay with
      explicit unexecuted public EM24 refusal. Controls must detect truncated
      records, changed/reversed bytes, extra files, rounded `2^53+1`
      expectations and stale files on runner reuse. Preserve existing empty
      file defaults and fatal-core contracts. This is a qualification gap,
      not an established runtime defect; give any increment its own source
      identity and retain the frozen rc1 branch unchanged. Typed JSON,
      other language mappings and small-target capacity remain separate.
- [ ] Keep EM22/24/44, optimizer, interpreter and runtime in agreement.
- [ ] Use independent Python integer/raw-byte oracles and negative controls.

The unsigned-to-unsigned `CUU` cases have a [byte-level regression](doc/EM64-UNSIGNED-CONVERSIONS.md).
The [signed `CII` implementation](doc/EM64-SIGNED-CONVERSIONS.md) is merged
with the checked, masked and optimizer behavior qualified on the combined
source. [Unsigned-to-signed `CUI`](doc/EM64-UNSIGNED-TO-SIGNED-CONVERSIONS.md)
is qualified with signed boundaries, equal-width overflow and conversion
traps. [Signed-to-unsigned `CIU`](doc/EM64-SIGNED-TO-UNSIGNED-CONVERSIONS.md)
is qualified with raw zero extension, low-bit narrowing, width refusals and
the compact-optimizer guard. [CIF/CUF](doc/EM64-INTEGER-FLOAT-CONVERSIONS-PLAN.md)
now accepts eight-byte inputs and avoids double rounding. [CFF](doc/EM-FLOAT-CONVERSIONS.md)
qualifies floating-width changes; [CFI/CFU](doc/EM-FLOAT-INTEGER-CONVERSIONS.md)
qualifies truncation to whole-word integers through eight bytes. The
remaining gates cover formatted I/O, exact serialization and small-target
capacity refusals. Default C long-long admission and target ABIs are separate.

**Gate:** signed minimum, unsigned maximum, conversions, values beyond
JavaScript Number precision, optimizer/runtime agreement. Wide pointers and
native64 output stay in W64-2/W64-3. For signed shifts, extend the
[rotate byte and optimizer checks](doc/audit/2026-12-05/em64-rotates/README.md)
with sign propagation and checked left-shift overflow. See the
[W64-1 acceptance matrix](doc/SHARED-TOOLCHAIN-ROADMAP.md#w64-1).

The merged `MLI 8` and `SLI 8` implementations support checked, masked and
unchecked behavior on EM22/24/44. The [integration record](HISTORY.md#2026-12-13--signed-multiplication-and-left-shift-integrated)
links their full push, native-width and pinned browser gates. The
[signed division increment](doc/EM64-SIGNED-DIVISION.md) is integrated in
`59ad1349`, and [signed remainder](doc/EM64-SIGNED-REMAINDER.md) in `0d778e24`.
The [CUI increment](doc/EM64-UNSIGNED-TO-SIGNED-CONVERSIONS.md) is integrated
in `19300159`, and [CIU](doc/EM64-SIGNED-TO-UNSIGNED-CONVERSIONS.md) in
`fb95991a`. The [mixed-conversion checkpoint](doc/EM64-MIXED-CONVERSIONS-PLAN.md#ciu-checkpoint)
preserves the independent width checks, stack effects and distinction between
raw CIU zero extension and the frontend's CII-before-CIU widening. Both
compact optimizers retain executable wide CIU instead of unsupported LDC;
the direct eight-byte LDC remains a separate refusal control. The
[floating-source record](doc/EM64-FLOAT-CONVERSIONS-PLAN.md) retains the
qualified CFF and CFI/CFU policies and their predecessor observations.
Use the [signed add/subtract/negate gate](tests/wide-integers/README.md#full-em-signed-addition-subtraction-and-negation)
as the byte and trap oracle pattern. Preserve CIU's coverage of negative source bit
patterns, unsigned maxima, raw zero extension, invalid widths and the first
observable trap after optimization. Preserve the existing signed-arithmetic
controls separately: signed minimum divided by minus one, zero divisors and
`INT32_MIN % -1` on an actual long32 host. The remainder helper returns zero
before evaluating host remainder with divisor minus one.

### P0-6. Requalify changed runtime and complete DOS/MINIX execution

- [x] Integrate the [source-bound FreeDOS/CWSDPMI child-status test](doc/WASM-DOS386-LOADER-QUALIFICATION.md)
      (SC07) in [CrispWright #2800](https://github.com/CrispStrobe/crispwright/pull/2800). The local replay captured exact Fortran and
      exit-one results under the x87 guard and exact Algol output and status
      under the original debugger profile. Keep the separate guarded Algol
      failure as evidence for the x87 profile gate.
- [x] Replay the 28-cell MINIX68K matrix with the base-68000 software
      floating-point profile on native ACK, Node and Chromium. At
      `792d96093`, all 84 executions passed, including Fortran and Algol 68 at
      both optimization levels. The hosted compilers produced the same
      image bytes as the native compiler. The
      [receipt](doc/audit/2026-12-20/minix68k-rc3.json) identifies the scoped
      local build, engines and runner.
- [ ] Verify the corresponding receipts on the packaged Linux build and
      for the remaining hosted browser engines where applicable.

The [MINIX68K console preflight](doc/WASM-REMAINING-EXECUTION-PLAN.md#minix68k-console-preflight--15-december-2026)
compares all 28 native, Node and Chromium images at the same rehearsal revision
and passes 20 guest cells per host with the candidate runner. Fortran and
Algol 68 retain their failing cells and diagnostics.

**Gate:** strict guest status/output checks, source-bound receipts, preserved
failures, and no inheritance between compiler/runtime revisions.

### P0-7. Bounded full-runner host operations and session API (SC02/SC06)

- [ ] Define shared full-runtime version negotiation and native/Wasm host
      adapters: bounded file/clock/terminal operations, blocked-I/O deadlines,
      worker/process termination, and the delivered instruction budget.
- [ ] Qualify pause/step/frame/value inspection on unoptimized EM44, including
      source-map mismatch, cancel while paused and fresh-run recovery.
- [ ] Add the remaining language bindings only after the core contract is stable.

**Gate:** versioned profile/image/runtime/session contract; native and Wasm
adapters pass the same observable fixture. Native Windows services require a
port, not a POSIX build claim. Keep compact EMVM separately bounded.

## P1 — qualification and packaging

### P1-1. Package and release SDK, runner and applications (B3)

**Windows installer follow-up completed (Codex, 2026-12-19).**
[#463](https://github.com/CrispStrobe/ack/pull/463) merged at `86a7dc3b4`.
The [native Windows check](https://github.com/CrispStrobe/ack/actions/runs/50531381493/job/155918450549)
compiled and ran a Win32 fixture with a backslash `ACKDIR` and verified that
silent uninstall removed both the installed files and the uninstall entry.

**rc.2 host and Wasm backfills completed (Codex, 2026-12-19).** The
[v0.1.0-rc.2 prerelease](https://github.com/CrispStrobe/ack/releases/tag/v0.1.0-rc.2)
now includes the Windows x64 installer, both macOS SDKs, the general and
external-EM Wasm bundles, and the Linux target matrix. The
[backfill receipt](doc/audit/2026-12-19/rc2-host-backfill.json) binds the
assets to the tagged jobs and records verification of all 25 downloads.
Both macOS SDKs passed EM22 and EM44 replays, with Rosetta used for the
local Intel replay. Both Wasm bundles matched Node in Chromium, and the
general bundle passed a cold offline restart. Windows passed the hosted
native target matrix and local installer payload inspection. The
[native Windows installer replay](https://github.com/CrispStrobe/ack/actions/runs/50530294368)
silently installed the published archive, compiled and ran a Win32 program
with exit status 42, and removed the installed files. Set `ACKDIR` with
forward slashes, for example `C:/ack`, with rc.2. The first replay failed
to compile with a backslash path, and the rc.2 uninstaller leaves its
Windows uninstall registry entry. All 25 published assets were verified
again after updating the release notes and receipt.

**Linux rc.2 qualification completed (Codex, 2026-12-19).** The
[v0.1.0-rc.2 prerelease](https://github.com/CrispStrobe/ack/releases/tag/v0.1.0-rc.2)
publishes the Linux x86-64 SDK and standalone EM runner from
`bd024dd3333bc28871c4624a495b99631149adb3`. In a clean Linux guest, the
extracted SDK built an e6800 sample that printed `42`. The SDK and
standalone runners replayed the same EM44 image with exact stdout, empty
stderr, and exit status 42. The [publication receipt](doc/audit/2026-12-19/rc2-linux-publication.json)
records both sets of archive and image digests, the incremental Linux build
from the verified `435e94916` SDK, and verification of all nine downloaded
release assets. The release's later host and Wasm assets are covered by
the backfill receipt above.

- [ ] Test extracted packages outside the build tree; document `ACKDIR`,
      platform availability, host dependencies and Windows CP/M restrictions.
- [ ] Add license/source notices, reproducibility measurements and a release
      checklist covering every advertised host/target/language cell.
- [ ] Apply SC04 to provider identity, generated files, bootstrap and complete
      package inventories; SC05 to the actual default build and shipped/runtime
      closure; SC08 to generated capability/status tables.
- [ ] Independently qualify build, install, execution, relocation and release
      verification for Linux x86_64/AArch64, macOS x86_64/ARM64 and Windows
      x64/ARM64. Staged releases list only passing cells.
- [ ] Add Apple Silicon full-runtime tests, macOS relocation, Windows
      install/uninstall/launch, signed verification, offline closure and
      independent rebuild comparisons.
- [ ] Scope qualified permissive production replacements only as named audits;
      keep GPL/copyleft toolchains and reference engines explicit optional routes.

**Gate:** [desktop release matrix](doc/RELEASING.md#planned-desktop-release-qualification);
no package relies on an undocumented staging path. A top-level license or
successful package build closes none of the installation/runtime gates.

### P1-2. Complete the capability catalog (C1/C2)

- [ ] Extend `wasm/targets.json` with dialect, compiler host, backend/ISA/OS/
      board, ABI, integer/word/pointer/floating widths, semantics, dependencies
      and resource budgets.
- [ ] Adapt Cowgol and CrispBASIC catalogs to the common fields while keeping
      local route IDs and logical-board profiles distinct.
- [ ] Link independent acceptance/object/link/emulator/OS/browser/physical
      evidence and explicit exclusions; generate docs with SC08.
- [ ] Add explicit platform/language selection and deterministic artifact paths;
      version schemas and retain compatibility tests for receipt consumers.
- [ ] Separate compiler build, compilation, linking and execution commands.

**Gate:** schema/version validation rejects incompatible widths, stale evidence
and mismatched execution modalities; existing consumers remain compatible.

### P1-3. Expand runtime qualification (C3)

- [ ] Run scalar/integer, strings, I/O, calling conventions and library
      fixtures across C, Pascal, Modula-2 and ACK BASIC on existing qualified
      machines.
- [ ] Add a DOS x87 execution route and diagnose BASIC floating tests; retain
      CP/M unsupported controls and overflow-limit documentation.
- [ ] Promote a consumer compiler pin only with fresh matching compiler/runtime
      evidence and the consumer's own regression gates.

**Gate:** acceptance, link, execution and output outcomes stay independently
visible; old failures remain available.

### P1-4. Finish external EM and consumer producers (F1–F3)

- [ ] Publish and execute the textual `.e` → compact module → linked image and
      EM → native-backend pipelines, driver selections and runtime ABI. Start
      with full EM44 and Linux i386; specify EM22/24 compatibility.
- [ ] Coordinate Cowgol's direct typed-backend EM emitter and archlink/runtime
      integration; preserve its no-recursion/static-workspace contract.
- [ ] Extend CrispBASIC's compact C89/ACK bridge to EM44 with checked32
      helpers and early rejection of unsupported features.
- [ ] Support rich CrispBASIC lowering only after exact64 and floating/string/
      array/error contracts are qualified.
- [ ] Complete the packaged-stage inventory, editor external source/model/
      runtime controls and the whole pipeline in Node, Chromium, Firefox and
      WebKit with offline assets.
- [ ] Package one maintained full-interpreter semantic core for native and Wasm
      hosts with versioned profile/image/runtime/session contracts; add Apple
      Silicon and Windows ports, then qualify the six desktop cells.
- [ ] Qualify native output and mixed-language calls in both directions for each
      selected profile (EM06), including startup, ownership and error paths.

**Gate:** independent semantics agree on full EM44 and one existing native ACK
target; invalid-input, lifecycle, resource and offline controls pass.
Interpreted EM execution does not imply a Wasm application backend.

### P1-5. Adopt exact64 in consumers (W64-4)

- [ ] Coordinate Cowgol and CrispBASIC exact value/runtime adoption and
      cross-model regressions.
- [ ] Preserve compact signed32 as a separate profile.

**Gate:** consumer semantics agree on the qualified W64-1 operations; promote
each consumer with its own evidence.

### P1-6. Qualify mobile and embedded webviews (E3 residual)

- [ ] Extend measured browser/application qualification to named mobile devices
      and embedded webviews.
- [ ] Record engine, OS, device, package identity and failure controls. Desktop
      Playwright WebKit does not establish Safari, iOS or webview support.

**Gate:** the advertised editor/compiler/runtime path is executed on each named
platform, not inferred from desktop Chromium.

### P1-7. Make corpus and dialect baselines reproducible (D1/D2)

- [ ] Preserve source/license inventories, content deduplication, toolchain
      pins, exact flags and distinct failure categories.
- [ ] Reduce each priority C failure to a redistributable ACK regression; add
      linking/execution samples instead of extrapolating from object success.
- [ ] Document the implemented Pascal, Modula-2 and ACK BASIC dialects; then
      pilot one small licensed corpus per language.
- [ ] Separate dialect mismatch, missing library, compiler defect, resource
      limit, runtime failure and wrong observable result.

**Gate:** reported denominators regenerate; no copyrighted/private source is
copied without rights; each language has at least one executed reference suite.

### P1-8. Define the shared application ABI (H1/H2)

- [ ] Specify fixed-width types, pointer/string ownership, error codes, calling
      convention, capability discovery and unsupported-operation behavior;
      prototype console and monotonic timing.
- [ ] Compare CrispBASIC pin/GPIO/delay/millis interfaces with Cowgol's `bw_*`
      host ABI; document logical pin, latch/read, output-byte and clock
      differences instead of assuming compatibility.
- [ ] Define versioned ACK adapters and C, Pascal, Modula-2 and BASIC bindings.
- [ ] Add fresh-session, byte-I/O/EOF, file/clock, quota/deadline, cancellation,
      concurrent-run and recovery controls; keep deterministic clocks separate
      from real device timing.
- [ ] Add GPIO/timing and higher-level graphics only after the base contract;
      use independent pin/clock traces and separate host simulation from
      firmware/emulated-CPU outcomes.

**Gate:** the same observable program works through four bindings on one hosted
and one retro or newly qualified route; unsupported calls fail predictably.

### P1-9. Close remaining C integer and floating I/O gaps (A4 residual)

- [ ] Continue integer-library compatibility edge cases beyond the scoped
      scanner and formatter repairs.
- [ ] Qualify and integrate the runtime exponent fix ([#404](https://github.com/CrispStrobe/ack/pull/404))
      and streaming decimal scanner ([#405](https://github.com/CrispStrobe/ack/pull/405)).
- [ ] Qualify and integrate the growing C numeric-token buffer
      ([#406](https://github.com/CrispStrobe/ack/pull/406)) and exact shared
      decimal `printf` formatter ([#407](https://github.com/CrispStrobe/ack/pull/407)).

The local replay used the Darwin arm64 SDK at `31da8062` with the changed
components from each PR. It ran i386 ELF images through Alpine Linux's IA32
support and m68k ELF images through Debian's `qemu-m68k` in the same isolated
Linux guest. The [receipt](doc/audit/2026-12-15/c-runtime-linux-local.json)
records the source revisions, component and image hashes, baseline failures,
and exit status for every case.

**Gate:** the minimized failures, exact-reference cases and malformed-input
tests pass at both optimization settings. The hosted full builds and guest
runs passed for [#404](https://github.com/CrispStrobe/ack/actions/runs/49596971181)
and [#405](https://github.com/CrispStrobe/ack/actions/runs/49598949683).
The gates for [#406](https://github.com/CrispStrobe/ack/actions/runs/49603000224)
and [#407](https://github.com/CrispStrobe/ack/actions/runs/49606220111) also passed.

### P1-10. Turbo51 dialect on the 8051 targets (T51), handoff 11 December 2026

**State.** [Turbo51 merged](HISTORY.md#2026-12-12--turbo51-and-wide-em-integration) on 12 December.
`-Rpc-T` on stc12, stc15, stc89, stc15w and mcs51 compiles Turbo51 sources:
units, `{$I}`, `asm`, SFR/`absolute`, interrupts, Assign drivers, and
Turbo-sized sets.
User documentation is `doc/PASCAL-DIALECT.md`, section "Turbo51 dialect on
the 8051 targets". The regression programs are in `tests/turbo51/`, run by
`scripts/test-turbo51.py`.

**Gate** (no regressions allowed: the expected numbers below must hold):
- Tools are local to the Mac, in `~/code/local/ack-t51/`; see its README.
- Rebuild first:
  `ninja -f .obj/build.ninja $(cat ~/code/local/ack-t51/{i51,be,i51-all}-targets.txt)`.
  `i51-all-targets.txt` lists every staged file for the five 8051 platforms.
  After a merge from `main`, rebuilding only `be` and `libpascal` leaves
  `libem`/`libc` stale. Every C program then fails to link (for example
  "undefined `.R6___writec`").
  After adding a libpc source file, first run
  `PYTHONPATH=$PWD/.obj/python-deps gmake .obj/build.ninja`.
- Then run `~/code/local/ack-t51/gate.sh`. Expected results:
  - CONFORM 221/221, DEVIANCE 266/266, EXTEND 9/9
  - 49/49 Pascal extensions
  - 73 frontend checks on linux386 and on linux68k
  - Turbo51 12/12 on all five parts
  - i51 suites: stc12 93/93, mcs51 96/96
- The sweep reports one known "regression", core/structcopy. It comes
  from the local SDCC version, not from ACK. It also lists the Pascal
  image sizes below `tests/i51/baseline.json` (for example
  stc12-pascal-console -116); smaller images are expected, not failures.
- Example sizes: `t51build.sh` as in the README. Units come before the main
  program: `2 I2C SAA7129 Example2`, `5 I2C PCF8583 Example5`.
- CI on public `CrispStrobe/ack` is fine. Keep CI use minimal on private
  repos.

**Code bytes on stc12, ACK vs Turbo51:**

| Example | ACK | Turbo51 |
|---|---|---|
| 1 | 1157 | 126 |
| 2 | 1868 | 589 |
| 4 | 1714 | 490 |
| 5 | 5335 | 1834 |
| 6 | 828 | 384 |

Examples 3 and 7 do not build; see T51-4. An empty program takes 269 bytes.

- [ ] **T51-2. Drop the EM trap path under `-T`** (about 60 bytes per program).
  - The [measured Example 4 map](doc/TURBO51-TRAP-LINKAGE.md) reaches
    `.trap` through the general unsigned remainder used by `Random(n)`.
    Separate indirect SFR address checks reach `.trapu`.
  - Specialize call sites only where their preconditions are established.
    Preserve explicit checks and trap handling for separately compiled objects.
    Compare code size and cycles against the existing runtime.
  - **DoD:** an Example 4 link map without `.trap`; the public and private
    gates plus mixed-object and SFR guard controls pass; record the size
    and cycle measurements.
- [ ] **T51-3. Shrink the text-file runtime for driver-only programs.**
  - Codex claim, 2026-12-21. [#491](https://github.com/CrispStrobe/ack/pull/491)
    landed smaller trap and flush entry points.
    [#492](https://github.com/CrispStrobe/ack/pull/492) merged at `f957c8a18` and rejects absolute file
    records that overlap the 8051 SFR window. The previous compiler
    accepted two invalid declarations and the resulting runtime behavior
    differed across targets. The candidate passed 68 emulator runs,
    ten compile refusals and 54 EM44 Pascal extension tests. Direct writer
    selection and its size gate remain open.
    [#493](https://github.com/CrispStrobe/ack/pull/493) merged at `e7b114593` and returns from the
    lean Pascal main through the existing i51 startup. STC12 HelloWorld
    uses 1,120 bytes and 7,552 cycles. Exact UART controls across the
    five targets passed for normal completion, explicit Halt and unit
    finalization after a main-level Exit. All 68 applicable Turbo51
    emulator runs and 54 EM44 Pascal extension tests passed locally.
    The guarded writer prototype with the same compiler uses 659 bytes.
    A static-address prototype uses 574 bytes and still needs compiler
    proof of its operands before selection.
    [#494](https://github.com/CrispStrobe/ack/pull/494) merged at `7c2fb8912` and splits the DPTR
    indirect call from the stack-pop path. The guarded prototype dropped
    from 659 to 625 bytes. Specializing the loop for a nonempty literal
    of at most 255 bytes reached 598 bytes and 2,432 cycles on STC12.
    The out-of-window file still traps. Two- and 255-byte literals passed
    on all five targets, using the code-window read on STC89 and STC15W.
    The prototype still needs compiler route selection and file-state
    equivalence checks before it can satisfy the gate.
  - Codex follow-up. A Pascal-only driver program can use the plain
    flush because the compiler only emits a driver-aware flush when
    it creates an assembler callback thunk. Replay of a callback that
    reassigns its file exposed this on rc.3 and the current compiler.
    The local `review/t51-pascal-driver-flush` experiment restores
    `aBCDEF` in the separately compiled Pascal callback fixture.
    It passed 68 Turbo51 runs and all 82 language-matrix cells.
    It adds 72–78 bytes to the four ordinary Pascal console images,
    exceeding the size gate's eight-byte allowance. The experiment
    stays local. [#495](https://github.com/CrispStrobe/ack/pull/495) merged at
    `78a34a6f1` and fixes the default i51 flush with a compact assembly entry and a
    separately compiled Pascal callback fixture. All 82 language-matrix
    cells passed, with ordinary Pascal console binaries 42–50 bytes
    below the checked-in baselines. All 88 applicable Turbo51 checks
    and 18 exact Pascal UART output cases passed. A separate control
    passed both flush ABIs and wide, zero and negative buffer counts on
    all five targets. Full push CI passed.
    The short writer prototype now refreshes the callback and writes
    the character visible through `Port^`. It matches the runtime's
    UART bytes in HelloWorld, callback reassignment and buffer-read
    controls. It measures 618 bytes and 3,200 cycles on STC12.
    The compiler route and the under-600 gate remain open.
    [#496](https://github.com/CrispStrobe/ack/pull/496) merged at
    `fb28dc0fa` and uses the independent
    DPTR call in the compact driver-only flush. STC12 HelloWorld drops
    from 1,120 to 1,052 bytes and from 7,552 to 6,464 cycles. All five
    targets emit identical UART bytes before and after the change.
    The code-window parts save 81 bytes each and the other three save
    68. All 83 applicable Turbo51 checks and 82 language-matrix cells
    passed. The driver regression checks the byte visible through
    the file buffer, and a separate control exercises both entry ABIs
    and the full-width count on all five targets. Full push CI passed.
    [#497](https://github.com/CrispStrobe/ack/pull/497) compacts the i51
    buffer-advance path. STC12 HelloWorld drops from 1,052 to 978 bytes
    and from 6,464 to 5,120 cycles. The UART output remains byte-identical
    on all five targets. Checks covered the cursor, full-width count,
    line state, exit flushing and both entry ABIs. All 88 applicable
    Turbo51 checks, 82 language-matrix cells and 28 exact Pascal UART
    cases passed locally. Full push CI is pending.
  - HelloWorld: 1157 vs 126 bytes. The rest is `_outcpt`, the driver flush,
    `_wstrin`/`_wsi` and the start-up (133 bytes).
  - Candidate: under `-T`, when `t51_real_files == 0`, emit direct driver
    calls for `Write` of strings and chars on an Assign file, bypassing the
    file buffer.
  - **DoD:** Turbo51 Example 1 (HelloWorld) under 600 bytes with the
    same UART output, and `tests/turbo51/driver.p` and the existing
    gate continue to pass.
- [ ] **T51-4. Examples 3 and 7: Turbo51's memory model.**
  Their `asm` relies on four things ACK does not do:
  - Booleans as bits (`MOV C, Carry`);
  - global arrays in idata (`MOV R0,#EncryptedCode`);
  - static parameters written by the caller
    (`MOV Send_I2C_Byte.Data2Send, DPH`);
  - `MemIDATA`/`MemXDATA` and `absolute $24`.

  This is a storage-mode redesign across em_pc, `mach/i51/be` and the linker.
  **Needs the user's go-ahead before starting.**
  **DoD:** both examples build unchanged and run in emu8051, each with a
  `tests/turbo51/` regression; existing i51 programs byte-identical without
  `-T`.
- [ ] **T51-5 (optional). Records packed to bytes under `-T`.**
  A record of three Bytes has SizeOf 4 (word rounding); Turbo51 gives 3.
  **DoD:** SizeOf matches Turbo51 for byte records; variant overlays and
  `tests/turbo51/sets.p` (`record 4 ...` becomes 3) updated; the gate
  unchanged.

How the set sizing works:
- `type.c` `set_type` sizes the sets.
- `chk_expr.c` `SetFit`, `SetConstSize` and `SetConstShrink` convert
  between sizes and shrink constructors.
- `code.c` Cast `'Z'` does the size conversion, and `T51ConstSet` emits
  constant bits.

stc89 and stc15w give the EM stack only 48 bytes. Any change that
materialises a 32-byte set on those parts breaks `sets.p` there. This is
intended: the test catches that regression.

## P2 — conditional expansion

Do not start these before the named feasibility gate. No new target is
advertised by being listed here.

### P2-1. One end-to-end new machine (G1/G2)

- [ ] Inventory maintained, historical and incomplete 6502-family/68000
      backends; reproduce Uno/Pico reference build and execution evidence,
      distinguishing artifact builds, CPU models, host simulation and boards.
- [ ] Write feasibility notes for ATmega328P/Uno, RP2040/Pico, 6502/65C02,
      bare-metal 68000 and RV32: ISA/ABI, widths, memory, runtime,
      linker/startup/loader, device ownership, dependencies and costs.
- [ ] Compare i51 static-frame/linker proofs and Cowgol workspace/liveness
      analysis for stack bounds and main/ISR overlap (SC03).
- [ ] Select one pilot (6502/65C02 from `mach/6500` is proposed in P2-5).
      Deliver codegen/platform/linker/startup/console and
      integer runtime first; build and inspect actual bytes, not only EM.
- [ ] Validate a console fixture on an emulator/model, then add C, Pascal,
      Modula-2 and BASIC runtimes incrementally. Uno and Pico have separate
      memory/loader/UART gates.

**Gate:** reproducible image with checksums; emulator/model execution; at
least one actual board run before a physical-hardware claim; sizes, ABI, stack
and runtime restrictions documented.

### P2-2. Additional board families (G3)

- [ ] If Uno is feasible, survey Nano/Mega as separate AVR memory/ABI/loader
      and UART/pin variants.
- [ ] Compare micro:bit v2, ESP8266, PyBadge and other SDK firmware routes as
      concrete board/chip contracts, not family labels.
- [ ] Keep STM32F030/F103, ESP32 variants and STC15/STC89 separate.
- [ ] Consult Eater 65C02 and Cowgol native backends plus CrispBASIC compact
      routes for architecture/ABI feasibility.

**Gate:** each announced target has full build/link/runtime status; logical
GPIO or simulation is never reported as native execution.

### P2-3. Wide models and native64 targets (W64-2/W64-3)

**Desktop priority:** implement and qualify this work in parallel with
unrelated target waves once the *selected* model/ABI prerequisites pass. The
old Wave D-after-A/B/C ordering is historical, not a technical block. Keep
hosted compiler SDK, full EM runner, generated native64 console and graphical
application receipts separate. Apple Silicon codegen/ABI work and the x86-64
backend can progress in parallel; first desktop console releases may use
pinned external OS assemblers/linkers. Owned ELF64/PE32+/Mach-O64 writers,
foreign-library GUI interoperability and signed distribution are later,
independently accepted increments.

- [ ] Specify 64-bit word/pointer/address models, offsets, relocations and
      versioned images/objects while preserving EM22/24/44 layouts and reader
      compatibility. Specify bounded browser memory behavior.
      The [W2 task list](doc/WIDE-MODEL-TASKS.md) and
      [interpreter audit](doc/WIDE-EM-INTERPRETER-AUDIT.md) distinguish the
      bounded 4/8 runner from the next shared interpreter gate.
- [ ] Stage bounded Linux AArch64 and x86-64 backend/ABI work once the
      relevant EM44W and EM06 proofs pass. Qualify their Linux outputs
      independently; full Linux AArch64 release does not have to precede an
      Apple Silicon native console probe.
- [ ] Qualify macOS ARM64 (W8a) and Intel x86-64 (W8b), plus Windows x64
      (W7), with distinct calling conventions, runtime/headers, object/link
      strategy, actual native CPU execution and package receipts. Windows
      ARM64 and universal Mac packaging are later independent cells.
      [W5–W9 detailed tasks](doc/WIDE-MODEL-TASKS.md#native64-desktop-implementation-slices-open-unless-cited-as-qualified)
      include stage-specific and negative DoDs.
- [ ] Require each target's own object/loader/system/runtime/debug and release
      ABI; compiler-host or interpreted EM execution is not native-output
      evidence.

**Gate:** versioned layouts/images and separately qualified native64 outputs.
Do not block useful EM44 releases on this work.

### P2-4. Selective platforms after demonstrated demand

- [ ] Linux RV64 only after native64 Linux ABI work, with exact ISA/extensions,
      data model, application use case, execution oracle and permitted
      dependencies. Keep RV32 firmware separate.
- [ ] FreeBSD as its own OS/system ABI with startup, runtime, package and actual
      FreeBSD execution gates.
- [ ] RP2350/Pico 2 only with a concrete board/use case and a choice of
      Cortex-M33 or Hazard3, boot/flash/SRAM format, peripheral/interrupt
      ownership, memory budgets and toolchain inventory.

**Gate:** a named owner and useful consumer program justify each port; resource,
ABI, runtime and dependency gates are reviewable before coding.

### P2-5. MOS 6502/65C02 platform from `mach/6500` (G1 pilot)

**Reconciled 14 December 2026.** The original revival has landed; preserve
[NOTES-6500.md](NOTES-6500.md) and [the WASM catalog](doc/WASM.md) as the
implementation and support evidence. The earlier G-Pascal probe (5 of 35
features; ACK EM44 passes 30 ISO probes) motivates further language coverage,
not a reason to repeat the backend bring-up. G-Pascal and Pascal-M remain
authentic resident experiences. ACK's Eater C/Pascal route is separate.

- [x] Wire `mach/6500` assembler, cg and runtime helpers into the build; the
      revived backend and Eater target are recorded in NOTES-6500 and #193.
- [x] Implement byte-half relocations and the linked ROM writer; preserve
      existing multi-module and host-width regression tests.
- [x] Implement `plat/eater65c02` with its actual GPASCAL memory map (32 KiB ROM,
      RAM `$0000-$3FFF`, VIA at `$7FF0`), startup, vectors and bit-banged
      serial. KIM-1 and CP/M-65 are separate later platforms.
- [x] Deliver initial Eater C and Pascal integer profiles; retain their
      exact supported subset, output and image receipts.
- [ ] Extend the language matrix (Modula-2, BASIC and soft-float only with
      independent tests) and maintain explicit diagnostics for unsupported
      operations; no inferred full Pascal or real-number support.
- [ ] Complete the broader two-core execution matrix: 42 -> 48 edit, shared
      Pascal probes, CrispLib CRC vectors, Stop/reset, ROM/RAM bytes, cycles,
      maximum stack depth and comparison with G-Pascal where appropriate.
- [ ] Confirm the current installed Brickwright ACK Code Eater route against
      an immutable supplier; this gate is separate from the already installed
      CrispLLVM MOS Eater route.
- [ ] Advance distinct KIM-1/CP/M-65 platforms and the new [T-NES pilot](#t-nes-feasibility)
      (NES-06), rather than changing the Eater memory map.

**Gate:** reproducible source-to-ROM and correct multi-module link, actual
guest execution with exact output, size/cycle/stack/language receipts and
current supplier/consumer pins. Physical hardware separately qualified.

## P3 — Target matrix: every CPU, OS and board we aim to support

Owner decision (6 December 2026): ACK should reach, as far as possible,
Windows, macOS, Linux (x86, ARM, 64-bit), Raspberry Pi, RP2040/Pico,
STM32, micro:bit, Arduino Nano/Uno, ESP8266, 6502, Z80, 68000 and the existing
retro targets. This section turns that into scoped work. It supersedes the
"do not start" wording of P2-1/P2-2 for the items listed here; each item still
passes its own feasibility gate before coding and its execution gate before
any claim.

### Layers and rules

Every target is five separate deliverables, claimed separately:
**backend** (EM to assembly for a CPU) → **object/linker features**
(relocations, sections) → **platform** (`plat/<x>`: startup, memory map,
`libsys` console/exit, `descr`, output format) → **runner** (an emulator or
host that executes the output as the oracle) → **board** (a physical run;
required before any hardware claim).

- One backend serves many boards: Thumb serves RP2040, STM32, micro:bit and
  nRF52; AVR serves Nano/Uno/Mega; RV32 serves ESP32-C3, Pico 2 (Hazard3) and
  CH32V.
- New CPU backends use `mcg` (the maintained generator behind
  `mach/powerpc/mcg` and `mach/mips/mcg`) unless a dormant `ncg`/`cg` table
  already exists and can be revived.
- CI policy: this repository is public; CI per target is a build plus at most
  one emulator smoke program. Corpus matrices, benchmarks and long runs are done
  on the maintainer's Mac or the VPS and recorded as receipts. The private
  `*-corpus` repositories run no GitHub Actions.
- Agents work in their own worktree per item, commit locally, and a reviewer
  builds, tests and pushes (see the `ack-compiler-development` skill).

### Shared infrastructure (do first; every target needs them)

| ID | Deliverable | Gate |
| --- | --- | --- |
| T-S1 | Target qualification kit: `tests/targets/` common programs (C, Pascal, Modula-2, BASIC: 42 then edited 48, fib, arrays, structs, switch, printf, the Pascal feature probes) with expected output; one runner command per platform; receipts with ROM/RAM bytes, cycles or time, and max stack depth | Use the current [target matrix](scripts/target-matrix.py) and [runner inventory](tests/targets/runners.json) for the covered cases |
| T-S2 | Output writers: raw binary, Intel HEX, UF2, ELF32 (extend `aelflod`), ELF64, PE/COFF, Mach-O 64 with an ad-hoc code signature | Each writer checked against an independent reader (`objdump`, `llvm-readobj`, `uf2conv`, `codesign -v`) |
| T-S3 | Relocation kinds in `as`/`led`: byte halves (done in the 6502 PR), Thumb BL/branch and literal pools, AArch64 ADRP/ADD/LDR, x86-64 RIP-relative, AVR word addresses | A two-module link test with exact bytes per kind |
| T-S4 | Shared soft-float runtime for FPU-less targets (6502, Z80, AVR, Cortex-M0, Xtensa), single then double | Results bit-identical to host IEEE on a fixed vector set |
| T-S5 | `mcg` backend guide and skeleton from powerpc/mips (instruction selection, registers, calling convention, frame layout, helpers) | A new backend starts from the skeleton |
| T-S6 | Emulator oracle inventory with install recipes for the Mac and the VPS: qemu-user (arm, aarch64, riscv32, m68k, i386, x86_64), qemu-system (microbit, stm32 boards, mps2), rp2040js, avr8js/simavr, cw-board, LabWired, Renode, Wine. The [ATmega328P CPU slice](doc/AVR-FEASIBILITY.md#atmega328p-cpu-cross-check) passed on Apple Silicon in both avr8js and simavr. | Each runner executes a hello program |

### Targets

| ID | Target | Backend | Platform and output | Runner | State |
| --- | --- | --- | --- | --- | --- |
| T-6502 | 6502/65C02: Eater/bw-board, then KIM-1, CP/M-65, Apple II, C64 | `mach/6500` (revived, cg) | `eater65c02` 32 KiB ROM; later paper tape, `.COM`, `.PRG` | cw-board M6502Machine | C and Pascal Eater ROMs and serial smoke coverage on main. Other 6502 boards retain separate gates |
| T-NES | NES / Ricoh 2A03 | Audit revived `mach/6500` for NMOS and decimal restrictions | Proposed `plat/nes`, iNES mapper 0 (NROM) | NES emulator with a RAM signature | Planned NES-06a/b, C first; other languages separately qualified |
| T-Z80 | Z80: z80bench, CP/M, ZX Spectrum, MSX | `mach/z80` (revive, cg) | z80bench ROM, CP/M `.COM`, later `.TAP` | z80bench emu, CP/M runner | 8080 compatibility and z80native execution on main. Spectrum and MSX are future targets |
| T-68K | 68000: Atari ST, Amiga, Mega Drive, bare boards | `mach/m68k4` (68000 mode of the m68020 ncg table) | Existing `linux68000` ELF; planned bare 68000 image and separate Amiga HUNK (AMIGA-02/03) | Existing Musashi CPU runner; vAmiga full-system candidate | Linux68000 C/Pascal/Modula-2 profiles exist; Amiga gates open |
| T-ARM | ARM mode: Linux EABI, Raspberry Pi OS 32-bit | `mach/arm` (revive ncg; ARMv2-era, check modern encodings) | `linuxarm` ELF; Pi bare metal later (`plat/rpi` stays the VideoCore GPU) | qemu-arm | Linux ARM ELF and QEMU user-mode execution on main. Bare-metal Pi work remains separate |
| T-THUMB | Cortex-M (ARMv6-M Thumb, runs on M0/M0+/M3/M4/M33) | new `mcg` Thumb backend | `rp2040` (boot2 + UF2), `mps2an385`, `stm32f4`, `stm32f2`, `stm32f1`, `microbit1` (nRF51); `stm32f030`/`stm32f411`, `microbit2` (nRF52833); ELF → bin/HEX/UF2; UART console first | rp2040js, QEMU and LabWired, with Renode a candidate for additional boards | `rp2040`, `mps2an385`, `stm32f4`, `stm32f2`, `stm32f1` and `microbit1` on main. See [runner coverage](doc/TARGET-SUPPORT.md#emulators-and-circuits) |
| T-AVR | ATmega328P (Nano, Uno), ATmega2560 (Mega) | new `mcg` AVR backend (EM22 model; constants in flash) | Intel HEX (`aihexlod`); UART console | avr8js or simavr | [ATmega328P fixtures](plat/atmega328p/README.md) cover startup, UART, Timer 1 and selected circuits. The opt-in driver probe compiles and runs a C fixture on avr8js and simavr. Default platform installation and general runtime support remain open. The merged [compiler candidate #485](https://github.com/CrispStrobe/ack/pull/485) code-generates 152 of 181 EM22 libc objects (29 float/double failures), passes the assembler/relocation/mcg checks, a linked 32-bit add/subtract/AND/OR/XOR probe and startup/UART replay. [#488](https://github.com/CrispStrobe/ack/pull/488) supplies the linked setjmp/longjmp fixture and `.bls4` helper. [#489](https://github.com/CrispStrobe/ack/pull/489) supplies the linked 32-bit division and remainder helpers. Platform/driver integration and soft float remain open |
| T-RV32 | RV32IM(AC): ESP32-C3, Pico 2 Hazard3, CH32V | new `mcg` RV32 backend | ELF/bin; per-chip boot images later | qemu-riscv32 | Not started |
| T-XTENSA | ESP8266 (LX106), later ESP32 (LX6/LX7) | new `mcg` Xtensa backend | ESP image format (permissive tool or own writer) | No mainline qemu for LX106: find an emulator first | Feasibility only |
| T-WIN32 | Windows x86 console | existing `i386` ncg | `win32`: PE/COFF writer, import table (kernel32), console `libsys` | Wine and Windows | 13 native console cases passed, see R-4. The 64-bit target is a separate W7 task. |
| T-X64 | x86-64: Linux, Windows x64, macOS Intel | new `mcg` x86-64 backend (with W64-2/W64-3) | `linux64` ELF64, `win64` PE32+, `osx64` Mach-O | native/VPS, Wine, macOS | Gated on the wide-model contract and [native64 tasks](doc/WIDE-MODEL-TASKS.md)
| T-A64 | AArch64: macOS on Apple Silicon, Linux arm64, Pi 64-bit | new `mcg` AArch64 backend | `osxarm64` Mach-O + ad-hoc signature, `linuxarm64` ELF64 | Apple Silicon, qemu-aarch64 | Apple Silicon console preview on main and opt-in. Linux runtime and SDK qualification remain W5 and W8 work


Existing and kept: i80/i86/i386/m68020/mips/powerpc/pdp/vc4/i51 platforms,
`osx386`/`osxppc` (legacy hosts that modern macOS cannot run), DOS, MINIX,
CP/M and the EM/EMVM interpreters. Dormant backends with low demand
(`z8000`, `ns`, `vax4`, `sparc`, `m68k2`) and assembler-only directories
(`6800`, `6805`, `6809`, `s2650`) are revived only on request.

### T-NES feasibility

Owner-requested NES-06 scope is now recorded [above](#nes-and-amiga-native-compilation--14-december-2026); the concrete consumer is Brickwright. Start the pilot with an emulator that can check an original test program (NES-02). Build on the [6502 work](NOTES-6500.md). The
[historical NES library](https://github.com/Godzil/ack/blob/ffe13a45830bf3fd310a1db9feff879031ed9b5c/plat/nes/libsys/pmfile)
selects a single placeholder. It supplies no verified runtime.

- [ ] Check opcode and decimal-mode assumptions, RAM and stack budgets,
      reset/NMI/IRQ vectors and the cartridge layout separately from Eater.
- [ ] Implement the bounded C pilot after feasibility passes. It must produce a reproducible NROM
      image, pass independent header and vector checks, then change its
      emulator RAM result from 42 to 48 after a source edit. Keep hardware
      qualification and Brickwright export separate.

### Order of work

1. **Wave A (now):** 6502 platform finish, Z80 and 68000 revivals, ARM-mode
   revival, documentation refresh, T-S1 kit with em44/cpm/eater65c02.
2. **Wave B:** T-S2 (HEX, UF2, ELF32), T-S3 (Thumb), T-S5, T-S6, then T-THUMB
   with `rp2040` and `microbit1` first (both have JS/qemu runners), then STM32.
3. **Wave C:** T-AVR (Nano/Uno), T-RV32 (ESP32-C3, Pico 2), T-S4 soft float.
4. **Native64 desktop lane (parallel; formerly Wave D):** T-WIN32 remains
   a separate 32-bit target. W5 AArch64 and W6 x86-64, then W8a Apple
   Silicon, W8b Intel macOS and W7 Windows x64 are gated by EM44W (`w=4`,
   `p=8`), ISA/ABI and platform execution, **not** by completion of Waves
   A–C. See the [W5–W9 implementation plan](doc/WIDE-MODEL-TASKS.md#native64-desktop-implementation-slices-open-unless-cited-as-qualified).
   External OS assembly/linking can qualify first console outputs; owned
   writers, foreign-library/GUI integration, signing and Windows ARM64
   remain independent outcomes.
5. **Wave E:** T-XTENSA once an execution oracle exists.

**Gate per target:** reproducible build from source; the T-S1 kit passes on
its runner with exact output; sizes, cycles and stack bounds recorded; CI smoke
added; restrictions (word size, float, memory) documented; a physical board run
before a board is claimed.

## Milestones

| Milestone | Required work | Status |
| --- | --- | --- |
| M1: usable native distribution | B3, C1–C2 | Open; Linux relocation done, six-host install/relocation and catalog fields remain |
| M2: trustworthy language routes | C3, D1–D2 | Open |
| M3: hosted compiler and DOS execution | E1–E5 | Delivered; post-merge runtime requalification and mobile remain tracked above |
| M4: one new machine and shared API | G1–G2, H1 | Open; feasibility first |
| M5: additional board families | G3, H2 | Conditional |
| M6: integrated EM44 and desktop delivery | Pascal P0-1–P0-4, P0-7, P1-1, P1-4; SC01–SC08 and EM pilots | Current focus |
| M7: exact64 and rich browser routes | P0-5, P1-4, P1-5; W64-1/W64-4, EM04–EM06 | Open |
| M8: wide models and native64 | W64-2/W64-3 | Open; separate from EM44 delivery |
| M9: target matrix | P3 waves A–E (T-S1…T-S6, T-6502 … T-A64) | Wave A in progress |

M0 (reviewed foundation) is complete and recorded in `HISTORY.md`. Do not
date-promise M4–M8 before their feasibility steps.

## References

- [Delivery history](HISTORY.md) and [shared roadmap](doc/SHARED-TOOLCHAIN-ROADMAP.md).
- [Build and target workflows](doc/WORKFLOWS.md), [Wasm package/API](doc/WASM.md),
  [external EM](doc/EXTERNAL-EM.md), [release guide](doc/RELEASING.md).
- [Target data models](doc/TARGET-DATA-MODELS.md) and
  [EM64 qualification](doc/EM64-QUALIFICATION-2026-12-04.md).
- Active scoped plans: [compiler diagnostics and host portability](doc/HOST-PORTABILITY-PLAN.md),
  [Brickwright](doc/BRICKWRIGHT-PLAN.md),
  [i51/STC](doc/I51-PLAN.md), [DOS86](doc/WASM-DOS-MATRIX-PLAN.md),
  [DOS386](doc/WASM-DOS386-MATRIX-PLAN.md),
  [remaining execution](doc/WASM-REMAINING-EXECUTION-PLAN.md).
