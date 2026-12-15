# DOS86 delivery review

PR [#125](https://github.com/CrispStrobe/ack/pull/125) was observed merged
externally as `5c3d21e91a821032a0a7f1e466c75d4f1248a9a7` on 3 December 2026
at 05:29:39 CET. The read-only review at 05:31:25 CET verified both `main`
and `default` already at that commit. [completed-delivery.json](completed-delivery.json)
records the observed identities and scope; this review did not perform the merge
or ref update.

The complete merge tree is identical to reviewed candidate `ade9c2ae`. All
7,997 implementation entries outside `PLAN.md`, `README.md` and `doc/` have
the same Git modes, object types and blob IDs as qualified source `7da0314f`.
The candidate's five applicable CI jobs and independent artifact qualification
retain their original source identities in the [continuation record](../../../../WASM-DOS-MATRIX-2026-12-03.md).

## Bounded retained-byte replay

[replay.py](replay.py) and [summary.json](summary.json) verify:

- All five transport parts and the exact 39,084,324-byte assembled archive.
- All 19,901 saved files, totaling 355,634,225 raw bytes, against the preserved
  inventory; both compressed inventories and all 15,507 separately omitted
  paths; safe unique paths and canonical tar metadata.
- Exact source-derived fixtures and complete 592-cell full-matrix membership,
  plus the isolated 28-cell MIPS report membership.
- All 168 retained DOS86 execution observations across seven report groups,
  retaining 24 distinct cell identities per compiler host. The independent
  audit checks actual guest status/output, empty stderr, host bounds, commands,
  launcher/configuration/program copies and source-bound dependency receipts.

The replay imports the previously retained independent auditor and membership
helper, not the production result evaluator. It makes no new compiler, browser
or emulator execution claim. Only the DOS guest bytes receive the full deep
execution audit here; other matrix rows receive source-derived membership and
receipt checks. The original 200,078,339-byte artifact is not redownloaded or
replaced by the retained subset. External emulator/shared-library binaries are
not included; their receipt identities are checked.

From the [historical replay worktree](../../../README.md), choose a fresh output path:

```sh
python3 doc/audit/2026-12-03/dos86-matrix/delivery-review/replay.py \
  --repo . --output .obj/dos86-delivery-replay
python3 doc/audit/2026-12-03/dos86-matrix/package-comparison/compare.py \
  --root . --new-package .obj/dos86-delivery-replay/ack-wasm.zip \
  --new-audit doc/audit/2026-12-03/dos86-matrix/remote-7da0314f/summary.json \
  --output .obj/dos86-delivery-package-comparison
```

[package-comparison.json](package-comparison.json) and
[package-comparison.log](package-comparison.log) preserve the second command's
successful replay. The actual new package bytes are rehashed against the
authenticated preceding inventory: all 145 non-manifest assets, 551 decoded
payloads and 218 complete normalized archives match. Old package bytes are not
downloaded again. Distinct source, manifest, ZIP and raw native archive
provenance remain recorded; this is not cross-host build qualification.

DOS86 delivery is complete at the observed checkpoint. The separate
[DOS386 continuation](../../../../WASM-DOS386-MATRIX-PLAN.md) starts from that
baseline and remains unqualified. Its possible 460/132 full-matrix totals are
prospective and are not added to these DOS86 receipts.
