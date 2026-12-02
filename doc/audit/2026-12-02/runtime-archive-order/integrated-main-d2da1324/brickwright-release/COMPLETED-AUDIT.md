# Completed predecessor release audit

Source `d2da1324bdf929dd35e86f4195ad20beeaf6c145` has now completed
the independent Brickwright artifact/public-identity audit. The original
`README.md` and `preparation-status.json` remain unchanged as records of the
earlier interruption; their then-open gates are superseded for this source by
the actual results below. They do not describe the later `4c9ee7a2` source.

## Verified identities

- Workflow [46946428465](https://github.com/CrispStrobe/ack/actions/runs/46946428465):
  successful main push at the expected source, package job `143695935018`
  (14 actual successful steps) and publication job `143700209385`
  (four actual successful steps).
- Artifact `15641717901`, `brickwright-ack-wasm`: **13,702,876 bytes**,
  SHA-256 `5c2888e49883755678d5fc3e9a0243e242c00ee997bf987f583717a2860237fb`.
  Downloaded bytes match separately retrieved Actions metadata.
- Inner `ack-wasm.zip`: **13,682,732 bytes**,
  SHA-256 `23e1030d843ee7e60fe68ea2987d33bc4a9c699bcebe5a05891b5cbf7158e19e`.
- [Published release](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-d2da1324bdf929dd35e86f4195ad20beeaf6c145),
  release ID `466755405`: its lightweight Git tag resolves to the same full
  source revision, and all four uploaded assets' API sizes and SHA-256 digests
  match the independently hashed workflow artifact files.

`release-audit.json` records strict wrapper checksum membership, both ZIP CRCs,
safe unique members, receipt and source identity, 146 inner entries, 551
decoded filesystem payloads, and 9,147 independently reconstructed Git source
leaves. All 218 ACK archives have canonical metadata, valid bounds and padding;
`archive-members.json.gz` retains hashes and raw fourteen-byte names for their
17,306 members. `archive-members-retention.json` records both the uncompressed
and retained compressed digests, with a verified lossless round trip.
Workflow/job, artifact, public release and tag API responses are
retained alongside the audit.

## Independent full/release build comparison

`broad-versus-release.json` compares the separately audited broad WASM artifact
from run `46946428844`, artifact `15646048082`, with this independently built
release. All **145 non-manifest package files**, **551 decoded payloads**, and
**218 complete normalized archives** are byte-identical. Functional manifest
metadata also agrees. The manifests and ZIPs differ: pre-normalization native
archive fingerprints and the native staging fingerprint remain separately
recorded as provenance. No ZIP or cross-host repeatability claim is made.

## Replay

The restored `verify-release.py` and its 11 passing checker controls live in
`../../integrated-main-4c9ee7a2/brickwright-release/` relative to this directory.
They are shared audit helpers; their location
does not identify the source of the package being inspected. Supply the
explicit expected full revision and this directory's independent metadata.

```bash
python3 doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/brickwright-release/verify-release.py \
  --repo . --artifact /scratch/brickwright-d2da1324/artifact.zip \
  --metadata doc/audit/2026-12-02/runtime-archive-order/integrated-main-d2da1324/brickwright-release \
  --revision d2da1324bdf929dd35e86f4195ad20beeaf6c145 \
  --scratch /scratch/brickwright-d2da1324/fresh-audit \
  --output /scratch/brickwright-d2da1324/report
```

Use a new scratch destination for each replay; differing package files are
never silently overwritten. Run `test-release-audit.py --help` for the same
input/metadata options and a separate control report destination.
The helper emits an uncompressed member inventory; the committed evidence is
its lossless gzip representation, using timestamp zero.

## Evidence limits

This audit performs retained-byte verification and checks successful CI job and
step metadata. It does not rerun compiler or target programs. The smaller
release artifact carries no broad matrix or EM-regeneration receipts, and no
such counts are claimed here. The completed job-log connector returned
`Transport closed`, so exact smoke counts were not inferred from unavailable
logs. Public release URLs were not downloaded a second time: the independent
workflow download was compared with the public API's cryptographic identities.
Physical hardware, mobile/webview and cross-host qualification remain outside
this result. Current-main qualification and branch alignment are separate
integration decisions.
