# Integrated main d2da1324: qualification still open

PR #121 merged at `d2da1324bdf929dd35e86f4195ad20beeaf6c145` after all seven
applicable candidate jobs passed. Its complete Git tree is
`31c00ba989fa2047a400f3ed568d51a9216e86bf`, identical to candidate `4824d11e`.
The [integration receipt](initial-integration.json) and
[candidate final checks](../candidate-4824d11e/final-ci.json) preserve that proof.

At **2026-12-02 18:53:22 UTC**, direct commit checks and workflow-run APIs returned
zero runs for this main revision. The local execution environment is also
unavailable. [interruption-status.json](interruption-status.json) records the
exact observation and official GitHub incident context. No new main CI,
artifact, package comparison or release result is claimed.

`default` remains at `4ce1a9b19285771b14a86b104b3f97285de3052d`.
Documentation PR #123 targets main and remains a draft. Its changes are
restricted to `PLAN.md`, `README.md` and `doc/**`.

## Preserved preparation

- [Linux audit](native-linux/README.md): parameterized helper, identity inputs
  and completed wrong-source rejection; positive replay and main audit pending.
- [Windows audit](native-windows/README.md): reconstructed helper and source
  identity; replay controls and main audit pending.
- [Brickwright release](brickwright-release/README.md): recovery procedure using
  committed helpers. Two unfinished convenience helper drafts were not recovered;
  no completed evidence depends on them and no control result is inferred.
- [Helper review](prepared-helper-review.json): Linux checksum completeness and
  externally checked job provenance require attention before main qualification.

## Resume without duplicating work

1. Re-read `PLAN.md`, current refs and recent PRs/branches. Preserve separate
   draft #122. If main changed, inspect that delta before applying these results.
2. Inspect actual runs for `d2da1324`, including unfiltered recent runs and direct
   checks. The expected main push has six workflows and nine active jobs: Linux,
   numerical, two consumers, full WASM, generic package source/Windows, and
   Brickwright package/publish. Check actual identities, outcomes and intentional
   skips. Do not duplicate a delayed original event or job.
3. Complete prepared helper replays and the recorded review fixes, then audit
   actual main Linux/Windows artifacts against independently fetched metadata.
   Preserve successful job/checkout evidence separately from byte audits.
4. Download the broad main WASM artifact, verify its API digest/size, and run
   `../verify_artifact.py` with all five identity overrides: exact main revision,
   actual artifact SHA-256, byte count, artifact ID and run ID. Candidate artifact
   identities remain in its [own audit](../candidate-4824d11e/wasm/README.md).
5. Compare independently audited candidate/main packages with
   `../compare-packages.py`. Separately audit the smaller Brickwright artifact
   and public prerelease identity; the full WASM verifier cannot accept its
   four-file artifact directly.
6. After all gates and audits pass, close PR #123's delivery record, verify all
   implementation entries are unchanged, and merge the documentation-only
   closeout with an explicit `[skip ci]` marker. Keep package provenance bound
   to the implementation revision actually built.
7. Recheck both remote refs and ancestry, then fast-forward `default` to the
   verified delivered main with an expected-head guard and `force: false`.
   Do not rewrite or delete evidence branches.

No completion of steps 2–7 is implied by this preparation.
