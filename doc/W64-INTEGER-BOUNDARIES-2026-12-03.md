# W64-1: exact integer boundary audit and repairs

Status: implementation and qualification in progress, 3 December 2026.
This is the first bounded audit increment for
[W64-1](SHARED-TOOLCHAIN-ROADMAP.md#w64-1). It does not complete the entire
64-bit program or introduce a wider pointer model or native64 target.

## Source intake and scope

The audit starts from `c0dd3410151a26ff5bafe4da09079b84b85b78c2`, preserving
the DOS386 stack repair (#128), 8051 assembler wrapper (#132) and native
external-EM contract (#130). The shared roadmap is reconciled in #129;
MINIX68K #127 and i51 floating-runtime #131 are separate reviewed work.

Affected routes are ACK C with eight-byte `long long` on Linux i386 and the
Linux m68020 comparison route. Defined integer results are checked with
independent Python integer arithmetic at `-O0`, `-O1` and `-O6`. Invalid C
constant expressions are a separate compiler-diagnostic gate. Full EM22/24/44
load-image and interpreter restrictions are audited without enabling new
integer widths or changing their ABI.

## Reproduced baseline defects

The baseline was freshly built from the source above. Its compiler package
is retained separately from the repaired staging tree. Initial raw probes are
under [baseline-probes](audit/2026-12-03/w64-integers/baseline-probes/).

| Component | Input | Baseline observation |
| --- | --- | --- |
| C constant folder | `(-9223372036854775807LL - 1LL) / -1LL`, and `% -1LL` | Compiler process reports a floating-point exception, including when nested in a never-evaluated `0 &&` operand. |
| C constant folder | `1ULL << -1`, `1ULL << 64`, `1ULL >> 64` | Compilation succeeds without a diagnostic and executes an invalid host shift while folding. |
| i386 constant unsigned64 right shift | Volatile `0x0123456789abcdefULL >> 1` | Produces `8091a2b344d5e6f7`; the variable-count route produces the correct `0091a2b3c4d5e6f7`. All three optimization levels reproduce this. |
| i386 unsigned64 division/remainder | Volatile `UINT64_MAX / 2^63` and `% 2^63` | Target receives signal 8 at all three optimization levels. Expected quotient is 1 and remainder is `0x7fffffffffffffff`. |
| i386 signed64 division/remainder | Volatile `INT64_MIN / INT64_MIN` and `% INT64_MIN` | Target receives signal 8 at all three optimization levels. Both operations are defined; expected quotient/remainder are 1/0. |

The compiler crash is distinct from the target arithmetic defects. C's
`INT64_MIN / -1` and invalid shift counts are not passing arithmetic cases;
the compiler must diagnose them without invoking undefined host operations.
Unevaluated operands still need safe type checking and must not crash or
prevent valid surrounding code from compiling.

## Repair design

The C constant folder checks the signed minimum for the actual target type,
the divisor and the target shift width before performing host arithmetic.
Invalid evaluated constants produce errors; already-known or `sizeof`
operands use the existing warning/recovery approach without evaluating the
invalid operation. This is bounded robustness work, not a promise to detect
every C undefined expression.

The i386 constant unsigned-right-shift rule now shifts the low limb with bits
from the high limb, then shifts the high limb. The division helper handles
divisors at or above 2^63 with an unsigned comparison/subtraction: the only
possible quotient is 0 or 1. This avoids normalizing with an x86 shift count
of 32, which the CPU masks to zero. The existing helper register and stack
contracts are preserved. Signed wrappers reuse unsigned magnitudes, so the
same fix covers a signed minimum divisor.

Independent boundary fixtures and the inherited eight long-long fixture
families form the regression gate. The original fixture set was not selected
by a platform test target. Its unsigned shift examples also lack the
asymmetric boundary bit patterns needed to expose this defect reliably.
The m68020 route is being checked separately; no repaired m68020 result is
claimed at this checkpoint.

## Wider support boundaries

| Stage | Audited starting capability | Remaining work |
| --- | --- | --- |
| C frontend | Target descriptors can enable eight-byte `long long`; typed wide constants are emitted as data plus loads. | Exact operation, constant/runtime, conversion, call and I/O qualification is per target. Unsuffixed literals retain the implemented ANSI-era selection rules. |
| EM encoder/decoder and optimizers | Typed wide data constants retain their text and explicit width. Ordinary immediate operands remain bounded. | Verify complete transport and optimize/link/run paths; do not infer wider addresses from wide data. |
| Full EM assembler | `util/ass/assci.c` rejects integer initializer widths above four bytes. | Versioned or compatible wide-data implementation is still required. |
| Full EM interpreter | Integer arithmetic and conversion dispatch accept narrower integer widths; eight-byte floating values and result storage already exist. | Eight-byte integer arithmetic/conversions and language/runtime mappings remain unimplemented. |
| Native i386/m68020 | Existing descriptors, backend rules and runtime helpers expose eight-byte integer routes. | This audit tests their boundary behavior; rule presence alone is insufficient. |
| Other languages and targets | No new wide-type mapping is introduced by this increment. | Each frontend, target/helper ABI, browser serialization and consumer needs separate evidence. |

Existing EM22/24/44 images, 32-bit pointer/address models and public browser
input profiles remain the compatibility baseline. W64-2's wider address
formats, W64-3's native x86_64/AArch64 backends and W64-4's consumer adoption
retain their separate gates.

## Qualification still to complete

- Run the independent oracle and compiler-diagnostic gate before and after
  each repair; retain exact source, fixture, artifact and runner identities.
- Check the old long-long fixtures and existing numerical/I/O suites without
  treating accepted or linked output as executed evidence.
- Check typed EM transport and explicit full-interpreter refusal boundaries.
- Complete applicable current-source CI and review the combined changes before
  integration. Earlier package and matrix receipts retain their own identities.
