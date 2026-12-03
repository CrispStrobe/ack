# ACK development plan

Status: active; foundation audit completed on 2026-11-29. A1–A3 and B1–B2
are complete in the audit integration. The foundation audit's compiler, runtime,
and package qualification is bound to `f0a71544`; its closing changes only record
evidence and plan status. Later qualification is recorded separately below.
This file is the maintained roadmap for the CrispStrobe fork.
Completed work needs linked evidence; an unchecked step is a proposal, not a
support claim.

**Current priority (2026-12-03): implement and qualify the bounded
[MINIX68K C pilot](doc/WASM-REMAINING-EXECUTION-PLAN.md).**
Its [implementation continuation](doc/WASM-MINIX68K-PILOT-2026-12-03.md)
is saved in PR #127. Clean runner/harness source `de76f10e` passes all four
existing C cells, 29 independent controls and the process-cleanup regression.
Independent source/raw-byte audit and complete portable replay also pass.
Remote CI and guarded delivery remain open; the complete 28-cell MINIX matrix
is a later scope.
The [candidate review](doc/audit/2026-12-03/minix68k-pilot/delivery-review/README.md)
verifies all 8,006 implementation entries unchanged from `de76f10e` through
the retained-evidence candidate `8855f2c3`. Concurrent PR #128 (`632f934d`)
repairs the DOS386 loader's full stack-pointer initialization. Its independent
source/reassembly review is retained separately; the changed executable bytes
require fresh package and DOS execution qualification before integration.
DOS386 PR #126 is delivered at `ea20570b4`, with the exact reviewed candidate
tree and both remote `main`/`default` refs verified. The
[delivery receipt](doc/audit/2026-12-03/dos386-matrix/delivery-review/completed-delivery.json)
records the non-forced alignment and fresh complete retained-byte replay. The
[DOS86 continuation](doc/WASM-DOS-MATRIX-2026-12-03.md) passes all applicable
CI and independent retained-byte audits at `7da0314f`: every full host has
592 cells, 432 checked executions and 160 explicit exclusions, including all
24 unchanged DOS86 cells. Its compiler/runtime payloads match the preceding
qualified package. PR #125 was observed merged externally as `5c3d21e9`, with
both `main` and `default` already aligned at that checkpoint. The
[delivery review](doc/audit/2026-12-03/dos86-matrix/delivery-review/completed-delivery.json)
verifies the exact reviewed candidate tree and unchanged qualified implementation.
The [DOS386 continuation](doc/WASM-DOS386-MATRIX-2026-12-03.md) passes all five
applicable CI jobs and the independent original-artifact audit at `51c3e61b`.
Every full host has 592 cells, 460 checked executions and 132 exclusions,
including all 52 DOS86/DOS386 cells. The audit verifies 364 raw DOS observations,
32 protocol groups, 16 real adapter controls, the separate remote 64-case
Occam gate and unchanged package assets/payloads. Portable full retained replay also passes;
delivery is complete at `ea20570b4`; the separate local Occam timeout failures are preserved.

**Completed delivery:** PR #123 merged at observed checkpoint `4d6f67e0`,
and `default` advanced from `4ce1a9b1` without forcing. The
[delivery receipt](doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/delivery-review/completed-delivery.json)
records both remote refs aligned at that checkpoint on 3 December 2026 at
00:16:32 CET. The merge tree equals reviewed candidate `fbef38a7`; all 7,995
implementation entries remain those of qualified source `4c9ee7a2`.
Subsequent documentation closeout preserves this observed delivery boundary.

