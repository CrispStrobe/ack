# Intel macOS qualification attempt on original main

**The complete host qualification did not pass.** Run `46979284131` and its sole
job `143815472278` ended `completed/cancelled`; the original combined `make`
step was cancelled. Public GitHub annotations establish that the job exceeded
its configured **30-minute execution limit**. The initial clean source/host
receipt and the 12 MIPS controls are verified, but those successful components
do not establish completion of the original Mac workload.

Actual host: **macOS 15.7.9, build 24G830, x86_64/X64**; runner image
`macos15`, version `20260824.0482.1`. The initial receipt identifies the exact
original main checkout and tree and verifies an empty worktree status,
including ignored and untracked files, before the build begins.

## Run and source identities

| Identity | Value |
| --- | --- |
| Workflow | `ACK Intel macOS qualification (4c9ee7a2)` |
| Run | [46979284131](https://github.com/CrispStrobe/ack/actions/runs/46979284131), attempt 1 |
| Sole job | [143815472278](https://github.com/CrispStrobe/ack/actions/runs/46979284131/job/143815472278), `build-macos` |
| Workflow head | `6df1088d7a900462bd31a48e5c67f5a37b7d962b` |
| Workflow tree | `afaec9933a4232f516fcd7e1b1d600913d4cf152` |
| Compiled source checkout | `4c9ee7a2d19df66f12568a034bdc3f3c14e91806` |
| Compiled source tree | `e27db8a8af3c55047fb039f924e5cc19737e8903` |
| Trigger | Push to `ci/macos-intel-4c9ee7a2-20261202` |
| Runner label | `macos-15-intel` |
| Assigned runner | `1000540478`, `GitHub Actions 1000540478` |

`final-head-runs.json` is the terminal exact-head inventory across all event
types and returns exactly one workflow run. `final-jobs.json` returns exactly
one job. `final-run.json` independently binds the run to the reviewed workflow
tree. The initial and make-in-progress snapshots are retained separately;
`cancelled-make-jobs.json` captures the transition before the always-upload
steps finished. No Linux, Windows, Wasm, release or other duplicate workflow
ran at this exact workflow head.

The publication history is recorded separately in `publication.json`; the
reviewed overlay, tree reconstruction and command-preservation comparison are
under `preparation/`. The workflow checks out the original main commit, so the
source tree being compiled is distinct from the workflow overlay. All eight
original Mac steps, including the complete `gmake` plus 16-regression-command
block, remain in order; only the checkout `ref` was added. Two source/host
receipt steps were added.

This run concerns **Intel macOS only**. The original arm64 attempts and their
runner-acquisition failures remain documented in the parent `native-hosts/`
directory; their conclusions are not changed by this separate run.

## Terminal outcome and its limits

| Original Mac step | Terminal API conclusion | Retained result |
| --- | --- | --- |
| Pinned checkout | Success | Exact original main checkout confirmed by the source/host receipt |
| `brew` | Success | Dependency step completed |
| Python build dependencies | Success | Dependency step completed |
| Check reproducible MIPS assembler tables | Success | All 12 controls and their retained bytes verified |
| Preserve MIPS table reproducibility controls | Success | Artifact `15658571029` retained and verified |
| `make` | **Cancelled** | Complete `gmake` plus 16-regression-command block did not complete |
| Preserve optimizer binary-output regression | Success | **No artifact uploaded; no files found** |
| Preserve EM library reproducibility controls | Success | **No artifact uploaded; no files found** |

The two added source/host verification and upload steps succeeded, as did setup,
checkout cleanup and job completion. In total, 12 API steps report success and
the combined `make` step reports cancelled. The outer job completed at
`2026-12-02T22:25:19Z`; raw runner and API timestamps are retained as supplied.

[browser-timeout-annotations.json](browser-timeout-annotations.json) records the
public GitHub annotation naming the 30-minute execution limit and the two
missing-file upload warnings. The API itself reports `cancelled`, so the
timeout diagnosis is attributed to that annotation instead of being inferred
from elapsed time. One connector log fetch returned `Transport closed`, retained
in [job-log-fetch.json](job-log-fetch.json). The public job page required sign-in
for detailed logs. **The last command reached inside the combined `make` block
remains unknown.** No separate compiler or regression error has been
established by the available log evidence.

Successful `always()` uploader steps do not establish that an artifact exists:
the original optimizer and EM uploads use `if-no-files-found: warn`. The final
complete artifact inventory contains exactly the MIPS and source/host artifacts.
There are no optimizer or EM metadata bytes to audit in this attempt.

## Verified source and host receipt

The source/host ZIP, artifact `15660304004`, is 1,070 bytes with SHA-256
`52d72c56f575e73d01ec51a8548e776ac5c4252d0ac21731d827cd10b8db6adf`,
matching GitHub metadata. Its sole regular member is retained verbatim as
`source-host.json`. The receipt binds the exact source commit/tree, clean initial
status, Darwin/x86_64 observations, macOS product/build version, runner identity,
workflow SHA/ref and run/attempt/job key. The optional Apple Silicon and Rosetta
`sysctl` keys were absent on this Intel host; their command results are retained.

[host-audit.json](host-audit.json) distinguishes these successful receipt checks
from the failed whole-job gate: `audit_passed=true`,
`source_host_receipt_passed=true`, **`qualification_passed=false` and
`passed=false`**. It also binds the timeout annotation by file hash and retains
the unknown last-command field. The original strict verifier mode rejects this
actual cancelled job; an explicit `--allow-unsuccessful-job` option is required
to audit its receipt without claiming successful qualification. That verifier
control is retained in `host-audit-control.json` and runs no compiler or CI job.

## Verified MIPS artifact

The first completed artifact is
`ack-mips-tables-macos-6df1088d7a900462bd31a48e5c67f5a37b7d962b`,
ID `15658571029`. Its retained ZIP is 49,443 bytes, with SHA-256
`97eb3fe2f990d522ce200a6db83ce7abedf9621f11857a1a470d0ca0d1b2eaa0`,
matching GitHub's artifact digest. The complete 65-member inventory is checked;
there are no duplicate, missing or unexpected entries.

`mips-source-receipt.json` reports a clean exact `4c9ee7a2` source checkout and
`e27db8a8` tree. The retained generator, Lua wrapper and two input fixtures match
their pinned Git source. All output file sizes/hashes and stdout/stderr hashes
match the receipt. All **12 cases** pass across the small and full MIPS32 inputs,
and each input produces identical generated files across its six traversal
modes. The small outputs also match the harness's independently specified exact
fixture. The controlled traversal logs agree with the requested order and
recorded traversal hashes.

`mips-artifact-audit.json` records the byte/source checks, separately from CI
execution evidence in the step metadata. These are generated-table
reproducibility controls, not a claim of whole-package reproducibility.

## Reproduce the completed byte audits

From the ACK repository root:

```sh
python3 doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-fallback/verify-mips-artifact.py \
  --repo . \
  --zip doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-fallback/mips-artifact.zip \
  --metadata doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-fallback/mips-artifact.json \
  --output doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-fallback
```

The verifier reads only pinned Git objects with lazy fetching disabled. It
checks explicit conditions without relying on Python assertions.

To reproduce the source/host receipt audit while preserving the unsuccessful
whole-job result, run from the ACK repository root:

```sh
python3 doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-fallback/verify-intel-host.py \
  --zip doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-fallback/source-host-artifact.zip \
  --metadata doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-fallback/final-artifacts.json \
  --run doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-fallback/final-run.json \
  --jobs doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-fallback/final-jobs.json \
  --head-runs doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-fallback/final-head-runs.json \
  --annotations doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-fallback/browser-timeout-annotations.json \
  --output doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-fallback \
  --allow-unsuccessful-job
```

Omitting the final option rejects the cancelled job as a failed qualification.

## Prepared regression audit, not executed

The independently reviewed verifier and explicit availability record are under
[regressions/](regressions/README.md). No optimizer/C source/padding/Algol
artifact audit was executed because those artifacts do not exist for this run.
The prepared verifier is not a passing regression result, and expected case
counts are not reported as completed observations.

The original Mac job does not run complete EM-library archive regeneration.
The eventual artifact named `ack-em-library-reproducibility-macos-*` covers
only the three checks configured in the original job: C source metadata,
archiver padding, and Algol member metadata. The retained evidence does not
establish that those commands were reached in this attempt. Artifact names
must not broaden that scope.
