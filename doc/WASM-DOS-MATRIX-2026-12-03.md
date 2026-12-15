# DOS86 execution in the hosted compiler matrix

Status: implementation, all five applicable CI jobs and independent artifact
audits passed at `7da0314f`. The complete matrices now record 432 checked
executions and 160 explicit exclusions per host. PR #125 was observed merged
externally at `5c3d21e9`, with `main` and `default` already aligned; the
[delivery review](audit/2026-12-03/dos86-matrix/delivery-review/completed-delivery.json)
verifies its exact reviewed tree and unchanged qualified implementation.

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
- [x] Pass 19 independent protocol groups and seven actual DOS controls.
- [x] Execute all 24 native and Node cells from the matching fresh package.
- [x] Complete the full Chromium, Firefox and WebKit matrix CI step.
- [x] Preserve the existing Occam DOS suite and pass all applicable CI jobs.
- [x] Independently audit and save complete local source/package/execution evidence.
- [x] Independently inspect the complete remote artifact and Chromium evidence.
- [x] Verify completed integration after the required candidate gates and
  remote refs, observed at external merge `5c3d21e9`.

The audited full matrices contain 592 compilation/comparison cells,
432 checked executions and 160 unexecuted cells per host. This adds exactly
the 24 existing DOS86 cells to the previous 408/184 baseline. Fixtures,
compiler/runtime implementation and the other targets' exclusions are unchanged.

## Complete remote qualification at 7da0314f

The [independent artifact audit](audit/2026-12-03/dos86-matrix/remote-7da0314f/summary.json)
passed against the downloaded bytes of artifact `15673041156`, whose identity
is independently recorded in [the completed CI snapshot](audit/2026-12-03/dos86-matrix/ci-completed.json).
It checks all 9,483 source entries against pinned Git and derives matrix
membership and fixture bytes from that source. The full WASM workflow passes
all 69 steps, including editor downloads, embedding, CP/M workers, three-engine
offline startup and actual EM-library regeneration.

| Compiler host | Compiled cells | Native-byte matches | Checked executions | Not run | DOS86 passed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Native oracle, repeated in each report | 592 | — | 432 | 160 | 24 |
| Node | 592 | 592 | 432 | 160 | 24 |
| Chromium | 592 | 592 | 432 | 160 | 24 |
| Firefox | 592 | 592 | 432 | 160 | 24 |
| WebKit | 592 | 592 | 432 | 160 | 24 |

The raw DOS files support 168 execution observations across seven report
groups: native repeats in three reports, while each of the four hosted engines
appears once. There are 24 distinct cell identities per compiler host. Every
DOS observation has actual guest result `00 00`, exact pinned expected output,
empty stderr and bounded host completion. The auditor also verifies the
emitted/copied program, launcher, configuration, commands and complete retained
file inventory. The remote control receipt passes 19 protocol groups and seven
real controls; the preserved Occam DOS suite passes all 64 cases, 32 per target.

The [package audit](audit/2026-12-03/dos86-matrix/remote-7da0314f/package-audit/summary.json)
verifies all 146 full-package files, 551 decoded filesystem payloads, 218
normalized runtime archives and 61 WASM modules. Actual EM regeneration checks
2,460 members, 34 complete archives and 2,528 scheduled/executed recipes.
The independent MIPS-only package passes all 28 native/Node comparisons and
28 checked executions per host with no exclusions. Its 103 common payloads
and 17 common WASM modules match the full build.

The full compiler ZIP is 13,682,869 bytes, SHA-256
`df907542245140250e728c2fe1064395edea294c09858da141151a198a9414a6`.
The [comparison with qualified source 4c9ee7a2](audit/2026-12-03/dos86-matrix/package-comparison/comparison.json)
rehashes the new bytes against the authenticated prior manifest: all 145
non-manifest assets, 551 payloads and 218 complete normalized archives match.
The manifest and ZIP retain their new source/build identities. All 218 raw
native archive hashes differ in their recorded provenance, while other raw
payload hashes and the native ACK/CP/M emulator hashes match. Old raw archives
were not downloaded again; no raw-header comparison or new native-host
qualification is inferred. The public `4c9ee7a2` release keeps its identity.

### Retained bytes and audit limits

The [retention receipt](audit/2026-12-03/dos86-matrix/remote-7da0314f/retention.json)
identifies [the 39,084,324-byte archive in five parts](audit/2026-12-03/dos86-matrix/remote-7da0314f/archive-parts.json)
with SHA-256 `7881f568917bd8283e15a68d07ee0b1000d5542e3aad89e9fa53cc1fc762ecca`.
Recover the parts from the [historical replay worktree](audit/README.md).
All 19,901 retained files, representing 355,634,225 raw bytes, were compared
directly with the original ZIP after reopening both containers. This preserves
the complete full and MIPS matrices, all DOS controls and Occam DOS output,
both compiler ZIPs, all qualification/build receipts and EM regeneration logs.
The [retained inventory](audit/2026-12-03/dos86-matrix/remote-7da0314f/retained-files.json.gz)
records every hash. The [omitted inventory](audit/2026-12-03/dos86-matrix/remote-7da0314f/omitted-files.json.gz)
explicitly accounts for the remaining 15,507 files, including duplicate package
copies, other suites' raw output and raw EM regeneration archives.

