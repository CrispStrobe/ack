# Documentation-source implementation qualification — passed

Documentation merge `2f2f75c6f97761e40ab838044d310585dd8cfabc` completed
[WASM run 46962273125](https://github.com/CrispStrobe/ack/actions/runs/46962273125),
[job 143753331494](https://github.com/CrispStrobe/ack/actions/runs/46962273125/job/143753331494),
with all **69 actual steps successful**. The downloaded artifact passes the
full retained-byte audit, the source-derived matrix membership check and the
strict nested-package/full–MIPS supplement. Its actual implementation package
also matches the independently audited `4c9ee7a2` release-workflow package:
**145 non-manifest files, 551 decoded payloads and 218 complete normalized
archives are byte-identical**.

This result belongs to **2f2f75c6**. Original main source
`4c9ee7a2d19df66f12568a034bdc3f3c14e91806` has its own
[full workflow 46960853697](https://github.com/CrispStrobe/ack/actions/runs/46960853697)
and [separate audit record](../wasm/completed-main/). At this audit checkpoint
that original-main run remained in progress. This source-equivalent result
does not relabel or complete that run. No duplicate workflow or retry was
requested for this audit.

## Source and artifact identity

| Item | Independently verified identity |
| --- | --- |
| Broad-build Git revision | `2f2f75c6f97761e40ab838044d310585dd8cfabc` |
| Broad-build Git tree | `b403ed14f1389ef6b85d3a470f3611b4b4d04d42` |
| Reconstructed broad-build source inventory | 9,235 leaves; SHA-256 `f0aec5642b13f58d300be0d2890a36319e6b02382833eae230fa434e7f857f4f` |
| [Actions artifact 15657141190](https://github.com/CrispStrobe/ack/actions/runs/46962273125/artifacts/15657141190) | 195,962,013 bytes; SHA-256 `f2c8ea5856fe3816eac94a819b8ff1639872e4424adb502632554c7177915dd6` |
| Full package ZIP | 13,682,888 bytes; SHA-256 `882338fd5d4b4d93cd0b978375f21f74cf28b2cf1a2069735a9525f6d80b54df` |
| Full manifest | SHA-256 `4befecc7611e364671d6749d6e5d4bc399cb1d5957303e67b12aca8c45b1a506` |
| Independently built MIPS ZIP | 1,714,992 bytes; SHA-256 `fec282293a6a961ee98a7eb551ffd84bf3a4d226f914f3372b10d79dc0774c8c` |

`artifact-metadata.json`, `artifact-list.json`, `workflow-run.json` and
`workflow-jobs.json` retain the independently fetched GitHub identities and
actual step outcomes. The run is a completed source-specific push workflow,
attempt 1, finished at 21:24:38 UTC on 2026-12-02. `summary.json` records the
downloaded-byte checks. All **33,472 outer ZIP entries** pass CRC and name
uniqueness checks. Both inner ZIPs and both clean source inventories are
bound to the expected source and the independently reconstructed Git bytes.

## Verified retained evidence

- Full package: 146 entries, 61 WASM modules, 551 decoded filesystem payloads
  and 218 complete canonical runtime archives.
- Isolated MIPS package: 58 entries, 17 WASM modules, 103 payloads and ten
  archives. Its complete payload/module/archive subsets are contained in
  the full build and equal its actual bytes.
- Full matrix: 592 native/hosted byte matches on each of Node, Chromium,
  Firefox and WebKit. Each host records 408 checked target executions and
  184 explicitly unexecuted cells. The separate isolated MIPS matrix records
  28 native/Node byte pairs and 28 checked executions on each of native and
  Node; the isolated package was not rerun in browsers.
- Across the retained full and isolated reports, 4,200 artifact references
  are rehashed and 2,396 actual hosted/native executable pairs are compared.
- EM regeneration: all 2,460 original/regenerated member payloads match.
  All 34 original/regenerated/staged/packaged archive sets agree after the
  established metadata normalization, including exact member names, order,
  contents and zero odd-byte padding. All 2,528 recipes are present in both
  the scheduled and executed command logs; retained log hashes match.
- Other runtime/host qualification receipts: 91 reports receive top-level
  inspection, with 63 explicit passed statuses, 22 passed booleans and eight
  without either top-level status form. These counts overlap and do not
  establish deep replay of every runtime case.

[matrix-membership.json](matrix-membership.json) independently reconstructs
the maintained target catalog, fixture definitions and harness from pinned
Git source **2f2f75c6**. It derives 23 targets, 148 language/target pairs and
26 profile fixture definitions. Every pair selects two fixtures at two
optimization levels, yielding 592 cells. The checker verifies actual ordered
report membership, fixture bytes and hashes, expected output literals, host
groups and execution/not-run counts against that source. This is stronger
than accepting a fixed cell count or the receipt's own output expectations;
it remains a retained-evidence check rather than a new language-conformance
or browser execution.

## Strict supplemental checks

[supplemental-membership.json](supplemental-membership.json) uses the shared
[supplemental verifier](../wasm/completed-main/verify-supplemental-membership.py),
SHA-256 `2e9aff7a845f4b939cbaaed9d091cb19bc873f3e1ab79fc1668efa8f911ea57f`.
It requires unique JSON keys, unique nested ZIP and inventory paths, flat
regular-file entries, exact manifest/payload membership and matching full
and MIPS source inventories/exclusion sets. It recomputes complete nonempty
MIPS subsets and requires actual payload, module and archive byte equality.
The original verifier's reported difference lists must also be empty.

The shared [checker controls](../wasm/completed-main/checker-controls/README.md)
are explicitly predecessor/synthetic validation of that helper. The real
`d2da1324` artifact passes; an internally rehashed isolated-MIPS module
mutation and a repaired duplicate inventory row are rejected. Those controls
close two report/membership gaps in the older verifier; they are not current
compiler failures or extra successful current-source workflows.

## Actual comparison with the current release package

[source-content-identity.json](source-content-identity.json) and
[release-package-comparison.json](release-package-comparison.json) verify
all **7,995 implementation leaves**, including modes and Git object IDs,
match between `2f2f75c6` and `4c9ee7a2`. The complete Git trees differ in
90 documentation/evidence paths under `doc/**`, `PLAN.md` and `README.md`.
The complete source inventories therefore remain separate: 9,235 leaves
for this documentation build and 9,148 for the original main/release source.

The right-hand package was independently downloaded and audited by the
[current release audit](../brickwright-release/README.md):
[artifact 15652061496](https://github.com/CrispStrobe/ack/actions/runs/46961761423/artifacts/15652061496),
release workflow `46961761423`, outer SHA-256
`e1ffc583c2826fad643dabc5a48dd492026a1c5cf07498845f37031c97fdf18d`,
inner ZIP SHA-256
`d38c9d6e9d2343f1a72b3b8725b26b3538d28ee7866f4c0d7593b01d6a9dbc11`.

The comparison reads both actual extracted packages. It passes for all 145
non-manifest files, all 551 decoded filesystem payloads and all 218 complete
normalized archives. Functional manifest metadata and delivered payload
inventories also agree. Source/native provenance, raw native archive hashes,
manifest bytes and ZIP bytes retain their distinct recorded identities.
This establishes agreement across these two independent Linux workflow
builds. It does not establish cross-host or whole-ZIP reproducibility.

The separate [focused initializer replay](../wasm/README.md) already
executes the new PR #122 fixture using the audited current-source release
package and native package. Its six byte comparisons and twelve checked
Node/CP/M/EM observations retain their own execution scope; they are not
additional browser cells in this broad matrix.

## Retained records and reproduction

[build-provenance.json](build-provenance.json) binds the four audit results
to exact helper hashes, independent build identities and all 69 actual
successful steps. Initial in-progress API snapshots are preserved separately
as `initial-workflow-run.json` and `initial-workflow-jobs.json`.

`retained-receipts.tar.xz` contains twelve selected original JSON receipts
and computed archive/status inventories. Gzip wrappers are removed without
changing the JSON payload bytes. The bundle is **565,900 bytes**, SHA-256
`eddb0e22fb418039e40d597a459f37811374fc1a2d39807ff1a7f0c97a93d896`;
[retained-receipts.json](retained-receipts.json) also hashes every member.
The large compiler/target artifact is not duplicated here. Complete byte
replay requires the exact linked Actions artifact and both source commits.

From an ACK checkout containing both revisions:

```sh
python3 -B doc/audit/2026-12-02/runtime-archive-order/verify_artifact.py \
  --repo . --artifact /path/to/ack-wasm-2f2f75c6.zip \
  --output /path/to/audit-2f2f75c6 \
  --revision 2f2f75c6f97761e40ab838044d310585dd8cfabc \
  --artifact-sha256 f2c8ea5856fe3816eac94a819b8ff1639872e4424adb502632554c7177915dd6 \
  --artifact-bytes 195962013 --artifact-id 15657141190 \
  --workflow-run 46962273125

python3 -B doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/wasm/verify-matrix-membership.py \
  --repo . --revision 2f2f75c6f97761e40ab838044d310585dd8cfabc \
  --artifact /path/to/ack-wasm-2f2f75c6.zip \
  --artifact-sha256 f2c8ea5856fe3816eac94a819b8ff1639872e4424adb502632554c7177915dd6 \
  --artifact-bytes 195962013 --output /path/to/matrix-membership.json

python3 -B doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/wasm/completed-main/verify-supplemental-membership.py \
  --artifact /path/to/ack-wasm-2f2f75c6.zip \
  --artifact-sha256 f2c8ea5856fe3816eac94a819b8ff1639872e4424adb502632554c7177915dd6 \
  --artifact-bytes 195962013 \
  --revision 2f2f75c6f97761e40ab838044d310585dd8cfabc \
  --summary /path/to/audit-2f2f75c6/summary.json \
  --output /path/to/supplemental-membership.json

python3 -B doc/audit/2026-12-02/runtime-archive-order/compare-packages.py \
  --repo . --left /path/to/audit-2f2f75c6/package \
  --left-revision 2f2f75c6f97761e40ab838044d310585dd8cfabc \
  --right /path/to/independently-audited-4c9ee7a2-release/package \
  --right-revision 4c9ee7a2d19df66f12568a034bdc3f3c14e91806 \
  --output /path/to/release-package-comparison.json
```

These audits recheck retained CI observations; they do not rerun broad
compiler, emulator or browser workloads locally. The 184 unexecuted cells
per full host remain outside the execution claim. Native staging inventories
do not reconstruct absent original staging bytes. Mobile/webviews, physical
hardware and general language conformance remain separate work.
