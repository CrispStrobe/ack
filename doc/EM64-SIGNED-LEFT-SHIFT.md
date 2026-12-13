# Full EM signed 64-bit left shift

`SLI 8` shifts an eight-byte two's-complement value on the classic EM22,
EM24 and EM44 interpreters. The count occupies one signed target word,
above the value on the stack. Both the explicit width and runtime width
forms use the same operation. The target word and pointer sizes stay
unchanged.

## Result, overflow and count recovery

For a valid count `n`, the mathematical result is `value * 2**n`.
An image with the TEST flag set traps with `EIOVFL` (trap 3) when this
result lies outside -2^63 through 2^63-1 and overflow is unmasked.
The operands have already been consumed when a handler runs. A handler
that returns with `RTT` resumes without a result on the stack, matching
the existing signed arithmetic instructions.

With overflow masked by `SIM`, or the image TEST flag clear, the result
is the low 64 bits. The implementation uses unsigned host operations
and compares magnitudes before shifting, including the minimum signed
value without negating a signed host integer.

| Value and count | Checked result |
| --- | --- |
| `-1`, `63` | -2^63 |
| `1`, `63` | Integer overflow |
| `0`, `63` | 0 |
| `-2^63`, `0` | -2^63 |
| `-2^63`, `1` | Integer overflow; masked result is 0 |

Count recovery follows `SRI`: a negative count becomes zero, while a
count greater than 63 becomes 63. A checked image emits the corresponding
negative-distance or oversized-distance warning. Recovery also occurs
when diagnostics are disabled, keeping every host shift in range.
The signed-word stack reader now accumulates a negative prefix by
multiplication and addition, as the adjacent signed integer reader
already does; reading a negative count no longer shifts a negative C
integer.

## Regression and reproduction

Build the interpreter component and use the same source revision's
installed encoder, assemblers and optimizers, or identify a retained SDK
separately with `--staging`. A component-only interpreter can be supplied
with `--interpreter`.

```sh
python3 tests/wide-integers/em64-sli.py \
  --staging .obj/staging \
  --baseline-interpreter /path/to/previous/em_int \
  --output .obj/em64-sli
```

The optional baseline must predate `SLI 8` support. It must refuse the
same nine valid wide-shift images that the current interpreter executes.

The generator derives 430 value/count pairs from Python integers and
encodes the expected eight bytes independently. It covers every valid
count, the first overflowing positive and negative values at each count,
and seeded random values. Each pair uses immediate and data-supplied
widths. The checked, masked and unchecked programs run as plain compact
EM and through `em_opt` and `em_opt2` on all three classic models.

The complete suite has 237 retained images and 246 checks when the
baseline is provided. It includes handled and unhandled overflow,
negative and oversized counts, wrong high-bit oracles, invalid widths,
call/store transport, stack sentinels, function-result invalidation,
narrow positive controls and first-trap preservation. `qualification.json`
retains the source identity, tool hashes, independent mathematical
oracles, image hashes and observed results.

CI runs the suite in the Linux build and the native long32/long64 matrix.
The Wasm workflow also replays the native report using the public Node
and browser runners. Its EM22 and EM44 routes execute; EM24 must be
rejected by that API. These are separate qualifications: local native
success does not establish a browser or long32 result. The bounded
EM44W admission policy is unchanged.

## Local checkpoint on 12 December 2026

The [combined receipt](audit/2026-12-12/em64-sli.json) retains the source
and tool identities. Source `9129d17` passed 246 checks over 237 images
with the normal interpreter and again under fatal GCC UBSan. The retained
compiler and optimizer SDK is from `0212fd25`; only the interpreter
component was rebuilt. Existing values, unsigned arithmetic, unsigned
conversions and signed right shifts also passed their recorded suites.

The supplementary Emscripten 3.1.69 component passed 159 public Node
executions, 78 EM24 refusals and four result/state controls. The clean
merge with main `e156df0f`, at `16f13e8b`, preserved every interpreter
source and regression blob and passed a fresh normal 246-check replay.
Its 237 image hashes agree with the original checkpoint. The full push,
native long32/long64 and pinned browser results are recorded below with
their separate source identities.

## Combined multiplication and left-shift integration

[#346](https://github.com/CrispStrobe/ack/pull/346) incorporated the corrected
multiplication implementation from [#344](https://github.com/CrispStrobe/ack/pull/344)
and targeted `main`, with #344 as its prerequisite. The
[combined native preflight](audit/2026-12-12/em64-combined-preflight.json)
passed all seven exact64 commands, with 343 parser cases and 1,215 interpreter
checks over 1,128 runtime-image entries. The
[head mapping](audit/2026-12-12/em64-combined-head.json) verifies that all
code, tests and workflow blobs match the tested combined tree. Documentation
and receipts preserve the earlier standalone qualification separately.
#344 merged at `4d2e813f`, followed by #346 at `f58cee90` after the combined
head's required qualification passed.

## Hosted qualification on 13 December 2026

All three workflows passed on the final combined PR head `25688890`:

| Qualification | Successful run |
| --- | --- |
| Full push C/C++ build, regressions and package checks | [49032037657](https://github.com/CrispStrobe/ack/actions/runs/49032037657) |
| Native long32 and long64 MLI/SLI suites | [49032041532](https://github.com/CrispStrobe/ack/actions/runs/49032041532) |
| Pinned Emscripten package, public Node and three-browser replay | [49032041600](https://github.com/CrispStrobe/ack/actions/runs/49032041600) |

Both native-width jobs passed the signed multiplication and left-shift steps.
The pinned Emscripten 4.0.23 workflow passed public Node, Chromium, Firefox
and WebKit replay; EM22/EM44 execute and the public API's EM24 refusal remains
required. The full push build also passed package and standalone-runner
qualification. These results belong to the stated PR head; the local
Emscripten 3.1.69 receipts above remain separate.

`SLI 8` is now integrated on `main`. Signed divide, remainder and remaining
conversion work stay separate. The SDK rehearsal at `3371f474` predates
this integration, and the bounded EM44W admission policy is unchanged.
