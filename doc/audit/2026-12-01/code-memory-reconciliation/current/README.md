# Code-memory integration package checkpoint

This evidence-only checkpoint preserves the full combined package built from clean `338200d429b1778e0215836b32de5890b38a3362`, Git tree `8476d08cf3eb6eaea2f23766566b653094312d72`. It includes corrected PR #68 at `e52c5fe6`, the external main/#96 integration, and the unchanged MIPS continuation.

The package has 146 files, 23 targets and 148 language/target pairs. Its ZIP is 11,468,065 bytes, SHA-256 `7257df1720ba02e4705d1e9d5339006d6f7465f5968086b38f7d0bdc1305aaf9`. `manifest.json` and `build-receipt.json` record the exact clean source and build/tool inventories. `build-and-mips-evidence.tar.xz` retains the full build log and 12/12 MIPS generation controls.

## Completed local qualification

All of these results are bound to clean `338200d4` and the package above:

| Check | Result |
| --- | --- |
| Native/WASM assembly | 87/87 controls, including 12 code-window/library cells with independent placement checks |
| Five affected targets, native/Node | 120/120 compilations per host, 120/120 byte comparisons, 120/120 checked executions per host, zero unexecuted cells |
| Five native suites | 317 positive executions, 21 explicit capacity exclusions, two existing skips, zero failures |
| RAM contract | 45/45 boundary cases and 5/5 startup contracts |
| Interrupt frame | 40/40 controls |
| Pascal output | 18/18 cases |
| Compact language profiles | 104/104 controls |
| MIPS generator | 12/12 repeatability controls |

`qualification-evidence.tar.xz` retains all raw commands, logs, receipts, native images and the 240 native/Node matrix images. The individual JSON summaries and `independent-artifact-audit.md` are also available directly. The audit verifies all 146 package files, 638 native files, 542 embedded payloads and the metadata-only normalization of 218 archives (16,913 members).

Compared with the retained earlier native receipts, six previous capacity outcomes now execute successfully on each small board: setjmp, NestProc, OpenArray, Set100, constfold and floatbench.c. The comparison retains exact per-case outcomes; exclusions were not silently reclassified as positive executions.

## Subsequent main integration

After this qualification, PR #97 merged independently into main at `ce8e09ba` (14:16:03 UTC). Its PDPV7 signal-error change is outside the recorded `338200d4` source and is being integrated separately. This package and its passing receipts retain their original scope.

## Required remote gates

The archived CI observation spans 14:11:17–14:12:05 UTC on 1 December 2026. Each candidate has ten actual required jobs: #68 has two running/eight queued, and #93 has one success/three running/six queued. Four intentional duplicate-event skips per candidate are listed separately. No current-candidate failure was observed; all required current-head CI, including full browser matrices, remains mandatory. Main is `f3c8709f`; default is `92e02dc9` at that observation. No implementation merge or default alignment was performed by this continuation. The evidence branch is archival, not a merge candidate.


The preceding complete 592-cell native/Node matrix remains explicitly bound to pre-#96 source `c8d8746c` and is preserved separately under `doc/audit/2026-12-01/main-reconciliation/current/`. It does not certify the newer code-memory implementation.

See [the integration report](https://github.com/CrispStrobe/ack/blob/e52c5fe652ecda29d32e3fe29605de5f56a63deb/doc/WASM-CODE-MEMORY-RECONCILIATION-2026-12-01.md) in implementation commit `e52c5fe6` for the 13-write buffer correction and the retained before/after controls.
