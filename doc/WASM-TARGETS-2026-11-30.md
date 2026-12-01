# WebAssembly target expansion — 30 November 2026

## Scope and delivery status

This continuation expands the existing four-language WebAssembly compiler from
CP/M to the feasible language/platform combinations in all 21 maintained ACK
platform definitions. The existing native `ack` driver still selects compiler
stages, libraries and executable formats. A target selection changes that
driver's `-m` argument; it does not translate through another compiler.

**Status: implementation saved; combined remote qualification in progress.** Native platform
build and exploratory results below precede the final integrated package. They
are not current-candidate browser or hardware qualification. The development
branch is `work/wasm-all-targets-20261130`; [PR #63](https://github.com/CrispStrobe/ack/pull/63) tracks the combined candidate and its required checks.

The intended supported matrix contains **75 language/platform pairs** (78 before
Modula-2/BASIC on stc12 and BASIC on stc15 were found not to fit; see below) and two
optimization settings, `-O0` and `-O1`. Every advertised pair must pass the
native/hosted artifact comparison before this expansion is considered qualified.

| Platforms | Languages planned for the package | Qualification boundary |
| --- | --- | --- |
| `cpm`, `em22`, `emvm`, `linux386`, `linux68k`, `linuxmips`, `linuxppc`, `mcs51`, `minix68k`, `msdos386`, `msdos86`, `osx386`, `osxppc`, `pc86`, `pdpv7`, `z80bench` | C, Pascal, Modula-2, ACK BASIC | Fixed-fixture native/Wasm linking and artifact identity; execution recorded separately |
| `stc12` | C, Pascal | Modula-2 and BASIC runtime data exceed 1 KiB of xdata (programs stop at reset) |
| `stc15` | C, Pascal, Modula-2 | BASIC's runtime needs about 3 KiB of data; 1,792 bytes of xdata |
| `stc89` | C, Pascal | Integer-only C and compact Pascal console fixtures within the 8,192-byte image limit |
| `stc15w` | C, Pascal | Integer-only C and compact Pascal console fixtures within the 8,185-byte image limit |
| `rpi` | C, ACK BASIC | VideoCore IV GPU output; not ARM or RP2040 firmware |

The machine-readable package catalog is [wasm/targets.json](../wasm/targets.json).
It declares supported languages, output suffixes, optimization settings,
resource limits and stage closures. Unsupported combinations fail explicitly;
an untested or failed cell must not be relabeled as supported to complete a table.

## Reconciliation before implementation

The work starts at main `53d71eeb67932fcbe3b0c3cb05d85fce126f8e71`, including
the CP/M runner from PR #57 and the C runtime additions from PR #62.
The offline implementation and its qualification documents were already
included by the merged runner stack.

PR #55's remaining head `24be9949d40c6f69933942a185207412c9ec1bf2` is only a
reconciliation commit. Both parents (`848203c3` and `148dbc97`) are already
ancestors of the starting main. Comparing every tree entry found zero files
whose mode/blob differed from both parents. Its older apparent three-dot diff
must therefore not be replayed over subsequent i51 improvements.

Checkpoint `3b2b50e904572050a2585e21ae5be940d003e95d` preserves both histories
with the exact starting-main tree
`dda890e5633e02f176e80663a2c82bf2dde85c7d`.
Concurrent i51 PRs #60 and #61 merged to main as `f6f2c895` and `5901b0d3`.
Both are included in the combined candidate with their exact backend/runtime
content and original histories. Final qualification covers the resulting source.

PR #64 (`26f645669aea6ddf3ffa4ec3f2245f3bd9fb8dc0`) arrived during
qualification with a two-deep i51 held-stack optimization. Its ten paths are
disjoint from this continuation's edits and have been reviewed and included
with their original history in the candidate. It changes the shared backend
and matching runtime together. The final package therefore rebuilds both and
remeasures small-board capacity; earlier source-bound package results do not
qualify this combined code. Its separate pending checks are not assumed green.

PR #57 was merged externally at **2026-11-30 18:32:53 UTC** as
`bb92962bf7f088d4aeb8e8c35edb5b572d602462`.
At the reconciliation snapshot its full native workflow still had a queued
macOS job. This is not an all-green-before-merge result. Earlier receipts retain
their original source identities; the new combined candidate needs its own
applicable gates. The compatibility branch is `default`; there is no `master`.

## Measured feasibility and remaining exclusions

Before the local execution environment disconnected, the native build completed
all 21 platform runtimes. An exploratory four-language hello-program matrix at
`-O0` and `-O1` linked **152 of 168 cells**. Subsequent small-program probes
explain the exclusions rather than treating every failed hello as a missing
compiler.

- On `stc89` and `stc15w`, a small integer C program links, while the
  standard `puts` hello exceeds the 8 KB image budget. Pascal hello links.
  Even an empty Modula-2 program needs about 10.3 KB of code and BASIC
  `10 END` needs about 17 KB with the current runtimes. Those two languages
  are excluded on those two concrete parts. Increasing the advertised flash
  limit would not make the programs fit the actual hardware.
- `rpi` C and BASIC hello programs link. Pascal needs the missing
  `.trap` helper, and Modula-2 also needs missing set/array helpers in the
  VideoCore runtime. Those two routes remain excluded. Implementing them
  requires separate backend/runtime and execution qualification.
- The repository contains historical Algol 68, Fortran and Occam sources.
  Their presence alone is not a maintained driver/build/runtime route.
  The current expansion follows the four frontends built by the maintained
  common compiler target.

These observations are exploratory evidence, not final package receipts.
The final matrix must reproduce the supported profiles and preserve negative
controls for unsupported requests.

### Reproduced small-board capacity boundary

A fresh clean build of `3d0a9a11c7046fc6faf088076ca6d5e7fb3b608d`
completed all 21 native targets and all 54 hosted compiler modules. Its full
native fixture preflight compiled 310 of 312 cells and passed all 80 configured
CP/M and Linux executions. The two failures were the ordinary Pascal integer
fixture on `stc15w`, at both optimization levels: its image needs 8,246 bytes,
61 bytes beyond that target's 8,185-byte loader limit. The same fixture fits
`stc89`. The loader correctly rejects the oversized image.

This first measurement led to an explicit `compact-console` qualification
profile for `stc15w` Pascal. It retains the fitting hello fixture
and adds [compact-integers.p](../tests/wasm/pascal/compact-integers.p), which
exercises a loop, integer multiplication, a function, a procedure with a
variable parameter, and a checked result before fixed console output. This
program occupies 7,658 image bytes on `stc15w`, leaving 527 bytes of code
space in the measured build; its expected output also passes on both native
EM runners at both optimization levels. The original nested-procedure and
formatted-integer fixture remains unchanged. Its use on `stc89` was subsequently
remeasured after integrating PR #64, as described below; all larger advertised
Pascal targets still require it.

The [capacity evidence](audit/2026-11-30/wasm-targets/stc15w-pascal-capacity.json)
preserves the original rejected commands/diagnostics and the compact-program
probe with their exact source and artifact identities. This profile describes
tested resource limits, not another Pascal dialect or a guarantee that larger
programs fit. The updated package must still pass native/hosted comparisons;
the earlier failed matrix is not a qualification pass.

After the reviewed i51 integration, clean `d19ad9be` reproduced the expected
capacity risk: the full Pascal integer fixture grows to 8,201 bytes on `stc89`
and 8,296 on `stc15w`. Both loaders correctly reject those images. The compact
fixture fits at both optimization levels: 7,609/8,192 bytes on `stc89` and
7,704/8,185 on `stc15w`. The [combined-source capacity receipt](audit/2026-11-30/wasm-targets/pr64-capacity.json)
records checksummed Intel HEX decoding, contiguous image ranges, exact source
and staging identities, accepted fixtures and the rejected full fixtures.
Both small boards now explicitly advertise the compact Pascal console
profile. The other 18 Pascal targets retain the ordinary full fixtures.

Execution on the 8051 targets (2026-12-01): `scripts/test-wasm-targets.py
--emu8051-run` runs the outputs of `stc12`, `stc15`, `stc89`, `stc15w` and
`mcs51` on emu8051-stc's runner (the exit status is the byte after the UART
output), and CI builds that runner. On `stc89` and `stc15w` the compact
Pascal fixture used to stop with exit status 0xED before printing: its data
and EM stack did not fit 256 bytes of xdata. Main's PR #91 (a shorter Pascal
write path, a 16-byte heap gap and interrupt stack, a 1-byte Pascal buffer
on those parts) made it fit, so it now prints `Pascal arithmetic ok` there.

