# Current-source EM regeneration audit

`audit.py` adapts the independent `8ae423cd` regeneration verifier to explicit
GitHub artifact metadata and a pinned Git source revision. It does not import
the tested compiler, rebuild helper or packager. The original verifier and its
historical source/artifact identities remain unchanged on the earlier evidence
branch.

## Qualified artifact and preserved replay

Both the actual current-source artifact audit and the complete selected-input
replay passed. Source: `c97d283d8df9c5500991f0750dde1b30de3207ed`.
The [WASM workflow](https://github.com/CrispStrobe/ack/actions/runs/46841265523),
job `143322308871`, completed successfully; these local checks replay its retained
evidence and are not another compiler rebuild.

- Artifact: `15588256229`, **187,985,429 bytes**.
- Artifact SHA-256: `a18fb7cb55fa76737bfc6402349f7eaba8fad40945f360ab09f5ed4b600fc046`.
- Main audit: `report.json`; independent compact replay: `compact-replay/report.json`.
- Selected-input bundle: **7,594,128 bytes**, SHA-256
  `48b0ae95a671a45360f119a47a86f0bb4690a0f5007fb3a8315a5047aa8c3b43`.
- Every one of its **16 consumed entries** is preserved and checked on readback:
  **81,576,583 expanded bytes**, represented by **14 distinct blobs** containing
  **53,858,232 distinct input bytes** before compression.

The independently verified source profile is **2,460 members** (1,862 C, 526 readable EM,
72 Modula-2), **34 EM archives**, **2,528 output recipes**, 646 staged inventory
records and 3,466 protected-input records. It covers EM22, EM24, EM44 and EMVM.
The script keeps the earlier complete byte, archive-member, recipe, invalidation,
native-inventory and tracked-input checks; it does not reduce expectations to
whatever a receipt reports.

All **2,460 member comparisons** and **34 complete normalized archive
comparisons** pass. All **2,528 recipes** were scheduled and executed in the
original CI run. The audit rehashes **595 tracked protected Git inputs** and
binds **88 protected staged records** to the native inventory. It checks the
2,494-file original snapshot, 2,528-file post-regeneration snapshot and all
34 rebuilt archives. The compact replay repeats these same retained-evidence
checks without opening the outer Actions ZIP; its counts are not additional
compiler executions.

The source and metadata parameters allow a subsequently reviewed revision to
use the same scope without relabeling historical evidence.

```sh
python3 audit.py \
  --artifact /path/to/downloaded-actions-artifact.zip \
  --repository /path/to/ack \
  --revision COMPLETE_REVIEWED_COMMIT \
  --artifact-sha256 EXPECTED_GITHUB_SHA256 \
  --artifact-bytes EXPECTED_GITHUB_SIZE \
  --run-id WORKFLOW_RUN_ID --artifact-id ARTIFACT_ID --job-id JOB_ID \
  --output /path/to/new-audit-directory
```

The metadata must be obtained independently from the artifact's GitHub record.
The script verifies the complete ZIP identity, CRCs and names before interpreting
the contents. The checked source is read from Git objects, so the mutable working
tree is not trusted or modified.

## Evidence boundaries

The audit verifies retained bytes and CI process observations; it does not
execute another compiler rebuild. Original raw archive bytes and regenerated
members/raw/staged archives are independently compared. Original staged equality
and the recorded invalidation absence remain observations from that CI run.

Tracked protected input bytes are rehashed from the pinned Git tree. Generated
recipe bodies, complete original graph, generated headers and native executables
are not all retained, so their available records are cross-checked without
claiming independent byte verification. The full source-inventory digest belongs
to the separate package audit. This is not a fresh bootstrap, complete-package,
debug-build or cross-host reproducibility claim.

## Preserve and replay the exact selected inputs

Add `--preserve-inputs` to the artifact audit command to create
`retained-inputs.tar.xz` and its readable `retained-inputs.json` index. The bundle
contains **every artifact entry actually consumed** by the regeneration verifier,
including original and regenerated member/archive snapshots, complete projected
graph, plan, logs, inventories, manifests and filesystem payloads. Equal input
bytes are stored once under a SHA-256 blob name; the index preserves every
original path. Every written byte is read back and compared with its original
artifact entry before the report can pass.

The tar contains only regular files with normalized metadata and uses xz
compression. Its output is deterministic for the same selected input bytes and
source/artifact metadata. This stores the selected inputs, not the complete outer
Actions artifact. For reference, the preceding audit consumed 16 entries totaling
81,176,796 uncompressed bytes, including duplicate filesystem/manifest copies;
the current bundle size and exact source-bound result are recorded above.

Replay the saved bundle with its externally recorded hash:

```sh
python3 audit.py \
  --bundle /path/to/retained-inputs.tar.xz \
  --bundle-sha256 EXPECTED_HASH_FROM_THE_IMMUTABLE_EVIDENCE_RECORD \
  --repository /path/to/ack \
  --revision COMPLETE_REVIEWED_COMMIT \
  --output /path/to/fresh-regeneration-replay
```

Replay verifies the bundle digest, unique safe members, complete content-addressed
inventory, every input byte and exact source identity, then runs the full original
regeneration audit over those bytes. It rejects bundles with unconsumed extra
inputs. The report states that the outer Actions ZIP was not reopened; original
workflow and artifact metadata are preserved in the bundle index.

`bundle-controls.py` exercises deterministic preservation and byte readback using
real previously retained input bytes, plus rejection of wrong hashes/sources,
rehashed changed blobs, omitted blobs, duplicate entries and escaping paths.
All eight controls pass in `bundle-controls/summary.json`. These codec controls
are distinct from actual compiler regeneration qualification.
