# Retained W64 qualification evidence

Checkpoint: 2026-12-03T16:48:31.057207+00:00. **Source-bound evidence; no new-main integration claim.**

## Sources

- Push candidate: `a8e103441c707be89c304fbdf936ddb209c142e0`.
- Native-host PR source: `6f155abf4fc4708f4d09c2331b51120bd5524730`.
- Both Git commits have tree `ce4efc81afd9649b3239dcb3f6f85f074d0fb44e`; that separate Git comparison does not replace missing fields in individual reports.
- Later main `b98cfcae083977f92fdeff0f493d6de2cf898d13` adds external EM22/PC86 work. These results do **not** qualify that later main or its reconciliation.

## Observed gates

| Gate | Run | Observation |
| --- | --- | --- |
| linux | [47146523562](https://github.com/CrispStrobe/ack/actions/runs/47146523562) | Passed (policy skips retained) |
| numerical | [47146523550](https://github.com/CrispStrobe/ack/actions/runs/47146523550) | Passed (policy skips retained) |
| consumers | [47146523555](https://github.com/CrispStrobe/ack/actions/runs/47146523555) | Passed (policy skips retained) |
| wasm | [47146523441](https://github.com/CrispStrobe/ack/actions/runs/47146523441) | Pending: Node/three-browser matrix passed; remaining job steps still running. |
| native-hosts | [47146539283](https://github.com/CrispStrobe/ack/actions/runs/47146539283) | Passed (policy skips retained) |
| numerical-pr | [47146539222](https://github.com/CrispStrobe/ack/actions/runs/47146539222) | Passed (policy skips retained) |
| consumers-pr | [47146539156](https://github.com/CrispStrobe/ack/actions/runs/47146539156) | Passed (policy skips retained) |

## Independently checked retained evidence

- Numerical artifact: 84 runtime cells, 13 Git-matched harness/support files, 306 source records, 84 executable hashes and 528 execution/compilation streams; six correct/wrong oracle controls. Both diagnostic reports contain 48 refusals, 97 acceptances and two linked executions: 147 checks per target. The original arithmetic audit was not rerun.
- Mac artifact: 145 frontend checks (48 refusals and 97 acceptances), clean recorded harness head/tree at the PR source, matching Git harness bytes and stable 42-file compiler fingerprints. No runtime execution is claimed by this frontend-only gate.
- Windows artifact: 145 frontend checks plus normal/timeout process controls. The raw report records head `6f155abf`, **tree `null`**, and status `?? ack-setup.exe`; its tracked-diff digest is empty and harness/control bytes match Git. These fields are retained exactly, with no clean-worktree claim. Process evidence explicitly reports `host_os: nt`; no architecture field is present.
- Mac retained JSON contains no explicit host OS/architecture field. No additional architectures are inferred from runner labels or paths.
- Large completed-job log retrievals returned connector `Transport closed`; those transport errors are not compiler failures. The retained ZIPs supply the inspected evidence.

## Raw ZIP inventory

| File | Bytes | SHA-256 |
| --- | --- | --- |
| [w64-macos-15748862191.zip](w64-macos-15748862191.zip) | 1379353 | `a2b65d0499e52513e60c4bb0625ad020e0c7ce70a3b5ea84923874d65b743727` |
| [w64-windows-15748629190.zip](w64-windows-15748629190.zip) | 868837 | `4545c593b0877e8635eb2df872e2b396d9e17b949e23b10845a4f12088331ddc` |
| [w64-numerical-15746899942.zip](w64-numerical-15746899942.zip) | 2069361 | `ab66d9a968c091bd23430b9c052d3f46db3e04a29d94fe629e1cd1df2c33bdbe` |

## Supporting files

- [Artifact inventory](artifact-inventory.json): raw artifact IDs/digests, static JSON file hashes at this checkpoint, source boundaries and pending runs.
- [Mac verification](macos-constant-verification.json), [Windows verification](windows-constant-verification.json), and [numerical verification](numerical-verification.json): compact checks and explicit limits.
- [Source observations](checkout-sources.json): actual checkout-log or raw-report evidence, separated by source.
- [Latest job/step snapshot](latest.json): mutable while monitoring continues. Final per-run snapshots are retained separately; their filenames contain the gate and run ID.

The complete Wasm job remains pending at this checkpoint. No branch mutation, broad rerun, or large Wasm artifact download was performed for this evidence review.
