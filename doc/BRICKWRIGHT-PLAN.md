# ACK integration plan for Brickwright

## Current integration scope — 3 December 2026

The current reconciliation is **3 December 2026**, at main
`bb0d1663938393261f4fec6c9434c8d1d2c0e217`. The native/Wasm compiler,
23-target catalog, full EM22/24/44 runtime, five native i51/STC destinations
and CP/M execution worker are implemented. Merged #133 additionally supplies
public external `.e`/`.k` EM44 ingress and a full worker; #135 adds its
publication gate, #137/#140 extend native/Wasm EM22/CP-M, #141 adds native
pc86, and #138 adds deterministic instruction budgeting. The standalone ACK
editor now routes linked EM22/EM44 images to the full interpreter, with CP/M
using its 8080 worker. Explicit external EM source selection and complete
Cowgol/CrispBASIC producer-to-runner browser gates remain integration work.

Original planning base `ea20570b`, the later #128 merge at `13eee468`, the
DOS86/DOS386 matrix qualifying source `51c3e61b` (132 excluded cells) and
published package `4c9ee7a2` retain their historical identities. The
[published EM44-capable Wasm package](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-4dd50ab9ad4d7674fbc9211ce984bfaf31220c38)
is source-bound to `4dd50ab9`; no old receipt automatically qualifies newer
code. #127's MINIX68K C pilot and #134/#136 remain open at this intake;
see [the exact candidate inventory](../PLAN.md). The 29 November inventory
and repair-candidate narrative below are **historical** evidence, not the
current target/API map.

The [shared roadmap](SHARED-TOOLCHAIN-ROADMAP.md) adds these integration tasks.
ACK owns supplier contracts/artifacts; Brickwright/media-lab/bw-board own their
UI, machine behavior, exact consumer environment and independent acceptance.
Cowgol and CrispBASIC own language semantics and their compiler/runtime adapters.
No consumer pin or advertised editor route changes through this plan update.

| Task IDs | Scoped integration work and acceptance |
| --- | --- |
| SC01, SC08 | Adapt the existing capability catalogs into common dialect/target/profile/status fields; generate labels from exact evidence. Reject a logical GPIO profile advertised as firmware, or a compile-only result advertised as execution. |
| SC02, SC06 | Reuse existing host I/O and i51/debug metadata; define byte/session/lifecycle and source-stepper adapters. Test EOF, cancellation, stale maps, worker restart and unsupported operations; keep existing spec-004/ucsim follow-up separate. |
| SC03 | Share minimized semantic/ABI fixtures and comparable resource benchmarks. Keep BBC BASIC and ACK BASIC distinct; retain wrong-output, overflow, capacity and main/ISR/stack controls. |
| SC04, SC05, SC07 | Bind complete supplier/provider packages and dependency roles, verify staged publication/relocation, and qualify downstream pinned updates in their actual machine/OS environment. Test changed runtime/bytes and stale evidence rejection. |
| EM01–EM06 | Extend delivered EM44 ingress/runner and the bounded Cowgol/compact CrispBASIC pilots into complete native/Node/three-browser toolchains; qualify rich lowering and native/mixed-language ABI separately. Full EM images, intermediate `.e` and native artifacts have different format/run contracts. |
| W64-1–W64-4 | Stage exact64 values/helpers, separate wide word/pointer/image models, Linux x86_64/AArch64 outputs and consumer adoption. Display widths/ISA independently and reject incompatible versions or resource claims. |

**Dependencies and done:** use EM01/SC01 before consumer implementations,
W64-1 before rich exact64 adoption, and the existing-target EM06 pilot before
native64 platform work. Each promotion requires fresh source/fixture/artifact/
runner receipts and the consumer's own tests. The compact CrispBASIC C89/ACK
handoff already exists for selected targets; rich C99 compatibility remains a
separate EM04 project. See [current PLAN](../PLAN.md),
[remaining execution](WASM-REMAINING-EXECUTION-PLAN.md) and
[DOS386 scope](WASM-DOS386-MATRIX-PLAN.md) before overlapping changes.

## Desktop and full-runtime delivery continuation

