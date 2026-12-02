# Bounded Intel macOS retry

This separate replay preserves the unsuccessful arm64 attempts and the
[first Intel timeout](../intel-fallback/README.md). It checks exact compiler
source `4c9ee7a2d19df66f12568a034bdc3f3c14e91806`, tree
`e27db8a8af3c55047fb039f924e5cc19737e8903`, on `macos-15-intel`.

| Binding | Identity |
| --- | --- |
| Isolated workflow branch | `ci/macos-intel-4c9ee7a2-20261202` |
| Workflow commit | `cfef448bf6ab9d049a34abbb5e375afed4947ea7` |
| Workflow tree | `3cdec9436ad869631255752e9aec37da8f033fbe` |
| Run | [46987421479](https://github.com/CrispStrobe/ack/actions/runs/46987421479) |
| Job | `143844855144` |
| Job / make-step limits | 60 / 55 minutes |

Only `.github/workflows/ccpp.yml` changes relative to the prior isolated
workflow head `6df1088d`. The retained [patch](workflow-change.patch) increases
the time budget and captures the build and regression script and output in a
separate always-uploaded artifact. The entire pinned source is checked out,
so the workflow overlay is not compiled or intended for merging into main.
The other five isolated workflow definitions remain unchanged and manual-only.

The [independent preflight review](preflight-review.json) confirms byte identity
of all 17 build/test commands, unchanged remaining configuration, and successful
syntax checks. Three synthetic wrapper controls demonstrate successful output,
exit-17 failure propagation, and internal pipeline failure propagation through
`tee`; failed commands stop subsequent commands. These controls check the log
wrapper, not ACK's macOS qualification.

The initial run, job and head-run metadata establish that this push started
only the intended workflow and acquired an Intel runner. The source/host,
dependency and MIPS steps passed before `make` began. The whole job and retained
optimizer/EM artifacts still require verification; no completed qualification
is claimed by this checkpoint. The final audit must bind every artifact to this
new workflow/run and preserve Intel-only scope.
