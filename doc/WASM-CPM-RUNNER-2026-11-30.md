# CP/M execution in WebAssembly — 2026-11-30

The packaged editor can now **compile and run** C, Pascal, Modula-2 and ACK
BASIC locally. A separate `createCpmRunner()` API executes the emitted Intel
8080 CP/M `.COM` bytes in a fresh, bounded worker. The compiler continues to
emit CP/M machine code. The runner hosts ACK's existing CPU and BIOS/BDOS
implementation in WebAssembly.

**Local qualification passed on clean source `0317e3c3`. Remote full CI and
integration remain pending in [PR #57](https://github.com/CrispStrobe/ack/pull/57).**
No pending, skipped or absent workflow is counted as a passing executed gate.
The package below is the exact locally qualified distribution, with its own
source identity. Later documentation and evidence commits do not relabel it.

## Package and retained evidence

| Item | Identity |
| --- | --- |
| Qualified source | `0317e3c34aca73dfb1186375cc0c42e99ff85c88` |
| Git tree | `2bc55678f70d85190feaf95fbfb7f29cc1e823cc` |
| Source inventory SHA-256 | `276ebde40bd948174969814107b50a646de1776e5ae746dea77e508c75adf1b3` |
| ZIP | [ack-wasm-cpm.zip](audit/2026-11-30/wasm-cpm-runner/ack-wasm-cpm.zip), 1,003,225 bytes |
| ZIP SHA-256 | `95d675c7587f9d253b793c9f8606e769fea0ccdbc5cfcccb9cd9d5007020546e` |
| Manifest SHA-256 | `0a07fe2030fa82dd4b163f973ee44c2c650b6e7a9d2d29c8fd832f1c3f7ad5e5` |
| Complete package inventory SHA-256 | `0c6cc804bc1363b6c5de4e21090df5fbd05433b899463ce76615f145c9070387` |
| Package files | 45 total: 44 assets listed by the manifest, plus the manifest itself |

The [qualification summary](audit/2026-11-30/wasm-cpm-runner/qualification.json)
links the individual receipt hashes and separates each host and test scope.
The [final evidence archive](audit/2026-11-30/wasm-cpm-runner/evidence.tar.gz)
retains raw receipts, fixture artifacts, console bytes, commands, logs, the
focused editor helper and regression diagnostics. Its
[index](audit/2026-11-30/wasm-cpm-runner/evidence.json) records every retained
file's size and SHA-256. The archive includes explicitly named failing-before
Buffer diagnostics; those are regression evidence, not failed final gates.

The [earlier d66 archive](audit/2026-11-30/wasm-cpm-runner/previous-d66.tar.gz)
and [index](audit/2026-11-30/wasm-cpm-runner/previous-d66.json) preserve the
previous passing candidate before the persisted-cache readback fix. Those
receipts do not qualify `0317e3c3`. The historical 35-file compiler package and
39-file offline compiler package retain their original source boundaries.

Extract the ZIP, serve its directory through HTTPS or localhost, and open
`index.html`. Choose **Compile**, optionally enter buffered console input,
then choose **Run**. **Cancel** stops the active compile or execution. Download
remains available after a run, a guest error or cancellation. **Save compiler
offline** installs the complete compiler/runner package; wait for readiness
before disconnecting. The [API guide](WASM.md) gives embedding examples,
resource limits, error codes and hosting requirements.

## Source reconciliation

This work started from offline PR #55 at `987dd0ae`, in a separate checkout and
branch. Incremental source checkpoints were published as implementation and
regression fixes were completed. The final qualified source includes:

- Main `9f79aabb`, including the recent Pascal/frontend and backend work. The
  overlapping Linux circuit working-directory repair preserves the quoted
  absolute checkout path used by this branch.
- Offline PR #55 through `848203c3`, including verification of persisted cache
  bytes before reporting readiness, failure diagnostics, and Playwright 1.62.0.
  The resulting package was rebuilt and every local gate below was rerun.
- The earlier rewritten PR #51 round-one work, already equivalent to integrated
  code. At local qualification, its newer held-stack round two at `8e0a9316`
  and PR #56's C99 math work were still separate. PR #56 remains outside this
  continuation's selected scope.

After the package and evidence were published, PR #51 merged externally into
main as `f04b0523`. Merge `65e35622` incorporates that main head. All 13
incoming i51 paths equal the owner's final versions; before this merge, our
versions exactly matched the rewritten first round, so no independent
compiler/runner edits were discarded. Nine of those paths change content.
The [reconciliation proof](audit/2026-11-30/wasm-cpm-runner/main-f04-reconciliation.json)
records the refs and per-file identities.

The [build-closure check](audit/2026-11-30/wasm-cpm-runner/main-f04-wasm-closure.json)
finds none of those paths in the 363 recorded Wasm build commands or the native
compiler/CP/M-emulator dependency walks. The qualified `0317e3c3` package is
preserved unchanged; this disjointness does not qualify the new i51 behavior
or turn the earlier receipt into a full-source test of the merge. Final-head
remote CI remains required for the combined source.

The predecessor's [reconciliation records](audit/2026-11-30/wasm-offline/review/)
and [offline report](WASM-OFFLINE-2026-11-30.md) retain their own evidence.
`main` and `default` are the existing delivery branches; there is no `master`.

## Implementation and behavior

`wasm/cpm.mjs` owns the request, snapshots input bytes and manages one active
job. `cpm-worker.mjs` is the worker entry point, and `cpm-runtime.mjs`
verifies the module and Wasm bytes against the manifest before loading them.
The browser imports verified module bytes through a local Blob URL; Node uses
a data URL. Each execution gets fresh CPU state, 64 KiB of guest RAM,
console buffers and an ephemeral drive A in MEMFS. No host filesystem is
mounted, and input files are returned as final byte arrays.

`cpm-host.c` supplies the bounded host loop while reusing the existing 8080
core, BIOS/BDOS implementation and file operations. Each CPU step consumes an
instruction budget. File count/size, console output and request size are
bounded independently. Parent-side cancellation and a wall deadline terminate
the worker even when synchronous Wasm does not yield. Wasm-only BIOS/BDOS
checks constrain guest FCB, DMA, buffered-input and string accesses. Native
build behavior is preserved.

The editor provides explicit Run, stdin, stdout, stderr and execution status
controls. Console text uses `textContent`, so markup remains literal text.
A source, language or filename edit invalidates the previous artifact and
output. A nonzero guest status
retains the downloadable executable. Cancellation restores Compile and Run
without reusing a terminated runtime.

The CPU core remains public domain with the original author notice, retained
in the package as `8080-NOTICE.txt`. ACK's reused code and project-owned BDOS
startup retain the repository license. No external CP/M ROM is required.

## Measured qualification

All counts below apply to the exact `0317e3c3` package above. The local browser
framework was Playwright 1.62.0. Compiler and runner builds used the pinned
Emscripten 4.0.23 toolchain; detailed build identities remain in the receipts.

| Gate | Passed result |
| --- | --- |
| Compiler, native + Node 22.16.0 + Chromium 156.0.8078.79 | 29 cells per host; 87 checked executions; 58 hosted/native byte comparisons; 63 API controls in each JavaScript host |
| CP/M worker, Node 22.16.0 | 29 executions and 63 controls |
| CP/M worker, Chromium 156.0.8078.79 | 29 executions and 63 controls |
| CP/M worker, Firefox 153.0 | 29 executions and 63 controls |
| CP/M worker, WebKit 26.5 | 29 executions and 63 controls |
| Independent authored 8080 programs | 20 finite controls compared with native behavior; each runner invocation rechecks these same 20 |
| Cold offline editor, each of the three browser engines | 7 native-identical downloads, 7 actual Run executions, 9 offline controls |
| Cache/update lifecycle, each browser engine | 3 controls and 2 native-identical downloads; this separate gate does not execute applications |
| Focused editor interactions, Chromium | 6 checks and 6 native-identical downloads |
| Supporting regressions | 18 CP/M file/console controls, 4 optimizer binary-output cases, 3 actual Wasm Pascal controls, and the compiler Buffer regression |

The worker matrix totals **116 program executions and 252 controls across four
hosts**. It replays all 29 compiler-qualified artifacts against independently
specified language-suite output. The additional controls cover raw binary
input/output, EOF, arguments, files, caller-buffer ownership, isolation,
nonzero guest status, resource bounds, malformed guest addresses, cancellation,
timeouts and recovery. Wrong output and unexpectedly successful negative
fixtures are rejected by the harness. No external requests or browser page
errors occurred in the runner matrix.

The three cold tests physically stop the HTTP listener, close the first browser
process and start a new process. An uncached page fails and the origin refuses
connections. No compiler/runner worker is prewarmed before installation. Each
engine then compiles, downloads and runs all seven selected editor cases from
the saved package. These are **21 actual disconnected executions**, with
native-identical downloads; this smaller editor matrix does not substitute
for the full compiler API matrix in Firefox or WebKit.

The focused UI probe cancels only after observing the actual execution worker's
start event. Two real Cancel clicks completed in 47.6 ms and 47.0 ms on this
host; these measurements are not a cross-device latency guarantee. Both retain
Download and restore Run/Compile, and a later compile/run succeeds. The probe
also checks source-edit invalidation and literal markup output with guest exit
status 7. The [captured editor](audit/2026-11-30/wasm-cpm-runner/editor-exit7.png)
shows that nonzero result and the retained download.

## Defects found and fixed

The existing compiler facade used `.slice()` to snapshot byte inputs. Node's
`Buffer.slice()` aliases the original storage: mutating a Buffer immediately
after requesting compilation could change the bytes later consumed by the
worker. The same pitfall was caught while implementing the runner. Both
facades now copy with `Uint8Array.from()`, with Node Buffer and browser aliasing
controls. Before/after receipts use the same source bytes; the repaired compiler
produces an executable that prints exactly `owned source` followed by CRLF.
Runner controls independently cover artifact, stdin and input-file ownership.

The Wasm host also needed an explicit stop request when an output callback
reached its limit. Emscripten may translate an I/O callback error to EIO;
relying on that exception to escape synchronous guest code was insufficient.
The host stop flag and bounded BDOS string handling make those limits observable
at the CPU loop while the parent deadline remains independent.

WebKit routes local Blob module imports through request interception. The
browser test now allows only the exact origin's Blob URLs alongside its HTTP
assets and records them separately. External origins remain rejected. The
predecessor's persisted-cache readback fix and Playwright storage repair were
then merged and requalified rather than inheriting the earlier package's pass.

## Exit status and remaining scope

`exitCode` reports emulator termination status. ACK's current CP/M startup
restores the saved stack and returns through the emulator sentinel without
forwarding C `main()`'s return value. **Ordinary `return 7` therefore reports 0**
in both native and Wasm execution. A separate C fixture explicitly invokes the
emulator's BDOS 108 return-code extension and warm boot; both routes report 7.
The UI displays that failure status and preserves the artifact. Consumers must
check expected output as well as termination status for the ordinary C route.

The qualified CPU is Intel 8080. This work does not establish Z80 instructions,
arbitrary CP/M/peripheral compatibility, CP/M floating-point runtime support,
live terminal input, persistent guest files, mobile devices, Safari/iOS or
embedded webviews. Desktop Playwright WebKit is recorded as its own engine.
EM interpretation and generation of Wasm application code remain separate
roadmap work. Package hashes establish consistency with the manifest, not trust
in an arbitrary hosting origin.

## Reproduce and integrate

Use the pinned build dependencies in [WASM.md](WASM.md), including Node 22.16.0,
Emscripten 4.0.23 and Playwright 1.62.0. From the qualified revision:

```sh
python3 scripts/build-wasm.py
python3 -m zipfile -e .obj/wasm/ack-wasm-cpm.zip .obj/wasm/extracted
python3 scripts/test-wasm.py --package .obj/wasm/extracted --browser
python3 scripts/test-wasm-cpm.py --package .obj/wasm/extracted \
  --output .obj/wasm/cpm-runner/node
for browser in chromium firefox webkit; do
  python3 scripts/test-wasm-cpm.py --package .obj/wasm/extracted \
    --browser "$browser" --skip-node --output ".obj/wasm/cpm-runner/$browser"
  python3 scripts/test-wasm-offline.py --package .obj/wasm/extracted \
    --browser "$browser" --output ".obj/wasm/offline/$browser"
  python3 scripts/test-wasm-offline-lifecycle.py --package .obj/wasm/extracted \
    --browser "$browser" --output ".obj/wasm/offline-lifecycle/$browser"
done
```

The workflow also runs the supporting Pascal/CP/M/optimizer checks and the
separate embedding suite, and retains the package and raw receipts. Local
qualification does not replace native Linux, macOS, Windows, cuf64 or
Brickwright CI. PR #57 retains `ci:full` and targets `main` after reconciling
PR #55. Two workflow step display-name updates describe the runner build and
offline execution accurately and schedule an actual Wasm push gate for the
closing commit; commands and conditions are unchanged from the qualified
source. The final-head checks also cover the subsequently incorporated main
PR #51 changes; the earlier local receipts retain their original scope.

Integration must wait for the applicable executed jobs to succeed, review the
latest main/predecessor heads, and use an expected-head lease. The existing
PR #55 controller and PR #57's conditional delivery must not race a stale base
or count intentional PR skips as executed tests. After a green merge, update
`default` only by a non-forced fast-forward that preserves any concurrent work.
The PR and automated delivery status remain the authority for remote completion.
