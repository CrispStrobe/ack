# WASM delivery qualification — 2 December 2026

**The combined candidate passes the complete WASM workflow and independent
package and EM-regeneration audits. Delivery remains open for macOS, #108
integration, final main checks and main/default alignment.** This record
supersedes earlier status summaries while preserving their source boundaries.

## Source and artifact identity

| Item | Exact identity |
| --- | --- |
| Candidate | `8ae423cd8371c491ec2c30a438981b75627638c7` |
| Git tree | `85575a2e7007e6f088d93a0b6088f4af0f31c65c` |
| Source inventory | 9,132 Git entries; independently recomputed SHA-256 `2604b3ed14bef760b7b7561f1de47368bac05bf643a04bffdb066a2a40e83f28` |
| WASM workflow | [46758550996](https://github.com/CrispStrobe/ack/actions/runs/46758550996), job `143040701001`; all 67 steps pass |
| Downloaded artifact | [15555147087](https://github.com/CrispStrobe/ack/actions/runs/46758550996/artifacts/15555147087), 188,418,875 bytes |
| Artifact SHA-256 | `5546af18c872dd7c974ee18d081df7b4176f0a76197c9b7c512b05baf56543c9` |
| Full package SHA-256 | `62a5b3a2eb6b7ec09969b144d055d7f3894672276e9fb9938ebc9d6089a01da5` |
| MIPS package SHA-256 | `72c94edb836a6ec7a892346faafd00774772e6e89eefadc1816d29bd76714674` |

The source is clean. The downloaded ZIP passes every entry CRC, with 33,105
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

## Reconciled work

[PR #108](https://github.com/CrispStrobe/ack/pull/108) preserves the process-group
cleanup repair and main through `4f6925d7`, including #95, #109 and #105. Its
parents are `4ce7f5d7` and `4f6925d7`. The integration review found disjoint
main-side and candidate-side changes and verified all 9,132 leaves against
their expected union. No compiler or 8051 implementation was added by this
cleanup continuation; draft #107 remains with the separate 8051 owner.

#93 and #105 are already merged. #93's external merge at `4dde1323` occurred
while macOS had not passed; that historical event is not an all-green
pre-merge result. Older packages, original failures and interrupted attempts
retain the revisions recorded in the [completion history](WASM-COMPLETION-2026-12-01.md),
[EM-library repair](WASM-EM-LIBRARIES-2026-12-01.md) and
[process-cleanup report](WASM-REBUILD-PROCESS-CLEANUP-2026-12-01.md).

## Complete candidate qualification

The hosted workflow executes the compiler, target models, editor, application
worker and three desktop browser engines. The independent audit then verifies
its downloaded bytes and retained observations; the audit does not rerun those
compiler or browser executions. Separately, the process-control suite was run
again locally from the clean candidate and passed all 23 groups.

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

## Actual EM-library regeneration

CI regenerated every selected library member and archive after the original
package gates. The independent regeneration audit verifies retained bytes and
recipe evidence from that exact run:

| Item | Verified result |
| --- | --- |
| Regenerated members | 2,460: 1,862 C, 526 readable EM and 72 Modula-2 inputs |
| Archives | 34 complete normalized archive comparisons, including exact member names, order, contents and zero odd-byte padding |
| Recipes | 2,528 projected, scheduled and executed recipes |
| Retained snapshots | 2,494 baseline files, 2,528 post-rebuild outputs and 34 rebuilt archive files |
| Protected source inputs | 595 tracked Git blobs independently rehashed from exact candidate source |
| Protected staged inputs | 88 records bound to the retained native inventory; absent executable bytes are not independently rehashed |

All 2,460 member comparisons pass. All 34 normalized original, rebuilt, staged
and packaged archives agree. The 34 native raw archive hashes change as expected
with header metadata; the normalizer retains member contents and padding.
This verifies the selected native-library regeneration using retained tools
and generated Algol inputs. It does not establish a fresh toolchain bootstrap,
whole-distribution, debug-build or cross-host reproducibility result.

## CI and remaining delivery gates

Nine applicable actual jobs pass on `8ae423cd`. Deliberately skipped duplicate
push/PR jobs are excluded from that count.

| Gate | Workflow run | Result |
| --- | --- | --- |
| Linux | [46758550692](https://github.com/CrispStrobe/ack/actions/runs/46758550692) | 71 steps pass |
| WASM | [46758550996](https://github.com/CrispStrobe/ack/actions/runs/46758550996) | 67 steps pass |
| Windows | [46758560055](https://github.com/CrispStrobe/ack/actions/runs/46758560055) | Pass |
| cuf64, push and PR | [46758550839](https://github.com/CrispStrobe/ack/actions/runs/46758550839), [46758560423](https://github.com/CrispStrobe/ack/actions/runs/46758560423) | Both pass |
| Consumer head and pin, push and PR | [46758550640](https://github.com/CrispStrobe/ack/actions/runs/46758550640), [46758560268](https://github.com/CrispStrobe/ack/actions/runs/46758560268) | All four pass |
| macOS | [46758560055](https://github.com/CrispStrobe/ack/actions/runs/46758560055) | Attempts 1 (`143040742314`) and 2 (`143118291819`) cancelled without a runner; qualification remains open |

Attempt 1 ended at 2026-12-02T00:01:22Z and attempt 2 at
2026-12-02T01:09:52Z. Both jobs report `runner_id=0` and no executed steps.
The public annotations for [attempt 1](https://api.github.com/repos/CrispStrobe/ack/check-runs/143040742314/annotations)
and [attempt 2](https://api.github.com/repos/CrispStrobe/ack/check-runs/143118291819/annotations)
identify failure to acquire a hosted runner after repeated attempts. Both also carry a notice that macOS arm64 capacity
constraints can lengthen queues. This establishes runner-acquisition failure,
not an ACK build result; the capacity notice provides context without proving
the precise allocation cause for either job. The [saved runner diagnostics](https://github.com/CrispStrobe/ack/tree/29ff1caf59307e0e005c5378d317e34a99e37b76/doc/audit/2026-12-02/macos-runner-diagnostics)
preserve both job responses and their annotations.

After inspecting these previously unexamined annotations on 2 December, one
targeted retry of cancelled job `143118291819` was requested. The candidate,
`macos-latest` runner selection, 30-minute job timeout and required checks are
unchanged. The nine passing candidate jobs are preserved. A retry request
does not complete qualification: the macOS gate remains open until the
required steps actually execute and pass.

The third attempt, [job `143238388524`](https://github.com/CrispStrobe/ack/actions/runs/46758560055/job/143238388524),
has received a runner. At the saved 2026-12-02T05:19:56Z observation, setup,
checkout, dependency installation, the MIPS-table controls and their artifact
upload have passed;
the native build and regression step is running. This partial progress is
recorded separately from a completed macOS result.

The documentation-content comparison recorded for `44eb57e2` remains bound to
that seven-path documentation checkpoint. This later status correction does
not change the qualified implementation at `8ae423cd` or relabel its receipts;
the earlier comparison does not automatically cover this correction.

At this checkpoint, `main` remains `4f6925d7`, `default` remains `92e02dc9`,
and #108 remains open at `8ae423cd`. Finish the macOS gate, recheck current
refs and prospective merge contents, integrate #108, and verify the resulting
main before the already-authorized guarded main/default alignment. A later
source change needs its own applicable qualification; these receipts cannot
be relabelled as evidence for another compiler revision.

## Evidence limits

All 91 qualification reports receive top-level/source/package linkage checks;
the matrix, public compiler, editor and Occam rows receive the deeper checks
listed above. Other runtime/helper rows are not exhaustively replayed. Native
toolchain inventories are internally checked, but absent native executables,
the original full native build graph, generated recipe bodies and generated
headers cannot be independently rehashed from this artifact.

Occam negative diagnostic labels and exit conditions are checked, but actual
stderr bytes are absent. Terminal/descriptor observations are retained as
booleans, and deleted file-roundtrip output cannot be rehashed. The compact
receipt and binary bundles preserve reports, all audited program bytes and
native fixture inputs; the exact compiler packages are also retained. The
complete original outer Actions ZIP is not duplicated. The 184 unexecuted
cells per full-matrix host remain explicit. Physical hardware, mobile/webviews,
Windows installer execution and macOS package relocation remain separate work.
