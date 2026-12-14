# Signed-to-unsigned conversions in full EM

**Merged [#363](https://github.com/CrispStrobe/ack/pull/363) at `fb95991a`;
all required implementation gates passed.**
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

The [integration record](audit/2026-12-13/em64-ciu-integration.json) binds
reviewed head `4160067e1ef91a4ac9ec4321be9442f726d28228`, the synthetic CI
checkout and merge `fb95991ad29a27a04963dd05387fed8553d78a9a` to complete
tree `77f1ebda503fad758524517b3ae6d1dc62be57f1`.

| Corrected-source qualification | Result |
| --- | --- |
| Full push C/C++ CI | All 126 Linux steps passed |
| Native long32 and long64 | 768 checks each; original artifacts independently audited |
| Downloaded Linux SDK | 693 CIU images and 12 actual C frontend controls passed |
| Pinned Node, Chromium, Firefox and WebKit | All 12 required exact64 steps passed before merge |

The [public gate receipt](audit/2026-12-13/em64-ciu-corrected-public-gates.json)
preserves the first successful required-step checkpoint. At merge, the
broader workflow was still running and its original artifact was not yet
uploaded. The [reproduction instructions](audit/2026-12-13/em64-ciu-public-reproduction.md)
track the separate independent package/per-engine audit after upload.

### Initial component qualification

The original [source-bound local preflight](audit/2026-12-13/em64-ciu-local.json)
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

Original head `4954b6e9` passed all 126 Linux steps of its
[full push C/C++ CI](https://github.com/CrispStrobe/ack/actions/runs/49155928194).
The [actual installed SDK audit](audit/2026-12-13/em64-ciu-installed-sdk.json)
verifies three original artifact ZIPs, all 928 installed entries, the source
inventory, 32 original relocated links, 16 output-checked executions and the
104-tool Linux runtime baseline. Its fresh replay uses the downloaded tools
without rebuilding: all 693 CIU checks/images and 681 public contracts match
the hosted report, including all source/compact/image hashes and five tool
fingerprints. All 12 actual C frontend controls pass across EM22/24/44 at
`-O0`/`-O1`. The [retained original reports](audit/2026-12-13/em64-ciu-installed-sdk-reports.json.gz)
and [verifier](audit/2026-12-13/verify-em64-ciu-installed-sdk.py) preserve that
scope separately from native long32/long64, public replay and an SDK release.

Both original [native host profiles](audit/2026-12-13/em64-ciu-initial-native.json)
also passed: 768 checks, 693 images, 681 runtime contracts and 75 predecessor
controls per host, with identical fixtures and independently established
32-bit/64-bit host `long`. The [safe native bundle](audit/2026-12-13/em64-ciu-native-reports.tar.xz)
retains the original reports and provenance. These results remain bound to
the original head.

### Public core-mask correction

The [original public run](audit/2026-12-13/em64-ciu-original-public-failure.json)
passed six exact64 gates, then exposed a shared test-oracle assumption:
the fatal-core validator required `IgnMask=0`. CIU's masked malformed-width
fixtures deliberately retain the `ECONV` mask (1024) while the unmaskable
`EILLINS` still fires. Node passed 430 cases, refused EM24 in 233 cases and
rejected exactly 18 such masked cores. Browser replay had not started.
The original ZIP, package and all 693 native image sets were independently
audited. All 234 actual public-model cores satisfy the corrected expectations;
opposite mask expectations reject all 234. This diagnoses the original
failure and does not qualify the corrected head's public package.

Corrected head `4160067e1ef91a4ac9ec4321be9442f726d28228`, tree
`77f1ebda503fad758524517b3ae6d1dc62be57f1`, adds an explicit `expectIgnoreMask`
contract to every CIU case. The shared Python and JavaScript runners accept
only integer masks from 0 to 65535, preserve an omitted field's default zero,
and compare the core mask exactly. A fifth public control rejects a core
with the wrong mask. The [corrected source inventory](audit/2026-12-13/em64-ciu-corrected-source-inventory.json.gz)
contains 10,946 files and canonical SHA256
`e21405b83d33178eceef1c3cc86c956a13f72648b9a98652d574dbeb3b688d8e`.

The [focused native replay](audit/2026-12-13/em64-ciu-mask.json) passes all
693 images and verifies their identities against three original reports.
All 681 mask contracts are explicit: 627 zero and 54 with mask 1024.
Transient checks inspect all 339 native fatal cores, including 27 with mask
1024; all 339 deliberately wrong expectations reject. Handler fixtures
restore zero. The [JavaScript/Python oracle regression](audit/2026-12-13/em64-ciu-mask-oracle-regression.json)
checks 26 JavaScript observations, 13 Python schema cases and all five shared
controls through an explicitly native-result adapter. These local checks
do not claim browser execution. The fresh hosted runs are tracked in the
[qualification handoff](audit/2026-12-13/em64-ciu-qualification-handoff.md).

Both corrected [native long32/long64 profiles](audit/2026-12-13/em64-ciu-corrected-native.json)
passed all 23 job steps and the original-artifact audit. Each executes 768
checks, 693 images and 681 explicit-mask contracts, with 75 predecessor
controls. All source/compact/image identities and runtime contracts agree
across the two host ABIs. The [provenance](audit/2026-12-13/em64-ciu-corrected-native-provenance.json)
binds the synthetic checkout to the corrected source tree; the
[safe bundle](audit/2026-12-13/em64-ciu-corrected-native-reports.tar.xz)
retains the independent oracle, file and cross-revision checks.

Corrected head `4160067e` passed all 126 steps of its
[full push C/C++ CI](https://github.com/CrispStrobe/ack/actions/runs/49161746714).
The [actual corrected Linux SDK audit](audit/2026-12-13/em64-ciu-installed-corrected-sdk.json)
verifies all three original downloads, 928 installed entries, the 104-tool
runtime baseline, 32 original relocated links and 16 output-checked executions.
Its fresh installed-only replay passes 693 CIU images and 681 explicit-mask
contracts, matching the hosted report and both corrected native ABI reports.
All five execution tools match the installed binaries; all 12 actual C
frontend positive/negative controls pass. The [byte-preserved original reports](audit/2026-12-13/em64-ciu-installed-corrected-originals.tar.xz)
and [publication manifest](audit/2026-12-13/em64-ciu-installed-corrected-manifest.json)
retain that qualification without duplicate CIU images or native core payloads.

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

The original and corrected full push, native matrix and downloaded Linux
package replays are complete. Corrected-head required public replay also
passed before merge. The [completed artifact audit](audit/2026-12-14/em64-ciu-corrected-public-followup.md)
verifies the original Wasm ZIP, 165 package entries and 693 native fixtures.
Node and each browser passed 448 executions, 233 EM24 refusals and five controls.
The audit confirmed all 936 fatal core bodies before omitting their payloads
from the retained reports.
This increment does not qualify a new complete SDK release candidate.

## Remaining work

Default C `long long` admission, integer/floating conversions, formatting
and exact serialization remain separate
[P0-5 tasks](../PLAN.md#p0-5-finish-exact-signedunsigned-64-bit-values-w64-1).
Wide-address models and compact-runner admission are also separate. The
[i51 and Z80 raw-CIU discrepancies](EM64-MIXED-CONVERSIONS-PLAN.md#separate-backend-discrepancies)
need target-specific qualification; this change preserves the full
interpreter's established raw widening policy.
