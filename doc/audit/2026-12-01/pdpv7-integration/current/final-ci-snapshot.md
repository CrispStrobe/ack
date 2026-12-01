# Final ACK CI/ref snapshot

Refs observed **2026-12-01T14:52:17.980275+00:00**; jobs observed through **2026-12-01T14:53:52.316Z**. Read-only snapshot; no CI waiting or workflow/ref/source mutation. The previous `latest-ci-snapshot.json` is byte-unchanged.

## Refs

- Main remains `919090f403c49f2df89ef40c3eafe16fbccf7ced`; default remains `92e02dc9ebf543ce99da16be6b301eb18b668cb1`.
- #68 remains merged at 2026-12-01 14:30:41 UTC, former head `ef523b0758b45c60fcab7e25e8a2ca4b29018c21`, merge commit `919090f4`.
- #93 remains open at `35bbd33c26fc5123370a0db77d47266d4d37d9b1`, based on main `919090f4`. No new main or #93 movement was observed.

## Actual job state

| Head | Instantiated actual | Passed | Failed | Running | Queued | Intentional skips |
|---|---:|---:|---:|---:|---:|---:|
| #93 `35bbd33c` | 10 | 0 | 0 | 2 | 8 | 4 |
| main `919090f4` | 6 | 0 | 0 | 1 | 5 | 2 |
| former #68 `ef523b07` | 10 | 1 | 1 | 2 | 6 | 4 |

All 21 returned workflow runs and their jobs were enumerated. The four skipped jobs per PR head are duplicate same-repository PR Linux/WASM and push Windows/macOS. Main has two skipped C/C++ host jobs.

**Main has one additional applicable job not yet instantiated:** the release workflow's `build-windows` waits for queued `source`. Thus main has seven applicable actual jobs: six returned by the API plus that waiting job. The release workflow's Linux build and publish conditions exclude ordinary branch pushes. The earlier absent #68 PR cuf64 run is now present; this supersedes the older snapshot's absence caveat.

## Dependency failure and repair decision

[Former #68 cuf64 push, attempt 1](https://github.com/CrispStrobe/ack/actions/runs/46667098258/job/142712125121) failed in `dependencies`, before `build ACK`. APT exited **100** after HTTP **503 Service Unavailable**, connection failures and `Could not wait for server fd - select (11: Resource temporarily unavailable)` while fetching `libconfig-doc`, `lua5.3` and `qemu-user-binfmt` from Ubuntu mirrors. Runtime build/tests were skipped.

The same-head PR cuf64 job passed dependencies and was building ACK. Main and both #93 cuf64 jobs were still queued, so no corresponding failure is observed there. This supports a transient package-retrieval/runner transport explanation; no compiler or workflow defect is established. No source/workflow repair is warranted by this evidence.

Root separately requested one bounded failed-jobs rerun at 14:55:46 UTC, recorded in `dependency-retry.json`. This snapshot preserves failed attempt 1 and does not claim a rerun outcome or wait for it.

Full job records, source-bound release-workflow caveat and diagnostic are retained in `final-ci-snapshot.json`; complete failure log in `final-cuf64-dependency-failure.log`; structured diagnostic in `final-cuf64-dependency-diagnostic.json`.
