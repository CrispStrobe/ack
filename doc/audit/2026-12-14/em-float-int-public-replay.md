# Verifying the original CFI/CFU public artifact

**The original-artifact audit is complete.** The
[completion record](em-float-int-public-followup.md) and
[full receipt](em-float-int-public.json) verify the original ZIP, package,
four engine reports and returned core bytes. The broader workflow also
completed successfully. Its [final original API metadata](em-float-int-public-metadata.json.gz)
is retained separately from the unchanged, earlier required-step receipt.

This procedure audits the original Actions artifact for ACK
[#371](https://github.com/CrispStrobe/ack/pull/371). The reviewed head is
`5438a910a1ca77b0804aff93deb82351a95cc7e6`, with complete tree
`0b593fd567e4838c912b55fb74fe3bb1d698533d`. Its clean source inventory has
SHA-256 `4aadb5bae52691a97d5da90e771ce40d42c32ef83e1cb7c83973fdc933fb9a03`.
The actual synthetic checkout is `11b85a9e9ca101764b24e9c26758e5431453287d`.
The artifact name, package manifest and native report all identify it; the
verifier checks its complete tree and parent against the reviewed source.

The primary source is
[Wasm run 49227404325](https://github.com/CrispStrobe/ack/actions/runs/49227404325),
job [151442999438](https://github.com/CrispStrobe/ack/actions/runs/49227404325/job/151442999438).
The duplicate run `49227404698` has separate metadata and artifacts; do not
combine its inputs with the primary run. The required-step receipt records
the source-bound gate outcomes separately from this later artifact audit.

## Original inputs

Fetch the complete GitHub workflow-run object, its `multi-language-cpm` job
with every step, the matching `ack-wasm-targets-<checkout>` artifact object,
and the complete PR object. The workflow path must be
`.github/workflows/wasm.yml` and the run's reviewed head must match above.
Save their original objects without synthesizing absent fields:

```json
{
  "head": "5438a910a1ca77b0804aff93deb82351a95cc7e6",
  "tree": "0b593fd567e4838c912b55fb74fe3bb1d698533d",
  "checkout": "actual checkout from the original artifact name",
  "runId": "integer run ID",
  "run": "complete workflow-run object",
  "job": "complete matching multi-language-cpm job object",
  "artifact": "complete matching original artifact object",
  "pullRequest": "complete separately fetched PR object"
}
```

The descriptive strings stand for actual values or objects, not literal
input values. Save this as `metadata.json` in a fresh directory outside the
source checkout. Download the original artifact ZIP as `public.zip` from
that artifact's authenticated GitHub Actions endpoint, following its download
redirect. Its artifact ID is **16728137328**, byte length **267,074,277**,
and SHA-256
`0ed7bf643e09dbbabc016df58714f559e8d2255c026a9762014282c88df1266d`.
A recreated ZIP cannot substitute for the original digest. The archive is
read directly; no core body needs to be extracted into the working directory.

The final run object has `pull_requests: []`. Preserve that original field.
The unchanged verifier uses the complete separately fetched #371 object to
bind the reviewed head, branch, repository IDs and merge state, both Git
parent sets and the exact merge tree. A conflicting nonempty association is
rejected. The [control replay](verify-em-float-int-public-controls.py) verifies
the actual metadata and exercises deliberate provenance/result mutations.

The verifier requires the reviewed head, the actual synthetic checkout and,
if GitHub omits the merged PR association, the merged commit in the local
Git object database. Run it from the ACK repository root with Python 3.11
or newer. Place `verify-em-float-int-native.py` next to the public verifier;
the historical `doc/audit/2026-12-13/verify-em64-ciu-corrected-public.py`
must match its original blob in the reviewed head.

```sh
python3 -B "$audit/verify-em-float-int-public.py" "$work" \
  --native-receipt "$audit/em-float-int-native.json"
```

`audit` is the directory containing the verifier files and native receipt;
`work` contains the original `metadata.json` and `public.zip`. The public
verifier checks all fifteen source-defined exact64 replay steps separately
from the broader job and workflow conclusions.

## What the original audit checks

The archive digest and size must match the original service metadata. The
complete source tree, canonical inventory, package manifest, nested package
inventory, build receipt and every package member must agree. Current
native fixture sources, original compact inputs, optimized compacts,
executables, exact rational oracles and runtime contracts must match both
independent native profiles and the clean component reference.

The completed audit checked every Node, Chromium, Firefox and WebKit case
against its exact contract. Each engine passed 777 EM22/44 executions,
414 explicit EM24 refusals and five controls. Original returned
core bytes must be checked for length,
image/text identity, register bounds, ignore masks, FRA and stack contracts.
Per engine, that inventory includes 348 cores, with 318 at mask zero and 30 at
mask 1024; 342 explicit stack-depth and 18 FRA-register expectations;
30 FRA-warning and 48 floating-shadow-warning expectations. Browser worker
isolation, responsiveness and complete input asset hashes are also required.

## Safe retention

The successful original audit writes `em-float-int-public.json` and
`em-float-int-public-ledger.json.gz`. The ledger retains complete original
metadata, input hashes, runtime contracts, numeric observations and
output/core digests. It omits core bodies and raw diagnostic bytes. The
verified 1,392 distinct engine core results occur twice in the original
host reports; retention omits all 2,784 embedded occurrences. The 269 standalone
dumps belonging to other suites are catalogued by their size and digest only.

After the original audit has succeeded and its ledger verifies:

```sh
python3 -B "$audit/verify-em-float-int-public.py" "$work" \
  --native-receipt "$audit/em-float-int-native.json" \
  --remove-original-after-retention
python3 -B "$audit/verify-em-float-int-public.py" "$work" --verify-retained
```

The final command writes `em-float-int-public-retained.json`. Retain the
metadata, receipt, safe ledger, retained verification and exact verifier
files. Retained-only verification checks their schemas, hashes, source and
workflow identities, contracts and checked result fields. It does not
re-read the omitted ZIP, package files, diagnostics or core bodies, and it
does not execute the browser again. Those original checks require downloading
the original ZIP and repeating the original audit.

The committed safe evidence and independent refusal controls can be checked
directly from the repository root:

```sh
python3 -B doc/audit/2026-12-14/verify-em-float-int-public.py \
  doc/audit/2026-12-14 --verify-retained
python3 -B doc/audit/2026-12-14/verify-em-float-int-public-controls.py
```

The [control receipt](em-float-int-public-controls.json) records 15 deliberate
provenance/required-gate refusals and seven result/schema refusals. Result
controls recompute the mutated ledger's outer digest to exercise its semantic
checks. All mutations use temporary copies; the original API objects and
the committed ledger are preserved. The [retention manifest](em-float-int-public-manifest.json)
binds the safe evidence and these replay instructions.
