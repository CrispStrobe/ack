# Amsterdam Compiler Kit (ACK) — CrispStrobe fork

ACK is a native multi-language cross-compiler toolchain. C, Pascal, Modula-2,
ACK BASIC and the restored Fortran, Occam and Algol front ends share the EM
intermediate representation, optimizers, code generators, assemblers, linkers
and target runtimes. This fork extends the
[original Amsterdam Compiler Kit](https://github.com/davidgiven/ack) with
language/runtime repairs, an 8051/STC route and a WebAssembly-hosted compiler.

**Current state (3 December 2026):** the [DOS86/DOS386 matrix execution](doc/WASM-DOS386-MATRIX-2026-12-03.md)
is qualified at source `51c3e61b`. Node, Chromium, Firefox and WebKit each pass
**592 native-byte comparisons, 460 checked target executions and 132 explicitly
unexecuted cells**. All 24 DOS86 and 28 DOS386 cells require actual guest
termination and exact output; DOS386 also requires checked 32-bit DPMI startup.
All five applicable CI jobs and the independent original-artifact audit pass,
including 364 raw DOS observations, 16 real adapter controls and the separate
64-case Occam DOS gate. Compiler/runtime source is unchanged, and all 145
non-manifest assets, 551 payloads and 218 normalized archives match the
delivered predecessor package. Portable retained replay also passes;
[PR #126](https://github.com/CrispStrobe/ack/pull/126) is delivered at `ea20570b4`,
with both remote refs verified by the [delivery receipt](doc/audit/2026-12-03/dos386-matrix/delivery-review/completed-delivery.json).
The two failed local Occam timeout attempts retain their own evidence.

The preceding [DOS86 delivery review](doc/audit/2026-12-03/dos86-matrix/delivery-review/completed-delivery.json)
records PR #125's external merge at `5c3d21e9` and both remote refs already
aligned there. The [next execution scope](doc/WASM-REMAINING-EXECUTION-PLAN.md)
proposes a bounded MINIX68K C pilot for the remaining target-runner work.

**Previous compiler delivery:** implementation `4c9ee7a2` includes
[PR #121's runtime archive ordering and MINIX68K repair](doc/WASM-ARCHIVE-ORDER-2026-12-02.md)
and PR #122's shared C frontend local-initializer change. The full 69-step
WASM workflow passed at exact source `4c9ee7a2` and separately at
reconciled PR source `2f2f75c6`, whose 7,995 implementation leaves are identical
to the qualified source. Each independently audited
**148-pair/23-target matrix** records 592 native-byte comparisons, 408 checked
target executions and 184 explicitly unexecuted cells in each of Node,
Chromium, Firefox and WebKit. All 145 non-manifest files, 551 payloads and
218 normalized archives match the independently built
[published WASM release](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-4c9ee7a2d19df66f12568a034bdc3f3c14e91806)
at `4c9ee7a2`; each source, manifest and package ZIP retains its own identity.

All applicable qualification gates have passed for this implementation,
including Linux, the Windows compiler job, numerical and consumer checks,
and the complete Intel macOS retry. Linux package relocation and Windows
installer bytes are independently audited. Focused initializer qualification
adds six native/WASM byte comparisons and twelve checked execution observations.
Intel macOS [run 46987421479](https://github.com/CrispStrobe/ack/actions/runs/46987421479)
passed all 14 steps at exact compiler source `4c9ee7a2`; its
[independent artifact audit](doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-retry/audit/retry-audit.json)
and [full source-inventory reconciliation](doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-retry/audit/source-inventory-reconciliation.json)
are complete. This qualifies Intel macOS only. Both earlier arm64 attempts
ended before runner assignment, and the first Intel job's 30-minute timeout
remains recorded. The earlier multi-host aggregate failed despite its
successful Windows job. Documentation PR #123 integration and guarded
`main`/`default` alignment are complete: the [delivery receipt](doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/delivery-review/completed-delivery.json)
records both refs at observed checkpoint `4d6f67e0` on 3 December 2026 at
00:16:32 CET, following a non-forced advance from `4ce1a9b1`. The merge tree
equals the reviewed candidate; subsequent documentation closeout preserves
that delivery boundary. The [delivery record](doc/WASM-DELIVERY-2026-12-02.md)
keeps each result and the published package bound to their source revisions.

**At a glance**

- **Seven language families** — ANSI-era C, Pascal, Modula-2, ACK BASIC,
  fixed-form Fortran 77, Occam 1 and Algol 68S, within the profiles below.
- **23 maintained target platforms** — CP/M, DOS, Linux, legacy macOS and
  MINIX/Unix, EM interpreters, PC/Z80 machines, 8051/STC and VideoCore IV.
- **One compiler interface** — native and Wasm routes use the existing `ack`
  driver. The browser package provides workers, diagnostics, cancellation,
  resource limits and a verified offline editor.
- **Separate application execution** — an 8080 worker runs emitted CP/M
  programs. Other target outputs are downloadable artifacts; compiler hosting
  does not imply browser execution of each target machine.
- **Review corpora** — companion ANSI C and Pascal/BASIC collections retain
  provenance, licensing tiers and revision-bound research reports. The latest
  23-target matrices record 19,187/21,965 C and 28,206/28,244 Pascal/BASIC
  object builds.

**Start here:** [development plan](PLAN.md) · [Wasm compiler](doc/WASM.md) ·
[current DOS execution evidence](doc/WASM-DOS386-MATRIX-2026-12-03.md) ·
[8051/STC plan](doc/I51-PLAN.md) · [documentation index](doc/README.md) ·
[package and release guide](doc/RELEASING.md)

## Quick start

The CI build uses GCC, GNU Make 4+, Ninja, flex, bison, Lua, Python 3,
libconfig and pkg-config. On Debian/Ubuntu:

```sh
sudo apt-get update
sudo apt-get install build-essential ninja-build flex bison m4 lua5.3 lua-posix \
    libconfig-dev pkg-config python3 python3-pip qemu-user
python3 -m pip install --target .obj/python-deps libconf==2.0.1
export PYTHONPATH="$PWD/.obj/python-deps${PYTHONPATH:+:$PYTHONPATH}"
make
```

Build products stay under `.obj/`. Point `ACKDIR` at the staged compiler and
build a Linux/i386 program:

```sh
export ACKDIR="$PWD/.obj/staging"
"$ACKDIR/bin/ack" -mlinux386 -ansi -o .obj/hello examples/brickwright/smoke.c
qemu-i386 .obj/hello
```

The example prints `ACK smoke ok`. Use `qemu-i386` explicitly because not every
modern host enables native 32-bit execution; use `-mlinux68k` and `qemu-m68k`
for the 68000 route.

`make` builds all configured platforms and runs the inherited test suites.
For focused qualification after a build:

```sh
bash scripts/check-c-runtime.sh
python3 tests/frontend/check.py --ack .obj/staging/bin/ack \
    --platform linux386 --runner qemu-i386
python3 tests/frontend/check.py --ack .obj/staging/bin/ack \
    --platform linux68k --runner qemu-m68k
```

## Languages

The `ack` driver selects a front end from the source suffix:

| Language | Source | Notes |
| --- | --- | --- |
| ANSI C | `.c` | ANSI-era C with selected later library and language extensions |
| Pascal | `.p` | Historical ACK Pascal; target layout and runtime limits remain explicit |
| Modula-2 | `.mod` | Historical ACK Modula-2 front end |
| ACK BASIC | `.bas` | Line-numbered Microsoft-style ACK BASIC (BASIC-EM) |
| Fortran 77 | `.f` | Bundled f2c route; integer profiles on constrained destinations |
| Occam 1 | `.ocm` | Supplied dialect with real platform adapters and explicit service limits |
| Algol 68S | `.8`, `.a68` | Historical 2/4 and 4/4 compiler/runtime models on ten destinations |

Common options are `-c` for an ACK object, `-c.s` for assembly, `-c.e` for EM,
and `-O` through `-O6` for optimization. ACK objects use ACK's own object
format and cannot be mixed directly with arbitrary host-compiler objects.
See the [language reference index](doc/README.md#language-references).

## Targets

ACK currently has **23 maintained target platforms**. A target entry in this
table means the platform description and build definition exist; object-build
and execution qualification are tracked separately below.

| `ack -m...` target | Intended output / machine |
| --- | --- |
| `cpm` | Intel 8080 CP/M `.COM` program |
| `em22` | Full EM load image with 2-byte words and 2-byte pointers |
| `em24` | Full EM load image with 2-byte words and 4-byte pointers |
| `em44` | Full EM load image with 4-byte words and 4-byte pointers |
| `emvm` | EM22 bytecode for the `util/emvm` interpreter route |
| `linux386` | i386 Linux ELF executable |
| `linux68k` | Motorola 68020 Linux ELF executable |
| `linuxmips` | Little-endian MIPS32r2 Linux ELF executable |
| `linuxppc` | PowerPC Linux ELF executable |
| `mcs51` | Native 8051 Intel HEX image for a generic 8052 contract |
| `minix68k` | Motorola 68000 Minix executable |
| `msdos86` | Intel 8086 MS-DOS `.COM` program |
| `msdos386` | i386 MS-DOS DPMI `.EXE` executable |
| `osx386` | i386 Mac OS X Mach-O executable |
| `osxppc` | PowerPC Mac OS X Mach-O executable |
| `pc86` | Bootable 8086 PC floppy-disk image |
| `pdpv7` | PDP-11 Version 7 Unix binary |
| `rpi` | Raspberry Pi **VideoCore IV GPU** code, not ARM or RP2040 firmware |
| `stc12` | Native 8051 Intel HEX image for STC12C5A60S2 |
| `stc15` | Native 8051 Intel HEX image for STC15F2K60S2 |
| `stc15w` | Native 8051 Intel HEX image for STC15W408AS |
| `stc89` | Native 8051 Intel HEX image for STC89C52RC |
| `z80bench` | Raw ROM image (up to 32 KiB) with 8080 code for the Z80 bench machine |

The [Wasm capability catalog](wasm/targets.json) lists six language profiles
on every target and Algol 68S on ten. Twelve two-byte-pointer destinations lack
the historical Algol 2/2 compiler/runtime model; VideoCore's four-byte C double
cannot satisfy Algol's eight-byte REAL ABI. Those thirteen combinations are
excluded with explicit reasons rather than substituting an incompatible model.

Small 8051 parts have measured integer profiles. STC12 Modula-2/BASIC and
STC15 BASIC examples also use this profile because larger console fixtures
exceed their xdata capacity. Fortran on 8051/Z80 is integer-scoped. Occam uses real platform services: CP/M BDOS files, DOS console
and files, PC BIOS console, Z80 port input, VideoCore UART and constrained V7
regular files. Missing clocks, files or terminal modes are rejected explicitly.
See the [completion report](doc/WASM-COMPLETION-2026-12-01.md) for per-target
restrictions and controlled runtime evidence.

`PLATS = all` selects maintained platforms on supported POSIX hosts. Windows
omits CP/M and the full EM interpreter/Algol bootstrap routes that require a
POSIX host. Some other directories under `plat/` are shared support or
historical experiments. A backend directory, successful object build or linked
image does not establish physical-machine qualification.

## Qualification and review corpora

Compile results are revision-bound. The companion reports record their ACK
baseline, commands, per-file diagnostics and licensing information:

| Research collection | Reports and scope |
| --- | --- |
| [ANSI C corpus](https://github.com/CrispStrobe/ansi-c-corpus) | [Gap analysis](https://github.com/CrispStrobe/ansi-c-corpus/blob/main/reports/GAP_ANALYSIS.md); compiler acceptance, missing dependencies and target limits |
| [Pascal/BASIC corpus](https://github.com/CrispStrobe/pascal-basic-corpus) | [Gap analysis](https://github.com/CrispStrobe/pascal-basic-corpus/blob/main/reports/GAP_ANALYSIS.md); separate language and target results |

These are research inputs and object-build measurements. Their historical
counts do not qualify a newer compiler, linking, execution or language-wide
conformance. Access may be restricted; bulk sources can have different
redistribution terms.

The current completion work retains independent execution and failure controls
for Linux, full/compact EM, CP/M, DOS, 8051 and PC/Z80 machine models. VideoCore
UART and PDP V7 adapters have host-protocol and target-link evidence; physical
GPU and V7 OS execution are not claimed. Exact source, fixture, runner and
artifact identities appear in the [completion report](doc/WASM-COMPLETION-2026-12-01.md)
and its linked component receipts.

Earlier extracted-package gates remain separately documented. For example,
[the repaired Linux package](doc/REPAIRS-2026-11-29.md) passed 32 links across
four languages and four targets, with 16 output-checked i386/m68k executions.
Those results retain their original compiler revision and do not stand in for
the expanded package's final gates. Windows installer execution and macOS
package relocation remain unqualified; see [RELEASING.md](doc/RELEASING.md).

## 8051 / STC microcontrollers

`ack -mstc12 blink.c -o blink.ihx` produces an Intel HEX image. All five
platforms have C, Pascal, Modula-2, BASIC, Fortran and Occam profiles in the
candidate Wasm catalog. Small-part flash/RAM limits and integer-only fixtures
are explicit. The [8051/STC plan](doc/I51-PLAN.md) retains earlier SDCC
black-box comparisons and their source boundaries.

| Platform | Part | Core |
| --- | --- | --- |
| `stc12` | STC12C5A60S2 | 1T |
| `stc15` | STC15F2K60S2 | 1T |
| `stc15w` | STC15W408AS | 1T |
| `stc89` | STC89C52RC | 12T |
| `mcs51` | Generic 8052 with 32 KB external RAM | 12T |

- **Backend** (`mach/i51`): native code with a held top of stack, register
  allocation, register arguments, leaf locals in internal RAM and frameless
  leaf procedures. The current Occam work preserves live EM arguments across
  calls and snapshots the hardware return stack across process switches;
  [controlled CPU checks](doc/OCCAM-I51-2026-12-01.md) record those repairs.
- **Part data** (`mach/i51/parts`): SFRs, bits, vectors and memory sizes per
  part, extracted from manufacturer datasheets.
- **Interrupts and SFR access** from C through the part headers.
- **Assembly**: ACK's own `i51` assembler and linker, plus converters for
  existing sources. `scripts/asm51toack.py` handles Intel ASM51 / Keil A51 /
  ASEM-51 syntax (macros, `REPT`/`IRP`/`IRPC`, conditionals, relocatable
  modules); `scripts/sdas2ack.py` handles sdas8051 syntax. Reference-byte
  fixture gates and the [macro review](doc/PR79-REVIEW-2026-12-01.md) describe
  their measured scope and concrete edge cases.
- **Keil C51 input** (M5.3): stc-compiler's `keil2ack` maps Keil `sbit`,
  `sfr`, `bit`, memory-space keywords, `_at_`, `interrupt N` and
  `<intrins.h>` onto ACK's part convention. The external integration report in
  [PR #88](https://github.com/CrispStrobe/ack/pull/88) records 500 ACK and 540
  SDCC compile successes among 597 Keil projects. Those historical benchmark
  counts have not been rerun for this combined Wasm compiler.
- **Tooling**: Intel HEX output, line labels for source-level debugging
  (`-Gline`), a register-clobber check, a differential fuzzer against SDCC and
  test suites run on an 8051 emulator.
- **Current qualification**: the shared Wasm pipeline includes all five
  destinations. The merged [binary32 work](https://github.com/CrispStrobe/ack/pull/82)
  uses four-byte float/double/long-double, with explicit flush-to-zero and
  capacity limits. The [integration review](doc/PR82-INTEGRATION-REVIEW-2026-12-01.md)
  repairs subnormal comparisons and checks native/Wasm assembly placement;
  it does not claim complete IEEE conformance.
- **Browser compatibility API**: the merged i51/Z80 single-source interface
  and demo use the canonical package through thin adapters. They cover
  `stc12`, `stc15`, `stc15w`, `stc89`, `mcs51` and `z80bench`, return Intel HEX
  or raw Z80 images, and retain the stc-compiler response format. The shared
  gate requires 114 positive native-byte comparisons and 46 API controls per
  host; see [WASM-I51.md](doc/WASM-I51.md) for the measured revision and limits.
- **External integration**: stc-compiler emits the spec-004 `space` field and
  emu8051-stc selects iram/sfr/xram for the scheduler addresses. The full
  debug-symbol test now passes 22/22 with the current ACK staging tree; the
  remaining spec-004 prose and optional ucsim-stc parity are external.
  M5.3 Keil input is implemented above.
- **Still open**: broader browser/mobile coverage.

### Clean-room policy

Everything in the 8051/STC route is written from public specifications, not
from other toolchains' code:

- No source code, headers, libraries or startup files of SDCC, Keil C51/A51 or
  any other 8051 compiler or assembler are copied, adapted or used as input.
  Accepting a tool's documented assembly syntax is not the same as using its
  implementation.
- SDCC, ASEM-51 and sdas8051 are used only as black boxes: their output bytes,
  sizes and cycle counts are references in tests.
- Part data comes from manufacturer datasheets, each value with a page
  reference.
- Test fixtures are our own or third-party code under permissive licenses,
  with license files kept next to them.

## WebAssembly compiler

The Wasm package hosts ACK's real compiler stages through the existing driver.
Its canonical JavaScript API selects a target and language, accepts multiple
source files and returns target artifacts and diagnostics. Compiler workers
have bounded requests, deadlines and cancellation. The editor supports target
selection, actual artifact downloads and verified offline installation.

The i51/Z80 compatibility entry points (`ack-i51.mjs`, `i51-worker.mjs` and
`i51.html`) share that package, manifest and compiler stages. The old
`scripts/build-wasm-i51.py` command delegates to the canonical builder. Its
single-source contract and typed defines are described in
[WASM-I51.md](doc/WASM-I51.md); canonical requests also support multiple files.

Current source `51c3e61b` preserves all 148 language/platform pairs and their
592 native/hosted comparisons. The [DOS386 continuation](doc/WASM-DOS386-MATRIX-2026-12-03.md)
adds strict execution of the existing 28 protected-mode cells to the 24 DOS86
cells, taking each full host to 460 checked executions and 132 explicit exclusions. Browser-produced DOS
artifacts run in native DOSBox-X. The complete three-engine editor, embedding,
CP/M worker and offline gates and actual library regeneration pass. Full
package/original-artifact audits pass. Portable retained replay passes; PR #126
is delivered at `ea20570b4`; the preceding DOS86 delivery is verified at `5c3d21e9`.

The verified predecessor `8ae423cd` package contains 148 language/platform pairs. Two
independent fixtures at `-O0` and `-O1` pass **592 native/hosted byte comparisons
in each of Node, Chromium, Firefox and WebKit**. Each host has 408 checked target
executions and 184 explicitly unexecuted cells. The three desktop engines also
pass the editor, repaired embedding fixture, CP/M worker and cold-offline gates.
The [current verification record](doc/WASM-DELIVERY-2026-12-02.md) binds these
results and the complete EM-library regeneration audit to that predecessor.
Its macOS gate has passed, and #108's subsequent delivery at `4ce1a9b1` is
complete. The [combined #121 continuation](doc/WASM-ARCHIVE-ORDER-2026-12-02.md)
now has its own 69-step WASM pass, independent package and regeneration audit,
and fresh local smoke at `4824d11e`. All applicable native gates passed before
integration at `d2da1324`. The subsequently merged #122 creates a new compiler
boundary at `4c9ee7a2`, whose applicable qualification gates and artifact audits
are now complete, including Intel macOS. PR #123 integration and guarded
default alignment completed at observed delivery checkpoint `4d6f67e0`. The earlier
[`4d9cb494` package](doc/WASM-COMPLETION-2026-12-01.md#verified-complete-package-4d9cb494)
and the older
[138-pair receipt](doc/WASM-COMPLETION-2026-12-01.md#clean-intermediate-package-8f173afe)
retain their own scope.

The separate 8080 application worker runs emitted CP/M programs from six
languages with buffered binary console I/O, ephemeral files, instruction and
output limits, deadlines and cancellation. The editor's Run action uses this
worker. Other targets require their own machine/runtime environment.

[WASM.md](doc/WASM.md) defines the public API and build commands. The
[delivery record](doc/WASM-DELIVERY-2026-12-02.md) tracks the combined
Node/Chromium/Firefox/WebKit matrix, editor, CP/M, offline and CI gates.
Mobile/webview qualification and a WebAssembly application-output backend
remain separate roadmap work.

## Repairs and added support

- **Language/runtime restoration** — both Algol data models, compact/full EM
  Occam, real Occam adapters on every maintained target and constrained Fortran
  profiles. [Completion report](doc/WASM-COMPLETION-2026-12-01.md).
- **ABI and backend correctness** — Modula-2 I/O counts and return widths,
  8080 range/trap semantics, PowerPC narrow stores, VideoCore block copies,
  8051 call preservation and process-stack handling. Each repair has controlled
  evidence linked from the completion report.
- **C numbers and libraries** — exact-rational decimal literals, binary32/
  binary64 rounding, IEEE constants and signed zero, streamed integer
  `printf`/`scanf`, and scoped library additions. See
  [numeric and host repairs](doc/REPAIRS-2026-11-29.md),
  [IEEE qualification](doc/IEEE-CONSTANTS-2026-11-30.md),
  [integer scanner](doc/SCANF-INTEGER-FIELDS-2026-11-30.md) and
  [integer formatter](doc/INTEGER-PRINTF-2026-11-30.md).
- **Native tooling** — checked temporary-file creation, bounded subprocess and
  filesystem failures, retained diagnostics, artifact hashes and explicit
  wrong-expectation controls. [Host requirements](doc/HOST-TEMPFILES.md).
- **Packages** — CI-built Linux archives and Windows installers with
  source-identity manifests and SHA-256 checksums. Ordinary pushes do not
  publish a versioned release or move a shared `dev` tag.
  [Release guide](doc/RELEASING.md).

## Known limits

- **Language dialects:** C is ANSI-era with selected extensions; it is not a
  complete C99/C11/POSIX or Unicode implementation. Pascal's
  [PR #69](https://github.com/CrispStrobe/ack/pull/69) records ISO 7185 Level 0/1
  suite results on i386/m68k; it remains a historical ACK dialect. Modula-2, BASIC,
  Fortran, Occam and Algol preserve historical dialect and runtime constraints.
  ACK BASIC does not promise GW-BASIC or BBC BASIC compatibility.
- **C runtime:** `wchar_t` remains byte-sized; wide literals do not decode
  Unicode. C11 atomics/alignment and arbitrary 16-bit-target capacity are out
  of scope for incremental work. Nonfinite constant casts to integers are
  diagnosed rather than silently converted.
- **Numeric scope:** `powl` uses double precision; floating formatted I/O keeps
  separate precision limits. CP/M floating execution is outside the measured
  profile. Full IEEE behavior and every language's floating operations need
  their own gates, especially on 16-bit and small MCU destinations.
- **Pascal targets:** the PDP-11 route rejects some special floating-point
  values and several 16-bit targets hit capacity limits. The maintained
  VideoCore IV Pascal/Modula-2 fixtures now link and their runtime helpers have
  [focused instruction checks](doc/VC4-RUNTIME-2026-11-30.md); broader GPU
  application execution and physical hardware remain unqualified.
- **8051/STC:** floating point is binary32 only; denormals are flushed and
  `%e`/`%f`/`%g` require `-fp` plus enough xdata. The i51/Z80 compatibility
  adapter accepts one source and returns a compiled artifact. The canonical
  compiler API supports multiple files; CP/M has a separate execution worker.
- **Platform services:** clock, files, console readiness, EOF and terminal
  modes vary by target. Read the capability profile before depending on them.
  Real failure is reported when the required service is unavailable.
- **Qualification:** fixed fixtures establish those measured paths. Compile,
  link, CPU-model execution, OS execution and physical hardware results are
  distinct. The complete `4d9cb494` qualification and the combined `8ae423cd`
  audit retain separate source/package identities. The current delivery record
  separates completed #108 delivery from #121's combined-source qualification
  and integration gates.
- **Browsers and hosts:** desktop engines are tested separately. Mobile and
  embedded webviews, Windows installer execution and macOS package relocation
  remain open qualification work.

## Project status

The delivery of qualified implementation `4c9ee7a2` is complete, including the
runtime archive repair in
[PR #121](https://github.com/CrispStrobe/ack/pull/121) and the shared C initializer
change in [PR #122](https://github.com/CrispStrobe/ack/pull/122). Ordinary WASM CI now checks archive
ordering and the release-package smoke suite before integration. All applicable
qualification gates for the combined implementation and independent artifact
audits have passed. Documentation PR #123 and guarded default alignment are
recorded at delivery checkpoint `4d6f67e0`. Predecessor results and the
published `4c9ee7a2` package retain their original source identities.
The [DOS386 continuation](doc/WASM-DOS386-MATRIX-2026-12-03.md) passes all
applicable CI and the independent original-artifact audit at `51c3e61b`,
including all 24 DOS86 and 28 DOS386 cells. Full matrices record 460 checked
executions and 132 explicit exclusions per host. The preceding external
PR #125 merge and both remote refs were verified at `5c3d21e9`.
PR #126 is delivered at `ea20570b4`. Current work in [PLAN.md](PLAN.md) is the
bounded [MINIX68K C pilot](doc/WASM-REMAINING-EXECUTION-PLAN.md).
Subsequent work broadens runtime and link qualification beyond the
fixed fixtures, continues reducing corpus failures, and tracks the remaining
spec-004 prose/ucsim-stc parity with the external debug-symbol work.

## Contributing

Include a minimized reproducer, exact language/target/optimization settings,
expected and observed behavior, and a regression oracle. Record source
acceptance, linking, execution and observed output separately. Third-party
corpus findings should be linked with license information; do not copy sources
unless their license permits it.

## License

ACK originated at the Vrije Universiteit, Amsterdam and has many contributors,
including the [upstream project](https://github.com/davidgiven/ack). This fork
retains upstream copyright and attribution. See [Copyright](Copyright) for the
BSD-style license and the preserved historical [README](README) for the
original introduction.
