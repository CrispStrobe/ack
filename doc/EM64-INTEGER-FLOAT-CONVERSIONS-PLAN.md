# Integer-to-floating conversions in full EM

[#365](https://github.com/CrispStrobe/ack/pull/365) extends `CIF` and `CUF` to eight-byte integer sources on EM22/24/44,
repairs their width checks and relevant optimizer rule, and qualifies the
result. It does not enable C `long long` in the default descriptors or add
floating-to-integer, EM44W, compact-runner or native-ABI support.

## Predecessor behavior and scope

The reference is source `4954b6e9e75c926e0171bda1f62464191952b622`:
[`DoCIF`/`DoCUF`](https://github.com/CrispStrobe/ack/blob/4954b6e9e75c926e0171bda1f62464191952b622/util/int/do_conv.c),
[`fpush`/`st_stf`](https://github.com/CrispStrobe/ack/blob/4954b6e9e75c926e0171bda1f62464191952b622/util/int/stack.c),
and the [compact optimizer patterns](https://github.com/CrispStrobe/ack/blob/4954b6e9e75c926e0171bda1f62464191952b622/util/opt/patterns).
At that revision both operations dispatched only `24`, `28`, `44`, `48`, with an
explicit refusal of source width 2 when the model word is 4.

| Model | Predecessor integer sources | Sources in #365 | Floating destinations |
| --- | --- | --- | --- |
| EM22 / EM24 | 2, 4 bytes | 2, 4, 8 bytes | Existing 4, 8 bytes |
| EM44 | 4 bytes | 4, 8 bytes | Existing 4, 8 bytes |

These are **whole-word integer widths**. Raw one-byte sources refuse on all
three models; raw two-byte sources also refuse on EM44. Preserve that policy,
including frontend promotion before conversion; do not copy `CII`'s subword
admission. `CIF` reads signed two's-complement values; `CUF` reads unsigned
values from the same bits. For example, an all-ones source represents −1 for
`CIF` and the source-width unsigned maximum for `CUF`.

A separate local observation set executes 75 existing-behavior controls:
48 model/operation/width cells (20 valid, 28 refused), 18 malformed-width
aliases, and nine optimizer diagnostic controls. This binds the table to
actual floating-enabled full-interpreter behavior; it does not qualify the
extension in #365. The inputs, images and tool/source hashes are retained in
the [follow-up archive](audit/2026-12-13/em64-integer-float-followup.tar.xz),
with exact identities in the [observation receipt](audit/2026-12-13/em64-integer-float-followup.json).

## Implementation requirements

1. **Validate each width before reading the operand.** Read unsigned model-word
   sizes, accept exactly the table's source/destination sets, and reject every
   other size with `EILLINS`. Both existing decimal dispatches accept malformed
   `3 -> 14` as `4 -> 4`; remove that alias and signed width-key arithmetic.
   Preserve operand/size stack effects and FRA invalidation, including refusals.
2. **Convert at the destination precision once.** Add eight-byte signed and
   unsigned input paths without narrowing through host `long`. Handle signed
   minimum without negating an unrepresentable signed value. Specify
   round-to-nearest, ties-to-even for binary32/binary64, and verify agreement
   with existing narrow results. All supported integer values are finite and
   within both floating formats' range; loss of integer precision must retain
   the existing non-trapping behavior.
3. **Guard the existing zero fold.** `loc 0; loc w; loc n; cif -> zrf n`
   originally lacked a floating-destination check. For `n=16`, plain execution
   raised `EILLINS` while both optimizers produced `EODDZ`. The new rule
   accepts only destinations 4 or 8. It preserves valid zero folding and the
   first observable trap.

### Single-rounding design requirement

`fpush` takes a `double`; `st_stf` casts it to `float` for a four-byte result.
Simply casting an integer64 to `double` and passing it to `fpush(..., 4)` can
therefore round twice and choose the wrong adjacent binary32 value.

| Integer source | Direct nearest/even binary32, little-endian bytes | Integer → binary64 → binary32 |
| --- | --- | --- |
| Signed `4611686293305294849` | `01 00 80 5e` | `00 00 80 5e` |
| Unsigned `9223372586610589697` | `01 00 00 5f` | `00 00 00 5f` |

The archive's `rounding_oracle.py` computes exponent, significand, discarded
bits and tie-breaking using **integer arithmetic only**. Its small
[rounding proof](audit/2026-12-13/em64-integer-float-rounding-proof.json) independently matches the intermediate binary64 and
double-rounded binary32 against host packing, and demonstrates both wrong
results. No proposed `CIF`/`CUF` implementation is used in that proof.
The [implementation](../util/int/do_conv.c) reads raw source bits and, for
a negative signed value, subtracts the low bits from the sign-bit weight.
That gives the exact unsigned magnitude of the signed minimum. It shifts
a copy down to 24 or 53 significant bits while doubling the scale. The
discarded low bits decide rounding. An exact half increments only an odd
retained significand. Multiplying by the scale in binary64 is then exact,
even for a carry to 2^64. A binary32 result also survives the final store
without further rounding.

## Local qualification

The [preflight](audit/2026-12-14/em64-integer-float-local.json) binds the
clean source at `43dbe8b8` to generated table hashes, execution tool hashes,
936 fixtures and 186 predecessor checks. The interpreter was rebuilt with
fatal UBSan. Both compact optimizers used fresh patterns, with the generated
parser and scanner C retained from the previous CIU audit. The assembler,
encoder, decoder, preprocessor and baseline came from Linux SDK artifact
`16697237180`. The installed frontend from that SDK compiled
[12 positive and negative controls](audit/2026-12-14/verify-em64-integer-float-frontend.py)
for the candidate interpreter. The existing CII, CUU, CUI and CIU suites
passed 570, 168, 804 and 693 checks respectively.

| Check | Observed result |
| --- | --- |
| New fixtures | 312 per native model, with 3,365 expected byte records across 56 value sets |
| Predecessor replay of identical images | 60 unchanged narrow successes, 108 wide refusals and 18 legacy width aliases |
| Zero-fold differential with the same assembler and interpreter | All six old optimizer/model combinations gave EODDZ for destination 16. All six corrected combinations gave EILLINS. Both valid destinations still folded. |
| Function results and stack | 15 warning checks, 18 saved result register checks and 552 saved stack depth checks |

The [test guide](../tests/wide-integers/README.md#full-em-integer-to-floating-conversions)
gives the command and optional predecessor argument.

## Native qualification

[Both native jobs](https://github.com/CrispStrobe/ack/actions/runs/49177363051)
passed 24 steps each. The [original artifact audit](audit/2026-12-14/em64-integer-float-native.json)
verifies the 32-bit and 64-bit host widths, both ZIPs, both reports and
the 11,019-entry source inventory. Each host passed all 1,122 checks. All
936 linked images and runtime contracts matched the clean local replay.
The independent verifier decoded each expected IEEE pattern to a rational
number and checked distances to both neighbors, including ties to even.

The [retained native evidence](audit/2026-12-14/em64-integer-float-native.tar.xz)
contains the original reports, host metadata and one copy of all 2,808
shared source, compact and image files. To recheck the results offline,
extract it and run `python3 verify-retained.py` in the extracted directory.
The [original ZIP verifier](audit/2026-12-14/verify-em64-integer-float-native.py)
also checks the measured host widths and ELF classes. It needs the original
downloads and Git objects, as described in the archive README.

## Installed Linux SDK

The [full push](https://github.com/CrispStrobe/ack/actions/runs/49177342027)
passed all 126 Linux steps at `43dbe8b8`. The [SDK audit](audit/2026-12-14/em64-integer-float-sdk.json)
verifies the three original downloads, all 928 installation entries, the
104-tool runtime inventory and the relocation results for 32 links and
16 output-checked executions. A new run using only the extracted SDK passed
936 conversions and 12 C frontend checks. The source, compact and image
hashes and all runtime expectations matched both native profiles. The C
checks cover promoted bytes, signed and unsigned values and precision loss
at `-O0` and `-O1`. Six deliberately changed expected bytes gave the intended
nonzero exits.

The [retained reports](audit/2026-12-14/em64-integer-float-sdk-reports.tar.xz)
contain the hosted and installed conversion results, relocation logs,
package metadata and C source/image pairs. To repeat the original ZIP audit,
use the [artifact IDs](audit/2026-12-14/em64-integer-float-sdk-metadata.json)
and copy that metadata file into a separate directory alongside `sdk.zip`,
`package-check.zip` and `em64-ci.zip`. From a clean checkout of
`43dbe8b8d5b81f66382e52811fa1d7e5b69a3aab`, run the
[SDK verifier](audit/2026-12-14/verify-em64-integer-float-sdk.py) from the
documentation checkout. Pass the download directory and a fresh output
directory as positional arguments. The verifier uses the native and
frontend checkers next to it. The SDK is a per-commit CI build. A release
candidate needs its own package rehearsal.

## Integration and browser gates

The [integration record](audit/2026-12-14/em64-integer-float-integration.json)
verifies tree `8234011b8c78cc3270e6def467912de85f922091` for the reviewed
head, PR test checkout and merge `830b4c61`. The [pinned Wasm job](https://github.com/CrispStrobe/ack/actions/runs/49177363062/job/151281869419)
passed all [13 required exact64 steps](audit/2026-12-14/em64-integer-float-public-gates.json)
before merge. The [archive verification procedure](audit/2026-12-14/em64-integer-float-public-replay.md)
was run against the original artifact after the wider workflow passed.
The [completed audit](audit/2026-12-14/em64-integer-float-public-followup.md)
verifies the package and all 936 fixtures against both native profiles.
Each of Node and the three browsers passes 624 EM22/44 executions, 312
explicit EM24 refusals and five controls. All 1,704 fatal cores match their
input images, ignore masks and expected stack/function-result registers.
Safe retained ledgers preserve these results without core bodies.

## Acceptance and merge gate

- Use an independent integer/IEEE-byte oracle for signed minimum/maximum,
  unsigned maximum, zero, ±1, exact powers and neighbors, and both sides of
  ties near `2^24`, `2^53`, `2^62`, `2^63`, including the two counterexamples.
  Test signed and unsigned interpretations independently; retain wrong-byte
  controls. Avoid deriving expected results through a host `double`.
- Exercise every legal pair through plain assembly, `em_opt` and `em_opt2`,
  with literal and runtime widths. Preserve narrow predecessor results and
  prove predecessor refusal of unchanged eight-byte-source images. Cover
  subword refusals, aliases, negative/extreme widths, invalid destinations,
  TEST-clear and masked cases, stack sentinels, stores, calls/results and FRA.
- Retain the valid zero fold and explicit invalid-zero controls. Verify trap
  order with preceding arithmetic traps and subsequent explicit traps; legal
  precision loss must not introduce `ECONV` or consume an installed handler.
- Require the exact head's full push **C/C++ CI**, native long32/long64 gate
  with matching fixture identities, and pinned public Node, Chromium, Firefox
  and WebKit replay. Execute EM22/44 publicly and retain EM24 API refusal;
  qualify native EM24 separately. Audit reports and the actual installed Linux
  SDK before marking delivery complete. Preserve source, tool and image hashes.

**Separate work:** `CFI`/`CFU` need their own NaN, infinity, range, masking and
host-cast policy; current unchecked/out-of-range floating-to-integer casts must
not be inherited as the new policy. `CFF` retains decimal width aliases and
unguarded equal-width/round-trip optimizer folds. The [floating-source follow-up](EM64-FLOAT-CONVERSIONS-PLAN.md) records
the reproduced discrepancies and acceptance criteria. Formatting, exact serialization and
frontend type admission likewise remain separate.
