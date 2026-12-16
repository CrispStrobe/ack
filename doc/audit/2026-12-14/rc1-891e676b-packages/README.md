# Package evidence for fixed rc1 source 891e676b

This directory retains package-provenance observations for source
`891e676b8a97a133aae49a0d0fa030cb2c0bb7a4`, complete tree
`06c3fa36e86f3a44ef155035c48090ca208c4cd8`, from
[release rehearsal 49237808513](https://github.com/CrispStrobe/ack/actions/runs/49237808513).
The [publication handoff](../release-publication-891e676b.md) records the
current qualification and remaining gates.

## Terminal retry outcome

The [blocked closeout](reports/blocked-closeout.json) records two terminal
failed attempts. Apple Silicon never acquired a runner in either attempt;
its job IDs are `151477056684` and `151498743166`. All other native package,
Wasm and target jobs passed. The [first](../release-891e676b-arm64-ui-observation.json)
and [retry](../release-891e676b-arm64-retry-ui-observation.json) public UI
annotations separately record runner acquisition errors, internal service
errors and macOS arm64 capacity constraints.

GitHub carried eight successful executions into canonical attempt-2 records
with new job IDs. Their complete step records, execution timestamps and
runner observations match the original executions; they were not run again.
All 26 original job objects and the 13 canonical latest objects are retained.

The second staging job succeeded and produced artifact `16732261024`:
66,978,698 bytes, ZIP SHA256
`a03a950d30566c5bfe47837d321002aa2c6f5f2df26a584f28831dbf85807b8a`.
Its 18 extracted files are byte-for-byte identical to the first partial stage.
Both distinct ZIP identities remain in the unfiltered 12-record artifact
array under the same staged name. The existing partial-stage identity binding
therefore applies to those identical payload bytes in both partial stages.

The [blocked-evidence manifest](reports/blocked-evidence-file-set.json)
retains 28 files totalling 345,722 bytes, including both terminal attempts,
original latest/all jobs, the unfiltered artifact listing, full source CI,
stage-2 download/ZIP inventory, helper code and the blocked closeout receipt.
The earlier partial evidence is unchanged within that set.

Complete qualification remains blocked. The historical complete verifiers
are unchanged and were not invoked with filtered or fabricated final inputs.
The retained duplicate names prevent the unchanged full-list download gate
from passing. Resumption requires separately reviewed retry-aware verification
that preserves all originals and selects exact artifact IDs, or a new clean
rehearsal whose actual new bytes pass the unchanged gate. Neither the missing
arm64 package nor any earlier cancellation is hidden.

## First staging attempt

Original artifact `16730772349` contains the Linux, Windows and Intel Mac
packages, both Wasm archives, target receipt and rendered release notes.
Its 66,978,698-byte ZIP has SHA256
`4d7ecc34b32972edb2a8ced2ce5d920d40ae2b69b8098a186753497bdd8dbda7`.
All 18 extracted files match the original ZIP; `SHA256SUMS` lists 16 payloads.
The exact [missing-assets record](reports/partial-stage/missing.md) identifies
macOS arm64 as absent. The arm64 job never acquired a runner.

The [partial-stage binding receipt](reports/partial-stage-replay-binding.json)
verifies every staged checksum and eight direct byte comparisons:

- Linux archive, manifest and companion checksum file.
- Main Wasm archive, manifest and build receipt.
- External-EM Wasm archive and manifest.

The Linux and main-Wasm comparisons connect the staged files to the
separately retained [Linux SDK replay](../linux-sdk-891e676b-replay.md) and
[Node replay](../rc1-891e676b-node/README.md). Their execution receipts retain
their own identities and scope. The external-EM comparison establishes byte
identity only; it is not additional fresh Node execution. Its build receipt stays with
the original Wasm companion evidence because the stager does not publish it.
Rendered notes equal the frozen-source rendering plus the stager's prescribed
missing-arm64 notice.

This is a passing partial-stage identity check. It does not establish a
complete SDK set or replace the unchanged full package/download verifiers.
Complete qualification still requires successful arm64 and final staging
results, all 19 staged payloads and the full set of platform receipts.

## Retained files and reproduction boundary

The [file-set manifest](reports/partial-evidence-file-set.json) records the
size and SHA256 of 11 retained files, totalling 44,373 bytes. It covers the
binding receipt; original checksum, notes and missing-assets files; the
original staged GitHub artifact object; exact outer-ZIP inventory and
collection receipt; normalized download identity; orchestration helpers;
and the unchanged-verifier/host provenance record.

The helper snapshots preserve the exact code used in this session. Their
paths identify the original work directory, clean candidate checkout and
Wasm/native replay directories. They are execution records rather than a
standalone installed command. Repeating their observations requires the
three original artifact ZIPs, exact extracted trees, original API records
and replay receipts at the recorded paths, or a separately identified
adaptation of those orchestration paths. The original source, artifact IDs,
bytes and acceptance conditions must remain fixed.

Checking this small file manifest establishes retained-evidence integrity.
Rechecking package payloads requires the original ZIPs identified by the
receipts; those large binaries are not duplicated in this directory.
The portable complete-audit commands are documented in the publication
handoff and use the unchanged verifiers under `doc/audit/2026-12-13`.
