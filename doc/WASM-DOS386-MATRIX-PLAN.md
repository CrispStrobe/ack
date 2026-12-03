# Planned DOS386 execution in the hosted compiler matrix

Status: planned and unimplemented. Begin after the
[DOS86 continuation](WASM-DOS-MATRIX-2026-12-03.md) completes qualification and
delivery. This is a separate protected-mode execution scope.

## Existing cells and oracle

At source `7da0314f44e7902cfb914c183a2befd2158b3475`, the `msdos386` catalog
advertises C, Pascal, Modula-2, ACK BASIC, Fortran, Occam and Algol 68: seven
languages, two existing fixtures and `-O0`/`-O1`, for 28 cells per host.
Their compilation and byte-comparison results are separate from execution.
Preserve the exact fixture bytes, profiles and expected text.

Reuse the established protected-mode path in `scripts/test-occam-dos.py`:
native ACK assembles `tests/occam/dos-runner.s` with `-DTARGET386=1`, the emitted
artifact is `TEST.EXE`, and pinned CWSDPMI starts with `-p -s-` before the
launcher. Adapt the shared DOS infrastructure without weakening the completed
DOS86 route or copying a second independent result checker.

A positive result must still require bounded emulator completion, host exit
zero, exact guest termination `00 00`, expected stdout after CRLF-to-LF only,
and existing empty stderr. Record and retain the actual launcher, CWSDPMI,
emulator, configuration, executable and output identities. Missing or failing
DPMI startup must not qualify stale guest files. Each execution uses a fresh
directory; no failure is converted into an unexecuted passing cell when the
DOS386 runner is required.

## Gates

- [ ] Reconcile recent main, PRs and active branches before implementation.
- [ ] Generalize the existing adapter for DOS386 while keeping all DOS86
  output/status, freshness, timeout and retained-file checks.
- [ ] Add independent protected-mode guest-failure and DPMI-startup rejection
  controls; preserve the existing 64-case DOS86/DOS386 Occam suite.
- [ ] Build a matching fresh source-bound package and execute all 28 native
  and Node cells, diagnosing any real runtime failures before promotion.
- [ ] Execute the unchanged Chromium, Firefox and WebKit output artifacts.
- [ ] Pass applicable CI and independently audit retained package/guest bytes.
- [ ] Update complete matrix totals from actual receipts and deliver the
  reviewed implementation without rewriting shared history.

If all 28 cells pass after the 24-cell DOS86 expansion, the full-matrix
objective becomes 460 checked executions and 132 unexecuted cells per host.
Those are prospective totals, not results from this plan. MINIX68K, both Darwin
targets, PDP V7 and VideoCore remain separate execution work. DOSBox-X and
CWSDPMI remain external test dependencies, outside delivered compiler or
application packages. This plan does not add browser-side DOS execution,
physical hardware or broad language conformance claims.
