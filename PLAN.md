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

## Checkpoint — 17 December 2026 (read this first)

This section is the hand-off point. A fresh agent should be able to act from
it alone; the rest of this file is the longer-range plan.

### Active lanes — 17 December 2026

The [16 December integration record](doc/audit/2026-12-16/pr-integration.json) binds the 17 merged PRs to main at `d12f8ed33` and records the three PRs open at that checkpoint. #324 and #395 subsequently merged. [#265](https://github.com/CrispStrobe/ack/pull/265) subsequently merged at `88c388305`. The [AArch64 preview audit](doc/audit/2026-12-16/aarch64-preview-integration.json) verifies the native Linux-user QEMU and Apple Silicon probes, both relocated console modes, and exclusion from default compiler builds.

| Lane | Current evidence and next gate |
| --- | --- |
| R-1 SDK release | [Attempt 6](https://github.com/CrispStrobe/ack/actions/runs/49237808513/attempts/6) built the macOS arm64 package and staged all 19 payloads at fixed source `891e676b`. The [download and arm64 audit](doc/audit/2026-12-17/rc1-attempt6-stage.json) verifies the seven original downloads, the Linux semantic replay and 16 independent arm64 runs. The [fifth attempt](doc/audit/2026-12-16/rc1-attempt5-partial-stage.json) preserves the earlier 16-payload result. [RC1 published](https://github.com/CrispStrobe/ack/releases/tag/v0.1.0-rc.1) as a mutable prerelease with all packages. The [publication audit](doc/audit/2026-12-17/rc1-publication.json) verifies all 20 release downloads. |
| P0-2/3 Pascal provider | [#394](https://github.com/CrispStrobe/ack/pull/394) merged at `aba1af43f`. The [merged-source archive audit](doc/audit/2026-12-15/pascal-em22-merged-package.json) verifies 165 packaged payloads, seven matching native/Node/Chromium case receipts, and a fresh cold offline Chromium replay with missing-runner refusal. The [published release audit](doc/audit/2026-12-16/em22-release-audit.json) matches all 13 downloadable assets to the original qualified upload. GitHub reports the release as mutable. The [latest source-addressed release](doc/audit/2026-12-16/merged-main-wasm-publication.json) matched all 15 assets to the qualified upload and passed a fresh offline replay. The [pin reverification](doc/audit/2026-12-17/pascal-provider-pin-reverification.json) matches all 15 downloads to their original digests and replays the staged Brickwright provider profiles. Brickwright now uses the newer qualified `f2a587e8` pin. |
| P0-3 CP/M provider | [#399](https://github.com/CrispStrobe/ack/pull/399) passed its [exact Linux push](https://github.com/CrispStrobe/ack/actions/runs/49595973190) and [hosted package gate](https://github.com/CrispStrobe/ack/actions/runs/49596522188). The [artifact audit](doc/audit/2026-12-15/cpm-provider-hosted.json) verifies seven matching `-O1` execution receipts, the packaged 8080 runner and the missing-runner refusal. The local preflight also covered `-O0`. #399 merged at `a36657dea`. The [published main package](doc/audit/2026-12-16/merged-main-wasm-publication.json) passed a fresh seven-case CP/M replay in cold offline Chromium. Consumer qualification remains open. |
| P0-4 Pascal debugging | [#391](https://github.com/CrispStrobe/ack/pull/391) merged at `dbf4b0666`. [#410](https://github.com/CrispStrobe/ack/pull/410) ships the versioned replay example in the general Wasm SDK archive and qualifies the extracted copy in the package workflow. The [local EM44 package replay](doc/audit/2026-12-15/pascal-debug-package-local.json) matched the native image and six source stops in Node and cold offline Chromium. The [exact hosted package audit](doc/audit/2026-12-16/debug-package-audit.json) verified 166 files and replayed the same image, all six stops and stdout in cold offline Chromium. #410 merged at `34b2c934c`. The [published main package audit](doc/audit/2026-12-16/merged-main-wasm-publication.json) preserves the exact image and six stops on cold offline Chromium. Brickwright [#2825](https://github.com/CrispStrobe/brickwright/pull/2825) merged the qualified Pascal Inspect route. [Consumer audit](doc/audit/2026-12-17/brickwright-current-ack-handoff.json). |
| P0-5 exact64 | The [default C admission audit](doc/audit/2026-12-15/exact64-default-admission.json) classifies all 30 frozen native SDK targets and verifies 44 wide-literal refusals on the merged Wasm archive. [#412](https://github.com/CrispStrobe/ack/pull/412) adds those refusal and header checks to the live package gate. The [merged-main replay](doc/audit/2026-12-16/exact64-merged-main-admission.json) passed all 52 layout cells and 44 wide-literal refusals. The [exact PR hosted run](https://github.com/CrispStrobe/ack/actions/runs/49720250221) passed the data-model gate. The [completed hosted archive](doc/audit/2026-12-16/exact64-admission-hosted.json) verifies all 52 layout links, 52 wrong-width controls and 44 wide-literal refusals. The [post-merge package](doc/audit/2026-12-16/merged-main-hosted-matrix.json) passed the same admission matrix. The [target stdio replay](doc/audit/2026-12-15/exact64-target-stdio.json) verifies Linux i386 and Linux68K at `-O0` and `-O1`. [#413](https://github.com/CrispStrobe/ack/pull/413) fixes ARM word conversions and signed integer stdio. Its [guest replay](doc/audit/2026-12-15/linuxarm-exact64-stdio.json) passed 24 scoped cells across both optimizations. [#414](https://github.com/CrispStrobe/ack/pull/414) fixes ARM signed division and remainder. The [arithmetic audit](doc/audit/2026-12-15/linuxarm-exact64-division.json) verifies 280 operand pairs at each optimization level and four zero-divisor controls. [#415](https://github.com/CrispStrobe/ack/pull/415) adds ARM narrow signed conversions and 64-bit switch dispatch. Its [guest audit](doc/audit/2026-12-16/linuxarm-exact64-conversions-switch.json) verifies eight focused cells on the PR head and all 30 cells with #413 and #414 combined. Exact-head Linux CI passed for [#413](https://github.com/CrispStrobe/ack/actions/runs/49663135262), [#414](https://github.com/CrispStrobe/ack/actions/runs/49666061487) and [#415](https://github.com/CrispStrobe/ack/actions/runs/49715311854). [#416](https://github.com/CrispStrobe/ack/pull/416) installs the ARM EGO descriptor. Its [guest audit](doc/audit/2026-12-16/linuxarm-ego-wide-matrix.json) verifies 21 ARM checks from `-O0` to `-O6` on the PR head, plus all 43 `-O6` exact64 cells on a fresh combined Linux ARM, i386 and Linux68K SDK. #412–#416 merged. [#434](https://github.com/CrispStrobe/ack/pull/434) merged the guest binary-file qualification. The [audit](doc/audit/2026-12-17/exact64-binary-file-transport.json) covers both native host ABIs and Node, Chromium, Firefox, and WebKit. |
| P0-6 DOS386 | [Brickwright #2800](https://github.com/CrispStrobe/brickwright/pull/2800) carries the exact FreeDOS child-status and output checks. The [current downstream replay](doc/audit/2026-12-16/dos386-current-brickwright-replay.json) verifies the exact test against the published SDK, including the x87 refusal. The PR merged after the current pin replay. |
| P0-6 MINIX68K | [#395](https://github.com/CrispStrobe/ack/pull/395) passed the [exact Linux push](https://github.com/CrispStrobe/ack/actions/runs/49594009517) and [hosted Wasm rerun](https://github.com/CrispStrobe/ack/actions/runs/49594010892). The [artifact audit](doc/audit/2026-12-15/minix68k-soft-float-hosted.json) verifies 28 cell images and guest results per compiler path, including four Algol 68 cells at a second load address. #395 merged at `3db72b3dc`. The [fresh integration replay](doc/audit/2026-12-16/minix68k-merge-requalification.json) passed 34 native cases and 76 cells each in the native, Node and Chromium matrix. It also passed the CP/M and EM22 offline Pascal controls. The [post-merge hosted audit](doc/audit/2026-12-16/merged-main-hosted-matrix.json) confirms 28 matching MINIX68K executions per compiler path across native, Node, Chromium, Firefox and WebKit, including four image replays at a second load address per path. |
| P0-7 EM host I/O | [#392](https://github.com/CrispStrobe/ack/pull/392) merged at `4238fa5fd` after the [exact Linux push](https://github.com/CrispStrobe/ack/actions/runs/49524586234) and the EM22/24/44 destination-admission controls. The [merged-source Wasm audit](doc/audit/2026-12-16/merged-em-host-wasm.json) verifies the hosted run and its artifact, including the console seek refusal and monitor stack gate. [#397](https://github.com/CrispStrobe/ack/pull/397) adds package version and manifest-pin checks, bounded file results, and blocked-read restart controls. Its [exact Linux push](https://github.com/CrispStrobe/ack/actions/runs/49529262376) and local Node and Chromium replay passed. The [hosted session audit](doc/audit/2026-12-16/em-session-hosted.json) verifies the PR merge preview across Linux, Node, Chromium, Firefox and WebKit. A separate local replay reproduced the hosted results in Node and Chromium. #397 merged at `3688596a1`. |
| P0-7 frame inspection | [#400](https://github.com/CrispStrobe/ack/pull/400) reads up to 64 current-frame local bytes at a line stop and marks undefined bytes. The [exact Linux push](https://github.com/CrispStrobe/ack/actions/runs/49533034417) and [hosted Wasm preview](https://github.com/CrispStrobe/ack/actions/runs/49533172825) passed. The [frame audit](doc/audit/2026-12-16/em-frame-locals-hosted.json) verifies five native/Wasm spans on the PR merge preview. The exact hosted package recompiled the same image and reproduced those spans in Node and Chromium. #400 merged at `9539466b1`. [#417](https://github.com/CrispStrobe/ack/pull/417) adds the [Pascal frame replay gate](doc/audit/2026-12-16/pascal-frame-replay.json). Native ACK, Node and cold offline Chromium matched four stops and clean replay after cancellation. The [exact hosted package audit](doc/audit/2026-12-16/pascal-frame-hosted.json) verifies 166 package files and reproduces all four stops and cancellation recovery from the hosted archive. The [exact Linux push](https://github.com/CrispStrobe/ack/actions/runs/49806866499) passed and #417 merged at `9d377c853`. The [merged package audit](doc/audit/2026-12-16/pascal-frame-merged-package.json) verifies the archived SDK and repeats frame replay offline. All 15 files in the [published release](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-9d377c85326fb50e0194d81d3a62c42b79a94cb2) match the original workflow upload. [#418](https://github.com/CrispStrobe/ack/pull/418) restores native EM44 Pascal `-g`. Its [symbol audit](doc/audit/2026-12-16/pascal-symbol-emission.json) records the two four-byte integer symbols and links them to the qualified frame offsets. The rebuilt Wasm stages produced byte-identical compact EM and linked output in Node. [#419](https://github.com/CrispStrobe/ack/pull/419) makes Pascal procedure symbol references use the generated EM name. The [procedure ownership audit](doc/audit/2026-12-16/pascal-debug-procedure-ownership.json) resolves two stops at the same included line and frame address by joining the linked program counter to the procedure table. [#420](https://github.com/CrispStrobe/ack/pull/420) returns the bounded Pascal compact EM and verified procedure ranges with the linked image. The [symbol transport audit](doc/audit/2026-12-16/pascal-debug-symbol-transport.json) covers native byte parity and a C provider. A fresh exact-revision EM44 archive verified all 56 manifest files and passed the native, Node and cold offline Chromium checks. [#421](https://github.com/CrispStrobe/ack/pull/421) decodes signed 32-bit procedure locals with ACK’s EM decoder and reads them by name through the public replay helper. The [named local audit](doc/audit/2026-12-16/pascal-debug-named-locals.json) verifies the two same-line stops, unavailable bytes, a negative value, and stale metadata controls. The exact-revision EM44 archive passed all 58 manifest checks, the native and Node gates, and cold offline Chromium. The [artifact-only hosted qualification](https://github.com/CrispStrobe/ack/actions/runs/49820783128) passed. The hosted archive verified all 168 manifest files and reproduced the named reads in cold offline Chromium. [#422](https://github.com/CrispStrobe/ack/pull/422) adds Boolean and Char reads by name. The [scalar audit](doc/audit/2026-12-16/pascal-debug-scalar-locals.json) verifies uninitialized words, `true`, `false`, Char ordinals 233 and 0, and explicit refusal of corrupt ordinals. Its Chromium rehearsal reused the qualified Wasm stages and overlaid the two changed JavaScript assets. [#423](https://github.com/CrispStrobe/ack/pull/423) exports by-value scalar names and Actual Base offsets with the compiler’s parameter byte count. The [parameter audit](doc/audit/2026-12-16/pascal-debug-value-parameters.json) checks native image parity and the nested procedure’s static link in Node and offline Chromium. [#424](https://github.com/CrispStrobe/ack/pull/424) reads Integer, Boolean, and Char value parameters by name at direct EM44 calls. The interpreter checks the declared extent against caller cleanup and the live argument area. The [parameter replay audit](doc/audit/2026-12-16/pascal-debug-parameter-reads.json) records the exact package, refusal controls, and merged-tree replay in native ACK, Node, and cold offline Chromium. #418–#424 merged in dependency order, each against its requalified tree. The final merge is `5423311c9`. The [#418 exact Linux gate](https://github.com/CrispStrobe/ack/actions/runs/49810287880) and the [hosted Pascal symbol step](https://github.com/CrispStrobe/ack/actions/runs/49810547703/job/153466138924) passed. The [hosted symbol audit](doc/audit/2026-12-16/pascal-symbol-emission-hosted.json) verifies the exact Linux SDK archive and records the passed Pascal symbol step. The [broader Wasm run](https://github.com/CrispStrobe/ack/actions/runs/49810547703) passed, including the three-browser target matrix. |
| P1-9 C scanner | [#402](https://github.com/CrispStrobe/ack/pull/402) merged at `f79dd44ab` after the [Linux guest gate](https://github.com/CrispStrobe/ack/actions/runs/49562026004) and [full Linux push](https://github.com/CrispStrobe/ack/actions/runs/49562006763) passed. The frozen SDK predates its high-bit scanset and unrestricted string-field fixes. The exponent, decimal scanner, lexer and formatter changes in #404–#407 and #409 merged. The combined formatter passed native ASan/UBSan checks after the test-list conflict was resolved. |
| P1-10 Turbo51 | [#403](https://github.com/CrispStrobe/ack/pull/403) uses a bounded remainder for positive-bound Turbo51 Random. In the local overlay, STC12 Example 4 fell from 1,714 to 1,614 bytes and omitted .trap. The lean benchmark took 220,352 cycles instead of 240,384, with identical output. All five part replays passed. The checked mixed-object path remains available, and the [exact Linux push](https://github.com/CrispStrobe/ack/actions/runs/49563059733) passed. #403 merged at `72ed7c589`. |
| P1-2 linked image evidence | [#398](https://github.com/CrispStrobe/ack/pull/398) checks EM and Linux ELF32 headers before running matrix outputs. Its local gate accepted 27 real compiler outputs and rejected 55 header mutations. The [exact Linux gate](https://github.com/CrispStrobe/ack/actions/runs/49529778108/attempts/2) passed. The [exact hosted Wasm matrix](https://github.com/CrispStrobe/ack/actions/runs/49634109012) passed. #398 merged at `b6c8c9664`. |
| HP-6 host portability | [#393](https://github.com/CrispStrobe/ack/pull/393) merged at `c376a06c7` after the [130-step Linux push](https://github.com/CrispStrobe/ack/actions/runs/49524584822). Five regenerated LLgen outputs matched the baseline. Injected tell, seek and close failures produced diagnostics and clean exit on Apple Silicon. The host-width audit continues. |
| T-AVR Uno/Nano | [#324](https://github.com/CrispStrobe/ack/pull/324) merged at `83bd0eb2c`. The [merged-tree replay](doc/audit/2026-12-16/avr-merge-requalification.json) passed nine assembler and linker checks, startup/UART and both current firmware fixtures on both simulated boards. A general driver target and physical-board qualification remain open. |
| AMIGA-02a CPU preflight | The [reset-vector replay](doc/AMIGA-68000-CPU-PREFLIGHT.md#reset-vector-cpu-replay--15-december-2026) exercised four cases through the 68000 reset, startup, and completion path and rejected six negative controls. The ROM/loader artifact and agreed machine handoff still gate the bare platform. |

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
*[Published as a mutable prerelease](https://github.com/CrispStrobe/ack/releases/tag/v0.1.0-rc.1) from frozen source `891e676b` with all packages.*

- The fixed current candidate is `891e676b8a97a133aae49a0d0fa030cb2c0bb7a4`,
  tree `06c3fa36e86f3a44ef155035c48090ca208c4cd8`, on
  `ci/release-rehearsal-rc1-891e676b`. [#373](https://github.com/CrispStrobe/ack/pull/373)
  merged at `463584f6` with the same tree after all 126 full push steps
  passed. Its [fresh release SDK replay](doc/audit/2026-12-14/linux-sdk-891e676b-replay.md)
  qualifies all six later increments locally; [#374](https://github.com/CrispStrobe/ack/pull/374)
  integrates the original CFI public audit and fresh Linux/Node evidence.
  All four attempts of [rehearsal 49237808513](https://github.com/CrispStrobe/ack/actions/runs/49237808513)
  ended with an unassigned arm64 cancellation. The [fourth staged artifact
  audit](doc/audit/2026-12-15/rc1-attempt4-partial-stage.json) verifies all 16
  available payloads against the [third attempt](doc/audit/2026-12-15/rc1-attempt3-partial-stage.json).
  Attempt 6 obtained an arm64 runner and successfully staged all 19
  payloads. The [attempt 6 receipt](doc/audit/2026-12-17/rc1-attempt6-stage.json)
  verifies the original uploads, the three new arm64 payloads, and an
  independent replay of the installed arm64 SDK. The Linux semantic audit
  passed on the actual staged payloads, including four native packages,
  two Wasm archives and all three original target receipts. The rendered
  notes omit the missing package notice. The other 15 prior payloads match
  byte for byte.
- The retries produced four artifacts with the same staged name.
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
- The maintainer approved publishing RC1 with GitHub release immutability
  disabled. The `v0.1.0-rc.1` tag points to the exact qualified revision.
  The tag build may publish after the required gates pass while optional
  assets remain unavailable. List any missing assets in the release notes
  and backfill them under R-2 as runners become available.
  [Version tag build](https://github.com/CrispStrobe/ack/actions/runs/50001594353).
- The version-tag workflow passed source, Linux, Windows and target gates,
  rebuilt all four native packages and both Wasm bundles, and published all
  19 checksummed payloads plus `SHA256SUMS`. The [publication audit](doc/audit/2026-12-17/rc1-publication.json)
  matches the 20 public downloads to the verified original tag stage and six
  original input uploads. The published Linux archive matches the independent
  104-tool runtime check and C smoke tests. The published arm64 archive matches
  16 independent relocation executions. The Windows installer and both
  Wasm inventories passed byte and source identity verification.

**R-2. Backfill missing release assets** — *complete for RC1*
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
The [RC1 publication audit](doc/audit/2026-12-17/rc1-publication.json) also verifies the tag-built arm64 archive against 16 fresh runs.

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

**R-6. Review the AArch64 prototype** — *merged as an opt-in preview*

- [#265](https://github.com/CrispStrobe/ack/pull/265) merged at `88c388305`.
  The [integration audit](doc/audit/2026-12-16/aarch64-preview-integration.json)
  verifies the Linux-user QEMU and Apple Silicon runtime probes, both
  relocated console modes, and exclusion from default compiler builds.
  Production AArch64 code generation and SDK promotion remain in
  [W5 and W8](doc/WIDE-MODEL-TASKS.md).
- [#312](https://github.com/CrispStrobe/ack/pull/312) was superseded by
  #265. See the [source audit](doc/audit/2026-12-13/r6-supersession.json).

**Compiler diagnostics and host portability** — [scoped plan](doc/HOST-PORTABILITY-PLAN.md)

- [#411](https://github.com/CrispStrobe/ack/pull/411) supports `ccache` and
  `sccache` in the native SDK build and removes the launchers from Emscripten
  recipes. The [CP/M package
  audit](doc/audit/2026-12-15/wasm-host-compiler-launcher.json) records 35
  native cache hits and 24 matching target images per hosted compiler engine
  from a fresh Apple Silicon build. The packaged CP/M worker passed 37 fixtures
  and 64 controls in both Node and Chromium. #411 merged.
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
and the [EM22 provider package gate](HISTORY.md#2026-12-15--pascal-replay-maps-and-package-gates-integrated)
are integrated. The [merged-source package](doc/audit/2026-12-15/pascal-em22-merged-package.json) passed its artifact and offline replay checks.
P0-3 tracks versioned publication and consumer handoff.

### P0-3. Package and hand off Pascal target routes (ACK-PAS-03)

The [published EM44 package and replay commands](doc/WASM.md#released-em44-c89-provider)
identify the source revision, ZIP and runner by digest. Chromium produced the
same linked bytes and outputs as the release's native and worker receipts
after a clean-cache install and disconnected restart.

- [x] Reverify the current published package for the staged provider pin.
      The [digest and browser replay audit](doc/audit/2026-12-17/pascal-provider-pin-reverification.json) matches all 15 downloads
      for `179fe09a7` to the recorded qualified upload and verifies the 168
      package files. Fresh offline Chromium passes all 21 cases and refuses
      each profile when its runner is withheld. ACK currently allows mutable
      releases. Keep the qualified digests pinned in the consumer.
- [x] Replay the EM22 and CP/M provider package rows against their distinct
      runtimes and ABIs. The [published provider audit](doc/audit/2026-12-16/pascal-debug-published-provider-replay.json)
      reproduces seven cases per target in cold offline Chromium. Both
      browser receipts match the published bytes and refuse an offline
      install with the target runner withheld.
- [x] Qualify the Brickwright pin and Pascal Inspect UI. The older
      `179fe09a7` draft [#2827](https://github.com/CrispStrobe/brickwright/pull/2827)
      was superseded by Brickwright main's `f2a587e8` pin, which matches all
      169 files in the original ACK workflow package. [#2825](https://github.com/CrispStrobe/brickwright/pull/2825)
      merged on that pin after the exact source and debugger gates.
      [Consumer audit](doc/audit/2026-12-17/brickwright-current-ack-handoff.json)

**Gate:** per row, pinned asset and source/fixture/runner hashes,
native-vs-hosted comparison, output/status and a missing/incompatible-asset
refusal. Start with EM44; then EM22 and CP/M, one row at a time. DOS86 needs
its guest; the filename alone must not select a runner. For 8051, preserve the
measured STC profiles and memory limits.

### P0-4. Pascal source mapping and bounded debug pilot (ACK-PAS-04)

The [source mapping and bounded replay](HISTORY.md#2026-12-15--pascal-replay-maps-and-package-gates-integrated)
are integrated. [#410](https://github.com/CrispStrobe/ack/pull/410) adds
the versioned helper to the general Wasm SDK and records the shipped helper
and image identities in the package qualification. [#425](https://github.com/CrispStrobe/ack/pull/425)
retains typed argument values and refusal results as an Actions artifact.
The [hosted artifact qualification](https://github.com/CrispStrobe/ack/actions/runs/49856019474)
passed. Its [receipt](doc/audit/2026-12-16/pascal-debug-transport-receipt.json)
matched the independently verified package and replayed in cold offline Chromium.
The [Brickwright Code module replay](doc/audit/2026-12-16/pascal-debug-brickwright-replay.json)
reproduced the Pascal breakpoint, step into and step out with the shipped ACK
`23e920745` pin, the staged `9d377c853` release and the local parameter-enabled
EM44 candidate. Draft [Brickwright #2825](https://github.com/CrispStrobe/brickwright/pull/2825)
adds named locals and value parameters to the existing Code Inspect panel.
The [Chromium UI replay](doc/audit/2026-12-16/pascal-debug-brickwright-inspect-ui.json)
used the verified 168-file [merged parameter SDK artifact](https://github.com/CrispStrobe/ack/actions/runs/49841335325).
It observed the uninitialized local, the assigned value after stepping, and
the disabled Inspect control at the old pin. All 15 [published SDK assets](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-5423311c9e29103bf0f3c75a0d2b97d18b37049c)
match the workflow upload, and Brickwright's stager verified all 168 files in
an isolated checkout. The [intake audit](doc/audit/2026-12-16/pascal-debug-published-sdk-intake.json)
records the `GetTickCount64` conversion trap reproduced on main and #425.
Follow-up [#426](https://github.com/CrispStrobe/ack/pull/426) passed all 54
Pascal extension tests with a clean native build. The [exact local package audit](doc/audit/2026-12-16/pascal-tick-wrap-exact-package.json)
verifies both Pascal runtime archives, reproduces EM22 and EM44 tick wraparound
in native ACK, Node and cold offline Chromium, and passes the #425 receipt
and Brickwright Inspect replays. The [hosted intake audit](doc/audit/2026-12-16/pascal-tick-wrap-hosted-intake.json)
verifies the 168-file artifact, matches both Pascal library archives to the
exact local SDK, and passes the hosted compiler replay and Brickwright's
staged Inspect check. The [Linux quick gate](https://github.com/CrispStrobe/ack/actions/runs/49874533481)
passed, and #426 merged at `2540187f5` with the qualified source tree. The
[broad Linux run](https://github.com/CrispStrobe/ack/actions/runs/49874368745)
passed. The merged-source package passed its hosted build. All 168 files
verified, both Pascal runtime archives matched the tick-corrected build, and
Brickwright's stager and Chromium Inspect fixture passed in an isolated app.
All 15 published release assets match the workflow upload. Brickwright
draft #2827 first staged the published SDK and generated profiles on its
main. The 10 staging tests, five compiler-request tests and the separate
Inspect replay passed. The staged package also rebuilt both deterministic
tick fixtures and reproduced their output in native ACK, Node and cold
offline Chromium. Inspect draft #2825 is stacked on pin draft #2827.
The ten-file Inspect diff shares the pin's exact package bytes. Its
regenerated profile enables named values, and the Chromium fixture passed
both named-value reads and the old-pin refusal. Brickwright main still pins
`23e920745`.
[Inspect and pin stack](https://github.com/CrispStrobe/brickwright/pull/2825)
[Published SDK](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-2540187f5d50eb787e8ed4cf948a727ecc209736)
[Brickwright pin draft](https://github.com/CrispStrobe/brickwright/pull/2827)
[Hosted release workflow](https://github.com/CrispStrobe/ack/actions/runs/49887638653)
[Merged SDK intake](doc/audit/2026-12-16/pascal-tick-merged-sdk-intake.json)

Receipt #425 passed refreshed Linux quick and full checks and the hosted
artifact-only build. The extracted 168-file SDK reproduced both typed
parameter stops and the mismatched-extent refusal in cold offline Chromium.
The same receipt also passed with #428's hosted SDK. #425 merged at
`179fe09a7`.
[Pull request](https://github.com/CrispStrobe/ack/pull/425)
[Exact Linux run](https://github.com/CrispStrobe/ack/actions/runs/49887677221)
[Hosted qualification](https://github.com/CrispStrobe/ack/actions/runs/49887885581)
[Receipt audit](doc/audit/2026-12-16/pascal-transport-receipt-merged.json)

The next merged SDK at `179fe09a7` passed its hosted package build. All 168
files verified. Cold offline Chromium reproduced six source stops, both
instruction-budget boundaries, the typed parameter receipt and the four
live file-limit refusals. Brickwright staged the workflow artifact in an
isolated checkout and passed five compiler checks and the Inspect replay.
All 15 published assets matched the previously qualified workflow upload.
Brickwright #2827 was refreshed from that release and verified all 168
files, 21 cold offline provider runs and four live file-limit refusals.
Stacked Inspect draft #2825 passed five compiler-request tests, five
source-session tests and the Chromium replay with the exact staged bytes.
[Published merged SDK](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-179fe09a784592477a0f47beec7431979ff30422)
[Merged SDK intake](doc/audit/2026-12-16/pascal-merged-receipt-sdk-intake.json)
[Hosted release workflow](https://github.com/CrispStrobe/ack/actions/runs/49897339392)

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
- [x] Run exact64 C formatting and scanning on Linux i386 and Linux68K at
      `-O0` and `-O1` with the frozen `891e676b` SDK. The [target stdio
      replay](doc/audit/2026-12-15/exact64-target-stdio.json) retains the
      four expected baseline scanset failures and four passes with the
      merged #402 scanner source linked into the same SDK.
- [x] Measure default C long-long admission across the 30 frozen native SDK
      targets. Six admit eight-byte C integer types. The other 24 pass a
      narrow control and refuse the wide literal in the frontend.
      The [package audit](doc/audit/2026-12-15/exact64-default-admission.json)
      also covers all 26 advertised Wasm targets. The permanent
      [live package gate](https://github.com/CrispStrobe/ack/pull/412) merged.
- [ ] Qualify the remaining formatted I/O cells, exact serialization and
      small-target capacity refusals for the supported operations.
      The published `179fe09a` SDK passed DOS386 integer-only formatting
      and scanning at `-O0` and `-O1` under FreeDOS/CWSDPMI with the x87 guard.
      The complete scanner, including its 64 KiB reads, passed at both levels
      within 72 million guest steps. At 18 million steps both complete
      scanner runs exhausted the harness budget. The complete formatter
      also exhausted 72 million guest steps with default x87 handling.
      The guard reported the missing x87 coprocessor at both optimization
      levels. Both levels produced the same full formatter executable,
      which passed in FreeDOS/CWSDPMI on QEMU's x87-capable 486 at both
      optimization levels.
      [DOS386 stdio receipt](doc/audit/2026-12-16/dos386-exact64-stdio.json)
- [x] [#435](https://github.com/CrispStrobe/ack/pull/435) qualifies Win32
      unsigned and signed 64-bit formatting and scanning on native Windows.
      Both optimization levels passed exact output, input position and value
      checks. The [artifact audit](doc/audit/2026-12-17/win32-exact64-stdio.json) verifies both PE images match
      the installed Linux SDK's builds and records the matching Linux i386
      executions of the same fixture.
- [ ] The [osx386 link audit](doc/audit/2026-12-17/osx386-exact64-link.json)
      verified matching i386 Mach-O executables from the native and Wasm
      SDKs at both optimization levels. The target execution cell still
      needs a 32-bit Darwin environment.
- [x] [#434](https://github.com/CrispStrobe/ack/pull/434) qualified bounded
      exact64 binary-file transport after the R-1 package qualification.
      The [exact-source audit](doc/audit/2026-12-17/exact64-binary-file-transport.json) records 54 file-related checks
      on each Linux host ABI and all 15 affected public harness steps across
      Node, Chromium, Firefox, and WebKit. Each fixture supplies input bytes
      and an exact returned-file inventory through the existing byte-file API.
      The [post-merge Wasm artifact audit](doc/audit/2026-12-17/exact64-binary-file-transport-merged-wasm.json)
      verifies the original uploaded ZIP, the package inventory and exact byte
      expectations. Each engine passed 18 binary-file executions, nine
      explicit EM24 refusals and both binary-file controls. Use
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

- [x] [Brickwright #2800](https://github.com/CrispStrobe/brickwright/pull/2800)
      merged the [FreeDOS/CWSDPMI child-status test](doc/WASM-DOS386-LOADER-QUALIFICATION.md).
      The [current consumer audit](doc/audit/2026-12-17/brickwright-current-ack-handoff.json) verifies the merged test
      bytes, all 12 FreeDOS tests on the `f2a587e8` SDK, three exact child
      statuses, and the separate x87 refusal. The [current downstream replay](doc/audit/2026-12-16/dos386-current-brickwright-replay.json)
      passed the exact test in [Brickwright #2800](https://github.com/CrispStrobe/brickwright/pull/2800)
      with the published ACK `5423311c9` SDK. It verified Fortran and
      the exit-one control under the x87 guard, the full Algol transcript
      under the loader profile, and the separate guarded Algol refusal.
- [x] Qualify the 28-cell MINIX68K hosted matrix after [#395](https://github.com/CrispStrobe/ack/pull/395)
      integrated the base-68000 soft-float route. The
      [exact main audit](doc/audit/2026-12-16/minix68k-5423311-hosted-matrix.json)
      verifies all 168 SDK files and matches every linked image, stdout, guest
      exit and four relocated Algol executions per context across native ACK,
      Node, Chromium, Firefox and WebKit. Preserve the earlier failing Fortran
      and Algol cells in the [console preflight](doc/WASM-REMAINING-EXECUTION-PLAN.md#minix68k-console-preflight--15-december-2026).
- [x] [#433](https://github.com/CrispStrobe/ack/pull/433) added the
      software unsigned-to-binary64 conversion used by MINIX68K BASIC.
      The [merged-source native audit](doc/audit/2026-12-17/minix68k-merged-soft-float.json)
      verifies all 36 console cells, ten second-address replays, and
      both single-precision link controls. The floating BASIC FOR
      fixture matches the original transcript at both optimization
      levels and both load addresses.

The published tick-corrected SDK at `2540187f5` also passed the eight DOS386
screen-smoke checks and three child-status cases from Brickwright #2800.
The linked programs, media and raw guest output matched the earlier
`5423311c9` replay. The guarded Algol case again reported the x87 refusal.
[DOS386 replay receipt](doc/audit/2026-12-16/dos386-published-tick-sdk.json)

**Gate:** strict guest status/output checks, source-bound receipts, preserved
failures, and no inheritance between compiler/runtime revisions.

### P0-7. Bounded full-runner host operations and session API (SC02/SC06)

- [ ] Define shared full-runtime version negotiation and native/Wasm host
      adapters: bounded file/clock/terminal operations, blocked-I/O deadlines,
      worker/process termination, and the delivered instruction budget.
- [ ] Qualify pause/step/frame/value inspection on unoptimized EM44, including
      source-map mismatch, cancel while paused and fresh-run recovery.
- [ ] Add the remaining language bindings only after the core contract is stable.

[#427](https://github.com/CrispStrobe/ack/pull/427) adds native parity to
the six-stop Pascal replay gate and records the instruction budget boundary.
The [qualification receipt](doc/audit/2026-12-16/pascal-debug-native-step-parity.json)
matches breakpoint, step-in, step-over and step-out locations across native
ACK, Node and cold offline Chromium. At 108 instructions the included-source
breakpoint lands. At 107 both runtimes report exhaustion at EM PC 6 and
subsequently replay the same stop. The exact Linux push passed, and #427
merged at `ffc8e7f00`.
[Exact Linux run](https://github.com/CrispStrobe/ack/actions/runs/49882890311)

[#428](https://github.com/CrispStrobe/ack/pull/428) enforces the Wasm
file count and logical storage budgets before guest file creation and
growth. The [file-limit receipt](doc/audit/2026-12-16/em-worker-file-limits.json)
records live refusal and fresh-run recovery in Node and cold offline
Chromium, including storage retained by open unlinked files. The hosted
artifact-only build passed. Its 168 files verified against the manifest,
and the downloaded package reproduced the four live refusals and fresh runs
in Node and cold offline Chromium. The same package passed the six native
replay stops and both instruction budget boundaries from #427. The exact
Linux run passed, and #428 merged at `480819fb0`.
[Exact Linux run](https://github.com/CrispStrobe/ack/actions/runs/49885190612)
[Hosted qualification](https://github.com/CrispStrobe/ack/actions/runs/49885627346)

[#429](https://github.com/CrispStrobe/ack/pull/429) adds a fixed UTC
wall clock to native and Wasm EM22/EM44. The qualification receipt records
matching seconds and milliseconds across native ACK, Node and cold offline
Chromium. Guests see the fixed instant through `time()` and `ftime()`. The
hosted Linux and Node results agreed. Chromium found 27 dedicated workers,
and the harness expected 16 because its count omitted the file-limit runs.
The corrected harness passed Chromium with the same hosted archive and
images. The exact Linux run and the hosted standalone gate passed on the
corrected head. #429 merged at `5bfa5e18d`.
[Exact Linux run](https://github.com/CrispStrobe/ack/actions/runs/49902479953)
[Qualification receipt](doc/audit/2026-12-16/em-fixed-guest-clock.json)
[Full hosted Wasm run](https://github.com/CrispStrobe/ack/actions/runs/49902483047)
passed all 102 steps.

[#430](https://github.com/CrispStrobe/ack/pull/430) passes the fixed clock through Pascal breakpoints and named-value
reads. The same image returned the expected local, parameter and completion
output at the epoch and after the signed tick transition. Native ACK
matched the completion output in both cases. Node and cold offline Chromium
used the #429 SDK with the updated replay helper, the merged file limits
and receipt changes. A local package overlay passed all
six fixed-clock cases, the four file-limit refusals and both debugger replays.
The hosted artifact build passed, and the extracted package reproduced both
named-value replays in cold offline Chromium. The packaged inputs matched
the final head, which merged at `e2ac1a8b9`. The broader Linux run passed
all 130 build steps after merge. The main package passed the hosted
fixed-clock replay and all 15 published assets matched the workflow upload.
The extracted SDK passed both clock replays in cold offline Chromium.
[Published fixed-clock SDK](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-e2ac1a8b91d855c8272dbf36338a9dda95f6842c)
[Exact Linux run](https://github.com/CrispStrobe/ack/actions/runs/49903130098)
[Main package run](https://github.com/CrispStrobe/ack/actions/runs/49909988823)
[Qualification receipt](doc/audit/2026-12-16/pascal-fixed-clock-replay.json)
[Hosted qualification](https://github.com/CrispStrobe/ack/actions/runs/49897931370)

#431 uses the same linked image for a native process deadline and a
Wasm worker timeout. Both hosts deliver the guest's readiness marker, stop
the spinning guest, and accept a fresh input or EOF run with matching
status. The archived standalone package passed with 28 dedicated workers.
A local control also passed with the guest wall clock fixed at zero. The
full hosted Wasm run passed. Its source-addressed artifact verifies the
standalone runner across native Linux, Node, Chromium, Firefox and WebKit.
#431 merged at `559681efa`. A fresh
Apple Silicon build from that revision verified all 168 SDK files and passed
six same-image native and Wasm cases. Cold offline Chromium reproduced the
two Pascal clock replays, host deadline, and four file-limit refusals.
The artifact-only hosted build from `559681efa` also passed. All 168 SDK
files verified, and its main ZIP changed only `manifest.json` relative to the
published clock SDK. The extracted hosted copy passed the same six native
and Wasm cases and the cold offline Chromium checks.
[Merged-source package run](https://github.com/CrispStrobe/ack/actions/runs/49910706531)
[Full merged-source Wasm run](https://github.com/CrispStrobe/ack/actions/runs/49910469123)
passed all 102 steps.
[Pull request](https://github.com/CrispStrobe/ack/pull/431)
[Deadline receipt](doc/audit/2026-12-16/em-host-deadline-parity.json)
[Hosted qualification](https://github.com/CrispStrobe/ack/actions/runs/49903207496)

[#436](https://github.com/CrispStrobe/ack/pull/436) adds opt-in native Linux
guest-file limits. The same EM44 image passed the hosted native/Wasm file-count,
storage-growth, open-unlinked, read-only image, and recovery checks. Native
overwrites, truncation, and closing the last unlinked descriptor preserved the
expected output bytes. The exact Linux push passed all 130 steps.
[Qualification receipt](doc/audit/2026-12-17/native-em-file-quota.json)

**Gate:** versioned profile/image/runtime/session contract; native and Wasm
adapters pass the same observable fixture. Native Windows services require a
port, not a POSIX build claim. Keep compact EMVM separately bounded.

## P1 — qualification and packaging

### P1-1. Package and release SDK, runner and applications (B3)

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
- [x] Qualify bounded DOS x87 execution on the published `179fe09a7` SDK.
      FreeDOS under QEMU 11.0.2 with a 486 CPU passed the C formatter and
      both ACK BASIC `FOR` fixtures at `-O0` and `-O1`. The same floating
      BASIC executable hit the x87 guard in Brickwright at both levels.
      [DOS x87 qualification](doc/audit/2026-12-16/dos386-exact64-stdio.json)
- [x] Replay the hosted DOS86 and CP/M BASIC `FOR` cells. The current
      compiler's DOS86 and CP/M images passed the integer regression at both
      optimization levels. The DOS86 floating fixture passed under FreeDOS on
      QEMU 486. Both CP/M floating controls printed `TRAP!` in the native
      emulator, Node and cold offline Chromium. Both DOS86 and CP/M
      reproduced 16-bit wraparound. The twelve archived consumer-pin images
      stopped at startup because the compile archive omitted their required
      `.bas.d` files.
      [BASIC guest receipt](doc/audit/2026-12-17/basic-for-guest-execution.json)
- [ ] Extend the overflow measurements to the remaining advertised targets.
      The signed endpoint additions wrap on EM22 and EM24. EM44 wraps at
      32 bits when the fixture constructs the limit with integer arithmetic.
      Spelling `2147483647` directly takes the lexer's floating literal path
      and raises BASIC overflow in the 16-bit conversion helper. DOS386
      reproduced both EM44 outcomes under FreeDOS/CWSDPMI on QEMU. The
      MINIX68K integer cases passed at two load addresses and wrapped at
      16 bits. The default floating fixture reached the unsupported
      line-F exception at vector-table address `0x2c`.
      [#433](https://github.com/CrispStrobe/ack/pull/433) adds the missing
      unsigned conversion to the native `-soft-float` archive. All 36
      console cases, two link controls and all 130 exact Linux push steps
      passed. #433 merged at `f2a587e8d` with the qualified tree.
      [MINIX68K and DOS386 replay](doc/audit/2026-12-17/basic-for-minix-dos386.json)
      [Width and conversion controls](doc/BRICKWRIGHT-PLAN.md#basic-for-guest-execution--17-december-2026)
- [ ] Promote a consumer compiler pin only with fresh matching compiler/runtime
      evidence and the consumer's own regression gates.

**Gate:** acceptance, link, execution and output outcomes stay independently
visible; old failures remain available.

### P1-4. Finish external EM and consumer producers (F1–F3)

The pinned [Cowgol/ACK EM44 interoperability replay](doc/audit/2026-12-17/cowgol-em44-offline.json)
compiled one trusted Cowgol/C fixture to identical image bytes in Node and
cold offline Chromium. The packaged Linux x86-64 interpreter replayed that
image with the same exact stdout and exit status. Removing the Cowgol backend
blocked compilation and offline installation. The public Cowgol source policy
still rejects the fixture's test include and inline assembly.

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
- [ ] Separately address floating `printf` precision, the floating scanner's
      512-character limit, runtime decimal parsing and compiler token limits.

**Gate:** original minimized failures pass on supported targets at both
optimization settings; exact-reference and malformed-input tests pass.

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
  - HelloWorld: 1157 vs 126 bytes. The rest is `_outcpt`, the driver flush,
    `_wstrin`/`_wsi` and the start-up (133 bytes).
  - Candidate: under `-T`, when `t51_real_files == 0`, emit direct driver
    calls for `Write` of strings and chars on an Assign file, bypassing the
    file buffer.
  - **DoD:** HelloWorld under 600 bytes; `tests/turbo51/driver.p` and
    `hello.p` unchanged in output; the gate unchanged.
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
      the qualified supplier’s pinned asset digests; this gate is separate from the already installed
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
| T-S1 | Target qualification kit: `tests/targets/` common programs (C, Pascal, Modula-2, BASIC: 42 then edited 48, fib, arrays, structs, switch, printf, the Pascal feature probes) with expected output; one runner command per platform; receipts with ROM/RAM bytes, cycles or time, and max stack depth | Runs on em44 and cpm today; every new platform plugs in |
| T-S2 | Output writers: raw binary, Intel HEX, UF2, ELF32 (extend `aelflod`), ELF64, PE/COFF, Mach-O 64 with an ad-hoc code signature | Each writer checked against an independent reader (`objdump`, `llvm-readobj`, `uf2conv`, `codesign -v`) |
| T-S3 | Relocation kinds in `as`/`led`: byte halves (done in the 6502 PR), Thumb BL/branch and literal pools, AArch64 ADRP/ADD/LDR, x86-64 RIP-relative, AVR word addresses | A two-module link test with exact bytes per kind |
| T-S4 | Shared soft-float runtime for FPU-less targets (6502, Z80, AVR, Cortex-M0, Xtensa), single then double | Results bit-identical to host IEEE on a fixed vector set |
| T-S5 | `mcg` backend guide and skeleton from powerpc/mips (instruction selection, registers, calling convention, frame layout, helpers) | A new backend starts from the skeleton |
| T-S6 | Emulator oracle inventory with install recipes for the Mac and the VPS: qemu-user (arm, aarch64, riscv32, m68k, i386, x86_64), qemu-system (microbit, stm32 boards, mps2), rp2040js, avr8js/simavr, bw-board cores, wine | Each runner executes a hello program |

### Targets

| ID | Target | Backend | Platform and output | Runner | State |
| --- | --- | --- | --- | --- | --- |
| T-6502 | 6502/65C02: Eater/bw-board, then KIM-1, CP/M-65, Apple II, C64 | `mach/6500` (revived, cg) | `eater65c02` 32 KiB ROM; later paper tape, `.COM`, `.PRG` | bw-board M6502Machine | Backend + eater65c02 in PR #193; next: soft float, KIM-1/CP/M-65, CI smoke |
| T-NES | NES / Ricoh 2A03 | Audit revived `mach/6500` for NMOS and decimal restrictions | Proposed `plat/nes`, iNES mapper 0 (NROM) | NES emulator with a RAM signature | Planned NES-06a/b, C first; other languages separately qualified |
| T-Z80 | Z80: z80bench, CP/M, ZX Spectrum, MSX | `mach/z80` (revive, cg) | z80bench ROM, CP/M `.COM`, later `.TAP` | z80bench emu, CP/M runner | Revival in progress |
| T-68K | 68000: Atari ST, Amiga, Mega Drive, bare boards | `mach/m68k4` (68000 mode of the m68020 ncg table) | Existing `linux68000` ELF; planned bare 68000 image and separate Amiga HUNK (AMIGA-02/03) | Existing Musashi CPU runner; vAmiga full-system candidate | Linux68000 C/Pascal/Modula-2 profiles exist; Amiga gates open |
| T-ARM | ARM mode: Linux EABI, Raspberry Pi OS 32-bit | `mach/arm` (revive ncg; ARMv2-era, check modern encodings) | `linuxarm` ELF; Pi bare metal later (`plat/rpi` stays the VideoCore GPU) | qemu-arm | Not started |
| T-THUMB | Cortex-M (ARMv6-M Thumb, runs on M0/M0+/M3/M4/M33) | new `mcg` Thumb backend | `rp2040` (boot2 + UF2), `stm32f030`/`stm32f103`/`stm32f411`, `microbit1` (nRF51), `microbit2` (nRF52833); ELF → bin/HEX/UF2; UART console first | rp2040js, qemu-system-arm (`microbit`, stm32 boards), Renode for nRF52833 | Not started; feasibility first |
| T-AVR | ATmega328P (Nano, Uno), ATmega2560 (Mega) | new `mcg` AVR backend (EM22 model; constants in flash) | Intel HEX; UART console | avr8js or simavr | Uno/Nano startup and two wired firmware fixtures qualified in simulation. Driver target and Mega remain open. |
| T-RV32 | RV32IM(AC): ESP32-C3, Pico 2 Hazard3, CH32V | new `mcg` RV32 backend | ELF/bin; per-chip boot images later | qemu-riscv32 | Not started |
| T-XTENSA | ESP8266 (LX106), later ESP32 (LX6/LX7) | new `mcg` Xtensa backend | ESP image format (permissive tool or own writer) | No mainline qemu for LX106: find an emulator first | Feasibility only |
| T-WIN32 | Windows x86 console | existing `i386` ncg | `win32`: PE/COFF writer, import table (kernel32), console `libsys` | Wine and Windows | 15 native console cases passed, including #435’s exact64 I/O checks. The 64-bit target is a separate W7 task. |

| T-X64 | x86-64: Linux, Windows x64, macOS Intel | new `mcg` x86-64 backend (with W64-2/W64-3) | `linux64` ELF64, `win64` PE32+, `osx64` Mach-O | native/VPS, wine, macOS | After the wide-model contract | **Gated on EM44W: `doc/WIDE-MODEL-DECISION.md`, tasks W5–W6.**

| T-A64 | AArch64: macOS on Apple Silicon, Linux arm64, Pi 64-bit | new `mcg` AArch64 backend | `osxarm64` Mach-O + ad-hoc signature, `linuxarm64` ELF64 | the Mac itself, qemu-aarch64 | After the wide-model contract | **Gated on EM44W: tasks W5 and W8; W1 is the spike that starts it.**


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
