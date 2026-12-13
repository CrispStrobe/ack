# CIU hosted qualification and integration

The implementation merged as [PR #363](https://github.com/CrispStrobe/ack/pull/363)
at `fb95991ad29a27a04963dd05387fed8553d78a9a` on 13 December 2026.
Corrected reviewed head: `4160067e1ef91a4ac9ec4321be9442f726d28228`.
Complete tree: `77f1ebda503fad758524517b3ae6d1dc62be57f1`.
Base: `580c12f6fc27245fa4393e144a564e10ad2806f0`.
The PR's synthetic checkout `fb7a5f94f86976a68714fc38e190a2bc10a9cb09`
has exactly the reviewed tree and those two parents.
The [integration receipt](em64-ciu-integration.json) independently verifies
the actual merge's identical tree and expected parents. The companion
documentation PR was retargeted to `main` before the implementation merged.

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

## Completed corrected-source qualification

| Required gate | Exact run | Retained result |
| --- | --- | --- |
| Push-event C/C++ CI | [49161746714](https://github.com/CrispStrobe/ack/actions/runs/49161746714) | All 126 Linux steps passed |
| Native long32 and long64 | [49161755587](https://github.com/CrispStrobe/ack/actions/runs/49161755587) | Both 23-step jobs passed; original artifacts independently audited |
| Pinned public Node and three browsers | [49161755702](https://github.com/CrispStrobe/ack/actions/runs/49161755702) | All 12 required exact64 steps passed before merge |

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

The [public gate receipt](em64-ciu-corrected-public-gates.json) freezes the
first successful required-step checkpoint at 21:28:57 UTC, before the merge
at 21:29:46 UTC. It covers rotations, values, unsigned arithmetic, CUU, CII,
CUI, CIU, signed right shift, signed multiplication, signed left shift,
division and remainder. The broader workflow was still running and its
original public artifact had not been uploaded at that checkpoint.

The historical receipt is byte-identical to its staged Git blob
`432c484f4f5fcf7ff20b72bc3684cc5d38c2ee16`. Its original compressed API
snapshot was lost when the workspace disconnected. The filename and hashes
in that receipt describe the historical capture. A later independent
[GitHub job snapshot](em64-ciu-corrected-public-jobs.json) reproduces all
12 step records including timestamps. The [checkout metadata](em64-ciu-corrected-public-checkout.json)
binds the synthetic checkout and reviewed head to the same tree.

## Public artifact follow-up

Audit the original corrected public ZIP after upload, checking its source,
package, all 693 fixture sets and every per-engine result. Keep EM22/44
execution separate from explicit EM24 refusal: the expected CIU contract is
448 executions and 233 refusals per engine, with five controls. The
[reproduction instructions](em64-ciu-public-reproduction.md) specify the
retained inputs and [verifier](verify-em64-ciu-corrected-public.py).
The hosted steps alone do not establish an independent artifact audit.

## Companion baseline qualification

The measured [i51 baseline refresh](em64-ciu-i51-refresh.json) is in companion
[#364](https://github.com/CrispStrobe/ack/pull/364). Its data-bearing commit
`1a9231a2e9c0bbc95e698d4b4d1e68de7ea50e1f` passed all 126 Linux steps of
[full push 49165769980](https://github.com/CrispStrobe/ack/actions/runs/49165769980)
and the [independent original i51 audit](em64-ciu-i51-integration.json).
Artifact `16698772103` reproduces all 71 sweep cases and 62 normalized
language measurements against the implementation run and the refreshed
baseline. The sweep bytes match; only the language report's source revision
differs. All 82 language cells, including 20 negative controls, match. The
normal gate reports no differences and parity regeneration is byte-identical.

The [original API metadata](em64-ciu-i51-integration-github.json) remains
available. The second extracted inputs were lost after verification; the
audit explains how to reproduce both recorded digests from the retained
first-run inputs. Documentation-only receipt updates do not replace either
qualified source head or require another product build.

Preserve original reports, but omit all native and embedded core/environment
payloads from published copies, with hashes and transformation receipts when
redaction is necessary. Do not publish temporary signed download URLs.
The later CIF/CUF task and a new SDK release candidate remain separate.
