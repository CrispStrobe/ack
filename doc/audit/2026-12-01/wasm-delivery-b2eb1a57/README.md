# PR #93 Wasm artifact audit — 1 December 2026

The independent downloaded-artifact audit passed for source
`b2eb1a570956384c777ccbd5b9dd8b24904e5096`.

- Run: https://github.com/CrispStrobe/ack/actions/runs/46707677483
- Artifact: https://github.com/CrispStrobe/ack/actions/runs/46707677483/artifacts/15530045686
- Artifact API: https://api.github.com/repos/CrispStrobe/ack/actions/artifacts/15530045686
- Downloaded ZIP: 180,468,128 bytes, SHA-256
  `a60c3b291e79de758aa8e7754d829947af4babb9632a7326ea76737bc3dec8b2`.
- Full distribution: 11,555,833 bytes, SHA-256
  `a8421e78ece8f2e75d28da0a6845f49ad15ec6c6e0298aeadda70e1ab0d7ef56`.
- MIPS-only distribution: 1,705,472 bytes, SHA-256
  `6e4e58d67961f538b8522e24332644a4e4f9c11d7d758dd0a89e32b87f51feaa`.

## Independently checked

The downloaded outer artifact matches GitHub's exact digest and length; all
32,006 ZIP entries pass CRC and have unique safe relative paths. Each nested
distribution ZIP has exact manifest membership, byte-identical outer/inner
copies, verified lengths/hashes and verified decoded filesystem payloads.
The full package has 146 files, 550 payloads, 23 targets and 148 language/target
pairs; the clean MIPS-only package has 58 files, 102 payloads and seven pairs.

Both manifest/build-receipt pairs and applicable qualification receipts bind
to the same clean source. An independent Git archive of that immutable commit
reproduces the 9,111-file source inventory digest
`96ab07ff67161e14d2a080ff9e55a3225638471dd3dac681619034d56d65e731`.
The native-staging inventories' fingerprints, file counts, driver hashes and
payload-native hashes are internally consistent with their package manifests.
The native executables themselves are not present in the downloaded artifact.

The three complete target-matrix receipts and the MIPS-only receipt retain
4,200 native/hosted program artifacts. Their actual downloaded bytes match all
recorded sizes and hashes. The 2,396 hosted artifacts match the corresponding
native program bytes directly. Recorded execution observations are rechecked
against expected output and termination (including the explicit PC boot-loop
contract), without rerunning the programs.

Node, Chromium, Firefox and WebKit each retain 592 comparisons and 408 checked
execution observations, plus 184 explicitly unexecuted cells. The native oracle
is repeated in the three browser matrix receipts; those repetitions are not
additional unique language/target coverage. The separate MIPS-only build has
28 native/Node comparisons and 28 execution observations per host.

The artifact includes 88 qualification files: 60 aggregate `status: passed`
receipts, 20 boolean `passed: true` receipts, and eight Occam runtime files with
raw result arrays and no aggregate status. The audit preserves that distinction and separately verifies all 362 Occam
rows against the pinned source fixtures: 210 ordinary executions, 32 runtime
rejections, 112 compiler rejections and eight independent ABI/narrow-store
controls. It checks exact row membership, source and generated-negative-source
hashes, recorded exit conditions, expected stdout bytes, 250 program-artifact
references (including repeated ALT references), and 90 interpreter logs. The
recorded warnings must match the actual logs; successful full-EM observations
must contain only the harness's explicitly allowed warning classes.

The original Occam receipts do not retain actual stderr bytes. The audit checks
negative diagnostic labels and exit conditions, but cannot independently replay
the diagnostic-byte comparison. Terminal modes and descriptor preservation are
recorded as checked boolean observations, and the file-roundtrip harness deletes
its output after checking it. Those underlying observations therefore cannot be
reconstructed from this artifact alone; no stronger claim is made.

The audit also verifies all 111 public CP/M compiler-contract program artifacts,
74 direct hosted/native byte comparisons and the 111 retained expected-output
execution observations. All 189 target-editor downloads (63 per browser) match
their hashes and the exact native oracle program bytes. Each editor receipt's
native-qualification hash identifies the corresponding matrix receipt.

The detailed per-file table retains verified source/package bindings, browser
identities, editor/embedding/offline counts and CP/M worker summaries.

## Retained audit files

- `audit.py`: runnable independent verifier; exits nonzero on a failed check.
- `audit.json`: results, identities, boundaries and receipt-level summary.
- `retained-matrix-artifact-inventory.json.gz`: all 4,200 checked program records.
- `source-inventory.json.gz`: independently regenerated Git-source inventory.
- `additional-artifact-inventory.json.gz`: 640 verified Occam program/log, public
  compiler-contract and target-editor artifact references.
- `verification-receipts.tar.xz`: 92 exact raw qualification/manifest/build files
  from the outer artifact, plus their length/hash index.
- `receipt-bundle-index.json`: the same exact receipt index in plain JSON.

The outer 180 MB artifact need not be committed to Git. To repeat the audit,
download artifact 15530045686 and supply a Git checkout containing the pinned
commit:

```sh
python3 audit.py --artifact /path/to/artifact.zip \
  --repository /path/to/ack --output /path/to/audit-output
```

This verifies retained CI evidence and distribution bytes. It does not rerun
compilers or browsers, qualify PR #105, establish reproducibility of a fresh
whole-toolchain build, or replace outstanding macOS/native/integration gates.
