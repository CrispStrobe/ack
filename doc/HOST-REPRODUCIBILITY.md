# Cross-host compilation on EM44 and CP/M

The [comparison](../scripts/test-host-repro.py) builds one fixture per language
twice per host, target and optimization level in separate directories. It
uses the same logical source path, headers, descriptors, startup objects
and archives. Native ACK uses its own host programs in a temporary SDK
with the target files from the Wasm package. The original SDK is untouched.

| Language option | Fixture | Stages through compact EM | EM44 exit |
| --- | --- | --- | ---: |
| `c` (default) | [mul.c](../tests/ego/mul.c) | `cpp.ansi`, `em_cemcom.ansi` | 126 |
| `pascal` | [mul.p](../tests/ego/mul.p) | `em_pc` | 0 |
| `modula2` | [mul.mod](../tests/ego/mul.mod) | `em_m2` | 0 |

| Target | Level | Compared files in driver order |
| --- | --- | --- |
| EM44 | 0 | Compact EM `.k`, load file `.out` |
| EM44 | 1 | `.k`, optimized EM `.m`, load file `.out` |
| EM44 | 2–4, native | `.k`, `.m`, EGO output `.gk`, second optimizer output `.g`, `.out` |
| CP/M | 0 | `.k`, `.m`, assembly `.s`, object `.o`, linked `.out`, image `.com` |
| CP/M | 1 | `.k`, `.m`, `.s`, optimized assembly `.so`, `.o`, `.out`, `.com` |
| CP/M | 2–4, native | `.k`, `.m`, `.gk`, `.g`, `.s`, `.so`, `.o`, `.out`, `.com` |

The default run compares levels 0 and 1 on all requested hosts. CI adds
`--native-ego` to test levels 2 through 4 on native compiler hosts. EGO
uses the packaged EM44 descriptor. The Wasm compiler supports levels
0 and 1. The packaged runners in Node execute images from **all** levels.

EM44 links EM directly. CP/M needs the compact optimizer even at level
zero. Native ACK uses `-t` to retain the original files. In Node and
browsers the public compiler worker produces the final image. The
[test helper](../scripts/host-repro-stages.mjs) replays each intermediate
with the packaged internal driver's fixed `-c.suffix` stop option. It checks
that the stages match the corresponding prefix of the worker's actual
trace. In browsers each intermediate uses a separate packaged worker.
This releases its Wasm heaps before the next replay. Node calls the
same internal driver directly. The public compiler API is unchanged.
Comparison starts at EM and leaves out preprocessor listings with
host-specific include paths.

## Reproduce

Use a clean checkout, ACK's [Wasm build dependencies](WASM.md), Node
and Python. Browser runs also need Playwright with the requested engines.
The following uses the native compiler built by the packager.

```sh
python3 scripts/build-wasm.py --targets em44 cpm
for lang in c pascal modula2; do
  out=".obj/host-repro/$lang"
  python3 scripts/test-host-repro.py --language "$lang" --native-ego \
    --staging .obj/wasm/native/staging --package .obj/wasm/package \
    --output "$out" --browser chromium --browser firefox --browser webkit
  python3 tests/host/repro.py "$out" --package .obj/wasm/package --require-ci-reference
done
```

For Linux and Node alone, omit the browser arguments and
`--require-ci-reference`. To select a local binary,
add e.g. `--executable chromium=/path/to/chromium`. Use a new output
directory for every invocation. With a released native SDK, fetch both
source commits into this repository first. Its `SOURCE.json` and the
Wasm revision must resolve to the same Git tree. For Linux staging
without `SOURCE.json`, use the exact packager build. Its full inventory
hash and file count must match the Wasm manifest. This lets newer test
scripts replay a saved SDK without attributing the SDK to the test
revision. The fixture must still match the package revision in Git.

