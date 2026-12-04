# Reconciled EM64 qualification — 4 December 2026

## Scope and reconciliation

This continuation resumes the pending qualification work in
[#151](https://github.com/CrispStrobe/ack/pull/151) before extending the full
interpreter's operation set. The initial combined checkpoint is
`1c33bb44a9a9a7390485efab8688050c98e8607f`, tree
`3746b1f102a0f8422267b1861bcf0249dc04fcbc`.

The intake read `PLAN.md` and the shared roadmap, inspected all 157 remote
branches and 25 recent PRs, and checked all six open PRs. Current main
`5c3397562c445045bc0b906ef22dd87c2696dc59` preserves newly merged #152's
8086 division repair and #153's i51 optimizer/runtime changes. The continuation
preserves complete candidate histories from #134, #136, #149, #150 and #151.
The latest #150 evidence commit is included, not only its production patch.
The [saved intake](audit/2026-12-04/em64-continuation/intake.json),
[branch inventory](audit/2026-12-04/em64-continuation/remote-branches.json) and
[ancestry proof](audit/2026-12-04/em64-continuation/composition.json) bind those
observations. The MINIX68K pilot #127 remains separate.

The existing i51 volatile/setjmp repair still applies: #153 changes other
parts of `ra.h` but leaves the defective synthetic argument-candidate scan
untouched. The repair merged without conflict. Its earlier before/after
receipts qualify the earlier source; fresh combined regression gates must
cover the new optimizer/runtime composition.

## Browser qualification defect

The #149 full-Wasm run
[47199799766](https://github.com/CrispStrobe/ack/actions/runs/47199799766) and
#151 run
[47208850123](https://github.com/CrispStrobe/ack/actions/runs/47208850123)
both stopped at the exact64 public-runner step. The arithmetic browser step
and later broad matrix steps in the latter run were skipped. Native-host
success does not turn these failed workflows into passes.

The fatal paths correctly report the expected exit status and diagnostic.
`util/int/io.c` invokes `core_dump()` while the interpreter is running;
`util/int/core.c` writes `int.core`. The public runner returns working-directory
files and exposes `int.mess` separately. The test incorrectly required an
empty returned-file map for fatal interpreter refusals, so it rejected the
legitimate diagnostic as leaked state.

The repair changes the test contract only. Known fatal fixtures explicitly
expect a core dump. Validation checks the ordered core headers, model and
image identity, bounded register/layout fields and complete dump length.
Normal successful programs still require exactly their declared file set.
Missing, malformed or unexpected diagnostics remain failures, as do wrong
status, stdout, stderr, model and package identities. Live negative controls
and fresh-run checks exercise these requirements. No production runner file
is filtered, and no provenance check is disabled.

The focused ELF32/ELF64 workflow now watches the shared public-runner test
inputs as well as native fixtures, so changes to their common contract request
fresh actual-host validation.

## Qualification checkpoint

The published implementation is
[`ef95f1f1e092f2700339b171aa474db5e7d28e6e`](https://github.com/CrispStrobe/ack/commit/ef95f1f1e092f2700339b171aa474db5e7d28e6e),
tree `6981177a6beee1dd58b50bb9bcc356c81c610909`. Its two harness blobs exactly
match the independently reviewed local source; the native gates also watch
these shared test inputs. Subsequent documentation and evidence commits do
not change those compiler, runner, test or workflow bytes.

### Retained-package reproduction and repair

The [retained replay summary](audit/2026-12-04/em64-continuation/diagnostic-replay-summary.json)
and [complete compact evidence](audit/2026-12-04/em64-continuation/diagnostic-replay-evidence.tar.xz)
preserve the original failure, repaired observations, image payloads, native
ELF64 artifact, source snapshots, core bytes and independent review. The
archive is 1,962,564 bytes, SHA-256
`69bbdbc76e2614d3efea486f3f9c33b25e2f41f47e6fb1df550622550b4c36b2`.

These replays use unchanged package source
`1ce683f6061071053a195d105c90bd427f7bc7e7` and Node 24.22.3 with the repaired
harness. They diagnose the test contract; they do not qualify the newer i51
composition or establish a fresh package build.

| Retained-package suite | Original checker | Repaired checker |
| --- | --- | --- |
| Values/comparisons | Eight fatal-core file assertions fail | 24 EM22/EM44 executions, 12 explicit unexecuted EM24 refusals and four control groups pass. |
| Unsigned arithmetic | 36 fatal-core file assertions fail | 94 EM22/EM44 executions, 47 explicit unexecuted EM24 refusals and four control groups pass. |
| Independent checker review | Three original real fatal observations accepted | All 39 deliberate corruptions are rejected, including missing/incorrect cores, extra files, wrong diagnostic/status/model and wrong package/source identities. |

Core validation binds structure, length and executable text to the input EM
image. It does not claim exact equality of every mutable heap, stack or FRA
byte across native/Wasm hosts. The minimal retained runtime subset separately
passes the values replay. Both local browser launches failed before execution
because their browser binaries are unavailable; neither supplies browser
qualification. These failures are retained without fallback pass claims.

### Fresh complete-source gates

All rows below were requested for implementation `ef95f1f1`; the
[initial requests](audit/2026-12-04/em64-continuation/fresh-workflow-requests.json)
retain their original queued states. Current results are recorded separately.
Same-repository duplicate Wasm and focused-native PR jobs are deliberately
skipped and are not execution passes.

| Gate | Exact request | Observed state at this checkpoint |
| --- | --- | --- |
| Actual ELF32/ELF64 and exact predecessors | [47259834649](https://github.com/CrispStrobe/ack/actions/runs/47259834649) | Both passed; original artifacts independently audited. |
| Full Wasm, native oracle, Node and three browsers | [47259834789](https://github.com/CrispStrobe/ack/actions/runs/47259834789) | Both exact64 public-runner steps passed; broader matrix running and final artifact pending. |
| Linux compiler/runtime/package | [47259834679](https://github.com/CrispStrobe/ack/actions/runs/47259834679) | Passed; source, package, relocation and native exact64 artifacts audited. i51 retention gap documented below. |
| Numerical/W64 regressions | [47259834643](https://github.com/CrispStrobe/ack/actions/runs/47259834643) | Passed; W64/constant and retained numerical/runtime streams independently audited. |
| Candidate and pinned consumer compile modes | [47259834626](https://github.com/CrispStrobe/ack/actions/runs/47259834626) | Both passed and audited: 20 compile-only outcomes per compiler, zero target executions. |
| PR Mac/Windows | [47259845228](https://github.com/CrispStrobe/ack/actions/runs/47259845228) | Windows passed and audited. Mac cancelled before assignment; aggregate failure, with no Mac execution. Actual PR merge tree equals the implementation tree. |
| Isolated Intel macOS | [47266477604](https://github.com/CrispStrobe/ack/actions/runs/47266477604) | Requested after the original Mac job remained unassigned for nearly an hour; exact source and current test commands pinned. |

The [native-host summary](audit/2026-12-04/em64-continuation/native-hosts-summary.json)
and [self-contained native evidence](audit/2026-12-04/em64-continuation/native-hosts-evidence.tar.xz)
verify actual ELF32 and ELF64 parser binaries, each with 343 parser cases,
76 value checks and 223 unsigned-arithmetic checks. Each host retains 36 value
and 141 arithmetic public fixtures. The independent audit recomputes 4,104
comparison and 15,696 arithmetic oracle evaluations per host, validates exact
predecessor refusals, narrow-image compatibility, raw outputs and FRA checks,
and directly compares 231 readable modules, 231 compact modules, 90 optimizer
streams and 213 load images across host widths. The 2,224,780-byte archive,
SHA-256 `34510a64d2755cfb2aa0da6b9856afb6990de0999cd4429f6e304edd6cee4b8e`,
retains all 2,308 original artifact members plus the auditors and source
inventories. Original ZIP identities remain recorded separately.

The Linux [source review](audit/2026-12-04/em64-continuation/linux-source-review.json)
matches all 9,766 Git entries and retained source/compiler metadata to clean
`ef95f1f1`. The [delivery review](audit/2026-12-04/em64-continuation/linux-delivery-review.json)
verifies all 770 installed files, package checksums, actual x86-64 ELF headers,
and the matching relocation identity: 32 relocation cells, with 16 executed
ACK smoke outputs and 16 DOS/CP/M link-only outcomes. Staging is hidden during
the relocation check and restored afterward. The separate
[no-baseline exact64 review](audit/2026-12-04/em64-continuation/linux-em64-review.json)
verifies 343 parser cases, 52 value checks and 160 unsigned checks; these counts
remain distinct from the focused before/after gate above. The
[Linux evidence archive](audit/2026-12-04/em64-continuation/linux-host-evidence.tar.gz)
retains raw source, native exact64 and relocation ZIPs, package metadata and
the independent auditors. It omits the duplicate complete SDK ZIP while
preserving its authenticated identity and the actual package-byte review.
The archive is 3,146,978 bytes, SHA-256
`53e85c76f29c7826e80230fe7cc78b0e34b64577916270d4eaa7acdb3c8c5aca`.

The Linux hosted i51 suite and upload steps both report success, but the
unfiltered artifact list contains no i51 suite archive. Log retrieval failed
with a transport error, so the retention cause remains undetermined. A bounded
local replay uses the independently verified Linux SDK from artifact
`15806782650` and emulator source `df59238dbd557083b1270a1f8d615099431b722a`.
All five boards pass `setjmpvolatile.c` at `-O` with exact `@@FINISHED\n\0`
UART output, zero exit and empty stderr; the SDK remains unchanged. The
[replay receipt](audit/2026-12-04/em64-continuation/i51-sdk-replay-summary.json)
and [raw firmware, commands, streams and runner](audit/2026-12-04/em64-continuation/i51-sdk-replay-evidence.tar.gz)
retain this as local packaged-SDK execution, not recovered hosted suite data.
That archive is 88,130 bytes, SHA-256
`da0f8d595c61e47c8614794d4a89544b71b32f434c7fde71107f25706a0d6ec7`.

The [numerical review](audit/2026-12-04/em64-continuation/numerical-review.json)
checks 84 W64 target executions on linux386/linux68k, six rejected wrong-oracle
controls, and 147 constant checks per target: 48 required refusals, 97 frontend
acceptances and two linked runs. Each linked run checks 96 accepted expressions.
The [additional runtime review](audit/2026-12-04/em64-continuation/numerical-runtime-review.json)
checks 36 numeric, eight support and 36 err/warn observations from retained
streams. Frontend per-case runtime outputs and the conditional PowerPC
language-matrix outputs are absent from this artifact; those are not promoted
to independently verified execution. Missing compiler/QEMU executable bytes
also limit those tool hashes to recorded identities.

The [consumer review](audit/2026-12-04/em64-continuation/consumer-summary.json)
checks 40 compiled images, 20 per compiler. Fork-head uses `ef95f1f1`; the
established consumer pin remains `7afa32a0a0f13e865fa2e8104e442689005cd627`.
Both use current harness/input bytes, and both explicitly record zero target
executions. Fourteen distinct receipt-integrity tests run in each job.
The [complete numerical and consumer evidence](audit/2026-12-04/em64-continuation/numerical-consumers-evidence.tar.xz)
retains all five original artifact ZIPs, both consumer logs, source inventories,
audit scripts, reviews and the numerical log-download transport failure.
It is 2,638,928 bytes, SHA-256
`371076beb40d3dd6eeccc355985ad020fc45be101031f1787f166d05fe50694f`.

The [Windows review](audit/2026-12-04/em64-continuation/windows-host-summary.json)
binds actual PR checkout `2e98d0b5cb0183913ed17bae1d3f3442dde2420f` to the
same `6981177a` Git tree as `ef95f1f1`. All 9,766 tracked entries and 562
retained source records match. Its 145 frontend checks, two process controls,
343 initializer-parser cases and four optimizer cells pass retained-byte
review. The parser executable is PE32+ AMD64 while its measured C `long` is
32 bits; binary architecture and C integer width are recorded separately.
The 3,715,257-byte installer matches the source receipt's sole untracked
`ack-setup.exe` and its package manifest/checksums. The raw null tree field
and generated-file dirtiness remain visible in their original receipts.
This is build and installer-byte qualification, not an installed Windows
product or a native Windows full-EM interpreter port. The
[complete Windows evidence](audit/2026-12-04/em64-continuation/windows-host-evidence.tar.gz)
is 4,305,988 bytes, SHA-256
`796669ecc4a66ba956a64790acfb1614b0de203f9aa411f3e5e15328b74d1ca2`.

The original PR Mac request was cancelled before runner assignment at
04:26:46 UTC, with runner ID zero and no execution steps. Its
[final run/job snapshot](audit/2026-12-04/em64-continuation/intel-macos/original-pr-macos-final.json)
retains the failed aggregate, successful Windows job and unavailable Mac log.
No cancellation actor, cause or Mac architecture is inferred. The fork's
existing isolated Intel qualification pattern supplies an
alternative request, bound in the [workflow/source receipt](audit/2026-12-04/em64-continuation/intel-macos/binding.json).
Workflow head `c8f20a84856dc5356f548ad5f46a0456eb083347` checks out exact
`ef95f1f1` before any build. Its [independent preflight](audit/2026-12-04/em64-continuation/intel-macos/independent-preflight.json)
verifies all 21 current Mac build/test commands and the six other original
named steps unchanged. The isolated branch runs only this Mac qualification;
its workflow overlay is not intended for main/default integration.
Explicit source, Darwin/x86-64 and bounded no-Rosetta observations are required,
with source/host and complete command logs retained outside the checkout.
The historical 60-minute job and 55-minute build limits are preserved.
This request neither marks the original PR job successful nor establishes
Apple Silicon qualification. Its executed result is still pending here.

The exact earlier native ELF64 artifact from `1ce683f6` verifies 76 value
checks and 223 arithmetic checks with 141 arithmetic images. Earlier #134 and
#150 native-host aggregates still include cancelled Mac jobs with no steps;
#151's earlier Mac/Windows gate passed. Those different source receipts do not
replace current-source execution or artifact inspection.

Local source `1c33bb44` passes all 343 initializer-parser cases on an actual
ELF64 host. Its ELF32 build preflight stops on missing multilib headers, and
the full native build preflight stops on the missing C `libconfig` dependency.
The [local receipt](audit/2026-12-04/em64-continuation/local-parser-receipt.json)
and [raw evidence](audit/2026-12-04/em64-continuation/native-preflight-and-parser.tar.xz)
retain those separate outcomes. No local interpreter/arithmetic pass is
claimed. Independent production review found no new unsigned64, stack,
initializer or comparison defect; that is review evidence, not execution.

### Delivery boundary

The current PR remains draft until the fresh required gates and their actual
checkouts/artifacts pass review. Main and compatibility `default` alignment
are still pending. No new release or consumer pin is published by this
qualification checkpoint.

## Behavior and remaining boundaries

The combined source contains exact I8/U8 constants and CMI8/CMU8 comparison,
plus ADU8, SBU8, MLU8, DVU8 and RMU8 in the full interpreter. Unsigned addition,
subtraction and multiplication wrap modulo 2^64. Division and remainder retain
fatal and ignored-zero-divisor behavior, including restoration of the trap
mask. Expected arithmetic results come from independent Python integers and
raw byte/CMS8 checks, not the new typed initializer/comparison implementation.

EM22/EM24/EM44 word, pointer and image layouts are unchanged. Public EM24
execution remains an explicit refusal; native EM24 is qualified separately.
Signed arithmetic, shifts, conversions, installed SIG/RTT divide-trap handlers,
wide-address models, native64 backends, consumer pin changes and a durable
release remain outside this increment. Full W64-1, SC01 and the integrated
desktop milestone remain open.

Earlier source-specific evidence remains in the
[W64 boundary report](W64-INTEGER-BOUNDARIES-2026-12-03.md),
[exact64 value report](EM64-VALUES-2026-12-03.md),
[unsigned arithmetic report](EM64-UNSIGNED-2026-12-03.md) and
[i51 repair report](I51-VOLATILE-SETJMP-2026-12-03.md).
