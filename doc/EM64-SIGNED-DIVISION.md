# Signed 64-bit division in full EM

`DVI 8` divides two signed eight-byte values in the full interpreter on
EM22, EM24 and EM44. Both immediate and runtime-supplied operand widths work.
The quotient truncates toward zero: `-7 / 3` and `7 / -3` produce `-2`,
while `-7 / -3` produces `2`. Guest word and pointer sizes stay unchanged.

## Traps and recovery

The only overflowing quotient is `INT64_MIN / -1`. A classic image with its
TEST flag enabled raises `EIOVFL` (integer overflow), unless SIM masks that
trap. Masked overflow and images with TEST disabled return the low eight
bytes, representing `INT64_MIN`.

A zero divisor raises `EIDIVZ` (divide by zero), including when TEST is
disabled. Masking that trap with SIM returns an eight-byte zero. Clearing the
mask restores the trap. If an installed trap handler returns with RTT,
execution resumes after the division with both operands consumed and no
result pushed, matching the existing narrow and unsigned division paths.
Both successful and trapping division invalidate the function result area.

The implementation divides unsigned magnitudes and then restores the sign.
It never evaluates a signed host `INT64_MIN / -1`, and does not depend on
the width of host `long`. The mathematical overflow check remains separate
from computing the wrapped result.

## Reproduction

Use the candidate interpreter with an installed compiler SDK:

```sh
python3 tests/wide-integers/em64-dvi.py --staging /absolute/sdk \
  --interpreter /absolute/candidate/em_int \
  --baseline-interpreter /absolute/predecessor/em_int \
  --output /absolute/fresh/evidence
```

The optional baseline must precede classic `DVI 8` support. It must refuse
the same valid quotient images that the candidate executes. A focused
interpreter component can be built with `make util/int/+int`; the compiler
and both compact optimizers are taken from the specified SDK.

The suite uses 289 signed operand pairs spanning the signed extrema, values
beyond JavaScript Number precision, all sign combinations, nonzero remainders
and deterministic random values. Python arbitrary precision integers supply
the quotient, overflow classification and expected raw bytes. Every pair
runs with immediate and data-supplied widths in checked, masked and unchecked
images, through plain compact EM, `em_opt` and `em_opt2`, on all three classic
models.

Separate programs test zero divisors with TEST on and off, SIM masking and
restoration, returning handlers, handler reset, first-trap preservation,
stack sentinels, load/store and call/return transport, function-result
invalidation, narrow division and invalid widths. Deliberately wrong result
bytes, trap numbers and stack sentinels must reach distinct failure exits.
The retained `runtimeCases` use the public Wasm replay report format.

The shared signed peephole regression now uses `INT64_MIN / -1` followed by
negation. This must preserve the division overflow; moving the negation to
the divisor would turn the division into `INT64_MIN / 1` and hide that trap.
The existing value and unsigned suites retain a refusal control for `RMI 16`.
The separate [signed remainder candidate](EM64-SIGNED-REMAINDER.md) covers `RMI 8`.

Mixed signed/unsigned conversions, formatted I/O and native 64-bit
machine targets remain separate tasks. This increment qualifies full-EM
interpreter division, with no change to the compact EMVM arithmetic profile.
