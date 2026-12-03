# DOS86 reconciliation and capture-deadline checkpoint

## Published source and current gate

SC01 source `0f35b2f235f23bc196a50d1b6d54d8f887ba6ba3`, tree
`32458d0488ef80f5f2976067884ab2164c0e8234`, merges the earlier storage adapter
with main `649ced4135eb152b899a38c39b55dff2416b86af`. Main contains native
DOS86 external-EM #145 and Wasm DOS86 ingress #147. Their route and documentation
changes are preserved.

The combined W64/SC01 source is
`9a850f690958ff25a33486d4ce9e1a56e98c1e02`, tree
`9122ecc7281a02c745cec8163f58a535684b0fd6`. It preserves all seven W64 compiler
repairs, their fixtures and original audit files. Independent source reviews
verify the unchanged native implementation, SC01 bindings and native Mac/Windows
job definitions. The DOS helper, ingress wrappers and tests are changed inputs;
earlier complete matrices do not test those changes by inheritance.

The initial push workflow observations are queued: full Wasm `47172395472`,
Linux `47172395422`, numerical `47172395600` and consumer matrix `47172395529`.
PR numerical `47172412128`, native-host `47172412178` and consumer
`47172412299` are also queued; the duplicate PR Wasm run is policy-skipped.
The prospective PR merge `7887a63456c02d37fd0f65ed24494f91fa5cd4f0` has the
same full tree, but no executed checkout is inferred from that ref alone.

PR #136 remains draft; #134 remains open. No merge or compatibility-`default`
alignment is claimed. PLAN requires relevant gates before integration. #127
MINIX68K and #146's substantive i51/compiler/linker changes remain separate.

## Reproduced defect and repair

The #145 DOS helper waited for the direct process, then joined each capture
thread for five seconds without requiring EOF. A parent that exited zero while
its child retained both pipes returned success after **10.065 seconds** despite
a **0.25-second deadline**, with empty recorded output and a live descendant.
The exact-source before/after probe preserves this failure. The probe cleaned
up only its own process group.

The repair uses one monotonic deadline for process completion and both pipe
EOFs. Timeout cleanup targets the owned POSIX process group even after its
leader exits. Cleanup itself is bounded; incomplete capture or reader failures
produce an explicit error. Retained prefix/total counts are sampled together.
The fixed probe returns in **0.251 seconds**, reports timeout, preserves the
parent's output and leaves no owned group alive. Existing capped flood capture
is retained. Non-POSIX cleanup still targets only the direct process; escaped
sessions can produce an explicit incomplete-capture failure, not a pass.

The 37 dependency-free DOS controls pass, including inherited pipes after
parent exit, delayed child output, the escaped-session refusal, bounded flood
capture and the existing DOS86/DOS386 result protocol. A second reviewer found
no concrete blocker in the patch or its caller failure handling.

## Actual DOS runner controls

At published SC01 `0f35b2f2`, seven live logical controls passed: six actual
DOSBox-X executions and one stale-directory refusal. All 75 retained output
files were rehashed and their guest/host outcomes independently checked.

This targeted run uses the authenticated historical ACK `51c3e61b` package
only to assemble the fixed test launcher. All 770 package entries and 74 DOSBox
shared-library fingerprints were unchanged before and after the run. The
current runner/test source was also unchanged. This establishes current Python
runner behavior with those identified tools; it does **not** qualify current
W64 compiler code generation. The deterministic archive retains raw successful
and deliberately failing controls, provenance receipts, audit programs and
the independent result.

## SC01 and Wasm ingress controls

- 134 metadata controls across 23 targets, including the five added DOS86
  subset/layout/encoder/EM44-refusal controls.
- 63 Python build/model/package methods, 50 target-API controls, 22 request
  controls, 44 external-EM request controls and 20 offline-contract controls.
- The generated 23-target reference matches. Source hashes bind these focused
  checks to the published combined source.

The explicit test overlay starts from independently verified `2bb507e4`
compiled payloads. Its original nested archive is 13,733,233 bytes, SHA-256
`3ddbe7bd6b8f9397b796b82f5764df6e4c02f751091bb7083431a6782ac6bd53`.
Only `ack.mjs` is replaced; capabilities are derived from the current builder,
the existing encoder is enabled for DOS86, and the changed file inventory is
updated. The original clean-source claim is removed and the overlay is labeled
as a test composition. All other 149 payloads match the original hashes before
and after execution.

The existing live gate passes **23/23 controls**, including readable DOS86 O0/O1
compilation and `.COM` form checks. Both DOS86 artifacts hash to
`7d6f2079e3f5902d5b21da830b09a3abd1517ddb902315e904e721130db7a871`.
No native compiler or Linux386/PC86 emulator paths were supplied: native-byte
parity, compact DOS86 input and DOS guest execution are not claimed for this
overlay. It is not a clean rebuilt package or release. The separate current
runner control above must not be relabeled as executing these Wasm COM files.

## Earlier completed evidence remains separate

The [completed 2bb](../pc86-integration/completed-2bb/) and
[numerical](../pc86-integration/numerical/) checkpoints retain the original
2bb/53493 full hosted, Windows and numerical audits. Linux, numerical, both
consumer modes, full Wasm and Windows passed at their recorded sources. The
fresh Mac job at that checkpoint was cancelled before executing any steps;
the native workflow aggregate is failure. The earlier successful Mac source
composition is bounded to unchanged native implementation and test inputs;
it is not a current-host execution or a substitute for a required check.

The 592 compilation / 460 checked native-runner execution / 132 exclusion
counts per host, 46 positive/46 negative layout observations, 84 W64 runtime
cells and 147 constant checks per target stay bound to those exact earlier
sources and artifacts. No wider arithmetic, browser-side DOS/PC86 runtime,
six-cell desktop installation or full SC01/W64 completion is claimed here.

## Continue from this checkpoint

Read PLAN and the current PR bodies, then fetch recent main/PR/branch heads.
Use the immutable source IDs and workflow IDs above to inspect final job
outcomes and actual checkout identities. Independently audit the fresh reports
and package before treating the new combined source as qualified. Preserve
cancelled/skipped outcomes and all source/environment limits. Integrate #136
and #134 only after the relevant gates, with fresh ref/tree guards; align the
compatibility branch without force only after verified integration. Review
#127 and #146 independently rather than folding them into this evidence.
