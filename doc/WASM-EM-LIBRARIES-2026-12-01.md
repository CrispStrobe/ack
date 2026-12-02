# EM library reproducibility — 2026-12-01

**Current status, 2 December 2026:** #105 is merged. Predecessor `8ae423cd`
passes actual regeneration of 2,460 members and 34 archives, the complete
WASM/browser matrix, independent package/regeneration audits and all ten
applicable CI jobs, including macOS. Current #108 candidate `2c48ceb8`
incorporates merged #107 compiler/runtime changes and requires fresh
qualification and artifact verification. See [the delivery record](WASM-DELIVERY-2026-12-02.md)
for both source boundaries and remaining integration/main/default gates. The
local failures and incomplete earlier runs below retain their original
revisions and evidence limits.

This continuation repairs EM library payload differences and adds a permanent
fresh-regeneration check. It is preserved in
[PR #105](https://github.com/CrispStrobe/ack/pull/105), reconciled with current
PR #93 at `b2eb1a57` and main at `4906e26b`. The separate 8051 assembly and
Pascal implementation lane is unchanged.

Recent work was reconciled before further changes: PRs #98, #99, #102, #103,
#104 and #106 are already in main; PR #100 is integrated into #93. Earlier
API, language-gap, matrix and package recovery branches are ancestors of this
combined tree. The remaining old all-targets branch changes are superseded by
the current portable output capture, measured runtime profiles and 148-pair
catalogue, so replaying them would reintroduce stale behavior. PR #95 remains
with the separate 8051 owner.

PR #105 had been automatically closed when its former base branch was deleted.
The original base was restored, the PR reopened and retargeted to #93, and its
head advanced by ordinary ancestry-preserving commits. No duplicate PR or
rewritten shared history was needed.

## Two concrete defects

The ANSI C frontend stores the physical preprocessor input path in `source`,
while line markers update `FileName` and `LineNumber`. Its final `ms_src`
message combined that logical line count with the temporary physical filename.
Consequently, a different temporary directory or generated filename changed
otherwise identical EM library members. The correction uses the logical
`FileName`, matching the existing legacy C behavior and the documented
source-line/file pairing. It leaves the existing line-count convention intact.

No earlier compact code or debug record is changed. In particular, debug
`N_SO` retains the physical input filename, while `N_SOL` and `fil`/`lin`
continue following their existing logical source rules. This change does not
make debug builds independent of their physical input paths.

The `aal` archiver rounded an odd final read up to an even write length without
setting the extra byte. That byte came from a previous use of its buffer.
Separately, copying an odd member used a seek to reserve padding, which did not
extend the file when it was the last operation. The correction explicitly
writes zero in both cases. Member contents, names, order and native symbol-index
offsets retain their original contract. Old archives with nonzero padding or
an omitted final padding byte remain readable.

The WASM packager continues normalizing only archive timestamps, ownership and
modes. It preserves member and padding bytes, so it cannot hide a recurrence of
either defect by rewriting their contents during packaging.

## Algol C and readable EM inputs

The Algol support build preserves C preprocessor line markers and applies
`-P` only to its readable `.e` EM inputs. Suppressing markers for C had erased
the logical filename that the corrected final source message needs: 42 C
members, 21 each in EM24 and EM44, then retained temporary filenames. Removing
`-P` from every input would instead break the readable EM stage. The split
keeps both input contracts intact. The actual archive metadata check verifies
all 42 C members, rather than only testing the frontend in isolation.

Native Windows builds intentionally omit the EM24/EM44 Algol images and
archives. Their Algol archive assertion was removed from the Windows workflow;
C metadata and archive-padding checks remain there, and the Algol assertion
remains on its supported POSIX and WASM build paths. This correction does not
establish that every earlier Windows failure had the same cause.

## Regression oracles

`scripts/test-c-source-metadata.py` compiles five explicit source-marker fixtures
under two physical filenames, at three word/pointer models and three line/debug
modes. The 90 cells have independent expected filename and line-count values.
The raw source controls retain their physical filenames. An optional retained
compiler supplies the original failures and a byte-exact check that the entire
compact prefix before the final source message is unchanged.

`tests/archiver/padding.py` independently encodes expected archives, including
native ACK object records and symbol-index positions. It checks creation,
member lists, append/replace/delete rewrites, legacy archives, extraction,
printing and I/O block boundaries. Only header timestamp/ownership/mode fields
at fixture-derived offsets are masked; every other byte is compared.

`scripts/test-em-library-reproducibility.py` exercises the real driver and
archive member-list pipeline at EM22/24/44 and `-O0`/`-O1`. Each cell compiles
two C library members with independently varied temporary roots, requires exact
member and metadata-normalized archive equality, links a separate main and
executes both resulting images through the checked EM interpreter. The expected
output is `ACK 84` followed by a newline, with exit status zero.

`tests/wasm/c-source-metadata.mjs` replays each retained native source case
through the actual packaged C frontend in a fresh bounded worker. It verifies
the package and reference identities, preserves every resulting compact
artifact and requires complete native/WASM byte equality.

## Initial controlled results

These are component results, preceding the fresh combined package gate:

| Gate | Original tools | Repaired tools |
| --- | --- | --- |
| C source metadata, 90 cells | 72 logical-filename failures; 18 raw controls pass | 90 pass |
| C before/after prefix, source and debug checks | Original failures retained separately | 217 checks pass |
| Archive padding, 18 controls | 14 fail; 4 pass | 18 pass |
| Existing 811-member archive gate | Existing independent oracle | 15 controls and two expected-output i386 executions pass |
| Actual EM library pipeline, six model/optimization cells | All six fail repeatability | 12 member, six archive and six executable comparisons pass; 12 expected-output executions |

The retained old WASM C stage reproduces 72 mismatches against repaired native
output and matches the 18 raw controls. All 90 old WASM outputs match the
retained old native outputs exactly, including debug records. Thus the negative
control isolates the intended source-record change. Its package/source mismatch
is retained explicitly; it is not current-package qualification.

## Reproduce the component gates

```sh
python3 scripts/test-c-source-metadata.py \
  --staging .obj/staging --output .obj/em-library-reproducibility/source
python3 tests/archiver/padding.py \
  --aal .obj/staging/bin/aal --output .obj/em-library-reproducibility/padding
make +em-interpreter
python3 scripts/test-em-library-reproducibility.py \
  --staging .obj/staging --output .obj/em-library-reproducibility/pipeline
python3 scripts/test-c-source-metadata.py \
  --staging .obj/wasm/native/staging \
  --output .obj/wasm/em-library-reproducibility/source
node tests/wasm/c-source-metadata.mjs \
  --package .obj/wasm/extracted \
  --native-report .obj/wasm/em-library-reproducibility/source/qualification.json \
  --output .obj/wasm/em-library-reproducibility/hosted-source
```

For the hosted comparison, generate the native report with the staging and
checkout used to build that package. The harness requires matching source
identities and checks all retained input/output hashes.

## Fresh combined package

The complete native and hosted package was rebuilt from clean source
`d4f465db718261a88ce3c0f80dbd0d1f24fa674f` (Git tree
`eb3ef8465844e62fa41c7cd16fe5275441990c5b`). Its source inventory contains
9,117 files and has SHA-256
`b393d951d41ccd020037c2e8d4cc5c4a0f1dbb5707a82f0b722610d31d32b7c6`.
These are distinct Git-tree and source-inventory identity formats.

| Package identity | Value |
| --- | --- |
| ZIP size | 11,539,370 bytes |
| ZIP SHA-256 | `7f0379fc2392c35b5d51f7ea77561d90f5569fa908267f841810ad26f5c45ed3` |
| Manifest SHA-256 | `b17d3b235631b18430b747646506f70258cbbeb0560e9e0a6caaa0cdd482ba34` |
| Packaged scope | 146 files, 550 embedded payloads, 23 targets, 148 language/target pairs |
| Original native staging | 646 files; inventory `d913dc163ba2bf9d35246c6f14ac494a233dc9994fc45ff76c3be7c51b9d6762` |

The package and its independent audit are saved remotely in the
[evidence directory](https://github.com/CrispStrobe/ack/tree/469c3eeb30ab1c5dc50b35cbaf8de9e46265d2b7/doc/audit/2026-12-01/em-library-continuation-d4f465db). The audit checks ZIP membership and
duplicate names, extracted asset bytes, all 550 decoded payload lengths/hashes,
manifest/build-receipt source linkage, and the complete original native staging
identity. It was saved before the later workspace restart.

Gate commit `140a162e226b9deb968a0846d9f609d5a2609536` changes only
`.github/workflows/wasm.yml`, `scripts/test-em-library-rebuild.py` and
`tests/wasm/em-library-rebuild.py` relative to the package source. The remote
`package-to-harness-comparison.json` records that comparison. Subsequent
documentation commits do not relabel the package as built from a later source.

## Local observations and the raw-evidence gap

**The table records completed observations from this session. Its complete raw
receipts were lost when the execution environment restarted before their archive
upload completed.** The remotely saved package/audit and the newly recovered
19-control test receipt remain available; the reconstructed summary is not a
replacement for the missing raw bundle.

| Observed gate at `d4f465db` | Completed result before restart |
| --- | --- |
| Native C metadata | 90/90 cells and 37/37 preservation comparisons |
| Actual Algol C archive records | 42/42 members |
| Archive padding | 18/18 controls |
| Existing archive member-list suite | 811 members, 15 controls and two checked i386 executions |
| Real EM library pipeline | Six model/optimization cells; 12 member, six normalized archive and six executable comparisons; 12 checked executions |
| Packaged C frontend replay | 90/90 complete native-byte comparisons |
| CP/M public API in Node | 37/37 native-byte comparisons and executions; 82/82 controls |
| CP/M execution workers | Node and Firefox each execute 37 programs and pass 64 controls; 21 native control comparisons |
| Builder / target / request / offline contracts | 31 / 50 / 22 / 20 passing controls |
| Brickwright package smoke | C, Pascal, Modula-2 and BASIC CP/M programs pass |
| Full native matrix | 592/592 compilations; 408/408 checked executions; 184 cells explicitly not executed |

The 37 C preservation comparisons above are the current-tool checks in the
fresh report. The earlier 217 checks also used a retained original compiler;
the denominators describe different comparisons. Earlier component evidence
already saved on the evidence branch retains its original source identity.

The interrupted upload was a 13,285,928-byte archive containing 11,995 retained
files (11,996 tar members including its inventory). Its recorded SHA-256 is
`9c5674997dfa0430da1052026805187a73597891c8edf9b6a9524d4319b7b082`.
All archived bytes/modes had been checked before upload, but **the archive is
not available remotely**. `unavailable-local-evidence.json` preserves its
identity and this limitation. `summary.json` reconstructs the observations
recorded during the session and explicitly keeps final qualification open.

## Permanent fresh library regeneration gate

`scripts/test-em-library-rebuild.py` derives the exact ordered member and
archive inventory from the completed native graph and recipes. It requires a
clean source/package match, verifies the complete native staging identity, and
requires the original complete graph to be up to date. Before deleting any
generated output, it preserves and independently verifies the original bytes.

The intended rebuild invalidates 2,444 library members plus 34 raw and 34 staged
archives, changes both `TMP` and `TMPDIR`, and regenerates the selected outputs.
A recorded Ninja projection copies exactly those nodes, their direct dependencies
and their original shell recipes. Existing native tools and generated Algol EM
inputs remain protected external inputs. This scope matters: the complete graph
would also regenerate two Algol bootstrap frontends and two runtime input sets.

Preview and actual execution must each contain exactly the expected 2,512
recipes. An independent archive parser checks member names, order, lengths,
bytes and zero padding. Every regenerated member must equal its original;
every metadata-normalized archive must equal both its original and the payload
already embedded in the package. Protected inputs, all other staged files and
the existing package must remain unchanged. Surviving outputs and failure
receipts are preserved after an unsuccessful rebuild.

**The actual 2,444-member/34-archive regeneration gate has not passed locally.**
The first attempt stopped at a killed post-invalidation Ninja preview
(`-9`, no output, 2.23 seconds), before recompilation. Its 2,478-entry baseline
snapshot was independently verified and used to restore all 2,512 generated
outputs. The complete 646-file staging inventory matched the original package.
A separate read-only preview exposed the four extra Algol bootstrap/input
recipes, leading to the projection described above.

The next attempt was killed during the original complete-graph preflight,
before invalidation. The final harness runs this preflight before loading the
large package payload and full plan, then requires the later validated target
list and manifest/graph digests to match exactly. It distinguishes killed
processes and timeouts from genuinely pending build work.

The last bounded attempt, using gate commit `140a162e` and implementation source
`d4f465db`, was again killed at that original preflight after 0.65 seconds,
with a 22,420 KiB parent resident set and no invalidation. No rebuild recipe
executed in any of these attempts. The original outputs, protected inputs and
all package files were reverified before the workspace restart. Process
termination was observed; an OOM cause or compiler defect was not established.

After the restart, both final gate files were recovered from exact remote
commit `140a162e`, their Git blobs and SHA-256 hashes checked, and all **19
control groups passed again with exit code zero**. The fresh log and process
receipt are remotely preserved under `recovered-controls/`. These controls
qualify the test logic; CI must still produce a successful actual rebuild receipt.

Run the real gate after all package/runtime comparisons that bind to the original
native staging inventory; a rebuild can change raw metadata and that inventory
even when the normalized packaged payloads are identical:

```sh
python3 tests/wasm/em-library-rebuild.py
python3 scripts/test-em-library-rebuild.py \
  --package .obj/wasm/extracted \
  --output .obj/wasm/em-library-reproducibility/rebuild
```

The WASM workflow runs the control groups early and this actual regeneration
check after the package, compiler, browser and offline qualification. Its
existing evidence artifact includes the rebuild receipts and snapshots.

## Incomplete hosted and browser qualification

The native matrix passed in each of three attempts, but the Node processes
were killed with signal 9 after reporting 409, 99 and 39 successful compilation
rows. The saved partial checkpoints had 408, 96 and 32 rows, respectively;
none was a complete hosted comparison receipt. The third attempt used a bounded
JavaScript heap and malloc arena setting; it still failed and is not presented
as a remedy. Those original partial artifacts were in the unavailable raw bundle.

The CP/M execution-worker result above is a valid observation of Node/Firefox
execution of retained artifacts. Broader browser-side compiler and application
checks remain incomplete: the initial embedding check timed out, and later
sequential Firefox EM-matrix, embedding, offline and lifecycle attempts failed
or crashed. Chromium/WebKit were not qualified locally in this continuation.
No full current-source hosted or three-browser package pass is claimed.

## CI and delivery boundary

The older PR #105 source `0f7610e49b99d337051fdabe9029e332befb6b5f` completed
[WASM run 46701608129](https://github.com/CrispStrobe/ack/actions/runs/46701608129)
with all 66 steps successful. Artifact metadata identifies artifact
`15522634443`, 181,280,408 bytes, digest
`7ab6d999e4b8c7302861a4693f1fc0d925a0325c303614d952b2161462951571`.
This continuation checked the run and artifact metadata, not the downloaded
artifact contents. That success belongs to the older source and does not qualify
the reconciled PR head or replace the lost local receipts.

The current CI snapshot is preserved with the evidence. Main `4906e26b`'s
[WASM run 46706737182](https://github.com/CrispStrobe/ack/actions/runs/46706737182)
failed at the restored Occam control step; its exact log diagnostic was
unavailable at the snapshot. Its cause is not classified. Current #93/#105
qualification, artifact audits and the final integrated checks remain required.

Integrate #93 (which already contains #100), then retarget #105 to current main,
inspect the combined tree and require the applicable green checks. Do not merge
#105 into the work branch. Existing guarded main/default delivery authorization
remains in effect; `default` advances only after the required final integrated
gates. The existing scheduled integration handoff carries these source and
evidence boundaries.

This gate measures fresh EM library members and archive payloads using retained
native tools and generated Algol EM inputs. Raw archive timestamps, debug builds,
fresh bootstrap, whole-distribution rebuilds and cross-host byte identity remain
outside its intended result.
