# Verified DOS86 full-matrix evidence

Qualification source: `7da0314f44e7902cfb914c183a2befd2158b3475`.
All 69 steps of [WASM run 47001087079](https://github.com/CrispStrobe/ack/actions/runs/47001087079)
passed. [summary.json](summary.json) independently verifies the full source,
package, matrix membership, raw DOS files and EM regeneration. The actual
full matrices have 592 cells, 432 checked executions and 160 exclusions per
host; all 24 DOS86 cells pass in each required group.

## Original artifact and retained subset

- GitHub artifact ID: `15673041156`.
- Original ZIP: 200,078,339 bytes.
- Original SHA-256: `d5889575eafee7b48f228a943d46cbe38142c40a10e292ba6ec50a5624ff1426`.
- [Retained archive in five parts](archive-parts.json): 39,084,324 bytes.
- Retained SHA-256: `7881f568917bd8283e15a68d07ee0b1000d5542e3aad89e9fa53cc1fc762ecca`.

[retention.json](retention.json) records the independent direct comparison of
all 19,901 saved files against the original ZIP. [retained-files.json](retained-files.json.gz)
contains every saved file's SHA-256 and length. All full and isolated MIPS
matrix directories, DOS controls, Occam DOS output, both compiler ZIPs, all
qualification/build receipts and EM regeneration logs are preserved.
[omitted-files.json](omitted-files.json.gz) accounts for all 15,507 omitted files.
The saved archive is an explicitly scoped subset, not the original artifact.

The archive was split into five transport parts to fit the upload request limit.
Recover them from the [historical replay worktree](../../../README.md).
[archive-parts.json](archive-parts.json) records their order, lengths and hashes;
[assemble-evidence.py](assemble-evidence.py) verifies every part and reconstructs
the exact archive identified by `retention.json`. Splitting and reassembly do
not alter a byte of the audited archive.

The two large inventories are stored as lossless gzip files. Their original
JSON byte identities remain those in `retention.json`;
[compressed-inventories.json](compressed-inventories.json) records both the
stored and uncompressed hashes and the exact decompression check. Use
`gzip -dc retained-files.json.gz` or `gzip -dc omitted-files.json.gz` to read
the original JSON from this directory.

The original ZIP is needed to replay the full audit, including direct checks
of other targets' package copies and raw EM regeneration archives. A GitHub
Actions artifact can expire; the tracked retained subset and audit results
remain available in repository history. External DOSBox/CWSDPMI/shared-library
binaries are identified by their source-bound receipts, not bundled here.

## Reproduce the full artifact audit

From a repository checkout containing the pinned source history, download the
original artifact as `.obj/dos86-full.zip` and run:

```sh
python3 doc/audit/2026-12-03/dos86-matrix/remote-audit/verify-dos86-artifact.py \
  --repo . --revision 7da0314f44e7902cfb914c183a2befd2158b3475 \
  --artifact .obj/dos86-full.zip \
  --artifact-sha256 d5889575eafee7b48f228a943d46cbe38142c40a10e292ba6ec50a5624ff1426 \
  --artifact-bytes 200078339 --artifact-id 15673041156 \
  --workflow-run 47001087079 --output .obj/dos86-full-audit
```

The output directory must be fresh. The wrapper records its two narrow
adaptations to the preceding verifiers: removing obsolete explanatory count
prose and including the new adapter in the source snapshot's import inventory.
No qualification check is removed. Copies of the exact adapted helpers and
the independent package audit's output/log are retained in this directory.

## Reproduce the package comparison from tracked evidence

The previous `4c9ee7a2` manifest and build receipt are authenticated against
their earlier retained archive and audit. The new package's actual ZIP entries
and decoded filesystem payloads are rehashed. All 145 non-manifest assets,
551 payloads and 218 normalized archives match. The new manifest, ZIP and raw
native archive provenance retain their distinct identities. Run these commands
from the [historical replay worktree](../../../README.md).

```sh
mkdir -p .obj/dos86-saved
python3 doc/audit/2026-12-03/dos86-matrix/remote-7da0314f/assemble-evidence.py \
  --output .obj/dos86-saved/retained-evidence.tar.xz
tar -xJf .obj/dos86-saved/retained-evidence.tar.xz \
  -C .obj/dos86-saved wasm/ack-wasm.zip
python3 doc/audit/2026-12-03/dos86-matrix/package-comparison/compare.py \
  --root . --new-package .obj/dos86-saved/wasm/ack-wasm.zip \
  --new-audit doc/audit/2026-12-03/dos86-matrix/remote-7da0314f/summary.json \
  --output .obj/dos86-package-recomparison
```

These are retained-byte checks, not new compiler/browser executions, broad
language conformance or physical hardware results. Browser-produced DOS
artifacts were executed in native DOSBox-X. The other 160 matrix exclusions
remain unchanged; the separate 28-cell DOS386 expansion is still planned.
