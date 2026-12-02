# Integrated d2da1324 WASM artifact audit

Integrated source `d2da1324bdf929dd35e86f4195ad20beeaf6c145` completed
[WASM run 46946428844](https://github.com/CrispStrobe/ack/actions/runs/46946428844),
[job 143695937293](https://github.com/CrispStrobe/ack/actions/runs/46946428844/job/143695937293):
all 69 actual steps succeeded. The downloaded artifact has now passed the
independent retained-byte audit. This closes the missing broad WASM artifact
gate recorded during the earlier Actions interruption. It does not qualify
later main `4c9ee7a2`, which includes PR #122's C frontend change.

## Source and artifact identity

| Item | Verified identity |
| --- | --- |
| Git revision | `d2da1324bdf929dd35e86f4195ad20beeaf6c145` |
| Git tree | `31c00ba989fa2047a400f3ed568d51a9216e86bf` |
| Independently reconstructed source inventory | 9,147 files; SHA-256 `f971ca0e9b0e0173fcc0855fc3ea2e767251dfa446ebd0113b4996bf60869773` |
| [Actions artifact 15646048082](https://github.com/CrispStrobe/ack/actions/runs/46946428844/artifacts/15646048082) | 195,933,754 bytes; SHA-256 `0cb7e708f8ca7561f87cde04750048ca71b638b5fc95bcf10d3e6051e1c8098f` |
| Full package ZIP | 13,682,736 bytes; SHA-256 `4f68bf2fdea5fbcd95fa626079926f5b2cc9a9add72a20d236d826752d545cfc` |
| Full manifest | SHA-256 `c763c3b579ed99b3c2f88741204862e9c20e095b60de7ead6a18ce760f692ac7` |
| Isolated MIPS ZIP | 1,714,849 bytes; SHA-256 `d09e001a09a4ff713b41f2c976b8929ff95978ae590cc39e931f77d6b8f21c2a` |

The artifact's API size/digest, workflow identity and clean source receipt were
checked independently. `summary.json` records actual downloaded bytes. All
33,471 outer ZIP entries passed CRC and uniqueness checks. Both inner ZIPs
have unique, flat regular-file names and exact manifest membership, as
recorded in [supplemental membership](../candidate-main-comparison/supplemental-membership.json).
The full source inventory was reconstructed from pinned Git blobs; its hash
was not merely accepted from the manifest.

## Verified scope

- Full package: 146 entries, 61 WASM modules, 551 decoded filesystem payloads
  and 218 complete normalized runtime archives.
- Isolated MIPS package: 58 entries, 17 WASM modules, 103 payloads and ten
  archives. Its 103 common payloads and 17 common WASM modules equal the
  separately built full package's bytes.
- Matrix evidence: 4,200 retained artifact references rehashed and 2,396
  hosted/native executable pairs compared byte for byte. Each of Node,
  Chromium, Firefox and WebKit records 592 byte matches, 408 checked target
  executions and 184 explicitly unexecuted cells. The isolated MIPS matrix
  records 28 native/Node byte comparisons and 28 checked executions on each
  of native and Node; that separate subset was not rerun in browsers.
- EM regeneration: all 2,460 original/regenerated member payloads match;
  all 34 original/regenerated/staged/packaged archive sets match after the
  existing metadata normalization. Exact member names, ordering, payloads
  and odd-byte padding are checked. All 2,528 recipes appear in the scheduled
  and executed logs. Raw metadata changes remain visible.
- Other qualification receipts: 91 reports inspected at the top level, with
  63 explicit passed statuses, 22 passed booleans and eight reports without
  either top-level status form. This does not claim deep replay of every
  runtime/helper case.

These are checks of retained CI observations, not new compiler, emulator or
browser executions. Expected outputs were checked against the receipts;
fixture semantics were not independently executed in this audit. The 184
unexecuted full-matrix cells remain outside the execution claim. Native
tool inventory records cannot reconstruct absent full staging bytes.
Mobile/webviews, physical hardware and cross-host reproducibility remain
separate work.

## Independent build comparison

The candidate artifact was downloaded and audited again at its original
source `4824d11e`, then compared with this independently built main package.
[The comparison](../candidate-main-comparison/README.md) passes for all 145
non-manifest package files, 551 payloads and 218 complete normalized archives.
This establishes repeatability of these delivered contents across these two
Linux workflow builds. Source/native provenance in manifests and ZIP bytes
remain different and retain their actual identities.

## Retained records and replay

`artifact-metadata.json`, `workflow-run.json` and `workflow-jobs.json` preserve
the independently fetched metadata. `retained-receipts.tar.xz` contains the
selected original JSON receipts and computed archive/status inventories;
gzip wrappers were decompressed without changing the JSON payload bytes.
`retained-receipts.json` records the bundle identity. The bundle does not
include all compiler or generated executable bytes. Repeating the complete
byte audit requires the exact linked Actions artifact:

```sh
python3 -B doc/audit/2026-12-02/runtime-archive-order/verify_artifact.py \
  --repo . \
  --artifact /path/to/ack-wasm-d2da1324.zip \
  --output /path/to/audit-d2da1324 \
  --revision d2da1324bdf929dd35e86f4195ad20beeaf6c145 \
  --artifact-sha256 0cb7e708f8ca7561f87cde04750048ca71b638b5fc95bcf10d3e6051e1c8098f \
  --artifact-bytes 195933754 \
  --artifact-id 15646048082 \
  --workflow-run 46946428844
```

The committed helper is unchanged; its digest is recorded in
[build-provenance.json](../candidate-main-comparison/build-provenance.json).
Two attempts to fetch the full job log returned `Transport closed`, so no
new checkout-log observation is claimed. Run metadata, artifact workflow
identity, clean build receipts and independently reconstructed Git inventory
provide the recorded source bindings. All actual step outcomes were fetched
successfully. No branch or release tag was advanced by this audit.
