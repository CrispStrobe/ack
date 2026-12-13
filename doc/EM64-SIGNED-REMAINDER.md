# Signed 64-bit remainder in full EM

Candidate scope: classic EM22, EM24 and EM44, in the full interpreter only.
Qualification is pending the exact candidate's full push CI, native
long32/long64 and pinned public Wasm replay. This does not change the frozen
SDK release candidate or the compact EMVM arithmetic profile.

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

The roadmap item remains open until all applicable gates pass.
