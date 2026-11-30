# Offline compiler continuation — 2026-11-30

This continuation follows Lane E of `PLAN.md`. It adds an explicit offline
installation and a packaged editor to the four-language CP/M compiler. The
compiler still emits CP/M `.COM` files; it does not execute the produced program
in the browser or generate WebAssembly application output.

Delivery and current required CI are tracked in
[PR #55](https://github.com/CrispStrobe/ack/pull/55). The first implementation
checkpoint is `29e861f874c2f5764bea75b07588c0c6d31c784d`. Qualification is in
progress; individual earlier passes must not be relabeled as final integration
evidence. The previous [four-language report](WASM-LANGUAGES-2026-11-30.md)
retains its own source and package boundaries.

## Reconciliation before implementation

The starting remote main advanced to `ea10c34e55f9c5b0189d8f1f06eec7edbd51ec47`,
including Pascal PR #50. The continuation preserves the original commit
ancestry of:

- Documentation/evidence PR #52 at `c9c3d037bb4dbd1c08c65407db5ebf569853eed7`.
- 8051 parity and runtime PRs #49/#51 through
  `e620a28f3ea0bf5dcb7b7e3564eb4dd3d6fdd5cd`.
- The reviewed backend changes in PR #53, including the aggregate-layout
  repair at `4dea15cc5c485a2ab88d7023aaceea513eb954d3`.
- The subsequently opened Pascal resource-bound PR #54, including the
  defined-arithmetic repair at `6affa794180fee5fb828b7b396a38516773bea4b`.

The repository has `main` and the compatibility branch `default`; no `master`
branch was present. Historical upstream branches are retained history. The
previous #52 merge watcher is paused while this combined continuation is
active, to avoid competing edits. GitHub's repository-native auto-merge setting
is disabled. Integration remains conditional on successful applicable checks,
followed by a non-forced fast-forward of `default` where ancestry permits.

## Offline package and API

The flat distribution adds `index.html`, `editor.mjs`, `offline.mjs`, and
`offline-worker.js`. Serve the extracted package under HTTPS or localhost,
preserving its filenames. Open `index.html`, choose **Save compiler offline**,
wait for readiness, and reopen the same page. The editor and compiler stages
then load from the verified service-worker cache.

`installOfflineCompiler({baseURL, onProgress, timeoutMs})` downloads the
package manifest, identifies it by SHA-256, and registers a worker scoped to
that package directory. The worker verifies every asset's length and SHA-256.
It writes the manifest completion record after every asset has been saved.
Incomplete or corrupt installations report failure and can be retried.

`getOfflineCompilerStatus({baseURL})` checks the retained manifest and all
cached assets without requesting the network. Browser storage may be evicted;
the returned status reflects the bytes currently available. Neither source
text nor produced application files is stored in this cache.

The implementation uses neither `skipWaiting()` nor `clients.claim()`.
An existing page keeps its current compiler version. A fully downloaded update
reports `update-ready` until old pages and workers close; natural activation
then removes only obsolete caches belonging to this exact package scope.
Initial installation also requires reopening/reloading before the current page
uses the service worker. No automatic reload discards an edited source.

Missing or corrupt cached compiler assets return an error rather than mixing
the old package with a newer server deployment. A same-version repair verifies
replacement bytes against the installed manifest. Failed installation cleanup
must preserve a valid pre-existing cache for that same version; a minimized
failed-update control covers this distinction.

Use a distinct, stable package URL for a deployed compiler version where
practical. These checks establish internal package consistency, not a signature
or independent trust in the hosting origin.

## Qualification gates

The native/Node/Chromium API gate remains the source of output-checked native
artifacts. It covers the existing 29 compilation cells per host and compares
each hosted `.COM` with the native bytes. The editor and offline gates consume
the same exact package and immutable reference artifacts.

`scripts/test-wasm-offline.py` tests the actual packaged editor at a nested URL.
Its principal gate is a browser-process restart with an unavailable HTTP
origin:

1. In a new browser profile, inject an interrupted asset response and an
   equal-length corrupt asset. Verify rejection, absence of a completed
   package cache, and preservation of an unrelated cache.
2. Restore the server, install the complete package, and verify its exact
   cache inventory. No compiler worker runs before the cold-start phase.
3. Close the browser process and the HTTP listener. Verify that a TCP
   connection is refused. Restart the retained browser profile and open a
   fresh page; an uncached control URL must fail.
4. Compile and download one native-qualified fixture for each of C, Pascal,
   Modula-2 and BASIC at `-O0`. Compare every downloaded byte with the
   independently output-checked native reference.
5. Exercise frontend cancellation, recovery, literal diagnostics, another
   recovery, and a disconnected reload. Verify that cached files remain exactly
   the compiler package and that no source or result was added to the cache.

The origin's physical shutdown is the offline oracle. Playwright's separate
network-emulation switch is not required: a local WebKit probe rejected a cold
navigation with that switch even though the same persisted service-worker cache
loaded correctly when the actual listener was unavailable. The harness records
the engine/framework versions and enforcement method, and rejects outside
requests and unsupported query strings.

The separate lifecycle gate covers damaged active-cache detection/repair,
failure of a changed worker under an unchanged manifest, waiting updates,
natural activation, and preservation of unrelated application caches. Its
server synthesizes test variants without modifying the source-qualified
package on disk.

Receipts distinguish a pass, a failure, a missing prerequisite, and an untested
host. Desktop Playwright WebKit is not Safari, iOS, or an embedded webview.
Mobile devices, arbitrary browser/OS storage eviction, first-ever startup
without a prior installation, and `file:` URLs remain outside this scope.

## Review repairs required for integration

### Pascal bounds on the WebAssembly host

PR #54 limits the variant-tag allocation and replaces crashes on non-ASCII
source with diagnostics. Review found that its proposed range predicate still
subtracted signed `long` bounds before testing their span. On the 32-bit
WebAssembly/Windows ABI, the mathematical span of a 32-bit Pascal integer
does not fit in signed `long`. An actual Wasm probe of that expression accepts
two huge ranges that it must reject; a UBSan control also detects the overflow.

The bound now checks ordering before computing the span with unsigned
subtraction. Accepted differences are at most 65,535, so the subsequent signed
entry-count calculation is bounded. The actual packaged Pascal frontend has
a separate Wasm-host regression with a 32-bit target layout and expected
diagnostics. This frontend-only check does not advertise another complete
Wasm compiler target; the public compiler API still emits CP/M programs.

### MIPS aggregate initializer offsets

The original PR #53 backend aligned every binary64 initializer to an absolute
eight-byte boundary. For a structure beginning four bytes into that boundary,
this inserted extra padding inside an already laid out object. A mixed
integer/double structure array compiled successfully but read incorrect fields
under QEMU MIPS.

The repair preserves the frontend's offsets within an existing object while
retaining the alignment of a new standalone floating symbol. A controlled
comparison exchanging only MCG produces two runtime failures before the repair
and two exact-output passes after it, at `-O0` and `-O1`. Existing large-frame
and floating-conversion probes also pass at both settings. The permanent
`tests/mips/data-layout.c` fixture and `check-data-layout.py` runner record
tool identities, remove stale binaries, bound invocations, and retain failure
and timeout output. Linux CI runs both cases.

### Linux package source contamination

The earlier #52 Linux job `141984726694` passed its compiler/runtime checks but
failed packaging because the 8051 circuit compile left `blink.o` in the source
root. ACK writes intermediate objects in the working directory even when the
final output has a path. The continuation runs that compile inside
`.obj/i51-circuit` with explicit source/output paths. The package gate continues
to require clean source; no source-status exclusion or weakened check is added.

## Reproduction

Build and extract the distribution using the pinned SDK as described in
[the API/build guide](WASM.md). Then run:

```sh
python3 scripts/test-wasm.py --package .obj/wasm/extracted --browser
for browser in chromium firefox webkit; do
  python3 scripts/test-wasm-offline.py \
    --package .obj/wasm/extracted --browser "$browser" \
    --cases .obj/wasm/check/cases.json \
    --oracle-report .obj/wasm/check/qualification.json \
    --output ".obj/wasm/offline/$browser"
done
```

Each offline receipt includes the package/source identities, native oracle and
harness hashes, engine/framework versions, network observations, cache contents,
controls, and retained download hashes. A failed invocation writes its failure
receipt before exiting. See PR #55 for the live source-bound qualification and
merge status until the closing record is committed.
