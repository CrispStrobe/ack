## Problem

The first W64-1 audit found defects in ACK's existing C long-long routes: invalid constants could crash the host compiler, constant right shifts corrupted bits, large divisors produced wrong values or target signals, and m68020 division overwrote a live caller pointer. The previous long-long examples missed these boundary patterns.

## Changes

- Guard signed-minimum division/remainder and invalid shift counts before host arithmetic; check counts before narrowing to target int, while preserving valid promotions and unevaluated operands.
- Repair constant unsigned64 right shifts and divisors at or above 2^63 on i386 and m68020.
- Preserve m68020 caller register a2 by saving d7 on the normalized division path's stack.
- Add an independent Python-integer oracle that observes target object bytes, extend inherited fixtures, and check live pointers across helper calls.
- Add separate compiler-diagnostic gates, macOS/Windows frontend checks, and bounded process capture with real parent/child controls.
- Record EM typed-constant transport, full-assembler/interpreter refusal boundaries, and the other language families' current integer mappings.

## Original-source local qualification

| Gate | Result |
| --- | --- |
| Same final 84-cell execution suite on original compiler c0dd3410 | 57/84 pass; all 27 failures retained |
| Repaired installed compiler, i386/m68020 at -O0/-O1/-O6 | **84/84 pass** |
| Final constant diagnostics and unevaluated operands | **147/147 per target**: 48 required diagnostics, 97 acceptances, 2 executions |
| Existing numerical/integer I/O regressions | **36/36 pass**, plus 18 err/warn checks per target |
| Direct m68020 register and arithmetic controls | **16/16 pass**; four corresponding pre-fix register failures retained |
| POSIX capture controls | **3/3 pass**, plus explicit cleanup-refusal control |
| Baseline EM transport and language-boundary probes | **49 expected-result checks from 61 commands pass**, including clearly identified unsupported-operation refusals |

Independent verification matched all 84 fixture/source/oracle combinations, all 13 harness/support sources, 168 executable hashes, 1,056 execution/compilation output streams, and each 220-entry compiler staging inventory. Final diagnostic streams and compiler fingerprints were independently checked too.

The original 72/84 baseline, 83/84 intermediate failure, setup/build failures, and all later repairs remain separately identified in deterministic evidence archives.

## Source and evidence

