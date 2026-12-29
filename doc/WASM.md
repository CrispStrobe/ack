# WebAssembly-hosted ACK compiler

ACK can run as a compiler worker in Node or a browser. The worker produces
a linked program for the selected target. To execute it, choose a runner
that understands the output format.

## Start with a compiler package

1. Choose a Wasm ZIP from the [release assets](https://github.com/CrispStrobe/ack/releases)
   and verify its checksum. Extract the whole directory. Keep the manifest,
   workers, JavaScript modules, Wasm and filesystem assets together.
2. In Node, run the snippet below as an ES module next to `ack.mjs`.
   In a browser, serve the files over HTTP or HTTPS and use a module script
   in that directory. The query reads the package's advertised capabilities
   without starting a compilation.
3. Pick one of the returned targets and check its language and runner
   support before compiling. The [C example](#embedding-interface) uses
   the default CP/M target. The Occam example below selects Linux/i386.

```js
import { getCompilerCapabilities } from './ack.mjs';

const caps = await getCompilerCapabilities();
console.log(caps.targets);
console.log(caps.targetDetails[caps.defaultTarget]);
```

| What you have | Next step |
| --- | --- |
| A CP/M executable | [Run it with the 8080 worker](#run-a-compiled-cpm-application) |
| Pascal source for EM44 | [Compile and run the console example](#classical-pascal-on-the-em44-console) |
| A linked EM program from another frontend | [Check its model and run it](#run-an-external-em-program) |
| A native OS executable or firmware image | [Choose a compatible machine or emulator](WORKFLOWS.md#choose-a-target-and-runner) |
| An ACK source checkout | [Build and identify a package](#build-separation-and-provenance) |

## Multi-target and historical-language continuation

The [source catalog](../wasm/targets.json)
lists the available language and target combinations and their built-in runners.
Linux Motorola 68000 offers C, Pascal and Modula-2 for integer and console
programs. Eater 65C02 offers C and Pascal for 32 KiB ROMs with a VIA serial
console. Algol 68S uses distinct 2/4 and 4/4 compiler models. The
[completion report](WASM-COMPLETION-2026-12-01.md) records the earlier
restoration qualification. The [plan](../PLAN.md) tracks open work and the
[history](../HISTORY.md) records completed checks. Earlier
restoration and CP/M receipts retain their original source/package identities.

The API's `target` selects the native driver's platform description and output
format. Existing requests keep the CP/M default. Both `-O0` and `-O1` are
supported. Level 0 selects the same driver path as omitting the optimization
flag. Packages built from the earlier driver (including source `0845a659`)
treated explicit `-O0` as level 1. Earlier native/Wasm comparisons record
the behavior of those packages. The package's capability query supplies target IDs, languages,
output extensions and resource profiles:

```js
import { createCompiler, getCompilerCapabilities } from './ack.mjs';
const capabilities = await getCompilerCapabilities();
const compiler = createCompiler();
const result = await compiler.compile({
  target: 'linux386', language: 'occam',
  files: { 'main.ocm': "output ! 'A'; 'C'; 'K'; '*n'\n" },
  optimize: 1,
});
compiler.dispose();
```

New packages also advertise `dataModelSchemaVersion: 1` and
`capabilities.targetDetails[target].dataModel`: source-bound EM word/pointer
sizes and default C storage widths/alignments. See the
[generated reference and versioned contract](TARGET-DATA-MODELS.md).
Older packages omit that extension. A declared layout is separate from
arithmetic, runtime and execution qualification.

The small STC89/STC15W parts use self-checking integer programs in all six
available languages. Occam uses the same checked integer/array profile on all
five 8051 destinations, with three console channels and explicit unavailable
file/clock services. Fortran also uses an integer profile on the other 8051 targets and
Z80 benchmark machine. The editor's Example action selects the same measured
fixture. These profiles preserve real code/RAM limits; they do not promise
arbitrary formatted I/O or floating-point programs fit. STC12 additionally uses
integer examples for Modula-2 and BASIC: the larger console fixtures exceed its
available xdata, while the integer fixtures and deliberate wrong expectations
execute correctly. STC15 BASIC uses the same integer profile for its larger
arithmetic fixture's RAM limit. C/Pascal on STC12 and C/Pascal/Modula-2 on STC15
retain the measured console profile. Every advertised 8051 matrix fixture is
executed in the CPU runner; the gate no longer skips these console profiles.

Algol uses the real compiler images produced by the maintained EM24 and EM44
bootstraps. The normal driver selects the image and matching initialization data
for each target ABI. Requests
use `language: 'algol68'` with `.8` or `.a68` source files. All four Linux targets and full EM24/EM44
have installed-program execution controls. The [MINIX browser replay](audit/2026-12-26/minix68k/README.md)
checks software floating point in a separate application runner. The
[DOS386 tests](WASM-DOS386-LOADER-QUALIFICATION.md#floating-point-execution)
exercise native ACK output under FreeDOS. Neither runner is built into
the browser editor. Darwin remains a compile/link and byte-comparison route.

The editor downloads every advertised target artifact. **Run** dispatches
CP/M programs to the 8080 worker and linked EM22/EM44 images to the full EM
interpreter when the package advertises the respective runner. Enter any
console input before choosing Run. **Cancel** stops the current worker and
keeps the image available for another run with fresh input and working files.
Other target artifacts can be downloaded for their machine or emulator.
Native CPU/model execution evidence is recorded separately from
native/hosted artifact equality; desktop browser gates do not establish
physical hardware, mobile or embedded-webview behavior.

## Classical Pascal on the EM44 console

`(await getCompilerCapabilities({baseURL})).targetDetails.em44?.pascalConsoleProfile`
can advertise `classical-console-v1`. A consumer that needs this qualified feature
set should check the explicit value. A missing field leaves the package's
previous target and runner declarations available. This profile covers a nested
procedure accessing its enclosing integer parameter, a three-element fixed
integer array, indexed assignment, integer multiplication/addition and formatted
integer output. The [fixture](../tests/wasm/pascal/classical-console.p) is the
executable specification. The profile uses the existing target limits and the
full interpreter's `EM_LIMITS` exported by `em.mjs`.

Use `createCompiler({baseURL}).compile({language: 'pascal', target: 'em44',
optimize: 1, files: {'main.p': source}, entrypoints: ['main.p'], output: 'program.out'})`.
Its linked EM load image has four-byte words and pointers. The link stage loads
`em44/pascal.m` and `em44/libpascal.a`. Run its returned `artifact` with
`createEmRunner({baseURL}).run({artifact})`. Dispose of both instances after use.

Run the following command with an extracted offline compiler and an installed
native ACK SDK from the same source revision. Both compile `main.p` from identical
text at optimization level one. It compares the images byte for byte and runs
both the native and Wasm full interpreters. The edit from 7 to 9 must change
the exact output from `42\n` to `54\n`. A type mismatch on line four and the
unsupported `library` declaration on line one must both produce filename and
line diagnostics. A Pascal `unit` is valid source. Linking that unit alone
as a program leaves the startup code without the program's file symbols.

```sh
node tests/wasm/pascal-em44.mjs "$ACK_WASM_DIR" "$ACKDIR" pascal-em44.json
```

The [recorded native and Node worker replay](audit/2026-12-05/pascal-em44/734ac299.json)
uses the [734ac299 Wasm package](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-734ac2999c30323dda7d699130ee4fa4abbd3ff5)
and [native Linux SDK](https://github.com/CrispStrobe/ack/actions/runs/47364995067/artifacts/15860094022).
The evidence identifies the two sources, both runner binaries, request, startup
and linked image hashes, diagnostics and exact guest exits. The package used in
this recorded replay predates the optional capability field. New release builds
run the fixture on the archive they publish and attach `pascal-em44.json`.

### CrispLib CRC-16 provider boundary

On the same ACK release, the standalone Pascal provider from
[CrispLib c01a533d](https://github.com/CrispStrobe/CrispLib/tree/c01a533da25b42ab70c35d2cbcabfff32e487dd2)
passes through the public worker. Map `tests/ack/check.p` to `main.p`.
Supply `pascal/core/crc16-type.p.inc` and `pascal/core/crc16.p.inc` under their
basenames in `files`. Set `defines: {CRISP_PASCAL_ONLY: null}` and use the
entrypoint and options above. The 4,083-byte linked image matches native
`ack -mem44 -O1 -DCRISP_PASCAL_ONLY main.p -o program.out` byte for byte
(SHA-256 `8084c08339033bdc8fd197a771e9eca6a0f0cdce8ee8a21c79a1d496691747f4`).
Both full interpreters print exactly `CRC16 OK\n` and return zero.

On that historical release a mixed Pascal/C entrypoint list returns
`INVALID_REQUEST`; the Pascal-only entrypoint with the C files present reaches
the linker and reports unresolved `clcrcstep` and `clcrcblock`.

### EM44 with an explicitly selected C89 provider

Look for `targetDetails.em44?.pascalCProviderVersion === 1` in the public
capabilities. The versioned request takes a single Pascal main. It compiles the
named C translation units in the same worker and invokes the driver with
`-.p -Iprovider/include`, selecting `em44/pascal.m` and `em44/libpascal.a`.
Supply library headers beneath `provider/include/` and list the C sources
beneath `provider/` in link order. Use a stable provider ID for project metadata.
The caller is responsible for verifying the supplied source bytes; the ID is a
label. The compile result echoes the provider selection.

```js
const artifactRequest = {
  language: 'pascal', target: 'em44', optimize: 1,
  entrypoints: ['main.p'], output: 'program.out', files,
  pascalProvider: {
    schemaVersion: 1, id: 'crisplib.crc16.c89', model: 'em44',
    sources: ['provider/crc_adapter.c', 'provider/crc16.c']
  }
};
const {artifact} = await compiler.compile(artifactRequest);
const result = await runner.run({artifact});
```

The [reproduction test](../tests/wasm/pascal-provider.mjs) lists the exact
CrispLib source-to-virtual-path mapping and reads immutable Git blobs from
`c01a533da25b42ab70c35d2cbcabfff32e487dd2`. The C-backed request uses
`main.p`, the two Pascal declarations, two C sources and the two C headers.
The standalone request uses only the Pascal main and its two includes.
Each request uses an independent native compile as its byte oracle. Both full
interpreters must report the success line and exit zero. An edit changes one
expected octet and must make the same program print its failure line.
A second editable driver changes its input from `123456789` to `123456788`
and prints the computed checksum. Both providers must print `10673` (0x29B1)
and then `14736` (0x3990) from the actual inputs.

```sh
node tests/wasm/pascal-provider.mjs "$ACK_WASM_DIR" "$ACKDIR" "$CRISPLIB_CHECKOUT" pascal-provider.json
```

The [native/Node receipt](audit/2026-12-05/pascal-em44/c89-worker-preview.json)
and [Chromium replay](audit/2026-12-05/pascal-em44/c89-chromium-preview.json)
used the candidate JavaScript facade and worker runtime identified by their SHA-256s over compiler
binaries from the released `734ac299` archive. The local manifest declared the two
new capability fields and updated the hashes for the two JavaScript files.
The C-backed image was 3,983 bytes and the standalone image 4,083 bytes at
`-O1`. Both matched native ACK and executed in Chromium 151.0.7922.34.
The Wasm CI builds the complete candidate archive from its own source and
repeats the native, Node and Chromium comparisons.

The single-language and external-EM APIs retain their entrypoint rules.
The provider request admits up to 31 distinct, supplied C sources. For EM22,
check `targetDetails.em22?.pascalCProviderVersion === 1` and set both `target`
and `pascalProvider.model` to `em22`. That route links the EM22 Pascal
startup and runtime and produces a two-byte word and pointer image. Pass
`em22` as the last argument to the reproduction test for its separate receipt.
A model mismatch, C startup override, absent source, out-of-scope
path, intermediate file collision or duplicate definition produces a diagnostic.
The first checked module is CRC-16. Other ABI models and other library modules
each require a separate qualification receipt.

### CP/M with an explicitly selected C89 provider

Select this route when `targetDetails.cpm.pascalCProviderVersion === 1`.
Use `target: 'cpm'`, `output: 'program.com'`, and
`pascalProvider.model: 'em22'`. The model identifies the two-byte word
and pointer ABI. ACK lowers the modules to 8080 code, links the CP/M
Pascal startup and runtime, and returns a flat `.COM` for `createCpmRunner`.
The guest returns through CP/M warm boot. The CRC test checks exact console
bytes and successful host emulation, including the deliberate
`CRC16 FAILED` control.

```sh
node tests/wasm/pascal-provider.mjs "$ACK_WASM_DIR" "$ACKDIR" "$CRISPLIB_CHECKOUT" \
  pascal-provider-cpm.json cpm "$CPM_EMULATOR"
python3 tests/wasm/pascal-provider-browser.py "$ACK_WASM_DIR" "$CRISPLIB_CHECKOUT" \
  pascal-provider-cpm.json pascal-provider-cpm-chromium.json \
  --offline --executable "$PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH"
```

In the [local feasibility replay](audit/2026-12-15/pascal-provider-cpm-preflight.json),
all 14 images at `-O0` and `-O1` matched
between the installed `891e676b` native SDK and the
[Wasm qualification archive](https://github.com/CrispStrobe/ack/actions/runs/49489553559/artifacts/16862407097)
with the candidate request handling. Both 8080 engines produced the expected
output. The edited-input images measured 51,554 bytes with the Pascal
provider and 50,566 bytes with the C89 provider at `-O1`. The source-addressed
Wasm release workflow includes both CP/M receipts in `SHA256SUMS` after
checking the archive, runner and fixture bytes.

### Standalone Pascal on STC12

For the [editable CRC-16 example](../tests/wasm/pascal/crc-editor.p),
select `language: 'pascal'`, `target: 'stc12'`, `entrypoints: ['main.p']`,
`defines: {CRISP_PASCAL_ONLY: null}` and `output: 'program.ihx'`.
Supply the example as `main.p` with `crc16-type.p.inc` and `crc16.p.inc`
from [CrispLib c01a533d](https://github.com/CrispStrobe/CrispLib/tree/c01a533da25b42ab70c35d2cbcabfff32e487dd2/pascal/core).
The STC12 compiler rejects the mixed C89 `pascalProvider` option with
`INVALID_REQUEST`. The package reports `runner: null` for this target.
Run the Intel HEX file in an external emulator.

On STC12C5A60S2, the startup code sends the guest status as the last
UART byte, then loops at `.halt`. For `123456789`, expect `10673\n` and
status 0. Changing the last digit to 8 produces `14736\n` and status 0.
The `halt(7)` control keeps the original text and changes only the
status byte. The native emulator process exits successfully in all
three cases.

The [eight recorded comparisons](audit/2026-12-27/pascal-stc12.json)
cover those cases and the upstream self-test at `-O0` and `-O1`.
The SDK and Node Wasm compiler produced identical Intel HEX files.
Native and Wasm builds of emu8051-stc agreed on every UART byte and
cycle count. The largest image occupied 5,006 of 61,440 flash bytes.
The hardware stack peaked at 26 bytes out of 159 for that program.
Separately, 634 bytes of XDATA lay between the end of BSS and the
initial EM stack pointer. The heap shares that space with the stack.
The image converter reserves at least 128 bytes and the runtime keeps a 32-byte
gap. The top 96 bytes of XDATA belong to the interrupt stack. These
measurements cover the emulator fixtures only.

To reproduce the run, set `ACK_WASM_DIR` to the extracted
[`ack-wasm.zip` at dca0891d1](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-dca0891d101e7bb0589fc38d6d3f12b7b28d75c5)
and `ACKDIR` to the extracted `ack` directory of the
[rc.9 SDK](https://github.com/CrispStrobe/ack/releases/tag/v0.1.0-rc.9).
Set `CRISPLIB_CHECKOUT` to a Git checkout containing the commit above
and `EMU8051` to [emu8051-stc df59238d](https://github.com/CrispStrobe/emu8051-stc/tree/df59238dbd557083b1270a1f8d615099431b722a).
Run from the ACK repository root in Bash or Zsh.

```sh
mkdir -p .obj
nice -n 19 cc -O1 -Iscripts/stc12-run -I"$EMU8051" -o .obj/emu8051-run \
  scripts/stc12-run/emu8051-run.c \
  "$EMU8051"/{wasm_api,core,opcodes,disasm,stc12,debug,checkpoint}.c -lm
nice -n 19 python3 scripts/qualify-pascal-stc12.py \
  --package "$ACK_WASM_DIR" --staging "$ACKDIR" --crisplib "$CRISPLIB_CHECKOUT" \
  --emulator "$EMU8051" --runner .obj/emu8051-run --output .obj/pascal-stc12.json
```

The check pins the manifest and both Wasm emulator assets by SHA-256.
For another release, supply its independently verified manifest digest
with `--manifest-sha256`. Missing runners, unexpected package contents
and incomplete executions fail the check. A one-cycle budget must stop
the native emulator with exit code 2 before it sends any UART data.

### Released EM44 C89 provider

The `77307c1b76adce6d862971824382d7783385637c` Wasm release advertises
`pascalCProviderVersion: 1`. Its `ack-wasm.zip` SHA-256 is
`5d425e9e813de3607580bc5e91dfe5a0e26bf687617ce7dbce723176659ca4a4`.
The manifest identifies `stage-em-int.wasm` by SHA-256
`c4274f1536e09071e397730cdd740ea7f87c911f9a7bcdcaea467ba0da5c0d87`.
The native interpreter hash and exact linked image hashes are in the
[provider receipt](https://github.com/CrispStrobe/ack/releases/download/brickwright-wasm-77307c1b76adce6d862971824382d7783385637c/pascal-provider.json).
GitHub reports this [release](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-77307c1b76adce6d862971824382d7783385637c)
with `isImmutable: false`; use the recorded ZIP digest when retrieving it.

Download the compiler ZIP, `SHA256SUMS`, and the four JSON assets named in
that checksum file into an empty directory. Verify the pinned ZIP digest and
the list before extracting. Run the existing browser replay with the pinned
CrispLib fixture commit available in `CRISPLIB_CHECKOUT` and an installed
Chromium binary.

```sh
(
  set -e
  cd "$ACK_DOWNLOADS"
  printf '%s  %s\n' 5d425e9e813de3607580bc5e91dfe5a0e26bf687617ce7dbce723176659ca4a4 ack-wasm.zip | shasum -c
  shasum -c SHA256SUMS
  unzip -q ack-wasm.zip -d wasm
)
python3 tests/wasm/pascal-provider-browser.py "$ACK_DOWNLOADS/wasm" \
  "$CRISPLIB_CHECKOUT" "$ACK_DOWNLOADS/pascal-provider.json" pascal-offline.json \
  --offline --executable "$PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH"
```

In the editable checksum program both providers return `10673` for
`123456789` and `14736` for `123456788`. Both values match their respective
native and Node images byte for byte in the offline replay. The linked
standalone image is 20,978 bytes and the C89-backed image is 20,902 bytes
for either input. The historical standalone measurement uses a stub under
its own package and source identity. [Offline replay receipt](audit/2026-12-15/pascal-provider-offline.json).

### EM22 provider package handoff

The [EM22 qualification job](https://github.com/CrispStrobe/ack/actions/runs/49489553559/job/152352562101)
tested merge preview `5b2615fca318505ca9163814df5308069be53400` for [#386](https://github.com/CrispStrobe/ack/pull/386).
Its native/Node receipt verifies the EM22 Pascal startup and runtime, two-byte
word and pointer sizes, seven identical linked images and outputs, and nine
request refusals. Chromium matched all seven cases after an offline restart.
The installed runner was also deliberately withheld during a fresh install,
which returned `OFFLINE_INSTALL_FAILED`. The [original job artifact](https://github.com/CrispStrobe/ack/actions/runs/49489553559/artifacts/16862407097)
has SHA-256 `a6c1e2487e270bb22a6bb9cbef1500a86edc28dc855b1f333359cc7974bf4820`;
its nested `ack-wasm.zip` has SHA-256
`e6f4f4155c7dbd996c455186cee48ca97a3db98c21113a92cec416aeae3e6361`.
The two receipts are under `wasm/` in that job artifact.

The source-addressed Wasm package workflow runs these tests on the exact
release archive. It includes `pascal-provider-em22.json` and
`pascal-provider-em22-chromium.json` in the release's `SHA256SUMS`. Before
pinning an EM22 package, verify both files and the ZIP against that inventory,
match the source revision in `manifest.json` to the release tag and record
the release's immutability status. For a mutable release, compare the pinned
ZIP and receipts with the successful workflow artifact. The earlier merge-preview package
has its own source and runner identity.

```sh
python3 tests/wasm/pascal-provider-browser.py "$ACK_DOWNLOADS/wasm" \
  "$CRISPLIB_CHECKOUT" "$ACK_DOWNLOADS/pascal-provider-em22.json" em22-offline.json \
  --offline --executable "$PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH"
```

### Replay Pascal source stops with a build-bound map

The general Wasm SDK archive includes `pascal-debug-map.mjs`, the
[versioned Pascal replay example](../examples/brickwright/pascal-debug-map.mjs).
For current builds, use the helper, compiler and runner from the same
package and verify the helper against its `manifest.json` entry. For the
older `dca0891d1` release, follow the [compatibility instructions](#check-pascal-replay-in-chromium).
The source-addressed release
workflow replays the shipped copy and retains the manifest, helper and
image digests in its `brickwright-pascal-debug` artifact. The example uses
the compiler's `lineNumbers: true` option and the full EM runner's
`lineStop` request. Build with `language: 'pascal'`, `target: 'em22'` or
`target: 'em44'`, and explicit `optimize: 0`. Use the same compile request to create
and open the map. Version 1 records the linked image digest, each input
file digest, and the exact build options, including the selected C provider
and its link order.

```js
import { makePascalDebugMap, openPascalDebugReplay } from './pascal-debug-map.mjs';

const {artifact} = await compiler.compile(request);
const map = await makePascalDebugMap(request, artifact, {
  entry: {file: 'main.p', line: 14}
});
const replay = await openPascalDebugReplay({
  runner, request, artifact, map, instructionLimit: 100000
});
const first = await replay.run({breakpoints: [replay.spans.entry]});
```

The consumer supplies and trusts the named spans. Each span uses a one-based
line in an input file. Continue with `after: first.lineStop.events`. Supply the
reported frame for step-over or step-out. Omit `after` to restart from clean
guest state. A step advances to the next matching execution event. A
conditional can produce two stops on one source line at different
program counters. Use the event count to resume. The [headless fixture](../tests/wasm/pascal-debug.mjs) checks the
caller, nested procedure, included body, C provider, cancellation, and native
image bytes. The map refuses stale files, provider selections, build options,
and images before starting the runner.

For trusted local images, the [native Node adapter](FULL-EM-RUNNER.md#replay-pascal-with-a-native-interpreter)
can supply `runner` in Node. It uses the same breakpoint and inspection
requests as the worker. For direct calls to `runner.run` on Linux or Windows, enable
[guest files](FULL-EM-RUNNER.md#use-guest-files-on-linux-and-windows) with `{fileLimits: true}`
when creating the native runner. The Wasm worker always enforces file limits.

Call `replay.cancel()` when the user ends a debug session, including
while paused. A source stop has already ended its worker. Cancellation
prevents a later step or inspection from starting another one. It also
aborts an active replay. Repeated calls are safe. Pending and future
`run`, `readLocal` and `readParameter` calls reject with an `AbortError`
whose code is `ABORTED`.

To restart, call `openPascalDebugReplay` again with the same runner and
build inputs. Obtain a fresh stop before inspecting variables. The new
session rejects a previous session's stop with `INVALID_DEBUG_STOP`.

To interrupt only one operation, pass `{signal: controller.signal}` as
the last argument to that operation. The replay stays usable after
`controller.abort()`. Combining the two cancellation scopes uses
`AbortSignal.any`. When integrating older packages, check for
`typeof replay.cancel === 'function'` before enabling session cancellation.

For a guest that reads wall time, pass `clockMs` when opening the replay.
Every breakpoint, step, and named-value read uses that fixed UTC instant
through the full EM runner. Omit it to use the host wall clock.

Pass a bounded `locals` span with a breakpoint or step to read current-frame
bytes. The fixture compares the native and Wasm stops before and after each
assignment and checks an unavailable span in the caller. It also restarts
from clean guest state after cancelling a replay. The `frameInspection`
receipt records the exact source, image map, stop requests and raw values.
The fixture uses known offsets for its two integers. Variable names and
types require compiler debug metadata.

For tooling that reads Pascal compiler symbols, add `debugSymbols: true` to
an unoptimized EM22 or EM44 Pascal compile request with `lineNumbers: true`
and one Pascal entrypoint. The compiler returns a `debugSymbols` object with
`schemaVersion: 1`, the linked `imageSha256`, the Pascal `source` path, and
the `compactEm` bytes supplied to the linker with their `compactEmSha256`.
The `procedures` array gives
the Pascal object's generated EM names, procedure indices, frame sizes in
bytes, and half-open `[startPC, endPC)` ranges. Use the runner's `nextPC` to
find the procedure for a stop. The same source line and frame address can
occur in different procedures.

The compact EM and linker listing are limited to 1 MiB and 256 KiB,
respectively. The compiler uses `em_decode` on demand to attach Integer,
Boolean and Char locals to each procedure. Use the returned type tag to
interpret an integer. It is `int16` on EM22 and `int32` on EM44.
The decoded EM is limited to 8 MiB.
Pass the trusted `debugSymbols` result to the replay helper along with the
exact compile request and image. The helper checks the compact EM digest,
the image digest, and the linked procedure locations before reading a value.

```js
const debugRequest = {...request, debugSymbols: true};
const {artifact: debugImage, debugSymbols} = await compiler.compile(debugRequest);
const debugMap = await makePascalDebugMap(debugRequest, debugImage, spans);
const named = await openPascalDebugReplay({runner, request: debugRequest,
  artifact: debugImage, map: debugMap, instructionLimit: 100000, debugSymbols});
const {lineStop} = await named.run({breakpoints: [named.spans.entry]});
const local = await named.readLocal(lineStop, 'count');
```

`readLocal` replays to the same stop and returns `{name, type, value}`.
An `int16` or `int32` returns a signed number, a `boolean` returns `true` or `false`,
and a `char` returns the one-character string with the Pascal ordinal
as its code point (0–255). Unavailable bytes yield `value: null`. Use a stop
returned by that replay instance. Pascal identifiers match case-insensitively.
Out-of-range Boolean or Char words raise `INVALID_DEBUG_LOCAL_VALUE`.

For a procedure with a compiler parameter-size record, the metadata
includes `parameterBytes` and a `parameters` array. Use
`await named.readParameter(lineStop, 'count')` to inspect an Integer,
Boolean or Char passed by value. It returns `{name, type, value}` using
the same types as `readLocal`. A `var` parameter is a reference and
raises `UNKNOWN_DEBUG_PARAMETER` when requested by name.

Offsets count bytes from the EM Actual Base (AB). The recorded extent
includes the static link in a nested procedure. The [full interpreter](FULL-EM-RUNNER.md)
checks that the direct caller's immediate stack cleanup matches this
extent and that the read fits in the caller's live argument area.
Indirect calls and mismatched extents raise `UNAVAILABLE_DEBUG_PARAMETER`.
An older interpreter without EM22 argument support returns `UNSUPPORTED_OPTION`.
Use a matching compiler, helper and interpreter from the same package.

The Brickwright package workflow retains the `brickwright-pascal-debug-transport`
qualification artifact with the package digests, exact parameter fixture,
observed stops and values, and boundary controls.

To compare stepping and frame values, use native and Wasm interpreters
built with EM22 argument inspection. The older `dca0891d1` package
supports only EM44 for this helper. In the first command the final
argument selects the model and defaults to `em44`.

```sh
node tests/wasm/pascal-debug.mjs "$ACK_WASM_DIR" "$ACKDIR" em22-debug.json em22
node tests/wasm/pascal-debug-transport.mjs "$ACK_WASM_DIR" "$ACKDIR" parameters.json
node tests/wasm/pascal-debug-clock.mjs "$ACK_WASM_DIR" "$ACKDIR"
```

The [clock test](../tests/wasm/pascal-debug-clock.mjs) exercises EM44
cancellation at a breakpoint and during a local read. It reopens the
session and compares the frame, event count, next PC, instruction count
and values. The [local package results](audit/2026-12-27/pascal-cancel.json)
include Node and Chromium observations and the native output comparison.

The [EM22 replay](audit/2026-12-27/pascal-debug-em22.json) compares
linked images, compact EM, source locations, stack frames, signed local
values and the exact instruction budget at a stop.
It checks that changing the target invalidates a map and that cancellation
leaves the next run with uninitialized locals. The [parameter test](../tests/wasm/pascal-debug-transport.mjs)
checks both models, including direct and indirect calls and restart after
a cancelled read. The [native and Wasm results](audit/2026-12-27/pascal-arguments.json)
keep EM44 at the top level and record EM22 under `em22`.

### Check Pascal replay in Chromium

The [`1077fe444` prerelease](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-1077fe4440f24fc694f3d86ba01e58833b19f83e)
includes the helper for EM22 and EM44 parameter inspection, stepping,
cancellation and restart. Its `pascal-replay-browser.json` receipt is
checksummed alongside the compiler ZIP. The
[delivery record](audit/2026-12-28/published-pascal-replay.json) includes
the workflow artifact comparison and the Brickwright browser checks.

To compare the three runners, use Node with the Playwright module on its
search path and set `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` to an installed
Chromium binary. Point `ACK_WASM_DIR` at the extracted SDK and `ACKDIR` at
a native SDK with a current `em_int`. Run from the checkout root.

```sh
node tests/wasm/pascal-replay-browser.mjs "$ACK_WASM_DIR" "$ACKDIR/lib/ack/em_int"
```

The test verifies the SDK inventory and compares a linked image, stops and
output for each model in Node, Chromium and native `em_int`. It also
checks stale stops and cancellation during a parameter read. Playwright
serves the verified browser assets from memory and blocks other requests.

The [older `dca0891d1` prerelease](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-dca0891d101e7bb0589fc38d6d3f12b7b28d75c5)
ships an EM44-only helper. For stepping and cancellation on that package,
use `--checkout-helper` with the test. The compatibility path loads the
checkout helper and omits `debugSymbols`. The [compatibility runs](audit/2026-12-27/pascal-replay-browser.json)
record this configuration and the locally assembled SDK.

## Run an external EM program

Compilers outside ACK can hand readable (`.e`) or compact (`.k`) EM22 and EM44 modules
to the hosted compiler and run the result in the full EM interpreter. The
contract is [External EM ingress](EXTERNAL-EM.md): the request names the model
and runtime explicitly; nothing is inferred from a filename.

```js
import { createCompiler, getCompilerCapabilities } from './ack.mjs';
import { createEmRunner } from './em.mjs';
const { externalEm } = await getCompilerCapabilities();   // models and their targets
const compiler = createCompiler();
const runner = createEmRunner();
try {
  // emText is your producer's readable EM44 module, starting with mes 2,4,4.
  const { artifact } = await compiler.compile({
    language: 'em', model: 'em44', runtime: 'c', target: 'em44',
    files: { 'program.e': emText }, optimize: 1,
  });
  const { stdout, exitCode, files, messages } = await runner.run({ artifact, stdin: '' });
  console.log(exitCode, new TextDecoder().decode(stdout));
} finally {
  compiler.dispose();
  runner.dispose();
}
```

EM44 can also target `linux386` to produce a native Linux executable. EM22 can
target `cpm` to produce a `.COM` for `createCpmRunner()`, or `pc86` to
produce a boot image for an 8086 PC. Check
`externalEm.models[model].targets` for the routes a package provides.
To link C modules with the EM, supply them and name every source in
`entrypoints`, for example `files: {'program.e': emText, 'helper.c': cText},
entrypoints: ['program.e', 'helper.c']`; see
[External EM ingress](EXTERNAL-EM.md#in-the-browser-wasm-package).
The full EM runner accepts EM22 and EM44 load images and reports the active
model. It starts a fresh worker and interpreter instance per run,
verifies the packaged interpreter's size/SHA-256 before executing it, and
exposes no host environment or directories: the program sees a flat working
directory holding the image, optional input `files` and anything it creates.
`messages` is the interpreter's `int.mess` diagnostic file. The deadline
(`timeoutMs`, default 30 s), an `AbortSignal` and `maxOutputBytes` (default
1 MiB) bound a run by terminating its worker; a guest's nonzero exit is a
result, not an error. The optional request field `instructionLimit` (an
integer from 1 to 10^12; omit it for no limit) is a deterministic budget
passed to the interpreter as `em_int -n`: a run that would execute more EM
instructions fails with `INSTRUCTION_LIMIT` (distinct from `TIMEOUT`), with
the output so far and `exitCode` 152 in the error. The interpreter itself
reports that condition to the runner, so a guest cannot fake or mask it by
its exit status, and the runner stays usable afterwards.

### Exact 64-bit integers in guest files

The `./em` module provides `encodeEm64Records` and `decodeEm64Records`.
Use JSON strings for decimal values. `I` selects signed two’s complement
and `U` selects unsigned. Each record occupies exactly eight little-endian
bytes. Keep the sequence of kinds with the file schema because the file
contains only the values.

```js
import { encodeEm64Records, decodeEm64Records } from './em.mjs';

const records = JSON.parse('[{"kind":"I","decimal":"-1"},{"kind":"U","decimal":"9007199254740993"}]');
const bytes = encodeEm64Records(records);
const kinds = records.map(record => record.kind);
const json = JSON.stringify(decodeEm64Records(bytes, kinds));
```

Pass `bytes` as `files['records.bin']` to a guest that reads this layout.
Decode `result.files['result.bin']` with the output kinds the guest
promises. The decoder rejects extra or missing bytes, including an
entire additional record. Each file is bounded by `EM_LIMITS.fileBytes`
and the runner also checks the total size of all inputs.

The encoder accepts only canonical decimal strings in the selected
range. It rejects JSON numbers, leading zeroes, plus signs, whitespace,
fractions and negative zero. Keep values as strings from the producer
onward. Once a producer rounds a number and stringifies it, the resulting
string can represent a different valid integer. The qualification test
compares encoded inputs to an independent byte fixture to detect that loss.

### Delivered scope and qualification

The initial EM44 API was merged through [#133](https://github.com/CrispStrobe/ack/pull/133).
The [external-EM gate](../tests/wasm/external-em.mjs) records 25 request
controls and 13 live Node checks for the named fixture, native/hosted bytes,
output/status, compact input and lifecycle failures; a local Chromium smoke
has a narrower scope. Merged [#135](https://github.com/CrispStrobe/ack/pull/135)
adds this gate before Wasm publication. The existing general compiler matrix's
three-browser results do not automatically qualify a new external-EM runner
or each consumer's complete producer chain. Merged
[#138](https://github.com/CrispStrobe/ack/pull/138) adds instruction-budget
controls and [#140](https://github.com/CrispStrobe/ack/pull/140) extends the
packaged compiler and runners to EM22/CP-M, with per-model capabilities.
Those newer fixtures and results retain their own revisions; the original
25/13 counts above describe the original EM44 gate only.

The published source-addressed
[`4dd50ab9` package](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-4dd50ab9ad4d7674fbc9211ce984bfaf31220c38)
contains this EM44 route and has its own release evidence. Main at the later
`a6f6d90a` intake includes the additional publication gate; qualify each later
package rather than transferring the prior release's results. See
[the release checkpoint](RELEASING.md#desktop-delivery-checkpoint).

### Planned complete EM applications and shared runtime

Extend the working API through EM01/EM05, SC01/SC02/SC04/SC06/SC07/SC08;
Cowgol and CrispBASIC own their EM02/EM03 producer and semantic acceptance.
Rich CrispBASIC EM04 remains separate from the compact checked32 first route.

- [ ] Pin every consumer frontend, external-EM stage and runtime asset, then
  execute the complete source → compile/encode/optimize/link → EM44 → runner
  path in Node, Chromium, Firefox and WebKit. Compare native results with
  independent output/status/file/error oracles; preserve Cowgol's static
  workspace/no-recursion and compact BASIC's checked32 restrictions.
- [ ] Add external EM source/model/runtime selection and intermediate export
  to the editor. The existing language frontends already provide linked-image
  download and Run for advertised EM22/EM44 targets. Consumers can read
  `targetDetails[target].runner` from the package capabilities: `em` selects
  the full interpreter, `cpm` selects the 8080 worker and `null` leaves the
  artifact available for download.
- [ ] Verify offline installation and fresh cold start with every required
  compiler/runner asset. Test changed same-name providers, wrong manifest/
  runtime versions, missing stages, malformed images and stale cached bytes;
  preserve the last valid package on failed update/publication.
- [ ] Retain limits, binary streams, flat-file ownership, status/traps,
  concurrent sessions, cancellation, timeout, disposal and worker recovery.
  Preserve the delivered `instructionLimit` budget and add a SC06 source-debug
  session over the same versioned full native/Wasm core, with pause/step/frame/
  value, source-map mismatch and blocked-I/O controls. Debug session fields
  remain planned; `instructionLimit` is already accepted by `run()`.
- [ ] Package the full runner and complete consumer applications as durable,
  source-bound releases alongside the compiler SDK. Native desktop builds
  require their own ports, installation/relocation, host-service and release
  verification gates; a Node/browser pass does not prove a native Windows or
  Apple Silicon binary works.

**Acceptance:** the exact published bytes pass the whole named consumer route
in each advertised engine/host, including deliberately wrong expectations,
resource limits and clean recovery. Keep compact `emvm`, native full `em_int`,
the public full EM22/EM44 worker and direct Wasm application output distinct.
EM24 public ingress and W64 value/address extensions need their own profile,
compatibility and execution matrices. See the
[canonical desktop milestone](SHARED-TOOLCHAIN-ROADMAP.md#integrated-em44-and-desktop-delivery).

## Run a compiled CP/M application

The new package's `cpm.mjs` exports `createCpmRunner()` independently of
`createCompiler()`. The compiler still produces an Intel 8080 CP/M `.COM`;
the runner executes those bytes through ACK's existing CPU and BIOS/BDOS
implementation in its own worker. Run the packaged editor's **Compile** action,
optionally enter console input, then choose **Run**. **Cancel** stops either
compilation or execution. Running never discards the downloadable artifact.

```js
import { createCompiler } from "./ack-wasm/ack.mjs";
import { createCpmRunner } from "./ack-wasm/cpm.mjs";

const compiler = createCompiler();
const runner = createCpmRunner({ timeoutMs: 30000 });
try {
  const compiled = await compiler.compile({
    language: "pascal",
    files: { "main.p": "program hello(output); begin writeln('Hello') end.\n" },
  });
  const result = await runner.run({ artifact: compiled.artifact });
  console.log(result.exitCode, new TextDecoder().decode(result.stdout));
} finally {
  compiler.dispose();
  runner.dispose();
}
```

`run()` accepts `artifact` as a `Uint8Array`, optional buffered `stdin` as
text or bytes, optional ASCII `args`, and optional `files` mapping flat CP/M
8.3 names to byte arrays. It copies caller buffers without detaching them.
Filenames use letters, digits, underscores and hyphens, are normalized to
lowercase and must be distinct without regard to case. `program.com` is
reserved. Only an ephemeral drive A is provided. Returned `files` contain the
final contents of that drive, excluding the executable. No host directory or
persistent browser disk is mounted.

A result contains numeric `exitCode`, raw `Uint8Array` streams `stdout` and
`stderr`, `files`, instruction `steps`, elapsed milliseconds, package manifest
and runner hashes, and the package's source identity. A guest's nonzero exit
remains a result. Host failures reject with a named code and preserve partial
streams where available: `STEP_LIMIT`, `OUTPUT_LIMIT`, `FILE_LIMIT`,
`FILE_PATH`, `PACKAGE_ERROR`, `RUNTIME_TRAP` or `HOST_ERROR`.
Cancellation (`ABORTED`) and wall deadline (`TIMEOUT`) terminate the worker;
they do not wait for synchronous Wasm to yield. Bytes retained only inside a
terminated worker are not returned as a complete output transcript.

`exitCode` is the emulator's termination status. ACK's current CP/M startup
does not forward C `main()`'s return value: ordinary `return 7` reports 0,
matching the native runner. An explicit BDOS 108 return-code request followed
by warm boot preserves status 7 and is independently tested. Check expected
output as well as status for the ordinary C route.

The second argument accepts `{ signal, timeoutMs, onProgress }`, with
`loading`, `start` and `end` progress events. One run may be active per facade
(`BUSY` otherwise). Every new request starts a fresh worker, module, CPU, RAM,
input position, descriptors and files. A disposed facade rejects with
`DISPOSED`. Create another facade to use it again.

| Runner resource | Limit |
| --- | --- |
| `.COM` bytes | 1–65,020; preserves the native runner's return sentinel |
| CPU memory | 64 KiB of guest RAM; Intel 8080 CPU |
| Wasm memory | 16 MiB initially, maximum 64 MiB; 1 MiB stack |
| Buffered stdin | 1 MiB |
| Ephemeral drive files | 128 files, 1 MiB total logical contents |
| ASCII arguments | At most 32 strings; 125-byte command tail |
| Instructions | Default 50 million; configurable `maxSteps` up to 500 million |
| Combined stdout/stderr | Default 1 MiB; configurable `maxOutputBytes` up to 4 MiB |
| Wall deadline | Default 30 seconds; configurable up to 300 seconds |

File and output bounds are enforced during guest operations. The Wasm memory
limit is separate from JavaScript buffers and browser/worker overhead. Buffered
input exhaustion follows the native BIOS's zero-byte behavior; the API does
not provide a live terminal. CP/M console input maps LF to CR, and language
runtime output commonly contains CRLF. The API preserves actual output bytes;
the editor displays them as UTF-8 text using `textContent`.

The module and Wasm are checked against the manifest's size and SHA-256 before
execution. This checks package consistency; it is not a signature or trust in
an arbitrary hosting origin. The browser imports the verified JavaScript from
a Blob URL, so an embedding application's script policy must allow that
operation alongside its module workers. Node uses a data-URL module.
All runner assets join the same offline package inventory. The offline gate
must verify actual execution after the origin and first browser process close.

This route reuses the public-domain 8080 core with its original attribution and
ACK's own BDOS startup; it requires no proprietary CP/M ROM. It does not add a
Z80 CPU, CP/M floating point, arbitrary peripheral support, or native Wasm
application output. Desktop browser results are recorded per engine and do not
qualify physical mobile devices or embedded webviews.

## Offline editor continuation

The [released EM44 Pascal package handoff](audit/2026-12-05/pascal-em44/released-standalone.md) records a disconnected Chromium restart, native-to-worker image comparisons and incremental linked CRC-16 sizes for the editable CrispLib example.

The distribution now also contains a flat `index.html` editor and an explicit
offline installer. Its [continuation report](WASM-OFFLINE-2026-11-30.md) and
[PR #55](https://github.com/CrispStrobe/ack/pull/55) track the new package's
source-bound browser qualification; the older download below retains its
own 35-file identity and does not contain these four new files.

Serve the new package directory under HTTPS or localhost, open `index.html`,
select **Save compiler offline**, and wait for readiness. Reopen the same page
to use the saved compiler. For an embedded page within that directory:

```js
import { installOfflineCompiler, getOfflineCompilerStatus } from "./offline.mjs";

const saved = await installOfflineCompiler({
  onProgress: event => console.log(event.phase, event.completed, event.total),
});
console.log(saved.state, saved.manifestSha256);
const retained = await getOfflineCompilerStatus(); // No network request.
```

The installer checks the compiler and declared runners before writing the
cache, verifies every package asset, then saves the manifest as the completion
record. An advertised EM target requires the full interpreter stage, EM worker
and shared JavaScript modules. A declared CP/M runner requires its 8080
emulator and worker. Compiler-only packages can omit execution workers. It never caches source text or produced programs. A
`ready` result means the complete cached package is available; the first page
must be reopened before it uses the service worker. An `update-ready` result
means the new package is complete but waits for pages using the old compiler
to close. The API does not force activation or discard edited source by
reloading. A failed or evicted cache reports failure and can be repaired after
reconnecting. `timeoutMs` defaults to 120,000 and is limited to 300,000.

The cache and service worker are confined to the same-origin package
directory; other application caches remain untouched. The calling page must
be within that directory. For a separate host application, continue using
`createCompiler()` directly and integrate this optional installer in its
package-scoped page. A desktop browser gate does not establish mobile,
Safari/iOS or embedded-webview support.

## Four-language continuation

The language expansion packages twelve executable modules (the driver plus
eleven stages) and each language's CP/M startup/runtime data. There are 35
distribution files including the manifest, with 68 target-installation files
inside the virtual filesystem bundle. The API keeps existing C requests working
and adds explicit or inferred language selection. Its regression suite requires native,
Node and Chromium byte equality and exact CP/M output for every fixture.
A separate application harness exercises actual Compile/Cancel/Download UI
interactions in Chromium, Firefox and WebKit with independently recorded engine
results. The
[continuation report](WASM-LANGUAGES-2026-11-30.md) records its exact
qualification state, repairs and remaining boundaries. Integrated main `92e02dc9`
passes the complete 29-cell/62-control Node/Chromium API gate and the narrower
Chromium/Firefox/WebKit editor gates. Its downloaded Wasm package is verified.
It has its own source-bound qualification and verified download, separate from
the earlier `bf7e6db1` implementation. See
[closing PR #52](https://github.com/CrispStrobe/ack/pull/52) for current full
native CI and delivery status.

## Download and embed the compiler package

For new integrations, [start with a release package](#start-with-a-compiler-package).
The November 2026 combined compiler, runner and offline editor package is
[ack-wasm-cpm.zip](audit/2026-11-30/wasm-cpm-runner/ack-wasm-cpm.zip), locally
qualified at clean source `0317e3c34aca73dfb1186375cc0c42e99ff85c88`. It contains
45 files: 44 manifest-listed assets and the manifest itself. The ZIP is
1,003,225 bytes, SHA-256
`95d675c7587f9d253b793c9f8606e769fea0ccdbc5cfcccb9cd9d5007020546e`.
The [CP/M runner report](WASM-CPM-RUNNER-2026-11-30.md) records exact host,
package and qualification identities; [PR #57](https://github.com/CrispStrobe/ack/pull/57)
tracks required remote CI and delivery. You can also build the current branch
using the instructions below.

The preceding [offline-only continuation](WASM-OFFLINE-2026-11-30.md) records
its own 39-file package. The historical 35-file online package below retains
its separate source identity and has no CP/M application runner.

For that earlier four-language package, open the successful
[Wasm workflow run](https://github.com/CrispStrobe/ack/actions/runs/46453096033)
and download `ack-wasm-cpm-92e02dc9ebf543ce99da16be6b301eb18b668cb1` from its
Artifacts section. Extract the outer Actions archive, then extract its inner
`wasm/ack-wasm-cpm.zip` into an application asset directory. The
[continuation report](WASM-LANGUAGES-2026-11-30.md) records the verified
download/package identities and distinguishes this completed Wasm gate from
the full native CI and closing delivery status tracked in
[PR #52](https://github.com/CrispStrobe/ack/pull/52). This download
is bound to integrated main `92e02dc9`; the report preserves the earlier
implementation package separately. The inner compiler ZIP
is **949,595 bytes**, SHA-256
`ae183156ff90773f079b011a3fbeac4f954c709b269f31b71edb895f6b289540`.
It contains 35 package files totaling 3,021,738 bytes and 68 virtual
target-installation files. The package layout and existing C request shape remain
compatible. The language-selection interface and `language` result field below
apply to both four-language packages. The still earlier 29-file C-pilot
package described at the end of this guide supports C only.

Serve the extracted compiler files together from the application's static
HTTP(S) origin, preserving filenames. Import that directory's `ack.mjs`; its
default `baseURL` resolves the neighboring worker, manifest, JavaScript stage
modules, Wasm modules, and virtual filesystem bundle. The
[embedding interface](#embedding-interface) below shows a complete request.

The compiler runs in a dedicated module worker. The host application should
serve JavaScript modules with a JavaScript content type and allow that worker
and its neighboring assets under its resource policy. The qualified browser
routes use HTTP-served local assets. The full API suite runs in Chromium;
the narrower editor harness has separate Chromium, Firefox and WebKit gates.
Opening files directly with `file:` URLs, mobile devices and embedded
webviews remain separate gates. The November package has a measured
cold-offline gate after verified installation. Desktop Playwright WebKit does
not establish Safari or iOS support.
Downloading `program.com` saves the artifact. Use **Run** or `createCpmRunner()`
when the package includes a CP/M runner, or use another CP/M environment.
The 35-file package linked above contains the compiler only.

## Embedding interface

The package's `ack.mjs` exports `createCompiler()`. It is an adapter around
the hosted driver, with a deliberately small supported request surface:

```js
import { createCompiler } from "./ack-wasm/ack.mjs";

const compiler = createCompiler({ timeoutMs: 30000 });
const result = await compiler.compile({
  files: {
    "main.c": '#include <stdio.h>\nint main(void) { puts("Hello from ACK"); return 0; }\n',
  },
  entrypoints: ["main.c"],
  output: "hello.com",
  optimize: 1,
});

// The returned bytes are a CP/M executable.
const executable = result.artifact;
console.log(result.filename, executable.length, result.stderr);
compiler.dispose();
```

`files` maps request-relative names to strings or `Uint8Array` values.
`entrypoints` names the source files to compile and link, in the supplied
order. Headers and Modula-2 definition modules can be present in `files`
without being entrypoints. `output` chooses the returned
artifact filename; `optimize` is `0` or `1`. `target` selects an advertised
platform and defaults to CP/M. A bounded `defines` record adds real individual
`-DNAME[=VALUE]` arguments without inserting source lines: at most 64 ASCII
identifier names (64 characters each), printable scalar values (256 bytes each)
and 16 KiB total arguments. See the [complete defines contract](WASM-I51.md#bounded-preprocessor-defines).
The public API does not accept arbitrary driver arguments or external
executable names. The [i51 compatibility facade](WASM-I51.md) preserves the
older single-source response format on top of this same compiler.

### Language selection

| `language` | Source entrypoints | Auxiliary inputs |
| --- | --- | --- |
| `c` | `.c` | `.h` and other explicitly included files |
| `pascal` | `.p`, `.pas` | Supplied include files when used by the frontend |
| `modula2` | `.mod` | `.def` definition modules |
| `basic` | `.bas` | ACK BASIC source, using its existing dialect |
| `fortran` | `.f` | Fixed-form Fortran 77; supplied INCLUDE files and separate `.f` subprograms |
| `occam` | `.ocm` | Historical supplied Occam dialect; bundled preprocessor include procedures |
| `algol68` | `.8`, `.a68` | Historical Manchester Algol 68S; the compiler and initialization images are packaged runtime assets |

`language` is optional. With explicit `entrypoints`, the API infers the
language from their extensions. With neither option, recognized source files
are selected in sorted order and must belong to one language. An explicit
`language` filters automatic entrypoint selection. Mixed or mismatched
entrypoints fail as `INVALID_REQUEST`; unknown languages fail as
`UNSUPPORTED_OPTION`. A package missing the requested frontend rejects with
`UNSUPPORTED_LANGUAGE`.

For multiple Modula-2 files, list implementation modules and the program in
the required native order, for example `entrypoints: ["Values.mod", "main.mod"]`,
and supply `Values.def` in `files`. The public API keeps `.def` files out of
automatically selected entrypoints. The driver remains responsible for
compilation, initialization and linking.

```js
const result = await compiler.compile({
  language: "pascal",
  files: { "main.p": "program hello(output); begin writeln('Hello') end.\n" },
  output: "hello.com",
  optimize: 1,
});
```

The caller's relative source names are preserved when invoking the driver in
its virtual working directory. This matters for Pascal's embedded filename
and C's `__FILE__`, both covered by the native/Wasm byte comparisons.
CP/M Pascal uses a target-sized file record and a 1,024-byte file buffer,
independent of compiler-host pointer width.

Entrypoints must have distinct basenames, even when they are in different
directories: `one/main.c` and `two/main.c` would both make the native driver
write `main.o`. Supplied root files also cannot collide with those generated
object names, including supplied directories with those names. The API rejects
either collision as `INVALID_REQUEST` before
starting a worker. This preserves the driver's actual file-naming behavior.
An entrypoint's full path and basename must also not begin with `-`: the driver
interprets the former as an option, and the latter produces a root object name
that the linker interprets as options. These requests receive `INVALID_REQUEST`
before worker creation. Internal hyphens, nested directories such as
`src/-headers/main-test.c`, and auxiliary filenames such as `-values.h` remain
valid.

`createCompiler({ baseURL, timeoutMs })` resolves package resources relative
to `baseURL`, which defaults to the directory containing the imported module.
The default request deadline is 30 seconds. A successful result contains
`artifact`, `filename`, `exitCode: 0`, `stdout`, `stderr`, `diagnostics`,
`stages`, `language`, and `elapsedMs`. The executable is returned only after the complete
driver invocation succeeds.

The second `compile()` argument accepts `{ signal, timeoutMs, onProgress }`.
Use an `AbortController` to cancel a request, or `timeoutMs` to select its
deadline. The facade allows one active compilation at a time and creates a
fresh worker for each request. `dispose()` releases the facade and terminates
an active request. Compiler errors reject with code `COMPILE_FAILED`;
cancellation uses `AbortError` / `ABORTED`, and a deadline uses
`TimeoutError` / `TIMEOUT`. A later request uses a new worker and does not
inherit a failed stage's state.

For a browser download, put the returned bytes in a `Blob` and use its object
URL as an anchor's `href`, with `download` set to `result.filename`. Revoke
the object URL when the application no longer needs it. Execute those bytes
through `createCpmRunner()` for CP/M, `createEmRunner()` for EM22/EM44, or
the selected target’s execution environment.

### Resource envelope

| Resource | Configured limit |
| --- | --- |
| Active jobs per compiler facade | 1 |
| Source and auxiliary files per request | 128 |
| Total source and auxiliary bytes | 1 MiB |
| Source entrypoints per request | 32, in one language |
| Dispatched compiler stages per request | 256 |
| Captured stdout/stderr bytes | 64 KiB |
| Returned artifact | Nonempty; bounded by the selected target’s `maxArtifactBytes` (64 KiB for CP/M, at most 16 MiB) |
| Default job deadline | 30 seconds; configurable up to 300 seconds |
| Initial linear memory per Wasm instance | 16 MiB |
| Maximum linear memory per Wasm instance | 128 MiB |
| C stack per Wasm instance | 4 MiB |

Source normalization checks the remaining input budget before encoding text or
copying a byte array, then checks the exact UTF-8 byte count. Accepted byte
arrays are copied directly, without invoking subclass iterators or retaining
the caller's mutable storage.

The memory limits apply to each Wasm instance. They are not a whole-browser
or whole-worker heap limit: the driver and a stage coexist, virtual files
occupy JavaScript memory, and discarded stage instances are reclaimed by the
host's garbage collector. The worker boundary provides an independent way to
stop a request and release its complete state. Applications should account
for package buffers and concurrent compiler facades in their own memory
budget.

## Route boundary

| Dimension | Package contract |
| --- | --- |
| Compiler host | Emscripten-generated WebAssembly modules, hosted by JavaScript |
| Compiler interface | The existing `util/ack` driver, its argument processing, and its descriptors |
| Source languages | C, Pascal, Modula-2, BASIC-EM, Fortran 77, Occam 1 and Algol 68S within advertised target profiles |
| Targets | The installed package advertises its subset of the [source catalog](../wasm/targets.json). CP/M is the default. |
| Optimization | Default/`-O0` and `-O1`; higher optimization levels require separate qualification |
| Target libraries | Native-built, ABI-specific startup objects, archives, headers and historical language images from the same source tree |
| Application output | The selected platform's existing executable, firmware or EM image format |
| Browser execution model | A dedicated worker owns the compilation request and all its stage instances |
| Execution oracle | Independent expected values/output through recorded CPU, OS or interpreter runners; unavailable execution is explicitly marked as link/byte-comparison only |

The compiler's Wasm memory model and the target program's ABI are different.
Making compiler host pointers 32 bits does not make CP/M pointers 32 bits.
The existing `plat/cpm/descr` supplies the target sizes and link layout. The
fixed-fixture qualification exercises integer/control-flow/string/console
programs; CP/M floating-point support is not inferred from the compiler accepting a
floating constant.

Compiler hosting and CP/M application execution use separate APIs and workers.
The full and compact EM interpreters have separate host gates. A Wasm
application-output backend and new MCU targets remain separate roadmap lanes
with different runtime and ABI requirements.

## Why Emscripten and separate stage instances

ACK already separates compilation into programs and exchanges their results
through files. The only process-launch abstraction needed for the selected
driver chain is `sys_system()` in
[`modules/src/system/syssystem.c`](../modules/src/system/syssystem.c), called
from [`util/ack/run.c`](../util/ack/run.c). The native implementation launches
an external program. The Wasm implementation can dispatch the same program
name and argument vector to a registered JavaScript module.

Emscripten supplies the filesystem and C library adaptation needed by these
existing programs, as well as a JavaScript embedding surface. Starting with
the same modules in Node and a browser worker makes the host comparison
direct. A WASI-only pilot would still require a browser-side filesystem,
process-dispatch convention, and worker integration; it is a possible later
host adapter, rather than a requirement for this first route.

Each invocation creates a **fresh instance of its compiler stage**. Existing
frontends, optimizers, assembler, and linker contain process-lifetime globals,
static allocators, stdio state, and calls to `exit()`. Their native process
boundary resets that state. A single combined binary that renames every
`main()` would also require resolving global-symbol collisions, resetting all
that state, and converting error/exit paths. Fresh instances preserve the
existing isolation model. The worker loads each stage's JavaScript and Wasm
bytes once for the request, then uses those bytes to initialize a fresh stage
instance whenever the driver invokes it.

The wrapper loads stage code before entering the driver. For the pinned
Emscripten SDK, a supplied `wasmBinary`, `WASM_ASYNC_COMPILATION=0`, and the
`web,worker` environment initialize the supplied Module object synchronously,
even though the ES-module factory itself returns a Promise. The adapter
requires `onRuntimeInitialized` to have fired before using that object; it
fails if initialization becomes asynchronous. It does not cache precompiled
`WebAssembly.Module` objects or use the SDK's asynchronous `instantiateWasm`
hook. Node uses the same host adapter and supplied bytes.

This preserves ordinary synchronous C control flow without adding an
asynchronous suspension boundary to the compiler. Worker termination supplies
cancellation even if a stage stops yielding to JavaScript. The UI thread owns
the deadline and can terminate the worker.

The JavaScript adapter **does not select stages, recreate per-stage command
lines, or decide link order**. `ack` and its existing descriptions retain
those responsibilities. The adapter only provides process-like isolation,
registered executable lookup, virtual files, standard streams, and a
POSIX-style wait status. Native builds continue using the native launcher.

## Stage map

The driver interprets [`lib/descr/fe`](../lib/descr/fe) and
[`plat/cpm/descr`](../plat/cpm/descr). Its normal C chain is:

| Role | Installed executable | Source/build definition | Data and stream behavior |
| --- | --- | --- | --- |
| Driver | `bin/ack` | `util/ack/` | Reads descriptions, maps flags, chooses stages, and owns temporary-file cleanup |
| C preprocessor | `lib/ack/cpp.ansi` | `lang/cem/cpp.ansi/` | Reads source and includes; writes preprocessed bytes to redirected stdout |
| C frontend | `lib/ack/em_cemcom.ansi` | `lang/cem/cemcom.ansi/` | Reads the preprocessed file; writes compact EM to its output path |
| EM peephole optimizer | `lib/ack/em_opt` | `util/opt/` | Reads compact EM; writes the next intermediate file through stdout |
| 8080 code generator | `lib/ack/cpm/ncg` | `mach/proto/ncg/`, `mach/i80/ncg/` | Reads EM; writes target assembly through stdout |
| Optional assembly optimizer | `lib/ack/cpm/top` | `mach/proto/top/`, `mach/i80/top/` | Reads stdin and writes stdout when selected by the driver |
| 8080 assembler | `lib/ack/cpm/as` | `mach/proto/as/`, `mach/i80/as/` | Reads assembly; writes ACK object format, with private temporary storage |
| Linker | `lib/ack/em_led` | `util/led/` | Reads user objects and CP/M startup/runtime archives; writes linked ACK output |
| Image converter | `bin/aslod` | `util/amisc/aslod.c` | Converts linked ACK output to the CP/M memory image |

The additional frontends are `lib/ack/em_pc` (Pascal), `lib/ack/em_m2`
(Modula-2), and `lib/ack/em_bem` (ACK BASIC). They enter the same EM optimizer,
8080 backend, linker and image-converter route. The package also contains
`pascal.o`, `modula2.o`, `libpascal.a`, `libmodula2.a`, `libbasic.a`, and
Modula-2 definition modules. These are built by the existing native recipes.

The target libraries are target data, not Wasm host libraries. In particular,
the driver keeps the startup and archive ordering specified by the platform
description: `boot.o`, `c-ansi.o`, and the required `libc`, `libem`, `libsys`,
and `libend` archives. Packaging their object/member bytes avoids building
target runtimes in the browser. Archive timestamps, owner/group identifiers,
and modes are normalized for packaging; member contents and offsets are
preserved, and the bundled archive bytes have their own recorded hashes.

Higher optimization levels select `em_ego`, whose own launcher starts more
compiler programs through `sys_system()`. That extra stage tree is outside
this package. Unsupported options must fail explicitly rather than silently
fall back to a different compilation mode or a native service.

## Filesystem and host assumptions

| Assumption in the native chain | Wasm host treatment |
| --- | --- |
| Child program invocation | Exact registered stage lookup; fresh module instance and wait-status conversion |
| Installed descriptions, headers, and target archives | A fixed virtual installation directory populated from the package |
| Source files and relative includes | A request-local work directory; explicit file bytes supplied by the caller |
| Intermediate files | A request-local virtual temporary directory, with normal ACK cleanup |
| Shared files between processes | Emscripten PROXYFS mounts from each stage into the driver's filesystem |
| Redirected file descriptors | Byte-oriented forwarding of stdin/stdout/stderr, including driver redirections |
| `exit()` and fatal diagnostics | Stage status and diagnostic collection; failed requests never return a successful executable |
| Signals and stuck compilation | Worker termination and request deadline; no dependence on native process signals |
| `long`, pointer widths, and byte order | Wasm32 host; target formats stay controlled by ACK's existing explicit serialization and target descriptions |
| Runtime date/time macros | Existing preprocessor behavior; excluded from deterministic byte-comparison fixtures |

Binary standard output must not pass through a text-line callback: compact EM
contains arbitrary bytes. `util/ack/run.c` redirects descriptor 0 or 1 before
invoking `sys_system()` and restores them afterward. The stage bridge must
therefore forward to the currently active parent descriptors, including their
file positions, rather than treat every child stdout as a console message.

Emscripten 4.0.23's PROXYFS does not supply a descriptor-duplication hook.
The adapter supplies one using the parent filesystem's `dupStream()`.
This matters when an optimizer calls `freopen()`: closing the original
descriptor must not close its duplicate, and both must retain native-style
shared file-position behavior. Without the hook, the optimizer's reopened
input can lose its backing descriptor.

The assembler and linker use seekable temporary streams. In particular,
`sys_tmpfile()` creates, unlinks, and continues using an open temporary file.
The mounted filesystem must preserve that behavior. The driver and stages
must agree on installation, work, and temporary paths while retaining separate
stdio and C runtime state.

No host filesystem mount is required for compilation. An application supplies
the source files and receives result bytes. The Node entry point may read and
write files on behalf of its caller, but that is separate from the compiler's
virtual filesystem.

## Build separation and provenance

The build requires the native ACK dependencies described in the
[Linux build guide](WORKFLOWS.md#build-on-linux), Node for the hosted regression,
and the pinned **Emscripten 4.0.23** toolchain. The build checks its version
and compiler source revision. The package records these identifiers
separately:

| Toolchain identity | Pin |
| --- | --- |
| SDK version | `4.0.23` |
| Emscripten compiler source revision | `7a5d93b50f6a3a35e85a0d2fc9e667b8498e6aed` |
| Expected emsdk release archive identifier | `aaa43392544d695232b70eda706d751f18980c2a` |
| emsdk checkout used by the workflow | `7e1b0f258bba6269d03a505fb448f9eb91aa31ab` |

Activate that SDK before building, or name its `emcc` explicitly:

```sh
python3 scripts/build-wasm.py --jobs 4 --emcc /path/to/emsdk/upstream/emscripten/emcc
```

Set `HOSTCC="ccache clang"` or `HOSTCC="sccache clang"` to cache the native
stage compilation. The Wasm build replaces that launcher and compiler with
the pinned `emcc` while keeping the compiler flags and linker inputs.

The default package directory is `.obj/wasm/package`; `--output` chooses
another directory below `.obj` or outside the source checkout. Other output
directories inside the checkout are rejected so generated package files cannot
enter the source-identity inventory. Native generator/reference outputs live in
`.obj/wasm/native`, with temporary build files in `.obj/wasm/tmp`. These are
generated files, not tracked replacements for compiler sources. Serve the
package directory from the application's static-resource origin and import
its `ack.mjs`; the package includes the worker, stage modules, manifest, and
virtual installation data required by the adapter.

The build also creates `ack-wasm-cpm.zip` beside the package directory
(`.obj/wasm/ack-wasm-cpm.zip` by default). Its entries are sorted and have
fixed timestamps and modes; the build receipt records the archive's hash.
Extract the archive into the application's asset directory before importing
`ack.mjs`. ZIP normalization makes the archive container deterministic for
identical package bytes; it does not establish that a fresh compiler build
will reproduce those bytes.

ACK's build already distinguishes native generator programs from compiler
stage programs, but some generator dependencies are shared with compiler
libraries. Replacing `CC` globally with `emcc` is insufficient: generators
must execute on the build host, and target runtime archives must be compiled
for CP/M.

The build records three explicit identities:

1. The native build that produces generated parser/backend sources, the
   reference compiler, and CP/M target data.
2. The Emscripten build of the selected compiler stages, reusing the same
   generated source and compiler build definitions.
3. The packaged JavaScript/Wasm modules and virtual installation data used by
   Node or a browser worker.

The Wasm build follows the selected executables' object and library dependency
closures from ACK's generated native build recipes, reusing their generated
sources and include paths. This avoids maintaining a second source list for
each compiler stage. The native recipes still produce and run native parser
and code-generator generators before those stage sources are cross-compiled.

The package record must identify source revision and dirty state, source-tree
hash, Emscripten version, commands/options, every included file hash, and the
native target-data identity. Wasm module and archive hashes must refer to
downloaded or extracted bytes when making a distribution claim. Building
twice and comparing bytes is a separate reproducibility gate; one successful
build alone does not establish reproducible binaries.

### Qualify a branch package

From a pushed branch, run the source-addressed package workflow in
artifact-only mode:

```sh
gh workflow run brickwright-wasm-release.yml --ref "$(git branch --show-current)" \
  -f "qualification_revision=$(git rev-parse HEAD)"
```

The job checks that its checkout matches the supplied full commit SHA before
building. Download the `brickwright-ack-wasm` artifact from the resulting run
for its archives, manifests, checksums and qualification receipts.

## Regression oracle and promotion gate

Check the SDK version parser, CP/M file-operation regressions and both EM
optimizers' ordinary/library binary output, then run the native/Node/Chromium
API gate after building:

```sh
python3 tests/wasm/build.py
python3 scripts/test-cpm-files.py
python3 scripts/test-em-opt-binary.py --staging .obj/wasm/native/staging
python3 scripts/test-wasm.py --browser
```

To qualify the delivered ZIP independently of its build directory:

```sh
python3 -m zipfile -e .obj/wasm/ack-wasm-cpm.zip .obj/wasm/extracted
python3 scripts/test-wasm.py --package .obj/wasm/extracted \
    --output .obj/wasm/extracted-check --browser
```

The API browser gate uses Python Playwright and its installed Chromium. The
workflow pins `playwright==1.58.0`; install all required editor engines with
`python3 -m playwright install chromium firefox webkit`.
`--chromium /path/to/chromium` selects a local Chromium explicitly. Omitting
`--browser` runs the Node and native checks and records the browser as
**not run**.

After a successful API qualification, run the narrower application gate for
each browser engine against the same extracted package and reference receipt:

```sh
for browser in chromium firefox webkit; do
    python3 scripts/test-wasm-embedding.py \
        --package .obj/wasm/extracted --browser "$browser" \
        --cases .obj/wasm/extracted-check/cases.json \
        --oracle-report .obj/wasm/extracted-check/qualification.json \
        --output ".obj/wasm/embedding/$browser"
done
```

For a package tested in the default `.obj/wasm/check` directory, omit the
`--cases` and `--oracle-report` overrides. The editor harness lives in
`tests/wasm/embedding.html` and `embedding.mjs`; those test application files
are separate from the distributable compiler ZIP.

The default receipt directory is `.obj/wasm/check`, with
`qualification.json`, native command/execution records, engine results,
fixture/output hashes, and retained artifacts. Preflight checks require the
package's source identity, complete package inventory, native compiler
installation, and emulator hashes to match the tested inputs. They are checked
again after execution, together with the generated fixture JSON and every
retained executable's size and hash. Stale packages or modified inputs cannot
inherit a passing receipt from an earlier build.

The primary comparison is the **same native ACK revision and target data**
against the Wasm-hosted ACK driver. Fixed fixtures cover console output,
integer arithmetic/control flow, strings, multiple C translation units and
source/header filename identity, Pascal nested procedures and sets, Modula-2
recursion and separate modules, and ACK BASIC integer loops, GOSUB and
syntax/EOF handling. The expanded six-language CP/M suite adds Fortran and
Occam: eighteen fixtures run at `-O0` and `-O1`, with one changed-source C cell,
requiring 37 native, 37 Node and 37 Chromium cells. Earlier 29-cell and 27-cell
receipts retain their original four-language scope. For each CP/M cell:

1. Compile and link with native ACK; retain command, status, diagnostics, and
   executable hash.
2. Compile and link the same file bytes with the Wasm package in Node; compare
   its complete executable bytes with native output.
3. Run both artifacts in the recorded native CP/M emulator under a deadline;
   require the expected exit status and exact expected output.
4. Compile with the same package in a headless browser worker and compare the
   returned executable bytes with the independently checked native output.
   Execute this browser-produced artifact in the native CP/M runner with the
   same deadline, expected exit status, and exact expected-output check.

The six-language CP/M suite requires 111 output-checked executions and 74
hosted/native byte comparisons, plus 77 API/lifecycle controls in each of Node
and Chromium. The separate public CP/M runner gate executes all 37 artifacts
and 64 independent controls in Node and all three desktop engines. Editor
embedding and cold-offline checks use single-source examples from all six
languages, with recovery/reload repeats and exact downloaded-byte comparisons.
The offline gate also executes those programs with the HTTP origin stopped.
Each engine records its own results; one engine's pass does not qualify another.

The wider target suite selects two independent fixtures at both optimization
levels for each of the 153 advertised pairs, requiring 612 native/hosted
comparisons per JavaScript host. It runs in Node, Chromium, Firefox and WebKit.

Each linked EM or Linux ELF32 output has a `linkedImage` result in the target
matrix receipt. EM22, EM24, EM44 and EMVM outputs must have a complete version-3
header with the expected word/pointer pair and zero unresolved references.
Linux outputs must have the expected ELF32 machine, byte order and executable
header. The check runs separately on native and hosted output before guest
execution, so matching bytes from both compilers still fail if their headers
claim the wrong target. Other image formats retain their existing byte
comparisons and runner checks.
Target execution is required where a recorded runner supports the profile;
other cells retain compile/link and byte-comparison scope. The target editor
has its own actual-download gate. These are required gates for the candidate;
completed results and exact package identities are recorded in the
[completion report](WASM-COMPLETION-2026-12-01.md).

For `msdos86`, the matrix accepts an explicit `--dosbox /path/to/dosbox-x`
execution dependency. It builds the existing native ACK DOS launcher, places
each emitted `.COM` in a fresh directory, and requires exact guest termination
bytes `00 00`, expected stdout (CRLF-to-LF only), and empty stderr. Host
emulator success alone does not qualify the DOS program. Supplying the option
makes every selected DOS86 execution mandatory; unsupported targets retain
their existing exclusions. The pinned external dependency receipt can be
supplied with `--dos-dependency-receipt`. Ordinary WASM CI sources the fetched
dependency environment separately for the matrix and retains all guest files.
See the [DOS86 continuation](WASM-DOS-MATRIX-2026-12-03.md) for source-bound
results and limits. DOS artifacts execute in native DOSBox. The editor
offers the corresponding download for DOS targets.

The [DOS386 continuation](WASM-DOS386-MATRIX-2026-12-03.md) extends this same
adapter when `--cwsdpmi /path/to/CWSDPMI.EXE` is supplied together with
`--dosbox`. The matrix then requires every selected `msdos386` cell to execute.
It builds the real-mode launcher with `-DTARGET386=1`, copies the emitted bytes
as `TEST.EXE`, and records the separate CWSDPMI identity and startup evidence.
The startup must pass the installer status check and an independent 32-bit
DPMI probe before the guest launcher runs. The ordinary full CI matrix requests both DOS targets; supplying `--dosbox`
alone preserves the DOS86-only execution scope. DOSBox-X and CWSDPMI remain
external test dependencies. Source `51c3e61b` passes all 52 DOS86/DOS386 cells
and the full native/Node/three-browser matrix: 460 checked executions and 132
explicit exclusions per host. The continuation records exact package/source
identities, independent raw-byte audits and delivery status.

Byte identity is appropriate for these fixed fixtures. `__FILE__` expands
the provided source path, while `__DATE__` and `__TIME__` depend on the
preprocessor's host clock. Fixtures that depend on those values need a
controlled path/time policy or an explained comparison boundary. Debug
metadata and transient intermediate filenames are also not interchangeable
with the final executable's identity.

Host-integration controls must also cover a malformed source, a missing
include, a link failure, unsupported options/targets, repeated compilations,
and cancellation followed by a fresh successful request. A multi-source
fixture exercises a second invocation of the frontend in one driver run,
which is necessary to detect accidental reuse of process-lifetime state.
The browser test records actual worker creation, requires the packaged worker
URL, and observes a main-thread timer while the suite runs. A Node pass alone
cannot satisfy the browser gate. The browser harness serves static package
assets locally and rejects external requests. Disconnected startup and offline
cache behavior use the separate [offline gate](WASM-OFFLINE-2026-11-30.md).

Evidence must preserve the selected fixture and package hashes, compiler source
identity, Node/browser/runner versions, timeouts, expected and actual output,
and separate accepted/object/linked/executed/checked outcomes. A failed or
omitted cell stays visible. The historical C pilot qualifications apply only
to their C/CP/M cells and browser versions. The
[four-language continuation](WASM-LANGUAGES-2026-11-30.md) records the newer
fixture matrix and separate editor-engine results. Neither establishes
language-wide conformance, support for every browser, or offline startup.

## Qualification history

The [historical qualification report](WASM-2026-11-30.md) preserves the original
local `939e81fc9` results, the intermediate `b77ff7ce` Wasm pass and Windows archive
failure, the complete `603b3f41` workflow matrix, and the integrated
`e5bc9361` Wasm package evidence separately. The original two-build
repeatability check reused the same native generated sources and runtime
staging; it does not establish fresh-native or cross-host reproducibility
for the current package.

## Historical C pilot package

The preceding C-only package was built from PR #36's integrated source
[`e5bc9361`](https://github.com/CrispStrobe/ack/commit/e5bc93612715136cf468a62a9aa6f9636b0ef435).
Node 22.16.0 and Chromium 145.0.7632.6 produce 14 hosted artifacts identical
to their native references. All 21 native and hosted programs pass the
expected-output CP/M runner gate, and both JavaScript hosts pass 28 API controls.

The delivered inner `ack-wasm-cpm.zip` is **600,050 bytes**, with SHA-256
`eeb7b5bf64e4654b854a2cfa43b20713d7702bf600b9fdb0c097c08c0d8712cc`.
It contains 29 package files totaling 1,965,982 bytes and bundles
38 files in the virtual target installation.
The [qualification receipt](audit/2026-11-30/wasm/remote-ci/wasm-qualification.json)
and [download verification](audit/2026-11-30/wasm/remote-ci/artifact-verification.json)
bind that historical package to its tested source and files.

The preceding `603b3f41` implementation passed all seven required workflow
runs and ten active jobs. Those native results retain that source boundary;
the integrated package has its own Wasm qualification. The
[qualification report](WASM-2026-11-30.md) records the complete delivery gates,
engine and runner identities, and earlier checkpoints.

For the historical C-only distribution, open the qualified
[Wasm workflow run](https://github.com/CrispStrobe/ack/actions/runs/46418533000)
and download
`ack-wasm-c-cpm-e5bc93612715136cf468a62a9aa6f9636b0ef435` from its Artifacts
section. GitHub Actions supplies an outer ZIP containing the compiler
distribution and qualification records. Extract that outer ZIP first, then
extract its inner `wasm/ack-wasm-cpm.zip` into an application asset directory.
The outer GitHub artifact ZIP and inner compiler ZIP have different hashes.
The historical inner ZIP identity is given above; the continuation report
records the new distribution's independently verified identity.

## Licensing and upstream references

The ACK source and target runtime materials retain the repository's
[`Copyright`](../Copyright) notice. Distributing the compiled package must
include that notice and any applicable component notices, along with an
identifiable source revision. The generated package includes
`ACK-Copyright.txt`, `Emscripten-LICENSE.txt`, `musl-COPYRIGHT.txt`, and the
compiler-rt, libcxxabi, libunwind, and original public-domain 8080 core notices
from the source/toolchain inputs,
and records their hashes. A CP/M system disk is
not needed to run the selected repository emulator test route.

The host design uses Emscripten's documented
[modularized output](https://emscripten.org/docs/compiling/Modularized-Output.html),
[filesystem and PROXYFS interfaces](https://emscripten.org/docs/api_reference/Filesystem-API.html#proxyfs),
and [compiler settings](https://emscripten.org/docs/tools_reference/settings_reference.html).
Wasm indirect calls also require matching function-pointer types; see
[Emscripten's portability guidance](https://emscripten.org/docs/porting/guidelines/function_pointer_issues.html).
These references explain the host mechanisms. The repository's own measured
regressions are the evidence for this ACK package.
