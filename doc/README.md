# ACK documentation

The modern fork entry points below complement the historical manuals. Many
`.doc`, `.nr`, and man-page files in this tree are roff sources, not Microsoft
Word files. They describe important implementation details and historical
interfaces, but do not establish current runtime qualification.

## Start here

| I want to | Read |
| --- | --- |
| Run C, Pascal and Modula-2 with the same EM44 interpreter | [Inspect and execute EM](WORKFLOWS.md#inspect-and-execute-em) |
| Check target support and emulator fidelity | [Targets and emulators](TARGET-SUPPORT.md) |
| Compare full EM overflow checks with compact EMVM arithmetic | [Loop optimization and multiplication profiles](EGO-WORD-RECURRENCES.md) |
| Find any document, with its status | [Documentation index](INDEX.md) |
| Understand the pipeline and where each stage lives | [Architecture](ARCHITECTURE.md) |
| Build ACK and compile a first program | [Native and browser workflows](WORKFLOWS.md) |
| Use the browser compiler or run an artifact in a worker | [WebAssembly package and APIs](WASM.md) |
| Link EM produced by another frontend | [External EM](EXTERNAL-EM.md) |
| Install or publish an ACK release | [Package and release workflows](RELEASING.md) |

## Compare compiler hosts

The [field and archive checks](HOST-WIDTHS.md) isolate how the compiler
host represents file positions, pointers and labels. The
[extended CI run](https://github.com/CrispStrobe/ack/actions/runs/48951101656)
covered Linux x86-64, macOS on both architectures, Windows x64 and wasm32.
All five jobs produced identical bytes for the 82-byte field fixture.

The [cross-host test guide](HOST-REPRODUCIBILITY.md)
covers a separate question. Given the same libraries, do the compilers
produce identical EM, objects and images, and do those images run alike?
The [Linux and Wasm replay](https://github.com/CrispStrobe/ack/blob/4ce0db0fb0eceb01fcdc155b9424649545642db2/doc/audit/2026-12-12/host-main.json)
at `31994b83` matched 612 file comparisons and 156 program runs across
three multiplication examples in C, Pascal and Modula-2. Linux tested
EM44 and CP/M at levels 0–4. Node, Chromium, Firefox and WebKit compiled
at levels 0 and 1.

The [native PR comparison](../HISTORY.md#2026-12-12--native-compiler-comparisons)
also covered Apple Silicon and Intel Macs on both targets and Windows x64
on EM44. Across the four jobs, 1,698 byte comparisons and 441 reruns
passed. The [per-host results](audit/2026-12-12/host-native.json) include
the Linux reference in those totals and identify each downloaded archive.

## Qualification and engineering records

| Document | Purpose |
| --- | --- |
| [Project README](../README.md) | Build, native CLI, language/platform limits, test commands |
| [Development plan](../PLAN.md) | Forward scope, current baseline and scoped open tasks |
| [Delivery history](../HISTORY.md) | Completed work, source-bound evidence and closed task IDs |
| [Shared ACK/Cowgol/CrispBASIC roadmap](SHARED-TOOLCHAIN-ROADMAP.md) | Canonical SC01–SC08, EM01–EM06 and W64-1–W64-4; merged/candidate checkpoint, integrated EM44/full-runtime/six-desktop delivery, exact64 versus wide-address/native64 gates and conditional platform selection |
| [Reconciled EM64 qualification](EM64-QUALIFICATION-2026-12-04.md) | Current SC01/W64/i51 composition, expected core-dump validation, native/Node/three-browser qualification and delivery status |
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

## Active planning entry points

The [shared roadmap](SHARED-TOOLCHAIN-ROADMAP.md) is the canonical cross-project
scope; [PLAN.md](../PLAN.md) maps it into ACK's current tasks, and
[HISTORY.md](../HISTORY.md) records completed work and evidence. The
specialized active plans are [compiler diagnostics and host portability](HOST-PORTABILITY-PLAN.md),
[Brickwright](BRICKWRIGHT-PLAN.md), [i51/STC](I51-PLAN.md),
[DOS86](WASM-DOS-MATRIX-PLAN.md), [DOS386](WASM-DOS386-MATRIX-PLAN.md) and
[remaining target execution](WASM-REMAINING-EXECUTION-PLAN.md). Their current
addenda preserve earlier receipts and unfinished work. Historical audit and
completion files remain source-bound evidence, not parallel current roadmaps.


The [4 December checkpoint](SHARED-TOOLCHAIN-ROADMAP.md#current-implementation-checkpoint--4-december-2026)
records merged external EM22/EM44 routes and the reconciled SC01/W64 candidates,
including exact64 constants/comparisons, unsigned arithmetic and the i51
volatile/setjmp repair preserved with newer main #152/#153. The
[EM64 continuation](EM64-QUALIFICATION-2026-12-04.md) records the test-contract
repair, actual qualification and integration status. Earlier successful or
failed runs retain their own source identities. Public PC86 and MS-DOS
compilation still uses native runners for execution qualification.

The [integrated delivery milestone](SHARED-TOOLCHAIN-ROADMAP.md#integrated-em44-and-desktop-delivery)
coordinates complete consumer pipelines, a shared full native/Wasm interpreter,
budgets/debugging and durable desktop releases. A compiler host, emitted ISA/OS,
EM profile and execution/release receipt are separate dimensions. Historical
Darwin, PDP, MINIX and VideoCore work remains independently scoped.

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

## Language references

| Language | Reference | Qualification caution |
| --- | --- | --- |
| C | [ANSI C](ansi_C.doc), [C reference](crefman.doc) | Selected extensions; no full C99/POSIX claim |
| Pascal | [Dialect & gaps](PASCAL-DIALECT.md), [reference](pcref.doc), [detailed manuals](pascal) | Default mode enables Turbo/FPC extensions; `-Rpc-s` enforces 100% strict ISO 7185 Level 0 + 1 |
| Modula-2 | [Reference](m2ref.doc) | Module/library availability is part of each target profile |
| ACK BASIC | [Dialect & gaps](BASIC-DIALECT.md), [BASIC manual](basic.doc), [regression sources](../lang/basic/test) | Line-numbered MS/GW-BASIC + ANSI/DEC/QBasic extensions; compiled natively via EM |
| Fortran 77 | [Current restoration](WASM-COMPLETION-2026-12-01.md) | f2c route; constrained targets use measured integer profiles |
| Occam 1 | [Runtime profiles](WASM-COMPLETION-2026-12-01.md) | Platform channels, files and clocks have explicit contracts |
| Algol 68S | [Historical source notes](../lang/a68s/README), [restored models](WASM-COMPLETION-2026-12-01.md) | 2/4 and 4/4 models; no supplied 2/2 implementation |

## Targets and execution

- [All platform sources](../plat) and [all machine backends](../mach).
- [CP/M](../plat/cpm/README), [8086 PC](../plat/pc86/README),
  [32-bit DOS](../plat/msdos386/README).
- [Linux i386](../plat/linux386/README), [Linux m68k](../plat/linux68k/README),
  [Linux MIPS](../plat/linuxmips/README), [Linux PowerPC](../plat/linuxppc/README).
- [Raspberry Pi GPU target](../plat/rpi/README): this is not an RP2040 port.

A target entry can be inherited source, buildable, compile-qualified, or
execution-qualified for particular fixtures. Consult the audit and exact
workflow receipts before selecting a route for production use. The [capability catalog](../wasm/targets.json) records the current compiler profiles and explicit exclusions; execution evidence remains separately linked.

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
