# DOS386 execution in the hosted compiler matrix

Status: full source-bound qualification and independent original-artifact
audit pass at `51c3e61b190763f50ec0fa6d0576d6bb7a2954ef`.
All five applicable CI jobs and portable retained replay pass.
[PR #126](https://github.com/CrispStrobe/ack/pull/126) is delivered at
`ea20570b4f8c89230c24812a943c06126b7b3759`. The
[delivery receipt](audit/2026-12-03/dos386-matrix/delivery-review/completed-delivery.json)
verifies the reviewed candidate tree, both remote refs and a fresh full replay. The existing local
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

## Full hosted qualification and package audit

The [independent full-artifact audit](audit/2026-12-03/dos386-matrix/audit/full-artifact/summary.json)
passed on the original downloaded Actions artifact from run `47036602915`.
Artifact `15687554174` is 208,792,630 bytes with SHA-256
`1d6d1f5463247a6a17c7cfba0b0055e88103fbe64445e989ff91ea1b9560a41d`.
Its actual bytes match independently retrieved GitHub metadata. The complete
original inventory contains 38,710 files and 582,448,757 uncompressed bytes;
its canonical digest is bound into the passed audit.

The unchanged 148 language/platform pairs across 23 targets retain all 592
fixture/optimization cells. Actual complete reports establish these totals:

| Compiler host | Compiled cells | Native-byte comparisons | Checked executions | Explicit exclusions |
| --- | ---: | ---: | ---: | ---: |
| Native, repeated in each browser report | 592 | — | 460 | 132 |
| Node | 592 | 592 | 460 | 132 |
| Chromium | 592 | 592 | 460 | 132 |
| Firefox | 592 | 592 | 460 | 132 |
| WebKit | 592 | 592 | 460 | 132 |

Every host has zero compilation or execution failures. The 28 DOS386 cells
add to the delivered DOS86 result of 432 checked executions and 160 exclusions.
The audit derives complete membership and expected classifications from pinned
source. It deeply verifies 364 DOS observations: 168 DOS86 and 196 DOS386,
covering 52 distinct cells in each of seven recorded native/hosted groups.
Native observations repeat across the three browser reports, so these are
not 364 distinct fixture/optimization combinations.

The remote 32 protocol groups, all 16 real adapter controls and the separate
64-case Occam DOS gate pass. The latter is verified from its own actual guest
files and does not replace either failed local attempt below. The isolated
MIPS package has its own complete 28-cell native/Node membership and 28 actual
hosted/native byte matches, independently derived and checked by the
[companion audit](audit/2026-12-03/dos386-matrix/audit/package-comparison/comparison.json).

The full compiler ZIP is 13,682,862 bytes, SHA-256
`6a3698a6050d0274024787f0627159af337d79c4b05fef7289be1292f165a080`.
Its clean 9,530-entry source inventory matches the scoped local build.
The [actual package comparison](audit/2026-12-03/dos386-matrix/audit/package-comparison/comparison.json)
authenticated the delivered `7da0314f` package from its Git-pinned archive
parts, then compared both packages' bytes. All 145 non-manifest assets, 551
decoded payloads and 218 normalized runtime archives are identical. The source
manifests and native build provenance retain distinct identities; raw native
archive hashes are recorded separately from normalized payload bytes. The
published `4c9ee7a2` release keeps its identity.

The package audit also verifies actual EM regeneration: 2,460 members in 34
archives across 2,528 recorded recipes. The complete workflow passes the
three-browser editor/download, embedding, CP/M worker and disconnected-startup
gates. The independent audit's deeper guest-byte checks cover DOS; other
qualification reports retain the narrower checks stated in its limits.

The remaining exclusions are explicit:

| Target | Cells per host |
| --- | ---: |
| `minix68k` | 28 |
| `osx386` | 28 |
| `osxppc` | 28 |
| `pdpv7` | 24 |
| `rpi` | 24 |
| **Total** | **132** |

The [next-scope plan](WASM-REMAINING-EXECUTION-PLAN.md) explains the missing
execution environments and proposes a bounded MINIX68K C pilot.

## Durable evidence and portable replay

The [retained full-CI evidence](audit/2026-12-03/dos386-matrix/remote-51c3e61b/README.md)
contains 24,476 original files and 455,835,425 raw bytes in eight archive parts.
Their reassembled 61,947,192-byte archive has SHA-256
`564cb8fa54c05e119ee130488416f1ad4bb7b43d1d23eaee529e176b2e9fced9`.
Complete included and omitted inventories account for all 38,710 original
files exactly once. The 14,234 omitted files belong to other qualification
families whose raw evidence is outside this selected deeper audit scope;
all 93 original qualification reports remain retained. CWSDPMI source and
notices accompany the archive as separate supplements.

The [portable full replay](audit/2026-12-03/dos386-matrix/audit/full-retained-replay/summary.json)
passed on its first attempt. It checked every part, all retained bytes and
permission modes, and all 5,247 explicitly synthetic parent directories.
It then repeated the DOS, controls, Occam, package/EM, isolated MIPS and
predecessor-package checks. Every one of its 10,686 actual original-member
reads is present and bound to the independently audited original inventory.
The [three retention controls](audit/2026-12-03/dos386-matrix/audit/full-retained-replay/controls-summary.json)
accepted the complete replay and rejected a repaired-hash inventory omission
and an unavailable required raw EM archive. These checks do not rerun the
compiler, browsers or DOS, and the selected archive retains its own identity
separate from the original Actions ZIP.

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

## CI and delivery

The following workflows identify exact implementation `51c3e61b`:

| Workflow | Observed result at this checkpoint |
| --- | --- |
| [Full WASM and browsers](https://github.com/CrispStrobe/ack/actions/runs/47036602915) | Passed, all 69 steps, including the complete target matrix, editor/offline/CP/M gates, EM regeneration and isolated MIPS package. |
| [Linux compiler/runtime](https://github.com/CrispStrobe/ack/actions/runs/47036603042) | Passed, 72 successful steps. |
| [Numerical runtime](https://github.com/CrispStrobe/ack/actions/runs/47036602776) | Passed, 13 successful steps. |
| [Both consumer compile jobs](https://github.com/CrispStrobe/ack/actions/runs/47036602757) | Both passed; each has nine successful steps and one conditional skip. |

The [source-bound CI records](audit/2026-12-03/dos386-matrix/ci/summary.json)
record all five successful jobs, the two policy-skipped jobs and their exact
completion times. Original-artifact verification, package comparison and portable full retained
replay pass; integration completed at `ea20570b4`.
macOS and Windows are skipped by the existing workflow policy and are not
newly qualified by this test-infrastructure change. The consumer-pin job is a
compatibility control for its historical compiler; fork-head checks this
candidate. Later documentation/evidence commits must preserve all 7,999
implementation entries of qualified source `51c3e61b` before delivery.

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
