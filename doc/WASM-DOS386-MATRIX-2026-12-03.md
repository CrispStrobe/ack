# DOS386 execution in the hosted compiler matrix

Status: implementation and scoped native/Node qualification pass at
`51c3e61b190763f50ec0fa6d0576d6bb7a2954ef`. All five applicable CI jobs pass;
the independent full-artifact audit and guarded delivery remain open in
[PR #126](https://github.com/CrispStrobe/ack/pull/126). The existing local
Occam negative-control timeouts below remain failures, separately from the
passing new matrix and adapter controls.

## Starting source and scope

The continuation follows the [DOS386 plan](WASM-DOS386-MATRIX-PLAN.md).
Review of 128 remote branches and the recent PRs found the completed DOS86
adapter in PR #125, with no competing DOS386 implementation. That PR merged
externally as `5c3d21e91a821032a0a7f1e466c75d4f1248a9a7`; both `main` and
`default` were observed there. Its complete tree equals reviewed candidate
`ade9c2ae`, and its qualified implementation and retained evidence were
independently checked before starting this work. The
[DOS86 delivery review](audit/2026-12-03/dos86-matrix/delivery-review/completed-delivery.json)
keeps that observation separate from the new implementation.

This increment executes the 28 existing `msdos386` cells: C, Pascal,
Modula-2, ACK BASIC, Fortran, Occam and Algol 68, two unchanged fixtures each
at `-O0` and `-O1`. It also reruns the 24 DOS86 cells. No compiler/runtime
source, fixture text, expected output or language profile changes.

## Execution contract

Both DOS targets share one result checker. Each run uses a fresh directory
and copies the exact emitted program, native-ACK-built launcher and recorded
configuration. A pass requires bounded emulator completion, host exit zero,
actual guest termination word `00 00`, exact expected stdout after CRLF-to-LF
normalization only, and an existing empty stderr file. Required executions
cannot become successful `not-run` cells. The complete matrix rehashes the
runner inputs, copied programs and retained guest evidence before closing.

For DOS386 the launcher is still a real-mode `.COM` program, assembled with
`-DTARGET386=1` to execute `TEST.EXE`. The adapter copies the pinned CWSDPMI
binary and starts it with `-p -s-`. The batch checks its exit status, then a
separate real-mode probe invokes `INT 2Fh/AX=1687h` and records the actual AX
and BX words. The probe must report an installed host with 32-bit client
support. The exact startup marker and raw probe bytes are required, and a
failure marker rejects the run before any guest result can qualify it.
CWSDPMI is checked against the provisioning receipt and its bytes are rehashed
alongside the launcher, probe, configuration and emitted executable.

The old DOS86 helper entry points remain compatible wrappers. Supplying
`--dosbox` still requests DOS86 execution; adding `--cwsdpmi` requests DOS386
for selected cells. Ordinary full WASM CI requests both. DOSBox-X and CWSDPMI
remain external test dependencies, outside delivered compiler/application
packages. Browser-produced DOS programs run in native DOSBox-X; this does not
add browser-side DOS execution.

## Scoped qualification at 51c3e61b

The matching package was built from a clean checkout with pinned Emscripten
4.0.23. Its full Git tree is `ec3fb965a7abba79721e8fc7394036617c1fba5d`; the
9,530-entry source inventory has SHA-256
`50231e4a93615281f3fd17b208858b439fc3c0d603bdcbf75fe473ed066840f2`.

| Target | Native checked executions | Node checked executions | Node/native byte matches |
| --- | ---: | ---: | ---: |
| `msdos86` | 24 | 24 | 24 |
| `msdos386` | 28 | 28 | 28 |
| **Total** | **52** | **52** | **52** |

Both scoped hosts have zero failed or unexecuted cells. The result includes
the four Algol 68 cells and preserves significant BASIC/Fortran spaces and
the existing fixture labels. These are 52 distinct cells per host and 104
execution observations, not 104 distinct language/fixture combinations.

The scoped compiler ZIP is 1,827,916 bytes, SHA-256
`07c70d5755b4274d39d20faf0419e733c97dbf59862eccc4b6c8ed9ea773b02f`.
The [independent audit](audit/2026-12-03/dos386-matrix/audit/development-receipts/local-audit-3-package-matrix-controls-original-occam.json)
checks all 60 package files, 115 decoded payloads,
19 normalized archives, 201 native staging files and the complete source
inventory. It verifies all actual guest bytes and hosted/native comparisons.
The auditor does not import the production result checker; its
[nine controlled cases](audit/2026-12-03/dos386-matrix/audit/development-receipts/auditor-controls-inventory-binding.json)
reject repaired-hash corruptions of guest status, stdout, DPMI evidence,
matrix membership and the CWSDPMI input.

The [audited adapter controls](audit/2026-12-03/dos386-matrix/audit/development-receipts/real-controls-audited.json)
pass 32 dependency-free protocol/identity groups and 16 actual
DOS controls: seven preserved DOS86 cases and nine DOS386 cases. The new
controls include a real protected-mode exit 1 despite host exit 0, wrong text,
significant whitespace, stderr, a durable-marker guest timeout, and two
independently encoded MZ installers. One installer exits 1; the other exits
zero without installing a DPMI host. Both fail before guest launch. Reusing
an existing success directory is rejected without changing its bytes.

The [retained local evidence](audit/2026-12-03/dos386-matrix/local-51c3e61b/README.md)
preserves 3,377 files and 38,163,826 original bytes in a 5,725,384-byte archive,
including the matching scoped package, native staging with executable modes,
all matrix and control files, and both failed Occam attempts below. Exact
CWSDPMI source and notices accompany the copied test inputs. A separate
[portable replay](audit/2026-12-03/dos386-matrix/audit/retained-replay-inventory-binding/summary.json)
verified every retained byte and mode after extraction to a new directory,
then passed the independent source/package/native and guest-evidence audits.
That replay checks saved observations; it does not execute DOS again.

## Preserved local Occam failures

The unchanged separate 64-case Occam DOS suite has its own results:

| Attempt | Observed outcome |
| --- | --- |
| Initial full local run | 63/64 passed; DOS386 `deadlock -O1` reached the 25-second emulator timeout. |
| Focused replay of the exact failed executable | Passed in 16.8617 seconds with the same configuration, launcher, dependency bytes and 25-second bound; result `86 00` and the required deadlock diagnostic. |
| One full local retry | 62/64 passed; DOS386 `bounds -O0` and `bounds -O1` reached the same timeout. Both deadlock cells passed. |

The [original failed run](audit/2026-12-03/dos386-matrix/audit/development-receipts/occam-original-failure-audited.json)
and [failed retry](audit/2026-12-03/dos386-matrix/audit/development-receipts/occam-retry-failure-audited.json)
retain their own independent raw-byte checks. The bounds executables in the failed retry are byte-identical to their passing
counterparts in the original run. The original failing deadlock executable
also equals its passing `-O0` counterpart. The two full runs have identical
source hashes, native staging inventory, dependencies and configuration.
Every timeout retains empty guest stdout/stderr and no completed result file.
No timeout or output oracle was relaxed, and no further local retry was run.

These observations establish variable bounded execution time locally. The
precise cause is unproven. The inherited `abort()` fallback repeatedly calls
`raise(SIGABRT)` and then performs another fallback loop; DOS cannot implement
the requested signal termination, and its protected-mode `getpid()` crosses
DOS interrupt boundaries. That source inspection suggests a possible execution
cost but is not a measured causal profile. A runtime repair would be a separate
scope. The unchanged remote 64-case gate retains its own source-bound result;
its success does not relabel either failed local attempt.

## Required remote gates and delivery

The following workflows identify exact implementation `51c3e61b`:

| Workflow | Observed result at this checkpoint |
| --- | --- |
| [Full WASM and browsers](https://github.com/CrispStrobe/ack/actions/runs/47036602915) | Passed, all 69 steps, including the complete target matrix, editor/offline/CP/M gates, EM regeneration and isolated MIPS package. |
| [Linux compiler/runtime](https://github.com/CrispStrobe/ack/actions/runs/47036603042) | Passed, 72 successful steps. |
| [Numerical runtime](https://github.com/CrispStrobe/ack/actions/runs/47036602776) | Passed, 13 successful steps. |
| [Both consumer compile jobs](https://github.com/CrispStrobe/ack/actions/runs/47036602757) | Both passed; each has nine successful steps and one conditional skip. |

The [source-bound CI records](audit/2026-12-03/dos386-matrix/ci/summary.json)
record all five successful jobs, the two policy-skipped jobs and their exact
completion times. Independently downloaded artifact checks remain open at
this checkpoint. The prepared full-artifact and portable retained auditors
have not yet qualified the remote result. macOS and Windows are skipped by the existing
workflow policy and are not newly qualified by this test-infrastructure change.
The prospective full-matrix totals are 460 checked executions and 132 explicit
exclusions per host; they must not replace the preceding 432/160 results until
the complete reports pass. The published `4c9ee7a2` package keeps its identity.

## Reproduction

With the native prerequisites and pinned SDK installed, use a fresh output
directory for every run:

```sh
python3 scripts/build-wasm.py --targets msdos86 msdos386
python3 scripts/fetch-dos-test-deps.py --output .obj/dos-test-deps
source .obj/dos-test-deps/env.sh
python3 tests/wasm/dos-execution.py \
  --staging .obj/wasm/native/staging --dosbox "$ACK_DOSBOX" \
  --cwsdpmi "$ACK_CWSDPMI" \
  --dependency-receipt .obj/dos-test-deps/provisioning.json \
  --output .obj/dos-controls
python3 scripts/test-wasm-targets.py --targets msdos86 msdos386 \
  --dosbox "$ACK_DOSBOX" --cwsdpmi "$ACK_CWSDPMI" \
  --dos-dependency-receipt .obj/dos-test-deps/provisioning.json \
  --output .obj/dos-matrix
```

The ordinary full workflow keeps all 23 targets and the three browser engines.
MINIX68K, both Darwin targets, PDP V7 and VideoCore remain separate execution
work. The [next-scope assessment](WASM-REMAINING-EXECUTION-PLAN.md) proposes
a bounded MINIX68K application-ABI pilot after this delivery. No physical-hardware, mobile/webview, cross-host reproducibility or
language-wide conformance claim is added.
