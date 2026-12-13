# Signed integer conversion in full EM

`CII` consumes a signed value followed by two model-word operands giving
the source and destination sizes in bytes. Widening sign-extends the value.
An equal-width conversion preserves its bits. Narrowing checks whether the
mathematical value fits in the destination's signed range.

| Full interpreter model | Word / pointer bytes | Source bytes | Destination bytes |
| --- | --- | --- | --- |
| EM22 | 2 / 2 | 1, 2, 4, 8 | 2, 4, 8 |
| EM24 | 2 / 4 | 1, 2, 4, 8 | 2, 4, 8 |
| EM44 | 4 / 4 | 1, 2, 4, 8 | 4, 8 |

A source smaller than a model word occupies a complete stack word. Only
its low source bytes determine the signed value. This preserves the
existing `1 → 2`, `1 → 4` and `2 → 4` behavior, including `2 → 4` on EM44.
The destination always occupies complete words. Other source or destination
sizes raise the illegal-instruction trap. Each size is validated separately,
so malformed pairs cannot alias a valid conversion through decimal encoding.

## Narrowing and traps

With the image's TEST bit set and conversion overflow unmasked, an
out-of-range result raises trap 10, `ECONV`. The conversion has consumed
the size words and source value when the trap handler runs. Returning
with `RTT` resumes at the following instruction without a conversion result.
With `ECONV` masked, or TEST clear, the low destination bytes are retained
without raising the conversion trap. For example, narrowing signed
`2147483648` from eight to four bytes yields the bytes `00 00 00 80` when
`ECONV` is masked or TEST is clear, representing `−2147483648` at the destination width.

The interpreter represents the operation using unsigned 64-bit bits. It
does not pass the value through host floating point, JavaScript Number or
an overflowing signed host expression. This keeps values such as `−2^63`
and numbers beyond `2^53` exact. Conversion still invalidates the function
return area, including an otherwise unchanged equal-width conversion.

## Optimizer behavior

Both compact optimizers validate conversion widths before removing an
identity, a widening round trip, or an associated small-source test. An
illegal conversion remains observable even when its surrounding constants
look removable. A narrowing-then-widening sequence retains its truncation
and checked conversion trap.

The widening-then-store optimization is restricted to subword-to-word
conversion. If a value widens beyond a model word and a subsequent store
consumes only the original width, the remaining high bytes must stay on the
stack. Removing that conversion changes later stack accesses. The regression
checks both the residual bytes and a lower stack sentinel, along with the
stored result.

## Observed qualification

The [source-bound audit](audit/2026-12-12/em64-cii.json) and
[retained reports and images](audit/2026-12-12/em64-cii-reports.tar.xz)
record the following results at the same clean source tree:

| Qualification | Observed result |
| --- | --- |
| Native Linux LP64 CII suite | 579 checks over 558 runtime images passed, including nine predecessor refusals |
| Fatal GCC UBSan CII suite | The same 579 checks and 558 images passed |
| Existing exact64 commands plus CII | 1,744 checks over 1,293 images passed; this includes the nine optional predecessor executions |
| Old/current optimizer comparison | All 16 paired partial-store cases fail with the old optimizer and pass with the corrected optimizer, using the same interpreter |
| Bounded EM44W startup | All 98 checks passed under fatal UBSan, including retained 4 → 8 behavior and other-width refusals |
| Supplementary public Node/Wasm replay | 364 EM22/44 executions, 194 required EM24 refusals and four result/state controls passed |

The Wasm replay used Emscripten 3.1.69 and Node 24.24.0. It also validated
24 uncaught conversion-error cores against their input images. The pinned
Emscripten 4.0.23 browser matrix, native long32 matrix and full push build
have separate hosted receipts. This historical checkpoint predates the
combined integration recorded below.

## Combined integration on 13 December 2026

[#347](https://github.com/CrispStrobe/ack/pull/347) merged at `6f6384da`
after combined head `c3b64bf9` passed the full
[push C/C++ CI](https://github.com/CrispStrobe/ack/actions/runs/49075243587),
including all 119 Linux steps. The combined source includes the already
qualified multiplication and left-shift increments. Both remaining-operation
refusal controls (`DVI 8` and `CUI`) and all three operation suites survive
the integration.

The [local combined preflight](audit/2026-12-13/em64-combined-integration.json)
passes 2,128 checks over 1,686 images. The hosted full build's exact64 reports
match all of those images and expectations. Each profile in the
[native long32/long64 matrix](https://github.com/CrispStrobe/ack/actions/runs/49075248273)
passes 2,584 checks over 1,890 image entries, including rotations and optional
predecessor controls; all image/expectation pairs agree across host widths.
The synthetic PR merge has the same complete tree `55af9b96` as the published
candidate and local preflight.
The [hosted audit](audit/2026-12-13/em64-hosted-integration.json) records the
artifact digests, clean source inventories, tool identities and comparisons.

All eight exact64 steps in the [pinned Wasm/browser run](https://github.com/CrispStrobe/ack/actions/runs/49075248382)
passed in Node, Chromium, Firefox and WebKit. At this checkpoint, the wider
workflow is completing its separate target checks. These hosted results
retain their own source identities; the earlier Emscripten 3.1.69 and
fatal-UBSan receipts remain separate.

## Qualification and reproduction

The regression derives expected signed values with Python integers and
encodes expected bytes independently of EM arithmetic. It checks immediate
and runtime width operands through plain assembly, `em_opt` and `em_opt2`.
Its source-bound report retains tool hashes, linked-image hashes, expected
bytes, observed exit statuses and diagnostics. Deliberately changed expected
bytes verify that a wrong result is detected. The optional predecessor
runner proves that representative valid wide conversions failed before
this increment.

Use the encoder and assembler from a verified SDK, and build the changed
interpreter and compact optimizer components from the checkout under test:

```sh
make AB_SANDBOX=no +em-interpreter util/opt/+all
python3 tests/wide-integers/em64-cii.py \
  --staging .obj/staging --output .obj/em64-cii
```

To compare the same linked images with the earlier interpreter, add
`--baseline-interpreter /path/to/previous-sdk/lib/ack/em_int`. The
normal full-build workflow runs this suite and retains its reports. The
separate exact64 workflow runs native long32 and long64 profiles, while
the Wasm workflow replays the generated images through the public runner
in Node, Chromium, Firefox and WebKit.

The public runner admits EM22 and EM44 and must refuse EM24. Native
execution, sanitizer checks, public Wasm execution and hosted CI are
separate qualifications. This increment does not change `CUI`, `CIU`,
floating-point conversions, or native target support. The restricted
EM44W admission policy still permits only its qualified `4 → 8`
`CII` operation.
