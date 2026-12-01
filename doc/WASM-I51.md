# i51 and z80bench in the browser (I51-PLAN M5.4)

A WebAssembly build of the ACK driver chain for `stc12`, `stc15`, `stc15w`,
`stc89`, `mcs51` and `z80bench`, compiling C, Pascal, Modula-2 and BASIC in
Node or a browser with an in-memory filesystem. Every image it produces is
byte-identical to the native ACK build it was made from.

## Architecture

The design is the one the CP/M package already uses ([WASM.md](WASM.md));
`scripts/build-wasm-i51.py` imports `scripts/build-wasm.py` and reuses its
recipe reader, compiler and archive normalisation.

- **One Emscripten module per host program**, rebuilt from the native
  build's own ninja recipes (no hand-written source lists), plus the driver.
- **The real driver runs.** `ack` is itself a module. Under Emscripten its
  `sys_system()` (`modules/src/system/syssystem.c`) hands the program path
  and argv to the JavaScript host, which starts a fresh instance of the
  matching stage module with `/ack`, `/work` and `/tmp` proxied (PROXYFS)
  onto the driver's MEMFS. Stage selection, flags, temporary files and
  library order therefore come from the platform `descr` files exactly as
  natively; the host contains no copy of the pipeline.
- The stages the i51 route runs (from `ack -v`): `cpp.ansi`,
  `em_cemcom.ansi` / `em_pc` / `em_m2` / `em_bem`, `em_opt`, the i51 `be`,
  the platform `as`, `em_led`, `aslod -x`. z80bench runs the i80 `ncg` and
  `top` instead of `be` and gets a raw `.bin` from `aslod`.
- One `be` module serves all five i51 platforms (the native build installs
  one binary under each `lib/ack/<plat>/be`); each platform has its own `as`.
- Runtime files (`descr`, `boot.o`, `lib*.a`, headers) come from the native
  staging tree as JSON bundles fetched per platform: `fs-common.json` and
  `fs-<plat>.json`. Archives get zeroed dates/uids (contents and member
  offsets unchanged) so the package is reproducible.

The alternative, linking all tools into one module with a dispatching
`main`, was not taken: the tools share global symbol names, the per-stage
instance gives each process the fresh static state it expects, and the
driver path is already qualified for CP/M.

### Port notes

- `mach/i51/be/ra.h` diverts output by assigning to `stdout`, which musl
  declares `FILE *const`. The code generator is left unchanged; the build
  force-includes a shim into `be.c` only (see `BE_STDOUT_SHIM` in the build
  script) that makes `stdout` an assignable `FILE*` and routes `printf`
  through it.
- Modules are linked `-sENVIRONMENT=web,worker` like the CP/M package: the
  `node` variant awaits an import during start-up, which would make
  instantiation asynchronous, and the driver calls stages synchronously.
  The web glue runs in Node too because the host supplies the Wasm bytes
  and all I/O callbacks.
