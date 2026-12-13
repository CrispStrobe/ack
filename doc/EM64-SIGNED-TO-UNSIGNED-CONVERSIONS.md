# Signed-to-unsigned conversions in full EM

**Implementation [#363](https://github.com/CrispStrobe/ack/pull/363);
full push and installed Linux SDK passed, native/public gates pending.**
This increment extends `CIU` to exact eight-byte values in the full EM
interpreter and repairs the corresponding compact-optimizer fold. It follows
the compatibility policy and acceptance criteria in the
[mixed-conversion handoff](EM64-MIXED-CONVERSIONS-PLAN.md).

## Conversion behavior

Raw `CIU` preserves the unsigned interpretation of the source's bits.
Widening fills the new high bytes with zero, narrowing keeps the low
destination bytes, and equal-width conversion preserves the representation.
All value conversion is unchecked: neither a source sign bit nor discarded
high bytes raise `ECONV`, whether TEST is set or clear and whether the
conversion trap is masked.

This preserves existing full-interpreter behavior. C signed widening remains
the frontend's responsibility: the ANSI frontend emits `CII` first when it
needs sign extension, then an equal-width `CIU`.

| Source bits and instruction sequence | Destination bits | Unsigned result |
| --- | --- | ---: |
| Two-byte `-1`, raw `CIU 2 -> 4` | `0x0000ffff` | 65535 |
| Two-byte `-1`, `CII 2 -> 4`, then `CIU 4 -> 4` | `0xffffffff` | 4294967295 |
| Four-byte `-1`, raw `CIU 4 -> 8` | `0x00000000ffffffff` | 4294967295 |
| Four-byte `-1`, `CII 4 -> 8`, then `CIU 8 -> 8` | `0xffffffffffffffff` | 18446744073709551615 |

The implementation uses unsigned 64-bit operations for wide values. Narrow
results are formed through representable host values, preserving their bits
without an out-of-range unsigned-to-signed host cast. Values beyond `2^53`
and the full eight-byte unsigned maximum remain exact.

## Width and stack contract

Both width operands are unsigned model words. Each is validated independently
before the source value is read.

| Model | Legal source widths | Legal destination widths |
| --- | --- | --- |
| EM22 and EM24 | 2, 4, 8 bytes | 2, 4, 8 bytes |
| EM44 | 4, 8 bytes | 4, 8 bytes |

Subword widths, zero, negative width encodings and malformed pairs such as
`3 -> 14` raise nonreturnable `EILLINS`. This replaces decimal-pair dispatch,
where `3 -> 14` aliased `4 -> 4`. Width validation is independent of TEST and
the `ECONV` mask. CIU retains its whole-word contract; it does not acquire
CII's subword-source support.

The instruction consumes both width words. Valid unequal-width conversions
replace the source with the destination representation, leaving older stack
contents in place. Valid equal-width conversions leave the value in place.
The function-result area is invalidated even for equal widths and invalid
widths. A malformed width is rejected before source access or a following
explicit trap.

## Compact optimizers

`em_opt` and `em_opt2` share the constant-fold patterns. The fold from a
literal CIU widening sequence to `LDC` is restricted to destination widths
of at most four bytes. This keeps the established EM22/EM24 `2 -> 4`
optimization while retaining executable CIU for EM44 `4 -> 8`.

Eight-byte `LDC` remains outside this increment. A direct-LDC refusal and
separate literal-width and runtime-width controls distinguish that existing
limit from the CIU implementation and optimizer behavior.

## Qualification and reproduction

The [source-bound local preflight](audit/2026-12-13/em64-ciu-local.json)
passes 768 checks: 693 candidate images, including 681 public replay
contracts and 12 native FRA controls, plus 75 predecessor controls. An
[independent verifier](audit/2026-12-13/verify-em64-ciu.py) recomputes 1,990
integer/raw-byte oracle rows and 70 frontend sign-extension rows, and checks
all 2,079 source/compact/image hashes. The local runs correctly retain their
dirty checkout status; every one of the 10,946 source inventory entries is
bound to published revision `4954b6e9e75c926e0171bda1f62464191952b622`, tree
`633ebf88ef589fd9399ad318b33b05b7d7647320`.

All 44 interpreter units use fatal UBSan. Both optimizers are rebuilt with a
fresh generated pattern table; retained interpreter dependency archives and
the optimizers themselves are not sanitizer builds. The existing CII, CUI
and CUU compatibility suites pass 570, 804 and 168 checks respectively.
Six fresh C programs and six deliberately incorrect expectations pass their
contracts across EM22/24/44 at `-O0`/`-O1`; six original C images replay
unchanged. Those C compilations use the retained installed frontend, and do
not establish a new SDK package qualification.

An eight-observation optimizer differential holds the candidate interpreter
and assembler fixed. The two old optimizers each emit four unsupported
eight-byte LDCs for the literal-width EM44 fixture and fail; the corrected
optimizers emit none and succeed. Runtime-width controls succeed with both
old and corrected optimizers. The [complete local bundle](audit/2026-12-13/em64-ciu-local.tar.xz)
and [file manifest](audit/2026-12-13/em64-ciu-local-manifest.json) retain the
original reports, fixtures, component build scope and byte identities.

The exact head's [full push C/C++ CI](https://github.com/CrispStrobe/ack/actions/runs/49155928194)
passed all 126 Linux steps. The [actual installed SDK audit](audit/2026-12-13/em64-ciu-installed-sdk.json)
verifies three original artifact ZIPs, all 928 installed entries, the source
inventory, 32 original relocated links, 16 output-checked executions and the
104-tool Linux runtime baseline. Its fresh replay uses the downloaded tools
without rebuilding: all 693 CIU checks/images and 681 public contracts match
the hosted report, including all source/compact/image hashes and five tool
fingerprints. All 12 actual C frontend controls pass across EM22/24/44 at
`-O0`/`-O1`. The [retained original reports](audit/2026-12-13/em64-ciu-installed-sdk-reports.json.gz)
and [verifier](audit/2026-12-13/verify-em64-ciu-installed-sdk.py) preserve that
scope separately from native long32/long64, public replay and an SDK release.

The regression derives expectations independently from Python integers and
source bytes. It runs whole-word width pairs through plain assembly,
`em_opt` and `em_opt2`, including sign-bit patterns, unsigned maxima, values
above `2^53`, frontend-style CII-before-CIU widening and deliberately wrong
expectations. Stack, partial-store, function-result, invalid-width and
first-trap controls retain their own execution contracts.

```sh
python3 tests/wide-integers/em64-ciu.py --staging .obj/staging \
  --baseline-interpreter /path/to/pre-ciu-sdk/lib/ack/em_int \
  --output .obj/em64-ciu
```

The baseline interpreter is optional. It must predate eight-byte CIU support
and supplies both unchanged narrow controls and the old refusal/width-alias
observations. `--interpreter` can select an independently built interpreter
component while retaining the installed assembler and compact optimizers.
The report records actual executable fingerprints and retains the linked
images used for execution.

The required gates are the exact head's full push C/C++ CI, the native
long32/long64 matrix, and the pinned public Node, Chromium, Firefox and
WebKit replay. The full push and native workflows retain the CIU report and
images alongside the existing exact64 suites. The Wasm workflow builds the
native fixture oracle, then replays those images through the packaged public
runner in all four engines. Native EM24 execution and public EM24 admission
refusal remain separate results. Fatal-UBSan component checks retain their
own build and dependency scope; the native workflow's ordinary builds do
not establish sanitizer coverage.

The full push and downloaded Linux package replay are complete. Native
long32/long64 and pinned public replay remain pending at this checkpoint;
record their own source and artifact identities after the gates finish.
This increment does not qualify a new complete SDK release candidate.

## Remaining work

Default C `long long` admission, integer/floating conversions, formatting
and exact serialization remain separate
[P0-5 tasks](../PLAN.md#p0-5-finish-exact-signedunsigned-64-bit-values-w64-1).
Wide-address models and compact-runner admission are also separate. The
[i51 and Z80 raw-CIU discrepancies](EM64-MIXED-CONVERSIONS-PLAN.md#separate-backend-discrepancies)
need target-specific qualification; this change preserves the full
interpreter's established raw widening policy.
