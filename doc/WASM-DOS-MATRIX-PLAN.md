# DOS86 execution in the WebAssembly target matrix

**Status: qualified at `7da0314f` and delivered at observed `5c3d21e9`.** The prerequisite
[delivery](WASM-DELIVERY-2026-12-02.md) is complete; the
[continuation record](WASM-DOS-MATRIX-2026-12-03.md) tracks this separate scope.
The [independent full-artifact audit](audit/2026-12-03/dos86-matrix/remote-7da0314f/summary.json)
passes all **24 existing `msdos86` matrix cells** in native, Node, Chromium,
Firefox and WebKit reports. The
[delivery review](audit/2026-12-03/dos86-matrix/delivery-review/completed-delivery.json)
records the external PR #125 merge, the exact reviewed tree and both remote
refs already aligned at that checkpoint.
The completed scope is
six languages, two unchanged fixtures each, at `-O0` and `-O1`.
No additional fixtures or compiler/runtime repairs were needed.

## Shared-toolchain continuation — 3 December 2026

The [shared roadmap](SHARED-TOOLCHAIN-ROADMAP.md) reuses this completed DOS86
adapter and its failure controls. SC01/SC08 must keep artifact format, DOS ABI,
language/width profile and execution stage distinct. SC03 adds semantic/ABI
and stack-budget cases; SC04/SC05/SC07 preserve provider/dependency identity and
exact consumer receipts. SC02/SC06 session/debugger work must retain actual
guest termination and the existing output/error checks.

Planned EM01–EM06 consumer work reaches DOS86 only after the EM44/Linux i386
pilots: compile for the actual small-memory profile, link matching startup and
runtime helpers, then execute unchanged expected-output fixtures. W64-1/W64-4
may supply exact64 helpers with measured code/stack/memory cost; they do not
widen DOS86 pointers. W64-2/W64-3 wide-address/native64 platforms remain
separate contracts. ACK owns compiler/runtime changes; consumer projects own
their generated modules and downstream pin acceptance.

**Done for a new DOS86 increment:** source/native/Wasm artifacts and named
consumer programs pass this adapter plus mixed-ABI, overflow, resource-limit,
wrong-output and stale-artifact controls. Preserve the completed historical
receipts; requalify any changed compiler/runtime source before promotion.

## Desktop and EM delivery boundary

