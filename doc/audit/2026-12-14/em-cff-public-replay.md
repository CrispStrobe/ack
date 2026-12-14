# Verifying the original CFF public artifact

## Current status and source identity

**The original public artifact audit is complete.** The
[completion record](em-cff-public-followup.md) and [full receipt](em-cff-public.json)
verify the original ZIP, package inventory and all four engine ledgers.
The unchanged [required-gate receipt](em-cff-public-gates.json) records all
14 exact64 steps at their earlier completion. The broader workflow has now
also completed successfully; its final original API objects are retained in
[the metadata](em-cff-public-metadata.json.gz).

The audited [Wasm run 49211987159](https://github.com/CrispStrobe/ack/actions/runs/49211987159)
and [job 151393589952](https://github.com/CrispStrobe/ack/actions/runs/49211987159/job/151393589952)
are the original artifact source. The duplicate
[run 49211987370](https://github.com/CrispStrobe/ack/actions/runs/49211987370)
has the same reviewed head but is not substituted in this audit. Use a
separate directory and its own complete metadata if auditing the duplicate.
The wider workflow conclusion is
recorded independently from the 14 required steps.

| Identity | Exact value |
| --- | --- |
| Repository and pull request | `CrispStrobe/ack`, [#368](https://github.com/CrispStrobe/ack/pull/368) |
| Reviewed head | `58095793a2a3d509ef2c5ce62856271aee976450` |
| Synthetic PR checkout recorded by CI | `228d70af2ee8cc24499c3f3de49a5ab047d9ecf2` |
| Complete Git tree of both revisions and the merge | `7ccc7d10409f4d266a79a97a4eada37df435f236` |
| Merged revision used to verify the separate PR metadata | `da9a666d4a81dc868d4f1dfc570b9dd976a41554` |
| Canonical source-inventory SHA-256 | `1c41fbb2bdbb0140686033fc0838e618dc885fdb7ac0428ff0fc67d30b709acb` |
| Source files | 11,054 |

The artifact audit must confirm its own checkout from its artifact name,
native report, package manifest and build receipt. A matching branch name
or source-file subset is insufficient. The verifier checks complete Git
trees and that the reviewed head is a parent of the synthetic checkout.

## Capture the original inputs

Use Python 3.11 or newer from the repository root of an ACK checkout
containing all three Git revisions above. The adjacent
[native verifier](verify-em-cff-native.py) and the historical
[core verifier](../2026-12-13/verify-em64-ciu-corrected-public.py) are required.
The latter must match its blob in the reviewed head. This audit reads
evidence and Git objects; it performs no compiler build or fixture execution.

Set `work` to a fresh directory outside the checkout. Save the exact original
Actions artifact named
`ack-wasm-targets-228d70af2ee8cc24499c3f3de49a5ab047d9ecf2` as
`$work/public.zip`. Its original metadata records artifact ID **16721120220**,
byte length **256,326,680** and SHA-256
`1ac2e1175ef2aaacc6acb6b4724ec5fe6087304e0a8596a040db9326a591f00b`.
Do not substitute a locally repackaged ZIP. The original contains interpreter
core bodies; the verifier reads it directly without extracting them.

Fetch the following public GitHub API resources for the **same** run:

```text
GET /repos/CrispStrobe/ack/actions/runs/49211987159
GET /repos/CrispStrobe/ack/actions/runs/49211987159/jobs
GET /repos/CrispStrobe/ack/actions/runs/49211987159/artifacts
GET /repos/CrispStrobe/ack/actions/artifacts/{artifact_id}/zip
GET /repos/CrispStrobe/ack/pulls/368
```

Save `metadata.json` in `$work` with the following schema. Preserve the
original API objects rather than recreating selected fields. The small
required-gate receipt is not a substitute for those complete objects.

| Key | Required value |
| --- | --- |
| `head` | Reviewed head above |
| `tree` | Complete tree above |
| `checkout` | Actual synthetic checkout named by the selected artifact |
| `runId` | Integer run ID, normally `49211987159` |
| `run` | Complete workflow-run object, including `id`, `head_sha`, `head_commit`, `event`, `path`, `repository`, `head_repository`, `pull_requests`, `run_attempt` and `conclusion` |
| `job` | Complete `multi-language-cpm` item from `jobs[]`, including `id`, `run_id`, `conclusion` and every `steps[]` entry |
| `artifact` | Complete matching item from `artifacts[]`, including `id`, `name`, `digest`, `size_in_bytes` and `workflow_run` |
| `pullRequest` | Complete separately fetched PR object, required when the original run has an empty `pull_requests` list |

Do not combine the job from one run with the identically named artifact
from the other. If the captured metadata has missing source or PR binding,
resolve it from original GitHub evidence before proceeding; do not fill in
fields with inferred values. The final API run object actually has
`pull_requests: []`; it is preserved exactly. The verifier accepts a separate
original PR object only for that empty association, checking its number, URL,
head, branch, both repositories and merge state, plus the exact parent sets
of both the synthetic checkout and the merged Git revision. A nonempty
association that does not identify #368 is rejected. The [provenance replay](verify-em-cff-public-provenance.py)
reproduces the original verifier's refusal and rejects 12 independent
metadata mutations. It uses original verifier revision `022249aa17c9691fcf70540f465122c5e3ad2e1b`.

## Audit the original ZIP

From the repository root, with `work` already set:

```sh
audit=doc/audit/2026-12-14
python3 -B "$audit/verify-em-cff-public.py" "$work" \
  --native-receipt "$audit/em-cff-native.json"
```

The optional native receipt binds the original long32 and long64 audits to
the public native build. Its `candidateFixturesSha256`,
`runtimeContractsSha256`, `oraclesSha256` and `oracleAnchorsSha256` fields
must match the frozen candidate digests. Both profiles'
`candidateEncodedInputsSha256` must match the public native report,
including the original compact inputs to optimized fixtures. Predecessor
observations remain in the native receipt; only current candidate records
are compared with the public suite.

The original audit checks:

- GitHub run, job and artifact identity; original ZIP digest and length;
  exact source inventory; and all 14 source-defined replay step outcomes.
- The complete nested package inventory, every manifest size and hash,
  identical distributed package names, extracted package bytes, build
  receipt, compiler identity and source-bound JavaScript wrappers.
- All current native source, original encoded input, optimized compact and
  executable fixture bytes, independent rational oracles and runtime
  contracts, using the native verifier with `baseline=False`.
- Exact runner payloads and harness input hashes; every Node and browser
  record; the raw/embedded report copies; browser worker isolation and
  responsiveness observations; and all five runner controls.
- Explicit public EM24 refusal with `UNSUPPORTED_OPTION`; expected bytes,
  status, trap diagnostics, `expectFraWarning` and `expectFloatWarning` for
  executed EM22/EM44 cases; and original returned core headers, lengths,
  text/image identity, ignore masks, stack depth and FRA registers.

The completed original audit independently verifies these acceptance counts:

| Per-engine contract | Verified count |
| --- | ---: |
| Executed EM22/EM44 cases | 544 |
| Explicit EM24 refusals | 272 |
| Returned cores to check | 282 |
| Cores with ignore mask 0 / 1024 | 258 / 24 |
| FRA-warning contracts | 30 |
| Floating-shadow-warning contracts | 24 |
| Stack-depth contracts | 264 |
| FRA-register contracts | 24 |
| Runner controls | 5 |

The four engines are Node, Chromium, Firefox and WebKit. The native
acceptance set contains 816 current cases across all three models. EM24
execution belongs to the native audit; its public contract is refusal.

## Retain and replay the safe ledger

A successful original audit writes `em-cff-public.json` and
`em-cff-public-ledger.json.gz` under `$work`. It retains public API metadata,
input hashes, runtime contracts, tool identities, numeric observations,
warning flags and output/core digests. It omits raw diagnostic bytes,
embedded core bodies and any standalone native core bodies. It explicitly
records the expected 1,128 distinct engine core results and 2,256 duplicate
core occurrences omitted from the original reports. Standalone dumps from
other suites are catalogued by size and digest only.

Review the original audit output before removing the original ZIP. To
repeat the original audit and remove only the owned `$work/public.zip`
after its safe ledger passes verification:

```sh
python3 -B "$audit/verify-em-cff-public.py" "$work" \
  --native-receipt "$audit/em-cff-native.json" \
  --remove-original-after-retention
python3 -B "$audit/verify-em-cff-public.py" "$work" --verify-retained
```

The second command writes `em-cff-public-retained.json`. Run it after
removal so its receipt digest includes `localOriginalZipRemoved: true`.
Retain the original `metadata.json`, the two audit outputs and this retained
verification receipt. The committed copy compresses the metadata as
`em-cff-public-metadata.json.gz`. Commit only these safe evidence files and
a digest manifest; never commit the original ZIP or core bodies.

The committed safe ledger can be checked directly from the repository root:

```sh
python3 -B doc/audit/2026-12-14/verify-em-cff-public.py \
  doc/audit/2026-12-14 --verify-retained
python3 -B doc/audit/2026-12-14/verify-em-cff-public-provenance.py
```

Retained verification enforces the exact top-level ledger and omission
schemas, exact per-engine row fields, source/metadata identities, runtime
contracts, checked numerical values, warning flags and aggregate counts.
It checks the hashes of all three verifier files. It does **not** re-read
the omitted original ZIP, package contents, diagnostics or core bodies, and
does not run the browser or interpreter again. Repeating those checks
requires downloading the original artifact and rerunning the original
audit. Preserve the distinction in any later completion record.
