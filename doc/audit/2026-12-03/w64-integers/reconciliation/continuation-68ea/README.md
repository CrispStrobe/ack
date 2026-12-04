# W64/SC01 qualification closeout for 68ea90ee

This directory retains the earlier qualification of implementation
`68ea90ee35ea307e9a7d95fd6a3e03864f769403`, tree
`50332b29b07e97d3fb745a96b21e63cff1894ad8`, composed with then-main
`81627adeed23d4f65bbe4de2fd6b3b76e74d815f`. Its actual native PR checkout is
`d42044089a6b8bebc420cdc2eb4a7f6fe26cf385`, whose tree is identical and whose
parents are exactly that main and implementation revision.

All applicable earlier-source workflow gates completed successfully, including
the previously cancelled macOS job on attempt 2. The current observation is
in `qualification-closeout.json`; `intake.json` and
`artifact-review-status.json` preserve earlier incomplete observations.
The former cancelled Mac job and interrupted first matrix audit are not
rewritten as successes. Completed re-audits have their own receipts.

## Evidence retained here

| Receipt | Verified scope |
| --- | --- |
| `hosted-artifact-review.json` | Exact package/source identity; 150 package payloads, 551 filesystem entries, 24 descriptors and 46 linked layout/46 frontend-refusal cases. |
| `target-matrix-review.json` | 78,675 independent audit assertions, 9,324 rehashes, 2,368 hosted/native byte comparisons, 4,144 retained matrix artifacts and 1,184 cross-report comparisons. Each full compiler host records 592 compilation cells, 460 checked native-runner executions and 132 exclusions. Hosted compilation does not imply browser guest execution. |
| `numerical-review.json.gz` | 84 native wide-integer cells, 306 source instances, 84 binaries, 528 streams and six deliberately wrong-oracle controls. Each target has 145 frontend cases plus two linked runtime controls. |
| `windows-diagnostics-review.json` | 145 frontend cases and two process controls. The raw tree field remains null and the generated installer remains an untracked file; an independent tree comparison does not repair those raw fields. |
| `native-delivery-review.json` | Linux archive inventory and 32 relocation checks; Windows installer manifest/hash review. An installer artifact is not installation or full-runtime evidence. |
| `mac-completed/` | Exact Mac artifacts, source binding, frontend diagnostics, C/Algol source metadata, optimizer binary-byte controls and MIPS generation controls. |

The numerical auditor differs from the preceding verifier only in explicit
source/report binding; `numerical-binding-only.patch` retains that delta.
The unchanged hosted, matrix and native frontend auditors are pinned at
`3c037a510145c7510e0e64c3490d8bb846172667` under the preceding
`pc86-integration/completed-2bb` evidence. A copy of the native frontend auditor
is retained with the Mac closeout for reproduction. No test predicate was
relaxed to make the new source pass.

## New source boundary

While this closeout ran, PR #148 was externally merged at 21:37:16 CET on
3 December 2026 as `7938d152b58e0c483d30877be7dc52ed2849d683`. Review found its
volatile-argument/setjmp regression; repair PR #150 has its own before/after
execution evidence. The corrected W64 composition is now
`333e3903f0c44f0f2d051d59b58579239dd61b38`, tree
`fcf07749998e5a6f72630d1559ff820bf0e7132b`, with parents `5d761e53`,
`7938d152` and repair/evidence head `4a42ef5e`.

That changed compiler/runtime composition requires fresh CI and artifact
review. These completed 68ea90ee receipts do not qualify it, integrate either
PR, align main/default or establish a new release. The Intel-Mac fallback
preflight is historical planning evidence; it was not dispatched because the
original Mac retry completed.
