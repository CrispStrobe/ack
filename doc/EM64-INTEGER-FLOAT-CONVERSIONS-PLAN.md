# Next full-EM increment: integer to floating conversion

**Status: planned after CIU integration; no implementation or qualification claimed.**
One PR extends `CIF` and `CUF` to eight-byte integer sources on EM22/24/44,
repairs their width checks and relevant optimizer rule, and qualifies the
result. It does not enable C `long long` in the default descriptors or add
floating-to-integer, EM44W, compact-runner or native-ABI support.

## Existing behavior and precise scope

The reference is source `4954b6e9e75c926e0171bda1f62464191952b622`:
[`DoCIF`/`DoCUF`](https://github.com/CrispStrobe/ack/blob/4954b6e9e75c926e0171bda1f62464191952b622/util/int/do_conv.c),
[`fpush`/`st_stf`](https://github.com/CrispStrobe/ack/blob/4954b6e9e75c926e0171bda1f62464191952b622/util/int/stack.c),
and the [compact optimizer patterns](https://github.com/CrispStrobe/ack/blob/4954b6e9e75c926e0171bda1f62464191952b622/util/opt/patterns).
Both operations currently dispatch only `24`, `28`, `44`, `48`, with an
explicit refusal of source width 2 when the model word is 4.

| Model | Current integer sources | Sources after this increment | Floating destinations |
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
planned extension. The inputs, images and tool/source hashes are retained in
the [follow-up archive](audit/2026-12-13/em64-integer-float-followup.tar.xz),
with exact identities in the [observation receipt](audit/2026-12-13/em64-integer-float-followup.json).

## Required changes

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
   currently lacks a floating-destination check. For `n=16`, plain execution
   raises `EILLINS`, while both optimizers produce `EODDZ`. Restrict this fold
   to destinations 4 or 8. Preserve valid zero folding and the first observable
   trap; do not broaden other conversion rewrites in this PR.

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
Choose a conversion path that produces the correctly rounded target precision
once, including on long32 hosts and Wasm; a binary32 result may subsequently
be widened exactly for the existing storage interface.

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
unguarded equal-width/round-trip optimizer folds. Record those gaps separately;
this PR does not repair or qualify them. Formatting, exact serialization and
frontend type admission likewise remain separate.
