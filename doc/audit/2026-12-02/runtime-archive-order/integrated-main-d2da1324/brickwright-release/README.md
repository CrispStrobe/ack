# Brickwright release audit recovery

## State at the environment interruption

PR #121 is merged as source commit `d2da1324bdf929dd35e86f4195ad20beeaf6c145` (M). Its complete Git tree is `31c00ba989fa2047a400f3ed568d51a9216e86bf`, identical to qualified candidate `4824d11ee55cde078fabeabac2f33cccf014ff18`. Package provenance must continue to identify the commit that actually built the package. A later documentation merge must not replace M in manifests, artifact receipts, or release tags.

At 2026-12-02 18:47:25 UTC, the direct [check-runs API for M](https://api.github.com/repos/CrispStrobe/ack/commits/d2da1324bdf929dd35e86f4195ad20beeaf6c145/check-runs?per_page=100) returned `total_count: 0`. No main release run, package artifact, public release, or package comparison has been qualified by this audit. GitHub's [Actions incident](https://www.githubstatus.com/incidents/121bhnw0ptrb) was active during this delay. The execution environment is also unavailable. These files preserve the recovery procedure, not a successful main qualification.

Two convenience scripts were drafted locally as `verify-release-artifact.py` and `verify-public-release.py`. Their initial `--help` invocations completed, but their exact source could not be recovered after executor loss. They are intentionally absent from this checkpoint. A subsequent patch adding explicit synthetic-control mode had an unconfirmed completion result. None of the planned positive or negative control cases ran. Do not infer script correctness, artifact verification, or a release result from the earlier help checks.

## Retained reusable code

The already committed helpers are available at documentation checkpoint `7c649fc2295bd18022264750cc9c7078c37d3450`:

| Helper | Git blob | Use |
| --- | --- | --- |
| [compare-packages.py](https://github.com/CrispStrobe/ack/blob/7c649fc2295bd18022264750cc9c7078c37d3450/doc/audit/2026-12-02/runtime-archive-order/compare-packages.py) | `5fc8333cb90a3361a65e1c49a86f2c69d794d6b1` | Revalidate extracted package bytes and Git inventories, then compare separately audited packages. |
| [verify_artifact.py](https://github.com/CrispStrobe/ack/blob/7c649fc2295bd18022264750cc9c7078c37d3450/doc/audit/2026-12-02/runtime-archive-order/verify_artifact.py) | `f8f7a30243319a1cddcd0d3fa9585cf12c9d88b7` | Full WASM artifact verifier; also supplies source-inventory, digest, and canonical ACK archive parsing functions imported by the comparator. |

The full verifier expects the broad WASM workflow's multi-directory artifact. Its CLI does not accept the smaller four-file Brickwright artifact. Preserve that distinction when resuming. The comparator's `load_package(root, revision, repo)` function verifies a flat extracted package, its declared files, decoded filesystem payloads, and source inventory against the expected Git revision. Its CLI comparison does not establish independent build provenance.

## Expected main workflow

The pinned [Brickwright workflow at M](https://github.com/CrispStrobe/ack/blob/d2da1324bdf929dd35e86f4195ad20beeaf6c145/.github/workflows/brickwright-wasm-release.yml) defines `package` and dependent `publish` jobs. Its main-push path filter includes changed archive-ordering sources. It builds independently of the broad WASM workflow and publishes after its own package smoke succeeds.

The expected workflow artifact is `brickwright-ack-wasm`, containing exactly:

- `ack-wasm.zip`
- `manifest.json`
- `build-receipt.json`
- `SHA256SUMS`

The expected source-addressed prerelease tag is:

```text
brickwright-wasm-d2da1324bdf929dd35e86f4195ad20beeaf6c145
```

The workflow pins Node 22.16.0, Emscripten 4.0.23, and emulator commit `df59238dbd557083b1270a1f8d615099431b722a`. Its execution gate invokes `tests/wasm/brickwright-package.mjs`. Retain the actual job and step results; package bytes alone do not prove those executions occurred.

## Resume the independent package audit

Use a working checkout containing M and the candidate, with the committed audit helpers above. Keep all downloaded and extracted bytes in a separate work directory such as `/workspace/scratch/ed6a31afaf9f/main-release/`. The commands below assume the original checkout path; replace only filesystem paths if the resumed environment differs.

1. Find M's workflow through the unfiltered recent workflow-runs API and direct commit check-runs API. Verify the run's workflow path, event, source SHA, creation time, job IDs, and final package/publish conclusions. Preserve raw API responses and useful checkout/build log evidence. A branch/head-filtered list was previously stale, so do not rely on that list alone. During an ongoing incident, poll at intervals of three to five minutes; do not create duplicate triggers.
2. Fetch the workflow artifact metadata independently. Require the expected artifact name, run ID, head SHA M, a positive artifact ID and byte count, unexpired state, and a valid SHA-256 digest. Download the complete outer ZIP, then compare its byte count and SHA-256 with this API record. Save both the metadata and actual digest result.
3. Verify outer ZIP CRCs and uniqueness of members. Require the four flat files above, with no path traversal, symlinks, or additional entries. Before extraction, check filenames and entry types. Parse `SHA256SUMS` strictly: exactly three unique entries for the inner ZIP, external manifest, and build receipt, each with a matching SHA-256.
4. Verify the build receipt's source record equals the external manifest's source record, that both identify M as clean source, that `manifestSha256` matches the exact external manifest bytes, and that the receipt's archive size and SHA-256 match `ack-wasm.zip`.
5. Verify the inner ZIP's CRCs, member uniqueness, flat regular-file names, and complete membership against the manifest. Require its `manifest.json` to equal the external manifest byte for byte. Extract into a new `package/` directory without silently overwriting differing existing files.
6. Reuse the committed comparator's `load_package` implementation to verify all declared package-file bytes, decoded filesystem inventory, expected revision M, clean source status, and complete independently computed Git source inventory. Use `verify_artifact.archive_members(data, canonical=True)` for every decoded `.a` payload to check archive framing, normalized metadata, member bounds, and padding. Retain per-archive hashes, member counts, and member-payload hashes; encode the raw fourteen-byte member names as hexadecimal in JSON.
7. Save an audit result containing the exact artifact/run/source identities, all observed counts, successful checks or errors, helper versions, and limits. Record retained-byte verification separately from CI execution evidence. The smaller Brickwright artifact has no broad matrix or EM-regeneration receipts, so do not report the full WASM gate's counts as results of this audit.

Only after that independent artifact audit succeeds, compare it with the already audited candidate package:

```bash
python3 /workspace/scratch/ed6a31afaf9f/ack/doc/audit/2026-12-02/runtime-archive-order/compare-packages.py \
  --repo /workspace/scratch/ed6a31afaf9f/ack \
  --left /workspace/scratch/ed6a31afaf9f/candidate-4824d11e-audit/package \
  --left-revision 4824d11ee55cde078fabeabac2f33cccf014ff18 \
  --right /workspace/scratch/ed6a31afaf9f/main-release/package \
  --right-revision d2da1324bdf929dd35e86f4195ad20beeaf6c145 \
  --output /workspace/scratch/ed6a31afaf9f/main-release/candidate-versus-release.json
```

The comparator requires every non-manifest package file and all decoded filesystem payloads, including complete normalized archive bytes, to agree. It records source/native provenance differences separately and still requires functional manifest metadata to agree. A successful comparison does not establish ZIP byte identity or cross-host/native-toolchain reproducibility.

If candidate bytes must be recovered, the original broad WASM artifact is `15638330457`, workflow run `46932513879`, with size `195929521` and SHA-256 `f1a40da0bf91e6aa624aa3cac0d934ed7c3ab14e08a535e832df8d5c107d1d40`. Revalidate the download and replay the already committed full verifier with all five identity overrides before treating its extracted package as audited. The candidate's inner package ZIP had size `13682771` and SHA-256 `eb5af890154db691112522d7cdc5595662b092d7629040f92b264f2d68365462`; those are candidate values, not expected main release identities.

## Public release identity

Fetch the exact expected tag, rather than relying on release-list ordering:

- [Release metadata](https://api.github.com/repos/CrispStrobe/ack/releases/tags/brickwright-wasm-d2da1324bdf929dd35e86f4195ad20beeaf6c145)
- [Tag ref](https://api.github.com/repos/CrispStrobe/ack/git/ref/tags/brickwright-wasm-d2da1324bdf929dd35e86f4195ad20beeaf6c145)

Require the release's tag name and target commit to identify M, `draft: false`, and `prerelease: true`. Resolve the Git tag ref itself to M; for an annotated tag, fetch and inspect its tag object. Require exactly the four expected asset names, unique IDs/names, uploaded state, matching canonical download URLs, and API byte counts/SHA-256 digests equal to independently hashed workflow artifact files.

This establishes GitHub's public asset digest/size and tag identity against the downloaded workflow bytes. If the public URLs are not downloaded separately, state that boundary explicitly; do not claim a second network download. If API digests are missing or differ, qualification remains open until the actual public bytes are downloaded and reconciled. The workflow's existing-release path checks that published files are internally consistent, but the audit must additionally compare their identities with the current workflow artifact.

Save release metadata, tag metadata, artifact-to-public identity comparison, and source-bound URLs. Leave main qualification and default-branch alignment open until the root integration checklist has all actual results.

## Planned checker controls — not executed

If convenience release helpers are restored or reimplemented, validate them without building another compiler:

- Create a clearly labelled synthetic four-file wrapper from the already audited candidate ZIP, manifest, and build receipt. Assign synthetic metadata ID/run ID zero and explicit `controlFixture: true`; never use real-main identity.
- Confirm the wrapper passes only in an explicit synthetic-control mode.
- Confirm a wrong expected source revision is rejected.
- Mutate an inner package asset while updating the outer digest, SHA256SUMS, and archive receipt; leave the manifest's asset hash unchanged and confirm the nested corruption is rejected.
- Confirm synthetic metadata cannot be accepted as a real workflow artifact.
- Use synthetic public-release/tag metadata to check a positive identity case, then reject a changed public asset digest and a changed tag target.
- Record these outcomes as checker controls only. No control result establishes an independent release build or main package qualification.

No case in this control list ran before executor loss.
