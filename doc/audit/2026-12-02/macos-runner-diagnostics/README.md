# macOS runner diagnostics — 2 December 2026

Both original attempts were cancelled before receiving a runner or executing any steps. Newly recovered public check annotations report failure to acquire a hosted runner and macOS ARM64 capacity constraints. The raw job responses and annotations are retained alongside their exact API URLs.

That new evidence justified one targeted rerun of the unchanged job. At the recorded observation, job `143238388524` had acquired a runner, passed its first six steps and was executing `make`. This is not a passing qualification. Candidate, workflow, timeout, runner label and checks remain unchanged; integration and default alignment still depend on the actual results.
