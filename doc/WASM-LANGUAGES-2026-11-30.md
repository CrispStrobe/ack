# Four-language Wasm compiler continuation — 2026-11-30

## Status and scope

The four-language compiler, expanded regression oracle and desktop editor
harness pass the Wasm gate at integrated main
`92e02dc9ebf543ce99da16be6b301eb18b668cb1`. The downloaded CI artifact contains
87 checked native/Node/Chromium executables, 58 exact hosted/native byte
comparisons and 62 API controls per JavaScript host. Separate Chromium,
Firefox and WebKit editor gates pass 21 checked downloads in total. The
18 CP/M file controls and both EM optimizers' binary-output regressions also
pass in that Wasm workflow. PR #43 was merged externally before the remaining
native gates completed; PR #48 then created a newer source boundary.
[Closing PR #52](https://github.com/CrispStrobe/ack/pull/52) tracks current
full native CI and delivery status. The
[final qualification record](#final-qualification-record) preserves the
`bf7e6db1` results, and [integrated results](#integrated-results) records the
actual merge timing and separate current-main verification.

The integrated-main package has identical bytes to the separately qualified
`bf7e6db1` CI package for all 34 non-manifest distribution assets and all 68
decoded target files. The earlier implementation also has its own local/CI
comparison. The manifests preserve their different source/build provenance,
and ZIP hashes differ; these results do not claim ZIP or general cross-host
reproducibility. The Windows optimizer
repair and stable build-input ordering were saved at `f7a4fbf3d` before the
final integration. Earlier successful and failed checkpoint evidence is
preserved separately in the qualification history below.

This continuation of Lane E adds Pascal, Modula-2 and ACK BASIC to the
existing ANSI-era C-to-CP/M worker package. All four languages use the
existing ACK driver, their own frontend and target runtime, and the shared
8080 backend/linker. The result remains a CP/M `.COM` executable.

The [starting inventory](audit/2026-11-30/wasm-languages/starting-inventory.json)
records the prior `main`/`default` heads, merged PRs #40 and #41, and the
incorporated PR #42 source. The source of those changes is preserved in the
working branch history. Later integration preserves PR #47's original BASIC
commit `95a3f3b28` through merge `75ae07c7b` and current main `302d753be`,
which contains the canonical PR #45 i51 M3.5 changes. PR #46 was later
independently merged at `d1fcaea5614c7a688547c254a47dc80d4542ba08`; its tree is
identical to its first parent's tree, so that merge adds zero file changes.
PR #47 was independently merged at
`33eed1b799383d95b98cf375250b55f4110a0c13`. All four files changed by that PR
already have identical content in the qualified `bf7e6db1` candidate. The
[later-merge verification](audit/2026-11-30/wasm-languages/integration/later-merges.json)
records those immutable tree/blob comparisons. The Wasm qualification remains
bound to `bf7e6db1`; it is not relabeled as a run on a later main commit.
The [integration review](audit/2026-11-30/wasm-languages/integration/index.json)
preserves both immutable PR heads, their identical tree result, generated
header checks and Python syntax checks. It does not claim native i51 execution
or physical hardware qualification.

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

The subsequent actual
[Windows job 141951710699](https://github.com/CrispStrobe/ack/actions/runs/46448272471/job/141951710699)
in run `46448272471` passed its build, optimizer regression, packaging and
upload steps. The [verified result](audit/2026-11-30/wasm-languages/final/native-ci/windows/verification.json)
checks four optimizer filename/stdin cells, all eight ordinary/library binary
outputs, eight decode/re-encode round trips and both rejected corruption
controls. The [raw receipt](audit/2026-11-30/wasm-languages/final/native-ci/windows/qualification.json.gz)
and [success excerpt](audit/2026-11-30/wasm-languages/final/native-ci/windows/success-excerpt.log)
are retained alongside the original 8,962-byte
[Actions artifact ZIP](audit/2026-11-30/wasm-languages/final/native-ci/windows/optimizer-artifact.zip),
artifact `15394553208`, SHA-256
`7cae4e8cec0893e742e9a341b893c574eef8f990374173cc6df99be23e47afcf`.

That Windows receipt records synthetic merge checkout
`c3fbe7c04511267b20800be0bf25ef3f6ee41f52`, whose Git tree is identical to
`bf7e6db1`'s `9b9fa305db06e2c45174af84fef7885d01496d32`. It records
`dirty: true` solely for untracked `ack-setup.exe`, generated by the preceding
installer build. Its revision, dirty state and source-inventory hash are
preserved unchanged; this is not a clean `bf7e6db1` checkout receipt. The
[provenance proof](audit/2026-11-30/wasm-languages/final/native-ci/windows/index.json)
binds the candidate, actual checkout and computed current-main merge trees.
The archive contains the optimizer outputs, not the Windows source checkout
or staged executables, so download verification cannot independently
recompute those source/tool inventories. This completes the scoped actual
Windows repair gate. Current full native CI and closing delivery status is
tracked in [PR #52](https://github.com/CrispStrobe/ack/pull/52).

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
The final candidate's
[remaining-enumeration review and comparison helper](audit/2026-11-30/wasm-languages/final/package-comparison/index.json)
are preserved separately. The helper checks all 34 non-manifest distribution
assets and all 68 decoded target payloads, with a narrow allowlist for
attributed manifest provenance differences. The
[final local/CI comparison](audit/2026-11-30/wasm-languages/final/package-comparison/local-ci-comparison.json.gz)
passes all 34 asset and 68 target-payload comparisons; its remaining manifest
differences and ZIP boundary are recorded below.

### Concurrent BASIC parser fixes

The follow-up integrates PR #47 before freezing the final compiler candidate,
because those edits directly affect the packaged BASIC frontend. They handle
a final source line without a newline, spaced `GO TO`/`GO SUB`, and MBASIC-style
`CLEAR` argument syntax. The new fixture deliberately omits the final newline
and exercises the accepted `CLEAR` forms, jumps and subroutine return before
printing independently expected output. It adds one `-O0` and one `-O1` cell
to every execution host. Both new cells pass in the complete integrated local
and remote native/Node/Chromium matrices.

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

This implementation qualification is bound to
`bf7e6db1a4ebab67bbb30ba2effad095098b6c16`, Git tree
`9b9fa305db06e2c45174af84fef7885d01496d32`. It includes the Windows and
ordering repairs and the concurrent-source integration described above.
The fresh local and remote build/qualification receipts identify a clean 7,840-file
source tree with SHA-256
`42cadbf777506e402ff24f11fac0d65d242c30756a1436f4f48095bac83e1898`.
The [local preservation index](audit/2026-11-30/wasm-languages/final/local/index.json)
records that source, every retained local receipt/log hash and the package
identity. The [remote preservation index](audit/2026-11-30/wasm-languages/final/remote-ci/index.json)
binds the independently downloaded artifact and its successful Wasm records to
the same source. The table preserves the qualification snapshot, including
native checks that were pending when recorded. See
[closing PR #52](https://github.com/CrispStrobe/ack/pull/52) for current delivery
status; the actual external merge chronology remains recorded below.

| Required gate | Fresh local result at `bf7e6db1` | Remote final-source result |
| --- | --- | --- |
| Native/Node/Chromium executable matrix | Passed: 29 cells per host, 87 checked executions, 58 hosted/native byte comparisons | Passed with all 87 retained executables and execution records verified |
| Node/Chromium API controls | Passed: 62 per host | Passed: 62 per host |
| CP/M console/disk file controls | Passed: 18 | Passed: 18 |
| `em_opt` and `em_opt2` binary-output regressions | Passed on POSIX: 4 cells and 2 rejected corruptions | Passed on Linux and actual Windows: 4 cells, 8 ordinary/library outputs with round trips, 2 rejected corruptions per run; Windows synthetic checkout provenance is recorded above |
| Chromium editor/download gate | Passed: 7 downloads, 4 controls, 9 workers | Passed with the same counts |
| Firefox editor/download gate | Not run locally | Passed: 7 downloads, 4 controls, 9 workers |
| WebKit editor/download gate | Not run locally | Passed: 7 downloads, 4 controls, 9 workers |
| Required native and Wasm workflow/job matrix | Local checks do not establish CI completion | Wasm run/job and actual Windows job passed; other native checks were pending in the recorded snapshot |
| Source/package verification | Passed for the local extracted package | Passed for downloaded outer/inner ZIPs and all extracted package files |
| Local/CI package-content comparison | All 34 non-manifest assets and 68 decoded target files identical | Passed; remaining manifest differences attributed, ZIP hashes differ |
| Remote main integration and closing delivery | Not a local gate | PR #43 merged externally as `2a5a8d25` at 15:40:48 UTC while native gates were pending; [PR #52](https://github.com/CrispStrobe/ack/pull/52) tracks current closing/default-branch status |

The [fresh local API receipt](audit/2026-11-30/wasm-languages/final/local/qualification.json.gz)
uses Node 22.16.0 and Chromium 156.0.8078.79 with Playwright 1.62.0. Separate
receipts preserve the
[18 CP/M file controls](audit/2026-11-30/wasm-languages/final/local/cpm-files.json.gz),
[optimizer binary-output controls](audit/2026-11-30/wasm-languages/final/local/em-opt-binary.json.gz)
and [Chromium editor gate](audit/2026-11-30/wasm-languages/final/local/embedding-chromium.json.gz).
The local optimizer run uses actual POSIX executables. The earlier simulated
Windows diagnostic and the subsequently verified actual Windows job retain
their separate source/provenance records above.

The local compiler ZIP is **949,607 bytes**, with SHA-256
`7c0b8c000e1f413828dcabb7cc47c8a49391432cd88e0613c6ac1533ae2c1db9`.
Its extracted distribution contains 35 files totaling 3,021,742 bytes, with
68 virtual target-installation files. The
[manifest](audit/2026-11-30/wasm-languages/final/local/package-manifest.json)
and [build receipt](audit/2026-11-30/wasm-languages/final/local/build-receipt.json.gz)
bind that local package to its clean compiler source. During evidence
preservation, all 35 extracted files, all 87 API/native executable artifacts
and all seven editor downloads were rechecked against their recorded byte
counts and hashes.

The successful
[Wasm run 46448256014](https://github.com/CrispStrobe/ack/actions/runs/46448256014)
and job `141951380708` produced artifact `15394180477`, named
`ack-wasm-cpm-bf7e6db1a4ebab67bbb30ba2effad095098b6c16`. The
[GitHub metadata](audit/2026-11-30/wasm-languages/final/remote-ci/github-metadata.json)
and [download verification](audit/2026-11-30/wasm-languages/final/remote-ci/verification.json)
bind the successful job, source and downloaded bytes:

| Final-source remote artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| Outer GitHub Actions artifact ZIP | 3,036,533 | `1879dfaffb6cacef2b6ce87b8008db4689db2fbd9720b6eb56eb9eae096c81d3` |
| Inner compiler `ack-wasm-cpm.zip` | 949,600 | `b252348795967ccd769a4df69d52e987880327730443430b18192bc69ede0194` |

The extracted CI distribution contains 35 files totaling 3,021,738 bytes,
including its manifest, and 68 virtual target-installation files. Its
[manifest](audit/2026-11-30/wasm-languages/final/remote-ci/package-manifest.json)
and [build receipt](audit/2026-11-30/wasm-languages/final/remote-ci/build-receipt.json.gz)
identify the same clean source tree as the local build. Download verification
checked the actual retained executable bytes, exact hosted/native equality
and all 87 successful CI execution records; it did not rerun the downloaded
programs. Evidence preservation rechecked those 87 executable hashes, all
35 package files and all 21 editor downloads.

The [remote API receipt](audit/2026-11-30/wasm-languages/final/remote-ci/qualification.json.gz)
records Node 22.16.0 and Chromium 145.0.7632.6 with Playwright 1.58.0. Separate
editor receipts record
[Chromium 145.0.7632.6](audit/2026-11-30/wasm-languages/final/remote-ci/embedding-chromium.json.gz),
[Firefox 146.0.1](audit/2026-11-30/wasm-languages/final/remote-ci/embedding-firefox.json.gz)
and [WebKit 26.0](audit/2026-11-30/wasm-languages/final/remote-ci/embedding-webkit.json.gz),
each with seven native-identical downloads, four controls, nine workers and
no forbidden requests or page errors. The
[CP/M file receipt](audit/2026-11-30/wasm-languages/final/remote-ci/cpm-files.json.gz)
and [optimizer receipt](audit/2026-11-30/wasm-languages/final/remote-ci/em-opt-binary.json.gz)
preserve their distinct native regression gates.

The [local/CI comparison index](audit/2026-11-30/wasm-languages/final/package-comparison/index.json)
and compressed full result preserve all 34 identical non-manifest assets and
68 identical decoded target payloads. Eleven manifest differences are
attributed: seven raw native archive hashes whose packaged canonical archives
are identical, three native tool/inventory hashes, and one Emscripten banner
spelling difference with identical compiler version/source pins. The review
does not compare raw native archive bytes or claim that every native artifact
is reproducible. The two compiler ZIP hashes differ, so ZIP reproducibility
is explicitly not claimed.

The [API guide](WASM.md#regression-oracle-and-promotion-gate) gives the
reproduction commands and separates the complete API suite from the smaller
editor gate. The optimizer regression additionally checks both `em_opt` and
`em_opt2` ordinary and `-L` output, each with filename and stdin inputs and
binary payload controls. [Closing PR #52](https://github.com/CrispStrobe/ack/pull/52)
records current full native CI conclusions and documentation/default-branch
delivery status. Later results do not change the earlier external merge timing.

### Integrated results

An external actor merged [PR #43](https://github.com/CrispStrobe/ack/pull/43)
at **15:40:48 UTC on 2026-11-30** as
`2a5a8d2520d2a7b24d4d4591ccaecf62e7b08999`, while the remaining native gates
were still pending. Its Git tree,
`9b9fa305db06e2c45174af84fef7885d01496d32`, is exactly the qualified
`bf7e6db1` tree. The merge preceded completion of the full gate; it is not an
all-green-before-merge result. Existing local, Wasm and Windows receipts remain
unchanged and retain their original source/provenance boundaries.
The preserved [merge-status snapshot](audit/2026-11-30/wasm-languages/integrated-main92/merge-audit/merge-status.json.gz)
explicitly records `allGreenBeforePR43Merge: false`, including the queued or
incomplete native gates observed after the merge.

[PR #48](https://github.com/CrispStrobe/ack/pull/48) then merged as
`92e02dc9ebf543ce99da16be6b301eb18b668cb1`, Git tree
`fc89421c727e800c2379e61961444dcfc3d35f69`. It adds the `mcs51`, `stc89` and
`stc15w` platform definitions and related MCS-51/ROM-constant work. This is a
newer source boundary. The README's 21-platform table records source
inventory; the CP/M Wasm checks do not establish those new platforms' runtime
or hardware qualification.

The current-main
[Wasm run 46453096033](https://github.com/CrispStrobe/ack/actions/runs/46453096033)
and job `141968622314` passed. Artifact `15396155856`, named
`ack-wasm-cpm-92e02dc9ebf543ce99da16be6b301eb18b668cb1`, was downloaded and
independently verified against its own source, build and qualification records.
Its clean 7,882-file source tree has SHA-256
`e2b85c24571b0c16f96c11974bbc5b8a97fc653f5767981060e0869f826d870f`.
The [preservation index](audit/2026-11-30/wasm-languages/integrated-main92/index.json),
[GitHub metadata](audit/2026-11-30/wasm-languages/integrated-main92/github-metadata.json)
and [download verification](audit/2026-11-30/wasm-languages/integrated-main92/verification.json)
keep this result separate from the `bf7e6db1` implementation package.

| Integrated-main result | Status |
| --- | --- |
| Source revision | Clean `92e02dc9ebf543ce99da16be6b301eb18b668cb1`; source-tree hash recorded above |
| Wasm workflow | Run `46453096033`, job `141968622314`: passed |
| Native/Node/Chromium artifacts and execution records | Passed: 29 per host, all 87 retained executables verified, 58 exact hosted/native comparisons |
| API controls | Passed: 62 each in Node and Chromium |
| Chromium/Firefox/WebKit editor gates | Passed separately: 7 verified downloads, 4 controls and 9 workers per engine |
| Native file and optimizer controls in the Wasm workflow | Passed: 18 CP/M cells; 4 optimizer cells, 8 ordinary/library outputs with round trips, 2 rejected corruptions |
| Downloaded artifact and inner ZIP | Passed: hashes, inventories and retained-output checks |
| Comparison with the separately qualified `bf7e6db1` CI package | All 34 non-manifest assets and 68 decoded target payloads byte-identical; manifest differences attributed; ZIP hashes differ |
| Full native CI | Pending in the [recorded snapshot](audit/2026-11-30/wasm-languages/integrated-main92/merge-audit/current-main-ci.json.gz); [PR #52](https://github.com/CrispStrobe/ack/pull/52) provides current status |
| Closing documentation and default-branch reconciliation | Live status in [closing PR #52](https://github.com/CrispStrobe/ack/pull/52), separate from the already completed external PR #43/#48 merges |

| Integrated-main remote artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| Outer GitHub Actions artifact ZIP | 3,036,781 | `7a4422bea6ac6ef62cfc69146dd47842ad7c76438dfa44ce3dbf631483528722` |
| Inner compiler `ack-wasm-cpm.zip` | 949,595 | `ae183156ff90773f079b011a3fbeac4f954c709b269f31b71edb895f6b289540` |

The extracted package contains 35 files totaling 3,021,738 bytes and 68
virtual target-installation files. Its
[manifest](audit/2026-11-30/wasm-languages/integrated-main92/package-manifest.json),
[build receipt](audit/2026-11-30/wasm-languages/integrated-main92/build-receipt.json.gz)
and [API receipt](audit/2026-11-30/wasm-languages/integrated-main92/qualification.json.gz)
identify this integrated source directly. The API engines are Node 22.16.0
and Chromium 145.0.7632.6, with Playwright 1.58.0. Editor receipts separately
record
[Chromium 145.0.7632.6](audit/2026-11-30/wasm-languages/integrated-main92/embedding-chromium.json.gz),
[Firefox 146.0.1](audit/2026-11-30/wasm-languages/integrated-main92/embedding-firefox.json.gz)
and [WebKit 26.0](audit/2026-11-30/wasm-languages/integrated-main92/embedding-webkit.json.gz).
All three have zero forbidden requests and zero page errors. The
[CP/M file](audit/2026-11-30/wasm-languages/integrated-main92/cpm-files.json.gz)
and [optimizer](audit/2026-11-30/wasm-languages/integrated-main92/em-opt-binary.json.gz)
receipts retain their own regression outcomes. Download verification and
preservation checked retained bytes and execution records; they did not rerun
the downloaded programs.

The [active-input review](audit/2026-11-30/wasm-languages/integrated-main92/merge-audit/active-closure-review.json.gz)
finds that none of PR #48's 61 changed paths intersects the recorded CP/M/Wasm
dependency graph's 1,339 tracked source inputs or its 4,357 total transitive
inputs. The active source blobs and separately checked global controls are
unchanged. Its [full input inventory](audit/2026-11-30/wasm-languages/integrated-main92/merge-audit/active-inputs.json.gz)
preserves the graph/source identities and paths. That review explains why the
new MCS-51 work does not affect the selected route; it does not replace the
fresh integrated-source execution gate.

The separate [cross-revision package comparison](audit/2026-11-30/wasm-languages/integrated-main92/cross-revision-comparison.json.gz)
validates each package against its own clean revision before comparing their
bytes. Its eleven manifest differences comprise three source-identity fields,
seven raw native archive hashes with identical packaged canonical archives,
and one native toolchain inventory hash. All 34 distributed assets and 68
decoded target files are identical; neither source-tree identity nor full ZIP
identity is claimed. The preserved comparison/verification helpers and their
reproduction layout are listed in the integrated-main preservation index.

## Boundaries

The fixtures qualify integer/control-flow/string/console routes, not complete
language conformance. ACK BASIC is the historical BASIC-EM dialect. CP/M
floating-point execution, browser execution of generated CP/M programs,
additional compiler targets, disconnected startup, mobile browsers and
embedded webviews remain separate gates. Desktop Playwright WebKit is not
a claim about Safari or iOS. This work creates no release tag.
