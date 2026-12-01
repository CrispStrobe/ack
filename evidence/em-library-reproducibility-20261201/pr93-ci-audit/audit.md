# PR 93 downloaded Wasm artifact audit

Status: **passed**. Artifact `15511770386`, run `46667492960`, source `35bbd33c26fc5123370a0db77d47266d4d37d9b1`.

This audit reads the downloaded ZIP in place; it does not rerun programs or extract the bulk payload.
It applies only to PR 93 source `35bbd33c`, not frozen PR 105 source `f67c4b5b`.

## Archive and package identities

| Item | Bytes | SHA-256 |
| --- | ---: | --- |
| Outer GitHub artifact ZIP | 179976707 | `b7ac07bfe082ac172bfd05c30a423633e02563ac510ce2bb98a2eb6f3c130e88` |
| Full compiler ZIP | 11465606 | `32185757334b6f66d57054bbb0d37345297e135eee4a34cbae27f7e05bc8ad35` |
| Standalone MIPS ZIP | 1701930 | `254398efe26a983243fe0083547a1fe941b9e70c61b041dec5fd9edd0e0daab7` |

Full manifest: `abd55eb94b21bd35f1795bc2486bbe9aa6ac03a5ee1251b74a1579a5995d05fc`. MIPS manifest: `c3e0c9ec41c73c85f9e39b6510b8a5665e0babf099f93e5dac6258aaf3e56244`.
Both build receipts and manifests identify clean source `35bbd33c26fc5123370a0db77d47266d4d37d9b1` and source inventory `d70b481da37ce81291d1a7a0811e146bcb994e02d43f8cb6818fe24014d3cfce`.
All 31952 outer members passed ZIP CRC reads; no bulk extraction was performed.
Full package: 146 verified files, 23 targets, 148 language/target pairs,
and 542 independently decoded filesystem payloads.
MIPS package: 58 verified files and 100 decoded payloads.
Every inner ZIP entry matches the retained package and its manifest. The compatibility ZIP equals the full compiler ZIP.

## Matrix and browser evidence

Native and each of Node, Chromium, Firefox and WebKit have 592 full-matrix compilations; every hosted host has 592 native byte matches.
Each host records 408 checked executions and 184 explicitly unexecuted cells, with no failed execution cells.
Three separately retained native matrices and four hosted matrices were checked, rehashing 4,144 executable artifacts.
The standalone MIPS matrix has 28 native and 28 Node compilations, 28 byte matches and 28 checked executions per host;
all 56 retained executables were rehashed. The generator receipt records 12/12 controls and the expected Git tree.

All three browser engines pass 14 target-editor controls with 63 rehashed downloads, 4 embedding controls with 9 downloads,
9 cold-offline controls with 9 downloads and 9 checked CP/M executions, and 3 lifecycle controls with 2 downloads.
Cold-offline receipts show a stopped listener, a restarted browser process, zero server requests after shutdown and no forbidden requests.
The six-language CP/M contract records 37 executions per native/Node/Chromium host and 77 API controls per hosted engine;
all 111 retained outputs were rehashed. The separate CP/M runner records 37 executions and 64 controls in each of four hosts.

Inspected all 88 qualification reports, checked recognized source/checkout revision and tree fields,
embedded manifests and complete package inventories where recorded, and rehashed referenced native qualification reports.
Standalone module/input hash fields outside those recognized schemas were not exhaustively audited.
Legacy detailed-result reports retain intentional rejection/nonzero controls.

## Boundaries

- This verifies retained bytes and recorded evidence, not a new execution of the compiler, browsers or target machines.
- The 184 unexecuted cells per full-matrix host remain explicitly unqualified for target execution.
- Per full-matrix host, 48 checked cells (24 PC86 and 24 Z80bench) have no guest exit status. PC86 observes expected output and the boot terminal loop before terminating the host emulator.
- Native compiler/emulator build identities are retained; their complete installed toolchains are not in this artifact.
- Current-source PR 105 at f67c4b5b and later decoder/request/offline/reproducibility changes are outside this source boundary.
- General language conformance, physical hardware, mobile webviews and whole-distribution reproducibility are not established.

## Files

- Artifact ZIP: `/tmp/ack-pr93-35bbd33c-artifact.zip`
- Detailed audit JSON: `/tmp/ack-pr93-artifact-audit-81210586afdf.json`

No identity or retained-evidence discrepancy was found.
