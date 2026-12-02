# WASM delivery qualification — 2 December 2026

**PR #108 has been delivered at `4ce1a9b1`; the newer combined source
`c97d283d` is undergoing fresh qualification.** The current continuation
incorporates all recent merged work before making further changes. Earlier
qualification and failure records below retain their original source identities.

## Current combined source

| Boundary | Source and status |
| --- | --- |
| Delivered #108 integration | `4ce1a9b19285771b14a86b104b3f97285de3052d`, tree `499afd3317c8e86dfe3e2a4b8bb9ca0db885f087`; applicable CI and retained-package audit complete |
| Verified `default` at continuation start | `4ce1a9b19285771b14a86b104b3f97285de3052d` |
| Current integrated source | `c97d283d8df9c5500991f0750dde1b30de3207ed`, after #112's 8051 size changes, #110's documentation and #111's Occam evidence controls |
| Open implementation PRs at continuation start | None; do not replay already merged branches |

The prior [integrated-source audit](https://github.com/CrispStrobe/ack/blob/ee0048699bdac77fbf98f66ff52772b8598bed90/doc/audit/2026-12-02/final-main-4ce1a9b1-ci-audit/summary.json)
and [guarded alignment receipt](https://github.com/CrispStrobe/ack/blob/ee0048699bdac77fbf98f66ff52772b8598bed90/doc/audit/2026-12-02/final-main-4ce1a9b1-ci-audit/default-alignment.json)
record the completed delivery. The earlier external #108 merge preceded full
qualification; its later passing results do not turn it into an all-green
pre-merge event. The retained audit states its own limits, including that its
source-inventory digest was not independently recomputed.

The new source includes substantive compiler/runtime changes. It must complete
its own full 148-pair/four-host matrix, editor/embedding/offline checks,
regeneration gate and applicable native/consumer CI. Current-main runs are
[native Linux](https://github.com/CrispStrobe/ack/actions/runs/46841265434),
[WASM](https://github.com/CrispStrobe/ack/actions/runs/46841265523),
[numerical runtime](https://github.com/CrispStrobe/ack/actions/runs/46841265572),
[packages](https://github.com/CrispStrobe/ack/actions/runs/46841265535) and
[consumer matrix](https://github.com/CrispStrobe/ack/actions/runs/46841265525).
At the 2 December 09:17 UTC checkpoint, native Linux, numerical runtime and
both consumer jobs pass. The full WASM workflow has passed its language/target
matrix and editor checks and is completing the later application and
regeneration gates. The Windows packaging job remains queued. The completed
native Linux and independently dispatched consumer WASM package audits are
recorded below; the full workflow artifact still needs independent verification.

Ordinary pushes deliberately skip `ccpp.yml`'s macOS and Windows jobs. The
documentation reconciliation PR requests those existing jobs with
`ci:compiler`. In [run 46843274823](https://github.com/CrispStrobe/ack/actions/runs/46843274823),
Windows has passed all 11 executed steps; macOS remains queued without an
executed step. That run's head `55ef2c5f` differs from `c97d283d` only in the
four reviewed documentation paths, with every other leaf identical. A skipped
job, or a passing job on an older compiler, cannot close this boundary.

Keep the 8051 implementation with its existing owner, preserve archival
evidence branches, and recheck remote refs immediately before any non-forced
default update. No new release or consumer-pin promotion is part of this
qualification continuation.

### Section-oracle repair and fresh local package checks

[PR #114](https://github.com/CrispStrobe/ack/pull/114), saved at
`5d8cb3340bcd1f14f646e859a7f7abaf8ba773a3`, repairs the independent assembly
placement check. Expanding thunks before checking their original sections hid
six deliberately misplaced instruction sequences. The repair inspects the
original assembly sections and keeps expansion for procedure ownership.
Its three test/workflow paths leave all compiler/runtime leaves identical to
`c97d283d`; no compiler miscompilation is asserted by these corruption controls.

Fresh checks using two independently verified current-source packages pass
all **87 native/Node-hosted assembly and diagnostic cases**, including all
12 code-window cases, six large-buffer cases and three malformed-input cases.
Separately, 12 actual native output cases pass all 15 placement checks; six
corruptions of those actual bytes are accepted by the former oracle and
rejected by the repaired section check. The local hosted run uses Node
`v24.22.3`. These checks do not execute target applications or qualify browsers.

The native package audit rehashes all 769 installed files/modes, checks its
905 safe archive entries, and binds 252 source-identical files and all 24
descriptors to pinned Git. It independently checks 32 previously recorded
relocation links and 16 output-checked executions without rerunning them.
The separate consumer WASM package audit verifies all 146 files, 550 decoded
payloads and the independently reconstructed 9,136-entry source inventory.
That consumer build was dispatched independently of this continuation.

[Immutable evidence and reproduction commands](https://github.com/CrispStrobe/ack/tree/b44e50b99218aa8dad89c9a0f25b0a52af897a76/doc/audit/2026-12-02/integrated-c97d283d/native-audit)
preserve both exact package identities, original failures, actual outputs and
compact bundles. A fresh fetch of that commit and independent replay passes
all 87 assembly/diagnostic comparisons, 12 native placement cases and six
actual-output corruption controls. Missing native per-case exit fields in the
existing harness and absent relocation executable bytes remain disclosed.
The broad current-main WASM matrix and PR #114's own CI are separate gates.

## Earlier #107/#108 candidate checkpoint

The following paragraphs record the state before #108's subsequent delivery.

[PR #107](https://github.com/CrispStrobe/ack/pull/107) merged externally into
`main` at `d7fc748b7f2233b71bf9dded66bce615da789813`.
[PR #108](https://github.com/CrispStrobe/ack/pull/108) now incorporates that
mainline work in candidate `2c48ceb8e556025ba2ebe38a0ab510c61a7061a6`, tree
`499afd3317c8e86dfe3e2a4b8bb9ca0db885f087`. The incoming compiler/runtime
change spans 13 paths, so the passing predecessor results do not qualify
this newer source. Its applicable CI, rebuilt WASM package, matrix and
independent artifact checks remain open, including fresh qualification of
the five i51 destinations.

The independently checked merge preserves the exact union of those incoming
paths and #108's existing disjoint changes. That content check establishes
what was combined; it does not replace execution of the changed source.
Documentation PR #110 preserves both histories at `bfbbf7f9`; its subsequent
status edits do not change the implementation candidate.

Current-source runs include [WASM `46818077283`](https://github.com/CrispStrobe/ack/actions/runs/46818077283),
[native `46818077157`](https://github.com/CrispStrobe/ack/actions/runs/46818077157)
and [macOS/Windows `46818082796`](https://github.com/CrispStrobe/ack/actions/runs/46818082796).
These and the applicable numerical/consumer gates need their own passing
results and artifact verification. No predecessor counts below are presented
as results of these new runs.

## Qualified predecessor: source and artifact identity

| Item | Exact identity |
| --- | --- |
| Qualified predecessor | `8ae423cd8371c491ec2c30a438981b75627638c7` |
| Git tree | `85575a2e7007e6f088d93a0b6088f4af0f31c65c` |
| Source inventory | 9,132 Git entries; independently recomputed SHA-256 `2604b3ed14bef760b7b7561f1de47368bac05bf643a04bffdb066a2a40e83f28` |
| WASM workflow | [46758550996](https://github.com/CrispStrobe/ack/actions/runs/46758550996), job `143040701001`; all 67 steps pass |
| Downloaded artifact | [15555147087](https://github.com/CrispStrobe/ack/actions/runs/46758550996/artifacts/15555147087), 188,418,875 bytes |
| Artifact SHA-256 | `5546af18c872dd7c974ee18d081df7b4176f0a76197c9b7c512b05baf56543c9` |
| Full package SHA-256 | `62a5b3a2eb6b7ec09969b144d055d7f3894672276e9fb9938ebc9d6089a01da5` |
| MIPS package SHA-256 | `72c94edb836a6ec7a892346faafd00774772e6e89eefadc1816d29bd76714674` |

The predecessor source is clean. Its downloaded ZIP passes every entry CRC, with 33,105
entries and no duplicate names. The manifest's complete source inventory was
recomputed from pinned Git blobs; its hash was not merely accepted from the
manifest. The [saved audit evidence](https://github.com/CrispStrobe/ack/tree/09b2ce9ef28731f2be81bc946b0ef8a450422d4c/doc/audit/2026-12-02/wasm-cleanup-qualification)
contains the independent verifiers, reports, inventories and retained receipts.
It also preserves both exact compiler distribution ZIPs and all audited
program binaries. The compact replay repeats 2,659 matrix, public and editor
byte comparisons from retained bundles without the original Actions ZIP.

The scheduled continuation's [concurrent audit](https://github.com/CrispStrobe/ack/blob/3a2f28db737bd43643163db26406b5d9fd6345fc/doc/audit/2026-12-02/pr108-8ae423cd-ci-audit/summary.json)
is accounted for. These audits examine the same CI execution; their counts
are not added together. The complete source-inventory recomputation and
durable executable replay close limitations left in that earlier summary.

## Predecessor reconciliation

Predecessor `8ae423cd` preserves the process-group cleanup repair and main
through `4f6925d7`, including #95, #109 and #105. Its parents are `4ce7f5d7`
and `4f6925d7`. The integration review found disjoint main-side and
candidate-side changes and verified all 9,132 leaves against their expected
union. No compiler or 8051 implementation was added by the process-cleanup
repair itself. PR #107's later external integration and its inclusion in
`2c48ceb8` are recorded separately above.

#93 and #105 are already merged. #93's external merge at `4dde1323` occurred
while macOS had not passed; that historical event is not an all-green
pre-merge result. Older packages, original failures and interrupted attempts
retain the revisions recorded in the [completion history](WASM-COMPLETION-2026-12-01.md),
[EM-library repair](WASM-EM-LIBRARIES-2026-12-01.md) and
[process-cleanup report](WASM-REBUILD-PROCESS-CLEANUP-2026-12-01.md).

## Completed predecessor qualification

The predecessor's hosted workflow executed the compiler, target models,
editor, application worker and three desktop browser engines. The independent
audit then verified its downloaded bytes and retained observations; the audit
did not rerun those compiler or browser executions. Separately, the
process-control suite was run again locally from clean `8ae423cd` and passed
all 23 groups.

| Scope | Verified result |
| --- | --- |
| Full package | All 146 files and 550 decoded payloads; 23 maintained targets and 148 language/target pairs |
| Isolated MIPS package | All 58 files and 102 decoded payloads; seven language/target pairs |
| Full matrix | 592 native/hosted byte comparisons in each of Node, Chromium, Firefox and WebKit |
| Target execution receipts | 408 checked observations and 184 explicitly unexecuted cells per full-matrix host |
| MIPS subset | 28 native/Node byte comparisons and 28 checked execution observations per host |
| Retained matrix artifacts | 4,200 artifact references rehashed and 2,396 hosted/native pairs compared byte for byte |
| Public compiler contract | 111 outputs checked against retained output/exit observations; 74 hosted/native byte comparisons |
| Editor downloads | 189 downloaded artifacts compared against their exact native oracle programs |
| Occam runtime rows | All 362 retained rows checked against pinned fixture membership, source hashes and expected output/exit conditions |
| Browser application gates | Editor, compatibility API, CP/M worker, embedding and disconnected operation pass in the actual CI workflow |
| Process controls | Fresh local 23/23 pass, preserving the original two failing regression controls separately |

Expected matrix and public-program output literals were checked against pinned
fixture sources, and the packaged target catalog was compared with maintained
platform definitions. The 4,200 count is artifact references, including repeated
native references across reports; it is not a unique-program count.

## Predecessor EM-library regeneration

CI regenerated every selected library member and archive for `8ae423cd`
after the original package gates. The independent regeneration audit verifies
retained bytes and recipe evidence from that exact run:

| Item | Verified result |
| --- | --- |
| Regenerated members | 2,460: 1,862 C, 526 readable EM and 72 Modula-2 inputs |
| Archives | 34 complete normalized archive comparisons, including exact member names, order, contents and zero odd-byte padding |
| Recipes | 2,528 projected, scheduled and executed recipes |
| Retained snapshots | 2,494 baseline files, 2,528 post-rebuild outputs and 34 rebuilt archive files |
| Protected source inputs | 595 tracked Git blobs independently rehashed from exact predecessor source |
| Protected staged inputs | 88 records bound to the retained native inventory; absent executable bytes are not independently rehashed |

All 2,460 member comparisons pass. All 34 normalized original, rebuilt, staged
and packaged archives agree. The 34 native raw archive hashes change as expected
with header metadata; the normalizer retains member contents and padding.
This verifies the selected native-library regeneration using retained tools
and generated Algol inputs. It does not establish a fresh toolchain bootstrap,
whole-distribution, debug-build or cross-host reproducibility result.

## CI and remaining delivery gates

All ten applicable actual jobs for predecessor `8ae423cd` passed.
Deliberately skipped duplicate push/PR jobs are excluded from that count.
This table records the predecessor's runs, not current `2c48ceb8` results.

| Gate | Workflow run | Result |
| --- | --- | --- |
| Linux | [46758550692](https://github.com/CrispStrobe/ack/actions/runs/46758550692) | 71 steps pass |
| WASM | [46758550996](https://github.com/CrispStrobe/ack/actions/runs/46758550996) | 67 steps pass |
| Windows | [46758560055](https://github.com/CrispStrobe/ack/actions/runs/46758560055) | Pass |
| cuf64, push and PR | [46758550839](https://github.com/CrispStrobe/ack/actions/runs/46758550839), [46758560423](https://github.com/CrispStrobe/ack/actions/runs/46758560423) | Both pass |
| Consumer head and pin, push and PR | [46758550640](https://github.com/CrispStrobe/ack/actions/runs/46758550640), [46758560268](https://github.com/CrispStrobe/ack/actions/runs/46758560268) | All four pass |
| macOS | [46758560055](https://github.com/CrispStrobe/ack/actions/runs/46758560055) | Attempt 3, job `143238388524`: all 11 steps passed; earlier attempts remain recorded below |

Attempt 1 ended at 2026-12-02T00:01:22Z and attempt 2 at
2026-12-02T01:09:52Z. Both jobs report `runner_id=0` and no executed steps.
The public annotations for [attempt 1](https://api.github.com/repos/CrispStrobe/ack/check-runs/143040742314/annotations)
and [attempt 2](https://api.github.com/repos/CrispStrobe/ack/check-runs/143118291819/annotations)
identify failure to acquire a hosted runner after repeated attempts. Both
also carry a notice that macOS arm64 capacity constraints can lengthen queues.
This establishes runner-acquisition failure, not an ACK build result; the capacity notice provides context without proving
the precise allocation cause for either job. The [saved runner diagnostics](https://github.com/CrispStrobe/ack/tree/29ff1caf59307e0e005c5378d317e34a99e37b76/doc/audit/2026-12-02/macos-runner-diagnostics)
preserve both job responses and their annotations.

After inspecting these previously unexamined annotations on 2 December, one
targeted retry of cancelled job `143118291819` was requested. The predecessor,
`macos-latest` runner selection, 30-minute job timeout and required checks were
unchanged, preserving the nine other passing jobs. At the saved
2026-12-02T05:19:56Z observation, the replacement had received a runner, passed
setup and MIPS-table controls, and was executing the native build/regression
step. That saved partial observation remains distinct from the final result.

The third attempt, [job `143238388524`](https://github.com/CrispStrobe/ack/actions/runs/46758560055/job/143238388524),
subsequently passed all 11 steps at 2026-12-02T05:33:29Z. Its synthetic PR
checkout `79ccac4a33e9cb6af72667d0df1b06e34f285632` has tree
`85575a2e7007e6f088d93a0b6088f4af0f31c65c`, exactly matching predecessor
`8ae423cd`. This closes the missing macOS gate for that predecessor; it does
not qualify current `2c48ceb8` with its later compiler/runtime changes.

The documentation-content comparison recorded for `44eb57e2` remains bound
to that seven-path checkpoint on the predecessor. Later documentation merges
and status corrections keep their own source boundaries; the earlier
comparison does not automatically cover them.

At this checkpoint, `main` is `d7fc748b`, `default` remains `92e02dc9`, and
#108 remains open at `2c48ceb8`. Complete its applicable CI and independent
package verification, recheck current refs and prospective merge contents,
then integrate the reviewed candidate and verify resulting main before the
already-authorized guarded default alignment. The predecessor's receipts
cannot be relabelled as evidence for this changed compiler/runtime source.

## Separate Occam evidence follow-up

[PR #111](https://github.com/CrispStrobe/ack/pull/111) retains actual compiler
and runtime diagnostics, file bytes and command-path bindings. Its initial
qualification at harness `9e5757b102d50f51486dd029d709ad6ee41717ec` uses the
unchanged native compiler package built from `8ae423cd`; the [immutable local
evidence](https://github.com/CrispStrobe/ack/tree/6ac159d927f5615a4b77ec661dbb333b3bf17efb/doc/audit/2026-12-02/occam-retained-evidence)
preserves both identities. PR #111 now incorporates `2c48ceb8` at head
`7ac588f5814e4cac69e4f50d4bfde15737fc70ab`. The initial local EM observations
do not qualify those newer compiler/runtime inputs or retroactively add
missing bytes to the predecessor's receipts. Its current-source qualification
remains separate from #108's delivery gates.

## Predecessor evidence limits

All 91 qualification reports receive top-level/source/package linkage checks;
the matrix, public compiler, editor and Occam rows receive the deeper checks
listed above. Other runtime/helper rows are not exhaustively replayed. Native
toolchain inventories are internally checked, but absent native executables,
the original full native build graph, generated recipe bodies and generated
headers cannot be independently rehashed from this artifact.

In these `8ae423cd` receipts, Occam negative diagnostic labels and exit
conditions are checked, but actual stderr bytes are absent. Terminal/descriptor observations are retained as
booleans, and deleted file-roundtrip output cannot be rehashed. The compact
receipt and binary bundles preserve reports, all audited program bytes and
native fixture inputs; the exact compiler packages are also retained. The
complete original outer Actions ZIP is not duplicated. The 184 unexecuted
cells per full-matrix host remain explicit. Physical hardware, mobile/webviews,
Windows installer execution and macOS package relocation remain separate work.
