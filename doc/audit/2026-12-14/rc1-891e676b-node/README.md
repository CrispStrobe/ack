# Fresh release Wasm package: Node replay

## Published evidence layout

This repository directory contains this guide, `replay.json`, the two helper
scripts, `node-replays-retained.tar.gz` and its checksum receipt. The archive
contains the full evidence layout described below: `commands/`, `replays/`,
`source-inventory.json.gz`, `package-verification.json`, original API metadata
and package manifest/build receipts. Extract it into a new directory to read
those files. Its own original `README.md` is preserved unchanged; this section
and the original-package location clarification below describe the published
copy, including a clarification of the per-suite retention failure boundary.
The original runtime archives and extracted package are not in Git.

## Replay outcome

The complete fresh replay passed for candidate `891e676b8a97a133aae49a0d0fa030cb2c0bb7a4`.
The run began `2026-12-14T08:00:35.797947+00:00` and completed `2026-12-14T08:06:14.173799+00:00` (UTC).
All commands returned zero. `replay.json` is the overall receipt; per-suite
command arguments, start/end timestamps and unmodified stdout/stderr are under
`commands/`.

## Observed scope

| Suite | EM22/EM44 executions | Explicit EM24 refusals | Controls | Core-bearing fixture results independently checked |
| --- | ---: | ---: | ---: | ---: |
| em64-cui | 517 | 275 | 5 | 279 |
| em64-ciu | 448 | 233 | 5 | 234 |
| em64-integer-float | 624 | 312 | 5 | 426 |
| em-float-convert | 544 | 272 | 5 | 282 |
| em-float-int | 777 | 414 | 5 | 348 |
| **Total** | **2910** | **1506** | **25** | **1569** |

These are fresh **Node-only** observations from the original release package.
EM24 was refused with `UNSUPPORTED_OPTION` and was never counted as Wasm
execution. The source-bound native CUI and CIU suites also contain 12 FRA-only
checks each that are outside their public `runtimeCases`; those 24 checks are
not relabelled as Node executions.

The five controls in each suite check deliberately wrong status/output,
missing/corrupt/extra core files and wrong traps, wrong ignore masks, fresh
state following an interpreter refusal, and fresh files/repeated use of one
runner. The existing public runner uses workers for EM execution.

This replay does not repeat Chromium, Firefox or WebKit, qualify compiler
frontends, or establish that the overall release CI workflow succeeded.
Historical browser/front-end results retain their original source scope.

## Exact source and runtime identity

- Revision: `891e676b8a97a133aae49a0d0fa030cb2c0bb7a4`.
- Git tree: `06c3fa36e86f3a44ef155035c48090ca208c4cd8`.
- Complete source inventory: 11117 files,
  SHA256 `f809a1b0eb4ade610bb0e5efb5f06285996cb15edcf853f7e8647391c2e5729e`.
- The full Git blob inventory equalled the clean working-source inventory at
  both boundaries. `source-inventory.json.gz` retains the full inventory.
- Original GitHub artifact: `brickwright-ack-wasm`, id `16729200006`,
  release run `49237808513`.
- Original artifact ZIP: 19433490 bytes,
  SHA256 `48b30ecd046157bba0221e40120b4e2021eb1e3b3d271914e50696e826c531d0`.
- Main package ZIP: 17970913 bytes,
  SHA256 `3049a14b83785cea93fd9eaab573b3ae379b8951a24084a0c3f33d6b38d5e3b7`.
- Exact outer and inner package manifest: SHA256
  `7423a8b7923d7263fc031817d0991c7058f48e30d915e2a9b0d1d6c1fe88d06d`.
- Node: `v24.24.0`, executable SHA256
  `564f3d4289b0ce68b048c6ec3555e7b37154ff4419409c7f1319ab211609d9cd`.

The untouched original artifact API response is retained as
`original-artifacts-api.json`; its selected record, the run/head identity,
API size/digest, all 11 outer ZIP entries and both checksum lists were checked.
All 165 package payload files plus the manifest were checked against the inner
ZIP and extracted files, including regular-file type, exact bytes and mode
0644. The build receipt's source, archive and manifest identities matched.
`package-verification.json` records every checked package member.

No package runtime was rebuilt or modified. `replay.json` records actual Node,
Python, test-script, harness and verifier identities, and repeats package,
source, Node and qualification-code checks at the end.

## Fixture and result chain

The fixtures came from the newly passed installed-Linux SDK replay at
`/tmp/ack-rc1-891e676b-replays`, one directory for each suite in the table.
Those native reports and independent oracle receipts are retained separately
by the installed-SDK audit. This evidence binds every native report by SHA256;
`runner-cases.json` retains each exact EM image, expected result and image hash.
Each image hash/model was checked against its native execution receipt. Package
source identity equalled both the current complete source and each native
report's stable source identity.

The unmodified source tools executed the tests:

- `scripts/test-wasm-em64.py`
- `tests/wasm/em64-values.mjs`

The orchestration helper is `replay_release_node.py`. It invokes the Python
script with `--package`, `--native-report`, `--output`, the explicit Node path,
and `--timeout 1800`. It passes no browser options. Exact invocations are in
`commands/*.json`; the helper itself is retained with its run-time hash.

## Core-body omission and its limit

Before omission, the unchanged public harness verified full returned core
bytes. The orchestration helper additionally called the source-neutral
`core_check` function from the unchanged
`doc/audit/2026-12-13/verify-em64-ciu-corrected-public.py`, then checked each
fixture's additional FRA-defined, FRA-size and stack-extent requirements.
This checked header syntax and safe integers, model, image text identity,
register ordering/bounds, ignore mask and exact body length. No historical
source constants were overwritten or invoked as a substitute for this run's
source/package binding.

For every successful suite, `qualification.json` and `node-raw.json` originally
held duplicate returned-core bodies. They were replaced only after successful
validation by explicitly labelled `qualification-retained.json` and
`node-retained.json` derivatives. `core-ledger.json` retains each omitted core's
SHA256, byte count and numerical registers. `retention-receipt.json` records
original report sizes/hashes, derivative sizes/hashes and the exact operation.
There were 1569 unique core-bearing fixture rows
and 3138 removed body occurrences across the
two original report copies. Controls may perform additional trap executions;
the table counts retained fixture rows only.

The omitted original report and core bytes cannot be reconstructed or fully
reverified from these derivatives. Their identities and the recorded original
validation are preserved. A failed suite command or that suite's pre-retention
validation leaves its original output intact. Final source/package/tool checks
run after successful suites have been retained; no failure occurred in this run.

## Retained bundle and reproduction

`retain_release_node.py` creates the evidence archive, checking completed
status, derivative hashes, member bytes and absence of returned core bodies.
The archive includes raw API metadata, exact package manifests/build receipts,
source inventory, helpers, commands, fixture payloads, derivatives and omission
receipts. `retained-manifest.json` inventories every evidence file; the archive
has a separate SHA256 receipt.

The evidence bundle deliberately does not duplicate `original.zip`, either
inner package ZIP, or the extracted runtime payload. Their exact identities
are retained. The original bytes remain in the session's original work
directory, `/tmp/ack-rc1-891e676b-wasm`, for the separate final staged-package
comparison; that transient directory is not part of this published evidence.
To repeat execution, supply the
exact original artifact and member files, a fresh base/output directory, the
clean fixed source, the separately retained fresh native fixture directories,
and the installed-SDK helper specified by `--native-helper`. The wrapper will
refuse an existing replay output and will reverify identities before running.
The existing native helper is retained by the separate native replay bundle;
its exact hash is in `replay.json`.
