# IEEE constants, signed zero, and C comparisons

This phase implements the IEEE special-value part of
[A4](../PLAN.md):
explicit constant values, signed-zero propagation, target rounding, and EM
transport/emission. It also repairs C runtime unordered comparisons on the
linux386 and linux68k routes. The prior decimal and host-filesystem repair
evidence remains in [its original report](REPAIRS-2026-11-29.md).

The implementation scope is IEEE binary32 and binary64. Runtime qualification
is a separate statement tied to the exact revision and results in
[Qualification](#qualification). This document does not establish a new ABI,
complete C99/IEC 60559 conformance, or floating-point support on every ACK
platform.

## Observable C behavior

`<math.h>` now supplies float-typed compiler constants for `NAN` and `INFINITY`.
They can initialize static objects, participate in constant expressions, and
be converted between supported floating types. For example:

```c
#include <math.h>

static float infinity = INFINITY;
static double quiet_nan = NAN;
static double negative_zero = -0.0 / 1.0;
static double still_infinity = (double)1.0e39f;
static int unordered_is_unequal = NAN != NAN;
```

The overflowing float in `still_infinity` is rounded in its source type before
conversion, so its value remains infinity after widening. Target-range
overflow produces a warning. Constant expressions such as `0.0 / 0.0` and
`INFINITY * 0.0` produce quiet NaNs, with a diagnostic for the invalid
operation; they do not become finite sentinels. Ordinary finite arithmetic
retains the existing round-to-nearest, ties-to-even target rounding contract.

Both zero signs compare equal. For NaN operands, equality and every ordered
comparison are false, while inequality is true. A NaN is true in a condition;
positive and negative zero are false. The C folder and the two selected C
runtime routes implement these outcomes.

A nonfinite constant has no integral result. Evaluated casts such as
`(int)NAN`, `(unsigned int)INFINITY`, and `(long long)-INFINITY` are rejected
instead of silently folding an internal error return to zero. Unevaluated
`sizeof((int)NAN)` and an unselected branch such as
`0 ? (int)INFINITY : 37` remain valid. This does not define the result of
converting a nonfinite value loaded at runtime to an integer.

The macros use reserved expression names `__ACK_INFINITY__` and `__ACK_NAN__`.
The ordinary source identifiers `inf` and `nan` are not numeric literals.
`HUGE_VAL` retains its existing runtime-object interface. Long double keeps the
precision and representation of the configured target; this change adds no
extended-precision format.

Sources: [C constant folding](../lang/cem/cemcom.ansi/fltcstoper.c),
[conversions](../lang/cem/cemcom.ansi/arith.c),
[expression construction](../lang/cem/cemcom.ansi/expr.c), and
[`math.h`](../lang/cem/libcc.ansi/headers/math.h).

## Explicit shared representation

`flt_arith` retains its historical structure layout and finite aggregate
initializers. A reserved exponent, `FLT_SPECIAL_EXP` (`-32768`), represents
special values outside the finite normalized exponent range. At that exponent,
a zero mantissa denotes infinity and a nonzero mantissa denotes quiet NaN.
The sign remains explicit. The canonical NaN constructor sets the high
mantissa word to `0x40000000` and the low word to zero.

Finite nonzero values still have normalized exponents strictly between
`-16384` and `16384`. Internal overflow returns signed infinity with
`FLT_OVFL`; internal underflow returns signed zero with `FLT_UNFL`.
Classification and construction functions are explicit and do not reset
`flt_status`. This avoids an added structure field that existing callers or
aggregate initializers might leave unset.

The arithmetic operations classify operands before finite computation.
Invalid operations, including zero divided by zero, infinity divided by
infinity, opposite infinities added together, and infinity multiplied by
zero, produce quiet NaN with `FLT_INVALID`. Finite nonzero division by zero
produces signed infinity with `FLT_DIV0`. Subsequent arithmetic sees the
special classification rather than an arbitrary large finite value.

`flt_cmp` returns `FLT_UNORDERED` (`2`) for a NaN, with no error status. Callers
must test that result before applying ordered comparisons. Both zero signs
compare equal. `flt_flt2arith` reports `FLT_INVALID` for nonfinite input and
leaves the operand unchanged; callers must not treat its error return as a
valid integral constant.

Signed zero survives parsing, formatting, normalization, target rounding,
unary negation, multiplication, division, and floating-type conversion.
Addition and subtraction select zero signs for round-to-nearest semantics:
exact cancellation of opposite finite values yields positive zero, while
adding two negative zeros yields negative zero. The internal `flt_modf`
operation also preserves the appropriate zero signs of its integer and
fractional parts.

There are no signaling NaNs or payload fields in this representation.
Positive quiet NaNs emit as `0x7fc00000` in binary32 and
`0x7ff8000000000000` in binary64; a negative sign sets the corresponding sign
bit. Hardware-produced runtime NaNs need not use the same payload or sign.

Sources: [shared API contract](../modules/src/flt_arith/flt_arith.h),
[classification and range handling](../modules/src/flt_arith/flt_chk.c), and
[native arithmetic oracle](../modules/src/flt_arith/ieeetest.c).

## Target rounding and byte emission

The decimal parser continues to retain an exact integer ratio and extract a
64-bit mantissa with round-to-odd. A following target rounding pass to at most
62 significant bits can therefore distinguish both sides of a halfway point.
This remains distinct from a correctly nearest-rounded 64-bit target format.

The C frontend rounds at the precision and subnormal range of the expression's
type. It then converts a value beyond the target's largest finite exponent to
infinity. It repeats this check before changing a constant's type, preserving
source overflow when widening. Unsupported special formats are checked after
rounding, including the case where a finite internal value rounds into an
internal infinity.

The IEEE branch of [`h/con_float`](../h/con_float) now applies the same
nearest-even target rounding before packing exponent and mantissa bytes.
It no longer adds half an ULP and thereby rounds every exact tie upward.
Subnormal rounding occurs before packing and can correctly carry into the
minimum normal number. Overflow, signed underflow, explicit special tokens,
and all configured byte/word/long orders are handled explicitly. This matters
for EM producers that do not use the C folder as well as for C input.

The shared decimal/interchange reader accepts exact lowercase `inf` and `nan`
tokens, optionally signed and surrounded by whitespace. Other spellings,
payload syntax, malformed decimal exponents, and trailing junk are rejected.
Malformed input, allocation failure, and special values unsupported by an
emission format produce a bounded diagnostic before bytes are emitted.
The existing allocation controls remain in the exact decimal test.

The native emission oracle supplies independent expected bit patterns and
tests all eight configured orders on the host. Those tests verify byte
packing, not execution on eight different machines.

## Readable and compact EM

Compact EM already tags floating arguments, so its record structure is
unchanged. The value string carries `inf`, `-inf`, `nan`, `-nan`, `0.0`, or
`-0.0` as appropriate.

Readable EM needs a distinction between special-number spellings and data
labels. Its writer therefore emits an explicit sign for positive specials:
`+infF4`, `+infF8`, `+nanF4`, or `+nanF8`. Negative spellings already have their
sign. The reader recognizes these signed special forms followed by the
floating width suffix. Bare `inf`, `nan`, `infF8`, and `nanF4` retain their
meaning as data labels. Malformed signed special tokens are rejected.

The transport regression exercises the actual installed `em_encode` and
`em_decode` programs, starting with independently constructed compact records.
It checks all 12 value/width combinations, labels that resemble special
constants, explicitly signed input, and seven malformed controls. It also
checks compact signed integer boundaries: decoding real constant fixtures
exposed inherited signed-left-shift undefined behavior in that reader, which
is repaired with bounded arithmetic.

Sources: [readable writer](../modules/src/em_code/em.c),
[readable reader](../modules/src/read_em/reade.c),
[compact integer reader](../modules/src/read_em/readk.c), and
[transport test](../scripts/test-em-float-transport.py).

### Machine-code generator and assembler directives

The first complete build exposed another textual boundary: the MIPS machine-code
generator emitted `.dataf8 inf`, which the assembler interpreted as an identifier.
It now quotes floating operands, and the assembler accepts strings only within
the floating-data directive. Names such as `inf` and `nan` remain valid labels.

The new exact object-byte controls also exposed an inherited width defect. The
grammar obtained the width from an incorrect relative parser-stack position;
the baseline assemblers emitted 16 bytes for a four-byte value followed by an
eight-byte value. The directive now stores its width explicitly for every list
operand. Quoted and ordinary finite spellings both produce the expected 12 bytes.
Quoted strings with embedded NULs are rejected, and the conversion-buffer limit
accounts for the extra unary-minus byte.

[`test-assembler-floats.py`](../scripts/test-assembler-floats.py) checks actual
i386, m68k, and MIPS object bytes, finite and special values, labels, malformed
operands, buffer boundaries, and actual MIPS MCG output. These are assembly and
transport checks; they do not establish MIPS target execution.

## C runtime unordered comparisons

The inherited EM `cmf` interface has three comparison outcomes. Its existing
i386 and m68020 helpers do not provide a usable unordered result for all C
predicates: the i386 path can treat NaN as equal, and the m68020 path can treat
it as greater. Correct constant folding alone does not repair comparisons of
volatile or runtime-loaded operands.

The linux386 and linux68k C descriptions now select the `-Vn1` capability.
For supported four-byte words and four-/eight-byte IEEE operands, C lowering
calls `__ack_cmf4u` or `__ack_cmf8u`. The target routines export their C-callable
aliases and return `-1` for less, `0` for equal, `1` for greater, and `2` for
unordered. Each helper consumes the same operand layout as its existing
floating comparison routine; the caller removes the operands and loads the
word result.

The C emitter applies these tests to the helper result:

| C predicate | Test of helper result |
| --- | --- |
| `<` | Signed result less than zero |
| `<=` | Signed result at most zero |
| `>` | Result equal to one |
| `>=` | Unsigned result at most one |
| `==` | Result equal to zero |
| `!=` | Result different from zero |

Unsigned testing for `>=` excludes both `-1` and `2` while accepting `0` and
`1`. Mapping occurs before the existing branch/value logic, so conditions,
stored Boolean results, and logical negation share the same semantics. The
two operands are each evaluated once in the existing order.

This is an opt-in C path. The old `cmf` instruction and old runtime entry
points are preserved for other languages and targets. `-Vn0` retains that
legacy path. Other platform descriptions must not opt in until their helper
ABI and runtime have been implemented and qualified. The new helpers do not
introduce floating-environment control or directed rounding.

Sources: [C lowering](../lang/cem/cemcom.ansi/eval.c),
[capability option](../lang/cem/cemcom.ansi/options.c),
[i386 helpers](../mach/i386/libem/fp8087.s),
[m68020 helpers](../mach/m68020/libem/fp68881.s), and
[platform descriptions](../plat).

## Other formats and language consumers

The C frontend rejects explicit special constants under a non-IEEE `-Vm`
configuration or an unsupported floating width. An operation that requires a
special result under `-Vm` remains a runtime operation, so a static use is
nonconstant. These controls do not qualify execution on a non-IEEE machine.

The PDP-format emission adapter rejects infinity and NaN. Its format cannot
encode negative zero: setting the sign bit on a zero exponent would create a
reserved operand, so it emits positive zero instead. Its historical finite
format and rounding rules remain separate from the IEEE nearest-even path.
Finite values below the adapter's supported normal range become positive zero;
this permits the Pascal runtime's deliberate `DBL_MIN / 4.0` probe for
subnormal support. The same unique zero encoding is used for internal underflow.

The unspecified host-format fallback still uses host `strtod` for finite
input. It rejects malformed strings, nonfinite values, and finite values beyond
the host float range when emitting that width. It is not an exact portable
IEEE conversion route and does not inherit a format guarantee from these
changes.

Modula-2 uses the same `flt_arith` library. Its callers now explicitly handle
unordered comparisons and invalid operations. Nonfinite REAL-to-integer
conversion is a hard diagnostic with an error-typed recovery node in both
compiler passes; a recovery zero cannot become successful output. The
[`test-m2-specials.py`](../scripts/test-m2-specials.py) controls exercise these
guards. Modula-2 still lacks the C frontend's target rounding pass and does not
select the new C runtime comparison helpers. This is a safety adaptation, not
general Modula-2 IEEE qualification.

The current build graph's optimizers and EM assembler preserve floating strings.
The historical, unregistered EM interpreter has its own numeric parser, which
does not accept these special spellings. Building an `em22` load file therefore
does not qualify executing new special constants in that interpreter. Historical
custom floating emitters outside the active platform build graph remain outside
this phase's qualification.

## Regressions and failure-before evidence

The verified baseline is
[`1ec999d960edf6dcc4bb1a270c6585575eef1f04`](https://github.com/CrispStrobe/ack/commit/1ec999d960edf6dcc4bb1a270c6585575eef1f04).
Its downloaded Linux package matched its checksum, external manifest, and
embedded source identity; all 497 extracted regular files matched the archive.
That compiler rejects static `NAN`, `INFINITY`, `0.0 / 0.0`, and `1.0 / 0.0`
initializers for both linux386 and linux68k.

Inspecting its emitted static bytes also shows positive zero where negative
zero is required for `-0.0 / 1.0`, `-1.0e-320 * 1.0e-10`, and
`(double)(float)-1.0e-100`. Those are emission observations. This local sandbox
could not execute its i386 binary, and its baseline `-O6` tools lacked
`libconfig.so.11`; neither limitation is counted as a passing runtime check.

A local build of the edited C frontend and its shared sources, using 143 C
translation units under UBSan, passed 22 focused frontend and emission checks.
Both target configurations accepted and decoded the expanded C fixture,
rejected the specified invalid casts/formats, emitted correct negative-zero
bytes for eight controls, and produced the selected runtime-comparison calls
with the correct predicate mapping. This build reused baseline backends for
assembly inspection and does not replace the complete CI build/runtime gate.
The dedicated `ieee-specials.c` fixture also compiled to compact EM and target
assembly for both targets through that UBSan frontend, without its native-host
test override. Those four successful compilations establish parser and
lowering compatibility; execution of the resulting programs remains part of
the remote matrix.

The maintained regression layers are:

| Layer | Regression and purpose |
| --- | --- |
| Shared arithmetic | [`ieeetest.c`](../modules/src/flt_arith/ieeetest.c), invoked by [`test-native-numerics.py`](../scripts/test-native-numerics.py): finite randomized arithmetic, explicit exceptional values, signed zero, conversion status, and aliasing |
| Decimal input | [`test-decimal-conversion.py`](../scripts/test-decimal-conversion.py): exact rational reference, halfway neighbors, range boundaries, special interchange tokens, malformed input, and allocation controls |
| Byte emission | [`test-ieee-emission.py`](../scripts/test-ieee-emission.py): independent binary32/binary64 bytes in eight configured orders, malformed/unsupported controls |
| EM transport | [`test-em-float-transport.py`](../scripts/test-em-float-transport.py): real compact/readable tools, special tokens, labels, integer boundaries, malformed forms |
| Assembler transport | [`test-assembler-floats.py`](../scripts/test-assembler-floats.py): actual i386/m68k/MIPS object bytes, directive widths, quoted values, MCG output, malformed operands |
| C frontend | [`tests/frontend`](../tests/frontend): static special initialization, folded predicates/truth, invalid integer casts, and unsupported-format diagnostics |
| Target execution | [`ieee-specials.c`](../tests/cuf64/ieee-specials.c): static bits, casts, arithmetic, volatile float/double comparison matrices, branch/value predicates, and counted operand evaluation |
| Other shared caller | [`test-m2-specials.py`](../scripts/test-m2-specials.py): Modula-2 invalid-operation/conversion safety guards |

The C target fixture must pass on linux386 and linux68k at default optimization
and `-O6`. Native host checks and transport checks do not substitute for these
executions. Linux native qualification uses real 64-bit and 32-bit host
processes; macOS and Windows configurations must record their actual `long`
width and sanitizer availability.

### Correcting the 32-bit host reference

The first actual Linux `-m32` arithmetic gate at `52116c3` reported 57 one-ULP
differences in 1,606,612 comparisons. Exact rational analysis of the printed
cases showed that ACK's answers were the nearest binary64 values; the host
reference had rounded through x87's 64-bit significand before the 53-bit
binary64 store. A volatile destination forces the store but cannot undo that
first rounding. The [failed job](https://github.com/CrispStrobe/ack/actions/runs/46359345769/job/141650734393)
is retained as a qualification failure, not counted as a pass.
The [intermediate validation record](audit/2026-11-30/intermediate-validation-52116c3.json)
keeps all ten printed cases and distinguishes that failed gate from the host
and target jobs that passed at the same candidate.
The [exact proof and local before/after record](audit/2026-11-30/x87-reference-proof.json)
can be regenerated with [integer and rational arithmetic](audit/2026-11-30/prove-x87-reference.py).

The Linux 32-bit native arithmetic invocation now explicitly selects
`-m32 -msse2 -mfpmath=sse`. It still runs a real 32-bit process and checks its
`long` width. The oracle checks `FLT_EVAL_METHOD == 0` and fails with guidance
if the host uses excess precision; two deterministic exact-result controls
preserve the diagnosed multiplication and division cases. No tolerance was
added and no arithmetic comparison was skipped. These flags affect only the
native test, not the compiler's target code generation. GCC documents the
[x87/SSE choice](https://gcc.gnu.org/onlinedocs/gcc/x86-Options.html)
and its [excess-precision semantics](https://gcc.gnu.org/onlinedocs/gcc/Optimize-Options.html).

See the [numeric regression notes](../tests/cuf64/README.md) for runnable
commands. This phase does not replace runtime libc decimal parsing, remove
frontend token limits, complete integer/scanner work, refresh DOS/CP/M guest
execution, or finish package distribution/release qualification.

## Qualification

All six required workflows passed at candidate
[`ed1c6d4c3bacdb2eb03aa1ae14c8889cb8d30bf1`](https://github.com/CrispStrobe/ack/commit/ed1c6d4c3bacdb2eb03aa1ae14c8889cb8d30bf1),
whose Git tree is `bef5cd9bb07fdd66b9cee1d765f549aa951ff7ea`.
The [validation record](audit/2026-11-30/validation.json) preserves the exact
job identities, observed check counts, host images, checkout revisions, and
sanitizer scope. The selected successful runs are:

| Workflow | Result and exact run |
| --- | --- |
| Linux compiler build and package relocation | [Passed](https://github.com/CrispStrobe/ack/actions/runs/46360926850) |
| macOS and Windows compiler qualification | [Both passed](https://github.com/CrispStrobe/ack/actions/runs/46360942379) |
| i386/m68k runtime, direct push | [Passed](https://github.com/CrispStrobe/ack/actions/runs/46360926837) |
| i386/m68k runtime, PR | [Passed](https://github.com/CrispStrobe/ack/actions/runs/46360931786) |
| DOS/CP/M compilation, direct push | [Both candidate and retained-pin jobs passed](https://github.com/CrispStrobe/ack/actions/runs/46360926853) |
| DOS/CP/M compilation, PR | [Both candidate and retained-pin jobs passed](https://github.com/CrispStrobe/ack/actions/runs/46360931761) |

The PR workflows checked out GitHub's synthetic merge
`d2a2c6834ef5af789569038ea159a812b8983f47`. Its full tree exactly matches the
candidate tree. The candidate also preserves the concurrent README commits
`6a271ffca5c1ab6a9896d71ac5b81211b3ee7d38` and
`548c9645ede2731e98f6ea5642288b446d9e0454` through a normal merge; those
contributions only changed documentation.

Closing changes record documentation and evidence. All **7,227 Git entries**
outside `README.md`, `PLAN.md`, and `doc/` retain the qualified content identity
recorded in [qualified-content.json](audit/2026-11-30/qualified-content.json).
This includes the compiler, libraries, fixtures, test runners, and workflows.
The [PR](https://github.com/CrispStrobe/ack/pull/18) retains the incremental
checkpoints and the preserved concurrent history.

### Native host checks

The explicit arithmetic, decimal, and emission suites passed in four native
configurations. Each verifies the actual `long` width; the arithmetic oracle
also reports `FLT_EVAL_METHOD=0`.

| Host configuration | Actual `long` | Sanitizer |
| --- | --- | --- |
| Linux `-m64` | 64 bits | UBSan |
| Linux `-m32 -msse2 -mfpmath=sse` arithmetic reference | 32 bits | UBSan |
| macOS ARM64 | 64 bits | UBSan |
| Windows UCRT64 / LLP64 | 32 bits | None |

Linux's 32-bit decimal and emission suites use plain `-m32`; they do not need
a host floating-arithmetic oracle. The successful explicit native runs have
these counts:

| Check | Result |
| --- | --- |
| Shared arithmetic | 1,606,614 checks per configuration |
| Exact decimal conversion | 4,771 cases plus four library and two shared-EM allocation controls per configuration |
| IEEE byte emission | 429 controls per configuration, including all eight configured byte orders |
| Actual EM transport | 12 value/width cases, binary/label/signed/integer round trips, and seven malformed controls on each host |
| Actual assembler and MCG transport | 94 controls on each host, inspecting i386/m68k/MIPS object bytes |
| Modula-2 recovery | Six real-driver controls per target, for linux386 and linux68k, on each host |
| Temporary files and compiler callers | 25 Linux, 23 macOS, and 21 Windows checks, plus real default/`-O6` links and failure controls |

The normal builds also run arithmetic checks. Those build-internal executions
are recorded separately and do not acquire UBSan coverage merely because the
later explicit native suite uses a sanitizer. Host subprocess, integer parsing,
header, and error-interface gates also passed at this candidate.

### Target executions

Each successful runtime workflow executes seven numeric/library fixtures on
linux386 and linux68k at default optimization and `-O6`: **28 executable matrix
entries**. The new IEEE fixture passes **2,250 checks in each of its four
executions**, or 9,000 checks per workflow:

| IEEE fixture category | Checks per execution |
| --- | ---: |
| Static binary64/binary32 bits | 81 |
| Folded predicates | 29 |
| Volatile float/double comparison matrices in value and branch contexts | 1,536 |
| Truth of volatile special values | 64 |
| Logical operators, short-circuiting, and operand evaluation counts | 512 |
| Volatile arithmetic and conversion bit checks | 28 |

The retained decimal fixture still performs 46 bit-pattern/expression checks
per execution. The runtime gate also passes 36 exact-output/status `err`/`warn`
checks, four integer-header object-compilation routes, and 46 C/Pascal/BASIC
frontend controls: 16 positive executions and 30 required rejections. Both
runtime jobs verify that qualification leaves the source checkout clean.

Both runtime hosts recorded Ubuntu 26.04.1 and the installed `qemu-user`
package `1:10.2.1+ds-1ubuntu3.3`. The
[downloaded runtime-artifact record](audit/2026-11-30/runtime-artifact.json)
binds the direct-push artifact to its provider ZIP hash, all 28 binary and
fixture hashes, and the exact archived outputs. Local artifact inspection did
not re-execute those binaries; their execution and exit results come from the
linked successful CI jobs.

### Packages and relocation

The [package verification record](audit/2026-11-30/packages.json) records
independently downloaded and checked provider ZIPs, payload checksums,
manifests, and source identities for the
[Linux archive](https://github.com/CrispStrobe/ack/actions/runs/46360926850/artifacts/15351195382)
and [Windows installer](https://github.com/CrispStrobe/ack/actions/runs/46360942379/artifacts/15350891417).
The Linux archive contains 497 regular files and a matching embedded
`SOURCE.json`. The Windows manifest identifies the exact-tree-equivalent PR
checkout above. The installer was not executed.

The Linux package passed the existing relocation gate again at this candidate:
32 links across C, Pascal, Modula-2, and BASIC on linux386, linux68k, msdos86,
and cpm, at two optimization settings. Its 16 Linux programs produced exact
expected output under QEMU 10.2.1. The checker used a private `ACKDIR` and
temporary directory outside the checkout, hid the original staging installation
for the entire matrix, checked final source/package/fixture/runner/binary
identities, and restored staging. The
[full relocation record](audit/2026-11-30/relocation.json) retains each bounded
compile and execution command, exit status, output, and binary hash.

These package results apply to the recorded CI host and its runtime dependencies,
including libconfig. They do not complete macOS relocation, Windows installer
execution, reproducible fresh compiler builds, or release qualification.

### Completion boundary

This completes A4's scoped IEEE static-constant and signed-zero substep. A4
remains open for integer/scanner edges and replacement of the inherited
512-character numeric-token limit. Runtime libc decimal parsing, broader
language corpora, other runtime comparison ABIs, historical EM interpreter
execution, browser hosting, and hardware lanes remain separate work.

DOS/CP/M CI performed 40 compilations across the candidate and retained consumer
pin, with 14 receipt controls per job, in each workflow. It did not execute
new guest programs. The hosted consumer compiler pin remains unchanged.
No version tag or public release was created. Representative failed gates and
their repairs are retained in the
[qualification failure ledger](audit/2026-11-30/qualification-failures.json).
