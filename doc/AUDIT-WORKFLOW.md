# ACK audit workflow

An audit answers whether a specific change satisfies a particular compiler,
runtime, package or integration contract. Start with one reproducible case.
Use the [audit lanes](../PLAN.md#audit-lanes) to assign work and
[HISTORY.md](../HISTORY.md) to record verified deliveries.

## Select the comparison

1. Claim a lane in PLAN.md. Name the owner, branch, candidate, scope and
   observable acceptance check. Use a separate worktree and build directory.
2. Fetch main and the candidate. Record the base commit, candidate commit
   and tree, and the proposed merge tree if the base has advanced. Read
   the complete diff, affected callers, merge order and related PLAN
   receipts. Check both legacy and current input formats when compatibility
   matters.
3. Choose the smallest matrix that tests the changed contract. Record the
   compiler host, frontend and optimization, target ISA/OS/board, EM
   model, artifact format, runner and dependency versions. Record which
   matrix rows are outside the claim.

## Build and run

- Build the changed tools from the recorded revision or use a source-matched
  staged SDK. Give each run its own output directory. Set `ACKDIR` to the
  actual staged or extracted SDK and keep package replays outside the build
  tree. Record command lines, package identifiers and relevant file hashes.
- Run an unchanged reference case and a case that depends on the change.
  For a behavior fix, reproduce the issue on the baseline and retest after
  the fix. For a test-only change, deliberately break the expected path so
  the test demonstrates that it detects the correct problem.
- Compare observable results. For compiler changes, inspect object sections
  and relocations or linked bytes, then run the image. For firmware, record
  exact UART bytes and exit or terminal PC, including initialization and
  reset where relevant. Check independently derived expectations. Use
  a second engine or assembler when it covers an independent failure mode.
- Exercise at least one relevant refusal or failure path. For example, change
  an expected byte, skip BSS clearing, use a stale map, or pair a package with
  the wrong runner. Confirm the fixture reaches the intended diagnostic.
  A timeout or crash cannot establish that the expected refusal worked.
- For release audits, download the original named artifacts and verify
  the published manifests and SHA-256 inventory before extracting them.
  Re-run the installed programs after relocation. For consumers, use
  the installed supplier and runner pin. Record native-vs-browser
  differences, offline behavior and unsupported configurations separately.
- Use the existing [target matrix and runner commands](WORKFLOWS.md#choose-a-target-and-runner).
  Keep heavy local or VPS comparisons out of routine smoke CI.

## Record and integrate

A receipt needs only the fields applicable to the lane.

| Field | Record |
| --- | --- |
| Source | Baseline, candidate, tested tree and eventual merge SHA |
| Inputs | Fixture paths, tool/runner pins, flags, platform and relevant digests |
| Results | Commands, exact observables, pass/fail/skip counts and failure controls |
| Scope | Covered cells, skips with reasons and gaps that still need a separate check |
| Decision | Accept, request a correction, or hold on a named blocker |

Review the exact push-event C/C++ CI run for the candidate head and any
relevant hosted target checks. Verify that the changed jobs actually ran.
A green workflow can contain skipped cells, and a runner failure does
not reproduce a guest defect. When adjacent PRs edit shared code, replay
the affected checks on the combined tree. Only integrate the reviewed
head after its required checks pass. Confirm the remote state.
Move closed claims and evidence to HISTORY.md. Leave remaining work in
PLAN.md as a specific action with an acceptance check.

The [ATmega328P driver and raw helper audit](../HISTORY.md#2026-12-22--avr-driver-probe-and-direct-helper-abi-tests)
shows how the target tests and deliberate fault controls were recorded.
