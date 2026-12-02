# Bounded Intel macOS retry

This separate replay preserves the unsuccessful arm64 attempts and the
[first Intel timeout](../intel-fallback/README.md). It checks exact compiler
source `4c9ee7a2d19df66f12568a034bdc3f3c14e91806`, tree
`e27db8a8af3c55047fb039f924e5cc19737e8903`, on `macos-15-intel`.

| Binding | Identity |
| --- | --- |
| Isolated workflow branch | `ci/macos-intel-4c9ee7a2-20261202` |
| Workflow commit | `cfef448bf6ab9d049a34abbb5e375afed4947ea7` |
| Workflow tree | `3cdec9436ad869631255752e9aec37da8f033fbe` |
| Run | [46987421479](https://github.com/CrispStrobe/ack/actions/runs/46987421479) |
| Job | `143844855144` |
| Job / make-step limits | 60 / 55 minutes |

Only `.github/workflows/ccpp.yml` changes relative to the prior isolated
workflow head `6df1088d`. The retained [patch](workflow-change.patch) increases
the time budget and captures the build and regression script and output in a
separate always-uploaded artifact. The entire pinned source is checked out,
so the workflow overlay is not compiled or intended for merging into main.
The other five isolated workflow definitions remain unchanged and manual-only.

The [independent preflight review](preflight-review.json) confirms byte identity
of all 17 build/test commands, unchanged remaining configuration, and successful
syntax checks. Three synthetic wrapper controls demonstrate successful output,
exit-17 failure propagation, and internal pipeline failure propagation through
`tee`; failed commands stop subsequent commands. These controls check the log
wrapper, not ACK's macOS qualification.

## Completed qualification

The retry passed all 14 actual job steps on **Intel macOS 15.7.9, build
24G830, x86-64**. The [final aggregate audit](audit/retry-audit.json) passes
after independently checking the final run/job metadata, all five downloaded
artifact identities, the exact retained script, all 17 ordered command traces,
and the source/host, MIPS and regression artifacts. The initial queued/running
snapshots remain unchanged beside the final metadata.

| Component | Verified result |
| --- | --- |
| Source and host | Clean checkout of exact `4c9ee7a2`; complete successful Intel job |
| MIPS tables | 65 retained files and 12 generator controls |
| Binary optimizer | 4 cells, 4 ordinary/library comparisons, 8 round-trip comparisons and 2 required rejections |
| C source metadata | 90 candidate cells, 24 compact comparisons and 12 debug comparisons |
| Archive padding | 18 controls and 16 complete archive-byte comparisons |
| Algol metadata | 42 members and 86 retained commands |
| Regression retention | 894 original files and 1,169 reference-digest checks |

The original five ZIPs total 1,663,429 bytes and are retained in
[artifacts](artifacts), with their GitHub identities in
[final-artifacts.json](final-artifacts.json) and independent download hashes in
[download-identities.json](download-identities.json). The unmodified
8,542,837-byte command log is inside `artifacts/command-artifact.zip`; its
SHA-256 is `69053795bfb58b27cab49b145825994b1c83ef283d50ac884dcf65cf83222bdd`.
The expanded log is not duplicated in Git. The
[regression audit](audit/regressions/audit.json) also retains a compressed
406,116-byte bundle of its original evidence.

This closes the current source's Intel macOS compiler-host gate. It does not
qualify arm64: both earlier arm64 attempts ended before runner assignment.
The first Intel job's timeout remains a failure. The metadata regressions do
not by themselves claim full native library regeneration on macOS; the
separate Linux/WASM comparisons retain that scope.

## Source inventory reconciliation

The [first audit failure](first-audit-failure/README.md) is preserved. macOS
recorded mode `0755` for eight symlinks; the existing Git auditor constructs
canonical symlink mode `0777`. The
[independent full-entry comparison](audit/source-inventory-reconciliation.json)
checks all 9,148 paths: 9,140 regular files match exactly in type, permissions,
size and content, and all eight link paths and targets match exactly.

The wrapper first authenticates the complete EM ZIP, verifies each unchanged
raw inventory and its digest, then permits only those eight observed symlink
mode fields to project to the existing canonical mode. Both the C and Algol
inventories must independently pass and agree. The raw host inventory digest
is `cdc24eee709aaef755a00266ed7e1f054de11539e055a249725c7a6466775777`;
the independently reconstructed Git digest is
`1bc60c269ef3cad9f8eb7508af450d0ed7270e028ddb377a0da440235b6f180c`.
The old verifiers, artifact bytes and source receipts remain unchanged.

## Reproduce the artifact audit

[verify-retry.py](verify-retry.py) composes the existing source/host, MIPS and
retained-regression audits without changing the first attempt's fixed records.
A separate binding file must identify the actual retry workflow commit/tree,
run, job and all five artifact IDs. It requires a complete successful job,
exact step order, matching artifact provenance, size/digest checks, exact script
bytes and all 17 complete command traces in order. Only completion of every
component audit can make the aggregate qualification pass.

[checker-controls.py](checker-controls.py) passes [25 controls](checker-controls.json),
including deliberate provenance, membership, script and trace corruptions, and
strict rejection of the actual cancelled first Intel job. These are verifier
controls, separate from successful host qualification. Source-inventory
controls repair the raw digest after corrupting regular bytes, executable
permissions, link targets, entry membership/order or link metadata, ensuring
that rejection depends on comparison with pinned Git. Independent review
checked the published workflow, the actual full-entry source comparison and
the narrow adapter before the final artifact audit was repeated successfully.

From this directory, using a Git checkout containing both pinned commits, run:

```sh
python3 -B verify-retry.py --repo /path/to/ack \
  --binding binding.json --run final-run.json --jobs final-jobs.json \
  --head-runs final-head-runs.json --metadata final-artifacts.json \
  --host-zip artifacts/source-host-artifact.zip --mips-zip artifacts/mips-artifact.zip \
  --optimizer-zip artifacts/optimizer-artifact.zip --em-zip artifacts/em-metadata-artifact.zip \
  --command-zip artifacts/command-artifact.zip --output /tmp/ack-intel-retry-audit
```

The audit reads retained CI evidence; it does not rebuild ACK or execute target
programs. Its output includes the expanded command log. Run the corruption
controls separately with `python3 -B checker-controls.py --repo /path/to/ack
--output /tmp/ack-intel-retry-controls.json`.
