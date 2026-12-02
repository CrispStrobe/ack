# Integrated WASM artifact audit

This verifier is prepared for compiler source
`c97d283d8df9c5500991f0750dde1b30de3207ed`. It does not certify an artifact
until `audit.py` completes and writes a passing `report.json`. The original
predecessor verifiers remain unchanged on their archival branch.

`source-review.json` records the reviewed catalog and harness hashes. The
current catalog and independent fixture selection derive 592 cells per full
host, of which the configured CPU/interpreter runners must execute 408 and
explicitly leave 184 unexecuted. These are expected scope counts until the
current artifact is checked. Execution membership is checked per cell; matching
an aggregate count cannot hide a substituted executed/unexecuted cell.

## Verify the downloaded artifact

Supply the size and SHA-256 from independently retrieved GitHub artifact
metadata, together with the artifact and workflow IDs. The source revision
must match the exact reviewed source above.

```sh
python3 audit.py --artifact /absolute/path/artifact.zip \
  --repository /absolute/path/ack \
  --revision c97d283d8df9c5500991f0750dde1b30de3207ed \
  --artifact-sha256 EXPECTED_SHA256 --artifact-bytes EXPECTED_BYTES \
  --run-id WORKFLOW_ID --artifact-id ARTIFACT_ID --job-id JOB_ID \
  --output /absolute/path/audit-output
```

The audit checks outer and nested ZIP integrity, exact package membership,
every manifest file and decoded target payload, source identity and a freshly
recomputed inventory from pinned Git blobs. It independently selects matrix
fixtures and expected outputs, checks the exact required hosts and cells,
rehashes retained programs and native inputs, and directly compares each
hosted program with its native reference. Public compiler and actual editor
download bytes receive separate checks. Editor target, language, starter and
download membership are derived from the reviewed source catalog.

Current Occam rows now contain actual diagnostics and file output. The package
audit checks their literal diagnostic bytes, copied source snapshots and the
exact four-byte roundtrip files, in addition to the prior source, binary,
output and exit checks. Full original command-path binding and corruption
replay remain in the sibling `occam-audit` verification. EM library member,
archive and recipe evidence remains in the sibling `regeneration-audit`.

## Audit-logic regression controls

The preparation checkpoint `d8941f86474fbb8c7ee957fa9447ad774bfc5d63`
contained two weaknesses inherited from the earlier audit: omitting
`nativeCells` could skip the isolated MIPS receipt's deep check, and receipt
fields could override a non-PC execution's actual stdout/exit interpretation.
The repaired verifier requires every matrix provenance field, enforces all
four deep matrix checks, and binds CPU kind, normalization, boot-loop handling
and guest-output selection to the independently reviewed target contract.

Run `python3 check-corruption-controls.py` to repeat the minimized controls.
The script extracts the actual before/after clauses using Python's AST and
uses an unchanged Linux row and complete MIPS receipt from the identified
`8ae423cd` archive. All three positive controls remain accepted; eight
corruptions formerly accepted or skipped now fail. The original preparation
code, exact retained inputs, their hashes and detailed outcomes are preserved
beside the script. These controls demonstrate audit logic; they are not a
new compiler run or a complete re-audit of the predecessor artifact.

## Preserve and replay checked bytes

After the full artifact audit passes:

```sh
python3 preserve-retained-binaries.py --artifact /absolute/path/artifact.zip \
  --revision c97d283d8df9c5500991f0750dde1b30de3207ed \
  --evidence-dir /absolute/path/audit-output \
  --output /absolute/path/audit-output
```

The preservation step rechecks the artifact against the passing audit and
reads back every saved file. It writes `retained-binaries-summary.json`, which
identifies the resulting binary/source/file bundle. `report.json` identifies
the raw receipt bundle. These trusted, archived identities are explicit inputs
to the replay command:

```sh
python3 replay-retained-binaries.py --directory /absolute/path/audit-output \
  --revision c97d283d8df9c5500991f0750dde1b30de3207ed \
  --binary-sha256 BINARY_BUNDLE_SHA256 --binary-files BINARY_FILE_COUNT \
  --receipt-sha256 RECEIPT_BUNDLE_SHA256 --receipt-files RECEIPT_FILE_COUNT \
  --output /absolute/path/audit-output/compact-replay.json
```

These commands verify retained evidence. They do not execute the compiler,
browser or emitted programs again. Native compiler binaries absent from the
artifact cannot be independently rehashed. Browser/mobile/hardware and
cross-host reproducibility claims remain restricted to their separately
recorded qualification scope.

## Compare the independent consumer build

`compare-packages.py` binds the main and consumer packages to their successful
audit reports, rechecks every packaged file and decoded target payload, and
compares the actual bytes without normalization. It records exact manifest
field differences; only native executable/inventory hashes and the original
native payload hashes are classified as known provenance metadata. Other
manifest changes remain separately visible.

```sh
python3 compare-packages.py --main-package /absolute/path/ack-wasm-c97d283d.zip \
  --main-audit /absolute/path/package-audit/report.json \
  --consumer-artifact /absolute/path/ack-consumer-wasm-c97d283d.zip \
  --consumer-audit /absolute/path/native-audit/consumer-package-audit.json \
  --output /absolute/path/package-audit/same-source-comparison.json
```

The comparison also accepts `--consumer-package` for a previously retained
inner archive, checked against the consumer audit's exact package digest.
`--preserve-consumer-package` saves that inner archive when requested.
Agreement between these two builds is limited to this source and these runs;
it is not a compiler rerun or a general cross-host reproducibility result.