The current shared reconciliation is main `bb0d1663` on 3 December 2026;
the public EM22/EM44 API, publication gate and instruction budget are merged. The
[desktop milestone](SHARED-TOOLCHAIN-ROADMAP.md#integrated-em44-and-desktop-delivery)
does not change this DOS86 source-bound 24-cell receipt or execute DOS in the
full EM runner.

- [ ] SC04/SC05/SC07/SC08: package DOS86 compiler/runtime assets in named
  desktop SDKs and `.COM` application releases only with exact source/profile/
  provider identities, installed/relocated compilation and this guest adapter's
  actual output/status controls. Distinguish temporary CI downloads from
  durable signed/verified releases; classify test engines as optional/reference.
- [ ] EM01/EM03/EM06: qualify external consumer modules for DOS86's actual
  widths, startup and C/runtime conventions. Merged EM22/CP-M and native
  pc86 qualification do not establish a DOS86 ABI or browser DOS execution. A passing full
  EM44 consumer is a useful semantic oracle, not the DOS86 executable.
- [ ] SC02/SC06, W64-1/W64-4: carry bounded session/debug metadata and exact64
  helper tests into this route only with measured memory/stack and guest
  error/status evidence. Preserve pointer limits and wrong-output/timeout/
  stale-file controls. Wide-address and modern native64 OS ports stay separate.

**Done:** the named extracted SDK produces the same qualified DOS86 behavior
and the consumer independently accepts it. The canonical six-cell host matrix
and this DOS guest matrix remain separately reportable dimensions.

## Historical source and observed gap

This inventory describes compiler source
`4c9ee7a2d19df66f12568a034bdc3f3c14e91806`, tree
`e27db8a8af3c55047fb039f924e5cc19737e8903`. Its
[full WASM run](https://github.com/CrispStrobe/ack/actions/runs/46960853697)
and [independent artifact audit](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/wasm/completed-main/README.md)
identify artifact `15659160158` (195,957,982 bytes; SHA-256
`18266504fe1decb81f700dc85b6e091ff7254762972f9d35aa914ca79b78f772`).
Its ZIP member `wasm/targets/chromium/qualification.json` records the following
unexecuted cells in each native, Node and Chromium matrix. The reason for every
row is `no execution runner qualified by this harness`.

| Target | Unexecuted cells per host matrix |
| --- | ---: |
| `minix68k` | 28 |
| `msdos386` | 28 |
| `osx386` | 28 |
| `osxppc` | 28 |
| `msdos86` | 24 |
| `pdpv7` | 24 |
| `rpi` | 24 |
| **Total** | **184** |

At this baseline, the full matrix has 592 cells, with 408 checked executions and
184 explicitly unexecuted cells per host. All 24 DOS86 artifacts already
compile and match native bytes. Passing their new execution gate would leave
160 unexecuted cells. That objective is now observed at separate source
`7da0314f`, with 432 checked executions per host; the baseline receipts retain
their original 408/184 counts.
The [retained receipt bundle](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/wasm/completed-main/retained-receipts.tar.xz)
also contains `wasm__targets__chromium__qualification.json` for replaying this count.

## Reuse the established DOS execution contract

Add the runner through `runner_catalog()` and `execute_artifact()` in
[`scripts/test-wasm-targets.py`](../scripts/test-wasm-targets.py). Reuse or extract
the protocol from [`scripts/test-occam-dos.py`](../scripts/test-occam-dos.py)
and [`tests/occam/dos-runner.s`](../tests/occam/dos-runner.s); preserve that existing gate.
The same artifact's `wasm/occam-dos/qualification.json` records 64/64 passing
DOS Occam cases across DOS86/DOS386, including deliberate failures. Those
results qualify that suite, not the general matrix's unexecuted cells.

Build `RUNNER.COM` with native `ack -mmsdos86` from the existing launcher source.
For each hashed emitted artifact, use a fresh directory and copy it as `TEST.COM`.
The launcher captures stdout/stderr separately and writes the actual DOS
INT 21h/AH=4Dh termination word to `RESULT.BIN`. Require bounded emulator
completion, host exit zero, **exact guest result `00 00`**, exact expected
`STDOUT.TXT`, and an existing empty `STDERR.TXT`. DOSBox's host exit code alone
cannot establish guest success. Preserve these files and the launcher/configuration identities.

Keep fixture bytes and text from `scripts/test-wasm.py::cases()` and
`scripts/test-wasm-targets.py::fixtures()` unchanged, including existing `CPM`
labels. Normalize only CRLF to LF; never trim whitespace. For example, BASIC
requires `BASIC sum= 91 factorial= 720 \n` and Fortran requires
`Fortran sum=  91 product= 720\n`. Wrong diagnostics/output must fail even when
the language runtime returns zero. This scope adds no floating-point qualification.

## Dependencies and provenance

Reuse [`scripts/fetch-dos-test-deps.py`](../scripts/fetch-dos-test-deps.py) and its
[pinned manifest](../tests/occam/dos-test-dependencies.json), already used in WASM CI.
The matrix step must source `.obj/wasm/dos-test-deps/env.sh` again: exports from
an earlier Actions step do not persist. Keep DOSBox-X and CWSDPMI as external
test dependencies, outside delivered compiler/application packages. DOS86 does
not need CWSDPMI; DOS386's protected-mode integration is a separate next scope.

Record compiler/source/package, harness, launcher, emulator and dependency
identities separately. A new harness branch must satisfy the existing strict
source/package checks with matching fresh receipts. A preliminary replay of
retained `4c9ee7a2` binaries must keep their original compiler identity and
identify the new execution harness independently. Do not relabel old results.

## Completion gates

- [x] Recheck current PRs/branches; keep the existing delivery and 8051 work separate.
- [x] Implement the shared DOS86 adapter without changing the existing fixtures.
- [x] Preserve the existing DOS suite and add real guest-failure, wrong-output,
  missing/stale-result and timeout rejection controls.
- [x] Execute all 24 native and Node cells; diagnose any actual failures before promotion.
- [x] Execute the unchanged DOS86 artifacts from Chromium, Firefox and WebKit,
  retain exact output/status evidence, and pass applicable CI on the integrated source.
- [x] Update matrix counts only from complete receipts, retaining the other targets' exclusions.
- [x] Verify completed PR #125 integration and main/default alignment at
  `5c3d21e9`, preserving qualified source and package identities.

These are native DOSBox executions of emitted bytes, not browser-side DOS
execution, mobile/webview support, physical hardware or language-wide conformance.
