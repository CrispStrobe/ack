# SDK artifact provenance across workflow retries

The [download verifier](../scripts/verify-sdk-artifact-downloads.py) checks
the seven SDK rehearsal downloads against explicit GitHub artifact IDs.
It accepts the duplicate artifact names that a workflow retry can produce,
while retaining every original artifact and job record. The original
[13 December verifier](audit/2026-12-13/verify-sdk-artifact-downloads.py)
remains unchanged for its historical unique-name inputs.

A passing download receipt establishes source/run identity, original upload
lineage and byte-for-byte agreement between each selected ZIP and its
extracted tree. Complete staging and successful workflow gates are also
required. The separate [semantic rehearsal audit](audit/2026-12-13/verify-sdk-rehearsal.py)
still checks package manifests, source trees, installed contents, relocation,
target results and runtime observations. Both verifications are required;
the new receipt explicitly leaves package execution unqualified.

## Retained inputs

Obtain the original API records from the intended repository and retain
the complete listings. The verifier checks their consistency; it cannot
independently authenticate records supplied on disk.

| Input | Content |
| --- | --- |
| `github-artifacts-original.json` | Complete original artifact array, or a complete API object with `total_count` and `artifacts`. Keep duplicate names and unselected records. |
| `github-jobs-original.json` | Complete original job array from `filter=all`, or a complete API object with `total_count` and `jobs`. Keep failed attempts and GitHub's carried-forward records. |
| `github-attempts-original.json` | Original workflow objects for every attempt, numbered `1` through the selected current attempt. |
| `github-metadata.json` | Original current workflow object, unchanged canonical latest jobs, and the seven normalized selected artifact records. |
| `source-ci.json` | Selected exact-source full push C/C++ CI workflow. |
| `source-ci-original.json` | Historical schema-version-1 wrapper with that same original workflow object and its original jobs. |
| `artifact-selection.json` | Explicit source/run identity and one artifact ID, original producer job ID and upload-step number for each of the seven stems below. |

When a listing spans pages, preserve all original records in the combined
array. A response object whose `total_count` exceeds its array length is
incomplete and is refused. Do not remove earlier failed attempts, choose an
earlier successful job in place of a failed latest job, or rename an
upstream artifact to make its name unique.

The selection file has schema `ack-sdk-artifact-selection/1`, the full
40-character `revision`, integer `workflowRunId`, and an `artifacts` object.
Its keys are exactly the seven stems below. Each value has exactly three
positive integer fields: `artifactId`, `jobId` and `stepNumber`. Copy these
values from the retained original records. An artifact name alone does not
select a download.

| Stem | Producing job | Upload step |
| --- | --- | --- |
| `staged` | `stage` | The pinned `actions/upload-artifact` step |
| `linux-check` | `build-linux` | Upload package qualification diagnostics |
| `arm64-check` | `build-macos (arm64)` | Upload macOS package qualification diagnostics |
| `x86_64-check` | `build-macos (x86_64)` | Upload macOS package qualification diagnostics |
| `targets-linux` | `targets / linux-targets` | Preserve the target matrix receipt |
| `targets-macos` | `targets / macos-targets` | Preserve the target matrix receipt |
| `targets-windows` | `targets / windows-targets` | Preserve the target matrix receipt |

Keep the existing normalized `staged-artifact.json`, `linux-check-artifact.json`,
`arm64-check-artifact.json`, `x86_64-check-artifact.json` and three-record
`target-artifacts.json`. Each normalized record contains `stem`, local
`name` (`<stem>.zip`), `upstreamName`, `revision`, `workflowRunId`, `id`,
`bytes` and `sha256`. These must agree with the explicit selection, raw API
identity, ZIP size and SHA-256. Keep each extracted tree beside its ZIP
under `<stem>/`; the verifier does not extract files.

## Retry and acceptance rules

The selected producer must be its original assigned execution, with the
artifact's creation time inside the successful upload step. A later
effective job may carry that execution forward, but its source, assigned
runner, timestamps, labels, steps and result must match exactly. The retained
real retry shows GitHub changing an absent runner-group ID from `0` to
`null`; only that empty-group difference is accepted, with both raw values
preserved. Positive runner-group IDs still have to match. The report records
the original and effective IDs and attempts separately. A carried-forward
result is not a new execution. A successful old stage cannot replace a
different final stage.

The current rehearsal and the exact-source full push gate must succeed.
The ten successful package/staging/target jobs required by the historical
semantic audit remain mandatory. All seven artifact selections must be
present. Staging must have the same 19-payload checksum inventory and an
empty `missing.md`. Duplicate IDs, wrong source/run, expired selections,
incomplete histories, changed downloads and extracted-tree differences
are refused.

Run the new verifier first, then the unchanged semantic audit using a
fresh work directory prepared with the actual selected downloads:

```sh
python3 scripts/verify-sdk-artifact-downloads.py \
  --work "$REHEARSAL_WORK" --revision "$REHEARSAL_REVISION" \
  --run-id "$REHEARSAL_RUN_ID"

python3 doc/audit/2026-12-13/verify-sdk-rehearsal.py \
  --repo "$ACK_REPO" --work "$REHEARSAL_WORK" \
  --revision "$REHEARSAL_REVISION" --basename release-rehearsal-complete
```

Use ordinary Python without optimization for the historical semantic
audit, whose acceptance checks use assertions. Its existing source
reachability and package requirements remain in effect. The new download
verifier uses explicit exceptions for its checks and atomically replaces
its own `reports/sdk-artifact-downloads-retry.json` with `running`, `failed`
or `passed` status. A failed rerun cannot leave its previous passed receipt
as the result of that invocation.

## Current candidate and regression scope

Candidate `891e676b8a97a133aae49a0d0fa030cb2c0bb7a4` retains its existing
[two-attempt blocked closeout](audit/2026-12-14/rc1-891e676b-packages/reports/blocked-closeout.json).
Both historical staged uploads omit arm64 and contain only 16 payloads.
[Attempt 6](audit/2026-12-17/rc1-attempt6-stage.json) supplied the three
arm64 payloads at the same frozen revision. The retry-aware verifier then
passed for all seven original downloads, and the unchanged Linux semantic
audit passed on the actual 19-payload stage. The maintainer approved mutable
RC1 publication with all required tag-build gates green. Optional tag-build
assets can be backfilled when runners become available.

[ACK v0.1.0-rc.1](https://github.com/CrispStrobe/ack/releases/tag/v0.1.0-rc.1) is a mutable prerelease
from that candidate. The [publication audit](audit/2026-12-17/rc1-publication.json)
binds the remote tag, successful tag workflow, original stage and six original
stage inputs to all 20 published downloads. Linux and arm64 runtime replays
matched the corresponding public package hashes. There are no optional assets
to backfill for RC1.

The [offline regression](../scripts/test-sdk-artifact-downloads.py) exercises
synthetic successful retries and uses the retained real failed attempts
to check duplicate selection and refusal boundaries. These fixture tests
qualify the verifier's behavior; they do not supply a successful current
SDK rehearsal. The full push C/C++ CI workflow runs the regression before
building the compiler.

[PR #377](https://github.com/CrispStrobe/ack/pull/377) is integrated at
`1848702f` after all 127 full push steps on reviewed source `56666d47`.
The [28-case preflight](audit/2026-12-14/sdk-retry-artifact-regression.json)
and [integration record](audit/2026-12-14/sdk-retry-artifact-integration/integration.json)
retain source identities, successful gates, original-record selections and
refusals. The combined merge preserves the reviewed implementation and
historical verifier bytes, and its local 28-case regression also passes.
