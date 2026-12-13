# Unsigned-to-signed conversions in full EM

**Implementation under qualification.** The full interpreter accepts `CUI`
with whole-word source and destination widths of 2, 4 and 8 bytes on EM22
and EM24, and 4 and 8 bytes on EM44. The public Wasm runner's existing
admission remains EM22/44; it refuses EM24 before execution. Native long32,
long64 and public-runner qualification are separate gates.

## Conversion behavior

`CUI` reads an unsigned source and converts it to the destination's signed
integer representation. With the image TEST bit set and `ECONV` unmasked,
the source must be at most `2^(8 * destination_size - 1) - 1`. An equal-width
conversion still checks this bound: an eight-byte unsigned value of `2^63`
cannot become a positive eight-byte signed integer.

Widening fills the high bytes with zero. When the check is masked by SIM, or
TEST is clear, the result preserves the low destination bytes. The interpreter
uses exact unsigned 64-bit arithmetic, including values above `2^53`, and
forms narrow signed host values without an out-of-range unsigned-to-long cast.

Both width operands are unsigned model words and are validated independently
before the source is popped. This rejects negative encodings and malformed
pairs such as `3 -> 14`, which previously aliased `4 -> 4` in the decimal
dispatch key. Byte and other subword conversions remain invalid; the C
frontend promotes unsigned subword values before emitting CUI.

A checked conversion consumes the two width words and its source before
dispatching `ECONV`. A handler returning with `RTT` resumes without a result,
leaving the preceding stack contents in place. Successful and faulting CUI
instructions invalidate the function-result area. Invalid widths raise
nonreturnable `EILLINS` before reading the source.

## Reproduction and acceptance

```sh
python3 tests/wide-integers/em64-cui.py --staging .obj/staging \
  --baseline-interpreter /path/to/pre-cui-sdk/lib/ack/em_int \
  --output .obj/em64-cui
```

`--baseline-interpreter` is optional and must identify an interpreter that
predates eight-byte CUI support. `--interpreter` can select a separately built
interpreter component while preserving an installed SDK's assembler and
optimizers. The report fingerprints those actual executables separately.

The regression derives expected signed limits and result bytes from Python
integers and a separate raw-byte calculation. It exercises immediate and
runtime-supplied width operands through plain assembly, `em_opt` and
`em_opt2`, including equal-width limits, narrowing, checked traps, masked and
unchecked results, malformed sizes, stack state, function results and
deliberately incorrect expectations. Retained images use the existing public
Wasm replay report format.

Integration requires the reviewed head's full push C/C++ CI, both native
long-width profiles and the pinned public Node, Chromium, Firefox and WebKit
exact64 gates. The workflow retains source identities, tools, images and
results. A component preflight does not qualify a complete SDK or a browser.

## Remaining work

Raw signed-to-unsigned `CIU` is the next separate increment in the
[mixed-conversion handoff](EM64-MIXED-CONVERSIONS-PLAN.md). Its existing
zero-extension policy differs from the C frontend's signed widening sequence.
Integer/floating conversions, exact serialization, EM44W and compact-runner
admission retain their own qualification requirements in
[P0-5](../PLAN.md#p0-5-finish-exact-signedunsigned-64-bit-values-w64-1).
