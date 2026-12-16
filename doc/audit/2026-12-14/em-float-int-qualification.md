# CFI/CFU qualification and integration

Status: **integrated**. PR [#371](https://github.com/CrispStrobe/ack/pull/371),
merge `2efed95d50ac7bdf12ee15db42d5a4dc0bab9bd4`; required public gate `success` in run
`49227404325`. Each result below retains its source, package and
execution scope; the integration record supplies the merge binding.

## Source binding

| Identity | Value |
| --- | --- |
| Reviewed implementation | `5438a910a1ca77b0804aff93deb82351a95cc7e6` |
| Reviewed complete tree | `0b593fd567e4838c912b55fb74fe3bb1d698533d` |
| PR base | `55ffff4382fd360ffcb7671588a6c13824911fa1` |
| Synthetic PR checkout | `11b85a9e9ca101764b24e9c26758e5431453287d` |
| Merge commit | `2efed95d50ac7bdf12ee15db42d5a4dc0bab9bd4` |
| Merge tree | `0b593fd567e4838c912b55fb74fe3bb1d698533d` |
| Source inventory | 11,085 entries; SHA-256 `4aadb5bae52691a97d5da90e771ce40d42c32ef83e1cb7c83973fdc933fb9a03` |

The [integration record](em-float-int-integration.json) binds these Git
identities and the original API metadata. The [operation guide](../../EM-FLOAT-INTEGER-CONVERSIONS.md)
defines widths, truncation, signed range checks, recovery and trap/stack
semantics. No new compact instruction or peephole fold is required.

## Qualification scopes

| Evidence | Actual outcome | Source or receipt |
| --- | --- | --- |
| Full push C/C++ CI | 126/126 successful steps, Linux job 151442909111 | [Run 49227376835](https://github.com/CrispStrobe/ack/actions/runs/49227376835) |
| Native long32 | 1,320 checks; 1,191 candidate images/contracts | [Native receipt](em-float-int-native.json), run 49227404352, job 151442999870 |
| Native long64 | 1,320 checks; 1,191 candidate images/contracts | [Native receipt](em-float-int-native.json), same run, job 151443000318 |
| Installed Linux SDK | Fresh 1,191-case replay, all 928 installed entries verified, 104-tool runtime receipt and original relocation checks | [Installed SDK receipt](em-float-int-installed-sdk.json) |
| Fresh installed C frontend | 126 actual compiles/executions: 96 ordinary, six wrong-byte controls exiting 41, 24 unmasked | [Frontend receipt](em-float-int-installed-sdk-retained.json) |
| Required public Node/Chromium/Firefox/WebKit gates | 15 required steps: success | [Run 49227404325](https://github.com/CrispStrobe/ack/actions/runs/49227404325), [step receipt](em-float-int-public-gates.json) |
| Original public artifact audit | Passed: original package, 3,108 EM22/44 executions, 1,656 EM24 refusals and 1,392 cores verified | [Full audit receipt](em-float-int-public.json) |
| Broader Wasm workflow | Success at 07:51:44 UTC; was still in progress at integration | [Final original metadata](em-float-int-public-metadata.json.gz) |

The duplicate native run `49227404926` also succeeded. The downloaded native
audit selects `49227404352` and does not substitute artifact bytes between
runs. Native EM22/24/44 execution, public EM22/44 execution and explicit
public EM24 refusal remain distinct.

### Native and installed artifact verification

The native audit verifies both original ZIP digests, the complete reviewed
source inventory, every candidate source/compact/image/output hash and all
1,191 runtime contracts. Both host dictionaries also agree with the fresh
installed-SDK replay. The verifier derives the accepted fixture inventory
and all mask, FRA, stack and warning expectations independently.

Its IEEE oracle uses `struct`/`as_integer_ratio` and unbounded integers,
independently of the regression generator's fraction construction. It checks
18,693 rows across 133 profiles and 52 literal anchors. Six deliberate
corruption controls reject incorrect bytes, range classifications, rational
values, masks, image bytes and fixture inventories.

The retained initializer-parser ELF bytes directly prove class 1 / i386 for
the long32 job and class 2 / x86-64 for long64, alongside the parser's actual
host-long reports. Native artifacts omit the `em_ass` and `em_int` binaries;
their ELF classes are qualified by the successful explicit assertions in
the source-bound workflow step. The installed-SDK audit separately verifies
its actual tool bytes. Do not describe the native artifact audit as direct
inspection of absent assembler/interpreter binaries.

The [native replay instructions](em-float-int-native-replay.md) and
[safe evidence archive](em-float-int-native-reports.tar.xz) preserve the
original reports and all selected fixture bytes. The archive's 8,740 entries
occupy 1,246,104 bytes with SHA-256
`b998d929fd40c6233c4b430e875b865d3be800351a913be8c137587350ad2818`.
Its [bundle receipt](em-float-int-native-bundle.json) records exclusions.
The 255 older-suite raw cores in each original native ZIP are omitted;
the CFI/CFU reports retain numeric contracts without core bodies.

### Predecessor and component scope

Native baseline `55b684ba37ca87bd9177c588c2a19c7ab48295f1`, tree
`d0766408d10ca0b7bc69152862f90a0021b9b1c1`, contributes 129 observations per
host. Its complete 9,746-entry inventory is independently verified. These
observations use defined old casts or diagnostic/refusal behavior only.

The [earlier 1,512-observation SDK probe](em64-float-integer-baseline.json)
instead uses the original CFF SDK at
`58095793a2a3d509ef2c5ce62856271aee976450`. The
[local component receipt](em-float-int-local.json) has its own sanitizer,
source and frontend history. It is not a native long32 run, a package build
or a browser execution. Its historical component C frontend records are
distinct from the 126 fresh installed-SDK controls above.

### Public evidence

The runtime contract requires 777 EM22/44 executions and 414 EM24 refusals
per engine. Exact masks, selected FRA/stack registers and warning expectations
must be checked against the same candidate images. Passing the 15 required
steps and auditing the original retained artifacts are recorded separately.

All 15 required public steps passed by 07:00:10 UTC on 14 December 2026.
The broader Wasm job and workflow completed successfully at 07:51:44 UTC.
All 15 earlier step objects agree exactly with the final job metadata;
the original in-progress snapshot and required-step receipt remain unchanged.

The [completed original-artifact audit](em-float-int-public-followup.md)
verified artifact `16728137328` against its 267,074,277-byte size and original
SHA-256, all 11,085 source entries, all 165 packaged payloads and 1,191 native
fixtures. Every engine's 777 executions, 414 refusals and five controls pass.
The 1,392 original returned cores satisfy their image, register, mask and
trap contracts, including 1,368 explicit stack depths and 72 FRA states.
All 120 FRA-warning and 192 floating-shadow-warning expectations agree.

The [safe ledger](em-float-int-public-ledger.json.gz) and
[retained verification](em-float-int-public-retained.json) omit core bodies
and raw diagnostic bytes. The [control replay](em-float-int-public-controls.json)
checks the actual retained evidence and rejects 22 deliberate provenance,
required-step, result and schema mutations. These checks audit the original
recorded executions; later sources and SDK packages have separate identities.

## Remaining work

P0-5 retains formatted I/O, exact serialization and small-target capacity
refusals, plus the complete language/target operation matrix. Default C
long-long admission, wide pointers, native target ABI changes and consumer
adoption retain their separate roadmap tasks.

The immutable `31da8062` SDK rehearsal predates six increments: #359, #361,
#363, #365, #368 and #371. The [current R-1 candidate](release-publication-891e676b.md)
is fixed at `891e676b` and includes all six with updated release notes. Its
source CI, fresh Linux SDK replay and fresh release-package Node replay
have passed. Its complete platform package rehearsal and download audit
remain open. All rehearsal branches remain fixed. A versioned SDK release
still requires the complete package qualification and a separate audit of
the newly built tag-based downloads.
