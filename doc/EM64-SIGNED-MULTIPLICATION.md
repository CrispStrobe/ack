# Signed 64-bit multiplication in full EM

`MLI 8` multiplies two signed eight-byte values in the full interpreter on
EM22, EM24 and EM44. Both immediate and runtime-supplied operand widths work.
The guest word and pointer sizes stay unchanged.

## Overflow and recovery

For checked classic images, a mathematical product outside
`[-9223372036854775808, 9223372036854775807]` raises `EIOVFL` (integer
overflow). If SIM masks that trap, or the image's TEST flag is disabled,
the instruction pushes the low eight bytes of the product. A returning trap
handler follows the existing signed arithmetic convention: both operands
have been consumed, and no product remains on the stack.

The implementation computes magnitudes and products as unsigned 64-bit
values. It detects overflow before multiplication by comparing an operand
with the representable magnitude divided by the other operand. This also
handles zero and `INT64_MIN * -1` without signed host overflow. The bounded
EM44W tracer keeps its pre-existing checked policy unless SIM masks overflow.

## Reproduction

Use a current interpreter with an installed compiler SDK:

```sh
python3 tests/wide-integers/em64-mli.py --staging /absolute/sdk \
  --interpreter /absolute/current/em_int \
  --baseline-interpreter /absolute/previous/em_int \
  --output /absolute/fresh/evidence
```

The baseline option is optional. Its interpreter must precede classic
`MLI 8` support. A local component can be built with `make util/int/+int`;
this does not require rebuilding all targets. CI builds the complete revision.

The suite derives 280 operand pairs from signed boundaries, adjacent
square-root boundaries and deterministic random values. Python arbitrary
precision arithmetic supplies both the overflow expectation and all eight
result bytes. Every pair runs with immediate and runtime widths in checked,
masked and unchecked modes, on all three classic models through plain compact
EM, `em_opt` and `em_opt2`.

Additional programs check unhandled and returning overflow traps, stack
sentinels, load/store and call/return transport, narrow multiplication,
invalid widths, a deliberately wrong high bit and preservation of the first
trap when multiplication is adjacent to negation or division.

## Local checkpoint and remaining qualification

The first Linux component check used the retained compiler/optimizer SDK
at `0212fd2580b1c00ae605520ba2b2652a82dafafd`:

| Check | Result |
| --- | ---: |
| New multiplication suite | 165 checks, 156 images |
| Same suite, full interpreter under fatal GCC UBSan | 165 checks, 156 images |
| Existing exact64 values and signed peepholes | 253 checks, 237 images |
| Existing EM44W startup/argv suite | 48 checks |
| Predecessor refusing a valid eight-byte multiply | 9 cases |

The [local audit](audit/2026-12-12/em64-mli.json) retains the normal and
sanitized reports' original source state and tool hashes. A supplementary
wasm32 build at `62704b34`, using Emscripten 3.1.69, passed 105 public Node
EM22/EM44 executions, 51 required EM24 refusals and four result/state controls.
This is separate from the pinned Emscripten 4.0.23 browser package. The full push CI, native 32/64-bit-long workflow and public Wasm
Node/Chromium/Firefox/WebKit workflow run the new gate on their own builds.
A local native pass does not qualify those builds by inheritance.

The first full push build exposed a stale `MLI 8` refusal fixture in
`em64-unsigned.py`. The [follow-up receipt](audit/2026-12-12/em64-mli-ci-regression.json)
records the matching CI/local failure and the correction to the unsupported
`DVI 8`. Replaying the complete exact64 step with the retained SDK and
audited interpreter passed all six commands:

| Suite | Checks or parser cases | Runtime-image entries |
| --- | ---: | ---: |
| Initializer parser | 343 | 0 |
| Values and signed peepholes | 253 | 237 |
| Unsigned arithmetic and logical shifts | 264 | 195 |
| Unsigned conversions | 168 | 168 |
| Arithmetic right shifts | 137 | 135 |
| Signed multiplication, without the optional predecessor | 156 | 156 |

The source receipt identifies the one changed test on PR head `a11959f3`.
This replay does not replace a full push build of the corrected revision.

The [signed left-shift candidate](EM64-SIGNED-LEFT-SHIFT.md) is combined
with this implementation in #346, which depends on #344. All seven exact64
commands passed on the [combined production code](audit/2026-12-12/em64-combined-preflight.json);
the [head mapping](audit/2026-12-12/em64-combined-head.json) retains the
separate local and published source identities. Full push CI on the final
combined head remains required.

`DVI 8`, `RMI 8` and remaining signed conversions are separate increments.
This change qualifies interpreter arithmetic; it does not add
native 64-bit machine targets or qualify every language frontend and runtime.
