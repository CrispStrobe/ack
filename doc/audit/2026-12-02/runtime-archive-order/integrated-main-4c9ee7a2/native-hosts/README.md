# Native host qualification for the 4c9ee7a2 implementation

**Windows passed and its installer bytes are audited. The macOS gate remains
open after two arm64 cancellations before runner assignment and a 30-minute
timeout in the first Intel replay.**
This record covers [native PR run 46962288066](https://github.com/CrispStrobe/ack/actions/runs/46962288066),
whose immutable workflow head is `2f2f75c6f97761e40ab838044d310585dd8cfabc`.
It is separate from the main-push Linux gate and the generic Windows package
workflow. An artifact from one workflow is not evidence that another job passed.

| Item | Exact identity |
| --- | --- |
| Implementation baseline | `4c9ee7a2d19df66f12568a034bdc3f3c14e91806`; tree `e27db8a8af3c55047fb039f924e5cc19737e8903` |
| Immutable workflow head | `2f2f75c6f97761e40ab838044d310585dd8cfabc`; tree `b403ed14f1389ef6b85d3a470f3611b4b4d04d42` |
| Corroborated Windows checkout | `068b39fdb17b6046208d04806c0eb82a452384b3`; same complete tree as the workflow head |
| macOS job | [143753387481](https://github.com/CrispStrobe/ack/actions/runs/46962288066/job/143753387481) |
| Windows job | [143753388064](https://github.com/CrispStrobe/ack/actions/runs/46962288066/job/143753388064) |

The saved [initial run response](initial-workflow-run.json) can contain a newer
`pull_requests[].head.sha`, because that nested PR object changes after the run
is created. It is not used to identify the historical checkout. The top-level
`head_sha`, [Git commit and parents](checkout-commit.json), actual artifact
names and retained source records provide separate identity checks.

The [source comparison](checkout-source-identity.json) verifies all **7,995
implementation leaves**, including paths, modes, object types and blob IDs,
between main, the immutable run head and the corroborated checkout. Only
`PLAN.md`, `README.md` and `doc/**` differ. The complete checkout tree equals
the run-head tree; it does not equal main's complete tree because it includes
the earlier documentation and evidence work.

## Early Windows checkout evidence

The [artifact API record](initial-artifact-metadata.json) binds MIPS control
artifact `15654170211` to this run and immutable head. Its 49,490 downloaded
bytes have SHA-256 `dd6bd52c20a049619bcd18a5254dc9c1794cdf844c856aa2c7c04a6b78042a31`.
The [byte/source audit](windows-checkout-artifact.json) checks its CRCs and
unique names, the clean-source revision/tree in
[qualification.json](windows-mips-source-receipt.json), and the retained
harness/generator SHA-256 values against the exact Git blobs. The
[complete small artifact](windows-mips-source-artifact.zip) is retained.

That receipt independently corroborates the Windows checkout before the long
build finishes. Its twelve reported MIPS controls do not establish that the
remaining native build, regression or packaging steps passed. No successful
whole-job result is inferred from this early artifact.

## Reproduce the content comparison

With all three known Git commits available:

```sh
python3 -B verify-source-identity.py \
  --repo /path/to/ack \
  --baseline 4c9ee7a2d19df66f12568a034bdc3f3c14e91806 \
  --revision 2f2f75c6f97761e40ab838044d310585dd8cfabc \
  --revision 068b39fdb17b6046208d04806c0eb82a452384b3 \
  --output /path/to/checkout-source-identity.json
```

## Completed Windows job

Windows job `143753388064` completed all 11 steps successfully at **21:02:43 UTC** on
2 December 2026. Its [summary](windows-job-summary.json) verifies all actual
step results, immutable run/head bindings, the corroborating source receipts,
and the 7,995 implementation-leaf comparison. The raw
[job response](windows-final-workflow-jobs.json) and
[run response](windows-final-workflow-run.json) retain the separate queued macOS
and deliberately skipped duplicate Linux job states. A mutable nested PR head
is not used in that check.

The separately downloaded installer artifact `15653123311` is **3,648,200
bytes**, SHA-256 `869f913e9df21b08599453dd4639e82650d69f9edd6fc82fd9aa5314aa09cce3`.
The [package audit](windows-package/windows-package-audit.json) verifies its
three-file wrapper, CRCs, complete checksums, source manifest and x86-64 PE
machine using the existing native-windows verifier. The installer itself is
3,718,209 bytes, SHA-256 `0357852b51734d36775ec576f957c675c1775d67e5ecd165c92169e71a502886`.
Its provenance remains at synthetic checkout `068b39fd`; it is not relabeled
as a package built at main `4c9ee7a2`. The complete Git trees differ only in
the explicitly excluded documentation, while every implementation leaf agrees.

The large build-job log could not be downloaded (`Transport closed`), so direct
checkout-log inspection is not claimed. The independently hashed early MIPS
artifact and installer source manifest corroborate the exact checkout instead.
The installer was not installed or executed by this audit.

## First macOS attempt: cancelled before execution

Job `143753387481` ended at **21:07:56 UTC** with conclusion `cancelled`,
`runner_id: 0`, and no executed steps. The
[attempt summary](macos-attempt-1-summary.json), raw
[jobs](macos-attempt-1-jobs.json)/[run](macos-attempt-1-run.json), and
[annotation-access result](macos-annotation-access.json) preserve that boundary.
Its exact cancellation reason is unknown: the connector does not expose that
annotation endpoint, and the public job page was unavailable through the web
reader. This is not an ACK compiler/build failure or a macOS pass.

Windows remains successful. The root continuation requested exactly one
targeted retry of cancelled job `143753387481`; the tool returned success.
The [retry record](macos-retry.json) and actual attempt-2
[run](macos-attempt-2-initial-run.json)/[job](macos-attempt-2-initial-jobs.json)
responses identify replacement macOS job `143787858124`, recorded at
21:11:54 UTC, initially queued on the unchanged workflow head. No source,
workflow, runner selection or timeout was changed. At that request checkpoint,
the cancellation cause was unknown; the request itself was not a macOS pass.

Attempt 2 exposes the preserved Windows success as API job record
`143787964596`, with the same original start/completion times. It is not counted
as a new Windows execution. The original verified Windows job and its evidence
remain recorded above. This subtask has issued no retry or trigger.

## Second macOS attempt: cancelled before execution

Replacement job `143787858124` was also cancelled, at **21:34:42 UTC**, with
`runner_id: 0`, an empty runner name and no steps. The
[attempt-2 summary](macos-attempt-2-summary.json) and final
[job](macos-attempt-2-final-jobs.json)/[run](macos-attempt-2-final-run.json)
records retain the unchanged immutable source and preserved Windows result.
No additional retry of that arm64 job was issued. The API records did not expose
a cause, and neither cancelled attempt supplies an ACK build result.

The subsequently inspected public
[job annotations](https://github.com/CrispStrobe/ack/actions/runs/46962288066/job/143787858124)
report an internal server error and failure to acquire a hosted runner after
multiple attempts, accompanied by a macOS arm64 capacity warning. The
[browser observation](macos-attempt-2-browser-annotations.json) preserves the
exact job, correlation ID and observation boundary. It is separate from the
API receipts and does not infer attempt 1's cause. No login or workflow action
was performed through the browser.

The current-implementation macOS gate therefore remains unfulfilled. The
Windows result, its independently audited package and the exact implementation
content comparison remain valid, but they do not establish macOS qualification
or completion of the final delivery gate.

A separately reviewed source-pinned Intel macOS replay ran in
[run 46979284131](https://github.com/CrispStrobe/ack/actions/runs/46979284131),
job `143815472278`. The [publication record](intel-fallback/publication.json)
binds workflow commit `6df1088d` to the reviewed isolated workflow tree and
the exact compiler checkout `4c9ee7a2`. All eight original Mac steps and their
commands/actions are preserved. Two added steps check and retain the clean
source and actual Intel host identity. The other five workflows are manual
only on this isolated branch, whose initial inventory shows one run and job.

The [reviewed recipe](intel-fallback/preparation/README.md) retains trigger,
source and step comparisons. The run ended cancelled after reaching its
30-minute execution limit, confirmed in the
[public annotations](intel-fallback/browser-timeout-annotations.json). Its
downloaded source/host receipt identifies macOS 15.7.9 on x86-64 and the clean
exact `4c9ee7a2` checkout. The completed MIPS artifact remains valid, but no
optimizer or EM metadata artifact exists. Successful always-upload step
conclusions do not establish that those absent files were produced.

The [Intel attempt record](intel-fallback/README.md) keeps those partial results
separate from whole-job qualification. A 60-minute replay with retained command
logs is being prepared. Only an actual passing Intel job can close PLAN's
generic macOS host gate; none of these cancelled attempts becomes a pass.
