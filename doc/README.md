# ACK documentation

[First program](../README.md#run-your-first-program) ·
[Tools & CLI reference](TOOLS.md) ·
[Architecture](ARCHITECTURE.md) ·
[Target support](TARGET-SUPPORT.md) ·
[Language references](#language-references) ·
[Manuals and papers](INDEX.md)

## Start here

| Task | Guide |
| --- | --- |
| Install an SDK or build from source | [Extracted SDK](WORKFLOWS.md#use-an-extracted-sdk), [Linux](WORKFLOWS.md#build-on-linux), [macOS](WORKFLOWS.md#build-on-macos) |
| Look up CLI flags, tools, and build variables | [Tools, CLI, and build reference](TOOLS.md) |
| Understand the codebase and compiler pipeline | [Architecture and codebase guide](ARCHITECTURE.md) |
| Compile multi-file projects, libraries, or inspect EM | [Multi-file builds](WORKFLOWS.md#multi-file-compilation-and-static-libraries) and [EM inspection](WORKFLOWS.md#inspect-and-execute-em) |
| Pick a machine and run the output | [Target and runner examples](WORKFLOWS.md#choose-a-target-and-runner) and [emulator coverage](TARGET-SUPPORT.md#emulators-and-circuits) |
| Embed ACK in a browser or Node application | [Wasm compiler](WASM.md), [EM runner](WASM.md#run-an-external-em-program) and [CP/M runner](WASM.md#run-a-compiled-cpm-application) |
| Connect another language frontend | [External EM](EXTERNAL-EM.md) and [target data models](TARGET-DATA-MODELS.md) |
| Change a backend or run sanitizer/warning checks | [Backend guide](MCG-BACKEND-GUIDE.md), [sanitizers & strict warnings](WORKFLOWS.md#develop-with-sanitizers-and-strict-warnings), and [random C tests](../tests/random-c/README.md) |
| Test a change or verify a release | [Contributing](../CONTRIBUTING.md), [CI options](CI-ON-DEMAND.md) and [release guide](RELEASING.md) |

## Targets and execution

A **host** runs the compiler. A **target** determines the generated
format, startup code and libraries. A **runner** loads that format and
provides the machine or operating-system services the program expects.
For example, the Wasm compiler can produce a MINIX executable in Firefox.
The [MINIX tests](audit/2026-12-26/minix68k/README.md) then run it in a
native 68000 emulator.

- **EM** · Compare [full and compact interpreters](EXTERNAL-EM.md#full-interpreter-and-compact-emvm),
  [integer operations](../tests/wide-integers/README.md) and
  [loop optimizations](EGO-WORD-RECURRENCES.md).
- **DOS and CP/M** · Choose [CP/M-80](../plat/cpm/README),
  [16-bit DOS](WASM-DOS-MATRIX-2026-12-03.md) or
  [protected-mode DOS](../plat/msdos386/README). See the
  [x87 execution checks](WASM-DOS386-LOADER-QUALIFICATION.md#floating-point-execution)
  for floating-point programs.
  The [PC/XT target](../plat/pc86/README) builds a boot image.
- **Linux** · Platform notes cover [i386](../plat/linux386/README),
  [m68k](../plat/linux68k/README), [MIPS](../plat/linuxmips/README)
  and [PowerPC](../plat/linuxppc/README).
- **Boards** · See [Cortex-M](WORKFLOWS.md#compare-cortex-m-firmware-in-qemu-and-labwired),
  [RP2040](../NOTES-RP2040.md), [8051/STC](WORKFLOWS.md#flash-an-stc-part)
  and [ATmega328P](../plat/atmega328p/README.md). The old
  [`rpi` target](../plat/rpi/README) generates VideoCore IV GPU code.

## Language references

| Frontend | Where to start | What to check |
| --- | --- | --- |
| C | [ANSI C manual](ansi_C.doc), [reference](crefman.doc) | [Type widths](TARGET-DATA-MODELS.md), [integer I/O](../tests/inttypes/README.md) and target library coverage |
| Pascal | [Dialect guide](PASCAL-DIALECT.md), [manuals](pascal) | Default extensions and strict mode with `-Rpc-s` |
| Modula-2 | [Reference](m2ref.doc), [EM example](WORKFLOWS.md#inspect-and-execute-em) | Module search paths and target libraries |
| ACK BASIC | [Dialect guide](BASIC-DIALECT.md), [manual](basic.doc), [examples](../lang/basic/test) | Line numbers, type suffixes and numeric conversions |
| Fortran 77 | [Frontend and runtime](../lang/fortran) | Translation through C and target-specific I/O |
| Occam 1 | [Frontend and runtime](../lang/occam) | Channels and clock support on the selected platform |
| Algol 68S | [Source notes](../lang/a68s/README), [MINIX software arithmetic](MINIX68K-ALGOL-BINARY64-PREFLIGHT.md) | EM24 or EM44 compiler model and guest floating-point support |

## Architecture and tools

The principal route is source frontend → EM → optimization → machine code
generation → assembly/linking with a platform's language/runtime libraries.
The native `ack` driver orchestrates those stages. A processor backend lives
under `mach/`; a platform also supplies descriptions, runtime/startup code,
headers, libraries, and output-format rules under `plat/`.

- [ACK overview](ack.doc) and [toolkit](toolkit.doc).
- [EM introduction](em/intro.nr), [machine model](em/mach.nr),
  [instruction descriptions](em/descr.nr), and [traps](em/traps.nr).
- [External frontend contract scope](SHARED-TOOLCHAIN-ROADMAP.md#em01),
  [frontend stage rules](../lib/descr/fe), [driver options](../util/ack/ack.1.X),
  [EM assembler formats](../util/ass/em_ass.6) and
  [C emitter API](../modules/src/em_code/em_code.3X).
- [Code generator](cg.doc), [new code generator](ncg.doc),
  [peephole optimizer](peep.doc), and [optimizer documentation](ego).
- [Assembler and runtime manual pages](../man).
- [Historical EM interpreter notes](int/README), [restoration receipt](WASM-COMPLETION-2026-12-01.md) and [current runtime families](EXTERNAL-EM.md#full-interpreter-and-compact-emvm): full EM22/24/44, public EM22/EM44 execution, compact EMVM and compiler hosting retain distinct contracts.

## Compare compiler hosts

The [reproducibility guide](HOST-REPRODUCIBILITY.md) explains how to
compare generated bytes and program results using the same libraries.
The [host-width checks](HOST-WIDTHS.md) test how a compiler represents
file offsets, labels and pointers. The [archive guide](ARCHIVE-COMPATIBILITY.md)
describes the on-disk format. See the [native](audit/2026-12-12/host-native.json)
and [Linux and Wasm](audit/2026-12-12/host-main.json) reports for measured
comparisons.

## Active planning entry points

[PLAN.md](../PLAN.md) lists actionable work. [HISTORY.md](../HISTORY.md)
records completed changes and test evidence. The
[shared roadmap](SHARED-TOOLCHAIN-ROADMAP.md) covers dependencies between
ACK, Cowgol and CrispBASIC. The [host portability](HOST-PORTABILITY-PLAN.md),
[Brickwright](BRICKWRIGHT-PLAN.md) and [8051/STC](I51-PLAN.md) plans
give the background for those tasks.

## Qualification and engineering records

The tables below link to specific test runs and implementation notes.
For current instructions use the guides above. Each dated report describes
the compiler revision, runtime and examples tested at the time.

<details>
<summary>Browse implementation notes and historical test reports</summary>


| Document | Purpose |
| --- | --- |
| [Shared ACK/Cowgol/CrispBASIC roadmap](SHARED-TOOLCHAIN-ROADMAP.md) | Canonical SC01–SC08, EM01–EM06 and W64-1–W64-4; merged/candidate checkpoint, integrated EM44/full-runtime/six-desktop delivery, exact64 versus wide-address/native64 gates and conditional platform selection |
| [Reconciled EM64 qualification](EM64-QUALIFICATION-2026-12-04.md) | December 2026 SC01/W64/i51 composition, expected core-dump validation, native/Node/three-browser qualification and delivery status |
| [Exact integer boundary audit](W64-INTEGER-BOUNDARIES-2026-12-03.md) | C constant diagnostics, existing i386/m68020 long-long repairs, independent boundary oracles and source-bound qualification |
| [Wide EM transport and language inventory](W64-EM-TRANSPORT-2026-12-03.md) | Exact typed-constant transport, measured full-EM refusals and current non-C integer mappings |
| [DOS86 matrix execution](WASM-DOS-MATRIX-2026-12-03.md) | Strict guest-status/output adapter, source-bound local and CI qualification, retained bytes and integration gates |
| [DOS386 matrix execution](WASM-DOS386-MATRIX-2026-12-03.md) | Full native/Node/three-browser qualification, checked DPMI/guest results, independent artifacts, preserved local failures and delivery |
| [DOS386 matrix plan](WASM-DOS386-MATRIX-PLAN.md) | Separate protected-mode scope and gates for the existing 28 cells |
| [Remaining execution plan](WASM-REMAINING-EXECUTION-PLAN.md) | The five remaining targets and a bounded MINIX68K C pilot with explicit loader/startup/message requirements |
| [Bounded MINIX68K C pilot](WASM-MINIX68K-PILOT-2026-12-03.md) | Native 68000 loader, startup and message ABI, two C fixtures, optimization traces and execution controls |
| [Wasm delivery — 2 December](WASM-DELIVERY-2026-12-02.md) | Completed #108 delivery/default alignment; fresh combined-source qualification after #112, #110 and #111 |
| [Wasm completion history](WASM-COMPLETION-2026-12-01.md) | Restored language/runtime routes and earlier source-bound 148-pair qualification; current delivery is tracked above |
| [EM library reproducibility](WASM-EM-LIBRARIES-2026-12-01.md) | Source metadata and archive-padding repairs, original failures and permanent regeneration gate |
| [EM rebuild process cleanup](WASM-REBUILD-PROCESS-CLEANUP-2026-12-01.md) | Reproduced surviving-process defect, stable failure capture, independent process controls and delivery dependencies |
| [Earlier target expansion](WASM-TARGETS-2026-11-30.md) | Historical target inventory and initial matrix; retains its original source boundary |
| [Wasm compiler](WASM.md) | Multi-language/target package: existing ACK driver, worker API, source selection, resource budgets and build commands |
| [Declared target data models](TARGET-DATA-MODELS.md) | Generated EM word/pointer and default C size/alignment reference; versioned package metadata and source/descriptor checks |
| [8051 assembler front end](I51-ASM.md) | `scripts/i51asm`: ASM51, sdas8051 and ACK syntaxes to Intel HEX/binary, listing and map |
| [8051/Z80 compatibility API](WASM-I51.md) | Existing single-source response format backed by the canonical compiler, bounded defines and shared qualification |
| [CP/M worker execution](WASM-CPM-RUNNER-2026-11-30.md) | Bounded local execution of emitted 8080 programs, raw console/files API, editor Run action and source-bound qualification |
| [Offline compiler continuation](WASM-OFFLINE-2026-11-30.md) | Verified package caching, cold browser startup, update lifecycle, concurrent-branch review and live qualification status |
| [Wasm language expansion](WASM-LANGUAGES-2026-11-30.md) | Pascal, Modula-2 and BASIC qualification, CP/M and source-identity repairs, and browser embedding |
| [Wasm qualification](WASM-2026-11-30.md) | Revision-bound packages and worker/CP/M checks, the full native matrix, integrated Wasm qualification, and SDK/archive regressions |
| [2026-11-29 audit](AUDIT-2026-11-29.md) | Fork delta, verified defects, repairs, evidence, outstanding gaps |
| [Numerical and host follow-up](REPAIRS-2026-11-29.md) | Completed decimal and host repairs, concurrent PR review, and six passing qualification workflows |
| [IEEE constants and signed zero](IEEE-CONSTANTS-2026-11-30.md) | Explicit special values, static initializers, byte emission, scoped C runtime comparisons, and exact qualification |
| [Integer scanner repair](SCANF-INTEGER-FIELDS-2026-11-30.md) | Streaming integer fields, width/count/unread-input regressions, native and target comparisons, and verified packages |
| [Integer printf repair](INTEGER-PRINTF-2026-11-30.md) | Streamed precision and signed minima, exact output/count controls, six passing workflows, and verified packages |
| [Follow-up validation data](audit/2026-11-29/followup-validation.json) | Exact source identities, workflows, coverage, verified package hashes, and remaining limits |
| [Linux relocation receipt](audit/2026-11-29/followup-relocation.json) | All 32 link results, 16 Linux executions, runner/binary hashes, and staging restoration |
| [Packages and releases](RELEASING.md) | Actual Wasm releases versus temporary native CI artifacts; planned SDK/runner/application releases, six host cells, installation/relocation, signing and verification gates |
| [Brickwright plan](BRICKWRIGHT-PLAN.md) | Existing DOS/CP/M integration, compiler pin, compile/runtime evidence |
| [Numeric regression notes](../tests/cuf64/README.md) | Conversion boundaries, exact decimal input, IEEE constants, signed zero, and supported rounding contract |
| [Compiler diagnostics](HOST-DIAGNOSTICS.md) | GCC and Clang warning checks, static analysis and the missing-initializer regression |
| [Compiler host widths](HOST-WIDTHS.md) | Reproduce the label, object field, archive offset and symbol display checks on LP64, LLP64 and wasm32 |
| [Portability plan](HOST-PORTABILITY-PLAN.md) | Track field-level checks separately from comparisons of generated code and program results |
| [Host temporary files](HOST-TEMPFILES.md) | Runtime directory selection, bounded failures, scratch-stream ownership and cleanup |
| [External EM ingress](EXTERNAL-EM.md) | Delivered native/Wasm EM22/EM44 producer contract and full runner; native/Wasm compilation to PC86 boot images with execution qualification using the native emulator, model/runtime boundaries, compact EMVM and planned versioned native/Wasm delivery |
| [Linux POSIX headers](POSIX-HEADERS-2026-12-01.md) | `termios.h`/`dirent.h` support, and why `sys/mman.h` needs per-architecture stubs |
| [Wide-character ABI](WCHAR-ABI.md) | Why `wchar_t` remains byte-sized and what a 4-byte ABI project would require |
| [Writing an mcg backend](MCG-BACKEND-GUIDE.md) | Pipeline, table syntax, register classes, frame-layout hooks, helper calls, adding relocation kinds and a new-backend checklist |
| [Thumb/Cortex-M feasibility](THUMB-FEASIBILITY.md) | ARMv6-M subset measured with binutils, EM44 choice, relocations, output format, helpers, qemu/rp2040js runners and the skeleton's status |


</details>

## Research and change discipline

The companion [ANSI C corpus](https://github.com/CrispStrobe/ansi-c-corpus) and
[Pascal/BASIC corpus](https://github.com/CrispStrobe/pascal-basic-corpus) supply
revision-bound research inputs; access may be restricted. Their reports keep
object acceptance, linking, execution and observable correctness separate.
Minimized, licensed reproductions belong in ACK's regression suites; bulk
research collections can remain in companion projects.

Keep historical evidence immutable. Update current documentation when a fix
changes a capability, and attach the compiler/runtime revisions and commands
that support the updated statement.
