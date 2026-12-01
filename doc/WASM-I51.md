# 8051/Z80 compatibility API on the shared Wasm compiler

The `ack-i51.mjs` interface introduced by [PR #81](https://github.com/CrispStrobe/ack/pull/81)
is retained as an adapter to the canonical compiler in [WASM.md](WASM.md).
Its original six destinations are `stc12`, `stc15`, `stc15w`, `stc89`, `mcs51`
and `z80bench`; its source/result shape remains convenient for existing
stc-compiler consumers. The adapter also exposes Fortran and Occam on those
destinations. The canonical API covers all 148 advertised pairs across 23
maintained targets.

The adapter, legacy build command and browser demo share the canonical driver,
stage loader, manifest, resource limits, cancellation and offline inventory.
There is no second compiler implementation or independently maintained stage
list. The [completion report](WASM-COMPLETION-2026-12-01.md) records the exact
combined qualification boundary; the original PR's measurements do not qualify
later source changes or arbitrary input programs.

## Use the compatibility interface

```js
import { createCompiler } from './ack-i51.mjs';

const compiler = await createCompiler();
try {
  const result = await compiler.compile({
    language: 'c',
    platform: 'stc12',
    source: 'int main(void) { return DELAY == 100 ? 0 : 1; }\n',
    defines: { DELAY: '100' },
    filename: 'main.c',
    optimize: true,
  });
  console.log(result.success, result.filename, result.hex, result.errors);
} finally {
  compiler.dispose();
}
```

The legacy request accepts one `source` string or byte array, `language`
(`c`, `pascal`, `modula2`, `basic`, `fortran` or `occam`), `platform`, optional
plain source `filename`, `defines` and boolean or numeric `optimize`. `true`
or `1` selects O1; `false` or `0` selects O0. The canonical
[multi-file API](WASM.md#language-selection) remains
available alongside it as `ack.mjs`.

Successful responses preserve these fields:

| Field | Meaning |
| --- | --- |
| `success` | Whether the complete driver invocation produced an artifact |
| `hex` | Intel HEX text for i51; empty for the raw z80bench image |
| `base64` | Complete artifact bytes encoded as base64 |
| `filename`, `bytes` | Returned artifact name and exact byte count |
| `errors` | Located diagnostics as `{line, message, file}` entries |
| `log` | Complete captured diagnostics within the canonical output limit |
| `toolchain`, `platform`, `language` | ACK and the requested route |
| `exitCode`, `stages`, `elapsedMs` | Compiler status, executed stages and duration |

Source and request errors produce `success: false`, an empty artifact, and a
structured error code/name. Diagnostics without a recognized source location
use line zero. Lifecycle failures (`ABORTED`, `TIMEOUT`, `BUSY`, `DISPOSED`) and
exceptions thrown by an `onProgress` callback reject the promise. This preserves
cancellation and caller error handling through the canonical facade. Pass its
usual `{signal, timeoutMs, onProgress}` controls as the second compile argument.

`preload(platform)` uses the canonical resource loader. It does not create an
alternative compiler state or stage dispatcher. Public manifest reads return
independent copies; changing a returned object cannot alter validation or the
compiler's internal metadata. The manifest describes the canonical package,
including its source, file hashes and capability catalog.

The exported `compile(request, {baseURL, signal, timeoutMs, onProgress})`
helper performs one compilation and disposes its client. It snapshots source
bytes, request fields and defines before initialization yields. Its abort
signal covers the initial manifest download, and its timeout covers the whole
operation. Invalid define objects and accessors retain their structured failure
semantics even if the caller changes the original object during initialization.
`createCompiler({signal})` also accepts an initialization signal; later compile
calls use their own signals as described above.

## Bounded preprocessor defines

Both APIs accept a `defines` record. Each entry becomes one real `-D` driver
argument; the implementation never inserts lines into the user's source.
Native diagnostic line numbers and filenames therefore remain meaningful.

| Constraint | Limit / behavior |
| --- | --- |
| Container | Plain object or null-prototype record; accessors are rejected |
| Entries | At most 64 own keys |
| Names | ASCII C identifiers, at most 64 characters |
| Values | Printable ASCII strings up to 256 bytes, finite numbers, booleans, null or undefined |
| Bare definition | `true`, null and undefined produce `-DNAME` |
| Other values | Produce `-DNAME=VALUE` using the scalar's string representation; false becomes `false` |
| Combined arguments | At most 16 KiB |

Invalid shape, keys, types, accessors or control characters report
`INVALID_REQUEST`; bounds report `INPUT_LIMIT`. The canonical API rejects
these requests. The compatibility adapter returns its structured failure form.
Defines are preprocessor input, with the selected frontend's native semantics;
they are not a general driver-option or shell-command interface.

## Build and serve

```sh
source <emsdk>/emsdk_env.sh
python3 scripts/build-wasm.py
# Or retain the old command and its output-directory default:
python3 scripts/build-wasm-i51.py
```

The old command delegates to the canonical builder. Its default output is
`.obj/wasm-i51/package`; the native reference and object cache are shared at
`.obj/wasm/native`. It accepts canonical target selection and build options.
`--skip-native` is rejected before outputs are changed: a reused installation
must not bypass the canonical source and installed-input checks. Incremental
native object caching remains available.

The package contains the ordinary `index.html` editor, `ack.mjs`, canonical
`worker.mjs`, `ack-i51.mjs`, `i51-worker.mjs`, the compatibility demo `i51.html`
and `i51-blink.c`. Serve that directory over HTTP. The demo calls the adapter
directly and exposes `window.ackCompile(request, options)`. The separately
packaged `i51-worker.mjs` retains the earlier `{id, request}` / `{id, result}`
message exchange. The canonical compiler always runs in a dedicated worker,
including when an application calls the adapter directly from a page.

One canonical manifest inventories and hashes these assets. They participate
in the existing verified offline installation and update lifecycle; a separate
legacy filesystem-bundle format is no longer generated. The wrapper recognizes
a completed older package during safe cleanup; an unidentified partial output
directory is refused instead of deleting unrelated files.

## Qualification

The strict compatibility gate uses the same canonical package and native
installation as the full target matrix:

```sh
python3 scripts/test-wasm-i51.py \
  --package .obj/wasm/extracted --staging .obj/wasm/native/staging \
  --browser chromium --output .obj/wasm/i51-compat/chromium
```

Firefox and WebKit use `--browser firefox` / `--browser webkit` and
`--skip-node` after the Node gate has run. The old JavaScript test entrypoints
are thin entries to the shared contract and browser harness.

Six targets, four languages, two profile-correct fixtures and O0/O1 require
96 positive native/hosted byte comparisons per host. Ten header/blink and eight
real-define cases bring the required positive total to 114. Every selected
positive must compile; two unexpected failures never count as equality.
The 46 API controls cover malformed/oversized requests, structured source
errors, cancellation, disposal, recovery, snapshots and an intentionally
incorrect native expectation. Held HTTP responses verify that cancellation
and deadlines close the initial manifest request before release. Source,
package, native staging and retained artifacts are checked before and after
the gate.

The broader matrix still requires 592 comparisons per host for all advertised
pairs, and executes every advertised i51 fixture in its CPU model. Memory
profiles matter: STC12 M2/BASIC and STC15 BASIC use checked integer examples;
small STC89/STC15W parts use integer examples in all six languages. The
[capacity report](I51-MATRIX-CAPACITY-2026-12-01.md) preserves the actual
startup failures and independently passing replacement profiles.

The original PR #81 reported 43 matching images and 11 shared rejections in
its 54-cell survey, plus a six-cell browser check. Those figures remain tied to
its original source and packages. [Independent review](PR81-PR83-REVIEW-2026-12-01.md)
demonstrated that its gate could succeed with one identical image and 53
unexpected shared failures. The canonical compatibility gate therefore uses
required positive cells and separately named negative controls.

## Boundaries

The adapter compiles native target artifacts. The editor's separate application
worker runs CP/M programs; i51 and Z80 execution requires their own machine
model or hardware. CPU-model results do not qualify physical boards. The
adapter intentionally keeps its original single-source shape; multi-file
programs and the wider language/target surface use the canonical API. Integer
profiles and the documented binary32/optional native floating-I/O restrictions
remain target-specific, as described in the capability catalog and completion
report.
