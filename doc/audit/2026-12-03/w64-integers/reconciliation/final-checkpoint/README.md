# Reconciled SC01 / W64 continuation checkpoint

Observed **3 December 2026, 19:49:04 CET**. All source edits, status documents and the retained evidence described below have been saved remotely. This record leaves current-source qualification and integration explicitly pending.

## Current remote state

| Ref or role | Commit | State |
| --- | --- | --- |
| Main | `81627adeed23d4f65bbe4de2fd6b3b76e74d815f` | Includes merged #146 |
| SC01 #136 | `b41bc840e517ec1abeb1805c1c74e44492d357b4` | Open draft; incorporates latest main |
| Combined implementation | `68ea90ee35ea307e9a7d95fd6a3e03864f769403` | Exact source used to request current CI |
| W64 #134 documentation head | `5d761e53bfd296d1a7b65bbce55cebf550f1e4c2` | Five Markdown updates; all 9,542 non-Markdown entries unchanged from implementation |
| Compatibility default | `13eee468bcae3f8374efb3413ed8f4cd4b340a1b` | Not advanced |

#139 was merged as `fcb1bb595a5f8d8a50963127993ff999cd42dead`. Neither #134 nor #136 has been merged. #127 remains an independent MINIX68K pilot. The final intake caught #146 merging at 19:21:39 CET, after its earlier open observation; all twelve incoming files match main exactly in both candidates. This includes changed i51/compiler/libc/linker inputs, so older package and Mac evidence cannot qualify the new binaries.

## Changes and retained verification

The SC01 adapter derives default C/EM storage models for 23 targets from real descriptors, exposes versioned metadata, checks descriptor bytes, preserves legacy/subset contracts, and retains the generated reference and layout reports. The W64 candidate retains repairs for invalid constant operations, unsigned 64-bit right shifts, large divisors, and m68020 helper register preservation, together with independent integer-oracle fixtures.

The DOS intake exposed a shared process-capture defect: a parent that exited while a descendant held the pipes could return success after roughly ten seconds despite a 0.25-second deadline. The repaired helper shares a monotonic deadline across process exit and capture EOF, cleans up the owned POSIX process group and refuses incomplete capture. Its retained reproduction returned a timeout at approximately 0.251 seconds, kept the parent output and removed the owned group. Non-POSIX direct-process-only and escaped-session limits remain explicit.

The dated DOS checkpoint retains **134 metadata controls, 44 external-EM request controls and 37 dependency-free DOS controls**. Their input hashes match the published sources and remain unchanged in the latest composition. Preflight ran in the merge worktree; it is not relabelled as a clean execution of the later source. Separately, clean published SC01 `0f35b2f2` passed seven logical DOS runner controls: six actual DOSBox-X executions and a stale-directory refusal. The authenticated historical `51c3e61b` compiler only assembled the fixed launcher; those checks do not qualify current W64 code generation.

A clearly marked test overlay passed 23 existing external-EM controls using authenticated `2bb507e4` compiled payloads, the then-updated API and builder-derived declarations; 149 other payload files remained unchanged. It proves readable DOS COM compilation in that composition. It is not a clean rebuilt package, compact-DOS qualification, native-byte parity, DOS guest execution or a new full matrix.

The completed historical `2bb507e4` package audit retained 23-target layout evidence (46 positive links and 46 required refusals) and a 23-target/seven-language matrix: 592 compile cells and 460 checked native-runner execution outcomes in each Node/browser compiler column, with 132 explicit exclusions. Linux, numerical, consumers, full Wasm and Windows passed at their recorded sources. The Mac job was cancelled before steps ran, and the native workflow aggregate failed. Earlier Mac source-composition evidence applies only through the reviewed historical source; no new architecture or latest-source pass is inferred.

## Current CI gate

The source `68ea90ee` has seven relevant requested runs. At the observation time all were pending or queued. No actual new PR checkout or current package result has been verified. The duplicate PR Wasm request is skipped by policy and supplies no qualification. Raw run/job observations, skipped jobs and current refs are in [ci-and-refs-at-checkpoint.json](ci-and-refs-at-checkpoint.json).

| Event | Gate | Run | Observed state |
| --- | --- | --- | --- |
| Push | Full Wasm/package/layout/matrix | [47175844407](https://github.com/CrispStrobe/ack/actions/runs/47175844407) | Pending |
| Push | Linux compiler | [47175844406](https://github.com/CrispStrobe/ack/actions/runs/47175844406) | Queued |
| Push | Numerical/W64 | [47175844409](https://github.com/CrispStrobe/ack/actions/runs/47175844409) | Pending |
| Push | Both consumers | [47175844509](https://github.com/CrispStrobe/ack/actions/runs/47175844509) | Queued |
| PR | Native Mac/Windows | [47175863337](https://github.com/CrispStrobe/ack/actions/runs/47175863337) | Pending |
| PR | Numerical/W64 | [47175863934](https://github.com/CrispStrobe/ack/actions/runs/47175863934) | Queued |
| PR | Both consumers | [47175863368](https://github.com/CrispStrobe/ack/actions/runs/47175863368) | Queued |

The reason for the queue was not supplied. Prospective PR merge `d4204408` was verified before the documentation update and had the implementation's full tree. It was never established as an executed job checkout; a later documentation head may yield another prospective merge ref.

## Continuation and durability

Read [continuation-state.json](continuation-state.json), then fetch current remote refs and inspect the listed gates. Verify actual checkouts and fresh artifacts before integrating #136/#134 or advancing compatibility `default`. Keep compiler-pin and harness identities separate in consumer results. Broader SC01, W64 and desktop delivery tasks remain open.

[latest-docs-review.json](latest-docs-review.json), [latest-docs-meta.json](latest-docs-meta.json) and [published-latest-docs.json](published-latest-docs.json) bind the five-document update to exact bytes and the unchanged implementation tree. All 124 PLAN and 69 roadmap checkbox states, every unchecked task line and the TARGET table remain unchanged; 261 relative local link targets were checked. Both source worktrees were verified clean after publication. PR body snapshots are included for continuity.

Historical evidence is preserved in the same branch under [completed-2bb](../pc86-integration/completed-2bb), [dos86-integration](../dos86-integration) and [i51-intake](../i51-intake). Retained reports, selected original report bytes, raw DOS controls and the raw Windows ZIP are stored there with hashes. The entire 209 MB full-Wasm artifact is not duplicated in Git; its recorded GitHub artifact ID is `15756229195`, with SHA256 `83a3311ba929bd07f926d0e4a33be0253c065a73f0775050cbc2b44ab5f59079`. Repeating its complete byte audit requires that original artifact. Reports and constructors do not substitute for absent binary artifacts.

