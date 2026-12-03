# W64-1: exact integer boundary audit and repairs

Status: bounded implementation under qualification, 3 December 2026;
[PR #134](https://github.com/CrispStrobe/ack/pull/134).
This is the first audit increment for
[W64-1](SHARED-TOOLCHAIN-ROADMAP.md#w64-1). It does not complete the entire
64-bit program or introduce a wider pointer model or native64 target.

## Source intake and scope

The baseline is `c0dd3410151a26ff5bafe4da09079b84b85b78c2`, preserving the
DOS386 stack repair (#128), 8051 assembler wrapper (#132) and native
external-EM contract (#130). The shared roadmap was reconciled and merged
through #129 at `78e42220030ea1198576da8fa70bf34940a58aea`. Open MINIX68K #127,
i51 floating-runtime #131 and browser external-EM #133 remain separate lanes;
this work does not duplicate or qualify their implementations.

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
target. All 48 inherited baseline cells passed: their prior shift patterns
failed to expose the cross-limb defect. The new generated cases supplied the
12 failing baseline cells. The inherited shift/division fixtures are extended
as well, and the live-pointer reproducer joins the conversion/call fixture.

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
| Existing numerical/integer I/O regressions, same staged compiler | 36/36 pass across both targets and default/`-O6`; both targets' 18 err/warn checks pass. This is the selected local section of `check-c-runtime.sh`, not its other-target aggregate. |
| Full EM transport and language-boundary audit, baseline source | 49 expected-result checks from 61 commands pass. Expected unsupported-operation refusals are identified explicitly. |
| Combined final source and applicable hosted CI | Pending final replay and current-source CI; no all-green integration claim is made at this checkpoint. |

The fixed-diagnostic source tree `d10d667848303a3d6376f471d1960cefb059a17d`
was published as `53b023efaa0ec0be8dc6c0f5bfb33aa0d0888631`; its bytes match
local build/test source `f1557cc9b18ce5276565e761c159518f77dffebe`. Separate
harness revisions, compiled-stage hashes and caller-declared source identities
remain in the reports. Later changes require their own qualification.

The native build covered `linux386 linux68k em22 em24 em44`. An intermediate
build exhausted local disk space, leaving an invalid EM24 archive. Both failure
logs and the archive diagnosis are retained; all generated build products were
then cleaned while preserving baseline evidence, and a fresh full selected
build completed. A subsequent source build reported no remaining work. These
setup failures are not compiler-correctness passes or hidden retries.

## CI and retained evidence

The numerical workflow runs both the 84-cell execution matrix and per-target
constant diagnostics after a successful build, preserving evidence under its
existing runtime artifact. Native macOS/Windows compiler jobs also run the
frontend-only diagnostics. Existing full compiler, hosted Wasm and consumer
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
