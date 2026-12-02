# Independent EM regeneration audit for `8ae423cd`

This verifies retained bytes from [WASM run 46758550996](https://github.com/CrispStrobe/ack/actions/runs/46758550996),
job `143040701001`, [artifact 15555147087](https://github.com/CrispStrobe/ack/actions/runs/46758550996/artifacts/15555147087).
The source is `8ae423cd8371c491ec2c30a438981b75627638c7`.

`audit.py` is a standalone Python-standard-library verifier. It imports no ACK
test, compiler, archive parser or normalizer. It checks the original artifact
SHA-256 before inspecting its retained bytes. Run it with a local ACK Git
repository containing the pinned source and the downloaded complete artifact:

```sh
python3 audit.py --artifact /path/to/ack-wasm-8ae423cd.zip \
  --repository /path/to/ack --output report.json
```

The complete artifact is 188,418,875 bytes; its SHA-256 is
`5546af18c872dd7c974ee18d081df7b4176f0a76197c9b7c512b05baf56543c9`.

## Checked result

- All 2,460 original/regenerated library member bytes match.
- All 34 archives match after normalizing only timestamp, ownership and mode.
  Original and regenerated raw archives, regenerated staged archives, separately
  retained regenerated archives and packaged payloads have identical ordered
  names, sizes and member bytes. Each complete archive set has 1,200 checked
  zero padding bytes.
- Both preview and actual execution have exactly 2,528 recipe progress rows,
  with all expected recipes once each and consecutive progress counts.
- The projected graph has exactly 2,528 nodes and preserves the recorded
  member, archive, staged-export and protected-input scopes.
- All 646 native inventory records are checked. Differences are confined to
  the 34 raw archive hashes; the other fields and membership remain identical.
- The audit additionally rehashes 595 tracked protected inputs from exact Git
  objects and binds 88 protected staged inputs to both native inventories.

These are checks of retained CI evidence, not new compiler executions.

## Durable raw receipts

`retained-regeneration.tar.xz` has 49 entries and is 3,850,036 bytes, with SHA-256
`74a437c4ee63d55680b832a2751b13e2904e15fc8ab987e1a72bae944f8c856c`.
`retained-regeneration.json` records its identity. The archive's
`bundle-layout.json` inventories every included file and its original artifact
location; all 48 payload hashes were independently checked after creation.

The bundle preserves the original regeneration summaries, plan, logs, source
manifests, projected Ninja graph, before/after inventories, raw member/archive
snapshots and all 34 normalized packaged EM archives. It omits the two duplicate
27 MB complete filesystem JSON files, retaining their original identities and
the 34 relevant decoded EM payloads instead. The verifier's command above uses
the complete original artifact; the compact bundle preserves the raw
regeneration evidence without unrelated package payloads.

## Limits

This is library repeatability with retained native tools and generated Algol
inputs. It does not establish fresh bootstrap, debug-build, whole-package or
cross-host reproducibility. The original complete 219 MB native graph, generated
recipe bodies, generated headers and native executables are not retained here;
their inventory relationships are checked, and available tracked protected
bytes are independently rehashed. The initial raw/staged equality and absence
after invalidation remain recorded observations; original raw archive bytes and
all regenerated raw/staged archive bytes are directly retained and compared.

The inspected successful CI commands do not exercise timeout or signal cleanup.
That behavior has its own process regressions in PR #108. This audit found no
new concrete failure within that scoped repair.