[PR #121](https://github.com/CrispStrobe/ack/pull/121) was qualified before
integration at `d2da1324`. Its delayed main workflows have now completed, and
the downloaded broad WASM artifact has passed independent retained-byte
verification. Their independently built packages match across all 145
non-manifest assets, 551 decoded payloads and 218 complete normalized runtime
archives; the predecessor's separate published release is also verified.

[PR #122](https://github.com/CrispStrobe/ack/pull/122) subsequently merged as
`4c9ee7a2d19df66f12568a034bdc3f3c14e91806`, changing the shared C frontend's
odd-sized local-initializer copy and adding its regression. The existing
[documentation PR #123](https://github.com/CrispStrobe/ack/pull/123) included
that complete main history; no implementation branch was replayed. Its
`ci:compiler` label requested macOS and Windows checks on the combined source,
which ordinary main pushes skip. The qualified source's Linux, numerical and
both consumer jobs have passed. Its Linux package/relocation, Windows installer
bytes, and source-addressed public WASM release have passed independent audits.
A focused replay of the new local-initializer regression passes six native/WASM
binary comparisons and twelve checked execution observations, including the
deliberately failing controls. The separate Windows compiler job has also
passed all eleven steps on the verified equivalent implementation, and its
installer bytes are audited; that multi-host aggregate remains failed after
the arm64 macOS failures. Full WASM run `46962273125` also passed all 69
steps at reconciliation source `2f2f75c6`, whose 7,995 implementation leaves
equal main. Its independently audited package matches the published `4c9ee7a2`
package across all 145 non-manifest assets, 551 payloads and 218 normalized
archives. The original-main full WASM run `46960853697` has now also passed
all 69 steps. Its independently downloaded artifact passes source, membership,
retained-byte and release comparisons at exact source `4c9ee7a2`; the two
full runs retain their own identities. The bounded Intel macOS retry
[46987421479](https://github.com/CrispStrobe/ack/actions/runs/46987421479), job
`143844855144`, has passed all 14 steps at exact compiler source `4c9ee7a2`.
Its [independent artifact audit](doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-retry/audit/retry-audit.json)
verifies all five artifacts, the exact original script and 17 ordered command
traces. The [source reconciliation](doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-retry/audit/source-inventory-reconciliation.json)
checks all 9,140 regular files and eight symlink targets against pinned Git,
retaining the observed symlink permissions separately from Git's canonical
inventory. Qualification and guarded delivery of this implementation are
complete. The two
arm64 attempts ended before runner assignment, and first Intel run
`46979284131` reached its 30-minute job limit; those failures remain preserved.
The successful retry qualifies Intel macOS only.

The [delivery record](doc/WASM-DELIVERY-2026-12-02.md) separates the completed
candidate results, the resumed `d2da1324` audit and the `4c9ee7a2` gates.
The guarded alignment advanced from PR #108's earlier `4ce1a9b1` delivery;
the published package remains bound to source `4c9ee7a2`. The
[archive-order report](doc/WASM-ARCHIVE-ORDER-2026-12-02.md)
retains its original source identities. Historical interruption records describe
what was unavailable then; they are not current workflow status. Physical
hardware, mobile/webviews and cross-host reproducibility remain separate work.

The dated checkpoints below preserve their original source identities and
outstanding gates at that time; the delivery record above gives current status.

**Earlier completion checkpoint (2026-12-01): WebAssembly hosting for every
feasible maintained language/platform pair.** Read the [completion continuation](doc/WASM-COMPLETION-2026-12-01.md)
for current scope and gates. Clean source `4d9cb494` completes the 148-pair
matrix across all 23 maintained targets, including EM24: Node, Chromium,
Firefox and WebKit each pass 592 native-byte comparisons, 408 checked target
executions and 184 explicitly unexecuted cells. Its package and repaired
embedding/offline gates are independently verified. It restores both Algol data
models, compact/full EM Occam, CP/M and VideoCore Occam, and fixes the ABI,
range/trap, narrow-store and file defects exposed by real execution. Occam now
has an explicit profile on every maintained target, including DOS, PC BIOS,
Z80, constrained V7 files and all five 8051 destinations. Component
receipts are preserved separately from the clean combined-package gate.
[PR #68](https://github.com/CrispStrobe/ack/pull/68) and its closing reconciliation
preserve PR #63 through `573334e4` and main through `ce51d6d6`, including
PRs #88–#92. The new PR #63 runner/builder work is covered by the canonical
runner, builder adapter and portable backend output buffer already in `4cfe2bbb`;
its ancestry is retained without replaying older compiler or harness files.
The [PR #91 integration review](doc/PR91-INTEGRATION-REVIEW-2026-12-01.md)
separates the new small-board Pascal/memory changes from the verified package.
Fresh source `4cfe2bbb` passes the complete 592-cell native and Node matrices,
all 592 native/Node byte comparisons, 408 checked executions per host and the
expanded native interrupt/Pascal/small-board gates. Each matrix separately
records 184 unexecuted cells. The [recovery closeout](doc/WASM-RECOVERY-2026-12-01.md)
binds these results to that source and package; closing changes add documentation
and retained evidence only.
The macro converter retains independent exact-byte and rejection controls;
its original failures and subsequent PR #84 reconciliation remain recorded.
PR #83's clearer documentation structure is adapted to the current catalog.
After PR #81 merged upstream during review, its public single-source API and
build command are reconciled as [compatibility adapters](doc/WASM-I51.md) to
the canonical compiler, with bounded defines and strict positive comparisons. [PR #82 integration](doc/PR82-INTEGRATION-REVIEW-2026-12-01.md)
preserves the 8051 runtime repairs, corrects subnormal comparisons and qualifies
the changed binary32 ABI separately. [Measured RAM profiles](doc/I51-MATRIX-CAPACITY-2026-12-01.md)
replace unexecutable STC12 M2/BASIC and STC15 BASIC console examples with real,
checked integer programs, and every i51 matrix fixture now requires execution.
Source is saved incrementally to the remote PR branch. The verified `4d9cb494`
package passes the complete compiler/browser/runner gates, including the
repaired Occam embedding fixture. The
[recovery evidence](doc/audit/2026-12-01/wasm-recovery/summary.json) preserves its
source and package identities. Final integration CI/browser gates and guarded
main/default delivery remain open. The
[original embedding failures](doc/audit/2026-12-01/embedding-repair/README.md)
retain their original revision boundaries and failure status.

**MIPS reproducibility continuation (2026-12-01):** the
[scoped follow-up](doc/WASM-MIPS-REPRODUCIBILITY-2026-12-01.md) repairs the
unordered assembler keyword generation recorded during recovery. Its regression
exercises independent legal Lua traversal orders and exact instruction-rule
expectations. Clean source `8df61430` passes all 12 table controls, 31 builder
tests, all 23 selected-target build-graph checks, and all 28 Linux MIPS
native/Node artifact comparisons and checked executions per host. A separate
28-cell retained-compiler comparison preserves executable bytes and output;
12 freshly regenerated table/parser/native/Wasm files are byte-identical.
The [source-bound evidence](doc/audit/2026-12-01/mips-reproducibility/summary.json)
and runnable MIPS-only package retain that exact revision. PR #93 adds a fresh
single-target CI gate and repairs a Windows-only Git tree lookup in its test
harness, with the original failure retained. Final required remote
qualification and delivery remain open alongside PR #68. The earlier 148-pair
receipts retain their own identities and scope.

**Current-main reconciliation (2026-12-01):** [the continuation record](doc/WASM-MAIN-RECONCILIATION-2026-12-01.md) preserves main through PR #94 in `5927b059`, retaining the complete language/target profiles and the earlier regression repairs. The new small-board RAM bounds are reconciled with the preserved 32-byte interrupt reservation. A real-driver/converter gate checks 45 below/at/above DATA+BSS cases and all five linked startup contracts; a deliberate `0xc0` regression produces six independently detected false acceptances. The raw prototype evidence is retained separately from fresh combined-source CI and package qualification. PR #93 remains the subsequent deterministic MIPS continuation; At that checkpoint, PRs #95/#96 remained with the separate 8051 session.

**Code-memory integration (2026-12-01):** while the fresh combined package at
`c8d8746c` completed all 592 native/Node comparisons and 408 checked executions
per host (184 explicitly unexecuted cells each), PR #96 merged independently
into main at `f3c8709f`. The other session integrated it into the canonical
WASM branch at `52d10674`; that merge history is adopted. The
[code-memory reconciliation](doc/WASM-CODE-MEMORY-RECONCILIATION-2026-12-01.md)
repairs new assembly writes that bypassed the portable output buffer and adds
independent placement checks for the code window. Earlier receipts retain
their source identities; fresh qualification of this changed runtime and its
preserved 32-byte interrupt reservation remains required.

**Integrated predecessor, qualification still separately recorded:** The [CP/M execution continuation](doc/WASM-CPM-RUNNER-2026-11-30.md)
adds a bounded application worker and explicit editor Run action. Clean source
`0317e3c3`, reconciled with main `9f79aabb` and offline PR #55 through `848203c3`,
passes local compiler, four-host execution and three-engine cold-offline gates.
Its 45-file package and raw evidence are retained: 116 application executions
and 252 runner controls across Node/Chromium/Firefox/WebKit, plus 21 actual
cold-offline editor executions. PR #57 was merged externally as `bb92962b` before its full native gate passed.
Current combined qualification and conditional main/default delivery are tracked
in [PR #63](https://github.com/CrispStrobe/ack/pull/63).
Mobile/webview qualification remains open. Subsequent main `f04b0523` (PR #51's
second-round i51 changes) is reconciled in `65e35622`; its changed paths are
disjoint from the measured Wasm build closure. The package remains bound to
`0317e3c3`, while final CI must qualify the combined source.

**Earlier compiler-only boundary:** Lane E hosts C, Pascal, Modula-2 and ACK BASIC through the existing
`ack` driver, targeting CP/M at `-O0` and `-O1`. The
[four-language continuation](doc/WASM-LANGUAGES-2026-11-30.md) records the
candidate's exact source, package and delivery status. The hosted-compiler CI
gate at integrated main `92e02dc9` passes 29 cells in each of native ACK, Node and Chromium: 87
expected-output executions, 58 hosted/native byte comparisons, and 62 API
controls in each JavaScript host. These are fixed-fixture results, not
language-wide conformance or equivalence guarantees for arbitrary programs.
The separate application harness passes editor compilation, cancellation,
diagnostics and downloads in Chromium, Firefox and WebKit; its narrower
single-source `-O0` results are recorded per engine. The verified downloaded
package passes the 18 CP/M file controls and binary-output regressions for both
EM optimizers. All 34 non-manifest distribution files and 68 decoded target
payloads match the separately qualified `bf7e6db1` CI package; that earlier
implementation also has its own local/CI comparison. Manifest provenance and
ZIP hashes differ. PR #43 was merged externally at 15:40:48 UTC as
`2a5a8d25`, while full native gates were still pending; its Git tree is
identical to `bf7e6db1`. PR #48 then merged as `92e02dc9`, creating a newer
source boundary. Its Wasm run `46453096033` passed and the downloaded artifact,
retained executables and editor downloads were independently verified. This
is not an all-green-before-merge result.
See [closing PR #52](https://github.com/CrispStrobe/ack/pull/52) for current
full native CI, closing documentation and default-branch status. The
[offline continuation](doc/WASM-OFFLINE-2026-11-30.md) in
[PR #55](https://github.com/CrispStrobe/ack/pull/55) reconciles the newer Pascal
and backend changes and implements verified package caching and a cold-browser
gate with the HTTP origin stopped. Its qualification is in progress; mobile
and embedded-webview qualification remains open. The local three-engine
offline receipts are preserved at `987dd0ae`; the later readback safeguard and
fixed Playwright bundle have their own controlled development evidence.
Final integrated CI and delivery remain tracked in PR #55. The
[Wasm architecture and API guide](doc/WASM.md) defines the supported interface.

**Earlier C pilot evidence:** the [historical report](doc/WASM-2026-11-30.md)
separates the original local
candidate `939e81fc9`, intermediate `b77ff7ce` (Wasm pass, Windows failure),
fully checked follow-up `603b3f41`, and integration `e5bc9361`. All seven
required workflow runs and ten active jobs passed for `603b3f41`. PR #36
integrated at `e5bc93612715136cf468a62a9aa6f9636b0ef435`, which also includes
seven files of concurrent Linux MIPS/PowerPC `stat` work. Its Wasm distribution
has a separate integrated-source qualification.
Node 22.16.0 and Chromium 145.0.7632.6 produce 14 hosted artifacts identical
to their native references. All 21 native and hosted programs pass the
expected-output CP/M runner gate, and both JavaScript hosts pass 28 API controls.
The integrated source's CI and closing delivery gate is tracked in
[PR #52](https://github.com/CrispStrobe/ack/pull/52). Subsequent work prioritizes
the remaining application/browser and offline qualification before unrelated
native distribution or numerical-compatibility work.
Broader A4 repairs and B3 distribution work remain open; they do not block
this route unless a concrete defect affects its own qualification.

The [numerical and host-filesystem follow-up](doc/REPAIRS-2026-11-29.md)
completes A4's decimal-conversion substep and A5's host-filesystem repairs,
reviews concurrent PRs #15/#16, and qualifies the extracted Linux package route.
All six workflows passed at `8ef2b7bd`; closing changes only record documentation
and evidence. The [follow-up validation record](doc/audit/2026-11-29/followup-validation.json)
and [full relocation receipt](doc/audit/2026-11-29/followup-relocation.json) bind
those results to exact source and package identities. Other A4 steps and B3
remain open.

The [IEEE constants and signed-zero follow-up](doc/IEEE-CONSTANTS-2026-11-30.md)
completes A4's scoped binary32/binary64 constant and signed-zero repair,
including EM emission and C runtime comparisons on linux386/linux68k. All six
workflows passed at `ed1c6d4c`. The
[qualification report](doc/IEEE-CONSTANTS-2026-11-30.md#qualification) and
[validation record](doc/audit/2026-11-30/validation.json) bind those results to
the exact compiler revision and source tree. A4 remains open for integer/scanner
work. This phase does not close package distribution, fresh DOS/CP/M guest
execution, interpreter, browser, or hardware qualification.

The [integer scanner follow-up](doc/SCANF-INTEGER-FIELDS-2026-11-30.md)
removes the hidden 512-character limit for ANSI C integer `scanf` fields,
preserving explicit widths, counts, suppression, and unread input with bounded
storage. All six workflows passed at `3c045fa4`, and PR #22 is merged. The
later combined integration, including concurrent BASIC/MIPS changes, README
history, and direct MIPS zero-pattern controls, passed all six workflows and
nine active jobs at `7b60771b`. The
[final qualification record](doc/audit/2026-11-30/scanner/qualification-7b60771b.json)
binds those results to the exact source tree. Documentation checkpoint
`c7db2828` preserves all qualified implementation, test, script, and workflow
content; see the [content-identity record](doc/audit/2026-11-30/scanner/closing-content-identity.json).
The subsequent PR #26 merge adds separate BASIC DATA/MCG work. Its four-path
delta is [inventoried independently](doc/audit/2026-11-30/scanner/later-integration-7262fb55.json)
and is outside those qualification runs.

The [integer printf follow-up](doc/INTEGER-PRINTF-2026-11-30.md) removes the
128-digit integer precision cutoff and signed `LONG_MIN` negation. All six
required workflows and nine active jobs passed at `eb8c7e668`, and PR #28 is
merged. The [qualification record](doc/audit/2026-11-30/printf/qualification.json)
binds native sanitizers, target execution, retained-compiler comparisons, and
verified packages to that exact source tree. These fresh runtime gates also
cover the PR #26 changes already present in the starting main; earlier
qualifications retain their own revision boundaries. Closing checkpoint
`1be5aad9c` changes documentation and evidence only; the
[content-identity record](doc/audit/2026-11-30/printf/closing-content-identity.json)
verifies all 7,237 remaining tree entries are unchanged. Broader A4
compatibility and B3 remain open.

The [audit ledger](doc/AUDIT-2026-11-29.md) records verified defects, regression
commands, qualification results, and remaining limitations. Its
[branch inventory](doc/audit/2026-11-29/branch-inventory.json) preserves the
starting heads. The [validation record](doc/audit/2026-11-29/validation.json)
binds passing runs and verified package hashes to exact source identities.
New integer-library work in PR #13 appeared during the audit
and is included in the reviewed integration; it was not an overlooked PR in
the initial inventory.

## Purpose and boundaries

**ACK is a multi-language compiler toolchain bringing established programming
languages to retrocomputers, modern hosts, and future embedded targets.**

Develop the shared Amsterdam Compiler Kit infrastructure so improvements can
serve C, Pascal, Modula-2, and ACK BASIC. Preserve the historical manuals and
attribution. Keep ACK useful independently of Brickwright, with the native
`ack` driver as the supported command-line interface. Integration helpers should
describe and qualify that driver, rather than become a competing compiler driver.

The current implementation priority is **hosting ACK in WebAssembly for
in-app and browser use**. The initial C/CP/M pilot has expanded to a candidate covering seven language
families and every feasible maintained language/platform pair.
Correctness, honest qualification, approachable documentation, and controlled
artifacts remain requirements for that route. Wider language coverage and
additional hardware proceed through their own gates; passing a build is not
a release-quality claim.

Three separate WebAssembly questions must remain separate:

1. Hosting existing ACK compiler stages in WebAssembly to emit existing target
   executables (first browser milestone).
2. Running EM programs in a maintained interpreter or translated runtime.
3. Generating WebAssembly application output from ACK.

Likewise, an architecture backend, a platform runtime, a board support package,
and a tested application route are different deliverables.

## Baseline and evidence policy

The starting fork head is [`e1fe53f9`](https://github.com/CrispStrobe/ack/commit/e1fe53f9305e1bdd5b7a6c5c3191d2b2ce469712),
32 commits (including merges) beyond upstream
[`f735f094`](https://github.com/davidgiven/ack/commit/f735f09412f2a6902dfd815b1be36ba8c3ac294e).
All 12 fork PRs present at the starting inventory were already merged. The
fork-specific `ci/scoped-qualification-20261129` and
`codex/ack-language-plan-20261129` tips are included in that history. The other
62 historical branch heads exactly match upstream; they are preserved history,
not pending fork implementations to combine indiscriminately.

At that baseline, Linux build, DOS/CP/M compilation, and i386/m68k runtime CI
passed. The inherited Windows autorelease built its installer but failed to
force-update `dev`. No published fork release existed at audit start.

Every qualification statement must identify:

- Compiler revision and source-tree identity, including dirty state.
- Language/dialect, target platform/ABI, optimization flags, and fixture hashes.
- Stage: source accepted, object produced, linked, executed, output checked.
- Runtime/emulator version and configuration, bounded run, exit status, expected
  output, actual output, and artifact hashes where execution is claimed.
- Known limitations, failing controls, and untested cells separately from passes.

The earlier eight integer-console DOS/CP/M smoke passes apply to compiler
`3c843306` and repaired bw-board `f9164caa`, not automatically to a later compiler
or every program in those languages. CP/M floating point remains unsupported in
that route. Integer overflow observations are not conformance passes. The DOS
floating-loop probes require an execution environment that implements the
generated x87 operations before compiler behavior can be qualified.

The C corpus figures supplied for planning (2,757 sources, 2,683 unique contents,
14 configurations, 11,644 / 13,370 successful object compilations) are historical
research measurements, not fresh execution results. Any public documentation
must link a reproducible report before treating those counts as current.

## How to execute this plan

Each step below should fit a reviewable PR or a short series of dependent PRs.
Before implementation, name the affected language/platform cells and a
regression oracle. Save working checkpoints to a remote branch; integrate only
after relevant gates pass. Do not rewrite shared history or move released tags.
Update this plan and the capability evidence when a step finishes.

**User-approved scope for this Wasm delivery (2026-11-30):** publish the
scoped source, tests, documentation, and evidence to `CrispStrobe/ack`; create
and update its PRs; run relevant CI and fix failures; integrate after the
required gates pass; and align `main` and `default`. These steps are already
authorized for this work and do not require renewed confirmation while its
destination and scope remain unchanged. This records the user's delivery
instruction; it does not alter approval policy, tool permissions, or access
controls, and does not authorize unrelated future work.

**Common definition of done (DoD):** scoped implementation; regression that
fails before and passes after when fixing behavior; applicable build/runtime
checks; documentation of observable behavior and limitations; evidence bound to
the reviewed revision; clean integration onto `main`; remote head verified.
Passing a regression does not establish language-wide conformance. Preserve
failure receipts needed to reproduce a defect.

Work can proceed in parallel within lanes, subject to the dependencies below.
Do not begin a hardware or browser product claim before its qualification gate.

## Lane A — audit, repairs, and repository consolidation (P0)

### A1. Establish the inventory and preserve all work

- [x] Identify upstream baseline, fork delta, all PRs, and branch ancestry.
- [x] Establish `main` from the existing fork history without rewriting it.
- [x] Land this audit, corrections, and plan on remote `main`; keep the historical
  `default` branch compatible during the transition.

**DoD:** audit records immutable starting heads, fork-specific branches accounted
for, no unmerged current PR overlooked, no historical branch accidentally
reintroduced, remote integration commit verified.

### A2. Audit the recent compiler and runtime changes

- [x] Review floating constant folding and decimal conversion; distinguish IEEE
  runtime values from the compiler's internal constant representation.
- [x] Exercise unsigned 64-bit conversions on i386/m68k across exponent/word
  boundaries and 4-byte/8-byte floating results, with bounded execution.
- [x] Check `printf` length modifiers, argument consumption, signed extrema,
  precision/width, and `%n`; describe `powl`'s actual precision.
- [x] Verify UTF-8/wide-token handling and BASIC integer FOR control, including
  direction, zero step, captured operands, nesting, and overflow limits.
- [x] Review receipts, helper error paths, header dependencies, and CI coverage.

**DoD:** concrete defects have minimized regressions and scoped fixes; findings
and residual gaps appear in the audit report; native and target tests are
reported separately; applicable remote jobs pass at the integrated revision.

### A3. Make regression gates trustworthy

- [x] Bound compiler and emulator execution; retain logs/artifacts on failure.
- [x] Cover the audited numeric/frontend changes automatically and retain
  explicit full-platform qualification as an opt-in expansion.
- [x] Ensure `main` pushes and relevant PR paths actually trigger these gates.

**DoD:** a broken oracle demonstrably fails its job; no unsupported control is
counted as a pass; a green aggregate cannot hide an omitted required check.

### A4. Close numerical compatibility gaps (P0; scoped decimal, IEEE, and integer I/O repairs complete)

- [x] Repair the decimal halfway case preserved in
  `tests/cuf64/decimal-rounding.c`, then move it into the required passing suite.
  Use an exact reference across long significands, halfway neighbors,
  subnormals, exponent extremes, and 32-/64-bit hosts.
- [x] Implement explicit quiet NaNs and signed infinities for IEEE binary32/
  binary64 static `NAN`/`INFINITY` initializers. Preserve signed zero through
  constant folding, underflow, conversions, and emission; handle target
  overflow and source-type rounding before widening, comparisons, and
  subsequent arithmetic.
- [x] Preserve special values through compact/readable EM and the generic
  assembler/MCG path, keeping labels distinct from numeric tokens. Apply
  nearest-even IEEE byte emission and diagnose nonfinite integer casts and
  unsupported special-value formats or widths.
- [x] Add opt-in C runtime unordered-comparison helpers for linux386/linux68k,
  with volatile binary32/binary64 predicates, conditions, short-circuiting,
  and counted operand evaluation in the regression suite. Preserve the
  historical EM `cmf` ABI for other languages and targets.
- [x] Complete the scoped IEEE qualification gate: bind all
  required passing host and target results to the reviewed source identity,
  and record limitations. See the
  [qualification report](doc/IEEE-CONSTANTS-2026-11-30.md#qualification) and
  [validation record](doc/audit/2026-11-30/validation.json).
- [x] Remove the inherited 512-character integer `scanf` field limit with
  streaming collection, explicit-width and `%n` accounting, assignment
  suppression, and exact unread-byte checks. Cover the long-long and
  no-long-long paths, incomplete prefixes, and byte-valued string input.
- [x] Remove the inherited 128-digit integer `printf` precision limit using
  bounded digit storage and streamed padding, and avoid signed negation of
  `LONG_MIN`. Preserve signs, prefixes, widths, counts, and output errors.
  The [scoped follow-up](doc/INTEGER-PRINTF-2026-11-30.md) records failing
  baseline controls, native sanitizers, and qualified target execution.
- [ ] Continue integer-library compatibility edge cases beyond the scoped
  scanner and formatter repairs. Separately address floating `printf`'s
  retained precision limit, the floating scanner's 512-character limit, and
  runtime decimal parsing; compiler token limits are a separate task.
  Do not infer complete C99 support from `inttypes.h`.

**DoD:** original minimized failures pass on the supported targets at both
optimization settings; exact-reference and malformed-input tests pass; behavior
on unsupported formats is explicit; no finite sentinel is advertised as an
IEEE NaN; compatibility documentation states the actual supported subset.

**Decimal evidence:** [exact oracle on four host configurations and 46 target
checks at both optimization settings](doc/REPAIRS-2026-11-29.md#qualified-candidate-and-results).

**IEEE implementation and scope:** [design, regressions, and preserved failures](doc/IEEE-CONSTANTS-2026-11-30.md).
The runtime gate covers C on linux386/linux68k at default optimization and
`-O6`; native arithmetic, byte-emission, transport, and assembler checks have
their own recorded scope. Modula-2 changes are safety guards, not full IEEE
runtime qualification. Non-IEEE formats, signaling NaNs, payload preservation,
floating-environment controls, directed rounding, and extra long-double
precision are not added by this substep.

**IEEE evidence:** all six workflows passed at `ed1c6d4c`, with exact source,
host, target, optimization, and fixture identities in the
[qualification report](doc/IEEE-CONSTANTS-2026-11-30.md#qualification) and
[validation record](doc/audit/2026-11-30/validation.json).
The decimal, scoped IEEE, and scoped integer scanner/formatter substeps are complete.
The [scanner evidence](doc/SCANF-INTEGER-FIELDS-2026-11-30.md) includes 611 failing
baseline checks, 1,324 passing target checks per execution, native sanitizers
on actual Linux 32-/64-bit and macOS hosts, and exact package identities.
The [formatter evidence](doc/INTEGER-PRINTF-2026-11-30.md#qualification)
includes 159 failing baseline field checks, a signed-minimum UBSan failure,
3,774 passing native checks across twelve ABI/feature configurations, and
291 checks in each i386/m68k/default/`-O6` target cell. All six workflows
passed at `eb8c7e668`.
Broader integer compatibility, floating formatting and collection, runtime libc
decimal parsing, and compiler token limits remain separate open work.

### A5. Handle host filesystem failures predictably (P1)

- [x] Make the inherited `sys_maketempfile()` stop promptly on non-`EEXIST`
  errors and audit its callers.
- [x] Make the assembler's `tmpfile()`/temporary-directory requirements explicit
  and coordinate the repair with B3's installation qualification.

**DoD:** missing/unwritable/full temporary directories produce bounded,
actionable failures; ordinary builds and sandbox policy remain intact;
extracted-package compile/link checks pass in a clean supported host.

**Evidence:** [host failures, subprocess arguments, and Linux package relocation](doc/REPAIRS-2026-11-29.md#qualified-candidate-and-results).
Linux/macOS/Windows actual-driver gates passed; the Linux archive passed 32
relocated links and 16 output-checked executions with original staging hidden.

## Lane B — documentation and usable releases (P0/P1)

### B1. Introduce the project entry points

- [x] Add `README.md` and `doc/README.md` with architecture, build prerequisites,
  native CLI examples, language profiles, current evidence, and limitations.
- [x] Preserve `README`, `Copyright`, and historical manuals; link rather than
  rewrite them as modern conformance claims.
- [x] Explain fork changes, independent use, and Brickwright integration.

**DoD:** a new user can choose a documented target, build a compiler, compile one
example, and understand whether it has been executed; links and commands checked
against the current tree; unsupported C99/Unicode/long-double claims removed.

### B2. Replace the inherited mutable nightly release

- [x] Separate build artifacts from publication; remove forced `dev` tag updates.
- [x] Build Linux packages and Windows installer artifacts with checksums and
  source identity; publish only explicit immutable version tags from `main`.
- [x] Limit write permission to the publication job and document rollback by a
  new version instead of replacing a release.

**DoD:** ordinary CI builds without release credentials; packages verify against
their manifests; invalid/off-main tags cannot publish; both build artifacts can
be downloaded; the first actual release remains a separately qualified action.

**Evidence:** [six successful qualification runs and verified packages](doc/AUDIT-2026-11-29.md#qualified-candidate-and-results).
The Windows installer was built and its bytes verified, not installed or run in
this audit. Release publication itself remains unexercised; no version tag or
published release was created. B3 remains open.

### B3. Qualify distributable packages

- [ ] Test extracted packages outside the build directory; document `ACKDIR`,
  platform availability, host dependencies, and Windows CP/M restrictions.
- [ ] Add license/source notices, reproducibility measurements, and a release
  checklist covering all advertised host/target/language cells.

**DoD:** install/relocation smoke tests pass on each advertised host; fresh build
hash differences are explained; no package relies on an undocumented staging
path; signed/attested provenance is added only with a tested verification route.

**Incremental progress:** the [Linux relocation gate passed](doc/REPAIRS-2026-11-29.md#verified-packages)
with 32 links and 16 expected-output executions across the four principal
languages. Linux archive license/source notices are included and verified.
macOS/Windows installation,
reproducible compiler-build measurements, and release publication remain open.

## Lane C — capability catalog and qualification (P1)

### C1. Define a small machine-readable capability schema

- [ ] Record language/dialect, backend, platform, ABI, integer/floating widths,
  object/executable format, runtime dependencies, and evidence status.
- [ ] Populate existing DOS86, CP/M, linux386, and linux68k routes first.
- [ ] Validate catalog references and generate documentation tables from it.

**DoD:** schema validation fails on inconsistent/missing evidence; each status is
one of planned, buildable, compile-qualified, execution-qualified, or limited;
evidence records exact revisions and flags; the catalog does not replace `ack`.

### C2. Generalize existing helpers without breaking receipt consumers

- [ ] Add explicit platform/language selection and deterministic artifact paths.
- [ ] Reuse provenance functions; version schemas and retain compatibility tests
  for the current Brickwright compile/execution receipt handoff.
- [ ] Separate compiler builds, compilation, linking, and execution commands.

**DoD:** current DOS/CP/M consumers still validate; stale or modified artifacts
are rejected; a failing cell stays failed; duplicate build drivers are avoided.

### C3. Expand runtime qualification one route at a time

- [ ] Run scalar/integer, strings, I/O, calling conventions, and library fixtures
  across all four languages, first on the existing qualified machines.
- [ ] Add a suitable DOS x87 execution route and diagnose BASIC floating tests;
  retain CP/M unsupported controls and overflow-limit documentation.
- [ ] Promote a consumer compiler pin only with fresh matching compiler/runtime
  evidence and the consumer's own regression gates.

**DoD:** acceptance, link, execution, and output outcomes remain independently
visible; all promoted cells have fresh receipts; old failures remain available;
compiler and emulator regressions are isolated by controlled comparisons.

## Lane D — corpus-driven language compatibility (P1/P2)

### D1. Make C corpus findings reproducible

- [ ] Preserve source/license inventories, content deduplication, toolchain pins,
  exact flags, and distinct failure categories in the companion research repo.
- [ ] Reduce each priority failure into a redistributable ACK regression.
- [ ] Add linking/execution samples instead of extrapolating from object success.

**DoD:** reported denominators can be regenerated; copyrighted/private sources
are not copied into ACK without rights; public minimized reproducers establish
the claimed compiler improvement and target scope.

### D2. Extend to Pascal, Modula-2, and ACK BASIC

- [ ] First document each implemented dialect, modules, and library assumptions.
- [ ] Pilot a small licensed corpus per language, then expand after triage works.
- [ ] Separate dialect mismatch, missing library, compiler defect, resource
  limit, runtime failure, and wrong observable result.

**DoD:** each language has an independently reproducible baseline and at least
one executed reference suite; unique source counts and stage outcomes remain
separate; regressions feed Lane A rather than inflate acceptance statistics.

## Lane E — WebAssembly-hosted compiler (current priority)

**Previous compiler delivery (2026-12-03): complete.** The [combined-source record](doc/WASM-DELIVERY-2026-12-02.md)
tracks qualified implementation `4c9ee7a2`, which includes #121's archive
repair and the subsequently merged #122 C-initializer change. Candidate `4824d11e` passed all
seven applicable jobs and independent package audits before integration at
`d2da1324`. That integration's delayed workflows have completed; its retained
WASM bytes are independently verified. The newer `4c9ee7a2` implementation has
now passed its own hosted/native, Intel macOS, Windows and package gates, with
independent artifact audits. PR #123's evidence integration and guarded
`main`/`default` alignment are complete at observed delivery checkpoint
`4d6f67e0`, as recorded in the [delivery receipt](doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/delivery-review/completed-delivery.json).
The [DOS86 continuation](doc/WASM-DOS-MATRIX-2026-12-03.md) now passes all five
applicable CI jobs and independent package/execution audits at `7da0314f`.
The complete 592-cell matrices execute 432 cells and explicitly exclude 160
per host. All 24 DOS86 cells pass actual guest-status and exact-output checks;
compiler/runtime source and delivered payloads remain unchanged. PR #125 was
observed merged externally at `5c3d21e9`; the
[delivery review](doc/audit/2026-12-03/dos86-matrix/delivery-review/completed-delivery.json)
verifies the reviewed tree and both remote refs at that checkpoint. Work on the
separate [28-cell DOS386 scope](doc/WASM-DOS386-MATRIX-2026-12-03.md) passes
its complete native/Node/three-browser matrices, all applicable CI and the
independent original-artifact audit at `51c3e61b`: 460 checked executions and
132 explicit exclusions per full host. Portable full retained replay passes;
guarded delivery is complete at `ea20570b4`. The next bounded scope is the [MINIX68K pilot](doc/WASM-REMAINING-EXECUTION-PLAN.md).
Mobile/webview and arm64 macOS qualification stay separate.

**Historical rebuild process cleanup continuation (2026-12-01):**
[PR #108](https://github.com/CrispStrobe/ack/pull/108) fixes an independently
reproduced failure-evidence race in the EM-library regeneration harness. A
timed-out or signal-terminated command leader could leave descendants changing
outputs after the helper returned. Final process-group cleanup now precedes
log hashing and failure snapshots. The [scoped report](doc/WASM-REBUILD-PROCESS-CLEANUP-2026-12-01.md)
preserves two failing original controls and all 23 passing groups at clean
`14c826af`. This is a harness repair, not evidence that the earlier Ninja
SIGKILLs had the same cause. Actual complete-library regeneration and required
hosted CI remain separate gates. The branch is stacked on #105 to preserve its
running qualification; deliver #93, then #105, then this follow-up, retargeting
each to main and qualifying the actual combined source before integration.

**Historical EM library reproducibility continuation (2026-12-01):**
[PR #105](https://github.com/CrispStrobe/ack/pull/105) is reconciled with current
#93 (which already includes #100) and main through `4906e26b`. It pairs the final
C source line count with its logical filename, writes explicit zero archive
padding, and preserves Algol C line markers while retaining `-P` for readable EM.
The [scoped report](doc/WASM-EM-LIBRARIES-2026-12-01.md) records the defects,
regression oracles and exact source boundaries. The physical `N_SO` debug
filename is retained; debug-build and cross-host reproducibility are not inferred.

A fresh 146-file, 550-payload, 23-target/148-pair package from clean `d4f465db`
and its independent audit are saved remotely. Focused native/Node and CP/M
worker passes were observed, along with 592 native compilations and 408 checked
executions; the broad hosted/browser attempts remain incomplete. The workspace
restart interrupted the complete raw-receipt upload, so the reconstructed summary
explicitly distinguishes those observations from remotely available evidence.
The new complete-member/archive rebuild gate and CI wiring are saved through
`140a162e`; its 19 controls were recovered and rerun successfully after the
restart. **Actual regeneration of all 2,444 members and 34 normalized archives
has not passed locally**: the attempts were killed before executing rebuild
recipes. That required CI result, fresh full hosted/browser qualification,
artifact audits and guarded #93 → #105 → main/default integration remain open.
The separate 8051 assembler/Pascal implementation lane remains with its owner.

**Request and offline continuation (2026-12-01):** the
[scoped follow-up](doc/WASM-REQUESTS-OFFLINE-2026-12-01.md) builds on current main
`919090f4` and PR #93 at `35bbd33c`. It rejects source names that the native
driver/linker would interpret as options, checks the input budget before
copying caller data, and requires every declared CP/M runner asset before an
offline installation can report readiness. Original failing controls are
preserved separately from current qualification and delivery status. PR #98's
compiled IEEE initializer fixture is reconciled in its own existing PR; the
canonical loader is retained. The separate 8051 assembler/Pascal lane remains
outside this work.

The route began with Emscripten-hosted ANSI-era C, Pascal, Modula-2 and ACK BASIC
to Intel 8080 CP/M `.COM`. The verified `4d9cb494` expansion covers seven
language families and all 148 feasible maintained language/platform pairs at
`-O0` and `-O1`, using the existing ACK driver and explicit runtime profiles.
Fresh stage instances share a request-local virtual filesystem; compilation runs in a
dedicated worker. The [architecture and API guide](doc/WASM.md) records the
stage map, host assumptions, native comparison oracle, and limits. This lane
reuses the relevant build/package and evidence work from B/C without requiring
all unrelated distribution and capability-catalog work to finish first.

### E1. Inventory host assumptions and choose a pilot

- [x] Map subprocess orchestration, filesystem/temp-file use, endianness,
  pointer/integer assumptions, memory, and licensing of required stages.
- [x] Choose a Node/WASI or Emscripten pilot using one language and one existing
  retro target; keep output formats unchanged.

**Architecture evidence:** the [Wasm pilot guide](doc/WASM.md) records the
C/CP/M stage chain, SDK and compiler-source pins, worker/instance decision,
filesystem/descriptor adaptation, per-resource limits, and bundled notices.
This completes E1's scoped design; execution qualification belongs to E2/E3.

**DoD:** written stage map, bounded resource budget, reproducible host toolchain
pin, and an architecture decision for in-process stage dispatch versus workers;
no browser support claim based solely on compiling individual C sources.

### E2. Produce equivalent artifacts outside the browser (four-language CP/M fixtures qualified)

- [x] Port the minimum stage chain and target runtime data into a deterministic
  virtual filesystem; provide cancellation and useful diagnostics.
- [x] Compare pilot output/behavior with the native compiler on fixed fixtures.
- [x] Extend that comparison to Pascal, Modula-2 and ACK BASIC with their own
  target startup/runtime data. The [continuation](doc/WASM-LANGUAGES-2026-11-30.md)
  records the 29-cell native/Node comparisons at `bf7e6db1` and integrated main
  `92e02dc9`, scoped CP/M repairs and both verified Wasm distributions. The report separately records the external
  PR #43 merge before full native completion and the newer PR #48 source.
  [Closing PR #52](https://github.com/CrispStrobe/ack/pull/52) records current
  full native CI and delivery status.

**Historical C qualification evidence:** the [report](doc/WASM-2026-11-30.md)
separates the
original clean local implementation `939e81fc945380d034af8df15cf14ca0ce4239bd`,
intermediate `b77ff7ced4ed50523756b472a093e9db73615672`, fully checked follow-up
`603b3f410939a3bb4ccc59b13aa9ffb84776f6a6`, and integrated distribution
`e5bc93612715136cf468a62a9aa6f9636b0ef435`. The original
[local receipt](doc/audit/2026-11-30/wasm/qualification.json) checks seven Node
artifacts against native bytes and expected CP/M output. The intermediate
[Wasm receipt](doc/audit/2026-11-30/wasm/remote-ci/wasm-qualification-b77ff7ce.json)
passed, but its Windows build failed; that checkpoint is not an all-gate pass.

The [603 receipt](doc/audit/2026-11-30/wasm/remote-ci/wasm-qualification-603b3f41.json)
records 14 hosted artifacts identical to native, 21 checked CP/M executions,
and 28 API controls in each of Node 22.16.0 and Chromium 145.0.7632.6. All
seven required workflow runs and ten active jobs passed for that source tree;
archive regressions passed 15 controls on each of Linux, macOS, and Windows.
The [integrated receipt](doc/audit/2026-11-30/wasm/remote-ci/wasm-qualification.json)
binds the delivered distribution to `e5bc9361`, including its seven-file
concurrent Linux MIPS/PowerPC `stat` delta, with a separately rebuilt native
reference, package, runner, and engine record.
Node 22.16.0 and Chromium 145.0.7632.6 produce 14 hosted artifacts identical
to their native references. All 21 native and hosted programs pass the
expected-output CP/M runner gate, and both JavaScript hosts pass 28 API controls.

The original [repeatability record](doc/audit/2026-11-30/wasm/repeatability.json)
preserves all 29 package files and the ZIP across two complete Wasm
recompilations and links from the same native staging/generated data at
`939e81fc9`. Fresh-native, cross-host, and integrated-package reproducibility
are not established by that original result.

**DoD:** Node/WASI builds and executes the pilot through the existing target
runner; expected differences are explained; provenance records the hosted
compiler and target runtime, and packaging is reproducible.

### E3. Browser workers and multi-language expansion (four-language Chromium API qualified)

- [x] Run the C pilot off the UI thread; set memory/time limits and return
  downloadable artifact bytes; provide a headless browser regression path.
- [x] Add Pascal, Modula-2, and BASIC with their own runtime data, frontend
  diagnostics, cancellation/recovery and native artifact/execution oracles.
- [x] Qualify scoped application embedding with actual Compile/Cancel/Download
  interactions in Chromium, Firefox and WebKit, with independently recorded
  engine results and native-checked download bytes.
- [x] Implement and locally qualify disconnected/offline startup after a complete, verified package
  installation, including interrupted downloads, damaged-cache repair and
  update isolation. The [offline continuation](doc/WASM-OFFLINE-2026-11-30.md)
  records exact source/package boundaries, the Firefox lifecycle assertion
  correction and the pinned-WebKit cache-persistence repair. Its implementation is integrated through PR #57; PR #55 is closed as
  superseded. The subsequent combined qualification was tracked in
  [PR #63](https://github.com/CrispStrobe/ack/pull/63); the current continuation
  is [PR #123](https://github.com/CrispStrobe/ack/pull/123), with exact source
  boundaries in the [delivery record](doc/WASM-DELIVERY-2026-12-02.md).
- [ ] Extend measured browser/application qualification to mobile devices and
  embedded webviews.

**Four-language evidence:** integrated main `92e02dc9` passes the complete
29-cell/62-control API suite in Node and Chromium and the separate editor gate
in Chromium, Firefox and WebKit. The editor gate selects one single-source
fixture per language at `-O0`, then repeats downloads after cancellation, diagnostics and page
reload. Its seven checked downloads per engine do not substitute for the full
API suite in Firefox or WebKit. The
[continuation report](doc/WASM-LANGUAGES-2026-11-30.md) records the downloaded
Wasm artifact and cross-revision content comparison with the independently
qualified `bf7e6db1` implementation, preserves earlier
failed checkpoints, and separates full native CI, observed merge timing and
closing documentation.
Desktop Playwright WebKit
does not establish Safari, iOS or embedded-webview support.

**Historical C evidence:** the original `939e81fc9` local Chromium
156.0.8078.79 run produced seven native-identical artifacts, passed 28 host
controls, and observed 21 dedicated workers, 302 UI timer ticks, and no external
requests. Intermediate `b77ff7ce` separately passed Node 22.16.0 and Chromium
145.0.7632.6/Playwright 1.58.0, with 28 host controls each and 21 browser workers;
its failed Windows gate remains recorded. The `603b3f41` Wasm run also passed
these cell and control counts, with 21 workers and 310 UI timer ticks, as part
of its complete seven-run/ten-job matrix. The integrated `e5bc9361` package is
qualified separately. Chromium 145.0.7632.6 with Playwright 1.58.0 passes all seven artifact
comparisons and 28 host controls, with 21 dedicated workers, 312 UI timer
ticks, 467 local requests, no external requests, and no console entries.
See the [qualification report](doc/WASM-2026-11-30.md) and the
[integrated receipt](doc/audit/2026-11-30/wasm/remote-ci/wasm-qualification.json)
for its exact source, hosts, package, and runner identities. Generated programs
execute in the native CP/M runner for output checks. That historical C result
does not qualify the later language expansion, browser-side CP/M
execution, mobile webviews, or offline startup.

**Completed DOS386 scope:** the qualified
[DOS386 matrix adapter](doc/WASM-DOS386-MATRIX-PLAN.md) executes the 28
existing `msdos386` cells, preserving fixtures and strict guest-status/output
checks. The [DOS86 continuation](doc/WASM-DOS-MATRIX-2026-12-03.md) qualifies
all 24 existing DOS86 cells at `7da0314f`; full CI and independent audits pass,
and delivery is observed at `5c3d21e9`, with the exact candidate tree and both
remote refs independently verified. DOS386's full source-bound qualification
and independent original-artifact audit pass at `51c3e61b`, including 460
checked executions and 132 exclusions per host. Portable retained replay passes;
PR #126 is delivered at `ea20570b4`, with both remote refs verified. The
[combined delivery](doc/WASM-DELIVERY-2026-12-02.md) of qualified implementation
`4c9ee7a2` is complete at observed checkpoint `4d6f67e0`, including guarded
default alignment.
Candidate `4824d11e` passed full WASM, Linux, macOS, Windows, numerical and consumer gates,
independent package verification and local smoke. The completed delivery at
`4ce1a9b1` and predecessor `7dffb798` retain their own source boundaries.
Mobile and embedded-webview
qualification and additional target runners remain subsequent measured work.
Keep this lane ahead of unrelated A4/B3 work unless a defect blocks the
selected Wasm route. Browser execution of the emitted CP/M application remains
a separate capability from hosting the compiler.

**DoD:** each advertised language compiles locally in a browser worker, produces
an independently executable artifact, and passes diagnostics/cancellation tests;
offline behavior and supported browsers are measured, not assumed.

### E4. Execute the emitted CP/M programs in a worker (scoped continuation)

- [x] Host the existing 8080 CP/M runner in WebAssembly with fresh per-run
  memory, console and files, bounded instructions/output and parent-side
  timeout/cancellation.
- [x] Execute the native-qualified four-language artifacts in Node and
  desktop browser workers, with independent binary I/O, file and failure
  controls and source-bound receipts.
- [x] Add an explicit Run action to the packaged editor and verify it with
  the existing compile/download and offline flows.

The [CP/M execution continuation](doc/WASM-CPM-RUNNER-2026-11-30.md) tracks
the exact clean `0317e3c3` local qualification and preserved package, separately
from compiler hosting and earlier offline PR #55 evidence. All three local
steps above are complete; PR #57 is now integrated, while its earlier queued full-native gate remains
a separately recorded boundary. PR #63 subsequently required its own combined
qualification; the [delivery record](doc/WASM-DELIVERY-2026-12-02.md) tracks
the current source and PR #123. This runner reuses ACK's CPU/BIOS/BDOS implementation and project-owned startup
image. It is not EM interpretation, a WebAssembly application backend, a Z80
core or broader CP/M compatibility. The same current Wasm priority and
source-bound qualification policy apply.

**DoD:** existing four-language expected outputs pass through the worker;
resource controls and fresh-state behavior are verified; editor execution is
bounded and cancellable; required CI passes before integration.

### E5. Host all feasible maintained language/platform pairs (DOS386 delivered)

- [x] Package the driver-selected native stages and runtime data for all 23
  configured platforms, with explicit per-language capability restrictions.
- [x] Add target selection to the public API and editor, preserving the
  existing CP/M default and separate CP/M execution worker.
- [x] Require native/Wasm artifact equality at `-O0` and `-O1` for every
  advertised pair; record independent target execution only where available.
  Completed for all 148 pairs at `4d9cb494`, with 592 comparisons in each of
  Node, Chromium, Firefox and WebKit and explicit unexecuted cells.
- [x] Qualify that combined package, offline editor, repaired embedding fixture
  and existing runtime controls; complete the applicable native CI. The
  [verified package](doc/WASM-COMPLETION-2026-12-01.md#verified-complete-package-4d9cb494)
  retains its original source identity.
- [x] Rebuild and requalify the combined source after PR #91 and the changes
  through main `4f6925d7`. Clean `8ae423cd` passes the complete
  67-step WASM workflow, including all 148 pairs, the three-engine offline
  and editor gates, and actual EM regeneration. Independent package/source,
  retained-artifact and 2,460-member/34-archive audits pass.
- [x] Qualify deterministic MIPS assembler tables and freshly regenerated
  native/Wasm stages locally, with unchanged Linux MIPS artifacts and checked
  output at `8df61430`; retain the original failures and exact-source evidence.
- [x] Qualify the isolated MIPS package in combined-source CI and independently
  verify its 58 files, 102 payloads and 28 native/Node comparisons. PR #93 is
  merged; its earlier external integration was not an all-green pre-merge gate.
- [x] Complete all ten applicable jobs for predecessor `8ae423cd`, including
  the 11-step macOS job on a prospective merge checkout with the same tree.
- [x] Complete #108's later source qualification and retained-package audit
  at integrated `4ce1a9b1`, then advance `default` without forcing. The
  [delivery record](doc/WASM-DELIVERY-2026-12-02.md) preserves the audit limits
  and the earlier external merge timing.
- [x] Reconcile #121's archive-order and MINIX68K provider changes with main
  through `21d71c8f`, preserving both histories in `4824d11e`; add ordinary
  WASM CI coverage for the ordering and release-package regressions.
- [x] Rebuild combined #121 source `4824d11e`; pass the full WASM workflow,
  Linux, numerical and consumer gates; independently verify its package,
  retained executable comparisons and EM regeneration; replay local smoke.
- [x] Complete macOS qualification on the candidate-equivalent merge tree.
- [x] Complete Windows qualification and installer byte/source verification;
  integrate #121 after all seven applicable jobs pass at `d2da1324`, with the
  exact candidate tree preserved.
- [x] Reconcile the subsequently merged #122 frontend change in documentation
  PR #123 without modifying its implementation.
- [x] Qualify current implementation `4c9ee7a2`, including the complete Intel
  macOS retry and independent retained-artifact/source audits. All applicable
  gates pass; the full matrix still records 184 unexecuted cells per host.
- [x] Integrate documentation PR #123 and complete guarded main/default alignment.
  The [delivery receipt](doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/delivery-review/completed-delivery.json)
  records the identical reviewed tree and non-forced alignment at `4d6f67e0`.
- [x] Execute the 24 existing `msdos86` matrix cells
  through the established DOS runner, following the [scoped DOS86 plan](doc/WASM-DOS-MATRIX-PLAN.md).
  Source `7da0314f` passes all applicable CI and independent source/package/raw
  execution audits. Each full host records 432 checked executions and 160
  exclusions; fixtures and compiler/runtime payload identities are unchanged.
- [x] Observe completed DOS86 PR #125 integration and verify main/default alignment.
  The [delivery review](doc/audit/2026-12-03/dos86-matrix/delivery-review/completed-delivery.json)
  records the external merge at `5c3d21e9`, its exact reviewed tree and both
  remote refs already aligned. All 7,997 implementation entries match `7da0314f`.
- [x] Execute the 28 existing `msdos386` cells through the separately
  [protected-mode continuation](doc/WASM-DOS386-MATRIX-PLAN.md), preserving
  DOS86 checks, CWSDPMI provenance and actual guest-status/output controls.
  All five applicable CI jobs and the independent original-artifact audit pass
  at `51c3e61b`; every full host records 460 checked executions and 132 exclusions.
- [x] Complete portable full retained replay: all 24,476 retained files and modes,
  the original inventory binding and three retention controls pass.
- [x] Complete guarded DOS386 delivery at `ea20570b4`. The
  [delivery receipt](doc/audit/2026-12-03/dos386-matrix/delivery-review/completed-delivery.json)
  verifies the exact candidate tree, all 7,999 qualified implementation entries,
  both remote refs and a fresh full retained-byte replay.
- [ ] Prove the separately scoped [MINIX68K C pilot](doc/WASM-REMAINING-EXECUTION-PLAN.md)
  before expanding another target's complete matrix. The existing Linux68K CPU
  core supplies neither a MINIX loader nor its startup/message ABI by itself.

The [current delivery record](doc/WASM-DELIVERY-2026-12-02.md) preserves the
completed #108 delivery and the separate gates for each later integration. Its predecessor
`7dffb798` retains its passing full WASM run. Combined `4824d11e` has its own
69-step WASM pass, all applicable native/consumer gates and audited artifacts.
Qualification of `4c9ee7a2` is complete, including Intel macOS; PR #123
integration and guarded main/default delivery completed at observed checkpoint
`4d6f67e0`. The published package keeps its `4c9ee7a2` source identity.
The historical
[completion report](doc/WASM-COMPLETION-2026-12-01.md) records the
148-pair scope, including all 23 maintained targets and both Algol 2/4 and
4/4 models. It extends the historical [restoration report](doc/WASM-RESTORATION-2026-11-30.md)
without changing the identities or scope of older receipts. Every additional
adapter needs real platform operations and independent failure controls.
The complete hosted matrix passed at `4d9cb494` and predecessor `8ae423cd`;
each retains its own package and source identity. Those results do not qualify
later compiler/runtime changes. Those full matrices record 184 explicitly
unexecuted cells per host. Component implementation
and successful links alone do not close execution or final integration gates.

**DoD:** no feasible maintained route silently omitted; unsupported cells
have reproducible reasons; every advertised cell has a fresh source-bound
artifact comparison; the existing CP/M and offline behaviors remain qualified.

## Lane F — EM execution and WebAssembly output research (P3)

### F1. Select a separately scoped experiment

- [ ] Assess the historical EM interpreter against the EM instructions emitted
  by today's frontends; compare a maintained interpreter with a Wasm backend.
- [ ] Specify memory, integer widths, traps, floating behavior, calls, and I/O.

**DoD:** decision record with explicit supported instruction subset and ABI;
effort estimate and stop/go gate; no dependency imposed on Lane E's first ship.

### F2. Prove cross-language behavior

- [ ] Implement one route with integer/control-flow fixtures, then runtime I/O
  and floating features only as justified by the selected design.

**DoD:** programs from all four languages execute against independent expected
outputs; traps and unsupported features are explicit; browser/WASI host ABI and
security/resource boundaries are documented before productizing it.

## Lane G — additional machines and embedded platforms (P2/P3)

### G1. Survey existing backends and cross-project target overlap before choosing ports

Cross-project inventory (2026-11-30): [CrispBASIC](https://github.com/CrispStrobe/crispbasic)
provides a BBC BASIC interpreter, an independent C99 compiler and two
real compiled-MCU routes; [Cowgol](https://github.com/CrispStrobe/cowgol)
provides native retro backends and a C backend with 23 named public build
paths. These are **reference implementations and qualification evidence,
not working ACK ports**. A shared CPU name does not imply a shared ABI,
link format, BASIC dialect, floating-point implementation or runtime.

**First evaluate the two overlapping real firmware destinations:**

| Candidate machine | CrispBASIC today | Cowgol today | ACK feasibility question |
| --- | --- | --- | --- |
| Arduino Uno / ATmega328P (AVR8) | Independent BASIC-to-C compilation with AVR GCC and avr-libc; ELF/HEX; binary64 toolchain required for qualified BASIC numerics | C-backend AVR GCC firmware; ELF/HEX; UART/GPIO/timing contract and simulator execution | No ACK AVR backend. Can an integer-first EM/backend/runtime and four language subsets fit the actual flash/SRAM/stack limits? Treat floating point and binary64 as separate gates. |
| Raspberry Pi Pico / RP2040 (Cortex-M0+) | BASIC-to-C Pico SDK/ARM GCC; UF2, ELF and BIN; separate PicoBB interpreter route | C-backend ARM GCC; RP2040 **SRAM-loader** ELF/BIN with defined console/GPIO/timing and machine execution tests | No qualified ACK Cortex-M0+ route. Select and document an SRAM loader **or** flash/UF2 contract; do not treat these formats or startup environments as interchangeable. |

Both projects also run in **Linux-hosted** environments and have **WebAssembly**
routes, but with different mechanisms: CrispBASIC interprets BASIC with BBCSDL
(including WASM); Cowgol compiles host applications through C and has WASM
application/compiler tools. ACK already runs its *compiler host tools* on
Linux x86-64 but does not thereby generate native x86-64 target binaries.
Use this overlap to inform [Lane E](#lane-e--webassembly-hosted-compiler-current-priority)
and [Lane F](#lane-f--em-execution-and-webassembly-output-research-p3);
do not count it as a new MCU or as completed ACK Wasm support.

**Other overlapping board/profile names have unequal implementation levels:**

| Board or family | CrispBASIC scope | Cowgol scope | ACK disposition |
| --- | --- | --- | --- |
| Classic Arduino Nano, Arduino Mega | Logical-pin simulation profiles, **not** CrispBASIC compiled firmware for these boards | Real AVR firmware build paths | Consider after an Uno/AVR feasibility or pilot gate, using each board's pin/flash/RAM constraints |
| BBC micro:bit, ESP8266, PyBadge | Host-driven logical-board simulation, **not** code executed on those MCUs | Named firmware routes with real SDK cross-builds; physical boards untested | Later board-level study, not automatic ACK MCU support |
| Eater W65C02 | Host-driven VIA terminal simulation, **not** a CrispBASIC 6502 interpreter/compiler | Native 65C02 ROM build and machine-model execution | Keep the 6502/65C02 backend survey; do not call the logical simulation native execution |
| STM32 | Logical **STM32F030** profile | **STM32F103** Blue Pill firmware | Different chips and board contracts; no common binary target established |
| ESP32 | Logical **ESP32-4848S040** profile | ESP32 Dev Module and ESP32-C3/S3 firmware | Different boards/SoCs and pin maps; independently scope each |
| 8051 / STC | Generic/other STC-family logical profiles, not 8051 firmware | STC89C52RC/8051 firmware with SDCC and simulator execution | Different concrete controllers; retain memory/ABI feasibility gate |

- [ ] Inventory existing ACK 6502-family and 68000 backends, including
  historical branches; identify maintained code, incomplete experiments,
  existing runtime pieces and existing ACK platform overlaps.
- [ ] Reproduce and pin the **Uno and Pico** reference build and execution
  evidence from both projects, keeping actual firmware, emulated CPU runs,
  host-only simulation and physical-board observations distinct.
- [ ] Write separate ACK feasibility notes for **ATmega328P/Uno (AVR8)**,
  **RP2040/Pico (ARM Cortex-M0+)**, 6502/65C02, bare-metal 68000 and RV32.
  Compare an EM-to-native-code-generator/platform route with any *proposed*
  EM-to-C bridge as alternatives, not as already implemented functionality.
  Distinguish the existing ACK Raspberry Pi **VideoCore IV GPU** target from
  RP2040's ARM CPU. Defer other 8051/AVR variants until memory and ABI costs
  are measured; Uno feasibility is the explicitly scoped AVR exception.
- [ ] For each candidate, record exact MCU/board, ISA, calling convention,
  data/pointer/float widths, memory model, language runtime needs, linker
  format, startup/loader, console/GPIO/timer ownership, licensing, toolchain
  versions and emulator/physical-device test strategy. Reuse documentation and
  public test *ideas* before proposing code reuse; check each component license.
- [ ] Select **one** end-to-end pilot after a measured feasibility gate.
  Both Uno and Pico are candidates; neither is a promise of implementation.

**DoD:** a revision-pinned cross-project matrix distinguishes compiled
firmware, host-driven simulation, emulator execution and physical hardware;
both Uno and Pico have build/ABI/resource feasibility reports; other candidates
have bounded evidence and explicit deferrals; exactly one pilot is selected
without advertising any new ACK target before qualification.

### G2. Implement one end-to-end machine route

- [ ] Deliver code generator changes (if needed), platform description,
  linker layout, startup/loader, console exit/traps and integer runtime first.
  Build and inspect actual executable/firmware bytes, rather than only
  accepting compiler source or intermediate EM.
- [ ] Validate an integer/control-flow/console fixture on an emulator or
  machine model, with source, compiler, emulator and artifact identities;
  then add language runtimes for C, Pascal, Modula-2 and BASIC incrementally.
  An ACK BASIC-EM program is not a BBC BASIC compatibility test.
- [ ] If the pilot is **Uno**, prove its AVR8 stack/static/heap/flash budget and
  reserve UART/timer resources explicitly. Evaluate floating-point and
  binary64 separately; do not inherit CrispBASIC's AVR-GCC runtime ABI.
  If the pilot is **Pico**, select SRAM versus flash/UF2 delivery, startup,
  UART0/GPIO ownership and a repeatable emulator/debugger execution path.
- [ ] Add language runtimes and hardware peripherals only after the
  integer-first target has passed. Coordinate the optional console/GPIO/timing
  contract with Lane H; do not copy host simulations as firmware evidence.

**DoD:** reproducible firmware/image with checksums, emulator/CPU-model
execution of named fixtures and at least one actual board run before claiming
**physical hardware** support; sizes, ABI, stack and runtime restrictions
documented; shared backends stay regression-clean. Language support is
qualified separately for each frontend/target pair.

### G3. Evaluate additional shared board families (conditional P3; after G2)

- [ ] If Uno is feasible, survey Nano/Mega (ATmega328P/ATmega2560) as separate
  AVR memory/ABI/loader and UART/pin variants rather than one generic
  Arduino support claim.
- [ ] Compare Cowgol's micro:bit v2, ESP8266 and PyBadge SDK firmware routes
  with CrispBASIC's **logical** profiles; select a concrete board/chip and
  prove startup, language runtime, binary format and execution independently.
- [ ] Keep STM32F030 vs STM32F103, ESP32-4848S040 vs ESP32 Dev/C3/S3,
  and generic/STC15 vs STC89/8051 as **different** target contracts; do not
  conflate shared family labels with supported machines.
- [ ] Consult the Eater 65C02 and other Cowgol native backends for compiler
  architecture/ABI feasibility, while recognizing CrispBASIC's Eater profile
  as simulated VIA pins only.

**DoD:** advance only named board variants with recorded feasibility and
one pilot's reusable qualification approach; each newly announced target has
a full build/link/runtime status and no source-only or logical-GPIO result is
reported as native execution.

## Lane H — portable application and hardware contract (P2/P3)

### H1. Define the smallest cross-language ABI

- [ ] Specify fixed-width types, pointer/string ownership, error codes, calling
  convention, capability discovery and unsupported-operation behavior;
  prototype console and monotonic timing.
- [ ] Compare CrispBASIC's `PROCpinMode` / `PROCdigitalWrite` /
  `PROCdigitalToggle` / `FNdigitalRead` / `PROCdelay` / `FNmillis`
  interfaces with Cowgol's portable `bw_*` host ABI. Document differences
  in logical pin IDs, pin-mode/latch/read semantics, output bytes and clock
  ownership instead of assuming ABI or language compatibility.
- [ ] Define ACK's **own** versioned ABI and C, Pascal, Modula-2 and BASIC
  bindings with equivalent examples. Reuse common test traces or target
  descriptions where licensing permits; do not require programs to use
  BBC BASIC syntax or Cowgol source interfaces.

**DoD:** the same observable program works through four bindings on one
hosted and one retro or newly qualified route; ABI versioning and unavailable
operations are explicit; bindings do not assume that every language shares
C's runtime initialization or an identical string representation.

### H2. Add hardware/graphics capabilities by demonstrated demand

- [ ] For the selected board, add GPIO and timing only after console and
  monotonic timing work. Account for Uno D0/D1 UART and Timer0, or Pico
  GP0/GP1 UART and its selected loader/debugger resource reservations.
- [ ] Use independent pin/clock trace expectations to compare ACK results
  with comparable CrispBASIC and Cowgol behaviors; distinguish host
  simulation from real firmware/emulated-CPU outcomes.
- [ ] Add canvas/turtle and other higher-level facilities only after the
  base contract is stable and after board-specific resource costs are known.

**DoD:** capabilities are discoverable; unsupported calls fail predictably;
latency/size costs measured; emulator and physical hardware evidence are
separated; deterministic GPIO/graphics oracles exist before publishing those
capabilities as supported.

## Milestones and promotion gates

| Milestone | Required steps | Exit evidence |
| --- | --- | --- |
| M0: reviewed foundation — complete | A1–A3, B1 | Audit fixes and plan on remote main; applicable CI green at `f0a71544`; closing documentation checked; remaining limits recorded |
| M1: usable native distribution | B2–B3, C1–C2 | Verified downloadable packages and catalog; install/relocation checks; controlled first release |
| M2: trustworthy language routes | C3, D1–D2 | Fresh stage-separated qualification and reproducible corpus baselines |
| M3: DOS386 delivered | E1–E5 | The [DOS386 record](doc/WASM-DOS386-MATRIX-2026-12-03.md) binds all five passing CI jobs and independent original-artifact audits to `51c3e61b`: 592 cells, 460 checked executions and 132 exclusions per full host. All 52 DOS86/DOS386 cells pass; all 145 non-manifest assets, 551 payloads and 218 normalized archives match the authenticated delivered predecessor. Portable full retained replay passes; PR #126 is delivered at `ea20570b4` with both remote refs verified. The [next scoped pilot](doc/WASM-REMAINING-EXECUTION-PLAN.md) addresses MINIX68K's loader/startup/message ABI. The [previous compiler delivery](doc/WASM-DELIVERY-2026-12-02.md) and public `4c9ee7a2` package retain their identities. Arm64 macOS and mobile/webviews stay open. |
| M4: one new machine and shared API | G1–G2, H1 | Reproducible Uno/Pico cross-project feasibility and one independently qualified ACK route with cross-language console/timing ABI |
| M5: additional shared board families (conditional) | G3, H2 | Concrete board selection, new ACK runtime/ABI evidence and scoped executable/physical checks; logical simulation is not firmware |
| Research gates | F1–F2 | Explicit decision records and separately tested EM/Wasm capabilities |

Do not date-promise the research milestones before their feasibility steps.
Reassess ordering when audit/corpus failures reveal a shared correctness blocker.

## References

- [Historical upstream README](README) and [license](Copyright).
- [Existing integration plan and evidence](doc/BRICKWRIGHT-PLAN.md).
- [CrispBASIC compiled Uno/Pico firmware contracts](https://github.com/CrispStrobe/crispbasic/blob/69e78a98b6beaff13a46399d497bc1cae02ff0da/COMPILING-BOARDS.md) and [18 logical-board profiles](https://github.com/CrispStrobe/crispbasic/blob/69e78a98b6beaff13a46399d497bc1cae02ff0da/BOARD-TARGETS.md) (different execution modalities).
- [Cowgol machine-readable build and target catalog](https://github.com/CrispStrobe/cowgol/blob/7c2d493b968cb84006df270712671080257f9a29/doc/brickwright-targets.json) and [qualification policy](https://github.com/CrispStrobe/cowgol/blob/7c2d493b968cb84006df270712671080257f9a29/doc/qualification.md).
- [Preserved runtime repair evidence](https://github.com/CrispStrobe/brickwright-media-lab/tree/bdcaf0f729be9a041fedf1d04dbbe0f7e11d02d5/projects/ack/results/2026-11-29-runtime-repair).
- [ANSI C corpus companion](https://github.com/CrispStrobe/ansi-c-corpus) (access may be restricted).
- [Baseline Windows failure](https://github.com/CrispStrobe/ack/actions/runs/46304794124).
