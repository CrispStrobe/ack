# Candidate and integrated-main package repeatability

The independent candidate and integrated-main WASM builds deliver identical
bytes for every non-manifest distribution file and decoded runtime payload.
The comparison uses actual separately built packages, not a self-comparison.

| Boundary | Candidate | Integrated main |
| --- | --- | --- |
| Source | `4824d11ee55cde078fabeabac2f33cccf014ff18` | `d2da1324bdf929dd35e86f4195ad20beeaf6c145` |
| Successful workflow | [46932513879](https://github.com/CrispStrobe/ack/actions/runs/46932513879) | [46946428844](https://github.com/CrispStrobe/ack/actions/runs/46946428844) |
| Downloaded artifact | `15638330457` | `15646048082` |
| Artifact bytes | 195,929,521 | 195,933,754 |
| Artifact SHA-256 | `f1a40da0bf91e6aa624aa3cac0d934ed7c3ab14e08a535e832df8d5c107d1d40` | `0cb7e708f8ca7561f87cde04750048ca71b638b5fc95bcf10d3e6051e1c8098f` |

Both complete Git trees equal
`31c00ba989fa2047a400f3ed568d51a9216e86bf`. Every package was independently
rehashed against its own source-bound artifact metadata, manifests, build
receipts, decoded filesystem inventory and reconstructed Git source inventory
before comparison. The candidate replay result is retained in
`candidate-replay-summary.json`; the integrated-main result is
[../wasm/summary.json](../wasm/summary.json).

## Results

`result.json` records:

- All 145 non-manifest package files match exactly.
- All 551 decoded filesystem payloads match exactly.
- All 218 complete normalized runtime archives match exactly, including
  ordering, member content and padding. No normalization is performed by
  the comparator to obtain this equality.
- All functional manifest metadata and payload inventory records agree.
- All 7,994 implementation entries and both complete source trees agree.
- Source/native manifest provenance and pre-normalization archive hashes
  differ in the recorded expected fields. Manifest and ZIP byte identity
  are not claimed.

`build-provenance.json` checks that the two successful runs have distinct
IDs, the expected source commits, the same maintained workflow path and
independently verified Git trees. It also records both unchanged audit helper
digests. `supplemental-membership.json` checks unique flat regular-file names
and exact file/payload membership in both full and MIPS nested packages.

The original comparator controls remain in
[candidate-4824d11e/comparator-controls](../../candidate-4824d11e/comparator-controls/REPLAY.md):
they reject a mislabeled source and a reordered runtime archive even after
its manifest hashes are updated. The present successful two-build result is
distinct from their positive self-comparison control.

This is a same-toolchain Linux repeatability measurement for the delivered
contents of these two source-equivalent builds. It does not establish a
fresh native bootstrap, debug-build, cross-host or ZIP-byte reproducibility
claim. Later main `4c9ee7a2` changes the C frontend; it is not qualified by
this comparison.

## Replay

First audit each exact Actions artifact using the five explicit identity
arguments documented in the candidate and integrated-main audit READMEs.
Then compare the resulting extracted packages from the repository root:

```sh
python3 -B doc/audit/2026-12-02/runtime-archive-order/compare-packages.py \
  --repo . \
  --left /path/to/audit-4824d11e/package \
  --left-revision 4824d11ee55cde078fabeabac2f33cccf014ff18 \
  --right /path/to/audit-d2da1324/package \
  --right-revision d2da1324bdf929dd35e86f4195ad20beeaf6c145 \
  --output /path/to/candidate-main-comparison.json
```

The comparator checks retained bytes and source identities. Its output must
be considered alongside the independent workflow/artifact provenance above;
it does not itself execute a second build or program.
