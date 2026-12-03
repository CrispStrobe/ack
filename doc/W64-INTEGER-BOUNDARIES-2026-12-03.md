# W64-1: exact integer boundary audit and repairs

Status: original and earlier reconciled-source results are recorded below;
fresh combined W64/SC01/PC86 qualification and integration remain pending,
3 December 2026;
[PR #134](https://github.com/CrispStrobe/ack/pull/134).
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

This continuation now merges SC01 candidate
`1674d25783424c50e95b84328f6faa66614231e8` into `a8e10344`. SC01 remains an
explicit, not-yet-merged dependency. The new composition preserves main
`b98cfcae083977f92fdeff0f493d6de2cf898d13`, including #144's external EM22
compiler route to PC86 boot images, its metadata controls and regular hosted
PC86 execution checks using the native emulator. All original W64 production
changes and audit evidence remain unchanged. The earlier W64/SC01 receipts do
not qualify this later PC86 composition; its fresh combined gate remains
pending.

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
| Applicable hosted CI and integration | Original and earlier reconciled-source results are recorded below. Fresh qualification of the combined W64/SC01/PC86 source and integration remain pending; no all-green integration or release claim is made. |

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
is retained separately at `a8e10344`; its outcome does not qualify the later
PC86 composition. Fresh combined-source qualification remains pending.

The Mac report records clean harness source `6f155abf` and tree `ce4efc81`.
The Windows report records the same head, a null tree and only the untracked
generated `ack-setup.exe`; its tracked-diff digest is empty and its harness
and process-control bytes match Git. Preserve those fields without claiming
a clean Windows worktree or filling its missing tree from the separate Git
comparison. Compiler-source declarations and stable fingerprints retain their
reported binding. Windows process evidence explicitly records `host_os: nt`;
the retained native reports do not establish additional host architectures.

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
