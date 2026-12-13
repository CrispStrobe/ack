# Signed 64-bit remainder in full EM

Integrated in [#352](https://github.com/CrispStrobe/ack/pull/352) at `0d778e24`.
Classic EM22, EM24 and EM44 execute this operation in the full native
interpreter; the public Wasm runner executes EM22/44 and explicitly refuses
EM24. The exact head passed full push CI, native long32/long64 and all ten
pinned public exact64 replay steps. The frozen SDK candidate and compact
EMVM arithmetic profile remain separate.

RMI 8 computes the remainder of two signed eight-byte values with quotient
truncated toward zero. The result has the dividend's sign, or is zero:
-7 rem 3 is -1, 7 rem -3 is 1, and -7 rem -3 is -1.
INT64_MIN rem -1 is zero without an integer-overflow trap; unlike the
quotient, the remainder is representable. The implementation uses unsigned
magnitudes, avoiding signed C overflow. Narrow RMI also returns zero for
divisor -1 before evaluating C %, avoiding LONG_MIN % -1 on long32 hosts.

A zero divisor raises EIDIVZ with or without TEST, unless SIM masks the trap,
in which case the result is zero. Returning RTT handlers resume with both
operands consumed and no result. Successful and faulting operations spoil
the function-result area. Immediate and runtime-supplied widths are covered.

## Reproduction

```sh
python3 tests/wide-integers/em64-rmi.py --staging .obj/staging \
  --baseline-interpreter /path/to/pre-rmi-sdk/lib/ack/em_int \
  --output .obj/em64-rmi
```

The Python oracle calculates left - trunc(left/right) * right using arbitrary
precision integers, not host C remainder. It covers the same 289 signed
operand pairs as the division gate, including extrema, mixed signs and
values above JavaScript Number precision. The fixtures compare exact result
bytes and stack sentinels for both forms of the width and all three
plain/em_opt/em_opt2 routes in checked, masked and unchecked programs.
Additional cases exercise narrow minima, zero-divisor masks and returning
handlers, invalid widths, first-trap ordering, load/store, call/return,
function-result invalidation, wrong-byte and wrong-stack controls, and
predecessor refusal. Retained images use the existing public Wasm replay
format for Node, Chromium, Firefox and WebKit.

## Qualification

The [integration record](audit/2026-12-13/em64-rmi-integration.json) retains
head `dc8c431b`, merge `0d778e24` and the successful full push build. The
[native and hosted-step audit](audit/2026-12-13/em64-rmi-native-and-hosted-steps.json)
verifies both native artifact digests, all 336 image hashes and 345 checks
per host, nine predecessor refusals per host and the independently recomputed
remainder oracles. Native long32 and long64 agree on the images and expected
results. The synthetic PR checkout has the exact reviewed tree; the main
merge adds only the separately completed `aslod` documentation checkpoint.

All ten relevant Node/Chromium/Firefox/WebKit steps passed before integration.
The original [reports and audit tools](audit/2026-12-13/em64-rmi-native-and-hosted-steps.tar.xz)
retain that observation separately from the wider Wasm job and its final
downloaded per-engine reports, which were still pending at the merge checkpoint.
The remaining mixed signed/unsigned conversions and serialization work stay
in [P0-5](../PLAN.md#p0-5-finish-exact-signedunsigned-64-bit-values-w64-1).

The [follow-up checkpoint](audit/2026-12-13/em64-rmi-wasm-followup-pending.json)
retains the later broad-job observation and the remaining downloaded
per-engine audit. The [resume bundle](audit/2026-12-13/em64-rmi-wasm-followup-pending.tar.xz)
contains the audit script and source-bound inputs for completing that check.
No whole-workflow success is inferred from the ten completed exact64 steps.
