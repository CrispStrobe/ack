# Integrated ACK qualification — 2 December 2026

This archival branch preserves the continuation from integrated source
`c97d283d8df9c5500991f0750dde1b30de3207ed`, tree
`f377559e9c9a8f1acad1cd4c984fc6a2bb50f68f`. It is not an implementation branch
to merge into main.

## Reconciliation and delivered baseline

The initial inventory found no open implementation PRs. PR #108 had already
been qualified and delivered at `4ce1a9b19285771b14a86b104b3f97285de3052d`;
`default` pointed there. Main subsequently incorporated #112's 8051 compiler
and runtime changes, #110's documentation, and #111's Occam evidence checks.
The [live branch inventory](branch-inventory.json) preserves 121 branch heads,
including archival and historical branches that must not be replayed as new
implementation work.

[PR #113](https://github.com/CrispStrobe/ack/pull/113) corrects the entry-point
documentation. Its first head `55ef2c5f753db1713ffcad83e774e95ad441ab99` differs
from the implementation only in four documented paths; see the
[content comparison](initial-docs-content-identity.json). Its `ci:compiler`
label requests macOS and Windows jobs skipped by ordinary main pushes.

## Assembly-oracle repair

[PR #114](https://github.com/CrispStrobe/ack/pull/114), at
`5d8cb3340bcd1f14f646e859a7f7abaf8ba773a3`, repairs a demonstrated weakness in
the thunk-aware assembly gate. Expanding thunks before checking sections hid
instructions emitted in five data sections, and an unused thunk in BSS.
The repaired gate checks the original instruction sections and retains thunk
expansion for procedure ownership. The [source comparison](oracle-content-identity.json)
identifies its three changed test/workflow paths; all compiler/runtime leaves
remain identical to `c97d283d`.

The new corruption controls produce six failures against the original oracle
and all five test methods pass after the repair. Fresh native output then
reproduces those six false acceptances using actual compiler-emitted assembly.
These are test-oracle defects; no compiler miscompilation is asserted.

## Completed local checks at this checkpoint

| Check | Result and boundary |
| --- | --- |
| Native Linux package | Exact GitHub ZIP and nested checksums verified; all 769 installed files/modes rehashed, 905 safe tar entries, 252 source-identical files and 24 descriptors checked against pinned Git |
| Recorded Linux relocation gate | 32 compile/link receipts and 16 output-checked execution receipts independently checked; these executions were not repeated locally |
| Fresh native code-window output | Four driver calls and 12 backend calls across two optimization levels, three backend modes and user/library flags; all placement checks pass |
| Real-output corruption controls | Six modified copies of actual emitted assembly pass the old section check and fail the repaired one |
| Independently built consumer WASM package | 146 files, 550 decoded payloads and all 9,136 source-inventory entries verified against pinned Git |
| Repaired native/Node-hosted assembly gate | All 87 cases pass using the two verified `c97d283d` packages and repaired oracle `5d8cb334`; Node `v24.22.3`, including malformed-input and large-procedure controls |

The consumer WASM artifact comes from an independently dispatched existing
workflow. This audit did not dispatch it or publish its release. Its package
SHA-256 is `7f0d668ed47f6da893c97f8dec0430a95af53109c0f00876726e4f2972ea24a2`.
The independently recomputed source-inventory digest is
`1fd15f99ef4e1253f97c4cf915eb2a7c17d5e90ad935cda2244b2bc9f3bc5905`.
The [native audit](native-audit/) retains scripts, commands, actual assembly,
diagnostics, package identities and compressed output bundles.

Native/hosted assembly equality is not browser qualification or target
application execution. Package hashes bind downloaded bytes; they do not prove
an independent compiler bootstrap. Limits on absent relocation executable bytes
and recorded staging/terminal observations remain explicit in the reports.

## Remaining current-source gates

Current main has passed all 72 Linux CI steps, all 13 numerical-runtime steps,
and both consumer jobs. The full WASM workflow, macOS/Windows qualification and
current Windows installer packaging remain open at this checkpoint. The repair
branch has its own running CI; current-main results do not qualify its changed
oracle automatically.

The [package](package-audit/), [regeneration](regeneration-audit/) and
[Occam](occam-audit/) auditors are prepared for the current full WASM artifact.
Their expected 148-pair/23-target scope is not a completed artifact audit.
Historical replay used to validate an adapted auditor is labeled separately
and cannot qualify the current compiler. No new main/default alignment is
recorded here until the relevant gates and guarded ref checks complete.
