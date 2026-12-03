# W64 final-composition host and Wasm evidence

Observed through `2026-12-03T18:00:03.621Z`; workflow metadata was checked again at `2026-12-03T18:01:57.925Z`. Both tracked workflows are terminal. Full Wasm and Windows passed; the fresh macOS job was cancelled before any steps, leaving the aggregate native workflow marked **failure**. This is not an all-hosts-passed declaration.

## Sources

- Push workflow source: `2bb507e47fb596ac3484b3312cafc6d5ddc727f9`.
- Original PR checkout for this workflow run: `53493b99d0c7ebe9825f8f5f2930c0461c54d8b4`. Windows retained evidence confirms the actual checkout.
- Independently compared Git tree: `beb057a9e7f3204e1446e94450f2329f678ad632` for both source commits.
- Later documentation-only checkpoint `ea129f119539f2d4b784058c444cd88123d2fdd0` is separate from these workflow source identities. Its preservation proof belongs to the source-composition evidence.

## Workflow observations

| Gate | Run / job | Observed outcome |
|---|---|---|
| Full Wasm | 47157505095 / 144435459770 | Success; all 71 retained job steps succeeded |
| Windows native-host workflow | 47157527451 / 144435546248 | Success; retained artifact verified |
| macOS native-host workflow | 47157527451 / 144435546006 | Cancelled before execution; zero steps |

The full Wasm run passed extracted-package source/data-model checks, the external-EM route including the native PC86 emulator, the complete Node/three-browser target matrix, editor downloads, i51 compatibility/demo, runner and embedding controls, disconnected startup/compile/CP/M execution, exact EM-library rebuilds, and a fresh MIPS package. Terminal steps are retained in `wasm-47157505095.json`.

Its artifact 15756229195 is 209,050,755 bytes; GitHub reports SHA-256 `83a3311ba929bd07f926d0e4a33be0253c065a73f0775050cbc2b44ab5f59079`. This monitor retained API metadata only; the large ZIP download and independent package audit are owned separately.

## Independently checked Windows artifact

- Raw ZIP: `w64-windows-15755948179.zip`, 868,833 bytes, SHA-256 `699a853882b33ef15fb0fece9b3e9b3b9009e3806c3342cb2ff4b9b6f2e8ad68`; digest matches GitHub metadata.
- All 145 frontend cases passed: 48 required rejections and 97 acceptances. Independently hashed 145 source files, 145 stdout streams, 145 stderr streams and 97 readable-EM outputs.
- Both process controls passed; four retained streams and the expected timeout/process-tree cleanup evidence were checked.
- Actual checkout is `53493b99d0c7ebe9825f8f5f2930c0461c54d8b4`. Raw tree is **null**, raw status is **`?? ack-setup.exe`**, and the tracked-diff digest is empty. The report is not described as a clean worktree, and the independent Git tree comparison does not populate its missing tree field.
- The harness and process-control scripts match the Git source. The 41 compiler-file fingerprints are stable before/after; this audit did not independently rehash the compiler binary contents.
- Explicit host OS is `nt`; no host architecture is inferred. `linux386` in the constant report identifies the cross-target. No native target runtime execution was requested.

Detailed results are in `windows-constant-verification.json`; raw checkout provenance is separately retained in `native-checkout-sources.json`.

## macOS cancellation boundary

The terminal Mac job has zero executed steps and no retained Mac artifact. Its log endpoint returned HTTP 404 `BlobNotFound`; the public Actions page was unavailable through the lookup tool. No explicit cancellation reason was obtained. There is no observed compiler/test execution to classify as a compiler failure, and no actual Mac checkout to report for this attempt. `macos-cancellation-observation.json` preserves the API responses; `macos-job-144435546006.json` preserves the terminal job. The earlier queued state is separately retained as a historical observation in `macos-queue-144435546006.json`.

The prior successful Mac compiler-diagnostics evidence remains bound to actual checkout `6f155abf4fc4708f4d09c2331b51120bd5524730`, tree `ce4efc81afd9649b3239dcb3f6f85f074d0fb44e`. A separate source-composition review may assess unchanged native inputs; this monitor does not turn that earlier result into a newly executed final-source Mac job.

## Scope

This checkpoint records CI observations and a bounded audit of retained native frontend/process evidence. It does not claim delivery of full-EM integer64, wide addresses, or native64, and it does not relabel the older a8/6f qualification as this combined-source run.
