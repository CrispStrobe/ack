## Why
The capability API needs source-bound EM word/pointer sizes and C storage layouts so consumers can distinguish EM24, EM44 and wide values from wide addresses.

## Changes
- Derive the declared default models of all 23 native targets from their actual descriptors and frontend contract.
- Export versioned metadata with defensive copies, legacy-package compatibility and descriptor-byte verification before compilation.
- Reject inconsistent models, stale hashes, aliased paths and unreviewed layout overrides.
- Preserve HTTP compilation through a worker-safe SHA-256 fallback.
- Generate a checked reference table and retain a real layout/link gate with deliberate frontend-refusal controls.

The native driver still owns compilation and linking. Broader arithmetic semantics, complete W64 support and consumer adoption remain separate work.

## Current source and integration gate

Published SC01 [b41bc840](https://github.com/CrispStrobe/ack/commit/b41bc840e517ec1abeb1805c1c74e44492d357b4), tree `2ef7a649f817b55fd67773350e97ce6fc2788961`, merges the DOS-aware storage checkpoint `0f35b2f2` with main [81627ade](https://github.com/CrispStrobe/ack/commit/81627adeed23d4f65bbe4de2fd6b3b76e74d815f). It preserves #145/#147's native/Wasm DOS86 routes and the later #146 i51/libc/linker changes, while retaining the complete storage model and DOS capture repair inputs.

All twelve #146 files match main exactly; the merge required no source adaptations. Those new compiler/package inputs require fresh qualification. The complete candidate is W64 [68ea90ee](https://github.com/CrispStrobe/ack/commit/68ea90ee35ea307e9a7d95fd6a3e03864f769403), tree `50332b29b07e97d3fb745a96b21e63cff1894ad8`, in #134.

The combined W64 review branch (#134) now ends at documentation-only commit [5d761e53](https://github.com/CrispStrobe/ack/commit/5d761e53bfd296d1a7b65bbce55cebf550f1e4c2), tree `c332a7ed75d4a6c096c48e6dff6be16c569f7bac`. It updates five Markdown status files; all **9,542 non-Markdown entries** exactly match implementation source `68ea90ee`. The runs and package identities below remain bound to that implementation source and each job's actual executed checkout, not relabelled as the documentation head.

Normal combined-source CI has been requested: [Wasm 47175844407](https://github.com/CrispStrobe/ack/actions/runs/47175844407), [Linux 47175844406](https://github.com/CrispStrobe/ack/actions/runs/47175844406), [numerical 47175844409](https://github.com/CrispStrobe/ack/actions/runs/47175844409), [consumers 47175844509](https://github.com/CrispStrobe/ack/actions/runs/47175844509), and [native PR hosts 47175863337](https://github.com/CrispStrobe/ack/actions/runs/47175863337). These were pending/queued at request; skipped or queued jobs are not passes. SC01's checkpoint uses `[skip ci]` to avoid duplicating the full combined-source run.

**This PR remains draft pending the latest integrated gates and retained-artifact review. No merge or compatibility-default alignment is claimed.** Earlier `9a850f69` workflow requests remain historical; current package and actual job checkout identities must be established separately.

## Earlier DOS reconciliation controls

The following controls were collected at `0f35b2f2` / `9a850f69`. Their tested files remain unchanged in the latest source; the new #146 compiler/linker payload still needs current-source CI.
The incoming shared DOS helper could return success after ten seconds despite a 0.25-second deadline when an exited parent left a descendant holding its pipes. The reconciliation fixes that reproduced regression: one deadline covers process completion and pipe EOF; owned POSIX groups are cleaned up even after leader exit; incomplete capture is an explicit failure. Existing capped prefix and total-byte accounting remain.

[Immutable reconciliation evidence](https://github.com/CrispStrobe/ack/tree/8f372249e3285a55c63449bb0f5dccdcd95fddca/doc/audit/2026-12-03/w64-integers/reconciliation/dos86-integration) retains:
- **134 metadata controls**, including the DOS86-only subset, inconsistent 2/4 and 4/4 layouts, missing encoder, and EM44 refusal.
- **63 Python build/model/package methods**, the generated 23-target table, 50 target-API controls, 22 request controls, 44 external-EM request controls and 20 offline controls.
- **37 DOS protocol/capture controls** and the exact before/after failure: the fixed probe returns in about 0.251 seconds, preserves parent output and leaves no owned group alive.
- **Seven live DOS86 controls**, including six actual DOSBox-X executions and stale-directory rejection. The authenticated historical `51c3e61b` compiler assembles only the test launcher; this does not qualify current W64 code generation. All 770 historical compiler-package entries, 74 DOSBox library fingerprints and 75 retained output files were checked.
- **23 live test-overlay controls**, including readable DOS86 O0/O1 compilation and COM-form checks. The overlay uses authenticated `2bb507e4` compiled payloads, current API/derived metadata and 149 unchanged other payloads. It has no clean-source claim and is not a fresh rebuilt package. No compact DOS86, native-byte parity, DOS guest execution or browser DOS runner is claimed by this overlay.
- Independent source composition confirms unchanged native/W64 implementation and preserved SC01 bindings. Changed wrappers, runner and test inputs still require the new integrated gate.

## Earlier completed source-bound results
At `2bb507e4` / same-tree actual PR checkout `53493b99`, Linux, numerical, both consumer modes, full Wasm and Windows passed. [Original reports and independent audits](https://github.com/CrispStrobe/ack/tree/3c037a510145c7510e0e64c3490d8bb846172667/doc/audit/2026-12-03/w64-integers/reconciliation/pc86-integration/completed-2bb) verify 150 package payloads, 551 filesystem payloads, 24 descriptors, 46 positive layout links and 46 genuine frontend refusals. The complete matrix retains 592 compilation cells, 460 checked native-runner execution outcomes and 132 explicit exclusions per compiler host; 2,368 hosted binaries matched native bytes.

Windows passed 145 frontend and two process controls. The Mac job was cancelled before executing any steps, leaving the native workflow aggregate at failure. The earlier successful Mac run at `6f155abf` supports only the documented unchanged-native-input composition; it is not an exact-final Mac or current-environment pass. Raw Windows tree=null and generated-file dirtiness remain preserved.

The older `08dbcd67` package and its [independent reviews](https://github.com/CrispStrobe/ack/tree/c56b16884b758430c11905f5ef0ec30332575507/doc/audit/2026-12-03/target-data-models/em22-reconciliation/fresh-qualification) remain historical. Consumer-pin jobs compile `7afa32a0a0f13e865fa2e8104e442689005cd627` with the current harness; only fork-head jobs compile the candidate. Neither consumer lane establishes target execution.

Those earlier source/package identities do not qualify the new DOS86 composition by inheritance. #127 remains separate; merged #146 is preserved in the latest source without transferring its qualification identity. Broad SC01/W64 work remains open.