### Host-width defects found by the complete matrix

The completed `3d0a9a11` Node, Chromium, Firefox and WebKit sweeps produced
identical hosted bytes for all 310 compilable cells. Of those, 64 did not match
the native oracle: 52 Pascal cells across 13 targets and 16 MINIX68k cells,
with four cells in both groups. Every configured execution still passed, so
execution alone would not have detected these layout defects.

- The Pascal frontend's ordinary file record used the compiler host's
  `sizeof(struct file)`. The repair calculates every file record from target
  integer/pointer sizes and alignment, with a target-independent 1024-byte
  default buffer and the existing explicit `-B` overrides. The focused
  regression checks text and large typed files for all three target data
  models, explicit buffer settings, and malformed options. The actual C
  runtime's file size and buffer offset were independently checked for all
  21 platforms.
- The MINIX68k converter wrote a host `long[8]` header, yielding 64 bytes
  on LP64 instead of the format's required 32. Its first relocation also
  used a host-width store, and the relocation allocation did not reserve
  enough space for its terminator or large gaps. The repair serializes
  fixed-width big-endian bytes and streams the relocation encoding. Direct
  converter controls compare against independent expected header, payload
  and relocation bytes in both native and Wasm builds.

These are compiler/converter repairs, not artifact normalization or relaxed
comparisons. The [before-fix evidence](audit/2026-11-30/wasm-targets/host-width-regressions.json)
keeps the failed matrix separate from the corrected-source qualification.