The complete 200,078,339-byte original artifact remains separately identified
by its GitHub ID and digest. Replaying the original full artifact verifier
requires that ZIP; the retained archive is not a relabelled copy of it. Other
runtime qualification receipts are scanned at their top level by the broad
audit; the new DOS matrix bytes, package identities, matrix membership and EM
regeneration have the separate deeper checks described above. These checks do
not establish cross-host package reproducibility, mobile/webview support,
physical hardware results or language-wide conformance.

The remaining matrix exclusions are unchanged:

| Target | Unexecuted cells per host |
| --- | ---: |
| `minix68k` | 28 |
| `msdos386` | 28 |
| `osx386` | 28 |
| `osxppc` | 28 |
| `pdpv7` | 24 |
| `rpi` | 24 |
| **Total** | **160** |

The [separate DOS386 plan](WASM-DOS386-MATRIX-PLAN.md) is the next scoped
execution continuation from the delivered baseline; its 28 cells remain
unexecuted in this matrix, with implementation and qualification gates open.

## Completed delivery and retained-byte review

PR #125 was observed merged externally on 3 December 2026 at 05:29:39 CET as
`5c3d21e91a821032a0a7f1e466c75d4f1248a9a7`. At the separate read-only review
on the same date at 05:31:25 CET, `main` and `default` both named that commit.
Its complete Git tree `715d0a0ccf807e19285279ba2c87332817e64852` equals reviewed
candidate `ade9c2ae45738e04c436ed84859db35b8c1f853a`. All 7,997 entries outside
`PLAN.md`, `README.md` and `doc/` match qualified source `7da0314f`, including
their Git modes and object identities. The prior aligned `97d2f031` is a parent
of the merge; no shared history is rewritten by this closeout. The review
observed the merge and ref alignment; it did not perform or infer their updater.

The [bounded replay](audit/2026-12-03/dos86-matrix/delivery-review/summary.json)
rehashes all five transport parts and all 19,901 retained files, representing
355,634,225 raw bytes, with the 15,507 omissions separately accounted. It
replays the independent source-pinned audit of all 168 DOS execution
observations across seven report groups, checks complete full/MIPS matrix
membership and preserves the 24 distinct cell identities per compiler host.
The [package comparison replay](audit/2026-12-03/dos86-matrix/delivery-review/package-comparison.json)
rehashes the new package bytes and confirms all 145 non-manifest assets, 551
payloads and 218 normalized archives against the authenticated prior inventory.

This is retained-byte verification, with no new compiler, browser or emulator
execution and no redownload of the original full artifact. The original source,
workflow, package and failure identities remain unchanged. The
[reproduction instructions](audit/2026-12-03/dos86-matrix/delivery-review/README.md)
retain the portable replay tool and its precise limits. DOS386 qualification is
the separate unfinished continuation; its prospective counts are not added here.

## Local qualification at 7da0314f

The fresh, clean-source, DOS86-only package contains all six maintained
DOS86 language frontends. It is built with pinned Emscripten 4.0.23; its
source revision is `7da0314f44e7902cfb914c183a2befd2158b3475`, Git tree
`15f2596742d9303095fa5bd1ed9eeca2deb6630b`. No compiler or runtime implementation
changed from the starting main.

| Matrix host | Compiled cells | Native-byte matches | Checked DOS executions | Not run |
| --- | ---: | ---: | ---: | ---: |
| Native oracle, separately in each report | 24 | — | 24 | 0 |
| Node | 24 | 24 | 24 | 0 |
| Firefox 153.0 | 24 | 24 | 24 | 0 |
| WebKit 26.5 | 24 | 24 | 24 | 0 |

The three reports retain 144 actual execution observations (native is repeated
in each report) and 72 hosted/native byte comparisons. These are 24 distinct
fixture/optimization cells per host, not 144 distinct matrix cells. Both
browser runs use Playwright 1.62.0. The expected fixture text remains unchanged.

The [independent audit](audit/2026-12-03/dos86-matrix/local-7da0314f/audit.json)
checks all 9,483 source entries against pinned Git; unchanged fixture
constructors and 128 baseline fixture files; all 52 package files, 87 decoded
payloads, nine normalized archives and 154 native staging files. It checks
all 144 emitted/copy pairs and their actual guest files, all 72 hosted/native
byte comparisons, and raw hosted `artifactBase64`. The
[summary](audit/2026-12-03/dos86-matrix/local-7da0314f/summary.json) and
[retained inventory](audit/2026-12-03/dos86-matrix/local-7da0314f/retained-inventory.json)
identify the 2,746-file, 4,354,212-byte raw archive, including the package,
native staging, complete matrix/control/Occam output and dependency receipts.
Its SHA-256 is `6c78367736d47f9df905d60dd7bf80405e5bf0802cb6b89b9ffd8c16fd05e9c8`.
The [verifier](audit/2026-12-03/dos86-matrix/local-7da0314f/audit.py) imports no
production gate validators. Replaying all dependency identity checks also
requires the recorded external host dependencies; those emulator/library
binaries are not bundled in this evidence archive or compiler package.

