# EM library reproducibility — 2026-12-01

This continuation addresses the remaining EM library differences observed in
the current WASM package audit. It builds on main `919090f4`, MIPS continuation
PR #93 at `35bbd33c`, and the saved request/offline repairs in PR #100 at
`d5022011`. The work is preserved in
[PR #105](https://github.com/CrispStrobe/ack/pull/105). The separate 8051 assembly
and Pascal implementation lane is unchanged.

Before the fresh build, main advanced to `ac29fdc5` through PRs #102 and #104.
Their four disjoint paths are adopted without changing the incoming filesystem
decoder or source-addressed Brickwright prerelease workflow. The target API
gate passes 50 controls after this reconciliation. The publisher's four-language
CP/M smoke establishes its narrow prerelease scope; it does not replace the
full WASM/native or browser qualification gates below.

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
node tests/wasm/c-source-metadata.mjs \
  --package .obj/wasm/extracted \
  --native-report .obj/wasm/em-library-reproducibility/source/qualification.json \
  --output .obj/wasm/em-library-reproducibility/hosted-source
```

For the hosted comparison, generate the native report with the staging and
checkout used to build that package. The harness requires matching source
identities and checks all retained input/output hashes.

## Qualification and delivery boundary

Fresh full-package build, end-to-end library reproducibility checks, hosted
frontend replay, applicable CI and final integration are in progress. Their
receipts must identify the actual tested source and package. Raw archive
timestamps and native build provenance are separate from reproducible packaged
payloads; no whole-distribution or cross-host byte identity is claimed here.

PR #105 is stacked to preserve the preceding work without duplicating it.
Integrate #93 and #100 first, then retarget #105 to current main, review its
prospective tree and require the applicable green checks. Do not merge it into
the work branch. Existing main/default delivery authorization remains in effect;
`default` must only advance after the required final integrated gates.
