# Retained full CI evidence for DOS386 matrix execution

This directory preserves selected **original CI artifact bytes** for source
`51c3e61b190763f50ec0fa6d0576d6bb7a2954ef`. The
[independent original audit](original-audit-summary.json) passed on the actual
Actions ZIP before selection. The selected archive has its own identity and
does not reconstruct or replace that ZIP.

The original run passed all 69 Wasm job steps. The separate
[CI records](../ci/summary.json) record all five applicable successful jobs at
the same source; the existing policy skipped the Windows and macOS jobs.
Those outcomes are distinct from the independent byte verification here.

## Original and retained identities

| Item | Identity |
| --- | --- |
| Source commit | `51c3e61b190763f50ec0fa6d0576d6bb7a2954ef` |
| Source Git tree | `ec3fb965a7abba79721e8fc7394036617c1fba5d` |
| Source inventory | 9,530 entries; SHA-256 `50231e4a93615281f3fd17b208858b439fc3c0d603bdcbf75fe473ed066840f2` |
| Workflow run | [47036602915](https://github.com/CrispStrobe/ack/actions/runs/47036602915), attempt 1 |
| Original artifact | `15687554174`, `ack-wasm-targets-51c3e61b190763f50ec0fa6d0576d6bb7a2954ef` |
| Original ZIP bytes | 208,792,630 |
| Original ZIP SHA-256 | `1d6d1f5463247a6a17c7cfba0b0055e88103fbe64445e989ff91ea1b9560a41d` |
| Original file membership | 38,710 regular files; 582,448,757 uncompressed bytes; no explicit directory entries |
| Selected tar.xz bytes | 61,947,192 |
| Selected tar.xz SHA-256 | `564cb8fa54c05e119ee130488416f1ad4bb7b43d1d23eaee529e176b2e9fced9` |
| Selected membership | 24,476 original files; 455,835,425 uncompressed bytes; 5,247 synthetic parent directories |
| Archive parts | Eight ordered parts; seven of 8,000,000 bytes and one of 5,947,192 bytes |
| Omitted membership | 14,234 original files; 126,613,332 uncompressed bytes; each has a digest and an omission reason |

[artifact-metadata.json](artifact-metadata.json) is the unchanged public
GitHub API response identifying the original artifact, run, source, size and
digest. It contains no temporary download URL.
[archive-parts.json](archive-parts.json) identifies every selected archive
part and the assembled bytes. The original 208,792,630-byte ZIP is not copied
into this Git directory.

## Qualified observations

Each full matrix host contains 592 unchanged compilation cells, with
460 passed executions and 132 explicit execution exclusions. Node, Chromium,
Firefox and WebKit each produce 592 artifacts identical to their corresponding
native artifacts. Browser-produced DOS programs execute in the native DOSBox
runner; this does not establish DOS execution inside a browser.

The independent original audit verifies 364 DOS execution observations:
52 DOS cells across seven retained native/hosted groups. That comprises
24 DOS86 cells and 28 DOS386 cells per group. DOS386 checks retain actual
CWSDPMI inputs, startup output, the four-byte DPMI probe result, readiness
marker, guest status, stdout and stderr. The independent audit also verifies
32 protocol groups and 16 real controls, including deliberate guest failures,
timeouts, installer failure, installer success without a host, and refusal to
reuse stale success evidence. Passing a rejection control does not make its
deliberately failing guest a successful program.

The remote legacy Occam gate passed **64 of 64** cases. The earlier local
attempts remain separately recorded as **failed 63 of 64** and **failed 62 of
64** in [local-51c3e61b](../local-51c3e61b/README.md). Their exact bounded
focused replay and unresolved timing diagnosis remain unchanged. This remote
pass does not relabel either local attempt or establish its timeout cause.

The full compiler ZIP has 146 files, 551 decoded filesystem payloads,
218 normalized archives and 61 Wasm modules. Its 13,682,862-byte archive has
SHA-256 `6a3698a6050d0274024787f0627159af337d79c4b05fef7289be1292f165a080`.
The separately built MIPS ZIP has 58 files, 103 payloads, 10 normalized
archives and 17 Wasm modules; its 1,714,990-byte archive has SHA-256
`4afe264edccab0b1f391b4ea4b561492b3323652d57ea2c2d2530e65fb2c85b9`.
All 103 common payloads and 17 common Wasm modules match between those builds.
Both source manifests identify the same clean source commit. The
[predecessor package comparison](../audit/package-comparison/comparison.json)
separately compares actual delivered package bytes while preserving their
distinct provenance manifests.

EM archive regeneration retains and verifies 2,460 members, 34 archives and
2,528 scheduled/executed recipes. All 34 raw archives changed, while ordered
member payloads, zero padding and normalized package identities passed.
The underlying before/after/rebuilt tarballs remain available for this check.

## What is retained

Selected files keep their exact original ZIP paths:

- Complete `wasm/targets/chromium/`, `firefox/` and `webkit/` trees, including
  original host reports, compiled artifacts, DOS runner preparation and raw
  guest observations.
- Complete `wasm/dos-execution-controls/` and `wasm/occam-dos/`, and the
  original `wasm/dos-test-deps/provisioning.json`.
- Both compiler ZIPs, both build receipts, both complete `package/` trees,
  the exact `wasm/ack-wasm-cpm.zip` alias, isolated MIPS `targets-node/`, and
  both original build logs.
- The entire `wasm/em-library-reproducibility/` tree. This includes source
  inventories, source and pipeline evidence, all rebuild plans/logs and
  `baseline/native-members-and-archives.tar.gz`,
  `outputs-after-attempt.tar.gz` and `rebuilt-archives.tar.gz`.
- All **93** original `qualification.json` reports, including reports whose
  other raw files are outside this selected scope.

[retained-files.json.gz](retained-files.json.gz) is the complete included
inventory, with byte counts, SHA-256 hashes, modes, ZIP metadata and selection
categories. [omitted-files.json.gz](omitted-files.json.gz) accounts for every
remaining original file with the same original identity fields and an explicit
omission reason. Together they partition the original files exactly once.
[selection.json](selection.json) records the selection rules and counts;
[selection-review.json](selection-review.json) records the independent scope
review.

The omitted files are raw evidence from other qualification families. Their
qualification reports remain available, but this selected archive does not
claim deep replay of those omitted families. The inherited top-level report
scan records 65 explicit `status: passed` values, 22 explicit `passed: true`
values, and eight reports with neither field. Some reports have both fields;
these counts are not disjoint pass totals.

## Verification and modes

The original audit independently read every original ZIP member and bound the
complete inventory to its passed summary.
[original-files.json.gz](original-files.json.gz) and
[original-audit-summary.json](original-audit-summary.json) are copied unchanged
from that audit. A separate retention pass rehashed every original member and
required its complete inventory to match the audit's inventory exactly.

The archive writer uses sorted directory paths followed by sorted file paths,
PAX tar, xz preset 6, zero uid/gid/mtime, and the original ZIP Unix permission
bits. The ZIP has no directory entries, so parent directories are explicitly
inventoried as synthetic mode `0755`. Selected original files have modes
`0644`, `0744` or `0755`; no executable bit is inferred or discarded.

After writing, the archive and original ZIP were reopened independently.
Every selected file's archived bytes, SHA-256, length and mode were compared
against the original ZIP. Membership, directory metadata, archive ordering
and part reassembly were also checked. The auditor independently compared
all selected modes and ZIP metadata against the original container in
[selected-metadata-review.json](../audit/full-artifact/selected-metadata-review.json).
[retention.json](retention.json) records these checks and all inventory
identities. It describes retention verification; qualification statuses remain
in their original reports.

## Portable retained replay

Use the [historical replay worktree](../../../README.md), which contains the
archive parts and pinned source history. The verifier reads fixture and
source expectations through Git at the explicit revision, without importing
the production DOS result evaluator.
Choose an output path that does not already exist:

```sh
python3 doc/audit/2026-12-03/dos386-matrix/audit/replay-full-retained.py \
  --repo "$PWD" \
  --revision 51c3e61b190763f50ec0fa6d0576d6bb7a2954ef \
  --evidence-dir doc/audit/2026-12-03/dos386-matrix/remote-51c3e61b \
  --output /tmp/ack-dos386-retained-replay
```

The wrapper verifies every part and inventory, reassembles the selected
archive, extracts only validated regular files/directories with their recorded
modes, and binds every selected file to the independently audited original
inventory. It requires every original qualification report and reruns the
full matrix, DOS, Occam, package and EM byte checks from the retained files.
It also compares the delivered predecessor package and records the exact
original-member read set used during replay. See the
[audit instructions](../audit/README.md) for the independent verifier scopes.
The [recorded portable replay](../audit/full-retained-replay/summary.json)
passed on its first attempt. Its exact audit read set contains 10,686 original
members totaling 373,240,243 bytes; every one is present in this selected
archive and bound to the original inventory. Additional selected files retain
the complete evidence trees described above.
This is a retained-byte replay, not a new compiler, emulator or browser run.
It cannot recheck the absent original ZIP container's CRCs; those checks belong
to the preserved original full audit.

To assemble the selected archive without extracting it, use the listed part
order and verify its distinct digest:

```sh
cat doc/audit/2026-12-03/dos386-matrix/remote-51c3e61b/retained-evidence.tar.xz.part0[1-8] \
  > /tmp/ack-dos386-retained-evidence.tar.xz
sha256sum /tmp/ack-dos386-retained-evidence.tar.xz
```

Expected SHA-256:
`564cb8fa54c05e119ee130488416f1ad4bb7b43d1d23eaee529e176b2e9fced9`.
The portable wrapper is the preferred path because it verifies individual
part identities, complete membership and permissions as well as that digest.

## CWSDPMI publisher source and notices

The original guest evidence includes the actual external CWSDPMI binary and
deliberate substitute installers used by negative controls. Supplementary
publisher source and notices are under [cwsdpmi/](cwsdpmi/), **outside** the
selected original-member archive and both original-member inventories.
They are not represented as original Actions artifact members or added to the
compiler/application packages.

[cwsdpmi/origin.json](cwsdpmi/origin.json) identifies the pinned publisher ZIP,
the exact nested `SOURCE/CWSDPMI/SOURCES.ZIP` source location, and the retained
source/notice hashes. `COPYING.CWS`, `COPYING`, `CWSDPMI.DOC`, the package LSM
and version metadata are retained verbatim. The complete original nested
source ZIP is included. These documents state their own conditions.

Host DOSBox-X, the Emscripten SDK and host shared-library binaries are not
retained here. Their source-bound provisioning and execution identities remain
in the original receipts. The original full CI artifact does not contain the
complete native staging tree; its toolchain identities and package relationships
are checked from the retained source-bound receipts. Physical hardware, other host operating systems,
the 132 unexecuted target cells and omitted raw qualification families keep
their existing limitations.
