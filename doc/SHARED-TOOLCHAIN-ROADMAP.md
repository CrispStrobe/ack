# Shared ACK, Cowgol and CrispBASIC toolchain roadmap

## NES and Amiga coordination — 14 December 2026

[Scoped ACK tasks](../PLAN.md#nes-and-amiga-native-compilation--14-december-2026) implement existing T-NES/T-68K direction and the [cross-project roadmap](https://github.com/CrispStrobe/brickwright/blob/main/docs/NES-AMIGA-ROADMAP.md). Reuse revived mach/6500/Eater, mach/m68k4 Linux68000 and vendored Musashi; distinct NROM, bare 68000 and genuine HUNK/OS platform contracts. SC01 data models, SC05 dependency closure and SC06 source mapping/session gates apply; compact BASIC/Logo C89 and CrispLib adapters qualify individually, not inferred from EM or other CPU execution. This does not change integrated EM44 or modern native64 work, nor does it gate native SDL apps. Firmware and physical/media acceptance separate.

Status: scoped on 3 December 2026; **the work items below are planned** unless
an independently linked implementation receipt says otherwise. This document
records the agreed program, ownership, dependencies and acceptance gates. A
documentation checkpoint does not implement a backend, extend an ABI, promote
a supplier revision or qualify a new target.

ACK owns this canonical list of shared task IDs. Repository-specific work stays
in the existing repositories:

- [ACK development plan](../PLAN.md), including the existing audit, corpus,
  package, browser, machine and application-ABI lanes.
- [Cowgol local EM/64-bit roadmap](https://github.com/CrispStrobe/cowgol/blob/d10f5e7b98b9cf56972b0c9b218be891e17881ae/doc/ack-em-roadmap.md)
  and [Cowgol plan](https://github.com/CrispStrobe/cowgol/blob/d10f5e7b98b9cf56972b0c9b218be891e17881ae/PLAN.md).
- [CrispBASIC local EM/64-bit roadmap](https://github.com/CrispStrobe/crispbasic/blob/71d0756233dcca45888584e914fee5a200c99799/docs/ack-em-roadmap.md)
  and [CrispBASIC plan](https://github.com/CrispStrobe/crispbasic/blob/71d0756233dcca45888584e914fee5a200c99799/PLAN.md).

These cross-repository links are immutable checkpoints for this coordinated
delivery scope. Each repository's current PLAN records later implementation
and qualification changes.

<a id="current-implementation-checkpoint--4-december-2026"></a>

## Current implementation checkpoint — 14 December 2026

[PR #151](https://github.com/CrispStrobe/ack/pull/151) merged the full EM editor,
load-image validation, storage declarations, exact integer values/comparisons
and unsigned arithmetic at `1f76d460`. The [ACK development plan](../PLAN.md)
records the delivered tree and all eight hosted jobs. The earlier
[qualification report](EM64-QUALIFICATION-2026-12-04.md) and
[branch inventory](audit/2026-12-04/em64-continuation/intake.json) retain
their own revisions and measurements.

| Work | Delivered increment | Next acceptance boundary |
| --- | --- | --- |
| EM01/EM05 | Native and public Wasm EM22/EM44 ingress, C/EM linking in Wasm, CP/M/PC86/MS-DOS output, full-EM editor in three browsers | Integrate the mixed CLI, level-zero driver, versioned standalone runners and first consumer pilots in #168. Downstream pins, public EM24 and source debugging remain open. |
| W64-1 | Qualified full-EM constants, comparisons, unsigned/signed arithmetic, shifts and CUU/CII/CUI/CIU/CIF/CUF/CFF/CFI/CFU increments, with native i386/m68020 C repairs; CFI/CFU is integrated in #371 at `2efed95d` | Complete the language/target matrix, formatted I/O, exact serialization and small-target helpers/capacity refusals. [P0-5](../PLAN.md#p0-5-finish-exact-signedunsigned-64-bit-values-w64-1) links the current gates. Default C long-long admission, wide addresses, native64 output and consumer adoption have their own tasks. |
| SC01 | Source-bound word, pointer and storage declarations with descriptor and layout checks | Resource, semantics and stage-specific consumer evidence. |
| SC02/SC06 | Instruction budget, executed count and next EM PC on exhaustion, and worker cancellation | Bounded host operations, trap diagnostics, source stepping and value access. |
| i51 | Volatile argument preservation across longjmp (#150) | Round six passed five-board emulator qualification on the batch parent. Track integration in #168. |

The earlier [W64/SC01 closeout](W64-INTEGER-BOUNDARIES-2026-12-03.md),
[EM64 values](EM64-VALUES-2026-12-03.md),
[unsigned arithmetic](EM64-UNSIGNED-2026-12-03.md) and
[i51 repair](I51-VOLATILE-SETJMP-2026-12-03.md) preserve previous source and
artifact identities. The [previous roadmap checkpoint](https://github.com/CrispStrobe/ack/blob/0bcbc3475e8d6e8c517d3fc9944cb11221a1f81c/doc/SHARED-TOOLCHAIN-ROADMAP.md)
retains the original ACK/Cowgol/CrispBASIC reconciliation. This continuation
changes no consumer pin and makes no desktop release or additional platform
claim. Existing release boundaries remain in [RELEASING.md](RELEASING.md).

## Integrated EM44 and desktop delivery

Deliver a useful common compiler/interpreter route before making wider
addresses or every historical machine a prerequisite. This is a coordinated
milestone using the existing IDs below, not another task numbering scheme.
ACK owns the EM contract, full interpreter, native ports and supplier packages;
Cowgol and CrispBASIC own their language lowering, complete consumer packages
and adoption receipts. Each PR names the responsible maintainer/reviewer.

| Deliverable and owner | Dependencies | Acceptance before advertising it |
| --- | --- | --- |
| Versioned full-interpreter product — ACK (EM01, EM05, SC01/SC02) | Existing EM44 contract; audit native `util/int` and hosted adapters | One maintained semantic core built for native and Wasm hosts, explicit image/profile/runtime/API versions, predictable incompatible-version refusal, console/files/arguments/clock/trap behavior, matching expected-output fixtures and preserved EM22/24/44 compatibility. Package a usable standalone runner, not only an internal compiler stage. |
| Modern desktop SDK and runner — ACK (SC04/SC05/SC07/SC08, EM05) | Full-runtime contract; host portability fixes and dependency closure | Compile, install, relocate and execute from extracted packages in all six cells below. Native Windows full-interpreter services need an actual port; Apple Silicon needs actual native build/run evidence. Compiler-host support and emitted-target support are recorded independently. |
| Complete external-EM consumer path — Cowgol/CrispBASIC with ACK (EM02/EM03/EM05, SC03/SC07) | Qualified EM44 runtime; consumer supplier pin and every required stage | Start with Cowgol 8/16/32-bit static-workspace programs and CrispBASIC compact checked32. In native CLI, Node, Chromium, Firefox and WebKit: source → EM or compact C bridge → ACK encoding/optimization/link → linked EM44 → full runner. Exact output, status, files and deliberate semantic failures agree. Include every frontend/runtime asset and prove offline operation; rich EM04 retains its separate semantics gate. |
| Bounded execution and shared debugging — ACK and consumer adapters (SC02/SC06, EM01/EM05) | Versioned runtime/session and source maps | Count EM execution work with an instruction budget, including a defined policy for host operations; retain deadlines/cancel for blocking work. Native and Wasm adapters support the first unoptimized source-level breakpoint/step/frame/value scenarios, stale-map refusal and clean restart. Trace output alone is not a debugger. |
| Durable SDK, runner and named application releases — each supplier/consumer (SC04/SC05/SC07/SC08) | Above product's actual host/profile gates, not all future W64 work | Source-bound immutable assets, complete dependency/notices inventory, package verification, relocation, fresh-machine launch, signed/attested release verification and downstream receipts. CI retention downloads remain evidence rather than the permanent distribution interface. |

The [standalone runner](FULL-EM-RUNNER.md) accepts linked EM22 and EM44 images.
Its [hosted package replay](https://github.com/CrispStrobe/ack/blob/5df8dd17d1ade9977fa38b0c71459092a4381bbd/doc/audit/2026-12-04/standalone-em-runner/candidate-175292eb/hosted-wasm/README.md)
records the Linux and portable archive hashes, parent SDK, version refusal,
instruction-budget stop, recovery and five-host execution. The
[combined qualification](https://github.com/CrispStrobe/ack/pull/168) also
covers driver stage selection with the standalone runners.

The first release may cover a smaller explicitly named passing host set, with
remaining cells marked planned. Completing the desktop milestone requires
all six; release notes must never infer a cell from a neighboring OS or ISA.
Current ACK releases may be mutable. Pin the digests from the independently
verified qualification artifact for subsequent downloads. The [RC1 publication
audit](audit/2026-12-17/rc1-publication.json) records that check.

Use the [detailed release acceptance](RELEASING.md#planned-desktop-release-qualification)
for SDK, runner and application assets.

| Native compiler/runner host cell | Evidence boundary at this checkpoint | Next required gate |
| --- | --- | --- |
| Linux x86_64 | The `a6f6d90a` intake records a passing Linux build and extracted compiler-package gate with a retained CI archive. | Separately package/run the versioned full interpreter and consumer applications; publish durable verified SDK/runner assets. |
| Linux AArch64 | No six-cell qualification or durable package established here. | Native build, full EM execution, dependency/relocation tests and release assets on AArch64; an x86 emulator run is separate evidence. |
| macOS x86_64 | Prior Intel-host build qualification has its own source receipt. | Current-source SDK and full-runner build/run, relocation, minimum OS/runtime contract and signed/notarized release verification. |
| macOS ARM64 (Apple Silicon) | Not qualified by the prior Intel run; unassigned/cancelled jobs are not compiler failures. | Prioritize native Apple Silicon build/run and full-runner portability, then extracted SDK/application and signing gates. |
| Windows x64 | Candidate CI builds an installer; actual installation/full-runtime execution is not established by that artifact. | Native full-interpreter port, clean install/launch/relocation/uninstall, process/resource controls and verified signed release. |
| Windows ARM64 | Separate planned host and runtime port. | Native ARM64 toolchain/SDK/runtime qualification; record emulation separately and deliver an ARM64 asset only after execution passes. |

The full interpreter remains useful for language development, cross-language
semantic regression, historical software, teaching and reproducible application
execution without waiting for a native backend on each host. Measure startup,
download, memory and execution cost on representative programs; it is not a
promise of native performance or of host access to every service. EM44 gives
this milestone a stable first data model. Exact64 values (W64-1), wide-address
models (W64-2) and native64 outputs (W64-3) can follow their own acceptance gates.

Keep `util/emvm` as a separately versioned constrained product: the compact
integer-only EM22 host/UART routes retain their memory, pointer and service
limits. Share only interfaces and implementation pieces that fit measured
budgets; a full desktop interpreter release must not silently enlarge an MCU
profile or convert a compact VM artifact into a full-EM claim.

## Original planning evidence and useful differences

The planning baseline is ACK
[`ea20570b`](https://github.com/CrispStrobe/ack/tree/ea20570b4f8c89230c24812a943c06126b7b3759),
Cowgol
[`967d2cd4`](https://github.com/CrispStrobe/cowgol/tree/967d2cd42d8f3afe20ab582e8c6c1451bfbd35e5),
and CrispBASIC
[`d9d2bca7`](https://github.com/CrispStrobe/crispbasic/tree/d9d2bca72dffa72494dcc6e4711b8d82bd0e1c63).
Publication preflight on 3 December 2026 observed ACK #128 (DOS386 loader and
package regression) merged into `main` at
[`13eee468`](https://github.com/CrispStrobe/ack/commit/13eee468bcae3f8374efb3413ed8f4cd4b340a1b),
while `default` remained at the original planning base `ea20570b`. The matrix
counts below retain qualifying source `51c3e61b`; the published compiler package
retains `4c9ee7a2`. Neither receipt automatically qualifies #128's changed code.
ACK #127 (bounded MINIX68K C execution) and Cowgol #57/#58 remain open at this
checkpoint. Reconcile current branches and source-bound qualification again
before implementation; this documentation update adds no execution evidence.

**Subsequent ACK intake, 3 December 2026:** the reconciled source is
[`c0dd3410`](https://github.com/CrispStrobe/ack/commit/c0dd3410151a26ff5bafe4da09079b84b85b78c2),
preserving #128 and the later #132 assembler wrapper (`ac6deb31`) and #130
external-EM contract (`c0dd3410`). #130 supplies the bounded native EM44 pilot
described under [EM01](#em01), without closing that complete task. Open #127
remained at `a6d738d9` and open #131's i51 floating-runtime work at `a6db722a`;
their implementation is excluded from this reconciliation. The earlier
planning/preflight observations above retain their original identities.
Subsequent W64-1 work is recorded in the
[integer boundary audit](W64-INTEGER-BOUNDARIES-2026-12-03.md) and the
[EM transport/language inventory](W64-EM-TRANSPORT-2026-12-03.md), with separate
source identities and qualification gates.

| Repository | Existing strength to preserve and share | Scope that must remain explicit |
| --- | --- | --- |
| ACK | Frontends, EM, optimizers, machine backends, platform/startup libraries and language runtimes have separate responsibilities. Native and Wasm compiler packages produce compared target bytes, and source/artifact receipts retain failed controls. | Seven language families, 23 maintained platforms and 148 advertised language/platform pairs are not a claim that every program executes. The full hosted matrices at qualifying source `51c3e61b` have 592 comparisons, 460 checked executions and 132 exclusions per host. Full EM22/24/44 interpreters already exist in native and Wasm builds. |
| Cowgol | Its typed frontend and backend split, portable C route, small runtime contracts, owned CP/M tools and complete CP/M browser build offer incremental models for portability and packaging. | The catalog has 23 public paths; the normal aggregate has eight. Generated C, complete CP/M output and final application Wasm are different products. Firmware SDK routes and optional references have distinct dependencies. |
| CrispBASIC | An interpreter and independent compiled route provide useful semantic oracles; compact C89 and rich C99 profiles make feature and resource tradeoffs visible. | Its 34 application routes and 18 logical GPIO profiles count different things. Artifact builds, AVR/RP2040 adapter execution and physical hardware are separate evidence. BBC BASIC semantics do not become ACK BASIC semantics. |

Sources: [ACK capability catalog](../wasm/targets.json),
[DOS386 evidence](WASM-DOS386-MATRIX-2026-12-03.md),
[Cowgol catalog](https://github.com/CrispStrobe/cowgol/blob/967d2cd42d8f3afe20ab582e8c6c1451bfbd35e5/doc/brickwright-targets.json),
[Cowgol browser contract](https://github.com/CrispStrobe/cowgol/blob/967d2cd42d8f3afe20ab582e8c6c1451bfbd35e5/doc/brickwright-wasm.md),
[CrispBASIC application targets](https://github.com/CrispStrobe/crispbasic/blob/d9d2bca72dffa72494dcc6e4711b8d82bd0e1c63/COMPILATION-TARGETS.md)
and [firmware routes](https://github.com/CrispStrobe/crispbasic/blob/d9d2bca72dffa72494dcc6e4711b8d82bd0e1c63/COMPILING-BOARDS.md).

## Sequence and ownership

Repository names below identify ownership responsibilities, not an assignment
to a particular person. Each implementation PR names its reviewer, affected
profiles, supplier revision and expected evidence before changing code.

| Stage | Work | Prerequisite and exit |
| --- | --- | --- |
| 0. Scope and contracts | SC01–SC08 inventory; EM01 contract; W64-1 audit | Preserve existing profiles and receipts; publish exact supported and refused behavior before consumers rely on a new contract. |
| 1. Small end-to-end proofs | EM02 Cowgol integer pilot; EM03 compact BASIC bridge; SC02/SC03 shared fixtures | EM01 profile and runtime contract; compare expected output on full EM44 and one existing native ACK target. |
| 2. Exact wide values and public integration | W64-1 implementation; EM05 browser ingress/runner; SC04–SC08 delivery work | Complete signed/unsigned64 paths, honest capability metadata, bounded lifecycle and source-bound artifacts; existing EM22/24/44 gates remain passing. |
| 3. Rich language and native reuse | EM04 rich BASIC lowering; EM06 mixed-language/native qualification; W64-4 adoption | W64-1 where rich values require it, proven runtime semantics, ABI compatibility and resource measurements. |
| 4. Wider machines | W64-2 word/pointer/address64; W64-3 Linux x86_64/AArch64 | Versioned image/object contracts and a measured ABI/backend plan precede each qualified machine route. macOS/Windows have separate ports. |

Existing correctness defects, remaining target execution and external debug
integration continue in [PLAN.md](../PLAN.md); the new program does not declare
them solved or make unrelated hardware work a prerequisite for the first EM
pilots **or W64-3 desktop output**. W5–W9 desktop slices may progress in
parallel with unrelated MCU/retro work as their specific model/ABI gates pass. Independent schema, dependency, packaging and documentation work can
proceed in parallel. Each staged gate can produce a useful release.

## Shared engineering work

### SC01

**Capability, target and profile schema.** Owner: all three repositories; ACK
coordinates the common vocabulary and each repository owns its adapter.
Dependencies: inventory first; schema versioning feeds every EM/W64 task.

ACK's first [declared data-model adapter](TARGET-DATA-MODELS.md) derives the
23 native platforms' default EM/C storage layouts, checks source/package
descriptor identities and publishes an additive versioned capability extension.
The earlier storage/package/layout results at `08dbcd67` and `2bb507e4`
are source-bound qualification of that increment. The earlier six-route
`0f35b2f2`/`9a850f69` checkpoint has local controls and a bounded test overlay.
The `b41bc840`/`68ea90ee` composition preserves those focused inputs and
imports #146; its full qualification and retained-artifact audits now pass.
The [4 December continuation](EM64-QUALIFICATION-2026-12-04.md) now
reconciles all pending candidates with newer main #152/#153 and repair #150;
its current-source qualification and integration are recorded separately. Complete
semantic, dependency, resource and evidence fields, and the Cowgol/CrispBASIC
adapters, remain in the tasks below.

- [ ] Map existing ACK `wasm/targets.json`, Cowgol's target catalog and
  CrispBASIC's application/profile inventories into a shared interchange
  schema. Keep native manifests authoritative; migrate incrementally through
  adapters instead of requiring a simultaneous catalog rewrite.
- [ ] Record source dialect, compiler host, output ISA/OS/board, frontend and
  lowering route, object/image format, word/pointer/integer/float widths,
  signed/unsigned overflow and conversion policies, alignment/endianness,
  runtime/provider ABI and dependency identities. Distinguish application
  route IDs, logical board profiles and compiler build paths.
- [ ] Represent acceptance, object build, link, emulator/OS execution, browser
  execution and physical-device evidence independently, with explicit
  exclusions, resource budgets and source/artifact/runner references.

**Done when:** round-trip adapters preserve existing information; inconsistent
widths, stale receipts, an unknown schema/profile and a logical simulation
mislabelled as firmware fail validation. A consumer can choose EM44 versus a
native route without interpreting prose or treating a CPU name as an ABI.

### SC02

**Console, time, GPIO, graphics and session ABI.** Owner: runtime maintainers
in all three repositories, with downstream machine owners for their adapters.
Dependencies: SC01; EM01 for EM bindings; extend existing services first.

- [ ] Compare ACK's existing `modules/src/em_hostio` file/clock/terminal
  abstraction, Cowgol's `bw_*` contracts and CrispBASIC's language-facing
  operations. Specify version negotiation, byte I/O and EOF, arguments and
  environment, file ownership, errors, monotonic clocks, events and quotas.
- [ ] Define adapters and language bindings with explicit string/buffer
  ownership and initialization/teardown. Start with console/time on one hosted
  and one already qualified small-machine route. Add GPIO pin/latch/read and
  interrupt/timer reservations per named board; graphics/turtle operations
  require their own supported-operation and resource profiles.
- [ ] Share lifecycle scenarios: fresh memory/files each run, bounded output,
  deadline/instruction limits, cancel, worker crash, restart, concurrent
  sessions and clean disposal. Keep deterministic test clocks separate from
  actual wall-clock/device timing.

**Done when:** common observable traces pass through each language adapter;
unsupported operations fail predictably; binary bytes, EOF, clock wrap,
pending input cancellation and repeated runs cannot leak state. GPIO model,
CPU-emulated firmware and physical-board results remain separately labelled.

### SC03

**Semantic regression catalogue and comparable benchmarks.** Owner:
CrispBASIC leads language-oracle organization; ACK and Cowgol own their
semantics, minimized cases and target measurements. Dependencies: SC01 for
arithmetic vectors; SC02 for host/service trace comparisons.

- [ ] Catalogue licensed, minimized cases by semantics rather than original
  project: evaluation order, signed/unsigned bounds, shifts, division,
  conversions, arrays, bounds, strings, calls/recursion, exceptions/traps,
  I/O, startup, stack/heap and optional floating point. Reuse ACK's regression
  receipts, Cowgol's portable/backend probes and CrispBASIC's interpreter/
  compiler differential approach; compare only overlapping defined behavior.
- [ ] Retain exact expected output and failure purpose. Document BBC BASIC,
  ACK BASIC, C and Cowgol differences instead of changing expected results
  to make unlike languages agree. Report corpus acceptance, link and execution
  denominators separately and retain nonredistributable source provenance.
- [ ] Establish a small benchmark set with equal algorithms, data, numeric
  contracts, I/O accounting, optimization levels and memory budgets. Record
  code/data/stack/heap sizes, execution work or cycles, host time, startup and
  browser download cost; keep raw observations and named baselines.
- [ ] Compare ACK i51's linker-proven static frames/overlay selection with
  Cowgol's whole-program workspace and call-graph analysis. Scope reusable
  liveness, worst-case stack and main/ISR overlap checks per backend; measure
  them before extending optimization. Preserve stack-frame fallback or a
  clear refusal for recursion, unknown indirect calls, coroutine switches and
  interrupt nesting. For CrispBASIC, include owned string/array lifetimes and
  error unwinding in any storage-reuse proof.

**Done when:** a known-wrong result and optimizer defect are detected; failed,
unsupported and out-of-capacity cases remain visible; every speed/size ratio
has a mutually passing denominator and reproducible target configuration.

### SC04

**Provider identity, staged publication and reproducible packages.** Owner:
each repository's build/release code; ACK supplies archive-order and complete
toolchain identity lessons, Cowgol supplies owned-tool/bootstrap separation.
Dependencies: SC01 and source inventory; supports SC07/SC08.

- [ ] Audit runtime archives and linker search order, generated tables,
  selected providers and startup libraries. Define deterministic ordering
  without sorting across intentionally ordered provider groups. Bind the
  provider choice and every shipped compiler/runtime file to a manifest.
- [ ] Adopt content-addressed provider/cache identities from Cowgol where
  applicable: include selected tool/provider bytes, wrappers, flags/options,
  runtime inputs and profile, rather than trusting a path, size or mtime.
  Test replacement with different bytes at the same path/size/mtime and
  changes in wrapper or options to prove cache invalidation.
- [ ] Split generation, bootstrap, compilation, link, packaging and publication
  into reproducible stages. Test clean and dirty source identities, path/time
  differences, archive metadata, generated-file drift and bootstrap rebuilds.
  Use the smallest relevant independent rebuild; distinguish payload equality
  from byte-identical complete packages and host closures.
- [ ] Qualify extraction/relocation, hidden original staging directories,
  required host libraries, package notices and offline worker assets before
  publication. Preserve immutable version/source tags and compatibility
  manifests; publish a new package when content changes.
- [ ] Validate newly built/generated outputs in staging before atomically
  replacing the advertised artifact. Test failed builds, partial writes and
  interrupted publication; preserve the prior valid artifact and diagnostics.

- [ ] Deliver separately identified compiler SDK, full-interpreter runner and
  named application assets for the six desktop cells. Version source/profile/
  runtime compatibility; test relocated and offline use without build-tree
  fallbacks. Implement native installation, release signing/verification and
  independent rebuild receipts as specified in [RELEASING.md](RELEASING.md).
  Hash final signed assets and distinguish reproducible unsigned payloads from
  time-dependent signatures or notarization records.

**Done when:** reordered directory enumeration cannot select a different
provider; stale, omitted or modified payloads fail verification; an extracted
package works at a new path; a deliberate partial publication cannot be
advertised as complete. Record unresolved Windows installation, macOS
relocation and ARM64 host gates instead of inferring them from archive bytes.

### SC05

**Default production and optional/reference dependencies.** Owner: each
repository; component maintainers review proposed replacements. Dependencies:
SC01/SC04 inventories; this work does not change existing licensing policy.

- [ ] Inventory build tools, bootstrap compilers, dynamically linked host
  libraries, runtime providers, SDK/board packages, shipped assets, execution
  engines and black-box references separately, including versions, source
  provenance, notices and redistribution terms.
- [ ] Set the normal production goal to qualified, permitted MIT/BSD/Apache
  components. Keep GPL and other copyleft toolchains, SDKs and engines explicit
  optional/reference paths rather than silent production prerequisites;
  inventory and replace remaining nonmatching defaults through reviewed tasks
  with output, semantic and clean-package parity gates.
  This is planned dependency work, not a claim that the current default
  dependency closure already meets that goal.
- [ ] Describe the actual default route before evaluating replacements.
  ACK's BSD-style top-level notice does not classify every tool/runtime;
  current GNU build prerequisites are distinct from shipped target bytes.
  Cowgol's owned CP/M tools do not make all SDK firmware routes or the installed
  host dependency closure permissive by implication. Keep reference compilers
  and test engines explicitly optional where that is their actual role.
- [ ] Prioritize a dependency replacement only with a measured portability,
  licensing or maintenance benefit and a conformance/byte comparison plan.
  Consider owned stages, LLVM and portable C routes where applicable; a new
  ACK EM-to-C backend requires its own feasibility decision. Preserve notices
  and clean-room boundaries during any replacement.

**Done when:** a generated inventory distinguishes default production,
optional target, bootstrap, test-only and reference roles; an omitted runtime
or host-library dependency is detected; claims agree with each package's
actual closure. Replacements retain output/semantic gates and documented
fallbacks; no blanket project-wide license conclusion substitutes for review.

### SC06

**Source debugger and stepper protocol.** Owner: all three repositories;
ACK owns EM/native metadata adapters, consumers own UI integration.
Dependencies: SC01/SC02, EM01/EM05 for the EM session.

- [ ] Inventory existing ACK `lin`/`fil`/debug messages, full-interpreter
  trace/stop/dump facilities and i51 `-Gline`/spec-004 maps. Reuse CrispBASIC's
  native POSIX C99 debugger protocol lessons. Cowgol needs source maps and a
  stepper; neither those existing mechanisms nor an EM trace alone proves a
  shared browser source debugger.
- [ ] Specify session/source/artifact IDs, breakpoints, pause/continue,
  step-in/over/out, call frames, locations, typed value/memory inspection,
  output/events and termination. Address optimized-out values, static frames,
  coroutines, interrupts, separate address spaces and immutable source maps.
- [ ] Use exact wide-value serialization and cancellation/restart semantics;
  start with one unoptimized full EM44 profile and implement native and Wasm
  adapters over the same versioned core. Port host services for Windows and
  Apple Silicon as required; defer optimized/machine-specific stepping until
  the initial source/frame/value contract is proven.
- [x] Supply deterministic EM instruction budgeting through native `em_int -n`
  and the Wasm `instructionLimit` field, with exact-boundary and recovery
  controls ([#138](https://github.com/CrispStrobe/ack/pull/138)).
- [ ] Extend that budget to report executed work/trap locations consistently. Define accounting across calls and host operations,
  pause/resume and repeated sessions; retain wall deadlines and worker/process
  termination for blocked I/O. Test infinite loops, budget boundaries, pending
  input, cancel while paused, unknown opcodes and recovery without stale state.

**Done when:** the same protocol scenarios work in the first two independent
adapters; stale maps, invalid addresses, lost workers and unsupported stepping
fail explicitly. Breakpoints map to executed source lines; optimized code does
not invent values; existing i51 debug behavior and external ucsim work remain
separate measured gates.

### SC07

**Exact-source qualification and downstream adoption.** Owner: each supplier
repository and the consuming repository; ACK coordinates a receipt mapping.
Dependencies: SC01, SC03 and SC04; applies at every promotion.

- [ ] Agree fields for source/tree/dirty identity, toolchain and provider
  manifest, fixtures, flags/profiles, artifact bytes, runner/configuration,
  expected/actual output, exit/trap, bounds and raw observations. Keep existing
  receipt versions readable through adapters and retain failed controls.
- [ ] Test malformed inputs, wrong expectations, stale bytes, wrong runtime,
  missing services, timeouts and artifact substitution. A successful host
  process, package upload or generated intermediate alone cannot close a
  guest-execution gate.
- [ ] Promote ACK in Cowgol/CrispBASIC and downstream editors only through
  their own pinned supplier updates and consumer regressions. Reconcile open
  changes first; preserve source and qualification boundaries after merge.
  The DOS386 repair merged in #128 demonstrates why DOSBox evidence and the
  actual Brickwright FreeDOS/CWSDPMI environment need independent coverage.
  Preserve its own source/package evidence; earlier `51c3e61b` matrix receipts
  and the published `4c9ee7a2` package do not qualify the changed loader.

**Done when:** a consumer verifies the exact supplier package it uses and
rejects a changed runtime, fixture or runner; target-specific failures remain
failures; a reviewed integration has matching source, artifacts and current
consumer evidence. A plan update never silently changes a consumer pin.

### SC08

**Generated status and approachable documentation.** Owner: each repository;
shared schema maintainers define the common fields. Dependencies: SC01/SC07.

- [ ] Keep READMEs oriented to purpose, architecture, build/use examples,
  present capabilities and limitations, with history and attribution. Keep
  release/PR chronology and raw audit detail in linked evidence records.
- [ ] Generate current capability/status tables and task/evidence indexes
  from validated metadata. Link exact source receipts, label planned work,
  preserve historical documents and make stale-status checks part of updates.
- [ ] Include every active PLAN/roadmap entry point in a documentation
  coverage check, with one canonical ID per shared task and local ownership.

**Done when:** documentation generation is deterministic; a changed profile,
missing evidence link or stale planned/delivered claim is detected; examples
are checked against an identified package without implying wider support.

## EM integration work

### EM01

**Publish and qualify ACK's external EM contract.** Owner: ACK, reviewed by
Cowgol and CrispBASIC. Dependencies: SC01/SC03; first integration gate.

**Bounded implementation progress:**
[#130](https://github.com/CrispStrobe/ack/pull/130), implementation head
`513321930ef8b3249ceb4cea0df62386f042d5fc`, is merged at `c0dd3410`.
The [native external-EM guide](EXTERNAL-EM.md), enforcing wrapper and live
fixtures establish an initial EM44 profile with explicit C startup/runtime
and interpreter/Linux i386 destinations. Its PR records three unit and ten
live checks for exact output/status, optimization, compact encoding and
profile/header/runtime refusals. Those recorded results retain their source
scope; this documentation reconciliation creates no new execution evidence.
The full checklist below remains open, including clean-package examples,
broader invalid-input/trap and ABI controls and complete model compatibility. Public
browser ingress/runner work remains [EM05](#em05).

Merged #133/#135 supply the bounded EM44 browser ingress, public full runner
and publication gate; #140 adds Wasm EM22/CP-M. Native EM22/CP-M (#137) and
pc86 (#141) are also merged. #144 adds Wasm compilation to PC86 boot images;
execution checks use the native emulator, with no public PC86 browser runner.
Each retains its own source-bound profile evidence; none completes the broader
EM01 ABI/malformed-input matrix. EM24 and additional native destinations remain
separately qualified work.
The shared native/Wasm full-runtime version and desktop packaging work are
part of the integrated delivery milestone above.

The implementation already distinguishes three formats: textual EM `.e`,
compact EM modules (`.k`, optimized `.m`/`.g`), and the linked EM executable
load image produced by `em_ass`. The full interpreter executes the linked
image, not arbitrary textual EM. Native targets lower EM through their machine
backend and platform linker/runtime. See [frontend stage rules](../lib/descr/fe),
[driver manual](../util/ack/ack.1.X), [EM assembler manual](../util/ass/em_ass.6)
and [EM emitter API](../modules/src/em_code/em_code.3X).

- [ ] Document supported suffix/driver/stage combinations, object/archive
  formats, external symbols, relocations, `mes 2` word/pointer declarations,
  constants/data layout and version checks. State which stages are shipped
  natively and in the browser package and how optional optimization is chosen.
- [ ] Publish a first **full EM44** consumer profile (4-byte word and pointer),
  an EM22/EM24 compatibility matrix, and native `linux386` profile. Specify
  integer, floating, endian/alignment, address-space, call/frame/return and
  trap semantics. Word width is not a promise of every arithmetic width.
  EM is target/profile-specialized; do not promise one image for all targets.
- [ ] Provide tiny externally emitted modules and library/link examples:
  console, calls, arrays, helper calls and one mixed-language function. If
  selecting C startup/runtime, verify the existing `$main` entry convention,
  `cal`/caller cleanup/`ret`/`lfr`, initialization and cleanup. Other language
  startup and string/runtime conventions require explicit adapters.
- [ ] Audit floating representation and optional instructions, signed minimum,
  division/remainder and overflow traps. C startup's selected trap mask is
  part of the ABI; preserve each consumer language's semantics with checks or
  helpers. Record source/debug messages and runtime capability metadata.

**Done when:** source-supported driver examples are actually run from a clean
package; readable-to-compact-to-linked-to-executed and native-lowered results
agree with independent oracles. Mismatched word/pointer profile, missing entry,
bad relocation, unsupported opcode, malformed image, divide-by-zero and
overflow controls fail predictably. Legacy inputs keep their documented ABI.

### EM02

**Cowgol direct EM backend.** Owner: Cowgol; ACK owns contract fixes.
Dependencies: EM01, SC01/SC03; W64-1 only for advertised wide operations.


**Bounded consumer progress:** Cowgol's direct EM44 emitter/linker/runtime
(#61), mixed-language qualification (#62), and subsequent #63–#67/#69 work
are merged. At the 16:24 CET intake, `main` and `master` both point to
`22204bb6e8a3c0590780bb56f2b40b8851bf8fe7`; #62's `2f9e77d9` head is an
ancestor, not work isolated on another default branch.

The original [#62 qualification](https://github.com/CrispStrobe/cowgol/pull/62)
records **48 programs and 144 live executions** in its named interpreter/
native routes, with the original integration observed at `6b3572c5`.
Those measurements retain that source boundary; they do not automatically
qualify later runtime or model changes. Preserve the 8/16/32-bit integer,
static-workspace and no-recursion language contract.

Native EM22 work through #66 and its file-error repairs in #69 are integrated.
The [Cgen close/bootstrap work in #68](https://github.com/CrispStrobe/cowgol/pull/68)
and [pc86 EM22 qualification in #70](https://github.com/CrispStrobe/cowgol/pull/70)
also merged. Their evidence retains its own source and execution scope.
Complete portable/browser packaging, 64-bit consumption and broad desktop
qualification remain open.

The [trusted Cowgol/C EM44 qualification](audit/2026-12-17/cowgol-em44-offline.json)
uses the pinned Cowgol frontend, backend, linker and runtime to emit readable
EM44 from the original interoperability fixture. ACK compiles the helper and
links the EM44 load image. This exercises the C calling convention in both
directions, a negative argument and workspace updates through a callback.

- [ ] Complete portable/package qualification of the existing EM emitter
  through Cowgol's typed frontend/COB/backend and target/archlink integration. Preserve type information,
  static workspace and call-graph reasoning; do not add a separate parser or
  route direct emission through the C backend merely to reach EM.
- [ ] Extend byte/word/32-bit, conversion, control-flow, procedure, array
  and console/runtime qualification across the advertised packages. Preserve Cowgol's
  defined wrapping/shift/division behavior with checks/helpers where EM
  differs; reject unsupported widths/features before producing a false success.
- [ ] Compare the direct route against existing native/C routes, then add
  exact64 via the agreed helpers/instructions, source maps and native target
  profiles. Keep complete artifact production and intermediate EM separate.

**Done when:** a pinned Cowgol toolchain produces externally linkable EM44
modules, a full EM executable and one qualified native artifact; recursive
Cowgol inputs remain refused, and address-taken procedures preserve current
workspace/call-graph rules. Arrays, overflow and signed-minimum cases behave
correctly. Packaging includes every required supplier stage/runtime.

### EM03

**CrispBASIC compact bridge.** Owner: CrispBASIC; ACK owns compiler/runtime
regressions. Dependencies: EM01 and existing compact-profile semantics.


**Bounded consumer progress:** CrispBASIC main
`a46472e6835824469250a5584f7e8c3cb4f4f70a` is the
[#74](https://github.com/CrispStrobe/crispbasic/pull/74) merge and includes
#68 through #74. The earlier
[#73](https://github.com/CrispStrobe/crispbasic/pull/73) checkpoint at
`929b813348cb180917da95a5babfbf533310119c` supplied the compact signed32 C89
bridge: export EM44 `.e`, then link that module with the C runtime for full
`em_int` and Linux i386 comparisons. Its **six live EM cases** and the
[109-test compact workflow](https://github.com/CrispStrobe/crispbasic/actions/runs/47072098009/job/144133840821)
retain their original source/fixture identities; the latter is not 109 EM
cases and neither count qualifies later source by inheritance.

The composed expression/EM44 validation work #74 merged.
[#77 compact EM22](https://github.com/CrispStrobe/crispbasic/pull/77) also
merged and retains its own narrow-word/pointer and execution gates.
Documentation #75 and IDE #76 merged separately.
Complete corpus/provider/source-map/distribution gates, rich EM04 and the
full browser producer chain remain open.

- [ ] Qualify the existing compact C89-to-EM44 route and native comparison
  across the advertised packages, then separately qualify EM22 with
  its own narrow-word/pointer and capacity contract. Preserve checked signed32
  arithmetic, static arrays, literal strings, control flow and GOSUB semantics.
- [ ] Keep target exit/byte console helpers, runtime startup and error messages
  explicit; preserve checks even when the ACK target's native `int` differs.
  Verify the generated C contract and package/worker dependencies end to end.
- [ ] Retain compile-time refusal of floating point, dynamic strings, user
  PROC/FN, INPUT/DATA/GPIO and other features outside the compact profile.
  Adding a target does not expand the language subset.

**Done when:** interpreter/reference expectations, generated C, EM44 execution
and one native target agree for supported fixtures; overflow, division by
zero, array bounds and unsupported syntax remain correct failures. Existing
CP/M/DOS/PDP-11 compact routes stay passing.

### EM04

**CrispBASIC shared lowering and rich EM runtime.** Owner: CrispBASIC, with ACK
for EM/runtime operations. Dependencies: EM01/EM03, SC02/SC03 and W64-1.

- [ ] Introduce or extend typed lowering shared by the rich C and EM emitters;
  preserve the existing interpreter as an independent semantic oracle. Assess
  the generated C99/runtime dependencies before choosing any C bridge; the
  rich runtime cannot be assumed compatible with ACK's current ANSI-era C.
- [ ] Implement exact tagged signed64 values, with unsigned helper operations
  where required, binary64 operations/conversions, dynamic strings and ownership, arrays,
  procedures/functions, GOSUB/control stacks, DATA/INPUT and error unwinding.
  Inventory allocation, memcpy/memory operations, math, setjmp/longjmp or
  equivalent mechanisms and per-target resource costs.
- [ ] Stage console and language semantics before GPIO/graphics; publish
  reduced profiles for small targets only with explicit feature rejection.

**Done when:** the language regression catalogue compares interpreter, C and
EM results including boundary errors, evaluation order, allocation failure,
string lifetime and floating cases. Full EM/native rich support is advertised
only for passing profiles; EMVM and small MCUs keep their measured limits.

### EM05

**Browser EM ingress, stages, runner and complete consumer toolchains.** Owner:
ACK for EM package/API; Cowgol/CrispBASIC for their complete browser routes.
Dependencies: EM01, SC02/SC04/SC07; EM02/EM03 for consumer proofs.


**Bounded implementation progress:** merged #133 adds `.e`/`.k` EM44 input,
packaged `em_encode` and `createEmRunner()` over the existing full interpreter.
Its gate has 25 request controls and 13 live Node checks, plus a recorded local
Chromium smoke; see [EXTERNAL-EM.md](EXTERNAL-EM.md) and
[the gate source](../tests/wasm/external-em.mjs). Merged #135 makes that
qualification part of Wasm publication. The remaining items extend this
working route; they do not reimplement or describe it as absent. Merged #138
adds deterministic instruction budgeting and #140 adds packaged EM22/CP-M
compilation/execution with per-model targets. #144 adds Wasm compilation to PC86
boot images; execution checks use the native emulator, with no public PC86
browser runner. The original 25/13 counts above retain their original EM44
source identity; newer controls have separate receipts.

The [same-image Cowgol/C replay](audit/2026-12-17/cowgol-em44-offline.json) used
the public ACK compiler and Wasm runner from Node and from a restarted
Chromium profile with the installer server shut down. The standalone Linux
interpreter ran the identical 1,421-byte image. Withholding
`cowbe-em44.wasm` stopped the Cowgol loader and left the qualification
service worker without a complete cache or controller. The probe used a
fixture-specific cache harness and direct Cowgol stage access for trusted input.

- [ ] Produce a separate external-EM Wasm profile for Cowgol. Build and package
  only the driver, encoder, optimizer, destination tools, full interpreter,
  CP/M runner, and C startup and libraries used by the six supported
  EM22/EM44 destinations. Check both the physical modules and the decoded
  virtual filesystem. The general ACK distribution retains its language
  frontends. The external-EM profile must reject mixed C requests unless a
  separately qualified profile ships its C frontend and headers.
- [ ] Carry the Joypace termcap attribution with every Wasm distribution
  containing the C library member. Track individual component grants and
  link evidence before approving an offline consumer release. Qualify both
  models from the produced package, explicit unsupported requests, and fresh
  recovery. The [combined-source stage traces](https://github.com/CrispStrobe/ack/blob/85ff56357d4283d1d6e68e2af95bdc4266e1463e/doc/audit/2026-12-04/standalone-em-runner/combined-85c8e414/driver-stages.json)
  record genuine level zero and level one for pure C and mixed C/EM on EM22 and EM44.

- [ ] Complete the existing bounded `.e`/`.k` API's stage and compatibility
  inventory, including versioned profile/runtime capability fields, optional
  decode/inspection and optimizer paths. Verify all actually required files
  in the published manifest; do not assume native driver stages are packaged.
- [ ] Extend the existing public full-EM runner into the shared versioned
  native/Wasm runtime product, preserving the delivered instruction budget
  and adding bounded host operations and SC06 debugging.
  Preserve argument/file/console limits, fresh sessions, cancellation and
  errors. Keep the integer-only compact `emvm` host and CP/M worker distinct.
  Add explicit external EM input/model/runtime selection to the editor. Its
  supported language frontends already offer linked-image download and Run
  for advertised EM22/EM44 targets and preserve the CP/M execution route.
- [ ] Run the complete external-EM pipeline in Node, Chromium, Firefox and
  WebKit against the exact published bytes, with source/runtime identities,
  byte equality where meaningful, independent output/status/file oracles and
  every required negative control. A Chromium smoke or compiler-only matrix
  does not replace the new Firefox/WebKit runner gate.
- [ ] Make complete browser builds include the selected consumer frontend,
  ACK stages, startup/runtime files and final artifact verification. Preserve
  intermediate-output APIs, but do not label generated C or EM as a complete
  application Wasm build. Direct Wasm application output is a separate backend
  decision; interpreted EM execution is already a useful route.

**Done when:** native, Node and the three desktop browser engines agree on
named EM/consumer programs; offline installation includes all assets; malformed
images, stale provider manifests, cancel/deadline/output limits, worker restart
and concurrent runs have negative controls. Unsupported mobile/webview paths
remain unqualified.

### EM06

**Native outputs and mixed-language ABI qualification.** Owner: ACK for backend
and platform contracts, Cowgol/CrispBASIC for emitted modules and bindings.
Dependencies: EM01–EM04 as applicable, SC03/SC07; W64 tracks for wide profiles.

- [ ] Prove EM44 plus native Linux i386 first, then select EM22/24 and existing
  DOS/CP-M/8051 targets by feasibility and resource evidence. Match each target's
  word/pointer/float model when emitting modules; link libraries compiled for
  that exact profile.
- [ ] Qualify exported/imported functions, arguments/results, signed/unsigned
  conversions, arrays/pointers, globals, alignment, structs/descriptors where
  supported, callbacks, recursion, startup/exit and error propagation. Specify
  adapters rather than assuming different language strings or exception
  machinery share representation.
- [ ] Verify native backend coverage for every emitted operation or helper;
  keep unsupported capabilities explicit. ACK objects remain distinct from
  arbitrary GCC/Clang/SDCC objects; any foreign object/ABI bridge is separate.
  A selected fixed-signature C ABI/OS service shim can be qualified first;
  inspect calls and callbacks both ways, alignment, buffer ownership and
  missing-library/ABI negatives. A console pass does not qualify SDL/GUI.

**Done when:** independently compiled consumer and ACK-language modules link
and execute in both call directions for the named ABI, with exact artifacts
and negative mismatch controls. New targets require their own runtime and
capacity evidence, even when the EM compiler path already works.

## Complete 64-bit program

The four tracks below deliberately distinguish **64-bit integer values**,
**64-bit machine words/pointers/addresses**, **native 64-bit ISA output**, and
**consumer adoption**. A compiler hosted on a 64-bit OS proves none of the last
three. Binary64 floating point is also a separate numeric type. The adopted
EM44W desktop profile uses **four-byte words/eight-byte pointers**, LP64 on
Linux/macOS and LLP64 on Windows; it is not an all-eight-byte-word ABI.

[W5–W9 desktop-native implementation slices](WIDE-MODEL-TASKS.md#native64-desktop-implementation-slices-open-unless-cited-as-qualified)
are the detailed DoDs for this track. Modern graphical applications instead
use [CrispBASIC CBAPP C99/Clang](https://github.com/CrispStrobe/crispbasic/blob/main/COMPILED-APP-ROADMAP.md)
and [Brickwright NA](https://github.com/CrispStrobe/brickwright/blob/main/docs/NATIVE-APP-COMPILATION-ROADMAP.md);
ACK native64 is **not** their prerequisite. Compiler SDK, full EM runner,
ACK-generated console executable, GUI application and signed distribution
remain independent output/qualification states.

### W64-1

**Exact signed and unsigned 64-bit values throughout the toolchain.** Owner:
ACK; consumer semantics reviewed by Cowgol/CrispBASIC. Dependencies: EM01 and
SC03; may initially use existing EM22/24/44 and native small-target models.

Type and operation coverage across languages and targets remains partial:
Linux i386's descriptor declares an 8-byte `long long`, while the full
EM22/24/44 C descriptors do not. The bounded full-interpreter increments
below qualify exact I8/U8 initializers, comparisons, unsigned/signed
arithmetic, shifts and integer/floating conversions in the full interpreter.
Frontend type admission, native-target conversions and small-target helpers
retain separate requirements; eight-byte result storage and binary64
support alone do not qualify them. Audit
[Linux i386's descriptor](../plat/linux386/descr),
[EM44's descriptor](../plat/em44/descr), [integer dispatch](../util/int/text.h),
[integer arithmetic](../util/int/do_intar.c),
[conversions](../util/int/do_conv.c) and the existing runtime helpers first.

**Bounded audit progress:** [#134](W64-INTEGER-BOUNDARIES-2026-12-03.md)
repairs C constant-folding and existing i386/m68020 runtime/codegen defects.
[#149](EM64-VALUES-2026-12-03.md) adds full-EM constants/comparisons and
[#151](EM64-UNSIGNED-2026-12-03.md) adds unsigned arithmetic. Their complete
histories, SC01 and the i51 volatile repair are reconciled with current main
in the [4 December qualification continuation](EM64-QUALIFICATION-2026-12-04.md).
The delivery table in [PLAN.md](../PLAN.md) links the final hosted runs. Earlier
source and package receipts remain in the increment reports. The earlier
[EM inventory](W64-EM-TRANSPORT-2026-12-03.md) retains its original transport,
refusal and language-mapping observations. Later full-EM increments include
signed add/subtract/negate, multiplication, shifts, `CII`, `DVI 8`,
[`RMI 8`](EM64-SIGNED-REMAINDER.md),
[unsigned-to-signed `CUI`](EM64-UNSIGNED-TO-SIGNED-CONVERSIONS.md) and
[signed-to-unsigned `CIU`](EM64-SIGNED-TO-UNSIGNED-CONVERSIONS.md); their
current gates are linked from [P0-5](../PLAN.md#p0-5-finish-exact-signedunsigned-64-bit-values-w64-1).
[`CIF`/`CUF` integer-to-floating conversion](EM64-INTEGER-FLOAT-CONVERSIONS-PLAN.md)
is integrated in #365, and [CFF](EM-FLOAT-CONVERSIONS.md) in #368 with
its original public-artifact audit now complete. [CFI/CFU](EM-FLOAT-INTEGER-CONVERSIONS.md)
is integrated in #371 at `2efed95d`. It defines truncation, signed
range checks, finite modulo results, nonfinite recovery and independent
width validation. Its [qualification](audit/2026-12-14/em-float-int-qualification.md)
retains the full push, actual native host widths, fresh installed SDK and
all 15 public exact64 steps from run `49227404325`
(`success`). The [completed original public-artifact audit](audit/2026-12-14/em-float-int-public-followup.md)
verifies all four engines, 3,108 executions, 1,656 EM24 refusals and 1,392
returned cores; the broader workflow passed. The complete language/target matrix,
formatted I/O, exact serialization, small-target helpers and explicit
capacity refusals below remain open. Default C long-long admission and
native target ABI work are not delivered by these full-interpreter increments.

The [current complete SDK candidate](audit/2026-12-14/release-publication-891e676b.md)
includes all five conversion increments and the PE32 correction at fixed
source `891e676b`. Its full source CI, fresh installed-Linux SDK replay and
fresh release-package Node replay passed. Complete platform package
qualification and version-tag publication remain open; historical browser
results retain their original implementation-source identities.

- [ ] Produce a signed/unsigned operation matrix for every frontend, EM
  encoder/decoder/assembler, optimizer, interpreter, native backend and
  runtime. Audit the existing Linux i386 long-long path before reuse; trace
  literals, constant folds, loads/stores, calls/results and formatted I/O.
  Define C long-long support first and document each other language's actual
  wide-type mapping or explicit unsupported status.
- [ ] Specify exact literal/constant/data encodings and 64-bit signed and
  unsigned add/subtract/multiply/divide/remainder, comparisons, bitwise
  operations, shifts and sign/zero extension. Select instruction extension
  versus ABI-stable helper lowering per model after compatibility analysis.
  Validate `INT64_MIN`, `UINT64_MAX`, overflow, shifts outside range and
  signed minimum divided by minus one against each language's contract.
- [ ] Extend frontend parsing/type checking/constant folding, EM textual and
  compact representations, assembler/linker constant handling, peephole and
  global optimizers, full-interpreter dispatch/stack/return paths and native
  backend legalization. Optimizations must preserve traps and defined wrapping
  behavior; no host `long` size assumption may truncate a target value.
- [ ] Implement exact helpers for existing 8/16/32-bit targets where native
  operations are unavailable, including ABI/caller preservation, arithmetic,
  conversions to/from binary32/binary64, and checked or wrapping variants as
  required. Audit runtime headers, `stdint`, varargs, integer printf/scanf,
  memory/alignment, library build selection and compiler-generated helpers.
  Small memory models keep their pointer/address bounds and capacity gates.
- [ ] Carry exact values through files, manifests, debugger/worker messages,
  JSON and any browser UI. Specify decimal/hex strings or explicit limbs and
  JavaScript BigInt conversion; do not round through JavaScript Number beyond
  its exact integer range. Preserve signedness and reject malformed encodings.

**Done when:** independent big-integer oracles and boundary/property fixtures
cover all operations, conversions and serialization above/below 2^53 and at
signed/unsigned64 limits. Native/Wasm, optimized/unoptimized, constant/runtime
and helper/instruction routes agree under the selected semantics. Existing
EM22/24/44 images and old language/target fixtures retain their ABI and results;
unsupported target capacity produces a clear refusal rather than truncation.

The [combined qualification continuation](EM64-QUALIFICATION-2026-12-04.md)
keeps exact64 values and unsigned arithmetic source-bound across native hosts,
Node and three browsers. Public EM24 remains an explicit unexecuted refusal.
The [installed-handler qualification](https://github.com/CrispStrobe/ack/blob/8213899be4ab7b547084c7f64681e6a81d82ca83/doc/audit/2026-12-04/w64-installed-traps/README.md)
adds real guest `SIG` and `RTT` for both unsigned eight-byte division operations.
It checks masked and handled execution, trap 6, stack recovery, one-shot reset
and reinstallation on the plain and two optimized EM paths.

The [logical shift qualification](audit/2026-12-05/w64-logical-shifts/README.md)
covers `SLU 8` and `SRU 8` with word-sized counts 0–63. Signed full-EM
[multiplication](EM64-SIGNED-MULTIPLICATION.md), [left shift](EM64-SIGNED-LEFT-SHIFT.md),
[conversion](EM64-SIGNED-CONVERSIONS.md), [division](EM64-SIGNED-DIVISION.md),
[remainder](EM64-SIGNED-REMAINDER.md),
[unsigned-to-signed conversion](EM64-UNSIGNED-TO-SIGNED-CONVERSIONS.md) and
[signed-to-unsigned conversion](EM64-SIGNED-TO-UNSIGNED-CONVERSIONS.md)
have their own operation reports. [CIF/CUF](EM64-INTEGER-FLOAT-CONVERSIONS-PLAN.md)
now supports eight-byte inputs. Floating-source conversions, formatted I/O
and native64 targets keep separate acceptance work.

### W64-2

**64-bit word, pointer and address models with versioned images.** Owner: ACK,
with consumer/runtime review. Dependencies: W64-1, EM01 and SC01/SC04.

- [ ] Define new data-model profiles separately from existing `em22`, `em24`
  and `em44`: sizes of char/short/int/long/long-long, words, data/code pointers,
  `size_t`/`ptrdiff_t`, alignment, endian order and floating types. Decide names
  and ABI versions after the format audit; a proposed `em88` is not a shipped
  profile. Model addressability and practical allocation limits separately.
- [ ] Audit every offset, size, symbol, label, relocation, stack/frame pointer,
  program counter, section length and archive/image header throughout the
  driver, EM tools, optimizers, object library, linker, converters, interpreter
  and native backends. Version structures whose fields cannot safely hold the
  new model; specify capability negotiation and legacy read/write behavior.
- [ ] Add new startup/runtime libraries and interpreter layouts without
  changing old model layouts. Check address arithmetic, separate instruction/
  data spaces, bounds, heap/stack collision, argument/environment encoding and
  dynamic memory behavior on both 32-bit and 64-bit compiler hosts.
- [ ] Specify a browser strategy explicitly: emulated wide addresses or a
  separately qualified Wasm memory64 build, with bounded real memory. A 64-bit
  guest address model does not promise a browser can allocate its full range.

**Done when:** large synthetic offsets/relocations round-trip exactly; overflow,
truncation, mixed-model linking, malformed lengths and unsupported image
versions are rejected. New-model interpreter examples and runtime tests pass;
legacy image/object readers and packages preserve compatibility or give the
documented refusal, never silently reinterpret a new format.

### W64-3

**Native 64-bit backends and platform ports.** Owner: ACK; downstream projects
own eventual target adoption. Dependencies: W64-1/W64-2 contracts, the
**existing-target EM06 ABI pilot** and
SC03/SC07. Initial named goals: **Linux x86_64 and Linux AArch64**, qualified
separately. Their order follows a backend/ABI feasibility review.

- [ ] Scope instruction selection, register allocation/cost models, assembler
  syntax, relocations, ELF output, startup, stack alignment, calling convention,
  narrow/wide arguments/results, floating registers, varargs, structs,
  callbacks, syscalls and language runtimes for each ISA/platform ABI.
- [ ] Choose owned versus external assembly/linking components using SC05's
  inventory and measured feasibility. A backend directory, successful assembly
  or Linux executable header is not complete platform support.
- [ ] Build/link/run C first, then qualify every advertised language/runtime
  profile, mixed-language boundary and consumer route. Add emulator and actual
  compatible-host gates with independent expected output and failure controls.
- [ ] Progress **macOS ARM64 (W8a)** as a separately qualified AArch64/LP64
  OS/ABI port once the AArch64 code-generation proof passes; complete Linux
  AArch64 release qualification is not required first. **macOS x86_64 (W8b)**
  depends on W6 and its *own* Darwin x86-64 ABI/platform. Qualify Mach-O64,
  startup, runtime, selected library bridges, debugging, real native CPU
  execution and optional signed/notarized distribution per architecture.
  Legacy `osx386`/`osxppc` and Rosetta are not native64 Intel evidence.
- [ ] Stage **Windows x64 (W7)** after W6 codegen and W4 LLP64, independent
  of Intel macOS; **Windows ARM64** is a later separate cell, not a prerequisite.
  Qualify the Microsoft x64 ABI, PE32+ or pinned external linking, runtime/
  CRT/system APIs, exception/unwind, loader, native x64 console execution
  and debugging before calling signed GUI application packaging complete.
  A Windows-hosted compiler or EM runner is useful before either native-output
  backend exists and does not qualify it by implication.
- [ ] Consider Linux RV64 and FreeBSD only through the gated platform
  selection below. They do not delay the initial Linux/macOS/Windows program;
  no new target is advertised on the strength of an ISA name or cross-build.

**Done per advertised OS/CPU and product cell:** ACK-generated native console
artifacts have reproducible source-to-code/link/run evidence, correct 64-bit
data/pointer behavior, working runtime/ABI fixtures and package receipts.
An application-library bridge and GUI host have distinct acceptance gates;
Stack/register corruption, relocation overflow, ABI mismatches and unsupported
OS services have negative controls. Old 32-bit targets remain regression-clean;
unimplemented OS/ISA combinations remain planned in the catalog.

### W64-4

**Consumer adoption and cross-model regression.** Owner: Cowgol/CrispBASIC for
language/runtime changes, ACK for supplied profiles. Dependencies: W64-1 first;
W64-2/W64-3 only when selecting those models/targets, plus SC07.

- [ ] Map Cowgol integer widths and wrapping/shift rules and CrispBASIC's
  exact tagged values/checked profiles onto qualified wide operations/helpers.
  Preserve compact signed32 as a separate useful profile. Decide how each
  rich runtime handles binary64 conversion and values outside its exact range.
- [ ] Add explicit target/profile selection, compiler/runtime version gates,
  source/debug metadata and exact browser serialization. Keep 64-bit values
  on 16/32-bit machines distinct from 64-bit-address or native64 targets.
- [ ] Run shared boundary, ABI, memory/resource, semantic and benchmark
  fixtures across EM22/24/44 with helpers, the new wide-address model and each
  qualified native64 target. Promote pinned supplier packages only after
  consumer-specific regressions pass.

**Done when:** supported consumer features match their independent reference
semantics at every advertised width; wrong runtime/profile versions fail;
small targets reject infeasible programs with measured reasons. Public target
tables show integer width, pointer width, output ISA and execution evidence
separately, with no automatic promotion from one passing model to another.

## Selective platform additions

Use SC01, SC02, SC03, SC05, SC07 and EM06/W64-3 as applicable; these are
conditional extensions of existing tasks. ACK owns a feasibility proposal,
the consuming project supplies a named application/use case, and the platform
maintainer owns the loader/runtime and execution receipt. A useful existing
hosted EM route is preferable to an unqualified new target checkbox.

| Candidate | Admission and acceptance gate |
| --- | --- |
| Linux RV64 | After the Linux x86_64/AArch64 ABI approach is proven, select the exact ISA/extensions, LP64 data/call ABI, ELF/startup/system binding and dependency providers. Require meaningful consumer demand, actual linked application execution, wide arithmetic/ABI negatives and native or separately labelled emulator evidence. It is not the existing RV32 firmware route. |
| FreeBSD | Name the initial CPU architecture and minimum OS release. Reuse an ISA backend only after separately implementing FreeBSD loader, startup, system/library ABI, runtime and packaging; execute on FreeBSD. Linux ELF success is insufficient. |
| RP2350 / Pico 2 | Select a concrete board and **Cortex-M33 or Hazard3 RISC-V** architecture, as exposed by the [manufacturer's architecture description](https://www.raspberrypi.com/products/rp2350/). Specify boot/flash or SRAM delivery, toolchain/SDK roles, interrupt/UART/GPIO ownership, memory/stack budgets and language subset. Require actual firmware bytes and bounded model execution, then a physical-board receipt before a hardware-support claim. This remains a separate MCU feasibility task, not part of 64-bit address/native64 support. |

Admit a port only with a maintainer, demonstrable user benefit, a permitted
normal-production dependency route, measurable scope and independent
failure/semantic tests. Unproven candidates remain planned; repeat existing
language and consumer gates before adding them to a supported catalog.

## Completion record for each implementation increment

Keep the task IDs above stable. A completion entry names the implementation
commit, changed components, supplier and consumer revisions, actual profile,
fixtures and expected outputs, applicable CI, raw artifact/runner identities,
negative controls, remaining failures and documentation updates. Link the
entry from the owning local plan and capability manifest. Preserve older
receipts; qualification of one revision never silently qualifies later code.

The first documentation checkpoint covers scope only. The immediate useful
implementation order is EM01/SC01 and the W64-1 audit, then small EM02/EM03
proofs, followed by verified wide operations and complete browser integration.
Rich language/runtime and wider machine work advance at their recorded gates.
