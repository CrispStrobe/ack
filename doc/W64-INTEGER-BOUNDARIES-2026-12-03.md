# W64-1: exact integer boundary audit and repairs

Current combined-source qualification and delivery are recorded in the
[4 December continuation](EM64-QUALIFICATION-2026-12-04.md). The observations
below retain their original source, run and artifact identities.

Status, 3 December 2026: current combined candidate
`333e3903f0c44f0f2d051d59b58579239dd61b38`, tree
`fcf07749998e5a6f72630d1559ff820bf0e7132b`, preserves the bounded repairs,
SC01 `b41bc840`, newer main `7938d152`/#148 and repair/evidence `4a42ef5e`.
Its fresh qualification and integration remain pending.

Earlier implementation checkpoint `68ea90ee35ea307e9a7d95fd6a3e03864f769403`,
tree `50332b29b07e97d3fb745a96b21e63cff1894ad8`, retains the bounded repairs
with SC01 `b41bc840`, main `81627ade`/#146 and the prior DOS capture repair.
**The `68ea90ee` composition has completed its required CI; integration
remains pending.** New retained-artifact audits qualify its #146 inputs
independently of the older full matrix and Mac comparison. The initially
cancelled Mac job passed on retry; its actual source is retained below.
Earlier `2bb507e4` qualification and `0f35b2f2`/`9a850f69` controls remain
separate. [PR #134](https://github.com/CrispStrobe/ack/pull/134) is open.
Main subsequently changed through #148; candidate `333e3903` incorporates it
and repair #150, with fresh combined qualification still required.
This is the first audit increment for
[W64-1](SHARED-TOOLCHAIN-ROADMAP.md#w64-1). It does not complete the entire
64-bit program or introduce a wider pointer model or native64 target.

## Source intake and scope

The baseline is `c0dd3410151a26ff5bafe4da09079b84b85b78c2`, preserving the
DOS386 stack repair (#128), 8051 assembler wrapper (#132) and native
external-EM contract (#130). The shared roadmap was reconciled and merged
through #129 at `78e42220030ea1198576da8fa70bf34940a58aea`. At that original
checkpoint, MINIX68K #127, i51 floating-runtime #131 and browser external-EM
#133 were separate open lanes; the original audit did not qualify them.

The first SC01-dependent continuation, `a8e103441c707be89c304fbdf936ddb209c142e0`,
merged SC01 candidate
`88234b3245355ddece977cda4cb10a8d9ef58cdc` into W64 head
`33fe687592ae73fd49b5d6880a4d001629654900`, preserving main
`fcb1bb595a5f8d8a50963127993ff999cd42dead` and its merged EM, i51 and roadmap
work. Its source-bound receipts remain distinct from the original audit.

The subsequent checkpoint `2bb507e47fb596ac3484b3312cafc6d5ddc727f9` merged
SC01 `1674d25783424c50e95b84328f6faa66614231e8` into `a8e10344`, preserving
main `b98cfcae083977f92fdeff0f493d6de2cf898d13` and #144's public PC86
compiler route. Its completed checks and artifacts retain that exact source;
the native-host PR used `53493b99` with the same `beb057a9` Git tree.

Earlier DOS checkpoint `9a850f69` merged SC01
`0f35b2f235f23bc196a50d1b6d54d8f887ba6ba3` into documentation checkpoint
`ea129f119539f2d4b784058c444cd88123d2fdd0`. It preserved main
`649ced4135eb152b899a38c39b55dff2416b86af`, including #145's native MS-DOS
route and #147's public Wasm route, and fixed the newly shared DOS capture.

Earlier qualified source `68ea90ee` incorporates SC01
`b41bc840e517ec1abeb1805c1c74e44492d357b4`, tree
`2ef7a649f817b55fd67773350e97ce6fc2788961`, and main
`81627adeed23d4f65bbe4de2fd6b3b76e74d815f`, tree
`a4eeff92ab1a3d05f9165fcd8ef46c8b660f7525`. The twelve incoming #146 paths
are retained unchanged, alongside the original W64 repairs and SC01/DOS
focused inputs. The required qualification for that composition is complete,
with source-bound audits below. Main subsequently advanced to
`7938d152b58e0c483d30877be7dc52ed2849d683` through #148; current candidate
`333e3903` reconciles those new i51 inputs with repair #150. Fresh combined
qualification, #134/#136 integration and `default` alignment remain pending.

Affected execution routes are ACK C with eight-byte `long long` on Linux i386
and Linux m68020. Defined integer results are checked with independent Python
integer arithmetic at `-O0`, `-O1` and `-O6`. Invalid C constant expressions
have a separate compiler-diagnostic gate. Full EM22/24/44 load-image and
interpreter restrictions are audited without enabling new integer widths or
changing their ABI. The [companion EM audit](W64-EM-TRANSPORT-2026-12-03.md)
contains the six non-C language mappings and measured refusal boundaries.

## Reproduced defects

The baseline compiler was freshly built and retained separately from repaired
staging. [Initial probes](audit/2026-12-03/w64-integers/baseline-probes/), full
matrix inputs, outputs, executable hashes and failed controls remain in the
[retained evidence](audit/2026-12-03/w64-integers/README.md).

| Component | Input or condition | Baseline observation |
| --- | --- | --- |
| C constant folder | `(-9223372036854775807LL - 1LL) / -1LL`, and `% -1LL` | Compiler process reports a floating-point exception, including in a never-evaluated `0 &&` operand. |
| C constant folder | `1ULL << -1`, `1ULL << 64`, `1ULL >> 64` | Invalid target-width shifts are accepted and can perform invalid host arithmetic while folding. A count of `4294967296ULL` is narrowed to target int zero before the old fold sees it. |
| C constant folder | `sizeof(1 / 0)` and analogous unevaluated operands | Valid surrounding code is rejected instead of safely retaining the operand's type. |
| i386 constant unsigned64 right shift | Volatile `0x0123456789abcdefULL >> 1` | Produces `8091a2b344d5e6f7`; the variable-count route produces the correct `0091a2b3c4d5e6f7`. All three optimization levels reproduce this. |
| i386 unsigned64 division/remainder | Volatile `UINT64_MAX / 2^63` and `% 2^63` | Target receives signal 8 at all three optimization levels. Expected quotient/remainder are 1/`0x7fffffffffffffff`. |
| i386 signed64 division/remainder | Volatile `INT64_MIN / INT64_MIN` and `% INT64_MIN` | Target receives signal 8; the defined quotient/remainder are 1/0. |
| m68020 constant unsigned64 right shift | Volatile `(2^53 + 1) >> 1` | Produces `0010000080000000` instead of `0010000000000000`. |
| m68020 unsigned64 division/remainder | Divisor at or above `2^63` | Normalization mishandles the complementary count of 32, producing an incorrect quotient/remainder. Signed minimum divisors reuse this magnitude route. |
| m68020 division helper register preservation | Normalized divisor below `2^63`, with live caller pointers | The helper saves `d7` in `a2` without preserving the caller's `a2`. Optimized code later writes through the clobbered address and receives signal 11. A minimized four-live-pointer program reproduces the defect at all three optimization levels. |

The compiler crash is distinct from target arithmetic defects. C's
`INT64_MIN / -1` and invalid shift counts are required diagnostic cases here;
they are excluded from the defined arithmetic oracle. Unevaluated operands
still require safe type checking and must not invoke invalid host arithmetic.

## Repair design

### C constant folding

The folder checks signed minimum for the actual target type, the divisor and
the target shift width before host arithmetic. Evaluated invalid constants
produce errors; already-known or `sizeof` operands use the frontend's warning
and recovery approach. Shift counts are checked after integer promotion and
before narrowing the right operand to target int, so a count of `2^32` cannot
become a seemingly valid zero. Valid mixed-width operations such as a signed32
minimum divided by `-1LL` remain accepted.

The minimum check uses the target mask, not the host `long` width. This is
bounded robustness work, not a promise to detect every C undefined expression.
The reviewed minimum/shift guards preserve LP64 and LLP64 host distinctions.

### Native code generation and helpers

The i386 constant unsigned-right-shift rule now shifts the low limb with bits
from the high limb, then shifts the high limb. The m68020 rule retains the
correct high limb for its cross-limb combination. Asymmetric boundary patterns
are needed to distinguish these defects from superficially plausible output.

Both division helpers handle divisors at or above `2^63` by unsigned
comparison/subtraction: the only possible quotient is 0 or 1. This avoids the
invalid normalization count. The m68020 helper uses high-word magnitudes from
`d0`/`d1`, because its signed wrappers do not rewrite the original signed high
words in their stack arguments.

The m68020 normalized path also preserves `d7` on its own stack instead of
borrowing caller-owned `a2`; only that path's five stack operand offsets move
by four bytes. Its small-divisor and high-divisor paths retain their existing
stack layout. Backend declarations identify `a2` as a register-variable
location, so keeping a pointer there across the helper is valid generated code.

## Qualification method and observations

The permanent [execution gate](../scripts/test-wide-integers.py) has six new
fixture families plus eight inherited long-long families. Two targets and
three optimization levels make **84 required cells**. Python's arbitrary
precision integers compute expected values. The target observer reads object
bytes through unsigned characters and reports explicit little/big endian
order; target wide shifts, comparisons or integer formatting do not calculate
the oracle. Formatted I/O has its own fixture. A compiled control must accept
its correct expectation and reject a deliberately changed expectation.

The original long-long fixture set was not selected by any platform test
target. All 48 inherited cells passed in the first baseline run: their prior
shift patterns failed to expose the cross-limb defect. Its new generated cases
supplied 12 failing cells. The final gate also extends the inherited
shift/division fixtures and adds the live-pointer reproducer to the
conversion/call fixture. Replaying these exact final inputs against the
preserved original compiler produces **27 failures out of 84**; the repaired
compiler passes **84/84**. The different earlier fixture identities and their
results remain preserved.

The [constant-expression gate](../tests/wide-integers/constant-errors.py)
requires **147 checks per target** when a runner is supplied: 48 required
diagnostics, 97 frontend acceptances and two linked executions at `-O0`/`-O6`.
The 97 acceptances contain one data-model check, 26 valid arithmetic/promotion
boundaries and 70 unevaluated operands. Compilation stops at readable EM for
the frontend cases. A crash, signal, sanitizer report or timeout never counts
as the required diagnostic. macOS/Windows CI omit the runner and therefore
require 145 frontend checks each.

| Retained run | Observed result and qualification boundary |
| --- | --- |
| Fresh baseline execution, `c0dd3410` | 72/84 pass; 12 failures cover shifts/division on both targets and all three optimization levels. |
| Expanded baseline diagnostics, same compiler | 87/147 pass; 60 failures include 44 invalid evaluated expressions, 14 unevaluated operands and two failed combined-runtime builds. Fourteen compiler commands report floating-point exceptions. |
| First repaired execution, local source `f1557cc9` | 83/84 pass; the remaining Linux m68k `-O6` division SIGSEGV exposed the caller-register defect above. This intermediate result is retained as a failure. |
| Repaired diagnostic replay, local source `f1557cc9` | 147/147 on each target, stable compiler fingerprints, four executions with status zero and exact empty stdout/stderr. Initial missing-dependency attempts remain separately recorded. |
| Final execution gate against original `c0dd3410` staging | 57/84 pass; 27 fail: generated shifts 6, generated division 6, m68k live-pointer calls 3, expanded inherited shifts 6 and expanded inherited division 6. All 220 staged entries still match the original baseline inventory before and after the replay. |
| Final execution gate against repaired source `45cbacd49` | **84/84 pass**, including all six correct-output and deliberately-wrong-output oracle controls. Both runs use the same final harness, fixture and expected-output identities. |
| Final diagnostics with hardened capture harness `d76258b4`, compiler `45cbacd49` | **147/147 on each target**; stable compiler fingerprints and all four linked executions succeed. Independent replay of the same capture change also passes 147/147 on i386. |
| Existing numerical/integer I/O regressions, final compiler `45cbacd49` | **36/36 pass** across both targets and default/`-O6`; both targets' **18 err/warn checks** pass. This is the selected local section of `check-c-runtime.sh`, not its other-target aggregate. The earlier `f1557cc9` run remains separate. |
| Direct m68020 helper register controls | All four helpers across small, normalized/corrected and both high-divisor paths pass **16/16** after repair; the four normalized-path controls fail before repair. |
| Process-capture controls | **3/3 POSIX controls pass** (normal, timed-out tree, signaled leader); injected cleanup refusal returns promptly, reports failure and omits unstable hashes. The native Windows process-tree control was included in the passing original-head Windows job recorded below. |
| Full EM transport and language-boundary audit, baseline source | 49 expected-result checks from 61 commands pass. Expected unsupported-operation refusals are identified explicitly. |
| Applicable hosted CI and integration | Earlier `2bb507e4` results, its Mac boundary and `0f35b2f2`/`9a850f69` focused controls retain their sources. The `68ea90ee` DOS/#146 composition passes completed CI and retained-artifact audits. The later #148/#150 composition requires fresh qualification; no integration or release claim is made. |

The fixed-diagnostic source tree `d10d667848303a3d6376f471d1960cefb059a17d`
was published as `53b023efaa0ec0be8dc6c0f5bfb33aa0d0888631`; its bytes match
local build/test source `f1557cc9b18ce5276565e761c159518f77dffebe`. Separate
harness revisions, compiled-stage hashes and caller-declared source identities
remain in the reports.

Final production/build source `45cbacd49f4b6756c353b312b39aa0d1b54ec79e` has
tree `000f92932f9a73129784b9a54666251400e7dde3`, published unchanged as
`509b33c5bd66026336174cc39535e53ee80e3ac7`. Both final execution reports record
clean compiler-source and harness checkouts. The later capture-only harness
source `d76258b4a20f72295d027a3ecdb0e83c182a0a5f` has tree
`13736ec198c80843106474a58222b7e982855a69`, published unchanged as
`a2cd0443871aa10e250c0d55e730fc952b3c06db`. It changes test capture and the
Windows control step, with no compiler or target runtime change. Final
diagnostic reports distinguish that harness from the `45cbacd49` compiler.

The native build covered `linux386 linux68k em22 em24 em44`. An intermediate
build exhausted local disk space, leaving an invalid EM24 archive. Both failure
logs and the archive diagnosis are retained; all generated build products were
then cleaned while preserving baseline evidence, and a fresh full selected
build completed. The register repair rebuilt its assembly object, library and
staged library in three steps. The build at final source `45cbacd49` reported
no remaining work. The setup failures are not compiler-correctness passes or
hidden retries.

## CI and retained evidence

### Historical hosted results

The 3 December 2026 intake recorded these results for original W64 sources.
The final candidate head is `33fe687592ae73fd49b5d6880a4d001629654900`;
the earlier production source is
`509b33c5bd66026336174cc39535e53ee80e3ac7`. These receipts do not describe the
SC01-dependent reconciliation above.

| Qualifying source | Gate | Observed result |
| --- | --- | --- |
| Final candidate `33fe6875` | [Linux compiler](https://github.com/CrispStrobe/ack/actions/runs/47083144177) | Passed. |
| Final candidate `33fe6875` | [Numerical and wide-integer checks](https://github.com/CrispStrobe/ack/actions/runs/47083144098) | Passed. |
| Final candidate `33fe6875` | [Consumers](https://github.com/CrispStrobe/ack/actions/runs/47083144113) | Passed. |
| Production source `509b33c5` | [Full Wasm](https://github.com/CrispStrobe/ack/actions/runs/47081552274) | Passed; this precedes the final capture-harness revision. |
| Final candidate `33fe6875` | [Native hosts](https://github.com/CrispStrobe/ack/actions/runs/47083266619) | Windows job `144172494213` passed. macOS was cancelled before steps or runner assignment; no macOS compiler failure was observed. |

The original macOS compiler-diagnostics gap was subsequently closed at the
source-bound checkpoint below. The existing full-Wasm pass does not establish
Wasm-hosted execution of the new 84-cell wide-integer fixture matrix.

### Earlier SC01-dependent checkpoint

Push source `a8e103441c707be89c304fbdf936ddb209c142e0` and native-host PR
source `6f155abf4fc4708f4d09c2331b51120bd5524730` have the same Git tree,
`ce4efc81afd9649b3239dcb3f6f85f074d0fb44e`. They precede #144 and retain
their own qualification boundaries:

| Source | Gate | Observed result |
| --- | --- | --- |
| Push `a8e10344` | [Linux compiler](https://github.com/CrispStrobe/ack/actions/runs/47146523562) and [both consumers](https://github.com/CrispStrobe/ack/actions/runs/47146523555) | Passed. |
| Push `a8e10344` | [Numerical and W64](https://github.com/CrispStrobe/ack/actions/runs/47146523550) | Passed; retained reports independently confirm 84 runtime cells and 147 diagnostic/acceptance/runtime checks per target. |
| PR source `6f155abf` | [Native hosts](https://github.com/CrispStrobe/ack/actions/runs/47146539283) | macOS and Windows passed, each with 145 frontend checks. Windows additionally passed both normal/timeout process controls. |

The immutable [retained evidence](https://github.com/CrispStrobe/ack/tree/9963696ff770d9c0eddec6ac13c190b063065c4d/doc/audit/2026-12-03/w64-integers/reconciliation/qualification-a8)
preserves the three raw ZIPs, their digests, case-level checks and provenance
limits. The [source-composition checkpoint](https://github.com/CrispStrobe/ack/commit/e5d8c27111cd701d392b252807a17caeb25819e7)
records the separate Git comparison.

The earlier [full Wasm run](https://github.com/CrispStrobe/ack/actions/runs/47146523441)
passed and is retained separately at `a8e10344`; its outcome does not qualify
later source changes. The PC86-aware `2bb507e4` result and current DOS
reconciliation have separate subsections below.

The Mac report records clean harness source `6f155abf` and tree `ce4efc81`.
The Windows report records the same head, a null tree and only the untracked
generated `ack-setup.exe`; its tracked-diff digest is empty and its harness
and process-control bytes match Git. Preserve those fields without claiming
a clean Windows worktree or filling its missing tree from the separate Git
comparison. Compiler-source declarations and stable fingerprints retain their
reported binding. Windows process evidence explicitly records `host_os: nt`;
the retained native reports do not establish additional host architectures.

### Earlier PC86-aware checkpoint at 2bb507e4

Push source `2bb507e47fb596ac3484b3312cafc6d5ddc727f9` and actual PR checkout
`53493b99d0c7ebe9825f8f5f2930c0461c54d8b4` share tree
`beb057a9e7f3204e1446e94450f2329f678ad632`. The immutable
[completed checkpoint](https://github.com/CrispStrobe/ack/tree/3c037a510145c7510e0e64c3490d8bb846172667/doc/audit/2026-12-03/w64-integers/reconciliation/pc86-integration/completed-2bb)
retains raw reports, workflow snapshots and independent audits:

| Actual source | Gate | Observed result |
| --- | --- | --- |
| Push `2bb507e4` | [Linux](https://github.com/CrispStrobe/ack/actions/runs/47157505082) | Passed, 77 steps. |
| Push `2bb507e4`; PR `53493b99` separately | [Numerical push](https://github.com/CrispStrobe/ack/actions/runs/47157505263) / [PR](https://github.com/CrispStrobe/ack/actions/runs/47157527520) | Both passed. The retained PR archive independently verifies 84 runtime cells, six wrong-oracle controls and 147 constant checks per target. |
| Push `2bb507e4`; PR `53493b99` separately | [Consumer push](https://github.com/CrispStrobe/ack/actions/runs/47157505018) / [PR](https://github.com/CrispStrobe/ack/actions/runs/47157527417) | Both jobs in each passed. The consumer-pin compiler remains `7afa32a0`; these are compile outcomes, not target executions. |
| Push `2bb507e4` | [Full Wasm](https://github.com/CrispStrobe/ack/actions/runs/47157505095) | Passed, 71 steps; original artifact `15756229195` was independently audited. |
| PR `53493b99` | [Native hosts](https://github.com/CrispStrobe/ack/actions/runs/47157527451) | Windows job `144435546248` passed; Mac job `144435546006` was cancelled before steps. Aggregate workflow: **failure**. |

Each consumer workflow identifies its harness checkout. Fork-head builds that
candidate compiler; consumer-pin instead builds
`7afa32a0a0f13e865fa2e8104e442689005cd627`. Their compiler identities and
compile-only outcomes are retained separately.

The Wasm archive has SHA-256
`83a3311ba929bd07f926d0e4a33be0253c065a73f0775050cbc2b44ab5f59079`.
The audits verify package/descriptors/layouts and 592 matrix cells per compiler
column, with 460 checked native-runner executions and 132 explicit exclusions.
Of those execution outcomes, 412 retain guest exit status and 48 PC86/Z80bench
contracts do not. Node/Chromium/Firefox/WebKit artifacts match native bytes;
hosted compilation does not imply guest execution inside a browser. The 25
external-EM controls include PC86 receipts using the native emulator; absent
raw external-EM images/stdout prevent replay of those particular receipts.
Neither the general full-Wasm matrix nor this archive establishes Wasm-hosted
execution of the separate new 84-cell wide-integer fixture suite.

The Windows raw report confirms `53493b99`, 145 frontend checks and two process
controls. Its tree is null, status contains `?? ack-setup.exe`, and the tracked
diff is empty. The independent Git comparison does not populate that missing
field. Stable compiler fingerprints retain their reported binding; absent
compiler binaries were not independently rehashed. Explicit host OS is `nt`;
no additional host architecture or target-runtime execution is inferred.

The cancelled Mac job executed zero steps and produced no Mac artifact. Its
log endpoint returned `BlobNotFound`; no explicit cancellation reason was
obtained. The prior successful Mac job `144395986675` remains bound to
`6f155abf`, tree `ce4efc81`, and 145 frontend checks. The independent
source-composition review establishes unchanged native implementation, build
recipes and executed test payloads through `2bb507e4`. Whole-source provenance
inputs and moving host dependencies differ; this is not fresh Mac execution,
an identical final artifact, an inferred architecture or desktop release proof.

### Earlier DOS reconciliation at 9a850f69

The preceding 3 December checkpoint at W64 `9a850f69` and SC01 `0f35b2f2`
included main `649ced41` and the shared DOS capture repair. Its immutable
[reconciliation evidence](https://github.com/CrispStrobe/ack/tree/8f372249e3285a55c63449bb0f5dccdcd95fddca/doc/audit/2026-12-03/w64-integers/reconciliation/dos86-integration)
retains the focused controls and source comparisons. The tested input hashes
match the published source; preflight passed 134 metadata controls,
44 external-EM request controls and 37 DOS unit
controls. The before/after process probe retains #145's false success after
10.065 seconds for a 0.25-second deadline; the repaired helper returns a timeout
with complete capture after 0.251 seconds and no remaining owned process group.
Direct-child completion and pipe EOF now share one deadline, with bounded
cleanup; incomplete capture fails. Non-POSIX direct-process-only cleanup and
escaped-session limits remain explicit.

A focused **test overlay**, using the verified `2bb` compiled package plus the
then-updated API and builder-derived declarations, passed 23 controls and preserved 149
base payload files. Readable DOS EM22 at O0/O1 compiles to COM artifacts. This
is not a clean rebuilt package, compact-input qualification, native-byte parity,
DOS guest execution or a new full matrix; no current clean package/source hash
or release is inferred.

Separate runner checks at published SC01 `0f35b2f2`, tree
`32458d0488ef80f5f2976067884ab2164c0e8234`, passed 37 unit and seven live logical
controls: six DOSBox-X executions and one stale-directory refusal. Those
helper/test bytes remain unchanged. Authenticated historical ACK source `51c3e61b`
assembles only the fixed launcher; guest controls are hand encoded. All 770
historical package entries and 74 DOSBox shared-library fingerprints were
checked unchanged. This qualifies the bounded runner controls, not current
W64 code generation, DOS386, browser execution or the whole target matrix.

The preceding `9a850f69` checkpoint on 3 December initially requested
[full Wasm 47172395472](https://github.com/CrispStrobe/ack/actions/runs/47172395472),
[Linux 47172395422](https://github.com/CrispStrobe/ack/actions/runs/47172395422),
[numerical 47172395600](https://github.com/CrispStrobe/ack/actions/runs/47172395600)
and [consumers 47172395529](https://github.com/CrispStrobe/ack/actions/runs/47172395529),
then observed them queued. Prospective PR merge
`7887a63456c02d37fd0f65ed24494f91fa5cd4f0` matched the `9a850f69` tree;
no actual job checkout was established in that snapshot. These are historical
requests and a prospective identity, not the current source's gates.

### Current reconciliation including i51

The 19:20 CET intake observed #146 open; it merged at 19:21:39 CET into
main `81627ade`. The [intake preservation record](https://github.com/CrispStrobe/ack/tree/4384f8a9c55f245df762c2688027b428fadbc719/doc/audit/2026-12-03/w64-integers/reconciliation/i51-intake)
confirms its twelve disjoint paths are preserved unchanged in SC01
`b41bc840` and W64 `68ea90ee`: i51 code generation, startup, setjmp/libc and
the i51 `-O` linker route now enter the native and Wasm binaries. SC01 and DOS
focused input bytes remain those checked at `0f35b2f2`/`9a850f69`; those controls,
the old compiled-package overlay and Mac comparison do not qualify these new
compiler/runtime inputs. The fresh results for that composition are recorded
below. Subsequent main #148 and repair #150 remain a new qualification boundary
before integration.

The following runs were requested for then-current source `68ea90ee`. States
below are the initial publication observations, not completed qualification:

| Gate | Run | Initial state |
| --- | --- | --- |
| Push full Wasm | [47175844407](https://github.com/CrispStrobe/ack/actions/runs/47175844407) | Pending |
| Push Linux | [47175844406](https://github.com/CrispStrobe/ack/actions/runs/47175844406) | Queued |
| Push numerical | [47175844409](https://github.com/CrispStrobe/ack/actions/runs/47175844409) | Pending |
| Push consumers | [47175844509](https://github.com/CrispStrobe/ack/actions/runs/47175844509) | Queued |
| PR native hosts | [47175863337](https://github.com/CrispStrobe/ack/actions/runs/47175863337) | Pending; actual checkout unverified |
| PR numerical | [47175863934](https://github.com/CrispStrobe/ack/actions/runs/47175863934) | Queued |
| PR consumers | [47175863368](https://github.com/CrispStrobe/ack/actions/runs/47175863368) | Queued |
| Duplicate PR Wasm | [47175863353](https://github.com/CrispStrobe/ack/actions/runs/47175863353) | Skipped; no qualification |

Prospective PR merge `d42044089a6b8bebc420cdc2eb4a7f6fe26cf385` has parents
`81627ade` and `68ea90ee`, and the same full `50332b29` tree as the latter.
At initial publication this was only a ref comparison, not an observed job
checkout. The completed Windows job and Mac retry subsequently verified this
actual checkout; their reports remain bound to it. The old `53493b99` and
`7887a634` identities are not relabelled as current job sources. No #134/#136
merge or `default` alignment is established by these qualification results.

The earlier read-only policy observation at main `566b073d` found main
unprotected, required-check enforcement off with empty contexts/checks, and
`rulesets: []`. No rule or protection setting was changed. That observation
does not qualify source or relax PLAN's relevant-gate requirement; live refs
and rules must be checked again before any later integration.

### Completed qualification of the `68ea90ee` composition

The initially queued runs above subsequently completed. The source for the
push jobs remains `68ea90ee35ea307e9a7d95fd6a3e03864f769403`, tree
`50332b29b07e97d3fb745a96b21e63cff1894ad8`. The native PR checkout is actually
`d42044089a6b8bebc420cdc2eb4a7f6fe26cf385`, with parents `81627ade` and
`68ea90ee` and that identical full tree. The review does not substitute the
later documentation head `5d761e53` for these build identities; its five
changed files are Markdown only.

| Gate | Completed result |
| --- | --- |
| [Full Wasm 47175844407](https://github.com/CrispStrobe/ack/actions/runs/47175844407) | Passed, including all 71 steps of job `144501338804`. |
| [Linux 47175844406](https://github.com/CrispStrobe/ack/actions/runs/47175844406) | Passed; package and relocation evidence independently reviewed. |
| [Numerical 47175844409](https://github.com/CrispStrobe/ack/actions/runs/47175844409) | Passed; W64 source, binaries, streams, diagnostic records and wrong-oracle controls independently reviewed. |
| [Consumers 47175844509](https://github.com/CrispStrobe/ack/actions/runs/47175844509) | Both consumer jobs passed. Their recorded supplier/harness identities remain distinct. |
| [Native PR 47175863337](https://github.com/CrispStrobe/ack/actions/runs/47175863337) | Windows passed in attempt 1; Mac was cancelled before steps. Attempt 2 Mac job `144561867921` passed all 11 steps, making the native aggregate successful. |
| [PR numerical 47175863934](https://github.com/CrispStrobe/ack/actions/runs/47175863934) and [PR consumers 47175863368](https://github.com/CrispStrobe/ack/actions/runs/47175863368) | Passed. The duplicate PR Wasm run remains skipped and supplies no additional qualification. |

The [retained closeout audits](audit/2026-12-03/w64-integers/reconciliation/continuation-68ea/)
verify actual archive and report bytes rather than relying only on workflow
status. Original raw reports, missing fields, exclusions and failed attempts
are preserved.

| Independently reviewed evidence | Verified scope |
| --- | --- |
| Hosted package and SC01 layout | 150 package payloads, 551 filesystem payloads, all 24 descriptors, 46 positive layout links and 46 deliberate frontend refusals. Source is clean `68ea90ee`. |
| Full target matrix | 78,675 assertions, 9,324 retained-file rehashes, 2,368 hosted/native byte comparisons, 4,144 retained artifact instances and 1,184 cross-report native-byte comparisons. Each hosted compiler has 592 compilation cells, 460 checked native-runner executions and 132 explicit exclusions. |
| Numerical W64 gate | All 84 cells, 306 source instances, 84 binaries and 528 streams rechecked; all six deliberately wrong oracle controls retained. Both targets pass 147 diagnostic/runtime checks each. |
| Linux package and relocation | All 770 installed entries match; 32 relocation checks comprise 16 executions and 16 link-only checks, with staging hidden and restored. The retained relocation report does not include executable bytes, so those particular binary hashes remain receipt-bound. |
| Windows frontend and package | 145 frontend cases and both process controls verified, with installer bytes and source manifest authenticated. Raw harness `tree: null` and untracked generated files remain unchanged; independent Git-tree agreement does not fill missing raw fields. Installer-byte verification does not establish an actual installation. |
| [Mac source and artifact audit](audit/2026-12-03/w64-integers/reconciliation/continuation-68ea/mac-completed/artifact-review.json) | The entire 9,682-entry source inventory matches Git: 9,674 regular files and eight symlink targets. Rehashed 652 C-source, 257 Algol, 11 optimizer and 60 MIPS retained records. Verified 90 C source cells and all 37 comparison records; 36 artifact-pair comparisons were independently recomputed, while tool stability remains receipt-bound. Also verified 42 Algol members, four optimizer paths with two altered-output controls, and 12 MIPS table controls. |
| [Mac frontend](audit/2026-12-03/w64-integers/reconciliation/continuation-68ea/mac-completed/wide-constants-review.json) | 145 source files, 145 stdout streams, 145 stderr streams and 97 readable-EM outputs rehashed. All 145 frontend checks pass. Clean harness checkout is `d42044089`, tree `50332b29`; 42 recorded compiler fingerprints are stable. The Mac ZIPs retain neither the compiler executable bytes nor staged archive bytes, so those contents were not independently rehashed. |

The hosted matrix runs compilers in Node, Chromium, Firefox and WebKit and
checks their emitted artifacts through the named native qualification runners.
It does not turn every target's guest execution into browser execution. The
Mac and Windows frontend checks do not execute the Linux target programs,
and these reports establish neither an additional host architecture nor a
native Windows full-interpreter port. Native archives/installers remain CI
evidence; no durable SDK release is inferred.

The interrupted local review and its recovery also remain explicit. The first
full-matrix audit was terminated during the environment failure; the subsequent
complete rerun passed and is the retained completed result. The originally
cancelled Mac attempt is not rewritten as successful, and the unused Intel
fallback workflow was not needed after the ordinary retry passed.

### New main after the completed qualification

At 21:37:16 CET, [#148](https://github.com/CrispStrobe/ack/pull/148) merged
head `86472a9116c6750db79524a144ba7e86c5a5f254` into the previous
`81627ade` main, producing `7938d152b58e0c483d30877be7dc52ed2849d683`.
That i51 compiler change is outside the completed `68ea90ee` tree. The
volatile/setjmp repair in [#150](https://github.com/CrispStrobe/ack/pull/150)
is a separate candidate with its own before/after and hosted gates.

The current candidate
[`333e3903f0c44f0f2d051d59b58579239dd61b38`](https://github.com/CrispStrobe/ack/commit/333e3903f0c44f0f2d051d59b58579239dd61b38),
tree `fcf07749998e5a6f72630d1559ff820bf0e7132b`, reconciles parents
`5d761e53`, newer main `7938d152` and repair/evidence
`4a42ef5e0a434b67208d79e1f241faba4cc5b0ac`. All 21 incoming non-workflow
paths match the repaired source. The native workflow preserves the W64 gates
while incorporating #148's existing `hot.c` capacity exclusions.

Fresh CI has been requested for this combined source:
[Wasm 47199427057](https://github.com/CrispStrobe/ack/actions/runs/47199427057),
[Linux 47199426853](https://github.com/CrispStrobe/ack/actions/runs/47199426853),
[numerical 47199426872](https://github.com/CrispStrobe/ack/actions/runs/47199426872),
[consumers 47199427035](https://github.com/CrispStrobe/ack/actions/runs/47199427035)
and [native PR 47199440737](https://github.com/CrispStrobe/ack/actions/runs/47199440737).
These were queued at the request observation. Neither the completed
pre-#148 results nor the repair's separate local execution results establish
combined qualification. No #134/#136 merge or `main`/`default` alignment is
claimed here.

### Maintained gates and evidence

The numerical workflow runs both the 84-cell execution matrix and per-target
constant diagnostics after a successful build, preserving evidence under its
existing runtime artifact. Native macOS/Windows compiler jobs also run the
frontend-only diagnostics. The diagnostic runner uses file-backed capture and
bounded waits; on Windows, it terminates the process tree before falling back
to the driver alone. Unconfirmed cleanup fails the gate without hashing
potentially changing output. A real parent/child control runs before the
Windows compiler build. Existing full compiler, hosted Wasm and consumer
jobs remain applicable to the changed source; queueing or skipped jobs do not
qualify it. [PR #134](https://github.com/CrispStrobe/ack/pull/134) records current
checkpoint and delivery status.

The [evidence index](audit/2026-12-03/w64-integers/README.md) lists deterministic
archives, file manifests, source identities and retained failed controls.
Reports preserve original absolute command paths as historical provenance;
reproduction uses a fresh checkout, matching staged compiler and available
QEMU runners. The [test README](../tests/wide-integers/README.md) provides the
maintained commands and explains source binding.

## Remaining W64 work

| Boundary | Measured result | Still open |
| --- | --- | --- |
| C on existing i386/m68020 | Defined integer boundary fixtures, diagnostic controls and helper/codegen repairs above | Complete operation/property coverage, every conversion, other targets and Wasm-hosted execution of these new wide fixtures |
| Typed EM constants and optimizers | Nine I8/U8 boundary tokens survive encoding, decoding and both optimizer routes exactly | Wide arithmetic folding and a complete load/link/execute contract |
| Full EM assembler | I4/U4 controls assemble; even `0I8` is refused as exceeding loader capability | Compatible or versioned wide integer initializers |
| Full EM interpreter | `ADI 8`, `ADU 8`, `CMI 8` and 4-to-8-byte `CII` refuse measured operations; bytewise `AND 8` and an eight-byte return area work | Integer64 arithmetic/conversions and language/runtime mappings |
| Other languages | Current mappings documented individually; Fortran `INTEGER*8` and Occam long-size eight are explicitly rejected in probes | Qualified wide types and their language-specific overflow semantics; configurable Pascal/Modula-2 long widths are not a universal refusal or a qualification |
| Small targets, consumers and browser values | No new mapping or capability is advertised | ABI-stable helpers, capacity refusals, exact serialization and Cowgol/CrispBASIC adoption |

Existing EM22/24/44 images and 32-bit pointer/address models remain the
compatibility baseline. W64-2's wider address formats, W64-3's native
x86_64/AArch64 backends and W64-4's consumer adoption retain separate gates.
