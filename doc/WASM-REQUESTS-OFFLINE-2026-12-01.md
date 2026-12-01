# WASM input validation and offline completeness — 1 December 2026

## Starting state and scope

The continuation starts from PR #93 at
`35bbd33c26fc5123370a0db77d47266d4d37d9b1` and preserves current main
`919090f403c49f2df89ef40c3eafe16fbccf7ced` through a merge. The initial branch
audit covered all 112 remote branches and all four open PRs. PR #68 and the
PDP-11 V7 signal repair in PR #97 were already merged. PR #93 owns the MIPS
assembler reproducibility and selected-target build repairs. PRs #95 and #99
remain with the separate 8051 session.

PR #98's IEEE initializer loader change overlaps the canonical implementation
already on main. Its original compiled-byte fixture is preserved and added to
the established full EM interpreter gate in that PR. This continuation does
not replace the current loader with its older parser.

The changes here affect the common JavaScript compiler facade and optional
offline installer. Compiler backends, target runtimes and language profiles
are unchanged. Source paths and input limits apply to every advertised
language/target pair. The offline checks apply when a package declares or
advertises the CP/M execution worker; compiler-only packages remain valid.

## Observed failures and changes

### Entrypoint names interpreted as options

The facade accepted `-main.c`, `-O1.c`, `-sources/main.c` and `src/-main.c`.
The first three reach the native driver as options. The nested form compiles
to `-main.o` in the working directory, which the linker also treats as options.
The same trivial program compiles successfully as `main.c`, while the original
requests produced `COMPILE_FAILED` or `MISSING_ARTIFACT`. Prefixing only the
source path would leave the generated-object defect intact.

The facade now rejects an entrypoint whose full path or basename begins with
`-`, reporting `INVALID_REQUEST` before creating a worker. Automatic source
selection and explicit entrypoints use the same check. Ordinary internal
hyphens, safe nested paths, and hyphen-leading include filenames retain their
behavior. Real compiler controls check that those accepted paths produce the
same output bytes as the independent ordinary-path example.

### Input copies before enforcing the advertised limit

The original facade encoded or copied a complete source value, then checked
the cumulative 1 MiB limit. Oversized caller data therefore caused a full
allocation on the caller's thread before rejection. `Uint8Array.from()` also
invoked subclass iterators during that copy.

Normalization now checks the remaining budget first, using UTF-16 length as a
lower bound for UTF-8 text and the intrinsic byte length for byte arrays. It
then checks the encoded byte count for multibyte text. Direct typed-array
copying avoids subclass iterators and snapshots mutable caller storage before
worker startup yields. Controls cover individual and cumulative overflow,
exact-limit text and byte arrays, multibyte boundaries, and subclasses.

### Offline readiness without execution dependencies

The installer required compiler assets but did not check the declared runner's
dependencies. A manifest could omit `cpmemu.wasm`, list and hash every remaining
asset correctly, and still report `ready`; a later offline request for the
missing runner returned 503.

Before opening or writing a cache, the worker now requires the supported runner
declaration and all five dependencies: `cpm.mjs`, `cpm-worker.mjs`,
`cpm-runtime.mjs`, the declared JavaScript module and the declared Wasm binary.
An advertised runner also requires its declaration. Selected-target packages
may retain the separate CP/M runner, and legacy compiler-only packages remain
supported.

The regression executes the actual service worker's install, status and fetch
handlers under Node with native Fetch/Response/WebCrypto and an isolated
in-memory Cache API double. It checks rejection before cache writes, positive
offline reads, absence of network requests during status/fetch, and cleanup
when a listed asset cannot be fetched. This is a deterministic contract test;
real browser persistence and lifecycle remain covered by the existing
three-engine offline gate.

## Reproduction

```sh
node tests/wasm/requests.mjs
node tests/wasm/offline-contract.mjs
node tests/wasm/targets.mjs
python3 tests/wasm/build.py
```

`tests/wasm/contract.mjs` also contains real compiler controls, consumed by the
existing native/Node/browser qualification script. The workflow runs the new
standalone controls before installing native compiler dependencies.

## Qualification and delivery

Implementation `af00ac45cd653932cf0fa9540dc46fd8f88636b1`, tree
`2239f0087a21972c1161108bd207caeed98cb4b9`, contains the two repairs and their
required CI controls. Its input facade was first saved at `82807f76` and remains
byte-identical in the combined implementation. The
[summary](audit/2026-12-01/wasm-requests-offline/summary.json),
[member index](audit/2026-12-01/wasm-requests-offline/evidence-index.json) and
[raw archive](audit/2026-12-01/wasm-requests-offline/qualification-evidence.tar.xz)
retain failing controls, tested source bytes, exact compiler identities,
commands, generated artifacts and independent execution results.

| Gate | Result |
| --- | --- |
| New request controls against original facade | 9 pass, 13 fail |
| New request controls against repaired facade | 22/22 pass |
| New offline controls against original worker | 7 pass, 13 fail |
| New offline controls against repaired worker | 20/20 pass |
| Existing target API controls | 48/48 pass |
| Builder controls | 31/31 pass |
| Six-language Node public compiler contract | 37 compilation cells and 82 controls pass |
| Node outputs against fresh native fixture compilations | 37/37 byte-identical |
| Expected-output execution of native and Node artifacts | 37 native + 37 Node pass |
| Safe hyphen paths and includes | Reference-identical artifact; exact CP/M output and zero exit |
| Typed-array iterator and immediate caller mutation | Reference-identical artifact; caller hooks not invoked |

The 74 retained artifacts were checked again for existence, size and hashes.
Their inventory SHA-256 is
`93ac436b9de50736e43dc0a252f700c1d6cb3f32561394bd7c496e7b9563115b`.
The native compiler, emulator, all 638 native staging files, package, facade,
fixtures and Node receipt remained unchanged through qualification. Node was
v24.22.3 on Linux x64; CI retains its own pinned Node version.

The retained development package is from clean source `35bbd33c`, with
source-inventory SHA-256
`d70b481da37ce81291d1a7a0811e146bcb994e02d43f8cb6818fe24014d3cfce`.
Development overlays preserve that compiler identity; they are not described
as a fresh compiler build. Local Chromium startup was blocked when the process
attempted a socket operation, so no local browser lifecycle result is claimed.
The shared public compiler contract runs in Node and Chromium in CI; Firefox
and WebKit retain their separate target, editor, CP/M and offline gates.
Required remote CI and final integration remain pending. Main's earlier WASM
run `46668266477` failed during Ubuntu package
downloads before compilation and has been retried; its original failure is
retained independently of these repairs.
