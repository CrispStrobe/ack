# Full EM floating-to-integer conversions

`CFI` and `CFU` accept IEEE binary32 and binary64 sources and whole-word
integer destinations through eight bytes on EM22, EM24 and EM44.
[#371](https://github.com/CrispStrobe/ack/pull/371), integrated at
`2efed95d`, delivers this [P0-5 increment](../PLAN.md#p0-5-finish-exact-signedunsigned-64-bit-values-w64-1).
The [qualification record](audit/2026-12-14/em-float-int-qualification.md)
binds each native, installed-SDK and public-worker result to its own source
and package; local component evidence has a separate scope. All 15 required
public steps from run `49227404325` have result `success`.

## Widths and stack effects

The operand is followed by the source size and destination size, with the
destination size on top. Both sizes are popped as unsigned EM words and
the function-result area is invalidated. Source widths must independently
be 4 or 8. Destinations must be the model word size, 4 or 8: EM22/EM24
accept 2/4/8 and EM44 accepts 4/8. Invalid widths raise `EILLINS` before
reading the operand, irrespective of TEST and the conversion mask. The
operand remains on the stack. Decimal aliases such as `3 -> 14` are refused.

Legal conversions read the floating representation with the interpreter's
existing stack bounds, alignment and floating-shadow checks. They consume
the source and produce exactly the destination width, except for a checked
`CFI` conversion trap. That trap consumes the source but produces no result.
A returning handler's `RTT` resumes at the next EM instruction; it does not
resume the C conversion helper or fabricate an integer result. This agrees
with the other checked integer conversions.

## Value policy

Finite inputs are truncated toward zero **before** checking the signed
destination range. Positive and negative zero and every magnitude below one
therefore produce integer zero. A two-byte signed destination admits both
`32767.5 -> 32767` and `-32768.5 -> -32768`. The old interpreter incorrectly
trapped on the positive fractional endpoint because its upper-bound check
preceded truncation.

The [original SDK probe](audit/2026-12-14/em64-float-integer-baseline.json)
retains 1,512 predecessor observations across all three models, both width
operand forms and all three optimization routes. It records that asymmetry,
the analogous four-byte binary64 endpoint, ordinary in-range compatibility,
returning-handler consumption, eight-byte destination refusals and malformed
width aliases. Its safe bundle preserves every source/compact/image and
the original SDK tool hashes, with core payloads removed.

| Instruction and mode | Finite input | Infinity or NaN |
| --- | --- | --- |
| CFI, TEST set and ECONV unmasked | Truncate toward zero; raise ECONV if the integer is outside the signed destination range | ECONV |
| CFI, ECONV masked or TEST clear | Truncate toward zero and retain the low destination bits | Zero |
| CFU, every TEST/mask setting | Truncate toward zero and retain the low destination bits | Zero |

`CFU` remains a nontrapping value conversion. The [instruction table](em/assem.nr)
marks CFI as overflow-checkable and leaves CFU unstarred, as it does CIU.
This increment does not add a new numeric exception to CFU. Its finite
policy is reduction modulo `2^N` after truncation, where N is the destination
bit width. For example, `-1.5` becomes all one bits, while `-0.5` becomes
zero. The same low-bit policy applies to masked or unchecked CFI. It is an
explicit full-interpreter policy, not a claim about out-of-range C casts or
the behavior of each native target backend.

Both quiet and signalling NaNs follow the same integer-result policy.
NaN payloads and the signs of infinities do not affect that result. Defining
nonfinite recovery as zero removes the old dependence on undefined host
floating-to-integer casts. Finite values beyond the host integer range are
also converted without such casts.

## Exact representation algorithm

The helper classifies sign, exponent and fraction directly from the IEEE
bits. It forms the truncated significand using unsigned shifts. Shifts of
64 bits or more are handled separately; their low 64 result bits are zero.
The original exponent retains range information even when the low bits have
wrapped to zero. Signed limits are compared to the truncated magnitude,
including the distinct positive and negative bounds at `2^63`.

No floating arithmetic or floating-to-integer host cast participates in
conversion. Unsigned subtraction forms negative result bits without
evaluating signed minimum's negation. Narrow results use representable
signed-long values for the existing stack writer on both long32 and long64
hosts. Conversion is independent of the host floating rounding mode.

The byte helpers retain native floating storage order, with the same IEEE
binary32/binary64 and matching integer/floating byte-order assumptions as
[CFF](EM-FLOAT-CONVERSIONS.md). Mixed-endian and non-IEEE hosts require
separate support and evidence. This change does not define a new portable
floating serialization format.

## Regression and qualification

```sh
python3 tests/wide-integers/em-float-int.py \
  --staging .obj/staging --output .obj/em-float-int
```

The regression derives expected integer bytes from exact Python rational
values decoded from the input IEEE representation. It covers plain assembly
and both compact optimizers; literal and runtime widths; model-specific
width refusals; signed endpoints and their representable neighbors;
fractional truncation; subnormals, huge finite values, infinities and NaNs;
mask/TEST behavior; returning handlers; stack guards and function-result
invalidation. Wrong-result and wrong-handler controls must fail.

`--baseline-interpreter` adds predecessor observations using defined old
casts: ordinary in-range results, fractional signed-boundary errors,
unsupported eight-byte destinations and malformed-width aliases. Undefined
old out-of-range casts are not regression oracles. The implementation uses
the same compact instructions and requires no new optimizer fold.

The full push workflow runs the regression and retains its fixtures. The
native exact64 workflow repeats it with actual 32- and 64-bit host `long`.
The Wasm workflow replays the generated images through the public Node,
Chromium, Firefox and WebKit workers. EM22/44 execute publicly; EM24 must
be explicitly refused by that API and is checked natively. These workflow
definitions describe the gates; their run receipts determine qualification.

### Qualified source and retained evidence

Reviewed head `5438a910a1ca77b0804aff93deb82351a95cc7e6`, PR test checkout
`11b85a9e9ca101764b24e9c26758e5431453287d` and merge `2efed95d50ac7bdf12ee15db42d5a4dc0bab9bd4`
share complete tree `0b593fd567e4838c912b55fb74fe3bb1d698533d`. The
[integration receipt](audit/2026-12-14/em-float-int-integration.json) retains
the Git/API binding and the individual gates.

| Scope | Qualified result | Evidence |
| --- | --- | --- |
| Exact-head full push | All 126 Linux steps passed in run 49227376835 | [Installed SDK and source gate](audit/2026-12-14/em-float-int-installed-sdk.json) |
| Actual native long32 and long64 | 1,320 checks each, including 129 predecessor observations; 1,191 candidate images/contracts agree | [Original native artifacts](audit/2026-12-14/em-float-int-native.json) |
| Downloaded installed Linux SDK | Fresh 1,191-case replay; all 928 installed entries verified | [Installed replay](audit/2026-12-14/em-float-int-installed-sdk.json) |
| Fresh installed C frontend controls | 126 compiles/executions: 96 ordinary, six wrong-byte controls and 24 unmasked | [Frontend receipt](audit/2026-12-14/em-float-int-installed-sdk-retained.json) |
| Pinned public Node and three browsers | All 15 required steps in run 49227404325: success | [Required-step receipt](audit/2026-12-14/em-float-int-public-gates.json) |

The native artifact verifier independently checks 18,693 oracle rows across
133 profiles, 52 literal anchors and every source/compact/image hash. It
decodes IEEE values through `struct`/`as_integer_ratio` and unbounded integers,
independently of the generator's Fraction construction. The original native
baseline is `55b684ba37ca87bd9177c588c2a19c7ab48295f1`; its 129 observations
per host are distinct from the 1,512 original SDK probe observations above
and from local component predecessor checks against the later CFF SDK.

The [completed original public-artifact audit](audit/2026-12-14/em-float-int-public-followup.md)
verifies 777 EM22/44 executions, 414 explicit EM24 refusals and five controls
per engine, with all 1,392 original returned cores checked. The broader
Wasm workflow also succeeded. Its final metadata and safe result ledger
retain the original source and package identities; the earlier required-step
receipt remains unchanged. This verification audits recorded executions.
The public ledger contains numeric contracts and hashes of the selected
fixtures, reports and cores; raw core bodies and diagnostic bytes are omitted.

C language long-long admission, formatted I/O, exact serialization, wide
pointers, native target ABI changes and SDK version-tag publication remain
separate tasks.