- **z80bench Pascal was host-dependent.** Without `-B`, `em_pc` sizes a
  Pascal `file` as the *host's* `sizeof(struct file)`: 1064 bytes from an
  LP64 compiler, 1052 from the 32-bit Wasm one, while the z80bench runtime
  uses 2-byte ints and pointers. `plat/z80bench/descr` now passes
  `PC_PLAT_F=-B1024` (the runtime's default `PC_BUFLEN`), as the i51
  platforms (`-B64`) and CP/M (`-B1024`) already did. This changes native
  z80bench Pascal images (smaller `output` record); `scripts/z80bench-parity.py`
  still passes.

## API

```js
import { createCompiler } from './ack-i51.mjs';
const ack = await createCompiler();          // package next to the module
const r = await ack.compile({
  language: 'c',                             // c | pascal | modula2 | basic
  source,                                    // text
  platform: 'stc12',                         // stc12 stc15 stc15w stc89 mcs51 z80bench
  defines: { DELAY: '100' },                 // -DNAME=VALUE
  // optional: filename ('main.c'), optimize (true -> -O)
});
// { success, hex, base64, filename, bytes, errors: [{line, message, file}],
//   log, toolchain: 'ack', platform, language, exitCode, stages, elapsedMs }
```

The fields follow the stc-compiler ACK route (`success`, `base64`,
`filename`, `bytes`, `errors[{line, message}]`, `log`), plus `hex` (the Intel
HEX text; empty for z80bench, whose image is a raw binary in `base64`).
Diagnostics of the form `"file", line N: message` become `errors`; anything
else that fails lands as a single `line: 0` entry, and the full text is in
`log`. `preload(platform)` fetches one platform's modules and runtime
bundle ahead of time.

Compilation is synchronous Wasm work; in a page run it in a Worker
(`worker.mjs`, used by the demo `index.html`). Serve the package directory
over HTTP and open `index.html`: it loads `blink.c`, compiles it in the
worker and shows the HEX.

## Building and testing

```sh
source <emsdk>/emsdk_env.sh
python3 scripts/build-wasm-i51.py              # native build + Wasm package
node tests/wasm/i51-hash.mjs                   # Node: Wasm vs native sha256
node tests/wasm/i51-browser.mjs --chromium chromium   # headless browser
```

The package is written to `.obj/wasm-i51/package`, the native reference to
`.obj/wasm-i51/native/staging`. The `i51-z80bench` job in
`.github/workflows/wasm.yml` runs all three with the pinned Emscripten
4.0.23, beside (not after) the CP/M job.

## Results (1 December 2026)

Fixtures: `mach/i51/examples/blink.c` (with `-DDELAY=100`) and `hello.c`,
and the existing `tests/wasm` C, Pascal, Modula-2 and BASIC programs, each
for all six platforms with `-O`: 54 compilations.

| | Emscripten 6.0.6 | Emscripten 4.0.23 (CI pin) |
| --- | ---: | ---: |
| Wasm image identical to native | 43 | 43 |
| Rejected by both (too large for the part / no SFR header) | 11 | 11 |
| Mismatch | 0 | 0 |

The 11 rejections: on stc15w and stc89 the C `integers.c`, Modula-2 and
BASIC programs exceed the parts' memory (as in the native i51 suites), and
`blink.c` has no z80bench header. The browser check (headless Chromium 156,
through the demo page's worker) compiled six fixtures covering all four
languages and five platforms; all six images are identical to native.

Time for the 54 compilations, on a 4-core VPS: native 2.5 s (about 47 ms
each), Wasm in Node 7.4 s (about 140 ms each, modules already compiled,
runtime files copied into a fresh MEMFS per compilation). The first browser
compile of `blink.c`, including fetching and compiling the modules, took
0.8 s.

### Module sizes (Emscripten 6.0.6, `-O2`)

| File | Bytes | gzip -9 |
| --- | ---: | ---: |
| `ack-driver.wasm` | 45,653 | 21,057 |
| `stage-cpp.wasm` | 59,953 | 24,839 |
| `stage-cem.wasm` (C) | 137,823 | 55,444 |
| `stage-pc.wasm` (Pascal) | 120,218 | 46,312 |
| `stage-m2.wasm` (Modula-2) | 136,117 | 54,985 |
| `stage-basic.wasm` | 90,607 | 36,031 |
| `stage-opt.wasm` | 59,925 | 28,292 |
| `stage-i51-be.wasm` | 104,323 | 42,678 |
| `stage-<i51 plat>-as.wasm` (each of 5) | 65,916 | 29,778 |
| `stage-led.wasm` | 48,312 | 21,837 |
| `stage-aslod.wasm` | 26,396 | 12,635 |
| `stage-z80bench-ncg.wasm` | 88,369 | 38,855 |
| `stage-z80bench-top.wasm` | 28,366 | 11,539 |
| `stage-z80bench-as.wasm` | 60,201 | 27,667 |
| JS glue per module (`*.mjs`) | about 65,000 | about 18,500 |
| `fs-common.json` (descr/fe, headers) | 126,744 | 38,534 |
| `fs-<i51 plat>.json` (each) | about 1,335,000 | about 360,000 |
| `fs-z80bench.json` | 1,156,827 | 283,489 |
| Whole package (21 modules, 7 bundles) | 10,490,972 | 3,038,829 |

A C compile for one i51 platform loads the driver and seven stages plus two
bundles. `preload()` currently fetches every front end, so the first
compile for a platform downloads about 1.0 MB gzip; the runtime bundles are
base64 JSON and would shrink by a quarter as binary archives.

## Limitations

- No `-c`, listings (`-Gline`), multiple translation units or user include
  files through the API; one source file per compile.
- No execution: the browser build compiles, it does not run the image
  (Brickwright and emu8051-stc do that).
- Diagnostics without a `"file", line N:` location get `line: 0`.
- The package is not published or cached offline the way the CP/M package
  is (`offline.mjs`); it is built in CI and kept as a workflow artifact.
