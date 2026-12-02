# Current-source Occam retained-evidence audit

`audit.py` adapts the #111 archive replay to an explicit Actions ZIP and pinned
Git source. It audits all eight restored Occam targets: EM22, EM24, EM44, EMVM,
Linux i386, m68k, MIPS and PowerPC. It preserves the exact selected artifact bytes
in normalized per-target archives that can be replayed without the original ZIP.

## Actual current-source qualification

The current-source artifact audit and complete compact replay both pass at
`c97d283d8df9c5500991f0750dde1b30de3207ed`. The
[WASM workflow](https://github.com/CrispStrobe/ack/actions/runs/46841265523), job
`143322308871`, completed successfully. Artifact `15588256229` is **187,985,429
bytes**, SHA-256
`a18fb7cb55fa76737bfc6402349f7eaba8fad40945f360ab09f5ed4b600fc046`.

`report.json` verifies **362 receipt rows**, **250 recorded target executions**,
**16 exact four-byte file outputs**, **868 retained files** and **13 corruption
groups on each of eight targets (104 combinations)**. **100 distinct pinned
source, fixture and harness files** are rehashed. All recorded stage hashes are
bound to the package's **646-entry native inventory**.

The eight durable per-target archives total **441,072 bytes**. Their exact
hashes and member inventories are in `bundles.json`, SHA-256
`a6e1b51e0f50595beb50ecc768510be45e25afb1948c6cb3747b5f9d0bf5ef9b`.
`compact-replay/report.json` repeats the complete byte/path/output verification
and all 104 corruption combinations using only those saved bundles and pinned
Git source. Replay is not another target execution; the counts are not added.
All archive bytes were reopened and compared before success was reported.

## Earlier adaptation validation

The adapted verifier was first replayed against the real, previously archived
`7ac588f5` native CI bundles: **362 receipt rows**, **250 recorded target
executions**, **16 exact four-byte file outputs**, **868 retained files** and
**13 corruption groups per target** pass. `adaptation-controls.json` preserves
those validation results; they qualify the adaptation against that earlier
artifact, not the current integrated compiler. The original
[historical bundles](https://github.com/CrispStrobe/ack/tree/5d29c4a0bba34fb283a28fbf789bb54e333024a0/doc/audit/2026-12-02/occam-retained-evidence/ci-7ac588f5)
remain on their separate archival branch rather than being duplicated here.

Those historical bundles are deliberately rejected when presented as evidence
for `c97d283d`; `source-mismatch-control.json` preserves the negative control.
The source fixture writer, retained-evidence checker and corruption suite are
bound to their reviewed #111 hashes, unchanged at that integrated source.
Different harness bytes require a new review rather than silently accepting a
new oracle.

The source inventory membership and staged-tool membership are independently
checked for each target. Copied fixture bytes, all listed source hashes and
expected outputs are verified against pinned Git blobs; the mutable checkout is
not trusted. Actual compiler/runtime commands, original process paths, exits,
stdout, stderr diagnostics, binary hashes, full-EM logs and the distinct
`00 ff 41 0a` file outputs are replayed through the reviewed #111 checker.

## Audit the full hosted artifact

```sh
python3 audit.py \
  --artifact /path/to/downloaded-actions-artifact.zip \
  --repository /path/to/ack \
  --revision COMPLETE_REVIEWED_COMMIT \
  --artifact-sha256 EXPECTED_GITHUB_SHA256 \
  --artifact-bytes EXPECTED_GITHUB_SIZE \
  --run-id WORKFLOW_RUN_ID --artifact-id ARTIFACT_ID --job-id JOB_ID \
  --output /path/to/new-occam-audit --corruptions
```

The original artifact is verified against the supplied GitHub metadata, including
all ZIP CRCs and unique safe names. The default selected prefix is
`wasm/occam-runtime`; the full hosted package's original native inventory and
manifest bind the recorded compiler-stage hashes. No native compiler binaries or
target executables are run during this audit.

Output includes `report.json`, `bundles.json`, eight `bundles/*.tar.xz` files and,
when available, the retained package manifest and native inventory records.
With `--corruptions`, the complete commands, stdout/stderr and exit status of the
13-group corruption suite are saved separately for each target. Reopening each
saved bundle must produce byte-for-byte identical selected artifact files.

## Replay without the Actions ZIP

```sh
python3 audit.py \
  --bundles /path/to/saved-occam-audit \
  --repository /path/to/ack \
  --revision COMPLETE_REVIEWED_COMMIT \
  --output /path/to/fresh-replay --corruptions
```

The replay validates bundle digests and every retained member, verifies source
and harness identities, and repeats all eight receipt checks. The archived bundle
index is anchored by the immutable evidence commit. A replay report explicitly
records that the original outer ZIP was not reopened.

## Remaining limits

This verifies retained observations and deliberately altered evidence copies; it
does not execute another compiler build or target run. The 362 compiler
observations include shared ALT compilations and are not 362 distinct invocations.
Native stage hashes are bound to available package inventory records, while
absent native tool/emulator executable bytes are not independently rehashed.
Terminal restoration and descriptor flags remain recorded booleans. The full
repository inventory belongs to the separate package audit; this does not prove
complete language conformance, bootstrap or whole-distribution reproducibility.