The [workflow](../.github/workflows/host-repro.yml) shares one Linux-built
package across the runners. The macOS and Windows jobs build their own
programs directly in clean checkouts at the package revision. Each job
checks the OS and machine type with `--expect-host`. The Python package
check sorts file paths case-sensitively even on Windows. Git supplies
the tree ID via `git show -s --format=%T` to avoid the earlier
[UCRT64 revision parsing error](audit/2026-12-01/mips-reproducibility/windows-harness-failure.json).
The Windows jobs in [#299](https://github.com/CrispStrobe/ack/actions/runs/48947882218/job/150576421522)
and [#303](https://github.com/CrispStrobe/ack/actions/runs/48951670990/job/150576144860)
both built ACK and then failed on `rev-parse --verify REV^{tree}` before
compiling a fixture. The regression test compares the new lookup with
the tree recorded inside the Git commit. It rejects brace arguments,
empty output, a malformed ID and multiple tree IDs. The Windows runs
must still qualify the updated branches.

The workflow runs on pull requests and on pushes to `ci/hp7-*` and
`main` when the listed harness, package, workflow or fixture paths change.
Each language has a separate report. A failure in one leaves the other
two eligible to run and fails the overall job.

## Reading the results

- `summary.json` records the source tree, package, host tools, source and
  target inputs, original sizes and SHA-256 digests. The output directory
  retains the raw intermediates and images. The first native build is the
  reference for every other build. A missing file or differing byte fails
  the comparison, even if all linked images agree. For changed bytes the
  report includes the first offset and both byte sequences. The
  [negative controls](../tests/host/repro.py) change an object byte,
  truncate EM and remove EM without changing the executable. If native
  compilation stops early, `nativeFailure` records the command, status,
  raw stdout and stderr in hex, hashes of surviving intermediates and
  the first absent file. A separate control simulates that partial build.
- Node and browser builds keep each successful replay even if another
  replay or the worker link fails. `wasmFailures` records the requested
  file, diagnostic and available stage statuses. A warning fails the run
  even when every byte matches. If a host stops before producing any
  evidence for a repeat, that repeat appears under `untested`. Each repeat uses
  a fresh browser process. Later repeats and other hosts still run after
  a crash. Any such failure fails the overall qualification. An invalid image
  produces a `runnerError` for that image. The runner keeps results on
  either side of the failure and the Python check rejects the run.
- No generated output bytes are normalized. For the separate comparison
  of existing native archives with packaged inputs, the [archive
  helper](../scripts/build-wasm.py) normalizes only timestamp, UID, GID
  and mode. A reported difference in an original SDK remains visible
  even when the common-input compiler test passes. This test isolates
  compiler behavior from independently rebuilt libraries.
- The [same packaged runners](../scripts/host-repro-run.mjs) execute all
  images in Node. EM44 must emit `126\n` with the language-specific exit
  above. CP/M must emit `126\r\n` and return normally to the command
  processor. Its emulator
  reports 0, which does not expose the C return value. Stderr must be empty.
- On macOS and Windows the job also supplies `--reference` with the
  matching language directory from the original Linux job. Before
  importing any images the check requires the four Linux reference cells
  at levels 0 and 1, plus six native cells with `--native-ego`. It requires
  both repeats per participating compiler host, matching guest results
  and an unbroken set of stage comparisons. It reconstructs
  each comparison from the saved files and checks both original hashes
  and sizes. It then executes the Linux image alongside the local builds.
  Windows uses its own compiler programs and assembler with the shared
  EM44 data. [Stock Windows](../build.py) omits EM44 target libraries and
  the CP/M backend. The Windows EM44 job is a shared-data experiment.
  Windows CP/M is explicitly excluded and never counted as passing.

The CI jobs require `--require-ci-reference`. This checks the three
browser entries, the Linux revision, the native tool inventory, the
driver digest and the staging digest against the package build. The
consumer rehashes the complete Linux inventory and checks every reported
compiler program against its entry. For the 18 startup files and libraries
on EM44 and CP/M, it also checks each original Linux digest against the
staging list and the package's filesystem inventory. The Linux digest
after archive metadata normalization must match the shared bytes. Other
hosts can use the packaged files even when their own SDK omits them.
Older references without the staging list can only be replayed locally.
Local runs can use fewer browsers or an SDK built from the same tree.
The original schema without a language field is accepted only for C.
The reader rejects duplicate JSON keys at every depth, including two
records for the same runtime path. Replay checks the types of retained
results as well as their values. A boolean `false` cannot stand in for
exit code `0`, and a numeric `1` cannot stand in for a successful
byte comparison.
The controls remove all Firefox evidence together, change the compiler
identity and attempt to substitute another language.
Swapping the Pascal and Modula-2 frontend names in a synthetic trace
must also fail when all three EM44 files still match byte for byte.

A reference that drops native levels, claims a Node compile at level 4
or changes either `.gk` or `.g` with an identical final executable must fail.
The following counts describe a successful run across all three fixtures.
A cell is a language, target and optimization level. The Linux job compares
each output with the first native build. Other jobs also compare that build
with the retained Linux files and execute the saved image.

| Expected coverage | Cells | Comparisons at 0–1 | Native comparisons at 2–4 | Executions at all levels |
| --- | ---: | ---: | ---: | ---: |
| Linux, Node and three browsers | 30 | 486 | 126 | 156 |
| Each macOS architecture with Node | 30 | 216 | 252 | 114 |
| Windows EM44 with Node | 15 | 60 | 90 | 57 |

These checks cover the listed fixtures only. Mobile browsers and physical
targets require separate testing.

## Audit a saved native run

For the Linux reference alone, extract the Linux artifact into
`.obj/reference` and its `wasm/ack-wasm.zip` into `.obj/package`.
Set `REVISION` to the full checkout SHA from the artifact name.
For a pull request this is the tested merge commit. Verify the ZIP
digest against GitHub Actions before running the packaged code.

```sh
python3 scripts/check-host-replay.py .obj/reference/host-repro \
  --host linux-x86_64 --revision "$REVISION" --package .obj/package \
  --require-audit --rerun
```

This checks the three original Linux summaries, reconstructs 612 file
comparisons and executes all 156 retained images in Node. It includes
both builds from each browser and the native EGO levels. It can run
while a Mac or Windows job is still waiting for a runner. Older Linux
artifacts lack `audit.json`. Omit `--require-audit` for those archives.

To check a Mac or Windows build, also extract the corresponding artifact
from the **same workflow run** into `.obj/native`. Use `--reference`
to identify the original Linux files. Choose the host that produced the
native files.

```sh
python3 scripts/check-host-replay.py .obj/native \
  --host darwin-arm64 --revision "$REVISION" \
  --reference .obj/reference/host-repro --package .obj/package --require-audit
```

Use `darwin-x86_64` or `windows-x86_64` for the other two hosts.
The check requires all three languages. It reads the saved results, rebuilds every
comparison and compares each imported file to the original Linux bytes.
It checks that shared compiler tools have the same recorded hash across
languages on this host. The native executables are absent from these
archives, so their hashes cannot be recomputed offline.

Both the live comparison and the offline checker decode each entry in
`filesystem.json`. Every path must occur once in the virtual filesystem
and once in the manifest. The byte count and SHA-256 must match the
decoded file. Only archives may differ from their native inputs, and
the packaged member headers must already be canonical. The CI reference
check also matches every original digest against the Linux staging list,
including headers and descriptors outside the 18 runtime records.

These consistency checks assume a trusted reference. Check each ZIP
against the digest for its artifact in GitHub Actions before extraction.
The package lacks the original archive metadata, so an offline check
cannot reconstruct the raw archive from its normalized copy.

Pass `--rerun` with a trusted package to execute the images again in Node.
The checker rebuilds the image list from the local directories. It ignores
the absolute paths from the CI runner. The `rerun` count in the output
describes this invocation and is zero when the flag is absent.

After rerunning every image, the native CI job saves `audit.json`. The
checker compares this receipt with the host, revision, package manifest
digest and the expected comparison, execution and rerun counts. It checks
three summary digests on Linux and six on each consumer. An intact
receipt exposes changes to metadata such as the Pascal compiler hash.
Keep the receipt unchanged and redirect local output elsewhere.
`--require-audit` applies to the host selected with `--host`. The checker
also verifies the Linux receipt in `--reference` whenever it is present,
including all 156 Linux executions even for Windows. New CI jobs require
that receipt. Offline replay still accepts older Linux references that
lack it. For older three-language archives missing the selected host's
receipt, omit `--require-audit`. C-only archives remain unsupported.

## Completed native receipt set on 13 December 2026

The [four-native-host audit](audit/2026-12-13/hp7-four-consumers.json) completes
[run 49016397946](https://github.com/CrispStrobe/ack/actions/runs/49016397946)
at checkout `01ed30f4094149763d67726f5ef0616d33aac0c6`. The Apple Silicon
retry passed, and its original artifact was downloaded with the same Linux
reference. Both ZIP digests, the packaged runner ZIP and its manifest verify.

Fresh `--require-audit --rerun` checks reconstructed 612 Linux comparisons
and 468 Apple Silicon comparisons, then executed their 156 and 114 images.
Both output receipts match the original CI receipts byte for byte. Together
with the previously verified Intel Mac and Windows consumers, this completes
1,698 comparisons and 441 image executions across the four native hosts.
Windows covers EM44; Linux and both Macs include CP/M. The audit identifies
which consumers were replayed on each date and retains the original package
and checker identities. It reruns saved output images in Node; it does not
rebuild the native compilers or qualify later compiler revisions.

## Local replay on 12 December 2026

The [stage hashes and exact results](audit/2026-12-12/host-repro.json)
come from Linux x86-64, Node 24.24.0, Chromium 158.0.8127.0, Firefox
153.0 and WebKit 26.5. Each browser build used a fresh context. Keeping
all repetitions in a single page caused a Firefox process failure late
in a preliminary run. The complete isolated run passed all 162 byte
comparisons and 40 executions. The controls also detected drift at the
first changed stage. A separate attempt to combine different source trees
was rejected before compilation.

The [Linux SDK](https://github.com/CrispStrobe/ack/actions/runs/48934108009)
and [Wasm package](https://github.com/CrispStrobe/ack/actions/runs/48934131455)
used different commit IDs with identical Git tree `a11d4daf`. The linked
hashes match the [original sample](../HISTORY.md#linux-and-wasm-sample-for-hp-7).
The independently built EM44 `libc.a` archives in those packages differ
in 13 generated ctype records, tracked in [#296](https://github.com/CrispStrobe/ack/pull/296).
The saved run uses the package's exact library on all five hosts. It
predates the new compiler fixes and does not qualify the current PR tree.

## Failure controls on the combined SDK

A Linux summary with a stale `passed` flag and no cells once qualified
as a reference. The controls now reject ten changes to the summary or
retained files. They include a changed object on one host and identical
changes to every copy of that object. Separate checks cover a different
staging inventory, a rejected EM image between two good images, failure
at each EM44 stop, and a warning with unchanged generated bytes.

With compiler tree `adf182c4755c753aae52821767939194006aeda6` from
[#300](https://github.com/CrispStrobe/ack/pull/300), the five-host
replay passed 162 comparisons and 40 executions. A Linux recheck of the
saved reference passed 72 comparisons and 20 executions. Deliberately
omitting a requested browser executable marked eight builds untested
and preserved all 24 executions on Linux, Node and the remaining browser.
These are local checks of the comparison tools on the earlier compiler
tree. Windows and macOS require separate native results.

## Three-language replay on 12 December 2026

The [local results](audit/2026-12-12/host-languages.json) record all 180
stage hashes and the expected output bytes and exit codes. The
[Linux SDK](https://github.com/CrispStrobe/ack/actions/runs/48951641996)
at `330b45c7` and the [Wasm build](https://github.com/CrispStrobe/ack/actions/runs/48951670990)
at `00039683` have identical source tree
`0571155976e1f9a029408143e9f6648caca1a07e`. Both artifact ZIP digests and
the SDK's tarball and manifest checksums were verified. This compiler
tree predates #296. The independently built EM44 `libc.a` still differs
after archive metadata normalization. All compiler comparisons use the
same packaged library.

| Compiler hosts | Levels | Comparisons | Executions |
| --- | --- | ---: | ---: |
| Linux, Node and three browsers | 0–1 | 486 / 486 | 120 / 120 |
| Linux native EGO | 2–4 | 126 / 126 | 36 / 36 |
| Linux and Node replay with the saved Linux images | 0–1 | 216 / 216 | 60 / 60 |
| Native EGO replay with the saved Linux images | 2–4 | 252 / 252 | 54 / 54 |

The first pass ran both builds on Linux x86-64 and, for levels 0 and 1,
Node 24.24.0, Chromium 156.0.8078.129, Firefox 153.0 and WebKit 26.5.
Early Firefox process failures left some CP/M or EM44 builds untested.
The report retains two examples separately. For the complete run the
host kept only the active browser unpacked in memory-backed storage and
used three CPU cores. Each browser build started in a new process with
a separate worker for each intermediate. No missing results were filled
in from earlier attempts.

The second pass used each saved Linux reference, repeated the native
and supported Node builds and executed the saved Linux images as well.
All eleven original negative reference checks passed for each language,
along with three EGO coverage controls and two intermediate truncations.
The separate inventory unit test used the staged SDK to exercise eight
stricter CI controls, including a changed EGO strength-reduction helper.
The release-style SDK lacks the original packager staging list, so the
regular replay uses equivalent-tree mode.

### Hosted comparisons on the three-language branch

Both the [PR workflow](https://github.com/CrispStrobe/ack/actions/runs/48962263987)
and the [branch workflow](https://github.com/CrispStrobe/ack/actions/runs/48962260095)
built tree `f11891ae`. Each workflow passed all four jobs. Both macOS
architectures matched the shared Linux files on EM44 and CP/M. Windows
x64 matched on EM44. The [per-job counts](../HISTORY.md#2026-12-12--native-compiler-comparisons)
include each repeated build and each imported reference. The [audit
record](audit/2026-12-12/host-native.json) distinguishes the Git revisions
and the archive digests. The [main workflow](https://github.com/CrispStrobe/ack/actions/runs/48976994665)
uses the integrated sources at `3aeff763`.

### Merged Linux compiler

A separate Linux x86-64 build at [`31994b83`](https://github.com/CrispStrobe/ack/commit/31994b83c9912b7b5abffadd313282fe65b9ecdf)
used its own headers and libraries. The scoped build selected CP/M,
EM22, EM44 and EMVM. The EM24 bootstrap and Modula-2 library were
added for the width and library tests.

For each fixture and level 0 through 4, two fresh directories received
the same relative source file. The driver ran
`ack -mTARGET -OLEVEL -t SOURCE -o IMAGE`. Native `em_int` ran EM44
load files and the CP/M emulator ran the COM images. Both runs matched
all 180 stage hashes in the report, including the 126 native-only
comparisons at levels 2–4. All 60 executions produced the expected
output and exit status. This comparison spans two revisions and cannot
qualify a new Wasm distribution.

The same merged build passed 12 EM I/O, 24 Pascal pointer and 46
Modula-2 I/O cases, plus six repeat-build library checks. All 13 ctype
members per model matched in EM22, EM24, EM44 and EMVM. This particular
ctype test only links the EMVM image. The compact multiplication sweep
ran 840 executions and reproduced the earlier benchmark digest.
