# Actual CI Occam retained-evidence audit at 7ac588f5

All eight Occam target bundles from the current PR #111 source passed the new
retained-evidence gate against the clean source checkout. The 13-test retained
evidence regression suite also passed on each actual CI output bundle (104
target/test combinations, including the original-receipt positive control).
The saved Linux CI job subsequently completed successfully with all 72 actual
steps successful. This audit does not establish other workflow gates or PR
merge readiness.

## Source and CI identity

- PR: <https://github.com/CrispStrobe/ack/pull/111>
- Exact source revision: `7ac588f5814e4cac69e4f50d4bfde15737fc70ab`
- Source tree: `974f4c88e31bff9f05a5d6d241a87e1c1e5b2986`
- Branch: `work/occam-retained-evidence-20261202`
- Push workflow, attempt 1:
  <https://github.com/CrispStrobe/ack/actions/runs/46818542184>
- Native Linux job:
  <https://github.com/CrispStrobe/ack/actions/runs/46818542184/job/143246172006>
- Job completion: `2026-12-02T05:49:39Z`; runner label `ubuntu-24.04`;
  runner `GitHub Actions 1000536126`.

The raw workflow and job snapshots show exact source identity, the successful
build step, the runtime steps 29 and 31, the added corruption controls at step
30, and artifact publication at step 40. All 72 listed Linux steps passed.
The macOS and Windows jobs in this push workflow were skipped; their gates are
separate. `native-job-raw.json`, `workflow-jobs.json`, and `workflow-run.json`
retain the API responses. The check is scoped to this source revision and is
not transferable to a changed head.

## Artifact identity and preservation

Original artifact:
<https://github.com/CrispStrobe/ack/actions/runs/46818542184/artifacts/15573849499>

- Name: `ack-restored-runtimes-7ac588f5814e4cac69e4f50d4bfde15737fc70ab`
- Download size: **26,187,252 bytes**
- Download SHA256: `2669b51be04237e921f713c470b226a6d0c81190466a112c9128b20a09d1a2f1`
- All ZIP member CRCs passed; the original ZIP contains 5,928 entries.
- Only the **868 files** within the eight `occam-runtime/` target directories
  were selected for this audit. Other runtime output was not qualified here.

The eight `bundles/*.tar.xz` files preserve every selected file byte, including
the original `qualification.json` reports, compiled fixture binaries, copied
fixture sources, exact file outputs, and full EM interpreter logs. The
uncompressed selected content is 7,850,029 bytes; the eight compressed bundles
total 440,560 bytes. Archive metadata is normalized (regular files, mode 0644,
timestamp 0); this audit preserves file contents, not original filesystem
permissions or timestamps.

Each tar member was compared byte for byte with the original downloaded ZIP.
The complete member/size/SHA256 map and archive hashes are in `bundles.json`.
The packaged archives were then extracted safely into temporary directories
and replayed against the same source. `archive-verification.json` records that
successful replay. The full unrelated ZIP and duplicate extracted files are
not retained in the checkpoint.

## Qualification scope

| Target | Rows / compiler observations | Recorded executions | Exact file outputs | Retained files | Archive bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| em22 | 44 | 30 | 2 | 125 | 43,932 |
| em24 | 44 | 30 | 2 | 125 | 45,100 |
| em44 | 44 | 30 | 2 | 125 | 43,340 |
| emvm | 46 | 32 | 2 | 99 | 32,956 |
| linux386 | 44 | 30 | 2 | 94 | 54,444 |
| linux68k | 48 | 34 | 2 | 103 | 58,036 |
| linuxmips | 44 | 30 | 2 | 94 | 105,768 |
| linuxppc | 48 | 34 | 2 | 103 | 56,984 |
| **Total** | **362** | **250** | **16** | **868** | **440,560** |

The 362 rows consist of 210 ordinary successful execution observations, 32
runtime rejection observations, 112 compiler rejection observations, and
eight target-specific range ABI/narrow-store controls. ALT blocking and
nonblocking rows deliberately share their compilation, so 362 compiler
observations do not mean 362 distinct compiler invocations. Both optimization
levels are represented. All 16 retained file outputs are the expected four
bytes `00 ff 41 0a`. The three full EM bundles retain 90 interpreter logs.

The replay checks explicit expected output and diagnostic bytes, exits,
command identity and paths, source and binary bytes, fixture membership, file
roundtrips, and full EM log/warning rules. The 13 regression groups include
missing or contradictory diagnostics/streams/commands, wrong outputs/exits,
source and binary removal or mutation, rehashed wrong source/output content,
wrong target/optimization/original location, incorrect fixture membership,
and escaping retained paths. `replay-and-corruption.json` and `logs/` retain
the commands, counts, exit codes, and complete process output from each run.

## Source and compiler provenance

The eight original receipts identify clean source revision `7ac588f5`, the
original runner checkout/output locations, staged compiler/tool/library
hashes, and emulator paths/hashes. Source inventory hashes were compared
against 95 distinct paths in the clean reviewed checkout. The exact harness
and workflow hashes, per-target source inventories, staged tool identities,
and emulator versions/hashes are in `source-and-tool-provenance.json`.

The recorded compiler driver SHA256 is
`b6c8ad1de41ffec86862b3cc6329132e3c18492b9338978deda7fcd2b9dd1dce`;
the recorded Occam frontend SHA256 is
`c8171884801f8c7ed38f71cb7bfef5020df7a2f2bb33599e19f2e606eaea57dd`.
The full EM interpreter SHA256 is
`b44bfd7667f1d7bf5fb51ebaca71665d753fb78865c0f191a1480eb494f1e93a`.
Linux targets recorded QEMU `8.2.2 (Debian 1:8.2.2+ds-0ubuntu1.18)`;
each architecture's exact executable hash is retained in the provenance file.

These are native CI tool identities recorded by the fresh build, bound to the
successful run and source receipt. The native toolchain/emulator executable
bytes and complete staged libraries are absent from these selected output
bundles, so this replay does not independently rehash those native programs.
Terminal restoration and descriptor flag observations remain recorded
booleans; no separate raw terminal-state trace is reconstructed. The local
audit replays retained observations and deliberately altered copies; it is
not a second compiler build or target execution.

## Reproduce the archived replay

Use a clean checkout at the exact source revision above. The verifier uses
only Python's standard library and Git, writes temporary data under this
audit directory, and removes it on exit.

```sh
python3 verify.py --source-root /path/to/clean/ack-at-7ac588f5
python3 verify.py --source-root /path/to/clean/ack-at-7ac588f5 --corruptions
```

The first command verifies each archive and every retained member hash,
validates the exact reviewed harness hashes, and replays all eight receipts
against the source. The optional second command also repeats all 13 test
groups on each target. Original raw receipts remain inside the target
archives; no report is synthesized to replace them.
