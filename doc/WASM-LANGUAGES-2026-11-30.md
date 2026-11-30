# Four-language Wasm compiler continuation — 2026-11-30

## Status and scope

The four-language compiler, expanded regression oracle, and desktop editor
harness are implemented. Intermediate checkpoint
`6e773e16b0cf911f7d51780c1ecf3e2b2f2ed335` passed the complete Wasm workflow,
including all three scoped editor-engine gates, but its native Windows build
failed. **That checkpoint is not an all-gate pass or the final promoted
distribution.** Its successful and failed evidence is retained together under
[intermediate-6e773e16](audit/2026-11-30/wasm-languages/intermediate-6e773e16/index.json).
The Windows optimizer repair and stable build-input ordering were saved at
`f7a4fbf3d`. Candidate `bf7e6db1a4ebab67bbb30ba2effad095098b6c16` also
incorporates current main and concurrent BASIC parser fixes. Its expanded
29-cell matrix needs fresh qualification. Final CI, package and branch
identities remain pending in the
[final qualification record](#final-qualification-record).

This continuation of Lane E adds Pascal, Modula-2 and ACK BASIC to the
existing ANSI-era C-to-CP/M worker package. All four languages use the
existing ACK driver, their own frontend and target runtime, and the shared
8080 backend/linker. The result remains a CP/M `.COM` executable.

The [starting inventory](audit/2026-11-30/wasm-languages/starting-inventory.json)
records the prior `main`/`default` heads, merged PRs #40 and #41, and the
incorporated PR #42 source. The source of those changes is preserved in the
working branch history. Later integration preserves PR #47's original BASIC
commit `95a3f3b28` through merge `75ae07c7b` and current main `302d753be`,
which contains the canonical PR #45 i51 M3.5 changes. Duplicate PR #46 remains
unmerged; it is not applied a second time. These integrated changes belong to
the follow-up candidate, not the earlier `6e773e16` receipts.

## Implementation and regression contract

The package has twelve executable host modules: the driver plus eleven
compiler/tool stages. The distribution contains 35 files including its
manifest; its virtual target installation contains 68 files, including the
matching CP/M startup objects, libraries and Modula-2 definitions. These are
different inventory levels, not 35 or 68 separately executable modules.

The JavaScript facade accepts optional `language` values `c`, `pascal`,
`modula2` and `basic`. It infers the language from `.c`, `.p`/`.pas`, `.mod`
and `.bas` source suffixes when omitted, preserves explicit entrypoint order,
and rejects mixed-language requests or filename collisions. Modula-2 `.def`
files are dependencies, not compilation entrypoints. With explicit `language`
and automatic entrypoint discovery, only sources of the selected language
are compiled. Existing C requests remain valid. The
[API guide](WASM.md#language-selection) defines the exact request rules.

| Language | Fixed fixtures | Exercised behavior |
| --- | --- | --- |
| C | 4 | Console output, integer/control flow, multiple translation units, nested source/header `__FILE__` identity |
| Pascal | 3 | Console strings, integers, nested procedures, sets; both `.p` and `.pas` selection |
| Modula-2 | 3 | Console output, integer/control flow, recursion, nested procedures, definition/implementation dependencies and separate modules |
| ACK BASIC | 4 | Integer variables and loop bounds, control flow, GOSUB, strings, spaced GO TO/GO SUB, CLEAR argument syntax and EOF without a final newline |

All fourteen fixed fixtures run at `-O0` and `-O1`; a changed-source C cell
checks instance isolation. That gives 29 cells per execution host. Native,
Node and Chromium artifacts must agree byte for byte. Each of the 87
executables must exit successfully, produce no stderr, and print the
independently specified output in the native CP/M runner. Output normalization
only converts CRLF to LF. The 58 hosted/native byte comparisons and the
execution checks are separate assertions. The intermediate `6e773e16` and
`f7a4fbf3d` matrices predate the new BASIC syntax/EOF fixture and have thirteen
fixed fixtures, 27 cells per host, 81 executions and 54 byte comparisons.

Each JavaScript host also runs 62 API controls. These cover invalid source,
missing dependencies, linker errors, cancellation, timeouts, byte ownership,
independent clients, language inference, invalid/mixed requests and recovery
after failure. Every added frontend has diagnostics and cancellation/recovery
coverage. Deliberately wrong output and changed executable controls must be
rejected. Before and after the run, the suite checks source, native staging,
package and runner identity. It also rechecks the generated fixture JSON and
every retained executable's byte count and hash before writing a passing
receipt.

The separate application harness loads the compiler from a nested static
asset path and uses the actual Compile/Cancel/Download UI. It selects one
single-source fixture per language at `-O0`, renders diagnostics as text, and
repeats compilation after errors, cancellation and page reload. Its seven
downloads per engine must match the already output-checked native files; this
harness does not execute those downloads again. Chromium, Firefox and WebKit
are separate required results, each with four grouped application controls.
The harness permits only declared local static requests. This smaller editor
gate does not substitute for the full 29-cell/62-control API suite in Firefox
or WebKit.

## Repairs discovered by the new gates

### CP/M standard-stream close and failed BDOS file operations

Pascal and Modula-2 close their standard files during normal shutdown. The
CP/M runtime previously sent a console file-control block to BDOS as a disk
file. The emulator then dereferenced a missing host file handle. All twelve
new Pascal/Modula-2 fixture/optimization combinations initially printed the
expected output and then failed during shutdown. Correct output followed by
a crash is a failed execution check.

The repair preserves the console descriptor contract and handles missing-file
BDOS operations without crashing the host runner. Dedicated tests retain
actual disk I/O controls and cover 18 cases. The
[before receipt](audit/2026-11-30/wasm-languages/cpm-files-before.json),
[shutdown sanitizer diagnosis](audit/2026-11-30/wasm-languages/pascal-shutdown-before-asan.json)
and [repaired sanitizer run](audit/2026-11-30/wasm-languages/cpm-files-after-sanitized.json)
preserve the diagnostic boundary; the intermediate native/Wasm receipts below
record the later complete fixture gate.

### Pascal target file layout

The inherited default Pascal file-record allocation uses the compiler
host's `sizeof(struct file)`. The 64-bit native compiler allocated 1,064 bytes
and Wasm32 allocated 1,052 bytes for a target record whose CP/M layout needs
1,038 bytes: a 14-byte target header plus its 1,024-byte buffer. This changed
addresses in all six Pascal fixture/optimization artifacts despite their
equal file lengths.

CP/M now supplies `PC_PLAT_F=-B1024` in its descriptor and binds the runtime
header to `PC_BUFLEN 1024`. The existing explicit-buffer layout routine uses
target integer and pointer sizes. The
[before comparison](audit/2026-11-30/wasm-languages/pascal-layout-before.json)
preserves the differing bytes; the
[development after receipt](audit/2026-11-30/wasm-languages/pascal-layout-after.json)
records emitted `bss 1038,0,0` and restored artifact equality. The full strict
matrix subsequently passed at the intermediate source identity below. This
repair is scoped to CP/M; it does not qualify other platforms' default file
layouts.

### Logical source filenames

The worker now invokes the driver with request-relative source names in its
virtual working directory. Prefixing those names with `/work/` changed
Pascal's embedded filename and C's `__FILE__` relative to the same native
invocation. A nested-source/header fixture makes the C behavior explicit.

The [negative experiment](audit/2026-11-30/wasm-languages/source-path-before.json)
copies the intermediate package and replaces only `runtime.mjs` with the
absolute-invocation implementation from `33ac2845d`. This intentional hybrid
package is a diagnostic test, not a qualification of that historical commit;
its original manifest deliberately no longer matches the substituted runtime.
Both optimization levels produce 9,621-byte artifacts containing
`/work/nested/main.c` and `/work/nested/identity.h`, instead of the expected
request-relative names. The native and repaired hosted artifacts are 9,609
bytes and print `nested/main.c` and `nested/identity.h`. The experiment checks
both the byte mismatch and the actual CP/M output mismatch.

### Windows optimizer library output

The intermediate Windows build failed while assembling EM22 `libc.a`, with a
`local label number too large` error in `__flushbuf`. Its
[original failure log](audit/2026-11-30/wasm-languages/intermediate-6e773e16/windows-6e773e16-failure.log.gz)
is retained. The optimizer's `-L` path copied binary EM library output to
`stdout` before the existing binary-mode setup was reached. Windows CRT text
translation could therefore expand LF bytes into CRLF in binary output.
The follow-up moves `sys_setbinarymode(stdout)` before that branch; it applies
to both optimizer variants.

The [diagnostic summary](audit/2026-11-30/wasm-languages/diagnostics/windows-stdout/summary.json)
preserves a POSIX simulation of that Windows stdout behavior, both baseline
failures, both fixed optimizer results, ordinary POSIX native results, the
simulation shim and the exact source hashes. In each simulated baseline,
ordinary output has 70 bytes, but library output grows from the correct 89
bytes to 91 bytes. The failed output is exactly the LF-expanded form of the
fixed output. After the repair, four ordinary/library optimizer cells pass;
two deliberately corrupted payload controls, LF expansion and SUB-as-EOF,
are rejected. **This simulation diagnoses the failure; only a fresh Windows
CI result can qualify the Windows repair.**

### Stable build-input enumeration

The local and CI packages at the same clean intermediate source identity
differed in six Wasm stage files and their manifest, although their target
filesystem bundle was identical and both passed every executable fixture
comparison. The
[ordering diagnosis](audit/2026-11-30/wasm-languages/diagnostics/build-order/summary.json)
compares 362 normalized build recipes: no compile recipe differs, while three
archive recipes and five stage link recipes contain the same arguments in
different orders. Their native build definitions used unsorted filesystem
globs, which the Wasm builder preserved.

Rebuilding those three archives and relinking with CI's input order
reproduces five changed Wasm modules exactly. Reproducing Pascal's generated
allocation-head declaration order and recompiling that one generated object
also reproduces the sixth. The
[full reconstruction](audit/2026-11-30/wasm-languages/diagnostics/build-order/reconstruction.json.gz)
records the commands and hashes, including the initially remaining Pascal
differences. The follow-up sorts filesystem glob expansions in eight build
definitions while preserving explicit source groups, generated-input groups
and library order.

This experiment explains the measured six-module difference. Native tool
identities and the Emscripten banner still differ in manifest provenance; it
does not establish general cross-host or fresh-native package reproducibility.
The earlier C pilot's two-build repeatability result remains tied to its own
source revision and reused native staging.

### Concurrent BASIC parser fixes

The follow-up integrates PR #47 before freezing the final compiler candidate,
because those edits directly affect the packaged BASIC frontend. They handle
a final source line without a newline, spaced `GO TO`/`GO SUB`, and MBASIC-style
`CLEAR` argument syntax. The new fixture deliberately omits the final newline
and exercises the accepted `CLEAR` forms, jumps and subroutine return before
printing independently expected output. It adds one `-O0` and one `-O1` cell
to every execution host. The native probe passed; the complete integrated
native/Node/Chromium and CI results remain part of the final gate below.

## Qualification

### Intermediate `6e773e16`: Wasm passed, Windows failed

Both local and remote Wasm qualification use clean source
`6e773e16b0cf911f7d51780c1ecf3e2b2f2ed335`, with 7,832 files and source-tree
SHA-256 `c89a033fb2c5f92bfc2ecb8a6b00ecfa1f9439061f58eee432be85d0e0e3b9a3`.
The [preservation index](audit/2026-11-30/wasm-languages/intermediate-6e773e16/index.json)
hashes all retained local/CI files and the failed Windows log. Receipt content
was moved without alteration, so embedded build-machine paths still identify
the original runs.

| Gate | Local result | Remote intermediate result |
| --- | --- | --- |
| Native, Node and Chromium executable matrix | Passed: 27 cells per host, 81 executions, 54 hosted/native byte comparisons | Passed with the same counts |
| Node/Chromium API controls | Passed: 62 per host | Passed: 62 per host |
| CP/M console/disk file controls | Passed: 18 | Passed: 18 |
| Chromium editor/download gate | Passed: 7 downloads, 4 controls | Passed: 7 downloads, 4 controls |
| Firefox editor/download gate | Not run locally | Passed: 7 downloads, 4 controls |
| WebKit editor/download gate | Not run locally | Passed: 7 downloads, 4 controls |
| Native Windows build | No local Windows result | Failed; follow-up repair requires a new CI result |
| Complete required delivery matrix | Not established | Not passed |

The [local API receipt](audit/2026-11-30/wasm-languages/intermediate-6e773e16/local/qualification.json.gz)
uses Node 22.16.0 and Chromium 156.0.8078.79 with Playwright 1.62.0.
The [remote API receipt](audit/2026-11-30/wasm-languages/intermediate-6e773e16/remote-ci/qualification.json.gz)
uses Node 22.16.0 and Chromium 145.0.7632.6 with Playwright 1.58.0. Separate
editor receipts record
[Chromium 145.0.7632.6](audit/2026-11-30/wasm-languages/intermediate-6e773e16/remote-ci/embedding-chromium.json.gz),
[Firefox 146.0.1](audit/2026-11-30/wasm-languages/intermediate-6e773e16/remote-ci/embedding-firefox.json.gz)
and [WebKit 26.0](audit/2026-11-30/wasm-languages/intermediate-6e773e16/remote-ci/embedding-webkit.json.gz).
Each editor engine creates nine dedicated workers and records no forbidden
network requests. These results retain their exact engine and package scopes.

The successful intermediate
[Wasm workflow 46441901032](https://github.com/CrispStrobe/ack/actions/runs/46441901032)
produced artifact `15391465622`, named
`ack-wasm-cpm-6e773e16b0cf911f7d51780c1ecf3e2b2f2ed335`. The
[download verification](audit/2026-11-30/wasm-languages/intermediate-6e773e16/remote-ci/download-verification.json)
binds the downloaded bytes to that source:

| Intermediate artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| Outer GitHub Actions artifact ZIP | 2,945,961 | `90e5772739acffb9f2696d6360ac611bc09bc8874aaa435585a2da327b56e35c` |
| Inner compiler `ack-wasm-cpm.zip` | 950,055 | `76eee09d7e1597e09078a564f10004d46b1c5d0cfc05a941859392d27f1857ce` |

The extracted intermediate CI distribution contains 35 files totaling
3,020,890 bytes, with 68 virtual target-installation files. The local package
has its own [manifest](audit/2026-11-30/wasm-languages/intermediate-6e773e16/local/package-manifest.json)
and differs as explained in the ordering diagnosis. Neither package may be
relabeled as the follow-up source package after the new fixes.

### Final qualification record

The frozen candidate is `bf7e6db1a4ebab67bbb30ba2effad095098b6c16`, Git tree
`9b9fa305db06e2c45174af84fef7885d01496d32`. It includes the Windows and
ordering repairs and the concurrent-source integration described above.
The intermediate passes and diagnostic simulations do not fill its pending
qualification fields.

| Required identity or result | Status |
| --- | --- |
| Candidate source revision | `bf7e6db1a4ebab67bbb30ba2effad095098b6c16` |
| Final qualified source, clean state and source-tree SHA-256 | Pending |
| Fresh 29-cell native/Node/Chromium, CP/M file and optimizer regressions | Pending final-source receipt |
| Separate Chromium, Firefox and WebKit editor gates | Pending final-source receipts |
| Required native and Wasm CI workflow/job identities and conclusions | Pending |
| Downloaded outer artifact and inner compiler ZIP identities | Pending |
| Final package inventory and source/package verification | Pending |
| Final remote main/default integration or auto-merge result | Pending |

The [API guide](WASM.md#regression-oracle-and-promotion-gate) gives the
reproduction commands and separates the complete API suite from the smaller
editor gate. The optimizer regression additionally checks both `em_opt` and
`em_opt2` ordinary and `-L` output with binary payload controls. Final receipt
paths and exact CI identities will be recorded here before claiming promotion.

## Boundaries

The fixtures qualify integer/control-flow/string/console routes, not complete
language conformance. ACK BASIC is the historical BASIC-EM dialect. CP/M
floating-point execution, browser execution of generated CP/M programs,
additional compiler targets, disconnected startup, mobile browsers and
embedded webviews remain separate gates. Desktop Playwright WebKit is not
a claim about Safari or iOS. This work creates no release tag.
