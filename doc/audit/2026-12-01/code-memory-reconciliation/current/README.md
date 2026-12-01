# Code-memory integration package checkpoint

This evidence-only checkpoint preserves the full combined package built from clean `338200d429b1778e0215836b32de5890b38a3362`, Git tree `8476d08cf3eb6eaea2f23766566b653094312d72`. It includes corrected PR #68 at `e52c5fe6`, the external main/#96 integration, and the unchanged MIPS continuation.

The package has 146 files, 23 targets and 148 language/target pairs. Its ZIP is 11,468,065 bytes, SHA-256 `7257df1720ba02e4705d1e9d5339006d6f7465f5968086b38f7d0bdc1305aaf9`. `manifest.json` and `build-receipt.json` record the exact clean source and build/tool inventories. `build-and-mips-evidence.tar.xz` retains the full build log and 12/12 MIPS generation controls.

The new assembly gate has 87 controls, including independent code-window placement checks. Fresh affected-runtime and five-target native/Node results are being finalized; subsequent evidence updates preserve their actual status. All required current-head remote CI, including full browser matrices, remains mandatory. This archive branch is not an implementation merge candidate.

The preceding complete 592-cell native/Node matrix remains explicitly bound to pre-#96 source `c8d8746c` and is preserved separately under `doc/audit/2026-12-01/main-reconciliation/current/`. It does not certify the newer code-memory implementation.

See `doc/WASM-CODE-MEMORY-RECONCILIATION-2026-12-01.md` in implementation commit `e52c5fe6` for the 13-write buffer correction and the retained before/after controls.
