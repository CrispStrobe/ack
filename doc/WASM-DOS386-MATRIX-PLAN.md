# DOS386 execution continuation in the hosted compiler matrix

Current shared reconciliation: **3 December 2026**, main
`bb0d1663938393261f4fec6c9434c8d1d2c0e217`. The public EM22/EM44
compiler/runner API, publication gate and instruction budget are merged; they
do not replace the DOS386 DPMI/guest contract. The earlier delivery observations preserve their
original sources and branch states. See [PLAN.md](../PLAN.md) for current
candidates and [RELEASING.md](RELEASING.md) for host/product evidence.

Historical delivery status: full native/Node/three-browser qualification, all applicable CI and
the independent original-artifact audit pass at `51c3e61b`; portable retained
replay also passes. PR #126 merged at `ea20570b4f8c89230c24812a943c06126b7b3759`
on 3 December 2026; `main` and `default` were observed there at that checkpoint.
Later publication preflight observed #128 merged into `main` at `13eee468`,
while `default` remained at `ea20570b`. The later loader/package change has its
own source boundary: the qualifying `51c3e61b` receipts and published
`4c9ee7a2` package do not qualify it by inheritance. The [#126 delivery receipt](audit/2026-12-03/dos386-matrix/delivery-review/completed-delivery.json)
records the exact reviewed tree, both remote refs and a fresh retained-byte replay. The
[continuation record](WASM-DOS386-MATRIX-2026-12-03.md) separates the passing
new matrix/adapter controls from the preserved local Occam timeouts.
The [DOS86 continuation](WASM-DOS-MATRIX-2026-12-03.md) is delivered at observed
merge `5c3d21e91a821032a0a7f1e466c75d4f1248a9a7`, with both remote refs already
aligned. The [delivery review](audit/2026-12-03/dos86-matrix/delivery-review/completed-delivery.json)
verifies the exact reviewed candidate tree and all 7,997 qualified implementation
entries. Work starts from that delivered baseline on
`work/wasm-dos386-matrix-20261203`. This is a separate protected-mode execution
scope; the DOS86 receipts do not qualify these 28 cells.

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

- [x] Reconcile recent main, PRs and active branches before implementation.
  PR #125 was the sole open PR at the initial review and subsequently merged
  externally; its evidence alias and historical branches require no replay.
- [x] Generalize the existing adapter for DOS386 while keeping all DOS86
  output/status, freshness, timeout and retained-file checks.
- [x] Add independent protected-mode guest-failure and DPMI-startup rejection
  controls; preserve the existing 64-case DOS86/DOS386 Occam suite.
- [x] Build a matching fresh source-bound package and execute all 28 native
  and Node cells, diagnosing any real runtime failures before promotion.
- [x] Execute the unchanged Chromium, Firefox and WebKit output artifacts.
- [x] Pass applicable CI and independently audit the original downloaded
  package/guest bytes: all five jobs, 364 DOS observations, 16 real controls,
  the separate 64-case Occam gate and package/EM-regeneration checks pass.
- [x] Complete portable verification of the full retained evidence: all 24,476
  files/modes, original inventory binding and three rejection/acceptance
  controls pass.
- [x] Verify the #126 delivery at `ea20570b` against the reviewed tree
  and the source-bound `51c3e61b` artifacts in the linked delivery receipt.

All 28 cells pass after the 24-cell DOS86 expansion. Actual complete reports
now record 460 checked executions and 132 unexecuted cells per host.
The [continuation record](WASM-DOS386-MATRIX-2026-12-03.md) binds those totals
to the exact source and independently checked artifact. MINIX68K, both Darwin
targets, PDP V7 and VideoCore remain [separate execution work](WASM-REMAINING-EXECUTION-PLAN.md). DOSBox-X and
CWSDPMI remain external test dependencies, outside delivered compiler or
application packages. This plan does not add browser-side DOS execution,
physical hardware or broad language conformance claims.

## Shared-toolchain continuation — 3 December 2026

[PR #128](https://github.com/CrispStrobe/ack/pull/128) merged at
[`13eee468bcae3f8374efb3413ed8f4cd4b340a1b`](https://github.com/CrispStrobe/ack/commit/13eee468bcae3f8374efb3413ed8f4cd4b340a1b)
on 3 December 2026. It changes `plat/msdos386/stub.s` stack initialization and
`tests/wasm/brickwright-package.mjs` for the downstream FreeDOS/CWSDPMI route.
Reconcile its own source-bound qualification independently; the existing
DOSBox matrix alone does not prove that environment. This documentation update
records the observed merge and adds no source/package execution evidence.

The [canonical roadmap](SHARED-TOOLCHAIN-ROADMAP.md) assigns ACK the supplier
ABI/runtime and consumer projects their emitted modules and pinned adoption:

- [ ] SC01/SC08: report DOS386 integer/pointer/float, DPMI/runtime and format
  profiles separately from host/browser status and native64 targets.
- [ ] SC02/SC03/SC06: add shared semantic, bounded session and debugger cases
  without replacing DPMI startup, actual guest exit or output oracles.
- [ ] SC04/SC05/SC07: retain exact startup/provider/runner dependencies and
  staged package identities; qualify the actual downstream loader environment,
  including malformed input, DPMI failure, stale files and wrong results.
- [ ] EM01–EM06: after the EM44/Linux i386 pilot, qualify consumer-emitted
  modules, runtime startup and mixed-language ABI against the actual DOS386
  model. EM05's browser EM runner is separate from browser-side DOS execution.
- [ ] W64-1/W64-4: audit existing i386 wide helpers and qualify exact64 values
  with conversions, calls/varargs and limits. W64-2/W64-3 wide addresses and
  Linux x86_64/AArch64 outputs require their own profiles; DOS386 stays i386.

**Done for an increment:** independent expected results and failure controls
pass for the identified source/package in both the established matrix and any
advertised downstream environment. New language/runtime behavior requires new
evidence; prior passing fixture counts remain historical at their own source.

## Modern SDK and full-runtime follow-up

- [ ] SC04/SC05/SC07/SC08: include DOS386 stages/startup/libraries in each
  advertised modern SDK with source-bound provider identity and installed/
  relocated compilation. Publish named `.EXE` applications with their DPMI/
  runtime requirements and independently verified guest receipts. The six
  Linux/macOS/Windows host cells do not automatically supply a DOS guest.
- [ ] EM01–EM06 and SC02/SC06: compare complete Cowgol/compact CrispBASIC
  EM44 results with correctly specialized DOS386 native output; add shared
  debugger/session metadata only while preserving true DPMI startup, guest
  exit, exception and output behavior. The full native/Wasm EM runner and
  instruction budget remain distinct from browser-side DOS execution.
- [ ] W64-1/W64-4: review open #134's bounded i386/m68020 native long-long
  work before reuse, then qualify every actually emitted wide operation/helper
  and conversion on DOS386. That candidate adds neither complete EM integer64
  nor wider DOS pointers. W64-2/W64-3 modern Linux/macOS/Windows ABI targets,
  and conditional Linux RV64/FreeBSD, have independent profiles and tests.

**Acceptance:** source-bound SDK/application releases pass the actual advertised
DOSBox or downstream FreeDOS/CWSDPMI environment with corruption, startup,
timeout and wrong-result controls. Existing counts stay tied to `51c3e61b`;
new host packages or full-interpreter releases add no inherited guest evidence.