- Qualified production source tree: local 45cbacd49 and published [509b33c5](https://github.com/CrispStrobe/ack/commit/509b33c5bd66026336174cc39535e53ee80e3ac7) are byte-identical.
- Hardened capture harness: local d76258b4 and published [a2cd0443](https://github.com/CrispStrobe/ack/commit/a2cd0443871aa10e250c0d55e730fc952b3c06db) are byte-identical.
- Final receipt checkpoint: [33fe6875](https://github.com/CrispStrobe/ack/commit/33fe687592ae73fd49b5d6880a4d001629654900), documentation/evidence only after a2cd0443.
- [Implementation audit](https://github.com/CrispStrobe/ack/blob/33fe687592ae73fd49b5d6880a4d001629654900/doc/W64-INTEGER-BOUNDARIES-2026-12-03.md)
- [Evidence index and verification](https://github.com/CrispStrobe/ack/blob/33fe687592ae73fd49b5d6880a4d001629654900/doc/audit/2026-12-03/w64-integers/README.md)
- [EM transport and language inventory](https://github.com/CrispStrobe/ack/blob/33fe687592ae73fd49b5d6880a4d001629654900/doc/W64-EM-TRANSPORT-2026-12-03.md)

## Current reconciliation and integration gate

Combined implementation [68ea90ee](https://github.com/CrispStrobe/ack/commit/68ea90ee35ea307e9a7d95fd6a3e03864f769403), tree `50332b29b07e97d3fb745a96b21e63cff1894ad8`, preserves SC01 [b41bc840](https://github.com/CrispStrobe/ack/commit/b41bc840e517ec1abeb1805c1c74e44492d357b4) and main [81627ade](https://github.com/CrispStrobe/ack/commit/81627adeed23d4f65bbe4de2fd6b3b76e74d815f).

The combined W64 review branch (#134) now ends at documentation-only commit [5d761e53](https://github.com/CrispStrobe/ack/commit/5d761e53bfd296d1a7b65bbce55cebf550f1e4c2), tree `c332a7ed75d4a6c096c48e6dff6be16c569f7bac`. It updates five Markdown status files; all **9,542 non-Markdown entries** exactly match implementation source `68ea90ee`. The runs and package identities below remain bound to that implementation source and each job's actual executed checkout, not relabelled as the documentation head.

The final intake caught #146 merging at 19:21:39 CET after the DOS reconciliation. Its twelve files were carried unchanged into both review branches, with no path conflicts or adaptations. This preserves its i51 code generation, startup, setjmp/longjmp, libc selection and i51 overlay-linker work. All prior W64-specific implementation/test/workflow inputs and SC01/DOS repair inputs remain unchanged. The new compiler and Wasm payloads are a **fresh qualification boundary**; earlier source comparisons, Mac evidence and complete matrices are not relabelled as covering it.

### Fresh combined-source checks requested

| Gate | Run | Initial state |
| --- | --- | --- |
| Full Wasm/package/layout/matrix | [47175844407](https://github.com/CrispStrobe/ack/actions/runs/47175844407) | Pending |
| Linux compiler | [47175844406](https://github.com/CrispStrobe/ack/actions/runs/47175844406) | Queued |
| Numerical/W64 | [47175844409](https://github.com/CrispStrobe/ack/actions/runs/47175844409) | Pending |
| Candidate and baseline-pin consumer modes | [47175844509](https://github.com/CrispStrobe/ack/actions/runs/47175844509) | Queued |
| Native PR Mac/Windows | [47175863337](https://github.com/CrispStrobe/ack/actions/runs/47175863337) | Pending |
| PR numerical / consumers | [47175863934](https://github.com/CrispStrobe/ack/actions/runs/47175863934) / [47175863368](https://github.com/CrispStrobe/ack/actions/runs/47175863368) | Queued |

The duplicate PR Wasm workflow is policy-skipped. Actual executed checkouts and final artifacts must still be verified. The older `9a850f69` requests and prospective merge `7887a634` are historical, not the current gate.

**#134/#136 integration remains pending the latest relevant gates and retained-artifact review. No compatibility-default promotion is claimed.** #127 remains an independent MINIX68K pilot.

## Focused DOS controls at the earlier 0f35 / 9a85 checkpoint

These controls and the test overlay retain their original source identities. Their implementation files are preserved in the latest candidate; they do not establish a fresh package result after #146.

[Immutable source/control evidence](https://github.com/CrispStrobe/ack/tree/8f372249e3285a55c63449bb0f5dccdcd95fddca/doc/audit/2026-12-03/w64-integers/reconciliation/dos86-integration) records 134 metadata controls, 44 external-EM request controls, 63 Python build/model/package methods, 50 target-API controls, 22 request controls, 20 offline controls and the 23-target generated table.

The #145 DOS helper could report success after roughly ten seconds for a 0.25-second deadline when a descendant held the exited parent's pipes. The narrow repair gives process completion and capture EOF one monotonic deadline, cleans up owned POSIX groups after leader exit, and treats incomplete capture as failure. The fixed before/after probe completes in about 0.251 seconds, preserves output and leaves no owned group alive; all 37 protocol/capture controls pass. Non-POSIX direct-process-only and escaped-session limits remain explicit.

Seven actual-DOS logical controls pass at published SC01 `0f35b2f2`: six DOSBox-X executions plus stale-directory refusal. The authenticated historical `51c3e61b` compiler assembles only the launcher. All 770 package entries, 74 DOSBox-library fingerprints and 75 raw retained files were verified. This is current runner qualification, not current W64 code-generation or DOS386 qualification.

A clearly labeled test overlay passes 23 live controls, including readable DOS86 O0/O1 COM output. It reuses authenticated `2bb507e4` compiled payloads, changes only the public API payload and derived capability metadata, and verifies all 149 other payloads before/after. It is not a fresh clean build or release. Compact DOS86 input, native-byte parity and DOS execution are not claimed for this overlay.

## Completed 2bb507e4 checkpoint

At push `2bb507e47fb596ac3484b3312cafc6d5ddc727f9` and actual PR checkout `53493b99d0c7ebe9825f8f5f2930c0461c54d8b4`, full tree `beb057a9e7f3204e1446e94450f2329f678ad632`:

- [Linux](https://github.com/CrispStrobe/ack/actions/runs/47157505082), [numerical](https://github.com/CrispStrobe/ack/actions/runs/47157505263), [both consumer modes](https://github.com/CrispStrobe/ack/actions/runs/47157505018) and [full Wasm](https://github.com/CrispStrobe/ack/actions/runs/47157505095) succeeded.
- [Windows](https://github.com/CrispStrobe/ack/actions/runs/47157527451) succeeded with 145 frontend and two process controls. Mac job `144435546006` was cancelled before any steps; the native workflow aggregate is **failure**. No cancellation reason or compiler failure is inferred.

The [complete retained evidence](https://github.com/CrispStrobe/ack/tree/3c037a510145c7510e0e64c3490d8bb846172667/doc/audit/2026-12-03/w64-integers/reconciliation/pc86-integration/completed-2bb) and [numerical audit](https://github.com/CrispStrobe/ack/tree/0bccf50866e0594b3a4a65a82398811252f6ebe3/doc/audit/2026-12-03/w64-integers/reconciliation/pc86-integration/numerical) independently verify:

- 84 native W64 runtime cells and 147 constant checks per target, with six wrong-oracle controls; 306 source instances, 84 binary hashes and 528 wide streams.
- 150 package payloads, 551 filesystem payloads, 24 descriptors, and 46 positive / 46 deliberate frontend-refusal layout observations.
- 592 compilation cells, 460 checked native-runner execution outcomes and 132 explicit exclusions per compiler host; 2,368 hosted/native byte comparisons, 4,144 retained artifact instances, 1,184 cross-report comparisons and 9,324 rehashed files.
- 25 external-EM controls with native PC86 boot observations. The PC86 audit verifies retained receipts and package/source bytes; absent raw external-EM images/stdout were not replayed.

Hosted compilers emitted programs checked in native runners; no browser-side target execution is implied. Consumer fork-head uses the candidate, while consumer-pin uses compiler `7afa32a0a0f13e865fa2e8104e442689005cd627` with the current harness. Each has 20 expected compile outcomes, not target-execution evidence.

The earlier successful Mac job at actual checkout `6f155abf` / tree `ce4efc81` remains bound to that source. The independent native-input comparison supports only unchanged implementation/test-payload composition, not a fresh Mac environment or exact-9a run. Whole-source metadata inputs differ. Windows's raw null tree, untracked `ack-setup.exe`, and empty tracked-diff digest remain preserved; no architecture is inferred from runner labels. Earlier [a8 raw ZIPs and reviews](https://github.com/CrispStrobe/ack/tree/9963696ff770d9c0eddec6ac13c190b063065c4d/doc/audit/2026-12-03/w64-integers/reconciliation/qualification-a8) remain unchanged.

## Scope still open

Scope remains exact C integer values on existing 32-bit target ABIs. The new 84-cell matrix is native-hosted; the full-Wasm suite does not establish Wasm execution of every new wide fixture. Full EM integer64 execution, complete W64 operation/serialization coverage, wider pointers, native x86_64/AArch64 targets and consumer adoption remain open. No broad SC01/W64 checkbox is closed by this checkpoint.


