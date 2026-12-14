# Original CFF public artifact audit

[Wasm run 49211987159](https://github.com/CrispStrobe/ack/actions/runs/49211987159)
and [job 151393589952](https://github.com/CrispStrobe/ack/actions/runs/49211987159/job/151393589952)
completed successfully. The [original API metadata](em-cff-public-metadata.json.gz)
retains the complete final run, job, artifact and separately fetched PR
objects. All 14 required exact64 steps agree with the unchanged
[pre-merge gate receipt](em-cff-public-gates.json).

## Original bytes and source identity

The [full audit](em-cff-public.json) verifies artifact **16721120220**,
**256,326,680 bytes**, with SHA-256
`1ac2e1175ef2aaacc6acb6b4724ec5fe6087304e0a8596a040db9326a591f00b`.
The [verifier](verify-em-cff-public.py) reads the original ZIP directly,
checks the [native receipt](em-cff-native.json), and writes only safe ledgers.
The [reproduction procedure](em-cff-public-replay.md) documents both original
and retained verification.

Reviewed head `58095793a2a3d509ef2c5ce62856271aee976450`, synthetic PR
checkout `228d70af2ee8cc24499c3f3de49a5ab047d9ecf2` and merge
`da9a666d4a81dc868d4f1dfc570b9dd976a41554` have complete tree
`7ccc7d10409f4d266a79a97a4eada37df435f236`. The verifier reconstructs
all 11,054 source entries from Git, checks all 165 packaged payloads,
verifies that both distributed package names contain identical bytes,
and checks each browser's 826 package, image and harness input hashes.

All 816 native fixtures and runtime contracts match both qualified native
host widths and the independent local replay. The verifier rechecks 2,988
source, original encoded input, optimized compact and executable files,
7,332 exact-rational oracle rows, 48 oracle profiles and 22 literal anchors.
The original compact inputs agree with both native host profiles.

## Per-engine outcomes

| Engine | EM22/44 executions | EM24 refusals | Controls | Cores with mask 0 | Cores with mask 1024 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Node 22.16.0 | 544 | 272 | 5 | 258 | 24 |
| Chromium 151.0.7922.34 | 544 | 272 | 5 | 258 | 24 |
| Firefox 153.0 | 544 | 272 | 5 | 258 | 24 |
| WebKit 26.5 | 544 | 272 | 5 | 258 | 24 |

All **2,176 executions**, **1,088 explicit EM24 refusals** and **20 controls**
pass. The original core reader independently verifies **1,128 core results**,
including image text and exact ignore masks. Checks also cover **1,056
stack depths**, **96 function-result register states**, **120 function-result
warning contracts** and **96 floating-shadow warning contracts**. Browser
records verify the public worker, responsive main-thread timers,
Playwright 1.62.0, zero page errors and zero external requests.

These are checks of the original recorded executions and package. This
audit session does not rerun the browser suites. Native EM24 execution
and public EM24 refusal remain separate verified contracts.

## Preserving original provenance

The completed run API returns `pull_requests: []`. The original verifier
correctly refused that metadata with `repository or PR source binding`.
The run object is retained unchanged. A narrowly scoped verifier extension
uses the complete original PR response to bind #368's exact head, branch,
repository IDs and merged state; it also checks both Git parent sets and
the merge tree. A nonempty run association that does not identify #368
still fails.

The [provenance receipt](em-cff-public-provenance.json) reproduces the
original failure using the original verifier function from `022249aa`.
It then validates the actual supplemental evidence and rejects 12
deliberately altered metadata cases: missing PR, wrong number, URL, head,
repository, branch, parent, merge state or merge parents, and conflicting
run association. Run the [provenance replay](verify-em-cff-public-provenance.py)
to repeat those controls. Package, numeric, warning and core acceptance
requirements are unchanged.

## Retention and replay

The [safe ledger](em-cff-public-ledger.json.gz) retains hashes and lengths
of the audited inputs, exact runtime contracts, tool identities, per-engine
checked values and core lengths/hashes. It omits all core bodies and raw
diagnostic bytes: 1,128 distinct CFF core results, their 2,256 duplicate
embedded occurrences and 269 standalone dumps from other suites are
accounted for. The original local ZIP was removed only after the original
audit and safe-ledger verification succeeded.

The [retained verification](em-cff-public-retained.json) can be replayed
from the repository root:

```sh
python3 -B doc/audit/2026-12-14/verify-em-cff-public.py \
  doc/audit/2026-12-14 --verify-retained
python3 -B doc/audit/2026-12-14/verify-em-cff-public-provenance.py
```

This verifies the safe result fields, checked expectations, workflow and
source identities, aggregate counts and verifier hashes. It does not
recheck omitted original ZIP, diagnostic or core bytes. Those require
downloading the original artifact and following the full procedure.
The [retention manifest](em-cff-public-manifest.json) binds the retained files.

This completes the public-artifact follow-up for
[#368](https://github.com/CrispStrobe/ack/pull/368). Later revisions and the
next complete SDK release require their own qualification.
