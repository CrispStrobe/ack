# DOS86 execution in the hosted compiler matrix

Status: adapter implemented; source-bound qualification in progress. No new
full-matrix execution total is claimed yet.

## Starting source and reconciliation

The continuation starts from `97d2f0310ecfcbdb0060d85c6d7a54d3e3b9b8cb`,
observed on both `main` and `default` on 3 December 2026. PRs #121–#124 are
merged, and no open PR or recent implementation branch claims the DOS86 matrix
adapter. The previous delivery and compiler package keep their original
`4c9ee7a2` identity.

The two `checkpoint/*20261202*` branches contain archival or superseded
delivery notes. `ci/macos-intel-4c9ee7a2-20261202` contains an intentionally
isolated source-pinned CI route, whose workflow replacements must not be
replayed into ordinary CI. The older `work/wasm-all-targets-20261130` history
was already reconciled through PR #63 and the later completion work. Current
EM-library, MIPS and WASM recovery branches are ancestors of main. These
branches remain preserved; none supplies a pending DOS matrix implementation.

## Scope and oracle

Follow [the DOS86 plan](WASM-DOS-MATRIX-PLAN.md): six languages, two existing
fixtures per language and `-O0`/`-O1`, for 24 existing `msdos86` cells per host.
Fixture bytes and expected text stay unchanged, including the existing CP/M
labels and significant BASIC/Fortran spaces.

The adapter reuses `tests/occam/dos-runner.s`, assembled by native ACK. Each
emitted artifact is hashed and copied into a fresh execution directory as
`TEST.COM`. A pass requires bounded emulator completion, host exit zero,
exact DOS termination word `00 00`, expected stdout after CRLF-to-LF
normalization only, and an existing empty stderr file. The launcher,
configuration, copied artifact, raw result/output files and dependency
identities are retained. The separate Occam DOS86/DOS386 gate is preserved.

Independent rejection controls cover real nonzero guest termination, incorrect
output, missing/stale results and timeout. DOSBox-X and CWSDPMI remain external
test dependencies; they are not added to compiler or application packages.
DOS86 does not use CWSDPMI. Browser-produced DOS bytes execute in native
DOSBox; browser-side DOS execution and physical hardware are outside this scope.

## Qualification gates

- [x] Reconcile the current main, pull requests and recent branches.
- [x] Implement the adapter and wire the native/hosted matrix and CI.
- [ ] Pass independent protocol/rejection controls, including actual DOS guests.
- [ ] Execute all 24 native and Node cells from a matching fresh package.
- [ ] Execute the unchanged Chromium, Firefox and WebKit output artifacts.
- [ ] Preserve the existing Occam DOS suite and pass applicable CI.
- [ ] Independently inspect retained source/package/execution evidence.
- [ ] Integrate after the required gates and verify remote refs.

The established full-matrix totals remain 592 compilation/comparison cells,
408 checked executions and 184 unexecuted cells per host. The objective is
432 checked executions and 160 unexecuted cells; those are not measured
results at this checkpoint. The other targets' execution exclusions remain.