The seven real controls include guest exit 1 despite host exit 0, wrong text,
missing trailing space, guest stderr, and a guest that first writes and closes
a `LOOP` marker and then times out without a result file. Reusing the real
successful directory is rejected before launch and leaves every existing byte
unchanged. The unchanged Occam DOS86 suite separately passes all 32 cases:
26 normal exits, four deliberate bounds/deadlock exits 134 and two deliberate
bad-oracle exits 1. The existing CI gate still tests both DOS86 and DOS386.

Local Chromium is not qualified. The Playwright CDN returned HTTP 403;
an independently hash-verified Debian Chromium 156.0.8078.79 printed its
version but failed at startup when `socket()` returned `Operation not permitted`.
The failure is retained, and no restriction was bypassed. The remote
[full WASM workflow](https://github.com/CrispStrobe/ack/actions/runs/47001087079)
has now passed all 69 steps, including its own Chromium and full matrices;
its downloaded artifact has passed the independent verification above.

### Reproduction

Use the native and hosted toolchain built by `scripts/build-wasm.py` from this
exact source, then provision the existing external DOS dependencies. For a
fresh DOS86-only package:

```sh
python3 scripts/build-wasm.py --targets msdos86
python3 scripts/fetch-dos-test-deps.py --output .obj/dos-test-deps
source .obj/dos-test-deps/env.sh
python3 tests/wasm/dos-execution.py \
  --staging .obj/wasm/native/staging --dosbox "$ACK_DOSBOX" \
  --dependency-receipt .obj/dos-test-deps/provisioning.json \
  --output .obj/dos-controls
python3 scripts/test-wasm-targets.py --targets msdos86 \
  --dosbox "$ACK_DOSBOX" \
  --dos-dependency-receipt .obj/dos-test-deps/provisioning.json \
  --output .obj/dos-node
```

Add `--skip-node --browser firefox` or `--skip-node --browser webkit` with a
new output directory for each browser. The ordinary full CI matrix does not
use `--targets`: it keeps all 23 targets and requires the DOS86 executions
alongside existing runner coverage. Emscripten, native build prerequisites,
Playwright/browser binaries and DOS runtime shared libraries must be installed;
the normal workflow records their setup. Old source/package receipts remain
bound to their own revisions.

## Independent remote audit gate

The [remote verifier](audit/2026-12-03/dos86-matrix/remote-audit/verify-dos86-artifact.py)
extends the established package and full-matrix membership audits with checks
of every retained DOS guest file. It derives the 24 cell identities and exact
expected text from pinned Git, compares the fixtures with the preceding
compiler baseline, and requires complete native/Node/Chromium, native/Firefox
and native/WebKit reports. It does not import the production DOS result
evaluator. Missing bytes, altered status/output, omitted cells or a DOS cell
marked `not-run` fail the audit.

Its [controlled replay](audit/2026-12-03/dos86-matrix/remote-audit/controls.json)
passes five controls: an actual local native/Firefox report is accepted;
missing result bytes, nonzero guest status with consistent replacement hashes,
wrong stdout with consistent replacement hashes, and an absent cell are each
rejected. The verifier's SHA-256 is
`be3319b293972fc07adff68726439756da2a414093514dc4a758bc011bb1e6ac`.
These controls qualify the verifier; they do not replace the required full
remote-artifact audit.

## CI checkpoints

The [full WASM job](https://github.com/CrispStrobe/ack/actions/runs/47001087079/job/143893596675)
passed all 69 steps at exact source `7da0314f`. The completed API snapshot and
independently fetched artifact metadata are retained in
[ci-completed.json](audit/2026-12-03/dos86-matrix/ci-completed.json).
Artifact `15673041156` is 200,078,339 bytes with SHA-256
`d5889575eafee7b48f228a943d46cbe38142c40a10e292ba6ec50a5624ff1426`.
Its run and artifact metadata both name the qualifying source. The snapshot
also preserves skipped PR runs and cancelled duplicate evidence-branch runs;
those are distinct from the five successful qualifying jobs.

At implementation source `7da0314f`, the [Linux job](https://github.com/CrispStrobe/ack/actions/runs/47001087207/job/143893769621)
passes all 72 steps, the [numerical job](https://github.com/CrispStrobe/ack/actions/runs/47001087022/job/143893740967)
passes all 13, and both [consumer compile jobs](https://github.com/CrispStrobe/ack/actions/runs/47001087077)
pass. Their retained API snapshots are [Linux](audit/2026-12-03/dos86-matrix/ci-linux.json)
and [numerical/consumer](audit/2026-12-03/dos86-matrix/ci-initial-passes.json).
macOS and Windows were skipped by the existing workflow policy; those skips
are not new executed qualifications. This continuation changes Linux test
infrastructure and preserves the compiler/runtime implementation.
