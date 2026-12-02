# ACK 8ae423cd qualification and retained artifacts

This archival branch preserves the combined #108 candidate's qualification.
It is not a source merge candidate. The implementation remains on
`work/em-rebuild-process-cleanup-20261201`; documentation is prepared separately
on `docs/wasm-delivery-20261202` so evidence saves do not cancel its macOS retry.

## Exact source and original run

- Source: `8ae423cd8371c491ec2c30a438981b75627638c7`.
- Git tree: `85575a2e7007e6f088d93a0b6088f4af0f31c65c`.
- Independently reconstructed 9,132-entry source inventory:
  `2604b3ed14bef760b7b7561f1de47368bac05bf643a04bffdb066a2a40e83f28`.
- [Wasm run 46758550996](https://github.com/CrispStrobe/ack/actions/runs/46758550996),
  job `143040701001`: all 67 steps pass.
- [Original artifact 15555147087](https://github.com/CrispStrobe/ack/actions/runs/46758550996/artifacts/15555147087):
  188,418,875 bytes; SHA-256
  `5546af18c872dd7c974ee18d081df7b4176f0a76197c9b7c512b05baf56543c9`.

The scheduled continuation independently audited this same run at
[`3a2f28db`](https://github.com/CrispStrobe/ack/blob/3a2f28db737bd43643163db26406b5d9fd6345fc/doc/audit/2026-12-02/pr108-8ae423cd-ci-audit/summary.json).
These are multiple audits of one execution, not additional compiler runs.
This continuation additionally recomputes the complete source inventory,
checks explicit source-derived fixture oracles and 362 Occam runtime rows,
rehashes 595 tracked protected inputs, and retains reproducible byte evidence.

## Contents

| Path | Purpose |
| --- | --- |
| `ci-initial.json` | Actual job/step snapshot, original cancelled macOS job and queued retry |
| `local-controls/` | Fresh clean-source 23/23 process/harness control log and receipt |
| `package-audit/summary.json` | Compact package/source and retained-output audit result |
| `package-audit/audit.py` | Independent full downloaded-artifact verifier |
| `package-audit/raw-receipts.tar.xz` | 190 raw reports, fixture records, manifests and interpreter logs |
| `package-audit/retained-binaries.tar.xz` | All audited program/log bytes and native fixture inputs, 6,887 ordinary files |
| `package-audit/replay-retained-binaries.py` | Repeats 2,659 byte comparisons from the two compact bundles alone |
| `regeneration-audit/` | Independent 2,460-member/34-archive/2,528-recipe audit and complete relevant snapshots |
| `packages/` | Exact verified full and MIPS-only compiler distribution ZIPs |

The packages, raw receipts, regenerated-library snapshots and executable
evidence are kept in Git so Actions retention is not their only storage.
The complete 188 MB outer Actions ZIP is not duplicated here. Each retained
bundle has exact hashes and a member inventory; the verifiers disclose any
original inputs they cannot independently reconstruct.

## Verification scope

The full package has 146 non-manifest files, 550 target payloads and 148
language/platform pairs on 23 targets. Node, Chromium, Firefox and WebKit
each have 592 native-byte comparisons and 408 checked target executions;
184 cells per host remain explicitly unexecuted. The independent MIPS-only
package adds 28 native/Node comparisons with checked executions.

The downloaded evidence audit directly checks 2,396 matrix comparisons,
74 public compiler comparisons, 189 editor comparisons and pinned source
oracles. The durable replay repeats those 2,659 byte comparisons and checks
all 2,063 retained native fixture inputs without the original Actions ZIP.
The regeneration verifier checks all 2,460 member bytes, ordered normalized
archive contents and zero padding, exact recipe scope and protected inventories.

These audits verify retained bytes and execution observations. They do not
rerun the compiler or browsers. The local process-control log is new execution
of the 23 harness controls. Native executable availability, absent original
full build graph/headers, Occam stderr and terminal snapshots, physical
hardware and mobile/webviews retain the limitations in the detailed reports.
The source-specific macOS and final integration gates remain required.
