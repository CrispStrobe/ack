# Cross-host C compilation on EM44 and CP/M

The [comparison](../scripts/test-host-repro.py) builds [mul.c](../tests/ego/mul.c)
twice per host, target and optimization level in separate directories. It
uses the same logical source path, headers, descriptors, startup objects
and archives. Native ACK uses its own host programs in a temporary SDK
with the target files from the Wasm package. The original SDK is untouched.

| Target | Level | Compared files in driver order |
| --- | --- | --- |
| EM44 | 0 | Compact EM `.k`, load file `.out` |
| EM44 | 1 | `.k`, optimized EM `.m`, load file `.out` |
| CP/M | 0 | `.k`, `.m`, assembly `.s`, object `.o`, linked `.out`, image `.com` |
| CP/M | 1 | `.k`, `.m`, `.s`, optimized assembly `.so`, `.o`, `.out`, `.com` |

EM44 links EM directly. CP/M needs the compact optimizer even at level
zero. Native ACK uses `-t` to retain the original files. In Node and
browsers the public compiler worker produces the final image. The
[test helper](../scripts/host-repro-stages.mjs) replays each intermediate
with the packaged internal driver's fixed `-c.suffix` stop option. It checks
that the stages match the corresponding prefix of the worker's actual
trace. There is no new public compiler option. The comparison starts at
EM and leaves out preprocessor listings with host-specific include paths.

## Reproduce

Use a clean checkout, ACK's [Wasm build dependencies](WASM.md), Node
and Python. Browser runs also need Playwright with the requested engines.
The following uses the native compiler built by the packager.

```sh
python3 scripts/build-wasm.py --targets em44 cpm
python3 scripts/test-host-repro.py --staging .obj/wasm/native/staging \
  --package .obj/wasm/package --output .obj/host-repro \
  --browser chromium --browser firefox --browser webkit
python3 tests/host/repro.py .obj/host-repro --package .obj/wasm/package
```

For Node alone, omit the browser arguments. To select a local binary,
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
check sorts file paths case-sensitively even on Windows.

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
  evidence for a repeat, that repeat appears under `untested`. The other
  hosts still run and the overall qualification fails. An invalid image
  produces a `runnerError` for that image. The runner keeps results on
  either side of the failure and the Python check rejects the run.
- No generated output bytes are normalized. For the separate comparison
  of existing native archives with packaged inputs, the [archive
  helper](../scripts/build-wasm.py) normalizes only timestamp, UID, GID
  and mode. A reported difference in an original SDK remains visible
  even when the common-input compiler test passes. This test isolates
  compiler behavior from independently rebuilt libraries.
- The [same packaged runners](../scripts/host-repro-run.mjs) execute all
  images in Node. EM44 must emit `126\n` and exit 126. CP/M must emit
  `126\r\n` and return normally to the command processor. Its emulator
  reports 0, which does not expose the C return value. Stderr must be empty.
- On macOS and Windows the job also supplies `--reference` with the
  complete original Linux directory. Before importing any images the check
  requires all four cells, both repeats of each host, matching guest
  results, and an unbroken set of stage comparisons. It reconstructs
  each comparison from the saved files and checks both original hashes
  and sizes. It then executes the Linux image alongside the local builds.
  Windows uses its own compiler programs and assembler with the shared
  EM44 data. [Stock Windows](../build.py) omits EM44 target libraries and
  the CP/M backend. The Windows EM44 job is a shared-data experiment.
  Windows CP/M is explicitly excluded and never counted as passing.

The four cells cover the public Wasm optimization levels for one C
fixture. They do not cover global optimization at levels 3 and 4,
other languages, all linked library members or mobile browsers.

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
