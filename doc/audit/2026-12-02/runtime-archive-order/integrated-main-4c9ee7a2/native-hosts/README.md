# Native host qualification for the 4c9ee7a2 implementation

**Source identity checked; complete macOS and Windows results remain pending.**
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

Actual final job outcomes, macOS checkout evidence and any separately audited
Windows package will be recorded when available. Queued or skipped jobs remain
distinct from executed passes. No retry or workflow trigger was issued by this
audit.