## API and editor behavior

The public request adds `target`, defaulting to `cpm` for existing
applications. The target's default artifact filename and suffix come from the
package catalog. Language inference, copied source buffers, fresh workers,
bounded diagnostics, cancellation and parent-side deadlines remain in place.

```js
import { createCompiler, getCompilerCapabilities } from "./ack-wasm/ack.mjs";

const capabilities = await getCompilerCapabilities();
const compiler = createCompiler();
try {
  const result = await compiler.compile({
    target: "linux386",
    language: "c",
    files: { "main.c": "int main(void) { return 0; }\n" },
    optimize: 1,
  });
  console.log(result.target, result.filename, result.artifact);
} finally {
  compiler.dispose();
}
```

The packaged editor offers target and language selectors and downloads the
resulting executable/image. Changing target preserves edited source, including
when that target does not support the selected language. An explicit Load
example action supplies the small integer C starter for constrained boards. Its Run action remains available for CP/M, which
has a bundled 8080 worker. Compiling a Linux, DOS, EM, GPU or MCU artifact does
not imply that the browser contains a runner for that target.

The offline package inventory continues to validate sizes and hashes before
reporting readiness. The larger catalog needs a bounded larger file count,
while the total package byte limit remains enforced.

## Qualification contract

The new target gate must record, for every advertised language/platform/
optimization/fixture cell:

1. Native source acceptance and complete link result.
2. Actual Wasm compilation through the public worker API.
3. Exact artifact bytes compared with the native result.
4. Execution outcome only when an independently configured runner is present.
5. Exact source, package, native-tool, fixture, artifact and engine identities.

Existing CP/M compiler, bounded application runner, editor, cold-offline and
update-lifecycle gates remain required. Native Linux/macOS/Windows, cuf64 and
the existing Brickwright matrix remain applicable. Skipped duplicate workflow
jobs are not execution passes, and queued macOS jobs are not green.

The local environment interruption happened after the API's 33 focused controls
passed, before an integrated all-target Wasm package was built. Recovery uses
separate remote source checkpoints, all read back and verified, followed by
combined GitHub CI. The recovered package's all-target native/Wasm build has
passed its build step; its earlier API and the final combined qualification
remain separate source boundaries. The subsequently restored local environment
also built clean `3d0a9a11`, reproducing the capacity boundary above. Its archive
SHA-256 is `17dd0dc7c37c4ec4fdb38649b8f0b7bb647315da8c5c571944e1a29565f265ea`
and manifest SHA-256 is
`be510cc7d174026dbf588636f08f70695460bdcb6f018ba92a75d3d3ba19e6c3`.
No local development result substitutes for the final remote gates.

## Remaining work after this expansion

Physical mobile devices, embedded webviews, full language conformance,
additional browser-side target runners, and native Wasm application output
remain separate capabilities. Existing target backend/runtime limitations
remain visible even when the hosted compiler produces native-identical bytes.
