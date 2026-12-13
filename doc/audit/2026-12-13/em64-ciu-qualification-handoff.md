# CIU hosted qualification handoff

The implementation is published as [PR #363](https://github.com/CrispStrobe/ack/pull/363).
Corrected reviewed head: `4160067e1ef91a4ac9ec4321be9442f726d28228`.
Complete tree: `77f1ebda503fad758524517b3ae6d1dc62be57f1`.
Base: `580c12f6fc27245fa4393e144a564e10ad2806f0`.
The PR's synthetic checkout `fb7a5f94f86976a68714fc38e190a2bc10a9cb09`
has exactly the reviewed tree and those two parents.

The [corrected source inventory](em64-ciu-corrected-source-inventory.json.gz)
has 10,946 files and canonical SHA256
`e21405b83d33178eceef1c3cc86c956a13f72648b9a98652d574dbeb3b688d8e`.
The correction changes four files: CIU fixture metadata, the shared Python
and JavaScript public runners, and the test README. Runtime and optimizer
source bytes match the original implementation.

## Original head and observed public failure

Original head `4954b6e9e75c926e0171bda1f62464191952b622`, tree
`633ebf88ef589fd9399ad318b33b05b7d7647320`, remains separately qualified by
its [local preflight](em64-ciu-local.json), all 126 steps of
[full push 49155928194](https://github.com/CrispStrobe/ack/actions/runs/49155928194),
both [native host profiles](em64-ciu-initial-native.json), and the
[actual Linux SDK audit](em64-ciu-installed-sdk.json). Each native host
passed 768 checks, 693 images, 681 runtime contracts and 75 predecessor
controls. The installed replay passed 693 images and 12 C frontend controls.

The [original public gate receipt](em64-ciu-initial-public-gates.json)
records six completed exact64 steps before CIU failed. The
[original artifact audit](em64-ciu-original-public-failure.json) verifies
the ZIP, all 165 package entries, source identity and all 693 native image
sets. Node passed 430 cases, refused 233 EM24 images and failed 18 masked
malformed-width cases. Browser replay had not started. The cores correctly
retain mask 1024 while `EILLINS` remains unmaskable; the old shared validator
incorrectly required zero. All 234 actual public-model cores pass the new
exact-mask oracle and reject opposite expectations. This diagnoses the
original failure without qualifying a corrected-head public package.

## Corrected local verification

Every CIU runtime contract now records `expectIgnoreMask`. Shared runners
validate an integer from 0 to 65535, preserve omitted fields' default zero,
and compare the actual core field exactly. A fifth public negative control
rejects a core with a different mask.

The [native mask regression](em64-ciu-mask.json) passes all 693 unchanged
images and verifies 681 explicit contracts. All 339 actual native fatal
cores match: 312 zero and 27 mask 1024; all 339 wrong expectations reject.
The [focused oracle regression](em64-ciu-mask-oracle-regression.json) passes
26 JavaScript observations, 13 Python schema cases and all five controls
using explicitly native outputs. The dirty local source metadata is retained
unchanged and matches the corrected published inventory.

## Fresh hosted gates

| Required gate | Exact run | Retained result |
| --- | --- | --- |
| Push-event C/C++ CI | [49161746714](https://github.com/CrispStrobe/ack/actions/runs/49161746714) | All 126 Linux steps passed |
| Native long32 and long64 | [49161755587](https://github.com/CrispStrobe/ack/actions/runs/49161755587) | Both 23-step jobs passed; original artifacts independently audited |
| Pinned public Node and three browsers | [49161755702](https://github.com/CrispStrobe/ack/actions/runs/49161755702) | Pending |

The [corrected native audit](em64-ciu-corrected-native.json) verifies the
original ZIP identities, actual host ABI evidence, source inventory and every
retained fixture. Both profiles have 768 checks, 693 identical images and
681 identical explicit-mask contracts. The [provenance](em64-ciu-corrected-native-provenance.json)
and [safe bundle](em64-ciu-corrected-native-reports.tar.xz) retain these results.

The [corrected installed SDK audit](em64-ciu-installed-corrected-sdk.json)
also passes: all original ZIP identities, 928 installed entries, source
inventory, runtime and relocation receipts, a fresh 693-image/681-contract
replay and all 12 C frontend controls. Its fixtures, oracles and contracts
match both corrected native artifacts exactly.

Keep the corrected source fixed while collecting results. Documentation-only
receipt updates do not replace the implementation head or require another
product build. Before merging, require the full push run and both native
profiles to pass, and all twelve public exact64 steps to complete successfully:
rotations, values, unsigned arithmetic, CUU, CII, CUI, CIU, signed right shift,
signed multiplication, signed left shift, division and remainder.

Download original native and Linux SDK artifacts; verify ZIP size/digest,
actual checkout, source inventory and tool identities. The fresh native
reports must retain all explicit mask contracts and agree across both host
ABIs. The installed package needs its own fresh replay and C frontend controls.
Keep public EM22/44 execution separate from EM24 refusal: the expected CIU
contract is 448 executions and 233 refusals per engine, with five controls.

Required step success and a complete public artifact audit remain distinct
evidence. If the broader Wasm job is still running, retain its state and carry
forward the original per-engine/package audit. Verify source, package, images
and every per-engine result before recording artifact-level success.

Preserve original reports, but omit all native and embedded core/environment
payloads from published copies, with hashes and transformation receipts when
redaction is necessary. Do not publish temporary signed download URLs.
Retarget the stacked documentation PR to main before merging the implementation.
Merge with the expected reviewed head, verify the integration tree, then update
PLAN, HISTORY, the operation guide and shared roadmap with observed results.
The later CIF/CUF task and a new SDK release candidate remain separate.
