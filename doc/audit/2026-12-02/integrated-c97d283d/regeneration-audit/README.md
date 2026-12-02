# Current-source EM regeneration audit

`audit.py` adapts the independent `8ae423cd` regeneration verifier to explicit
GitHub artifact metadata and a pinned Git source revision. It does not import
the tested compiler, rebuild helper or packager. The original verifier and its
historical source/artifact identities remain unchanged on the earlier evidence
branch.

## Reviewed scope and status

The expected source profile remains **2,460 members** (1,862 C, 526 readable EM,
72 Modula-2), **34 EM archives**, **2,528 output recipes**, 646 staged inventory
records and 3,466 protected-input records. It covers EM22, EM24, EM44 and EMVM.
The script keeps the earlier complete byte, archive-member, recipe, invalidation,
native-inventory and tracked-input checks; it does not reduce expectations to
whatever a receipt reports.

This directory initially contains the adapted verifier, not a current CI pass.
A `report.json` with `status: passed` is produced only after the supplied actual
artifact satisfies the checks. The intended initial integration is source
`c97d283d8df9c5500991f0750dde1b30de3207ed`, WASM run `46841265523`.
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
