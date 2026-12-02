# Intel macOS qualification of original main

**In progress:** at the 2026-12-02 22:00:14 UTC observation, the sole Mac job
was running the original `make` step. Checkout, the clean-source/Intel-host
guard, dependency installation, MIPS regression and its artifact upload had
succeeded. This snapshot is not a completed macOS qualification result.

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

`initial-head-runs.json` is an exact-head inventory across all event types and
returns exactly one workflow run. `initial-jobs.json` returns exactly one job.
`initial-run.json` independently binds the run to the reviewed workflow tree.
The actual macOS product/version and CPU architecture will be reported after
the source/host receipt is uploaded and byte-verified.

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

## Reproduce the completed byte audit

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

## Remaining evidence

The combined `make` result, optimizer artifact, C source/archiver/Algol metadata
artifact and actual source/host receipt remain outstanding at this snapshot.
`verify-intel-host.py` is prepared to bind the completed job and exact-head
inventory to that receipt once available; its existence is not a passing
execution result.

The original Mac job does not run complete EM-library archive regeneration.
The eventual artifact named `ack-em-library-reproducibility-macos-*` covers
only the three checks actually invoked: C source metadata, archiver padding,
and Algol member metadata. Artifact names must not broaden that scope.
