# Full EM floating-width conversions

`CFF` converts between four-byte IEEE binary32 and eight-byte IEEE binary64
values on the classic EM22, EM24 and EM44 models. This document describes the
implementation and regression contract delivered by
[#368](https://github.com/CrispStrobe/ack/pull/368). The
[qualification](audit/2026-12-14/em-cff-qualification.md) binds the reviewed
source to the full build, both native host widths, installed SDK and public
Node/browser evidence. The [roadmap](EM64-FLOAT-CONVERSIONS-PLAN.md)
keeps floating-to-integer policy separate.

## Width and stack contract

The stack contains the floating value, its source size and its destination
size, with destination size on top. CFF pops both sizes as unsigned EM words
and invalidates the function-result area. Each size must independently be
either 4 or 8. Invalid sizes raise `EILLINS` before the value is read; the
value remains on the stack. TEST being clear or ECONV being masked does not
make an invalid width legal.

This removes decimal-dispatch aliases such as `3 -> 14`, which previously
selected the same case as `4 -> 4`. Negative words, other widths and equal
unsupported widths are also refused. No integer-source or integer-destination
admission changes are included.

Equal valid widths preserve all value bytes and retain the existing no-read
behavior. They do not quiet a signalling NaN. Actual format changes use
integer operations on the IEEE representation, with the existing floating
stack bounds, alignment, protection and shadow-type checks. Float storage
keeps the interpreter's existing native object byte order; this is not an
image-format or serialization change.
The representation helpers assume IEEE binary32/binary64 with matching
floating and integer byte order. This increment's host checks cover native
x86 and x86-64 and wasm32 workers. Mixed-endian and non-IEEE hosts are not
qualified by this work; other host architectures need their own execution
evidence.

## Numeric policy

| Source | Actual width change |
| --- | --- |
| Positive or negative zero | Preserve the sign |
| Finite binary32, including subnormal values | Widen exactly to binary64 |
| Finite binary64 | Round to binary32 once, to nearest with ties to even |
| Binary64 below the binary32 normal range | Gradual underflow; round in units of `2^-149`, including signed zero |
| Binary64 at the overflow boundary | Round normally; a carry beyond the largest finite binary32 gives signed infinity |
| Positive or negative infinity | Preserve the sign and infinity |
| Quiet or signalling NaN | Preserve sign and the most significant payload bits; set the destination quiet bit |

No CFF value conversion raises an EM arithmetic or conversion trap. The
implementation never evaluates an out-of-range host `double -> float` cast.
NaN classification, quieting and payload mapping do not execute host floating
arithmetic. The NaN payload grows leftward by 29 fraction bits when widening
and discards the low 29 fraction bits when narrowing. Setting the quiet bit
keeps a NaN a NaN even when every retained payload bit would otherwise be zero.

For narrowing, exactly `2^-150` rounds to zero; its next larger binary64
neighbor rounds to the least positive binary32 subnormal. A midpoint above
the largest binary32 finite value rounds to infinity. Both signs follow the
same magnitude rule. Conversion results do not depend on the host's current
floating rounding mode.

## Optimizer behavior

Both compact optimizers remove `loc n; loc n; cff` only for `n=4` or `n=8`.
Invalid equal widths retain an executable conversion and its first diagnostic.
The widening-round-trip fold is removed: a legal `4 -> 8 -> 4` conversion
quiets a signalling NaN, so discarding both conversions changes the result.
Invalid round trips such as `4 -> 16 -> 4` must retain the first `EILLINS`.

The original [72-case probe](audit/2026-12-14/em64-cff-preflight.json) preserves
the old observed aliases, erased diagnostics and signalling-NaN discrepancy.
It is historical evidence, not a result for the corrected implementation.

## Regression and qualification

Run the bounded byte-level regression against staged tools:

```sh
python3 tests/wide-integers/em-float-convert.py \
  --staging .obj/staging --output .obj/em-float-convert
```

An independent Python integer/rational oracle supplies exact IEEE bytes.
The generated images cover all four width pairs, all three models, literal
and runtime sizes, plain assembly and both compact optimizers. Rounding,
signed zero, subnormals, infinities and NaNs have byte expectations. Width
refusals retain explicit stack, mask and function-result contracts; valid
conversions include store/reload, calls, handlers and trap-order controls.
Decoded optimizer counts detect the removed diagnostic and NaN bugs.
Deliberately wrong expectations must fail.

`--baseline-staging` supplies predecessor tools for unchanged legal results,
the malformed width alias, erased invalid conversions and the NaN round-trip
discrepancy. Local component sanitizer results are narrower than a full build
or an installed SDK replay.

The full push C/C++ workflow runs and retains this regression. The native
exact64 workflow repeats it with actual 32- and 64-bit host `long`. The Wasm
workflow replays the same images through public Node, Chromium, Firefox and
WebKit workers. EM22/44 execute publicly; EM24 must be explicitly refused by
that API and is qualified natively.

`CFI` and `CFU` have a [separate implementation contract](EM-FLOAT-INTEGER-CONVERSIONS.md)
and [qualification task](EM64-FLOAT-CONVERSIONS-PLAN.md#cfi-and-cfu-range-and-exception-policy).
Default C `long long`, formatting, exact serialization, wide addresses and
native target ABIs retain their own acceptance gates.
