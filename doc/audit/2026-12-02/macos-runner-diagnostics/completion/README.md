# Original-candidate macOS completion — 2 December 2026

The unchanged third attempt of [macOS job 143238388524](https://github.com/CrispStrobe/ack/actions/runs/46758560055/job/143238388524)
passed all 11 steps, completing at **2026-12-02 05:33:29 UTC**. The first two
attempts remain recorded as cancelled before runner acquisition in the parent
directory. They are not relabelled as successful.

This completion belongs to candidate **`8ae423cd8371c491ec2c30a438981b75627638c7`**.
GitHub checked out its historical prospective merge
**`79ccac4a33e9cb6af72667d0df1b06e34f285632`**. Both have tree
**`85575a2e7007e6f088d93a0b6088f4af0f31c65c`**. The raw prospective commit,
parents, completed job, annotations, artifact metadata and original required-job
results are preserved here.

## Independent retained-evidence audit

`audit.py` replays the downloaded evidence and checks it against the immutable
Git source. It passed, as recorded in `audit.json`. This is a new audit of retained
bytes and execution receipts, not a local rerun of the macOS compiler.

| Artifact | Exact ZIP bytes | Entries | SHA-256 |
| --- | ---: | ---: | --- |
| `optimizer.zip` — 15573778013 | 8,958 | 33 | `914910d48ffe8d9276edc6055d55a3ee9378dc49c1f6e074bb6e0b31bf4a0b54` |
| `em.zip` — 15573698144 | 1,133,811 | 861 | `c7709a97f15d54a13f19697460d6c3f55b56217e29f02e822bcdf7ddb33a0f28` |
| `mips.zip` — 15572188858 | 49,445 | 65 | `9d6c833c2bd171de5a7cd0f96952151a8541269f5a39559b09bb992299e72ea5` |

All three ZIP sizes and hashes match GitHub's artifact metadata, and every ZIP
entry passes CRC validation. The original ZIPs retain the raw reports, source
inventories, generated output, command stdout/stderr and binary controls without
duplicating their extracted contents.

The replay verifies:

- All **9,132 source entries** against Git content and types, plus the 9,124
  regular-file modes. The eight macOS symlink permission masks are host metadata,
  not Git properties. Changing only those masks from `0755` to the Linux
  receipt's `0777` exactly reproduces the earlier Linux inventory digest.
- **Four optimizer cells**, eight actual retained codec round trips, and both
  deliberately corrupted binary controls.
- **Twelve MIPS controls**, all 36 generated output files, exact small-fixture
  expectations, keyword associations, and exercised traversal orders.
- **Ninety C source-metadata cells**, their fixture/input membership, compact
  source suffixes, width/debug contracts, and **36** direct physical-input
  comparisons. The 37th reported comparison observes native tool stability;
  those native executables were not included in these artifacts.
- **Forty-two Algol support members**, pinned C source hashes, expected member
  names, retained compact/decoded bytes and logical source filenames.
- **Sixteen archive-write controls** against independently reconstructed complete
  normalized archive bytes, zero odd padding, and the retained print control.
  The eighteenth control's extracted files were not retained; its successful
  command/boolean and unchanged archive snapshots remain recorded separately.
- **963 retained file-reference hashes** and all recorded successful command
  exits in the inspected source-metadata, Algol and archive-control reports.

The original candidate branch has **ten successful required actual jobs**.
`historical-ci.json` retains the full run/job snapshots. The four consumer jobs
each have nine successful steps and their expected opposite-lane step skipped.
Duplicate skipped workflows/jobs are excluded from passes. Two cancelled push
runs for the same SHA belong to the separate
`work/occam-retained-evidence-20261202` branch; `later-cancelled-runs.json`
preserves that attribution. They are not failures of the original #108 branch.

## Subsequent source boundary

During completion, #107 merged externally into main `d7fc748b`, and #108 advanced
to **`2c48ceb8e556025ba2ebe38a0ab510c61a7061a6`**, tree `499afd33`.
`concurrent-integration.json` proves that its 9,132 leaves exactly combine the
original nine-path #108 delta and the thirteen disjoint incoming paths.
Those incoming paths include substantive 8051 compiler/runtime changes.
**This historical macOS completion and its ten-job record do not qualify that
new candidate or authorize its integration.** Fresh candidate gates and package
qualification remain necessary.

## Limits and replay

Native compiler/codec/archiver executables and the complete staged Algol
archives are absent from these three artifacts. Their reported hashes and
unchanged-during-execution observations are not independently rehashed here.
Algol line counts remain observations. Complete EM-library regeneration,
all-target WASM/browser execution and whole-package reproducibility are separate
scopes; this audit makes none of those new claims. The job-log connector returned
`Transport closed`, so no complete native build-log review is claimed.

From an ACK checkout that contains `8ae423cd`, run:

```sh
python3 doc/audit/2026-12-02/macos-runner-diagnostics/completion/audit.py --repo .
```

The script needs only Python's standard library, Git, the retained files in this
directory, and the pinned Git objects. It writes `audit.json` beside itself.
