# ACK development plan

## Current scope — 4 December 2026

The [shared toolchain roadmap](doc/SHARED-TOOLCHAIN-ROADMAP.md) defines the
ACK, Cowgol and CrispBASIC milestones and their acceptance tests.

[PR #151](https://github.com/CrispStrobe/ack/pull/151) delivered the standalone
EM22/EM44 editor and linked-image checks, target storage models, exact eight-byte
initializers and comparisons, and five unsigned arithmetic instructions. GitHub
merged head `2acfea49` as [`1f76d460`](https://github.com/CrispStrobe/ack/commit/1f76d460effc490250c2af273e36cae031c06471).
The candidate, GitHub test merge `bbf417db` and delivered commit have tree
`886b065e7019f1fc4e016d2c933f5d4835368640`. The compatibility branch
`default` fast-forwarded from `13eee468` to this checkpoint.

| Gate on the delivered tree | Result |
| --- | --- |
| [Exact64 on 32- and 64-bit host `long`](https://github.com/CrispStrobe/ack/actions/runs/47329261850) | Both jobs passed. Each checked 343 parser cases, 76 value/comparison cases and 223 unsigned-arithmetic cases. |
| [Hosted Wasm](https://github.com/CrispStrobe/ack/actions/runs/47329261720) | The package, data-model, browser/editor and runtime gates passed. The [earlier four-host replay](https://github.com/CrispStrobe/ack/blob/433d20ea797fa06ba87dd6450d385bfd99d848d6/doc/audit/2026-12-04/em-candidate-integration/README.md) records its separate package and source identity. |
| [Linux](https://github.com/CrispStrobe/ack/actions/runs/47329253399), [macOS and Windows](https://github.com/CrispStrobe/ack/actions/runs/47329261793), [numerical](https://github.com/CrispStrobe/ack/actions/runs/47329261737) and [Brickwright](https://github.com/CrispStrobe/ack/actions/runs/47329261807) | All five jobs passed. |

The delivered driver still selected level one for explicit `-O0`. The
[driver correction and native mixed-link qualification](https://github.com/CrispStrobe/ack/pull/165)
combine genuine level-zero coverage with the complete [#164](https://github.com/CrispStrobe/ack/pull/164)
history. #164 also preserves caller-relative temporary directories when it
starts the driver in its private link directory. Its six-target regression
covers both link orders and calls across C and EM in both directions.

[#166](https://github.com/CrispStrobe/ack/pull/166) delivered the instruction count
and next EM byte offset on a budget stop. Both shared branches reached
[`734ac299`](https://github.com/CrispStrobe/ack/commit/734ac2999c30323dda7d699130ee4fa4abbd3ff5).
[Integration PR #168](https://github.com/CrispStrobe/ack/pull/168) contains the
driver and native mixed linker from #165, i51 round six from #156, the reduced
external-EM compiler from #167, the MINIX68K C pilot from #127 and the standalone
Linux/Wasm runners from #169. The [two-parent commit](https://github.com/CrispStrobe/ack/commit/85c8e4140dec6c7f978236703427a6a7e2772f50)
preserves both former PR heads. The [combined-source replay](https://github.com/CrispStrobe/ack/tree/85ff56357d4283d1d6e68e2af95bdc4266e1463e/doc/audit/2026-12-04/standalone-em-runner/combined-85c8e414)
covers mixed C/EM at both optimizer levels and the first Cowgol and compact
CrispBASIC programs across native Linux, Node, Chromium, Firefox and WebKit.

| Qualified increment | Source and result |
| --- | --- |
| Standalone EM22/EM44 runner | The [original hosted Wasm SDK and runner](https://github.com/CrispStrobe/ack/blob/5df8dd17d1ade9977fa38b0c71459092a4381bbd/doc/audit/2026-12-04/standalone-em-runner/candidate-175292eb/hosted-wasm/README.md) passed integrity checks and a fresh five-host replay. Repackaging reproduced the runner ZIP byte for byte. |
| MINIX68K native C pilot | The [relocated compiler and runner](https://github.com/CrispStrobe/ack/blob/67bcc144686358c2b317243bf6f1a488240da84d/doc/audit/2026-12-04/minix68k-driver-selection/README.md#hosted-linux-compiler-and-guest-replay-at-52a30d27) reproduced four guest results and 29 controls. Readable EM bypassed `opt` at `-O0`. The native backend used it for both final links. The 28-cell hosted MINIX matrix remains open. |
| i51 round six | The [five-board emulator replay](https://github.com/CrispStrobe/ack/blob/776f13564f080858a53f2c311ef9777c408edc18/doc/audit/2026-12-04/i51-round-six/batch-52a30d27/README.md) matched all 407 retained firmware executions. Five targeted programs across five boards and four optimizer settings passed 100 fresh guest runs. |
| W64-1 installed handlers | The [unsigned64 divide/remainder regression and execution receipts](https://github.com/CrispStrobe/ack/blob/8213899be4ab7b547084c7f64681e6a81d82ca83/doc/audit/2026-12-04/w64-installed-traps/README.md) cover a masked zero divisor, delivery of `EIDIVZ`, one-shot handler reset, reinstallation and stack recovery after `RTT`. Both host-long widths passed 253 checks on native EM22/24/44 and produced 198 identical linked fixtures. Each public host executed 114 EM22/44 cases and refused 57 EM24 requests. |

Track [qualification of the current PR head](https://github.com/CrispStrobe/ack/pull/168/checks).
Remaining W64-1 work includes signed arithmetic, shifts and conversions.
Wider addresses and native 64-bit output have separate acceptance criteria.

The earlier W64/SC01 and i51 receipts remain in their
[boundary report](doc/W64-INTEGER-BOUNDARIES-2026-12-03.md),
[value report](doc/EM64-VALUES-2026-12-03.md),
[unsigned arithmetic report](doc/EM64-UNSIGNED-2026-12-03.md) and
[volatile repair report](doc/I51-VOLATILE-SETJMP-2026-12-03.md).
The [previous complete planning checkpoint](https://github.com/CrispStrobe/ack/blob/0bcbc3475e8d6e8c517d3fc9944cb11221a1f81c/PLAN.md)
preserves the older reconciliation chronology. Published Wasm assets and
native CI archives retain their separate source and release identities.

Merged external-EM work supplies native and packaged EM22/EM44 ingress,
CP/M/PC86/MS-DOS output and `createEmRunner()`. The native qualification uses an 8086 emulator for PC86 and
DOSBox-X for MS-DOS. Packaged browser runners for these machines remain open. The
instruction budget and its stop location have landed. The standalone packages
and initial consumer pipelines are in the integration candidate.

| Work | ACK ownership and dependency | Canonical tasks |
| --- | --- | --- |
| Capability and generated status | Extend the existing catalog with ABI/width/runtime and separate evidence stages; generate current documentation | SC01, SC08; Lanes B/C |
| Shared runtime and debugging | Reuse existing full/compact EM host I/O, i51 maps and interpreter tracing; define adapters and a source/session protocol | SC02, SC06; Lane H and i51 plan |
| Semantics, resource analysis and benchmarks | Minimized cross-language cases, independent oracles, measured stack/static-frame/ISR analysis and comparable size/cycle results | SC03; Lanes A/D/G |
| Packages and dependencies | Exact provider choice, deterministic generation/bootstrap/archives, package relocation and role-specific dependency inventories | SC04, SC05; Lane B |
| Supplier qualification | Exact source/artifact/runner receipts and separately tested downstream pin updates | SC07; Lanes C/E and integration plans |
| External EM | Publish the actual contract, Cowgol direct backend, compact then rich CrispBASIC routes, browser ingress/runner and native ABI proof | EM01–EM06; Lane F |
| Complete 64-bit program | Exact signed/unsigned64 values first; separate new word/pointer/address models, versioned images, Linux x86_64/AArch64 targets and consumer adoption | W64-1–W64-4; Lane F |

**Next implementation increments:** deliver the
[integrated EM44 and desktop milestone](doc/SHARED-TOOLCHAIN-ROADMAP.md#integrated-em44-and-desktop-delivery)
using the existing SC/EM/W64 task IDs. Integrate the current batch after its
selected hosted checks pass. Then extend the installed runner's bounded host
operations and source/session debugging, qualify downstream package pins, and
produce SDK, runner and application releases with installation and relocation
evidence for the six desktop host cells.

Do not block useful EM44 releases on W64-2/W64-3. Exact64 semantics progress
through W64-1 and consumer W64-4 independently; wide addresses and native64
backends retain their own gates. Linux x86_64/AArch64 are the first native64
outputs, followed by prioritized macOS ARM64, separate macOS x86_64, Windows
x64 and then Windows ARM64 ports. Linux RV64, FreeBSD and RP2350 require a
named use case and a separate feasibility/acceptance decision. Existing
correctness, historical-machine execution, release and integration work stays
active; no new profile is advertised by this planning change.

Active scoped plans are [Brickwright integration](doc/BRICKWRIGHT-PLAN.md),
[i51/STC](doc/I51-PLAN.md), [DOS86](doc/WASM-DOS-MATRIX-PLAN.md),
[DOS386](doc/WASM-DOS386-MATRIX-PLAN.md) and
[remaining target execution](doc/WASM-REMAINING-EXECUTION-PLAN.md).
The [documentation index](doc/README.md) links the implementation records.

The [standalone full EM runner guide](doc/FULL-EM-RUNNER.md) gives the native
and Wasm entry points, package contents and relocation checks.

## Historical delivery notes — 29 November to 3 December 2026

The notes in this section preserve the sequence and source boundaries of the
earlier work. Their then-current pending/delivered labels are historical; the
current scope above and active lane updates below govern new implementation.

Status: active; foundation audit completed on 2026-11-29. A1–A3 and B1–B2
are complete in the audit integration. The foundation audit's compiler, runtime,
and package qualification is bound to `f0a71544`; its closing changes only record
evidence and plan status. Later qualification is recorded separately below.
This file is the maintained roadmap for the CrispStrobe fork.
Completed work needs linked evidence; an unchecked step is a proposal, not a
support claim.

**Current priority (2026-12-03): deliver
the qualified 28-cell `msdos386` adapter, then begin the bounded
[MINIX68K pilot](doc/WASM-REMAINING-EXECUTION-PLAN.md).** The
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
delivery remains open; the separate local Occam timeout failures are preserved.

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

The WebAssembly-hosted compiler now covers seven language families and all
148 feasible maintained language/platform pairs, with execution scope recorded
separately. Current priorities are preserving that qualification, completing
the remaining execution scopes, and implementing the shared EM/64-bit program
in [Lane F](#lane-f--external-em-and-the-complete-64-bit-program).
Correctness, honest qualification, approachable documentation and controlled
artifacts remain requirements. Wider language coverage and additional hardware
proceed through their own gates; passing a build is not a release-quality claim.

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

Shared work: SC03 adds cross-project semantic and resource-analysis cases;
W64-1 begins with an audit of the existing Linux i386 long-long path, frontend
folding, EM tools and runtime helpers. Historical numeric repairs below remain
scoped evidence, not proof of complete integer64 support. See the
[W64-1 acceptance matrix](doc/SHARED-TOOLCHAIN-ROADMAP.md#w64-1).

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
that audit. At the 29 November checkpoint no release was published. A later
source-addressed [Wasm release](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-4c9ee7a2d19df66f12568a034bdc3f3c14e91806)
is independently documented; it does not close the native installation and
cross-host package gates in B3.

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
Windows installer execution, macOS package relocation and full cross-host
package reproducibility remain open. The later Wasm payload/archive equality
and immutable release evidence retain their own narrower scope.

- [ ] Apply SC04 to provider identity, generated files, bootstrap and complete
  package inventories; compare payload and complete-package reproducibility
  separately and qualify extraction/relocation for each advertised host.
- [ ] Apply SC05 to the actual default build and shipped/runtime closure,
  optional firmware SDKs, test engines and reference tools. Evaluate owned or
  alternative stages only after a measured compatibility and licensing audit.
- [ ] Apply SC08 to generated current capability/status tables and stable
  user-facing README examples, preserving historical manuals and receipts.

- [ ] Ship compiler SDK, full-interpreter runner and named application
  products through immutable source-bound releases. Qualify Linux x86_64 and
  AArch64, macOS x86_64 and ARM64, Windows x64 and ARM64 independently for
  build, installation, execution, relocation and release verification; staged
  releases list only their actually passing cells.
- [ ] Add current-source Apple Silicon and native Windows full-runtime port
  tests, actual Windows install/uninstall/launch and macOS relocation, signed
  release verification, offline package closure and independent rebuild
  comparisons. Use [the release acceptance matrix](doc/RELEASING.md#planned-desktop-release-qualification).
- [ ] Scope qualified MIT/BSD/Apache production replacements for remaining
  nonmatching build/runtime defaults; keep GPL/copyleft toolchains, SDKs and
  reference engines explicit optional routes (SC05). Do not report the goal
  as the current GNU-dependent build's closure.

**Shared gate:** the [SC04–SC08 roadmap](doc/SHARED-TOOLCHAIN-ROADMAP.md#shared-engineering-work)
defines provider-order, stale-package, dependency-role and documentation-drift
controls; a top-level license or successful package build alone closes none of
the unmeasured installation/runtime gates.

## Lane C — capability catalog and qualification (P1)

### C1. Extend the existing capability catalog (SC01/SC08)

The current [Wasm catalog](wasm/targets.json) already describes 23 platforms,
148 language/platform pairs, artifact formats, optimization levels, runner
selection and constrained language profiles. Extend that working source rather
than introducing a competing driver or claiming the catalog is absent.

**Bounded continuation, 3 December 2026:** the
[declared data-model adapter](doc/TARGET-DATA-MODELS.md) starts from `4dd50ab9a`,
then reconciles current main's EM22/EM44 API and instruction-budget work.
It projects EM word/pointer sizes and default C widths/alignments directly
from all 23 native descriptors, binds their source hashes, exports versioned
package/API metadata, and generates a checked reference table. The original
`e4f3a179` receipts remain historical. Fresh `08dbcd67` qualification and the
[independent artifact reviews](https://github.com/CrispStrobe/ack/tree/c56b16884b758430c11905f5ef0ec30332575507/doc/audit/2026-12-03/target-data-models/em22-reconciliation/fresh-qualification)
verify 124 metadata controls, independent word/pointer mismatch checks,
24 actual descriptors and all 46 positive/46 refusal layout observations.
Both detailed layout reports are retained by the hosted workflow. The
later `2bb507e4` PC86 checkpoint passed 129 metadata controls. The earlier
`0f35b2f2`/`9a850f69` DOS checkpoint passed 134 local metadata controls;
those focused input bytes are preserved in `b41bc840`/`68ea90ee`. The later
i51 changes and the storage adapter passed the combined #151 gates above.

- [x] Implement and qualify the bounded storage adapter at its recorded sources, preserving
  mixed EM22/EM44, subset and legacy-package compatibility and a generated table.

The DOS/i51 reconciliation and #136 storage adapter reached main in #151. Arithmetic/execution support still needs
its own evidence. Native-host OS/ISA, emitted artifact OS/ISA, interpreter
profile and application route must stay independently queryable. The broader
SC01 checkboxes below remain open.

- [ ] Add language dialect, compiler host, backend/ISA/OS/board, ABI, integer,
  word/pointer/floating widths, semantics, dependencies and resource budgets.
- [ ] Adapt Cowgol and CrispBASIC catalogs to common SC01 fields while keeping
  local route IDs and logical-board profiles distinct.
- [ ] Link independent acceptance/object/link/emulator/OS/browser/physical
  evidence and explicit exclusions; generate documentation with SC08.

**DoD:** schema/version validation rejects incompatible widths, stale evidence
and mismatched execution modalities; every profile has exact source/flags and
stage-specific outcomes. Existing catalog consumers remain compatible through
an explicit version or adapter.

### C2. Generalize existing helpers without breaking receipt consumers

Coordinate SC04/SC07 receipt adapters and provider identity. The native driver
and existing build/compile/runtime helpers remain the implementation base.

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

SC03 adds a shared semantic catalogue and comparable benchmarks. Reuse
CrispBASIC's interpreter/compiler oracle approach and Cowgol's portable/backend
probes for overlapping defined behavior, with explicit language differences.
Record equal algorithms, numeric contracts, optimization and runtime costs;
resource or unsupported cases stay outside passing benchmark denominators.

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
132 explicit exclusions per full host. Portable full retained replay passes; delivery
remains open. The next bounded proposal is the [MINIX68K pilot](doc/WASM-REMAINING-EXECUTION-PLAN.md).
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

**Current scope after DOS86/DOS386 integration:** preserve the source-bound
[DOS386 matrix evidence](doc/WASM-DOS386-MATRIX-PLAN.md) for the 28 existing
`msdos386` cells and reconcile merged #128's loader/package change with its
own downstream evidence. Preserve fixtures and strict guest-status/output checks. The [DOS86 continuation](doc/WASM-DOS-MATRIX-2026-12-03.md) qualifies
all 24 existing DOS86 cells at `7da0314f`; full CI and independent audits pass,
and delivery is observed at `5c3d21e9`, with the exact candidate tree and both
remote refs independently verified. DOS386's full source-bound qualification
and independent original-artifact audit pass at `51c3e61b`, including 460
checked executions and 132 exclusions per host. Portable retained replay passes
at that qualifying source; #126 and later #128 are now merged, with any guarded
closeout and new-source qualification recorded separately. The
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

### E5. Host all feasible maintained language/platform pairs (DOS386 qualified and merged)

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
- [x] Record the [DOS386 delivery receipt](doc/audit/2026-12-03/dos386-matrix/delivery-review/completed-delivery.json)
  for #126 at `ea20570b`, including the reviewed tree, both remote refs and
  the retained-byte replay of the qualifying `51c3e61b` package.
- [ ] Review and qualify the separately scoped [MINIX68K C pilot](doc/WASM-REMAINING-EXECUTION-PLAN.md)
  in open #127 before expanding that target's complete matrix. The existing
  Linux68K CPU core supplies neither a MINIX loader nor its startup/message ABI.
- [ ] Reconcile merged #128's own source/package and downstream
  FreeDOS/CWSDPMI evidence with the existing DOS gates. The merge at
  `13eee468` changes compiler/runtime source; `51c3e61b` receipts and the
  published `4c9ee7a2` package do not qualify that change by inheritance.
  A DOSBox pass alone does not establish the downstream environment (SC07).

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

## Lane F — external EM and the complete 64-bit program

The full EM22/24/44 interpreter is restored in native and Wasm builds. Its
file/clock/terminal support, real runtime tests and existing compiler stages
are the base for new work. The [native external-EM contract](doc/EXTERNAL-EM.md)
supplies bounded EM44 and EM22 ingress with explicit C startup/runtime.
Merged #133/#135 provide the public `.e`/`.k` API, full runner and publication
checks; #137/#140 extend native/Wasm EM22 and CP/M, and #141 adds native pc86.
#144 adds Wasm compilation to PC86 boot images; execution checks use the native
emulator, with no public PC86 browser runner.
The full public runner accepts EM22/EM44, with #138 instruction budgeting.
The standalone editor runs its supported frontends' linked EM22/EM44 images
and retains downloads and the CP/M runner. External EM source selection,
complete consumer integration in all three browser engines, bounded
host operations, debugger/session APIs and versioned native full-runtime
packages remain explicit work. The compact integer-only `emvm`
route, full EM execution, CP/M worker and direct Wasm application output remain
distinct.

### F1. External frontend contract (EM01)

**Bounded progress:** [#130](https://github.com/CrispStrobe/ack/pull/130), head
`513321930ef8b3249ceb4cea0df62386f042d5fc`, merged at `c0dd3410`.
It adds `scripts/external-em.py`, the EM44/C-runtime contract and
`tests/external-em/`. The PR records three unit and ten live checks, including
interpreter/Linux i386 output and status at two optimization settings, compact
encoding, and profile/header/runtime controls. This reconciliation does not
rerun or extend those results. Clean-package qualification, the complete
malformed-input/trap and ABI matrix, EM24 and additional targets remain open.
Native EM22/CP-M (#137), Wasm EM22/CP-M (#140) and native pc86 (#141) are now
merged. Each retains its own source/profile/runtime evidence; the broad
checkboxes below are not completed by these bounded increments.

- [ ] Publish and execute the actual textual `.e` → compact module → linked
  EM-image and EM → native-backend pipelines, driver selections and runtime ABI.
- [ ] Start with full EM44 and Linux i386; specify EM22/24 compatibility,
  widths, calls/results, symbols, trap policy, constants and debug metadata.

**DoD:** clean-package examples and malformed/mismatched-profile controls pass;
no promise that one target-specialized EM artifact runs under every model.

[PR #160](https://github.com/CrispStrobe/ack/pull/160) added ordered
mixed C/EM links to the Wasm compiler. Its native-wrapper continuation in
[PR #164](https://github.com/CrispStrobe/ack/pull/164) uses the same C↔EM
fixture to check both argument orders on EM22, EM44, Linux i386, CP/M, pc86
and DOS. Each order has its own direct-driver byte comparison and execution
check. The examples and target-specific result conventions are in the
[native external-EM guide](doc/EXTERNAL-EM.md#the-runtime-must-be-explicit).

### F2. Cowgol and compact CrispBASIC proofs (EM02/EM03)


These are implemented bounded pilots. At the 3 December 2026, 16:24 CET
consumer intake, Cowgol `main` and `master` are both `22204bb6`, including
#61/#62's direct EM44/interop work and the later #63–#67/#69 integration.
CrispBASIC main `a46472e6` includes #68–#74 and its compact checked32 EM44
bridge. The [EM02](doc/SHARED-TOOLCHAIN-ROADMAP.md#em02) and
[EM03](doc/SHARED-TOOLCHAIN-ROADMAP.md#em03) records bind the historical
48-program/144-execution and six-EM-case results to their original sources.
Cowgol #68 Cgen close/bootstrap and #70 pc86 EM22, plus CrispBASIC #77 compact
EM22, remain separate candidates. Complete portable/browser producers,
package/provider/map coverage and broader model adoption remain open.
Preserve Cowgol's no-recursion/static-workspace contract.

- [ ] Coordinate Cowgol's direct typed-backend EM emitter and archlink/runtime
  integration; preserve its workspace/call-graph and integer semantics.
- [ ] Extend CrispBASIC's existing compact C89/ACK bridge to EM44, retaining
  checked32 helpers, supported subset and early rejection of other features.

**DoD:** independent semantics agree on full EM44 and one existing native ACK
target; complete build/link/runtime artifacts and supplier identities exist.

### F3. Rich lowering, browser execution and native reuse (EM04–EM06)

- [ ] Support rich CrispBASIC shared typed lowering/runtime after exact64 and
  floating/string/array/error contracts are qualified; no automatic C99 claim.
- [ ] Complete the delivered EM44 API's packaged-stage inventory, editor
  external source/model/runtime controls and actual Cowgol/CrispBASIC toolchains
  (EM05). Run the whole pipeline in Node, Chromium, Firefox and WebKit with
  offline assets, exact results and invalid-input/lifecycle controls.
- [ ] Package one maintained full-interpreter semantic core for native and
  Wasm hosts with versioned profile/image/runtime/session contracts. Add
  native Apple Silicon and Windows ports, resource and SC06 debugger adapters,
  then qualify the six desktop cells; keep compact EMVM separately bounded.
- [ ] Qualify native output and mixed-language calls in both directions for
  each selected profile (EM06), including startup, ownership and error paths.

**DoD:** semantic, resource, lifecycle, offline and exact-source tests pass.
Interpreted EM execution does not imply a direct Wasm application backend.

### F4. Exact64 values, wider models and native64 targets (W64-1–W64-4)

The bounded increments and the #150 repair reached main in #151. The
[4 December continuation](doc/EM64-QUALIFICATION-2026-12-04.md) records earlier
qualification, and the opening section records the hosted gates on the delivered tree.

- [#134 native C boundaries](doc/W64-INTEGER-BOUNDARIES-2026-12-03.md): exact
  integer diagnostics and existing Linux i386/m68020 runtime/codegen repairs.
- [#149 full-EM values](doc/EM64-VALUES-2026-12-03.md): exact I8/U8 initializer
  transport, CMI8/CMU8 comparisons, legacy-reader and narrow-image controls.
- [#151 unsigned arithmetic](doc/EM64-UNSIGNED-2026-12-03.md):
  ADU8/SBU8/MLU8/DVU8/RMU8 with independent Python integer/raw-byte oracles,
  native EM22/24/44 checks, public EM22/44 checks and explicit public EM24
  refusal. The continuation repairs the test's handling of expected fatal
  core dumps on the delivered tree.

The [#168 installed-handler regression](https://github.com/CrispStrobe/ack/blob/8213899be4ab7b547084c7f64681e6a81d82ca83/doc/audit/2026-12-04/w64-installed-traps/README.md) extends DVU8 and RMU8
coverage through `SIG` and `RTT`. Signed arithmetic, shifts, conversions,
full language/target serialization, wider pointers and native64 output remain open. The historical
[EM transport inventory](doc/W64-EM-TRANSPORT-2026-12-03.md) retains its original
refusal observations and other language mappings. It does not override later
implemented operation support.

- [ ] W64-1: audit the existing Linux i386 long-long path; implement exact
  signed/unsigned64 parsing, constants, EM encoding, optimization, interpreter,
  runtime/conversions, calls, formatted I/O and exact serialization. Supply
  helpers and explicit capacity refusal on existing small targets.
- [ ] W64-2: separately specify 64-bit word/pointer/address models, offsets,
  relocations and versioned images/objects, preserving EM22/24/44 layouts and
  reader compatibility. Specify bounded browser memory behavior explicitly.
- [ ] W64-3: stage Linux x86_64 and Linux AArch64 backend/platform/ABI work
  after the existing-target EM06 pilot and wide-model contract. Next prioritize
  macOS ARM64, retain separate macOS x86_64 work, then Windows x64 and Windows
  ARM64. Each requires its own object/loader/system/runtime/debug and release
  ABI; compiler-host or interpreted EM execution is not native-output evidence.
- [ ] W64-4: coordinate exact Cowgol and CrispBASIC value/runtime adoption and
  cross-model regressions; preserve compact signed32 as a separate profile.

**DoD:** every operation and stage has an independent boundary oracle and
negative controls, including signed minimum, unsigned maximum, conversions,
optimizer/runtime agreement and values beyond JavaScript Number precision.
Wide integers, wide addresses, binary64 floats, 64-bit hosts and native64 output
are recorded separately. The [canonical W64 scope](doc/SHARED-TOOLCHAIN-ROADMAP.md#complete-64-bit-program)
contains the full operation/format/runtime matrix and implementation gates.

## ACK Pascal deliverables for Brickwright

ACK owns its classical Pascal compiler, language startup/runtime, packaged compiler
and runner interfaces, and evidence for their use. The [Brickwright Code tab
plan](https://github.com/CrispStrobe/brickwright/blob/main/PLAN.md#pascal-variants-in-the-code-tab)
owns editor integration. The [CrispLib Pascal SDK
plan](https://github.com/CrispStrobe/CrispLib/blob/main/PLAN.md#pascal-variant-sdk-for-brickwright)
owns libraries, feature fixtures and bindings. Use [the ACK integration
contract](doc/BRICKWRIGHT-PLAN.md) and existing SC01/02/03/04/05/06/07/08,
EM06 and CLIB03/04/10/13/14 work. Upstream P-machines, Pascal-to-C engines and
guest-resident compilers have their own dialects and runtimes.

**Starting evidence, 5 December 2026.** Main `734ac2999c30` is the native ACK
SDK used in [CrispLib's CRC-16 qualification](https://github.com/CrispStrobe/CrispLib/blob/main/docs/ack-crc16.md).
It compiled both Pascal providers for EM22, EM44, Linux i386, CP/M and DOS86.
The Node/Wasm replays there ran *native-compiled* EM images. The separate ACK
Wasm compiler accepts `language: 'pascal'`, `.p` and `.pas`. Its ordinary
entrypoints must share one language. Its mixed external-EM/C facility selects a
C runtime. See [Wasm request and target details](doc/WASM.md). Recheck main,
the package the consumer actually pins and [#168](https://github.com/CrispStrobe/ack/pull/168)
before starting. At intake, that branch contained driver-level true `-O0`,
standalone-runner and i51 work. Keep prior receipts attached to their source.

**EM44 implementation and release handoff, 5 December 2026.** [#171](https://github.com/CrispStrobe/ack/pull/171)
supplies the versioned standalone profile and [#172](https://github.com/CrispStrobe/ack/pull/172)
adds the C89 request on that branch. Its seven builds compared native, Node
and Chromium output using candidate JS with the released compiler binaries.
The [standalone package receipt in #173](https://github.com/CrispStrobe/ack/blob/1ad0808341e4548b08415a2d0f548a31fc185ddb/doc/audit/2026-12-05/pascal-em44/released-standalone.md)
qualifies the already released `734ac299` archive for the editable CrispLib
SDK. Native ACK and a disconnected Chromium restart produced the same 3,597-byte
images per input and printed `10673` and `14736`. The provider adds 556 linked
bytes over the signature-matched stub. The next C89 handoff needs a published
archive advertising `pascalCProviderVersion: 1`, the two edited checksum
executions in that exact archive and a corresponding Brickwright package pin.
EM22, CP/M and source stepping retain their own gates below.

- [ ] **ACK-PAS-01 — Export the ACK profile and verify its first runnable row.**
  Start in `wasm/targets.json`, `wasm/ack.mjs`, `wasm/runtime.mjs`,
  `tests/wasm/pascal/`, `examples/brickwright/smoke.p` and `tests/frontend/`.
  Extend the existing capability/version contract with only missing facts for the
  consumer. Identify language, qualified feature set, host, target and ABI,
  linked format, startup, runtime, available runner, limits and receipt. Reuse
  `getCompilerCapabilities()`. Support older packages by withholding optional
  features when their fields are absent. Start with EM44 and one bounded source
  that prints an exact result using a nested procedure, a fixed array and integer
  arithmetic. Cover a syntax/type error with a file/line diagnostic and an
  unsupported dialect feature from the shared corpus. Compare native ACK and the
  packaged `createCompiler()` on identical virtual paths, then execute both in
  the full EM interpreter. Set ACKDIR to the installed SDK root. Preflight with `python3 tests/wasm/build.py`. With
  built tools run `python3 scripts/test-wasm-targets.py --targets em44 --em-int "$ACKDIR/lib/ack/em_int"` and extend the actual JS public-package fixture.
  **Done** when source, package, options, linked bytes and actual runner results
  accompany the row, and a compile-only or wrong-model artifact cannot receive
  an execution claim. An ACK feature assertion needs its own probe, including
  model-dependent integer, set, pointer or record behavior where claimed.

- [ ] **ACK-PAS-02 — Compile a selected CrispLib provider from editor inputs.**
  Depends on ACK-PAS-01 and a pinned CrispLib P0 module. First pass the standalone
  Pascal source and its includes through the public worker API. Then qualify one
  explicit same-target C89 adapter/provider with the Pascal startup. Use
  `tests/ack/check.p`, `bindings/ack/crc_adapter.c`, `c/core/crc16.c` and the
  include files named in the linked CrispLib guide. From that SDK checkout run
  `python3 tools/test-ack.py --ack "$ACKDIR" --target em44 --target em22` for
  the native baseline. In ACK preserve same-language legacy requests and explicit
  EM/C mode. Add a versioned, bounded multi-input contract or an equivalently
  qualified prebuilt-provider link path that identifies the provider and ABI.
  Use the correct Pascal link mode (native equivalent `-.p`). Emit actionable
  errors for a missing provider, mismatched EM22/44 or wrong startup. Cover
  selected-provider inputs, duplicate symbols and files outside accepted paths.
  **Done** for the first row when native and public worker compile/link produce
  checked EM44 images from the user's Pascal source for both providers and the
  full interpreter prints exactly `CRC16 OK` with the expected exit status.
  Retain the independent CRC vectors and negative controls. Add EM22 in its
  own row. Publish the request/manifest example for Brickwright to replay.
  List any modules unavailable through this API until separately qualified.

- [ ] **ACK-PAS-03 — Package, measure and hand off individual target routes.**
  Depends on ACK-PAS-01. Use ACK-PAS-02 for a row offering the C-backed SDK.
  Follow `.github/workflows/brickwright-wasm-release.yml`, including its
  `tests/wasm/brickwright-package.mjs` command with the extracted package,
  full source revision and matching emulator. Inventory the chosen compiler,
  runtime, loader, target libraries, notices and build-only/reference tools.
  Record raw/transfer package bytes, runner bytes, linked minimal image and
  incremental library bytes. Record peak RAM/stack only with a stated method.
  Verify digest/notice closure and offline cold start with a clean cache. First
  deliver EM44. Extend to EM22 and CP/M (8080 COM, `createCpmRunner()`) one row
  at a time. DOS86 COM needs the DOS guest. The filename alone cannot choose a
  runner. Record other targets as downloadable artifacts or measured executions
  according to the exact harness. For 8051, preserve the
  [measured STC profiles](doc/I51-MATRIX-CAPACITY-2026-12-01.md) and memory
  limits. Physical boards require independent board receipts.
  **Done** per row when immutable assets, source/fixture/runner SHA-256s,
  native-vs-hosted comparison, output/status and an incompatible or missing asset
  refusal are available to the consumer. Give the exact reproduction command,
  dependency notices and evidence URL. A consumer pin or UI promotion belongs
  in a separate Brickwright change.

- [ ] **ACK-PAS-04 — Supply source mapping and a bounded EM44 debug pilot.**
  Depends on ACK-PAS-01 and the SC06 full-interpreter session API. A single-file
  source-line mapping pilot can proceed while source-level stepping is pending.
  Use `lang/pc/comp/`, the existing full interpreter, `wasm/em.mjs` and
  `wasm/em-worker.mjs`. Test real unoptimized EM44 after verifying the driver's
  `-O0` selection. Map an original caller, a nested procedure and one composed
  P0 library include to distinct source spans. Bind the map to file hashes,
  compiled image, provider and build options. Supply a small session fixture
  for break/continue, step into/over/out, frame/source identification, cancel
  and restart. Reject stale source/maps and unsupported optimization levels.
  **Done** when a headless full-runner test replays expected locations and caller
  frames, a second run gets clean state, and Brickwright can consume a versioned
  example. Expose each verified operation separately. Until then advertise
  ordinary execution/diagnostics and the limits already enforced by the runner.

## Lane G — additional machines and embedded platforms (P2/P3)

### G1. Survey backends and current cross-project target overlap

Original planning inventory, 3 December 2026: Cowgol at `967d2cd4` has 23 public
catalog paths and eight normal aggregate routes; CrispBASIC at `d9d2bca7` has
34 canonical application routes plus 18 separate logical GPIO profiles.
These are different denominators. Their firmware/native/compact routes have
expanded since the [preserved 30 November survey](https://github.com/CrispStrobe/ack/blob/ea20570b4f8c89230c24812a943c06126b7b3759/PLAN.md#lane-g--additional-machines-and-embedded-platforms-p2p3).
They supply reusable contracts and test ideas; they are not ACK ports.

| Candidate | CrispBASIC current route | Cowgol current route | ACK feasibility gate |
| --- | --- | --- | --- |
| AVR Uno/Nano/Mega/ATmega168P | Compiled AVR firmware; rich binary64 requires the appropriate AVR toolchain/libf7 | C-backend AVR firmware through an explicit legacy SDK/toolchain route | No ACK AVR backend. Measure exact chip flash/RAM/stack, console/timer ownership and language subset before choosing an integer-first pilot. |
| RP2040/Pico | Flash UF2/ELF/BIN and a separately named SRAM-loader route | C-backend RP2040 SRAM-loader firmware | Choose SRAM versus flash/UF2 contract and Cortex-M0+ startup/runtime. ACK `rpi` is VideoCore IV GPU, not this ARM CPU. |
| micro:bit v2, ESP8266, STM32F103, PyBadge, ESP32/C3/S3 | SDK firmware ZIP/ELF routes; artifact builds do not prove physical boot | Named SDK firmware routes with their own dependency profiles | Concrete board/ISA/loader/runtime study; do not infer MCU support from logical profiles or family labels. |
| Eater/BBC 6502 and STC89 | Compact application routes with restricted language semantics | Native 6502-family or STC89 firmware routes | Survey backend and runtime reuse by exact machine. ACK already has native i51/STC platforms; a new consumer ABI still needs qualification. |
| Linux and Wasm | Rich C99/native/Wasm routes and compact routes with distinct runtime subsets | Portable C routes; complete browser CP/M; other final-application routes have separate stages | Use EM01–EM06 to qualify shared contracts. A compiler hosted on Linux x86-64 does not imply native64 target output. |

Pinned source inventories: [CrispBASIC compilation targets](https://github.com/CrispStrobe/crispbasic/blob/d9d2bca72dffa72494dcc6e4711b8d82bd0e1c63/COMPILATION-TARGETS.md),
[firmware](https://github.com/CrispStrobe/crispbasic/blob/d9d2bca72dffa72494dcc6e4711b8d82bd0e1c63/COMPILING-BOARDS.md),
[Cowgol catalog](https://github.com/CrispStrobe/cowgol/blob/967d2cd42d8f3afe20ab582e8c6c1451bfbd35e5/doc/brickwright-targets.json)
and [dependencies](https://github.com/CrispStrobe/cowgol/blob/967d2cd42d8f3afe20ab582e8c6c1451bfbd35e5/doc/production-dependencies.md).
Cowgol's open #57/#58 work is excluded from this delivered baseline.

- [ ] Inventory maintained, historical and incomplete ACK 6502-family/68000
  backends and runtime pieces; map existing ACK platforms before choosing ports.
- [ ] Reproduce and pin Uno/Pico reference build and execution evidence from
  both projects, distinguishing artifact builds, CPU-model tests, host logical
  simulation and physical boards. Other SDK routes need their own run evidence.
- [ ] Write separate feasibility notes for ATmega328P/Uno, RP2040/Pico,
  6502/65C02, bare-metal 68000 and RV32. Record ISA/ABI, all widths, memory,
  runtime, linker/startup/loader, device ownership, dependency roles and costs.
  An EM-to-C bridge is a separately evaluated alternative, not a required or
  already implemented ACK backend.
- [ ] Compare ACK i51 static-frame/linker proofs and Cowgol workspace/liveness
  analysis for stack bounds and main/ISR overlap (SC03). Preserve fallback or
  refusal for recursion, indirect calls, coroutines and interrupt nesting;
  include CrispBASIC ownership/unwind behavior before storage reuse.
- [ ] Select one end-to-end new-machine pilot after measured feasibility.
  Uno and Pico remain candidates; W64-3's native64 platforms have their own lane.

**DoD:** revision-pinned matrix with accurate modalities; Uno/Pico ABI/resource
reports; explicit deferrals for other candidates; one selected pilot with no
new advertised ACK machine before build/link/runtime qualification.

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
- [ ] Compare the actual micro:bit v2, ESP8266, PyBadge and other SDK firmware
  routes in both repositories alongside their separate logical profiles;
  select a concrete board/chip and prove startup, runtime, binary format and
  execution independently.
- [ ] Keep STM32F030 vs STM32F103, ESP32-4848S040 vs ESP32 Dev/C3/S3,
  and generic/STC15 vs STC89/8051 as **different** target contracts; do not
  conflate shared family labels with supported machines.
- [ ] Consult the Eater 65C02 and other Cowgol native backends plus
  CrispBASIC's compact Eater/BBC routes for architecture/ABI feasibility.
  Keep compiled ROM/application evidence separate from logical VIA profiles.

**DoD:** advance only named board variants with recorded feasibility and
one pilot's reusable qualification approach; each newly announced target has
a full build/link/runtime status and no source-only or logical-GPIO result is
reported as native execution.

### Selective additions after demonstrated demand

Use the existing SC01/SC02/SC03/SC05/SC07 and EM06/W64-3 gates; this is not a
new supported-target list. See the [canonical feasibility table](doc/SHARED-TOOLCHAIN-ROADMAP.md#selective-platform-additions).

- [ ] Consider Linux RV64 after the first native64 Linux ABI work, with exact
  ISA/extensions/data model and an application use case, execution oracle and
  permitted production dependencies. Keep it separate from RV32 firmware.
- [ ] Consider FreeBSD as its own OS/system ABI on a named CPU, with startup,
  runtime, package and actual FreeBSD execution gates; Linux results do not
  qualify it.
- [ ] Consider RP2350/Pico 2 only with a concrete board/use case and a choice
  of Cortex-M33 or Hazard3 RISC-V architecture, boot/flash/SRAM format,
  peripheral/interrupt ownership, memory budgets and toolchain/SDK inventory.
  Qualify artifact/model execution before a separately recorded physical-board
  claim. This MCU work does not widen pointers or satisfy native64 goals.

**DoD:** a named owner and useful consumer program justify each proposed port;
resource, ABI, runtime and dependency gates are reviewable before coding.
Candidates without that evidence stay deferred and absent from support claims.

## Lane H — portable application and hardware contract (P2/P3)

### H1. Define the smallest cross-language ABI

SC02 starts from ACK's existing `modules/src/em_hostio` file/clock/terminal
abstraction and full/compact EM adapters, plus Cowgol and CrispBASIC contracts.
The remaining task is a versioned shared interface, language bindings and
conformance, not invention of an absent host-I/O layer. SC06 separately extends
existing i51 debug maps and full-EM tracing into a source/session protocol.

- [ ] Specify fixed-width types, pointer/string ownership, error codes, calling
  convention, capability discovery and unsupported-operation behavior;
  prototype console and monotonic timing.
- [ ] Compare CrispBASIC's `PROCpinMode` / `PROCdigitalWrite` /
  `PROCdigitalToggle` / `FNdigitalRead` / `PROCdelay` / `FNmillis`
  interfaces with Cowgol's portable `bw_*` host ABI. Document differences
  in logical pin IDs, pin-mode/latch/read semantics, output bytes and clock
  ownership instead of assuming ABI or language compatibility.
- [ ] Define versioned ACK adapters and C, Pascal, Modula-2 and BASIC bindings
  for the agreed SC02 contract, with equivalent examples and runtime ownership.
  Reuse common test traces/target descriptions while preserving each language's
  syntax, strings, initialization and cleanup conventions.
- [ ] Add shared fresh-session, byte-I/O/EOF, file/clock, quota/deadline,
  cancellation, concurrent-run and recovery controls; make unsupported services
  explicit and keep deterministic clocks separate from real device timing.
- [ ] Scope SC06 source identity, breakpoints/step/call frames, typed values,
  optimized/static-frame behavior, coroutines and interrupt/address spaces.
  Preserve existing i51/spec-004 and interpreter trace facilities; do not label
  them a complete common browser debugger.

- [ ] Define shared full-runtime version negotiation and native/Wasm host
  adapters, the delivered instruction budget, bounded host operations,
  blocked-I/O deadlines and process/
  worker termination. Qualify pause/step/frame/value inspection on unoptimized
  EM44 first, including source-map mismatch, cancel while paused and fresh-run
  recovery. Native Windows services require a port, not a POSIX build claim.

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
| M3: hosted compiler and DOS execution qualified | E1–E5 | DOS386 source `51c3e61b` records 592 comparisons, 460 checked executions and 132 exclusions per full host; #126 merged at `ea20570b`. Original compiler/package identity and any guarded delivery closeout remain separate. #128 subsequently merged at `13eee468` and retains its own source/runtime gate; #127 remains open. Earlier counts do not qualify the changed loader. ARM64 macOS and mobile/webviews remain open. |
| M4: one new machine and shared API | G1–G2, H1 | Reproducible Uno/Pico cross-project feasibility and one independently qualified ACK route with cross-language console/timing ABI |
| M5: additional shared board families (conditional) | G3, H2 | Concrete board selection, new ACK runtime/ABI evidence and scoped executable/physical checks; logical simulation is not firmware |
| M6: integrated EM44 and desktop delivery | B3/C1, F1–F3/H1; SC01–SC08; EM01–EM03/EM05/EM06 pilot | Complete consumer pipelines in CLI/Node/three browsers; versioned full native/Wasm runner, budget/debugger acceptance and durable SDK/runner/application releases qualified per six-cell host matrix; wider-address/native64 work remains separate |
| M7: exact64 and complete browser/rich routes | F3–F4; W64-1/W64-4; EM04–EM06 | Full operation/stage boundary tests, correct consumer semantics, bounded browser execution and existing-target ABI proof |
| M8: wide models and native64 targets | W64-2/W64-3 | Versioned layouts/images and separately qualified Linux x86_64/AArch64; macOS/Windows remain explicit OS/ABI ports |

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