The [canonical milestone](SHARED-TOOLCHAIN-ROADMAP.md#integrated-em44-and-desktop-delivery)
and [release gates](RELEASING.md#planned-desktop-release-qualification) use the
existing IDs. No consumer pin or production UI changes through this document.

- [ ] ACK (EM01/EM05, SC01/SC02): supply one versioned full native/Wasm
  semantic core, standalone runner and compatibility manifest; port native
  Windows services and qualify Apple Silicon/Linux AArch64 along with the
  other desktop cells. Keep full interpreter, compact EMVM and CP/M worker
  visibly separate in consumer selection and artifact validation.
- [ ] Cowgol/CrispBASIC and Brickwright (EM02/EM03/EM05, SC03/SC07): execute
  the complete first 8/16/32-bit Cowgol and compact checked32 BASIC paths in
  CLI, Node, Chromium, Firefox and WebKit with all frontend/stage/runtime
  assets. Require exact output/status/files, semantic failures, offline cold
  start and recovery. Their source-bound pilots are progress; generated EM
  alone is not a complete browser application route. Rich EM04 stays separate.
- [ ] ACK and UI adapters (SC02/SC06): preserve the delivered instruction
  budget, bound host operations and add a shared source-map/breakpoint/step/
  frame/value protocol, beginning with
  unoptimized EM44. Retain wall deadlines/cancel for blocked services, stale-map
  refusal and fresh-session restart. Existing interpreter traces and i51 maps
  are inputs, not evidence that the whole debugger is shipped.
- [ ] Suppliers and consumers (SC04/SC05/SC07/SC08): publish durable SDK,
  runner and named application releases with exact source/provider/runtime
  identity, MIT/BSD/Apache production-dependency goals, optional/reference
  copyleft roles, installation/relocation and signed-asset verification.
  Display temporary CI artifacts separately from supported release downloads.
- [ ] ACK and target consumers (EM06/W64-1–W64-4): keep exact64 helpers,
  new wide-address formats and native64 OS/ABI ports independent. Linux
  x86_64/AArch64 precede prioritized macOS ARM64, separate Intel macOS,
  Windows x64 then ARM64. Linux RV64, FreeBSD and RP2350 require the canonical
  use-case/architecture/runtime/dependency gates before any UI support label.

**Acceptance:** a consumer verifies the exact release it launches, makes host,
output and execution profile distinguishable, rejects incompatible/missing
assets, and passes its own actual guest environment. A desktop EM release
cannot close DOS DPMI, MINIX/PDP/Darwin/VideoCore or physical-board gates.

## Historical integration baseline — 29 November 2026

Status: first compile/runtime matrix retained, partial guest acceptance,
2026-11-29. This is the compiler fork's part of
the [cross-repository language plan](https://github.com/CrispStrobe/brickwright/blob/main/docs/ACK-LANGUAGE-PLAN.md).
All work stays in the existing repositories, including this fork. A later
repository split needs a separate decision.

## Decision and baseline

Use ACK as the shared, host-built compiler for ANSI-era C, Pascal, Modula-2 and
ACK BASIC on supported retro machines. Keep GCC, SDCC, cc65 and existing device
toolchains for their supported MCUs. Keep CrispBASIC/BBCSDL as the BBC BASIC
implementation; ACK BASIC is a separate dialect and must have a distinct label.

The existing integration already builds **davidgiven/ack** at
`7afa32a0a0f13e865fa2e8104e442689005cd627`. The same commit is present in this
fork. Brickwright's Pascal service, its CP/M workflow and media-lab build recipes
must retain that immutable compiler pin while switching their source URL to
`https://github.com/CrispStrobe/ack`. Do not silently upgrade them to the fork's
moving default branch. The fork was inspected at
`f735f09412f2a6902dfd815b1be36ba8c3ac294e`; this newer compiler is a separate
qualification candidate.

The audit baseline was narrower than the compiler's advertised language list;
the fresh matrix recorded below extends these program-specific observations:

| Evidence | What it establishes | What it does not establish |
| --- | --- | --- |
| Brickwright Pascal service | Implemented host compiler wrapper for `-mmsdos86` and a backwards-compatible `{source}` API | A live production endpoint or every language/platform route |
| Media-lab DOS Pascal/C/Modula-2 samples | Recorded builds and guest runs of those particular samples | Full language conformance, all DOS APIs, or every CPU profile |
| Brickwright CP/M Pascal fixture/workflow | A real ACK-generated 8080 `.COM` can execute on its Z80 CP/M shim | ACK C, Modula-2 or BASIC runtime qualification on CP/M |
| Upstream examples build rules | The configured language/platform compilation matrix | A complete Brickwright run matrix |

The captured DOS Pascal proof included an `OUTPUT` close diagnostic. The fresh
matrix below reproduces that failure with exit 103; a correct output marker
followed by that diagnostic is not a clean run.

## Division of responsibility

| Existing repository | Responsibility |
| --- | --- |
| `ack` (this fork) | Compiler provenance, upstream-compatible patches, deterministic source fixtures, reproducible host build and compile receipts |
| `brickwright` | Canonical plan, compiler service, allowlisted language/platform API, Code tab routing, source retention and honest readiness labels |
| `brickwright-media-lab` | Guest execution harness, source/binary hashes, sample packaging, captured output and qualification receipts |
| `bw-board` | CPU, DOS/BDOS and later machine support; fix runtime gaps with targeted regressions |
| `crispbasic` | BBC BASIC semantics, interpreter and qualified C99 lowering; do not route its C99 output into ACK without a separate compatibility project |
| `stc-compiler` | Existing GCC/SDCC/cc65/MCU services, complementary to ACK |
| `sb3-creator` | Any future explicitly qualified block-to-language generation; no automatic arbitrary-source roundtrip claim |

## Platforms and qualification boundaries

This inventory comes from [README](../README),
[examples/build.py](../examples/build.py), and each platform's descriptor and
README. A backend name alone is insufficient to advertise an editor target.

| ACK platform | Output / machine | Brickwright decision |
| --- | --- | --- |
| `msdos86` | 8086 DOS `.COM` by default | First supported family; prove each language on the actual DOS runner |
| `cpm` | **8080**, CP/M `.COM`, runnable by the Z80 | First supported family; exact BDOS ABI and integer-only qualification initially |
| `pc86` | Bootable 8086 floppy | Later console boot experiment; restricted I/O and tiny-model memory; floating point needs an FPU |
| `msdos386` | i386 DOS DPMI executable | Later **integer-first** experiment; needs a preloaded DPMI host; floating point needs an FPU; existing finite DPMI proofs do not prove arbitrary guests |
| `minix68k` | MC68000 Minix executable | Candidate compiler backend for future 68000 work; a bare SBC still needs startup, linker layout and system/runtime adaptation |
| `linux68k` | M68020 Linux ELF | Not interchangeable with the planned MC68000 SBC |
| `linux386` | i386 Linux ELF | A working x86 CPU alone does not supply its Linux syscall/OS ABI |
| `linuxmips` | Little-endian MIPS32r2 Linux ELF | No current matching Brickwright machine/OS qualification |
| `linuxppc` | 32-bit PowerPC Linux ELF | No current matching machine/OS qualification |
| `osx386`, `osxppc` | Legacy x86/PowerPC Mach-O | No current matching OS/runtime qualification |
| `pdpv7` | PDP-11 Unix V7 | No current matching machine/OS qualification |
| `rpi` | **VideoCore IV GPU**, not ARM or RP2040 | Not a Pico/Raspberry Pi ARM backend; upstream examples only enable C |
| `em22` | EM22 bytecode | Separate exploratory VM project; upstream disables Pascal examples because of library symbol collisions |

There is no ready maintained target here for the present 8051, AVR, 6502,
Cortex-M/RP2040/STM32/nRF, RISC-V, Xtensa, ARM64 or LEGO H8 board routes.
Creating a code generator and platform runtime would be substantial new work.

ACK's C library is roughly ANSI-era, not modern C99/POSIX. Its object files
cannot be mixed with GCC/SDCC/cc65 object files. Source compatibility, numeric
widths, memory model and library availability must be qualified independently.

**CP/M floating point is explicitly unsupported** in
[plat/cpm/README](../plat/cpm/README): using it terminates the program. Float and
double widths in a descriptor are not a support guarantee. Integer BASIC source
is only a starting fixture: the current integer `FOR` lowering does require
unsupported floating-point operations, as traced below. Successful compilation must not be called execution
support. The default DOS `.COM` and CP/M `.COM` extensions also do not make their
operating-system ABIs interchangeable.

## Delivery sequence and acceptance criteria

### 0. Record the contract and preserve provenance — first matrix retained

- [x] Record this fork's responsibilities and the upstream consumer pin.
- [x] Add four deterministic source fixtures and a compile-only matrix receipt.
- [x] Add a host build helper that restricts the build to `msdos86 cpm` without
  editing the tracked upstream Makefile.
- [x] Add CI that builds the compiler and publishes compile artifacts and receipts.
- [x] Obtain fresh real compiler and guest execution receipts for all eight
  cells with both compiler revisions; retain failures as well as passes.
- [ ] Confirm the hosted deployment revision independently from source changes.

Adding a workflow is not evidence that its remote run passed. Receipt helper unit
tests use simulated compiler processes only; they do not establish ACK support.

Initial local validation: all six receipt-integrity tests passed, including
rejection after a non-driver runtime file is changed. Python and workflow YAML
syntax were checked. A real build of the established `7afa32a` pin built its host
tools but stopped while assembling target libraries: `mach/proto/as/comm4.c`
uses libc `tmpfile()`, while the local workspace has no `/tmp`. That call does
not honor the configured `TMP`/`TMPDIR`. No pinned compiler source was patched
and no full eight-cell compilation or guest run is claimed from that attempt.
The new Ubuntu CI matrix builds both the established pin and the candidate fork
head, which remain separate compiler identities and artifacts.

The first hosted [matrix run](https://github.com/CrispStrobe/ack/actions/runs/46231521565)
found two helper defects. The retained-pin job completed all 3,386 compiler
build targets, then its source guard mistook build products for new source
because that revision has no `.gitignore`. The candidate-head job failed in
LLgen because the helper placed `TMP` inside the checkout, which upstream's
bubblewrap build hides behind each rule sandbox. The helpers now preserve the
normal host temporary-directory policy and explicitly exclude only the known
upstream build products (`.obj`, `.ninja_log`, `compile_commands.json`) from
compiler-source identity. The source receipt discloses those exclusions; a
regression checks that genuine tracked edits and new source files still change
the identity. Neither fix changes the compiler pin, disables upstream build
sandboxing, or relaxes staged-toolchain verification. The subsequent successful
build and actual execution receipts are recorded next; the failed attempts
above remain part of the history.

#### Recorded evidence at the historical checkpoint

[CI run `46232485163`](https://github.com/CrispStrobe/ack/actions/runs/46232485163)
at helper/fixture commit `4c4250cf8b02f724d8565f2fd86846278af1e777` successfully
built both compiler identities and compiled all eight cells for each. The
[immutable media evidence directory](https://github.com/CrispStrobe/brickwright-media-lab/tree/93e39c456323fdc1d0a937b4cd4209cb9ba6280e/projects/ack/results/2026-11-29-matrix)
retains both original artifact archives, all 16 `.COM` files, unmodified compile
manifests, fresh strict runtime receipts, the qualifier identity and an index of
payload hashes. The **retained compiler remains `7afa32a`**. The candidate uses
`4c4250c`; both use the same fixture/helper sources at `4c4250c`.

| Cell | Retained compiler `7afa32a` | Candidate compiler `4c4250c` |
| --- | --- | --- |
| DOS86 / ANSI C | Pass | Pass |
| DOS86 / Pascal | Fail: `OUTPUT` close error; exit 103 | Same failure |
| DOS86 / ACK BASIC | Fail: `LINE 0:ERROR 28: File not found`; exit 255 | Pass |
| DOS86 / Modula-2 | Pass | Pass |
| CP/M / ANSI C | Pass | Pass |
| CP/M / Pascal | Pass | Pass |
| CP/M / ACK BASIC | Fail: `TRAP!` despite exit 0 | Same failure |
| CP/M / Modula-2 | Pass | Pass |

The retained compiler passes **5/8** guest cells and the candidate **6/8**.
Both overall runtime receipts correctly remain failures. Every run terminates
within the 8,000,000-instruction bound, with no unsupported-service reports,
truncated output or qualification-provenance failures. These are one-fixture
integer-console results, not full language, numeric, file-I/O, browser, hardware
or live-endpoint qualification. The candidate's DOS BASIC result does not
promote it into consumers.

Execution uses public bw-board revision
`7edad380200f800fd42b4fee6c859d1cf908db33` and the clean CP/M runtime source at
Brickwright `5890b43a1f6be35bc40bc07ff65c8279bed70db2`. The unchanged qualifier is
public media-lab `5964bb9da7ea2ed2b58a2ceee5233b51654d2970`, SHA-256
`fadc8f4d79c0c976ff6e2fbe7298b8b62d06a3fd5cd8a55b75e2530d17313be2`.
The receipts also disclose unrelated dirty Brickwright work while recording
its runtime executable source as clean.

### 1. Generalize the existing host service — owned by Brickwright

Keep the existing service path and `{source}` = Pascal/DOS behavior. Introduce
explicit, allowlisted `language` (`c`, `pascal`, `modula2`, `basic`) and `platform`
(`msdos86`, `cpm`) fields. Choose the lowercase suffix server-side; allow no
caller-supplied compiler switches or paths. Return the chosen language,
platform, ABI, format, compiler provenance and diagnostics with the bytes.
Use isolated temporary work, bounded compilation and concurrency, and genuine
compiler output before reporting success. An absent deployment stays absent in
the GUI registry. Runtime verification and endpoint readiness are separate.

### 2. Qualify the eight cells — owned jointly with media-lab and bw-board

Start with the deterministic integer fixtures below. For each cell record exact
compiler revision, source and artifact hashes, build command, target ABI, runner
revision/profile, observed output, termination, step budget and unsupported
operations. A passing compile receipt is only the first stage. Require the
expected output and clean guest termination without unsupported calls or budget
exhaustion before setting any run-qualified flag.

Then add focused language coverage: C integer widths and stdio, Pascal arrays
and output cleanup, Modula-2 modules/runtime, BASIC loops/strings and dialect
documentation. Test input and file I/O separately. Keep floats disabled or
unqualified until the exact target implementation supports and passes them.
Document 64 KiB/tiny-model and actual artifact-size limits.

### 3. Expose qualified routes — owned by Brickwright

Preserve authored source and label each dialect. DOS bytes go to the DOS runner;
CP/M bytes go to the CP/M runner. Do not enable endpoint-backed editing on the
basis of a checked-in binary alone. Generate any public language/device matrix
from authoritative capability data rather than editing a generated table.

### 4. Evaluate further platforms only after the first matrix

Run an integer console `pc86` floppy; then an integer `msdos386` DPMI sample.
Verify compiler availability and actual compilation inside any Minix guest
before advertising native guest compilers. Revisit M68K only after the planned
MC68000 SBC exists; reuse a backend but design the correct bare-machine runtime.
Each is a separate evidence gate, not automatic support for all four languages.

### 5. Optional browser compiler and EM work

An ACK-to-WASM host port would still compile to guest machine code. Investigate
its subprocess-oriented driver, filesystem, separate stages, worker lifecycle,
download size, memory and parity with native outputs before committing to it.
An EM22 interpreter would execute intermediate code and is a different project;
Pascal's known EM22 library collision must be solved independently. Neither is
needed to ship the first host-based integration.

## CP/M BASIC `FOR` trap — preserved baseline diagnosis

A bounded read-only trace of both preserved CP/M BASIC binaries identifies the
failure at source line 20, `FOR I% = 1 TO 10`. The `%` suffix selects integer
storage, but the frontend converts the loop bound to double during the initial
loop test. This reaches ACK's explicitly unimplemented i80 floating-point stub.
It is therefore a demonstrated compiler/runtime capability gap, rather than an
inference based only on the platform README's no-floating-point policy. The
trace does not implicate a missing BDOS service or require an emulator change.

Source chain, pinned to the fixture/candidate revision:

1. [`lang/basic/src/gencode.c`](https://github.com/CrispStrobe/ack/blob/4c4250cf8b02f724d8565f2fd86846278af1e777/lang/basic/src/gencode.c)
   `forskipped()` calls `conversion(type, DOUBLETYPE)` even for integer loop
   variables, then uses `_forsgn(double)`, floating multiplication and floating
   comparison. `forstep()` also converts the step to double for its tests.
2. [`lang/basic/src/eval.c`](https://github.com/CrispStrobe/ack/blob/4c4250cf8b02f724d8565f2fd86846278af1e777/lang/basic/src/eval.c)
   `conversion()` emits EM `cif` for integer-to-float conversion.
3. [`mach/i80/ncg/table`](https://github.com/CrispStrobe/ack/blob/4c4250cf8b02f724d8565f2fd86846278af1e777/mach/i80/ncg/table)
   lowers two-byte-integer to eight-byte-float `cif` to three pushes of the
   integer value, the size argument 2, and a call to `.cif8`. The actual trace
   matches this sequence with value 1.
4. [`mach/i80/libem/flp.s`](https://github.com/CrispStrobe/ack/blob/4c4250cf8b02f724d8565f2fd86846278af1e777/mach/i80/libem/flp.s)
   aliases `.cif8` and the other floating operations to the same unimplemented
   stub, which calls `eunimpl`. The observed optimized stub tail-jumps there.
5. The [generated trap stub](https://github.com/CrispStrobe/ack/blob/4c4250cf8b02f724d8565f2fd86846278af1e777/plat/cpm/libsys/make_trap.sh)
   loads `EUNIMPL` (63); the
   [trap handler](https://github.com/CrispStrobe/ack/blob/4c4250cf8b02f724d8565f2fd86846278af1e777/plat/cpm/libsys/_trap.s)
   prints `TRAP!` and executes `RST 0`. Brickwright's CP/M layer reports warm
   boot as exit 0, which explains why the exact-output gate is necessary here.

The relevant i80 floating stub, conversion rule and conversion implementation
are byte-identical between `7afa32a` and `4c4250c`. The integer `FOR` lowering
described above is also unchanged; other BASIC startup/DATA code did change
between those revisions.

| Preserved CP/M BASIC binary | SHA-256 | Observed path to unimplemented operation |
| --- | --- | --- |
| [Retained compiler](https://github.com/CrispStrobe/brickwright-media-lab/blob/93e39c456323fdc1d0a937b4cd4209cb9ba6280e/projects/ack/results/2026-11-29-matrix/consumer-pin/cpm/basic.com) | `050be0afec55a28f5bfe32a4dce381f3665cbcdf7de98fc6e58b4e582168aeac` | `0x0234 CALL 0x3165` → `JP 0x32A9` → `LD A,63`; entered at step 17,054 |
| [Candidate compiler](https://github.com/CrispStrobe/brickwright-media-lab/blob/93e39c456323fdc1d0a937b4cd4209cb9ba6280e/projects/ack/results/2026-11-29-matrix/fork-head/cpm/basic.com) | `f42a6aa83a8738eac633260768a5d85abe839ff2ebf1fa6e082bb10872fbc36c` | `0x021F CALL 0x3187` → `JP 0x32CB` → `LD A,63`; entered at step 9,087 |

To repeat only this diagnostic, use sibling checkouts of bw-board and
Brickwright at the runtime revisions above and media-lab at
`93e39c456323fdc1d0a937b4cd4209cb9ba6280e`. From the ACK checkout, the following
reads the preserved binaries, checks their hashes, captures the last 12
instructions before the known stub, and prints the actual final guest report.
It neither rebuilds the compiler nor edits the binaries or acceptance receipts.

```sh
node --input-type=module <<'JS'
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { Z80Machine, CPM64K } from '../bw-board/src/z80-machine.js';
import { disasmZ80 } from '../bw-board/src/z80-disasm.js';
import { createCpm80 } from '../brickwright/overlay/scratch-gui/src/lib/bw-debug/cpm-z80.js';
const cases = [
  ['consumer-pin', '050be0afec55a28f5bfe32a4dce381f3665cbcdf7de98fc6e58b4e582168aeac', 0x32a9],
  ['fork-head', 'f42a6aa83a8738eac633260768a5d85abe839ff2ebf1fa6e082bb10872fbc36c', 0x32cb]
];
const hex = n => n.toString(16).padStart(4, '0');
for (const [name, hash, stub] of cases) {
  const bytes = readFileSync('../brickwright-media-lab/projects/ack/results/' +
    '2026-11-29-matrix/' + name + '/cpm/basic.com');
  assert.equal(createHash('sha256').update(bytes).digest('hex'), hash);
  const machine = new Z80Machine(CPM64K);
  const runtime = createCpm80(machine, { blockOnKey: true });
  runtime.install(); runtime.loadCom(bytes);
  const tail = []; let seen = false; let steps = 0;
  for (; !runtime.terminated && steps < 50000; steps++) {
    const cpu = machine.cpu;
    const op = disasmZ80(a => machine.mem[a & 65535], cpu.pc).text;
    tail.push([hex(cpu.pc), op, 'HL=' + hex(cpu.hl), 'DE=' + hex(cpu.de)]);
    if (tail.length > 12) tail.shift();
    if (cpu.pc === stub && !seen) {
      seen = true;
      console.log(name, 'EUNIMPL entry', steps, JSON.stringify(tail));
    }
    runtime.step();
  }
  assert(seen && runtime.terminated, 'expected bounded trap path not observed');
  console.log(name, steps, JSON.stringify(runtime.report()));
}
JS
```

The next narrow owning-repository change belongs in **this ACK fork**: add an
integer-`FOR` regression that checks ascending and descending loops and a loop
whose initial value is already beyond its bound, then consider integer-only
lowering without `.cif8`, floating multiply/compare or `_forsgn(double)`. Preserve
the intended loop semantics and test signed-limit/overflow behavior before
qualifying that profile. Full i80 floating-point support is a separate, larger
project. Keep CP/M BASIC run qualification blocked until a genuine build and
strict run pass; do not rewrite the acceptance fixture merely to avoid `FOR` or
weaken its output gate. This finding changes documentation only, with no
frontend, backend, runtime, emulator, grader or pin change.

### Integer `FOR` repair candidate — guest qualification pending

The continuation adds a narrow frontend repair in `lang/basic/src/gencode.c`.
Integer loop variables now select an ascending or descending **signed word
comparison** from the saved step. Both the initial skip test and the subsequent
boundary test use that integer path; neither calls `_forsgn(double)`, converts
an integer to double, or negates `INT_MIN`. A zero step keeps the existing
ascending comparison. The compiler still evaluates and converts the start,
limit and step once, preserves the previous counter when a loop is initially
skipped, and retains the existing increment and post-loop counter behavior.
The floating loop path and the conversion of floating expressions to integer
loop variables are unchanged. This is not i80 floating-point support.

`lang/basic/test/test36.bas` covers ascending/descending and nonunit steps,
zero-step entry and skipping, skipped-loop counter values, both signed
endpoints, `INT_MIN` as a step, nested `NEXT` counters, captured limit/step
expressions and expressions reading the old loop variable. It avoids arithmetic
overflow. `test37.bas` separately exercises floating loops and rounded integer
coercions; CP/M remains an explicitly unsupported control for that program.
The unchanged original `examples/brickwright/smoke.bas` remains the acceptance
fixture that first exposed the trap.

Integer addition overflow is **not repaired by this change**. The frontend
still emits the same EM `adi`; the 16-bit target implementations can wrap,
although `doc/basic.doc` specifies an overflow diagnostic. The bounded
`examples/brickwright/basic-for-overflow.bas` records positive and negative
wraparound without allowing an unbounded loop. Its output is a limitation
observation, never a successful language-conformance result. Overflow trapping
needs a separate frontend/backend decision and regression.

The new `scripts/brickwright-basic-for.py` compiles these three programs for
DOS and CP/M, with and without optimization: **12 compile cells per compiler**.
It independently verifies the complete staged toolchain against both the build
receipt and the original eight-cell compile manifest, records the five exact
fixture/helper inputs, and preserves separate `regression`, `known-limitation`
and `unsupported-control` purposes. All outputs begin as `run.status:
"not-run"`; an expected CP/M `TRAP!` control cannot advertise floating support.
The workflow uploads these as separate `ack-basic-for-*` artifacts alongside
the original compile matrix for both retained and candidate compilers.

Local validation of this candidate: the **five new receipt-integrity controls**
and **six existing controls** pass using simulated compiler drivers; Python
syntax and whitespace checks pass. A local real build remains unavailable
because this workspace lacks Ninja, flex, bison, m4, Lua and `/tmp`. These tests
are not compiler or guest proof. Hosted compilation and strict media-lab guest
execution must still confirm the candidate before updating any qualification
claim or consumer pin.

After a real compiler build and the existing eight-cell compile command:

```sh
python3 scripts/test-brickwright-basic-for.py
python3 scripts/brickwright-basic-for.py
```

The new compile manifest is `.obj/brickwright-basic-for/manifest.json`.
Preserve the raw archives, manifests and binaries, and record the exact engine
revisions when the companion media-lab runner executes them. Original receipts
and the retained `7afa32a` consumer pin remain unchanged.

### BASIC FOR guest execution — 17 December 2026

The [exact compile run](https://github.com/CrispStrobe/ack/actions/runs/49910469133)
produced twelve BASIC images each from fork head `559681efa` and the retained
consumer compiler `7afa32a0`. The two archive digests, all binary identities,
and every fixture hash verified against the source revision. The current
DOS86 images ran under FreeDOS on QEMU 11.0.2 with a 486, and the CP/M images
ran in both the native 8080 emulator and the packaged Node runner. A fresh
compile from the published `e2ac1a8b9` SDK reproduced all twelve current
DOS86 and CP/M images. Cold offline Chromium reproduced the six CP/M runs.

| Fixture | DOS86 at both optimization levels | CP/M at both optimization levels |
| --- | --- | --- |
| Integer `FOR` | `ACK integer FOR ok`, termination word `00 00` | `ACK integer FOR ok`, exit 0 |
| Signed endpoint addition | Wrapped at 16 bits | Wrapped at 16 bits |
| Floating `FOR` | `ACK floating FOR ok`, termination word `00 00` | `TRAP!`, exit 0 from the CP/M runner |

All twelve archived consumer-pin images report `LINE 0:ERROR 28: File not
found` in a fresh guest. Each contains the name of its required `.bas.d`
companion. These compile archives carry only the executables and the
manifest. Commit `abebd5134` embedded BASIC data in the linked program.
The DOS86 harness captured `ff 00` for the older guest error. The CP/M
runner reported exit 0, so its output is required to classify the failure.

The 16-bit endpoint fixture also wrapped in native EM22 and EM24. The
public Wasm runner reproduced EM22 and explicitly refused EM24. On EM44
the same 16-bit endpoint advances without wrapping. An EM44 variant builds
the signed 32-bit endpoint using integer arithmetic, and the increment
and decrement both wrap. Spelling `2147483647` as a decimal literal takes
the BASIC lexer's floating path because its integer-literal threshold is
16-bit. The runtime's floating-to-integer helper still enforces the
16-bit bound and reports `LINE 40:ERROR 4: Overflow` before the loop body.
Native reports process exit 255, and the Wasm runner returns guest exit
-1 for that case. These measurements cover the tested `FOR` additions
and conversions on the named routes.
[Guest results and probe sources](audit/2026-12-17/basic-for-guest-execution.json).

A separate replay extended these probes to DOS386 and MINIX68K. At both
optimization levels, DOS386 matched EM44's 32-bit wrap and its overflow
diagnostic for the decimal literal. MINIX68K matched EM24's 16-bit wrap at
load addresses `0x10000` and `0x30000`. Its default floating BASIC image
reached the line-F exception at vector-table address `0x2c`. The published
`-soft-float` archive
also refused linkage because it lacked `.cuf8`. #433 added that conversion
and qualified the same floating fixture with the native software archive
at both load addresses. It merged at `f2a587e8d` after the exact Linux push
passed.
[Replay receipt](audit/2026-12-17/basic-for-minix-dos386.json) ·
[ACK pull request](https://github.com/CrispStrobe/ack/pull/433).

## Build and compile receipts

The helpers require Python 3.10 or later and a Unix host with a C compiler, GNU
Make, Ninja, flex, bison, Lua and pkg-config. Current fork builds also require
libconfig development headers; bison also needs GNU m4. The historical consumer pin predates the libconfig
dependency. See upstream build documentation for platform-specific details.
Use the chosen compiler commit in an isolated checkout. No system-wide install
is necessary:

```sh
python3 scripts/test-brickwright-smoke.py
python3 scripts/build-brickwright.py --jobs 4
python3 scripts/brickwright-smoke.py
```

The build goes under `.obj/brickwright`, with its driver in
`.obj/brickwright/staging/bin/ack`. A generated Makefile changes only the
selected platforms; the tracked Makefile and upstream language implementation
are untouched. `PREFIX` points at staging so the driver finds its own tools.
`share/ack/brickwright-build.json` records the actual source origin and commit,
dirty state and changed paths, source-content digest, build arguments and driver
hash. It also binds every staged compiler, descriptor, header and runtime file
by relative path, mode, size and content hash; staging symlinks are rejected.
The smoke helper recomputes and compares that complete inventory before
accepting recorded compiler provenance. It is a provenance receipt, not a
signed attestation or a proof of reproducibility across different host tools.
`sourceExcludedPaths` records the three upstream build-product paths omitted
from source identity, including when the chosen compiler predates `.gitignore`.
The complete staged compiler inventory remains covered independently.

To test the established pin with helpers from this fork branch:

```sh
git worktree add --detach .obj/consumer-pin 7afa32a0a0f13e865fa2e8104e442689005cd627
python3 scripts/build-brickwright.py --source .obj/consumer-pin
python3 scripts/brickwright-smoke.py \
  --ack .obj/consumer-pin/.obj/brickwright/staging/bin/ack \
  --output .obj/consumer-pin-smoke
```

The smoke helper compiles [four small programs](../examples/brickwright), each
checking that a loop sums 1 through 10 to 55 before printing `ACK smoke ok`.
C uses `-ansi`; all cells use `-O`. It writes `manifest.json` and separate
`msdos86/*.com` / `cpm/*.com` files. A failed, timed-out or empty compilation
cannot reuse an earlier artifact. Failed cells remain recorded and make the
command fail. Every cell begins with `run.status: "not-run"`.

The manifest schema is version 1, with `stage: "compile"`, `compiler` provenance,
separate `inputs` provenance, and eight `cells`. `inputs` records the fixture and
helper source commit, dirty state, changed paths and exact file hashes, so the
new helper checkout is never confused with the historical compiler checkout.
Recorded compilers include `toolchainSha256`, `toolchainFileCount` and
`toolchainVerified: true` after successful inventory checking. Each cell
includes `platform`, `language`, `abi`, `format`,
source hash, relative artifact path/size/hash, command/result/diagnostics,
`expectedOutput`, and the explicit unexecuted status. An external driver without
a matching build receipt has `compiler.provenance: "unrecorded"` and no asserted
compiler source revision. A stale/mismatched driver receipt is rejected.

Pass the manifest to the companion
[media-lab ACK qualification harness](https://github.com/CrispStrobe/brickwright-media-lab/tree/main/projects/ack).
That stage must check the receipt and binary hashes before executing the exact
DOS/CP/M ABI and adding independent runtime evidence. Neither helper updates a
public capability flag, deploys a service, or changes consumer compiler pins.

## Upstream policy

Keep packaging, fixtures and integration documentation separate from compiler
semantics. When a genuine compiler bug is reproduced, add a narrow upstream
regression and seek an upstreamable fix; keep the fork diff understandable.
Preserve [Copyright](../Copyright) and any linked runtime notices. Compiler
licensing is not a reason to relabel the user's own source license.
