# Standalone full EM runner

Use these packages to execute a **linked EM load image** when the compiler lives
elsewhere. All packages contain the full checked interpreter built from `util/int`.
The common package profile covers EM22 (two-byte words and pointers) and EM44
(four-byte words and pointers). Native packages target Linux x86-64, macOS arm64
and Windows x64.
The portable package exposes the existing worker API to Node and browsers.

The [source-addressed prerelease](https://github.com/CrispStrobe/ack/releases/tag/ack-em-runner-dcb0fde6cc1b08dd873a225af87e9e2d07e981f0)
includes the Linux x86-64 archive and the Wasm ZIP from the same commit.
Verify both archives and their adjacent manifests with the release's
`SHA256SUMS` before extracting them. To derive a macOS arm64 package,
use the [matching native SDK](#produce-packages-from-an-sdk). The separate
[Windows workflow artifact](#package-the-windows-x64-runner) contains a
standalone interpreter. It expires with the Actions retention period.

| Contract | Native | Wasm |
| --- | --- | --- |
| Entry point | `ack-em-runner/bin/em_int` (Windows adds `.exe`) | `createEmRunner()` from `em.mjs` |
| Version metadata | `RUNNER.json` | `manifest.json` |
| Runtime / API / profile versions | 1 / 1 / 1 | 1 / 1 / 1 |
| Linked image version | 3 | 3 |
| Console, arguments and files | Process streams, guest arguments after the image, working directory | Buffered streams, `args` array, flat in-memory `files` per run |
| Guest exit | Process exit status | `result.exitCode` |
| Instruction budget | `-nN` before the image | Positive integer `instructionLimit` on the request |
| Budget exhaustion | SIGXCPU on POSIX or a [Windows stop status](#run-a-windows-console-session), with the executed count and next EM byte offset | `INSTRUCTION_LIMIT` rejection. The qualified build supplies `instructionsExecuted` and `nextPC`. |

The manifest identifies the core source and the parent SDK or Windows
build independently of the interface versions. EM24 remains available on
its existing native routes.
The public Wasm API refuses EM24. The compact interpreter for constrained boards
has its own contract.

The Wasm worker and [pinned native Node adapter](#pin-a-native-runner-in-node)
check the declared standalone runtime, API, profile and image versions and
requested model before loading interpreter assets. An incompatible
declaration returns `UNSUPPORTED_RUNNER_PROFILE`. Full SDK packages can use
their existing interpreter stage without a standalone profile declaration.
Consumers that pin a package can pass its lowercase manifest SHA-256 as
`createEmRunner({expectedManifestSha256})`. A changed manifest returns
`PACKAGE_MISMATCH` before interpreter assets load. The expected digest must
come from the consumer's verified package metadata.

The Wasm worker enforces a limit of 128 regular guest files plus the
interpreter's diagnostic file, and 5 MiB of combined logical file contents.
It checks creation and growth before allocation and stops the run with
`FILE_LIMIT` when either limit is exceeded. Unlinked files retain their
storage allocation until their last descriptor closes. The read-only load
image is outside the file budget, and console output has its own budget.
The worker checks the flat working directory again before returning files.

Linux and Windows native callers can opt in with `em_int --file-limits program.out`.
Run it in a fresh, private directory containing only the load image and
regular guest files. Provide the console streams outside that directory.
The option applies the same 128-file and 5 MiB logical guest storage limits
before creation and growth, including sparse writes and open unlinked files.
Linux also accepts a load image outside the working directory.
Windows requires `program.out` in the working directory and pipes or
character devices for all three standard streams. File quota stops carry
`FILE_LIMIT` or `FILE_PATH` on stderr. Linux signals SIGXCPU. Windows
returns 125 by default and 0x207d with `--stop-status`.
Interpreter diagnostics go to the process streams or are discarded in
this mode. The monitor permits the bounded file and console
operations and refuses other host services with ENOSYS. Ordinary native
invocations retain their existing monitor and diagnostic behavior.

At an EM22 or EM44 source stop, use `lineStop.arguments: {offset, length, extent}`
in Wasm or `-Aoffset:length:extent` in the native interpreter. The offset
is relative to the Actual Base and the length is at most 64 bytes. The
interpreter checks the supplied extent against the direct caller's immediate
stack cleanup and keeps the read inside its live argument area. An unverified
window returns `lineStop.arguments.hex: null` in Wasm or `hex unavailable`
in native diagnostics. Undefined or protected bytes inside a verified window
appear as `??`.

All three fields count bytes. For the [Pascal fixture](../tests/wasm/pascal/parameters.p),
`-B10:parameters.p -A0:6:8` reads the three EM22 value parameters of
`top`. In `inner`, use `-B6:parameters.p -A2:6:10` to skip the hidden
static link. Double the offsets, sizes and extents for EM44. Older Wasm
interpreters lack the EM22 argument query. The worker reports
`UNSUPPORTED_OPTION` for that combination before starting the guest.

A source step replays the linked image in a fresh execution. On POSIX, the
native interpreter signals `SIGXCPU` for both a line stop and instruction
budget exhaustion. Its `line stop:` and `instruction limit of` diagnostics
identify which event occurred. A requested source stop can use the last
permitted instruction. A budget one instruction shorter stops execution
before that line event. The [Pascal replay gate](../tests/wasm/pascal-debug.mjs)
checks both boundaries and compares native and Wasm breakpoint, step-in,
step-over and step-out locations, frame addresses and instruction counts.

The full SDK's [Pascal replay helper](WASM.md#replay-pascal-source-stops-with-a-build-bound-map)
can cancel a paused session while keeping the runner available for a new
one. The standalone runner exposes per-run cancellation through the
`signal` option. Use `dispose()` only when finished with the runner.

### Replay Pascal with a native interpreter

For trusted, single-process EM22 or EM44 images on POSIX or Windows, Node
can run the [native adapter](../examples/brickwright/native-em-runner.mjs)
from this checkout. Use a current `em_int` with line stops, argument
inspection and fixed clock support. The adapter starts a new process in
a private temporary directory for each operation. **Use only trusted
programs.** By default the guest retains host filesystem access, the
adapter rejects nonempty input file maps and it discards files left in
the temporary directory. Linux and Windows callers can
[enable bounded file access](#use-guest-files-on-linux-and-windows).

From the checkout root, use the compile request, artifact and map from
the [Pascal example](WASM.md#replay-pascal-source-stops-with-a-build-bound-map).
Include `debugSymbols` from that same build when inspecting named values.

```js
import {createNativeEmRunner} from './examples/brickwright/native-em-runner.mjs';
import {openPascalDebugReplay} from './examples/brickwright/pascal-debug-map.mjs';

const runner = createNativeEmRunner(process.env.ACKDIR + '/lib/ack/em_int');
try {
  const replay = await openPascalDebugReplay({
    runner, request, artifact, map, instructionLimit: 100000, clockMs: 0
  });
  const result = await replay.run({breakpoints: [replay.spans.entry]});
  console.log(result.lineStop);
  replay.cancel();
} finally {
  runner.dispose();
}
```

Cancelling a pause invalidates that replay. To restart, open a fresh
replay on the same runner before disposing it. When cancelling an active
operation, await its rejection before starting another run. The adapter
closes its pipe ends on cancellation or deadline expiry. It waits for the
child to be reaped and removes the temporary directory before accepting new
work.

Both adapters use `normalizeEmRequest` from `wasm/em.mjs` to validate and
copy the image, input, arguments and stop options. The native adapter
uses finite stdin followed by EOF and counts stdout and stderr together.
It reserves up to 2 KiB for native stop diagnostics and removes those
diagnostics from the guest streams only on `SIGXCPU` or a confirmed
Windows stop. It supports a wall deadline through `timeoutMs` and an
independent EM instruction budget.

### Run a Windows console session

Pass the path to a current UCRT64 build of `em_int.exe` to
`createNativeEmRunner`. The Windows adapter requests `--stop-status`
when running an image. This keeps guest output intact even if it ends
with the exact text of an interpreter diagnostic.

| Windows process status with `--stop-status` | Node result |
| --- | --- |
| `0x1000` through `0x10ff` | Low eight bits of the exit status, as on POSIX |
| `0x207d` with the matching file diagnostic and file limits enabled | `FILE_LIMIT` or `FILE_PATH` |
| `0x2098` with the matching instruction diagnostic | `INSTRUCTION_LIMIT` with the executed count and next PC |
| `0x2099` with the matching source diagnostic | `lineStop` with `exitCode: null` |

A previous interpreter that rejects the option cannot produce a tagged
guest result. Running the interpreter directly without the option keeps
its original exit codes. The Windows adapter supports trusted console
programs and optional guest files from a source build or a
[manifest-pinned archive](#pin-a-native-runner-in-node).

Run the [console tests](../tests/external-em/native-stops.mjs) from the
checkout root with Node and an interpreter built for the host.

```sh
node tests/external-em/native-stops.mjs .obj/staging/lib/ack/em_int.exe
```

To compare the [native and Wasm sessions](audit/2026-12-27/native-replay.json),
point `ACK_WASM_DIR` at an extracted SDK containing the cancellable replay
helper. The test compiles Pascal with that SDK and runs the linked images
through both interpreters. On Linux it also checks [file limits and recovery](audit/2026-12-27/linux-replay.json)
with an EM44 C program in both runners.

```sh
node tests/external-em/native-replay.mjs "$ACK_WASM_DIR" "$ACKDIR/lib/ack/em_int"
```

### Qualify the Windows monitor

The Windows port targets single-process EM22 and EM44 programs. The
monitor uses binary pipes and returns CPU time in 100 ticks per second.
`fork` returns `EINVAL` and `wait` returns `ECHILD`. It returns
`EINVAL` for descriptor status flag requests and `ENOTTY` for
recognized terminal requests.

Use an ACK installation with both EM libraries to build
[monitor-host.c](../tests/external-em/monitor-host.c). The replay script
checks both images against the [audited hashes](audit/2026-12-28/windows-monitor-calls.json)
before dispatch and again before execution.

```sh
python3 tests/external-em/monitor.py --prepare "$ACKDIR" > inputs.json
gh workflow run win32-runtime-check.yml --json < inputs.json
```

With both images supplied, the [workflow](../.github/workflows/win32-runtime-check.yml)
builds the UCRT64 interpreter and checks binary files, EOF, invalid
descriptors and terminal errors. It then [packages and relocates the runner](#package-the-windows-x64-runner)
and checks the extracted files. Dispatching without inputs selects the
separate Win32 target tests.

To replay the images locally from a Windows shell with input redirection,
run `python3 tests/external-em/monitor.py --runner PATH/TO/em_int.exe < inputs.json`.
For each image, the script runs `em_int.exe -T123456 IMAGE windows` and
checks binary pipe data, EOF, a closed descriptor error, a fixed wall clock,
CPU time fields and the process errors above. The guest must print
`monitor controls passed` and exit 0. With `-T124456` it must exit 1 silently.

<a id="use-guest-files-on-linux"></a>

### Use guest files on Linux and Windows

To check a current build, run `em_int --file-limits` with no other
arguments. It exits with status 0 and prints `ack-em-file-limits 1 128 5242880`.
The numbers give the protocol version, maximum file count and total bytes.
The query opens no image, even if `e.out` exists.

Enable file transport when creating the Node runner. Pass a linked EM22
or EM44 image as `artifact`.

```js
import {createNativeEmRunner} from './examples/brickwright/native-em-runner.mjs';

const binary = process.platform === 'win32' ? 'em_int.exe' : 'em_int';
const runner = createNativeEmRunner(process.env.ACKDIR + '/lib/ack/' + binary, {fileLimits: true});
try {
  const files = {'input.bin': Uint8Array.of(0, 255, 65)};
  const result = await runner.run({artifact, files});
  for (const [name, data] of Object.entries(result.files)) {
    console.log(name, data.byteLength);
  }
} finally {
  runner.dispose();
}
```

Before writing the image or input files, each call runs the query in an
empty directory with no guest input. The query shares the call's
deadline and cancellation signal. The adapter accepts the exact version
and limits above. On Linux it also recognizes the original
quota implementation's specific missing-image diagnostic. An
unknown flag or incompatible reply raises `UNSUPPORTED_OPTION` before
the guest starts. The adapter keeps the query's output separate from
guest stdout and stderr.

Each call copies up to 128 files totaling at most 1 MiB. Use flat names
matching `[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}`. The native runner reserves
`program.out`, `int.mess` and `int.core`. The interpreter enforces the
128-file and 5 MiB limits during execution. A successful call returns
the regular files still present, including unchanged inputs, as byte
arrays in `result.files`. The next call starts with only its own inputs.

On Windows use consistent filename casing. The adapter rejects duplicate
names that differ only by case, trailing dots and DOS device names such
as `NUL.txt` before staging any input. The interpreter protects the image
and diagnostics, rejects links and directories, and accounts for an
unlinked file until its last descriptor closes. The interpreter must
have exclusive use of its working directory throughout the run.

Oversized inputs fail with `INPUT_LIMIT`. During execution, excess storage
or file count raises `FILE_LIMIT` and a prohibited path raises `FILE_PATH`.
Requesting file limits on another host raises `UNSUPPORTED_OPTION` at
construction. These limits do not sandbox untrusted programs.

Run [quota and recovery tests](../tests/external-em/native-quotas.mjs)
with `node tests/external-em/native-quotas.mjs PATH/TO/em_int`. Use
`em_int.exe` on Windows. The tests exercise both EM models, including
sparse writes, append after seek, descriptor aliases and storage reuse.

On Linux, run the [negotiation checks](../tests/external-em/native-file-limits.mjs)
with `node tests/external-em/native-file-limits.mjs`. Optionally append
the path to an interpreter from before quota support to verify refusal.
Use the [replay comparison](#replay-pascal-with-a-native-interpreter) to
exercise a quota-capable interpreter against the Wasm worker.

### Inspect session capabilities

The full Node and Wasm adapters expose a frozen `runner.sessionCapabilities`
object. Check `version === 1` before using its fields. Older adapters may
omit the object. Reading it does not start a child process or a worker.

| Field | Version 1 behavior |
| --- | --- |
| `deadline` | `wall-clock`. `timeoutMs` limits a run independently of its instruction budget. |
| `stdin` | `buffered-eof`. The interpreter receives the request's bytes followed by EOF. |
| `stdout` | `stream-and-buffer`. `onStdout` receives guest bytes during the run, and the result includes the collected bytes. |
| `stderr` | `buffered`. Read it from the result or from errors that carry guest output. |
| `files` | `bounded` in Wasm, `disabled` by default in native Node, or `linux-quota-probe` / `windows-quota-probe` when the native runner checks interpreter quota support before the guest starts. |
| `clock` | `interpreter-dependent`. Fixed clock support depends on the loaded interpreter. The adapter descriptor alone cannot establish that the package supports `clockMs`. |

When the adapter provides `probeClock(model, options)`, call it to decide
whether to offer clock control. The model must be `em22` or `em44`.
The probe uses the runner's package verification, deadline and cancellation
and returns a boolean. It does not open a load image or start the guest.
Use the adapter and worker modules from the same package.

For a native process with an open stdin pipe, the console fixture waits
after printing `ready`. The qualification harness leaves that pipe open,
enforces a deadline and reaps the process, then checks fresh runs with a
binary byte and with EOF. The Node and Chromium workers exercise the same
image: they time out a guest that spins and return promptly when the
supplied input runs out.

```sh
python3 tests/wasm/standalone_em_runner.py --parent "$SDK_ZIP" \
  --archive "$WASM_RUNNER_ZIP" --native-interpreter "$ACKDIR/lib/ack/em_int" \
  --host node --host chromium --output results
```

Set `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` to an installed Chromium binary
when using a shared browser store.

### Fixed guest wall clock

Pass `-T<milliseconds>` to the native interpreter or `clockMs` to a
native Node or Wasm runner to give the guest a fixed UTC instant. Both accept whole Unix
milliseconds from 0 through 2147483647999. The guest's `ftime` and `time`
return that instant on every call, with UTC timezone fields in `ftime`.
Omit the option for host wall time. CPU accounting, file timestamps and
host deadlines continue to use their existing clocks. The adapters reject
`clockMs` with `UNSUPPORTED_OPTION` before guest startup when the loaded
interpreter lacks support.

```js
if (await runner.probeClock('em44', {timeoutMs: 10000, signal})) {
  const result = await runner.run({artifact, clockMs: 0}, {signal});
  console.log(result.exitCode);
}
```

The Wasm probe checks the actual interpreter's exported clock query after
verifying its package. Current native interpreters print
`ack-em-fixed-clock 1 2147483647999` for `em_int --clock-capabilities`.
The Node adapter also accepts earlier native builds that recognize `-T`
with the same upper bound. An empty working directory and an option parse
that exits before image loading keep these checks separate from the guest.
An existing runner or an earlier package can be checked again after
replacing its interpreter. The adapter checks each explicit clock request
before starting that guest.

Test an interpreter from an extracted native SDK by setting `EM_INT` to
its executable path. The probe checks clock discovery and runs one linked
control image for each of EM22 and EM44 without invoking the compiler.

```sh
node tests/external-em/clock-capabilities.mjs --native "$EM_INT" supported
```

Use `unsupported` for an interpreter from before fixed-clock support.
The test checks that a fixed-clock request is refused before guest
startup and a subsequent run with host time succeeds.

For a browser check, point `ACK_WASM_DIR` at a verified, extracted SDK
with the current adapter and worker. Use an installed Chromium and make the
Playwright module available to Node. The test checks clock discovery,
startup refusal and recovery with the same two linked images.

```sh
node tests/wasm/clock-capabilities-browser.mjs "$ACK_WASM_DIR" supported
```

Use `unsupported` for a disposable fixture that combines the current adapter
and worker with a verified interpreter from before fixed-clock support.
Bind the fixture's asset inventory to the bytes actually tested. The
[paired package test](../tests/external-em/runner-profile.mjs) also checks
that a mismatched pin or profile version prevents capability discovery.

The Linux qualification ran the current interpreter and two earlier SDK
interpreters. The current build answered the versioned query, rc.3
passed the legacy probe and the pre-clock interpreter refused fixed time.
Chromium passed the two Wasm fixtures with the current adapter. These
results are tied to the tested interpreter bytes and fixture manifests.
[Verification record](audit/2026-12-28/clock-linux-chromium.json)

## Run an image

For a native archive, check the files from the directory containing one
archive, manifest and checksum file. The binary uses the system C runtime
and can run from a relocated directory without an ACK installation.

On Linux x86-64 use

```sh
sha256sum -c ack-em-runner-*-linux-x86_64.sha256
tar -xzf ack-em-runner-*-linux-x86_64.tar.gz
./ack-em-runner/bin/em_int -n1000000 program.out
```

On Apple Silicon use

```sh
shasum -a 256 -c ack-em-runner-*-darwin-arm64.sha256
tar -xzf ack-em-runner-*-darwin-arm64.tar.gz
./ack-em-runner/bin/em_int -n1000000 program.out
```

On Windows x64, unpack the Actions ZIP in a fresh directory. From a UCRT64
shell, compare the tarball digest to the `archive.sha256` in the
[build receipt](audit/2026-12-29/windows-runner-package.json) before
extracting. For this build, run

```sh
stem=ack-em-runner-b926808b90add65984592f047d2889ae6ed9be1d-windows-x86_64
echo "ccfca40611b015efb8641e2caeb987f115d9ad73f0dd42b5fe77cb5523249be0  $stem.tar.gz" | sha256sum -c - &&
sha256sum -c "$stem.sha256" &&
tar -xzf "$stem.tar.gz" &&
./ack-em-runner/bin/em_int.exe -n1000000 program.out
```

Extract the Wasm ZIP as a single directory. Node can import the entry point
from disk. A browser can import it from an HTTP origin that also serves the
worker, Wasm and manifest files. This Node example forwards console bytes and
the guest's exit status.

```js
// run.mjs beside the extracted runner/ directory
import { readFile } from 'node:fs/promises';
import { createEmRunner } from './runner/em.mjs';

const runner = createEmRunner();
try {
  const artifact = await readFile(process.argv[2]);
  const result = await runner.run({ artifact, args: process.argv.slice(3), instructionLimit: 1000000 });
  process.stdout.write(result.stdout);
  process.stderr.write(result.stderr);
  process.exitCode = result.exitCode;
} finally {
  runner.dispose();
}
```

Run it with `node run.mjs program.out`. To create an image from the supplied
EM44 example, use a separate SDK and link its C startup with
`ack -mem44 -.c -O0 -o program.out program.e`. The input and expected output
are in [the external EM fixtures](../tests/external-em/). That program
deliberately exits with status 42.

### Pin a native runner in Node

For a standalone native package, record the SHA-256 of the **internal**
`ack-em-runner/RUNNER.json` from a verified archive. The adjacent
`.manifest.json` also describes the archive and has a different digest.
Keep the expected value with your application. Only use trusted packages
and trusted, single-process guests.

```sh
tar -xOf "$NATIVE_RUNNER_TAR" ack-em-runner/RUNNER.json | shasum -a 256
```

Set `ACK_RUNNER_MANIFEST_SHA256` to the recorded lowercase digest. With
the package extracted in the checkout root, this example uses the same
option name as the Wasm worker.

```js
import {readFile} from 'node:fs/promises';
import {createNativeEmRunner} from './examples/brickwright/native-em-runner.mjs';

const expectedManifestSha256 = process.env.ACK_RUNNER_MANIFEST_SHA256;
if (!expectedManifestSha256) throw new Error('Missing native runner pin');
const entry = process.platform === 'win32' ? 'em_int.exe' : 'em_int';
const runner = createNativeEmRunner(`./ack-em-runner/bin/${entry}`, {expectedManifestSha256});
try {
  const artifact = await readFile('program.out');
  const result = await runner.run({artifact, instructionLimit: 1000000});
  console.log(result.exitCode, result.manifestSha256, result.runner.executableSha256);
} finally {
  runner.dispose();
}
```

Each call checks the internal manifest, package host, EM model, interface
versions, entry point and instruction budget option. It checks the size
and SHA-256 of the executable and runs a private copy outside the guest
working directory. The temporary filesystem must allow execution.
On Windows it also checks the stop status option, `SOURCE.json`, copyright
and source notices. On Linux and Windows you can combine the pin with [guest files](#use-guest-files-on-linux-and-windows).
Without a pin, the adapter continues to run a trusted executable directly,
including the SDK's `lib/ack/em_int`.

A changed manifest raises `PACKAGE_MISMATCH`. Incompatible versions, host
or model raise `UNSUPPORTED_RUNNER_PROFILE`. An unreadable package or
changed interpreter raises `PACKAGE_ERROR`. To verify both extracted
packages in Node, run the [profile test](../tests/external-em/runner-profile.mjs)
from the checkout root. It changes disposable copies only.

```sh
node tests/external-em/runner-profile.mjs ./ack-em-runner ./runner
```

Append `--file-limits` for a Linux package with quota support. After
verifying downloaded archives against their release checksums, pass
`--revision "$ACK_REVISION"` with the full Git SHA to check the native
and Wasm source records before running either guest. The
[recorded runs](audit/2026-12-27/runner-profile.json) compare exit status
and instruction stops for the same two linked images across package
versions. The [full qualification](#qualification) also compares the
standalone Wasm runner with its parent SDK.

### Live stdout from a worker

Supply a synchronous callback as the **second** argument to `run` to observe stdout during execution.
Each notification contains the next owned `Uint8Array` of guest bytes. For example, a terminal can pass
`await runner.run({artifact}, {signal, onStdout: bytes => terminal.write(bytes)})`.
The resolved `result.stdout` still contains the complete byte sequence, and `result.stderr` is separate.

The worker emits its first 16 short lines promptly and coalesces subsequent writes. It sends
pending bytes when 4,096 accumulate, when the interpreter returns or hits its output limit, or
when a running interpreter polls after the 32 ms batching interval. With an observer, the Wasm
interpreter polls once per 4,096 EM instructions, including during a loop that performs no more I/O.
This also delivers a partial line that has reached the host. Guest stdio can require an explicit
`fflush(stdout)` before bytes reach the host. The interval is checked at instruction boundaries,
so each host's speed determines the observed latency. Earlier Wasm interpreter binaries have no
poll hook and can retain a final short burst until another write or interpreter exit. Notifications count against the existing combined stdout/stderr
`maxOutputBytes` budget once. The callback can abort the supplied signal to stop a running guest.
An exception from the callback rejects the run and terminates its worker. Each new run starts with fresh buffers.

## Package the Windows x64 runner

The [tested Windows x64 archive](https://github.com/CrispStrobe/ack/actions/runs/52490786891/artifacts/18134331344)
comes from `b926808b9`. Its [receipt](audit/2026-12-29/windows-runner-package.json)
records the Actions ZIP, tarball, manifests and direct imports. Use
`internalManifest.sha256` for the [Node pin](#pin-a-native-runner-in-node).

To rebuild, start with a fresh checkout on Windows x64. The packager records the clean
Git revision and tree. A clean Git status alone cannot detect an old binary
in the ignored staging directory. Build from the same checkout in MSYS2
UCRT64 with the [workflow dependencies](../.github/workflows/win32-runtime-check.yml)
installed.

```sh
make PLATS=em22 AB_SANDBOX=no +em-interpreter
cygpath -aw "$(command -v objdump)" > .obj/objdump.txt
```

From the checkout root in PowerShell with native x64 Python, run

```powershell
$tools = (Get-Content .obj/objdump.txt -Raw).Trim()
python scripts/package-native-em-runner.py --windows-build --objdump $tools --output .obj/native-dist
```

The packager checks the staged PE executable, records direct Windows system
and UCRT imports, and tests EM22 and EM44 exits and instruction limits.
It writes a tarball, adjacent manifest and checksum file. The
[monitor workflow](#qualify-the-windows-monitor) packages twice, moves
staging out of the way, and extracts to a path containing spaces.
It runs the console and file tests with the internal manifest pin and
[checks tampering, inherited pipes and restart](../tests/external-em/native-package.mjs)
before uploading `ack-em-runner-windows-x86_64`. This workflow covers the
standalone runner only. The compiler installer has a separate qualification.

## Produce packages from an SDK

Set `SDK_TAR` to a trusted native SDK tarball and keep its original
`.manifest.json` beside it. Verify the [SDK download](WORKFLOWS.md#use-an-extracted-sdk)
first. Packaging executes the supplied interpreter to check EM22, EM44 and
instruction limits. Use Linux x86-64 for `linux-x86_64` or native arm64
Python on Apple Silicon for `darwin-arm64` with a thin arm64 executable.

The Wasm packager accepts a full or compatible external-EM SDK ZIP and checks its
inventory. Pass the expected SDK digest with `--package-sha256` when pinning
an upstream build.

On Linux x86-64, build both parent SDKs from one checkout with the pinned
Emscripten toolchain. The Wasm build also stages the native tools.

```sh
python3 scripts/build-wasm.py --targets em22 em44 --jobs 2
python3 scripts/package-release.py --host linux-x86_64 --linux-release-baseline \
    --staging .obj/wasm/native/staging --output .obj/runner-sdk
SDK_TAR=".obj/runner-sdk/ack-$(git rev-parse HEAD)-linux-x86_64.tar.gz"
SDK_ZIP=.obj/wasm/ack-wasm.zip
```

```sh
NATIVE_RUNNER_TAR=$(python3 scripts/package-native-em-runner.py --sdk "$SDK_TAR" --output dist/native)
python3 scripts/package-wasm-em-runner.py --package "$SDK_ZIP" --output dist/ack-em-runner-wasm.zip
```

The native archive preserves the SDK executable and notices. The Wasm ZIP
retains the public EM modules, the interpreter and its generated JS, the
shared asset-loading modules and six notice files. Two shared modules have
`cpm` in their names because the EM worker uses their loading functions.
The standalone ZIP has one executable stage, `em_int`.

## Qualification

The native test relocates the SDK, links EM22 and EM44 programs and compiles
an EM44 console fixture. It runs the installed interpreter, removes the
temporary SDK, then repeats the checks with just the standalone runner in
a path containing spaces. It compares exact output and status, version
refusal, instruction stops, console deadlines and fresh runs.

On Apple Silicon the [rc.3 SDK](audit/2026-12-27/em-arm64-installed.json)
and its [locally derived runner](audit/2026-12-27/em-arm64-standalone.json)
passed these checks. Use a space-free SDK path for compilation with rc.3.
This interpreter rejects `--file-limits`. The combined native/Wasm command
below requires a Linux x86-64 runner with file quotas from the same
source revision as the Wasm package.

The Wasm gate deploys only the runner at a different
path and exercises Node, Chromium, Firefox and WebKit. With the native archive
from the same source revision it also runs common linked images, including
the file and argument fixture, across the five hosts.

The shared console fixture reads a binary byte and recognizes EOF in both
adapters. The native harness also leaves the input pipe open after the
guest's readiness marker, reaps the blocked process when the harness deadline
expires, and verifies fresh runs with a byte and with closed input. Wasm
receives a finite input buffer followed by EOF.

The same linked console fixture also emits a readiness marker and spins.
The native harness kills and reaps that process after its deadline. The Wasm
runner delivers the marker through `onStdout`, terminates the worker and
rejects with `TIMEOUT`. The gate compares the marker and checks fresh input
and EOF runs after termination.

```sh
python3 tests/external-em/native-package-controls.py --sdk "$SDK_TAR"
python3 tests/external-em/standalone-native.py \
    --sdk "$SDK_TAR" --archive "$NATIVE_RUNNER_TAR" --receipt native.json
python3 tests/wasm/standalone_em_runner.py \
    --parent "$SDK_ZIP" --archive dist/ack-em-runner-wasm.zip \
    --native-archive "$NATIVE_RUNNER_TAR" --output results
```

The last command uses Node, Python Playwright and its installed Chromium,
Firefox and WebKit engines. The standalone artifact checks and their results
are scoped to the source revisions, package digests and host versions in the
receipts. Tagged releases, signatures, other native desktop hosts, source-level
debugging and bounded guest host operations have separate [roadmap
requirements](SHARED-TOOLCHAIN-ROADMAP.md#integrated-em44-and-desktop-delivery).
