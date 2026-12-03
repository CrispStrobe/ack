# Final historical a8 W64 qualification status

All applicable monitored gates completed successfully. Completion was observed on 3 December 2026 at 17:59 CET. This final status supplements the earlier pending checkpoint preserved in EVIDENCE.md.

## Exact source boundary

- Push source: `a8e103441c707be89c304fbdf936ddb209c142e0`.
- Native-host PR source: `6f155abf4fc4708f4d09c2331b51120bd5524730`.
- Shared Git tree: `ce4efc81afd9649b3239dcb3f6f85f074d0fb44e`.
- These results precede main #144 (`b98cfcae`) and do not qualify the later final candidate `2bb507e47fb596ac3484b3312cafc6d5ddc727f9`, tree `beb057a9e7f3204e1446e94450f2329f678ad632`. That candidate has separate fresh gates.

## Completed gates

| Gate | Run | Result |
| --- | --- | --- |
| linux | [47146523562](https://github.com/CrispStrobe/ack/actions/runs/47146523562) | Successful; any policy-skipped jobs remain explicitly recorded in the snapshot. |
| numerical | [47146523550](https://github.com/CrispStrobe/ack/actions/runs/47146523550) | Successful; any policy-skipped jobs remain explicitly recorded in the snapshot. |
| consumers | [47146523555](https://github.com/CrispStrobe/ack/actions/runs/47146523555) | Successful; any policy-skipped jobs remain explicitly recorded in the snapshot. |
| wasm | [47146523441](https://github.com/CrispStrobe/ack/actions/runs/47146523441) | Successful; any policy-skipped jobs remain explicitly recorded in the snapshot. |
| native-hosts | [47146539283](https://github.com/CrispStrobe/ack/actions/runs/47146539283) | Successful; any policy-skipped jobs remain explicitly recorded in the snapshot. |
| numerical-pr | [47146539222](https://github.com/CrispStrobe/ack/actions/runs/47146539222) | Successful; any policy-skipped jobs remain explicitly recorded in the snapshot. |
| consumers-pr | [47146539156](https://github.com/CrispStrobe/ack/actions/runs/47146539156) | Successful; any policy-skipped jobs remain explicitly recorded in the snapshot. |

The separate PR Wasm workflow was intentionally skipped; the full qualifying Wasm run above was the push workflow. Its final job/step snapshot and aggregate workflow results are retained in wasm-47146523441.json and final-workflow-status.json.

## Retained raw evidence and limits

The three raw ZIPs and compact verifications independently preserve 84 native runtime cells; 147 diagnostic/acceptance/runtime checks per target; 145 frontend-only checks on each native host; and both Windows process controls. The original arithmetic audit was not rerun. See numerical-verification.json, macos-constant-verification.json, windows-constant-verification.json and the original artifact-inventory.json for hashes and checked records.

The Windows report records head `6f155abf`, **tree `null`**, and only untracked `ack-setup.exe`. Its tracked-diff digest is empty and the harness/control bytes match Git. These fields are retained without a clean-worktree claim or a substituted report tree. The independent Git commit-tree comparison remains separate. Windows process evidence explicitly records `host_os: nt`; no additional host architecture is inferred. Compiler-source declarations and fingerprint comparisons retain their reported binding; staged compiler binaries were not independently rehashed.

## Full Wasm archive metadata

The successful run retained artifact `15751793206`, `ack-wasm-targets-a8e103441c707be89c304fbdf936ddb209c142e0`:

- Size: 209054998 bytes.
- GitHub-reported digest: `sha256:af6326c62c0c434d3b99db2d5aa3950b729755a111bca5d54bc02a00ab4605d5`.
- Metadata is retained in final-workflow-status.json. The 209 MB ZIP was **not downloaded or independently replayed** by this monitor, preserving space and avoiding duplicate artifact downloads.

Completed-job log retrievals that returned `Transport closed` were connector transport errors, not compiler failures. No additional compiler execution or workflow rerun was performed to inspect these artifacts. The separately reviewed local reconciliation has its own source identity and fresh qualification.
