# Documentation-source implementation qualification — in progress

Existing [WASM run 46962273125](https://github.com/CrispStrobe/ack/actions/runs/46962273125)
tests documentation merge `2f2f75c6f97761e40ab838044d310585dd8cfabc`.
It is a separate source boundary from the original main-source run
`46960853697` at `4c9ee7a2d19df66f12568a034bdc3f3c14e91806`, which remains
pending. No duplicate workflow or retry was requested for this audit.

[source-content-identity.json](source-content-identity.json) verifies all 7,995
compiler, runtime, test and workflow leaves, including their modes and Git
object IDs, are identical between these revisions. The complete trees differ
in 90 documentation/evidence paths under `doc/**`, `PLAN.md` and `README.md`.
Each source retains its own complete source inventory and package provenance.

At this checkpoint, job `143753331494` has passed its first 49 steps and is
running the full native/Node/three-browser target matrix. The raw run and job
responses are retained in `initial-workflow-run.json` and
`initial-workflow-jobs.json`. No completed matrix, broad artifact audit or
two-package comparison is yet claimed.

Once this run finishes, its actual artifact must be independently downloaded,
verified against its own API digest/size and audited with all five explicit
identity arguments for **2f2f75c6**, not 4c9ee7a2. The source-derived matrix
membership helper must likewise use 2f2f75c6. Only then can the resulting
package be compared byte for byte with the independently audited 4c9ee7a2
release-workflow package. Passing results will establish the tested
implementation and delivered bytes under those recorded boundaries; they
will not turn the original main-source run into a completed run.
