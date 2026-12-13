# Unsigned-to-signed conversions in full EM

**Qualification checkpoint: 13 December 2026.**
[#361](https://github.com/CrispStrobe/ack/pull/361) implements `CUI` for
whole-word source and destination widths of 2, 4 and 8 bytes on EM22 and
EM24, and 4 and 8 bytes on EM44. Qualified source
`cac7ad18f6b1cb816b8e531e287c58339168e862` has complete tree
`dab5bf9163e23246453c7ca1dd099812a7f1a867`.
The implementation merged at `1930015978b2eefc1604996658505b2b3efb3d32` with that exact tree.
All 11 required public exact64 gates passed before the merge.
The [integration receipt](audit/2026-12-13/em64-cui-integration.json) binds
these source and delivery identities.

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

## Observed qualification

The head's [full push C/C++ CI](https://github.com/CrispStrobe/ack/actions/runs/49148665672)
passed all 126 Linux steps. The following receipts retain their separate
execution scopes and source identities:

| Qualification | Observed result |
| --- | --- |
| Local fatal-UBSan interpreter component | 804 candidate checks under fatal UBSan plus 87 unsanitized predecessor observations; all 44 current interpreter translation units were rebuilt, while retained dependency archives were not rebuilt under the sanitizer |
| Native long32 and long64 | 891 checks, 804 images and 792 runtime cases per host; the 804 image identities and all runtime expectations agree across host widths |
| Actual downloaded Linux SDK | A fresh installed-tool replay passes 804 CUI checks over the same 804 images; the 792 runtime cases and 12 FRA checks match the hosted full-build report |
| Pinned public Node and browser replay | All 11 required exact64 steps and the broader workflow passed; original artifact audit verifies 517 EM22/44 executions, 275 explicit EM24 refusals and four controls per engine |

The [local preflight](audit/2026-12-13/em64-cui-local.json) preserves its
sparse, dirty pre-publication checkout and exact component inputs. It does
not substitute for the clean hosted source inventory or an installed package.
The [native comparison](audit/2026-12-13/em64-cui-native.json) and
[artifact provenance](audit/2026-12-13/em64-cui-native-provenance.json) retain
the identities and verification of both original downloads from the [native run](https://github.com/CrispStrobe/ack/actions/runs/49148698848).
Their clean synthetic checkout `fc7120ec` has exactly the candidate tree
above. All 10,922 source entries agree with a Git-blob reconstruction, all
27,034 extracted artifact files verify, and 1,347 integer/raw-byte oracle
rows per host were independently recomputed. Successful ELF-class assertions
for the built assembler/interpreter and actual `sizeof(long)` parser probes
establish the two host ABIs.

Each native report contains 87 predecessor observations: nine old eight-byte
conversion refusals, nine acceptances of the malformed `3 -> 14` alias, and
69 unchanged valid narrow conversions. The installed-SDK replay omits the
optional predecessor runner, accounting for its 804-check count.

The [installed-SDK audit](audit/2026-12-13/em64-cui-installed-sdk.json)
verifies the original archives, embedded source and all 928 installed entries.
It also audits the original 32 relocated links, 16 output-checked executions
and 104-tool runtime baseline. Its fresh CUI replay uses the downloaded
assembler, both compact optimizers and interpreter without rebuilding them.
This package evidence does not qualify a new complete SDK release candidate.

The [public-runner receipt](audit/2026-12-13/em64-cui-wasm.json) records the
pinned [Wasm workflow](https://github.com/CrispStrobe/ack/actions/runs/49148698820).
All 11 required exact64 steps passed before the merge. The CUI step invokes
Node, Chromium, Firefox and WebKit. The [completed original-artifact audit](audit/2026-12-13/em64-cui-wasm-followup.md)
now independently verifies the observed 792 cases per engine: 517 EM22/44
executions and 275 EM24 admission refusals, plus four controls. The original
245,643,004-byte ZIP verifies against its API digest, its main package and
runner assets match the reviewed source inventory, and all 804 native
source/compact/image sets and 792 expectations match both native ABI bundles.
All three prepared verification/retention helpers pass unchanged. The retained
reports omit core payloads with original hashes and transformation receipts;
the offline verifier checks every retained engine result. The broader workflow
completed successfully, recorded separately from the earlier merge gates.

## Reproduction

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

## Remaining work

Signed-to-unsigned `CIU` was delivered separately in
[#363](https://github.com/CrispStrobe/ack/pull/363); its
[operation guide](EM64-SIGNED-TO-UNSIGNED-CONVERSIONS.md) and
[mixed-conversion checkpoint](EM64-MIXED-CONVERSIONS-PLAN.md#ciu-checkpoint)
retain that implementation's qualification and integration. Raw CIU keeps
source-width zero extension, while the C frontend performs signed widening
with CII before equal-width CIU. The
[predecessor observations](audit/2026-12-13/em64-ciu-followup.json) preserve
the earlier EM44 `CIU 4 -> 8` to `LDC` fold and accepted `3 -> 14` width alias.
The CIU increment guards the fold and rejects invalid width pairs; these
repairs were not part of #361.

The next interpreter conversion increment is
[`CIF`/`CUF` integer-to-floating conversion](EM64-INTEGER-FLOAT-CONVERSIONS-PLAN.md).
Reverse floating-to-integer conversion keeps its own range and trap policy.

These full-interpreter results do not enable C `long long` in the default
EM descriptors. The local preflight records an explicitly enabled eight-byte
C `-O0` probe separately; its attempted `-O6` route lacked the host's
`libconfig.so.9` and is not qualified by that probe. Default C type profiles,
integer/floating conversions, exact serialization, EM44W and compact-runner
admission retain their own requirements in
[P0-5](../PLAN.md#p0-5-finish-exact-signedunsigned-64-bit-values-w64-1).
