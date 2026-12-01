# WebAssembly language and runtime restoration — 30 November 2026

## Current scope and delivery

This continuation extends the all-target package from 78 to **127 advertised
language/platform pairs**, with two fixtures at each of `-O0` and `-O1`:
**508 required compilation and native/hosted byte-comparison cells per host**.
The candidate is tracked in [PR #68](https://github.com/CrispStrobe/ack/pull/68),
on `work/wasm-language-gaps-20261130`. Implementation is saved incrementally;
final combined package qualification and green-only integration remain in
progress. The component receipts below are not a substitute for that gate.

| Target group | Languages in the candidate | Measured scope |
| --- | --- | --- |
| All 22 configured targets | C, Pascal, Modula-2, ACK BASIC, Fortran | Two maintained fixtures per advertised profile and both optimization levels; execution requires its own recorded runner |
| `linux386`, `linux68k`, `linuxmips`, `linuxppc` | The five languages above, plus Occam | Restored Occam compiler, original coroutine implementation, Linux channel/console adapter |
| `linux386`, `linux68k`, `linuxmips`, `linuxppc`, `em44` | Also Algol 68S | Real source bootstrap and installed-driver execution of both source suffixes, positive programs and wrong-oracle controls |
| `osx386`, `osxppc`, `msdos386` | Also Algol 68S | Real final-artifact links; no target-OS execution claim |
| `osx386`, `osxppc`, `minix68k` | Also Occam | Actual syscall adapters and 84 complete links; target OS execution remains unqualified |
| `em22`, `em44` | C, Pascal, Modula-2, ACK BASIC, Fortran, Occam | Full checked-interpreter load images; Occam native/Wasm execution includes files, channels and terminal controls. The EM44 Algol runtime now uses real stack frames and is separately execution-qualified. |
| `stc89`, `stc15w` | All five languages, `integer` profile | Self-checking arithmetic, arrays and control flow, with no ordinary console output; real flash and RAM limits retained |
| `mcs51`, `stc12`, `stc15`, `z80bench` | Ordinary profiles for the first four languages; Fortran `integer` profile | Full Fortran formatted I/O is outside this measured memory profile |
| `rpi` | All five languages | VideoCore IV scalar GPU image; linked helper/model evidence is separate from physical GPU execution |

The authoritative package declarations are in [targets.json](../wasm/targets.json).
`integer` describes the fixtures and resource scope, not a new language dialect
or a promise that every integer program fits. The editor uses those exact
checked fixtures for its Example action. The existing public API still uses
the native `ack` driver and CP/M as its default target. No replacement compiler
pipeline, relaxed image limit or successful placeholder runtime is introduced.

The editor downloads artifacts for all advertised targets. Its separate Run
worker executes CP/M applications. CPU emulators used by qualification run
outside the browser; this report does not imply new in-page execution engines
for Linux, EM, the STC parts or VideoCore.

## Reconciliation and preserved history

The starting all-target work and `PLAN.md` were inspected before implementation.
PR #63's current reconciliation head `445e667d9` is an ancestor of this candidate.
The original histories of the recent i51 trap-return (#65), backend (#66) and
debugging (#67) changes are included, together with main's merge objects.
Pascal PR #69 (`91a69aea0`) is merged into the candidate with its original
history; its grammar/type changes are rebuilt alongside the target-sized file
records and compact board buffers. Its title is not used as a language-wide
conformance claim for this package.

Main through `d8464c5bb` includes PR #70's sdas8051 conversion/relocations,
PR #72's ASM51 converter and PR #73's VideoCore patterns. The candidate reconciles
those original histories with its own helper fixes and retains both assembler
CI gates. PR #71's allocator is included through `f0de76324`; its last change
only merges main `ae31d3d0e`, with no new backend or board runtime changes.
PRs #74 (`b47175840`) and #75 (`44b2d8f69`) are inventoried as separate,
unmerged ASM51 extensions. The final delivery check must inspect main again.

Checkpoints are saved to the remote PR branch with verified Git tree identities.
The retained component receipts explicitly identify their own revision or
mixed-stage input boundaries. Final package receipts must identify one clean
combined source, native staging inventory, SDK, fixture hashes and package.

## VideoCore IV: Pascal and Modula-2

The missing trap, array, set and block helpers are implemented. Runtime and
backend fixes also cover stack-sized operations, range checks, prior signal
handler return values, PIC/static-link pointers, indirect calls, aggregate
load/store order, multiword duplication and rotates. These are actual
implementations, not empty symbols added to satisfy the linker.

The [VideoCore report](VC4-RUNTIME-2026-11-30.md) retains the original eight
missing-helper link failures and the restored results: eight ordinary Pascal
and Modula-2 fixture links, 56 existing core/bug/Modula-2 links, and 279
linked-instruction controls in a bounded scalar model. The model executes
emitted machine bytes at a nonzero load address and rejects unknown
instructions. It is not a GPU hardware emulator and does not qualify
peripherals, firmware loading or physical boards.

## Small STC parts: runtime footprint and real execution

The previous exclusions were reproduced before changing the runtimes. The
repairs reduce shared runtime overhead while preserving the behaviors exercised
by the regressions:

- Stream fixed diagnostics without pulling in the generic formatting machinery
  or allocating oversized stack buffers.
- Link C's static `atexit` table only when registration is used and allocate
  Modula-2 `CallAtEnd` storage when needed, retaining capacity, ordering and
  registration-during-exit behavior.
- Use the actual no-Unix-signals contract of the small STC runtime; avoid treating
  debug labels as readable program-memory strings.
- Remove unused BASIC compiler globals and use its real compact error mapping.
- Match Pascal's frontend `-B8` file record to the eight-byte runtime buffers;
  avoid deep string-output calls and split Boolean formatting into its own
  archive member.

The [small-board report](SMALL-BOARD-RUNTIMES-2026-11-30.md) records 72
positive/negative integer controls across four languages, two boards and both
optimization levels; eight Pascal output controls; nine diagnostic
configurations; and 48 target callback controls plus host checks. The canonical
sources live in [tests/smallboard-runtime](../tests/smallboard-runtime).
Successful board fixtures must emit exactly the platform's zero exit-status
byte. Deliberately wrong expectations must trigger the independently specified
language diagnostic and status, rather than also appearing successful.

The [PR #71 board qualification](I51-PR71-QUALIFICATION-2026-11-30.md)
rebuilds the runtimes with the allocator changes. Its larger Pascal console
fixture fits flash at 7,991/8,038 bytes, but fails the real RAM guard on these
256-byte parts. The old compact-console fixture also fails its stack check. The catalog
therefore uses the executed integer profile for all five languages. A fitting
hello program does not establish a general console profile. The earlier
9-byte/111-byte flash overruns remain historical measurements, not the current
reason to exclude broader Pascal console programs.

PR #71 used writable `stdout` and `open_memstream` for its peephole capture,
which cannot build against Emscripten's constant standard stream pointers.
The [portable emitter repair](I51-WASM-OUTPUT-2026-11-30.md) uses an explicit
growable output buffer. All 69 native/retained-backend/Wasm comparisons pass,
including a procedure larger than 32 KiB and real malformed-input diagnostics.
Its support-archive boundaries are recorded; it is a component qualification.

## Full EM Occam runtime

The [EM Occam report](OCCAM-EM-2026-11-30.md) records 44 native controls on each full EM model, 21 paired native/Wasm runtime controls per model and 19 frontend controls. The monitor implementation preserves exclusive creation, shared nonblocking flags, pipe EOF and terminal state. The compact EMVM remains separately scoped and is not advertised for Occam. The combined package matrix uses the full interpreter for both EM22 and EM44.

## Fortran: restored compiler and target libraries

The bundled fixed-form Fortran 77 frontend now participates in the modern
native build and the hosted package. It translates to ACK C, then follows the
normal driver/backend path. The original permissive AT&T/Bellcore notices are
retained in the sources, native installation and `Fortran-NOTICE.txt` in the
Wasm package. This work does not introduce a dependency on an external Fortran
compiler.

Frontend repairs include modern build declarations, true variadic output
functions (required by Wasm's strict function signatures), bounded formatting,
64-bit-host allocation alignment, EOF scanning, an external-function lifetime
bug, ordered INCLUDE search and exclusive temporary files without a fork-based
compile path. Successful native and Wasm frontend output is compared as exact
C bytes; rejected syntax and missing includes must fail normally within a
bounded worker.

The target libraries build for all 22 maintained platforms. Lazy Fortran I/O
initialization keeps the full unit tables available when needed without making
every integer-only program pay their RAM cost. Target-specific unsupported file
operations return real failures. Integer power handles negative exponents; EM
console `lseek` consumes the correct monitor arguments and returns ESPIPE or
EBADF instead of corrupting the stack or pretending to seek.

The combined package's first CP/M character tests exposed excessive unit and
FORMAT storage despite the earlier component results. The
[demand-storage repair](FORTRAN-STORAGE-2026-11-30.md) allocates eight-unit pages
without losing any of the 100 unit IDs and grows FORMAT instructions only when
needed. The repaired component suite passes all 138 runtime cells, alongside
allocation-failure, stable-address and wrong-oracle controls. The original
failures remain in the evidence.

The [native Fortran report](FORTRAN-NATIVE-2026-11-30.md) preserves the initial
42 integer artifact cells and 80 execution cells with exact component hashes.
The combined suite adds the independent integer-array fixture and deliberate
STOP controls. Historical numeric `STOP` writes a diagnostic but exits zero;
qualification checks the actual streams, not a fictitious nonzero status.

Runtime scope is explicit:

- All targets can use the measured integer profile. The smallest STC integer
  images are about 5 KiB at the component boundary, below their actual limits.
- CP/M has checked integer, character and internal-I/O cases. Large external
  formatted/list-input images exceed its usable memory; floating point remains
  outside the supported CP/M execution route.
- Linux exercises integer, character, formatted/list input, REAL/DOUBLE/COMPLEX
  calculations and file creation, rewind and deletion. Every selected target
  must pass its own current execution cells before broader runtime qualification
  is claimed.
- MIPS testing exposed an MCG type-selection defect: float-to-double promotion
  was lowered as conversion to a signed integer. The fix preserves the EM
  destination class. Independent IEEE bit oracles cover promotion/narrowing,
  return and store paths, rounding boundaries, subnormals, signed zero and
  integer limits. Further execution tests identified and repaired the FEF stack
  layout, low/high word order, EXT/INS field encoding, wide AND masks and the
  single-precision instruction selection. The final component route passes all
  18 Linux MIPS Fortran runtime cells; the combined package reruns them. The
  [MIPS report](MIPS-FORTRAN-RUNTIME-2026-11-30.md) retains the original failures,
  independent numerical/encoding controls and deliberately false expectations.

## Occam: real routes on four Linux targets

The restored `.ocm` frontend emits compact EM and uses the original stack-copy
coroutine runtime, with a Linux nonblocking console adapter replacing obsolete
sgtty/alarm handling. The supplied historical dialect supports the measured
`PAR`, channel, `ALT`, array and file routes; this is not a claim of Occam 2 or
occam-pi support. Historical `ALLOCATE`, `LOAD`, `PLACED` and `PORT` syntax is
still unimplemented.

Repairs include strict prototypes and variadic diagnostics, deterministic
32-bit constant folding, nonzero syntax-error status, string ownership,
explicit dynamic array bounds, immutable index descriptors, replicator counts
across signed wrap, `INT32_MIN` decimal output, copying file-name strings and
preservation of descriptor flags. Terminal RAW/TEXT controls use actual
pseudo-terminals in the regression suite.

The [Occam report](OCCAM-RESTORE-2026-11-30.md) and its clean component receipt
record 42 controls: 18 normal executions, four expected bounds/deadlock
failures, four pipe/descriptor cases, two terminal transitions and 14 rejected
sources. The package matrix uses hello and a nested PAR/ALT/channel fixture,
whose exact outputs are `ACK\n` and `100000\nABCD\n`. All four Linux targets now execute this suite. PPC and MIPS use their actual
terminal ABIs. MCG honors nonlocal register frames and consistent MIPS register
aliases. Linux m68k uses a compare-based range-check helper with trap/mask/stack
controls, avoiding QEMU's unsupported valid CMP2 instruction. Other target
coroutine/console runtimes remain unqualified and explicitly excluded.

## Historical Algol 68

The real Algol 68S compiler is restored: nine tailored Pascal modules, all five
paired initialization/relocation passes, and the original 119-member runtime.
The [portable bootstrap](A68-PORTABLE-BOOTSTRAP-2026-11-30.md) builds its compiler
image under the checked EM 4/4 interpreter without QEMU. The earlier
[native runtime restoration](A68-NATIVE-RUNTIME-RESTORATION-2026-11-30.md)
records actual Algol source execution, including 18 arithmetic, array,
recursive-procedure, string and binary64 checks and a deliberately wrong oracle.
Linux i386, m68k, MIPS and PowerPC now pass the shared transput component
controls, including READ/GET, PRINT/WRITE/PUT and changed input values. The
[real-call repair](A68-TRANSPUT-2026-11-30.md) preserves the original failure
and qualifies 40 source-bound execution cells. MIPS now participates in the normal installed build and catalog.

The [interpreter host receipts](audit/2026-11-30/em-interpreter/README.md)
pass 145 paired native/Wasm controls: 68 for EM 2/2, 71 for EM 4/4 and six for
the actual Algol frontend. The frontend emits identical compact EM, listings
and complete interpreter logs. Syntax/type errors and missing image files
remain normal failures. The full interpreter provides real argv, named files,
seeking and binary64 arithmetic; the smaller console-only EM runner is retained
for its separate route. Memory, type and stack checks remain enabled.

This work also fixes [packed Pascal field alignment](A68-PACKED-FIELD-REGRESSION-2026-11-30.md),
[signed Pascal division](PASCAL-DIVISION-2026-11-30.md), and
[MCG aggregate/BSS handling](MCG-MEMORY-2026-11-30.md), with independent controls
and preserved original failures. The public `algol68` key and `.8`/`.a68`
suffixes are integrated. The [normal build](A68-NORMAL-BUILD-2026-11-30.md)
passes 30 installed-driver controls on Linux i386/m68k/PowerPC: 18 actual
executions and 12 source-error rejections. The later [real-frame repair](A68-REAL-FRAMES-2026-12-01.md) qualifies all four
Linux CPUs and full EM44, including nested captured variables and a returned
pure procedure. The current installed-driver gate passes 80 controls: 60 actual
executions and 20 syntax/type rejections. Eight 4/4 targets are in the candidate
catalog; full native/Wasm package comparison remains required. The distinct
MINIX 2/4 profile is still under restoration.

## Combined qualification gate

The following checks are wired into the candidate workflows and must be run
against the combined source before delivery:

1. Native build and all hosted stages with the pinned Emscripten SDK; exact
   package inventory, notices, target data and source provenance.
2. All 508 matrix cells in native ACK, Node, Chromium, Firefox and WebKit;
   exact native/hosted artifact equality and separate expected-output execution
   for available CP/M, Linux, EM and STC integer runners.
3. Real editor target/language selection and downloads, plus every selected
   integer starter; unsupported selections retain user source.
4. VideoCore, compact diagnostics, callbacks, Pascal buffers/division, Fortran,
   MIPS conversions/memory/HOL, Occam, Algol, full interpreter and EM console
   regression controls.
5. Existing CP/M compiler/API and application-worker suites, three-engine
   embedding, cold-offline and lifecycle tests, and applicable native CI lanes.

A skipped execution is recorded as not run. Fixed fixtures are not general
language conformance. Desktop browsers are not mobile/webview qualification.
The evidence and delivery section will be updated after these gates finish;
no pending or failed lane is counted as a pass.

### First combined Algol/EM44 package checkpoint

The clean `c096467b2` source builds the complete 120-pair package: 138 files
and a 10,768,398-byte distribution archive. The
[focused package receipt](audit/2026-11-30/integration-c096-focused/index.json)
selects Linux i386/m68k/PowerPC and EM44: all 104 native and 104 Node cells
compile, every hosted artifact is byte-identical, and all 208 target executions
match their independent output oracles. The separate native/Wasm Algol frontend
gate passes six controls.

The same combined build passes 279 linked VideoCore instruction checks, eight
ordinary language links, 56 regression links, 72 small-board integer controls,
eight Pascal output controls, two host and 48 target callback controls, nine
diagnostic configurations, and all 138 selected Fortran controls across eleven
target routes. These receipts include the merged i51 allocator and upstream
VideoCore changes. They predate the later full-EM monitor/Occam integration and
Algol transput repair; this successful subset does not close the complete
combined browser/package gate.

### Preserved combined baseline

The [clean `86b67feb` baseline](audit/2026-11-30/restoration-baseline-86b67/index.json)
retains 36 compressed receipts and its exact package manifest. All 424 native
cells compiled. Node, Firefox and WebKit compiled every cell but correctly
failed two Occam channel byte comparisons because installed include paths were
embedded in the generated program. The frontend now maps its installation
prefix reproducibly, with independent path/diagnostic controls. Chromium's full
run stopped creating workers after 123 cells; an unchanged-package 160-cell
diagnostic rerun passed, but does not replace the required full matrix.

That baseline also preserves the two failing CP/M Fortran character cells,
33-case CP/M API results, four-host application-runner results, and three-engine
embedding/offline/lifecycle results. The next complete build must establish its
own clean source, byte comparisons and execution results after all repairs.
