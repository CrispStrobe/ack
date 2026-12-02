# Prepared Intel macOS qualification

This is a **prepared, unpublished** workflow overlay for
`ci/macos-intel-4c9ee7a2-20261202`, parent commit
`4c9ee7a2d19df66f12568a034bdc3f3c14e91806`. Nothing here publishes a branch,
dispatches or retries a workflow, updates a Git ref, or edits the active ACK
documentation checkout.

The proposed run qualifies **Intel macOS only**, using `macos-15-intel`. It
preserves the original main macOS job's build and test commands and action pins.
The two previous `macos-latest` arm64 attempts remain unsuccessful attempts;
this separate workflow cannot change their check conclusions. A successful
future run will need its own run, job, checkout, host and artifact evidence.

## Exact tree to publish after review

Use the six files beneath `tree/` as replacements against the exact parent
tree. Do not add the preparation scripts, reports or `original/` directory to
the one-off branch.

| Identity | Value |
| --- | --- |
| Parent commit and compiled checkout | `4c9ee7a2d19df66f12568a034bdc3f3c14e91806` |
| Parent and compiled source tree | `e27db8a8af3c55047fb039f924e5cc19737e8903` |
| Expected complete prepared branch tree | `afaec9933a4232f516fcd7e1b1d600913d4cf152` |
| Workflow name | `ACK Intel macOS qualification (4c9ee7a2)` |
| Automatic event | Push to `ci/macos-intel-4c9ee7a2-20261202` only |
| Runner | `macos-15-intel` |
| Permission | `contents: read` |
| Timeout | Original 30 minutes |

Create the commit with the six workflow replacements **before creating the
branch ref directly at that commit**. A temporary branch pointing at the
unmodified parent could start the original workflows. This overlay is for the
isolated qualification branch; it is not intended for merging into main.

`comparison.json` provides the exact six file paths, modes, byte lengths,
SHA-256 digests and Git blob identities. The prepared tree identity was computed
without writing Git objects: the script reconstructs the full original tree
from 9,148 leaf entries, verifies it equals the known parent tree, replaces only
the six workflow blobs, and hashes the resulting tree. The checked-out
compiler source deliberately remains the **entire original main tree** through
the pinned checkout action; it does not use the workflow-overlay tree.

## Trigger isolation

| Workflow file | Prepared event | Jobs that can start on branch creation/push |
| --- | --- | --- |
| `.github/workflows/ccpp.yml` | Exact branch `push` only | `build-macos` only |
| `.github/workflows/brickwright-smoke.yml` | `workflow_dispatch` only | None |
| `.github/workflows/brickwright-wasm-release.yml` | `workflow_dispatch` only | None |
| `.github/workflows/cuf64-runtime.yml` | `workflow_dispatch` only | None |
| `.github/workflows/release.yml` | `workflow_dispatch` only | None |
| `.github/workflows/wasm.yml` | `workflow_dispatch` only | None |

The actual repository default-branch setting is **main**, independently
confirmed by the parent together with the current main SHA above. The legacy
branch named `default` is not the repository's default-branch setting. All six
workflow files at current main were checked: none declares `workflow_run`,
`repository_dispatch`, `workflow_call`, `check_run`, `check_suite` or `status`.
Thus no repository workflow on the confirmed default-branch commit subscribes
to completion of this new workflow. The trigger inventory is retained in
`comparison.json`; it does not claim an inventory of external integrations.

For the five manual-only workflows, every job, action pin, command, permission,
concurrency setting and other non-trigger property is preserved. For
`ccpp.yml`, Linux and Windows jobs are absent from the prepared overlay. The
original Mac PR/label/manual-only job condition is removed so its exact-branch
push trigger can execute it. The workflow name is distinct, while its original
environment, concurrency policy and read-only permission remain unchanged.

## Original Mac job preserved

The original source is retained verbatim at
`original/.github/workflows/ccpp.yml`; `original-macos-job.yml` is the extracted
original Mac job. The comparison parses YAML with a loader that keeps GitHub's
literal `on` key and proves the original eight steps remain equal and ordered,
apart from adding `checkout.with.ref` with the exact source commit.

| Original step | Prepared behavior |
| --- | --- |
| Pinned checkout action | Same action SHA; adds exact main `ref` |
| `brew` | Same `brew install python lua@5.4 coreutils make libconfig pkg-config` command |
| Python build dependencies | Same `libconf==2.0.1` installation into `.obj/python-deps` |
| Check reproducible MIPS assembler tables | Same Python command |
| Preserve MIPS table reproducibility controls | Same action pin, condition, artifact name and path |
| `make` | Same `gmake` and all 16 following regression commands, in order |
| Preserve optimizer binary-output regression | Same action pin, condition, artifact name and path |
| Preserve EM library reproducibility controls | Same action pin, condition, artifact name and path |

The four original command blocks and four original action uses are recorded in
`comparison.json`. The original pins are:

- Checkout: `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1`.
- Artifact upload: `actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9`.

## Added source and host receipt

Two steps are added, yielding ten authored steps. Immediately after checkout,
an inline Python script verifies the exact Git commit and tree, requires an
empty worktree status **including untracked and ignored files before build**,
and records the actual OS and architecture through `uname`, Python's platform
information, `sw_vers`, Actions runner fields and optional macOS `sysctl`
probes. It requires Darwin, `x86_64`, `RUNNER_OS=macOS` and `RUNNER_ARCH=X64`,
and rejects Apple Silicon capability or Rosetta translation when reported. The
optional `sysctl` keys may be absent on Intel; their status and output remain
in the receipt. The repository, push event and exact branch ref are checked.

The receipt also records workflow SHA/ref, run ID, run attempt, workflow job key,
runner image version and runner name. It is written below `RUNNER_TEMP` after
the source-status capture, leaving the source checkout untouched. Validation
failures are written into the receipt before the step fails. The final added
step uses the same pinned upload action with `always()` and treats a missing
receipt as an error.

Original artifact names continue to use `${{ github.sha }}`, which identifies
the one-off workflow commit. The new artifact
`ack-intel-macos-source-host-4c9ee7a2-<run-id>-<attempt>` explicitly binds the
separate compiled source commit/tree to the actual Intel macOS host. Its
pre-build source/host check is not evidence that the original build and test
steps passed; that result must come from the completed job and retained
regression artifacts.

## Local verification and reproduction

Run from any directory with Python 3 and PyYAML available:

```sh
python3 /workspace/scratch/ea3c7b80cb78/macos-fallback-preparation/prepare.py
```

This reads only the pinned Git objects from the neighboring `ack` checkout,
uses `GIT_NO_LAZY_FETCH=1`, and writes only within this preparation directory.
It verifies exact trigger isolation, preservation of original steps and other
workflow configuration, source/host Python syntax, and the complete parent and
prepared tree identities. `changes.patch` is the complete six-file diff.

This preparation passes those local checks. It has not executed on macOS and
is not a substitute for the future hosted job outcome.
