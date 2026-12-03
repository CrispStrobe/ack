# Remaining hosted-matrix target execution

Status: originally scoped at `ea20570b`; publication preflight on 3 December
2026 observed `main` at `13eee468` after DOS386 #128 merged, with `default`
still at `ea20570b`. DOS386 PR #126 was already merged; its
[qualifying source `51c3e61b`](WASM-DOS386-MATRIX-2026-12-03.md)
records 132 excluded execution cells across the five targets below. Open
[PR #127](https://github.com/CrispStrobe/ack/pull/127) implements a bounded
native MINIX68K C pilot; review its exact source, four existing C cells and
controls before promotion. It is not merged and does not qualify the full
28-cell MINIX matrix. Merged DOS386 #128 retains its separate source and
downstream-runtime gate; the preceding matrix and published `4c9ee7a2` package
do not qualify its changed loader. Compilation and hosted/native artifact
comparisons retain their own evidence; this update adds no execution results.

## Existing evidence and missing execution environments

The [matrix runner catalog](../scripts/test-wasm-targets.py) has no application
execution adapter for these targets. Existing host-side contracts, links and
instruction-helper tests do not supply one.

| Target | Existing matrix cells | Repository starting point | Missing application execution contract |
| --- | ---: | --- | --- |
| `minix68k` | 28 | The [Linux68K runner](../plat/linux68k/emu/build.py) already builds a Musashi CPU core. MINIX has its own [converter](../plat/minix68k/cv/cv.c), [startup](../plat/minix68k/boot.s) and [message trap](../plat/minix68k/libsys/_stsndrec.s). | A MINIX executable loader, exact startup memory/stack and target message/syscall implementation. The existing [Linux simulator](../plat/linux68k/emu/sim.c) loads ELF and implements Linux calls. |
| `osx386` | 28 | [Target description](../plat/osx386/README) and existing Mach-O converter, startup and system library. | An i386 environment for the emitted Mach-O program and its Darwin BSD syscall contract. |
| `osxppc` | 28 | [Target description](../plat/osxppc/README) documents static Mach-O output and direct BSD calls. | A PowerPC environment implementing the matching loader, startup and syscall contract. |
| `pdpv7` | 24 | [Occam qualification](../scripts/test-occam-pdpv7.py) checks real target links and host-side V7 adapter requests. | Actual PDP instruction execution with the V7 executable, process and syscall interfaces. Existing host contract success is explicitly separate from PDP execution. |
| `rpi` | 24 | [VC4 helper tests](../scripts/test-vc4-runtime.py) execute a bounded instruction subset; [Occam UART checks](../scripts/test-occam-rpi-host.py) run host-side protocols. | Full application boot, memory, MMIO/UART and observable termination. The [target description](../plat/rpi/README) identifies VideoCore IV, PIC loading and the 128-KiB memory requirement. |

The cell counts come from the unchanged advertised language profiles: two
fixtures at `-O0` and `-O1`, with seven languages for the first three targets
and six for the last two. They are scope counts, not new execution results.

## Proposed next increment: a MINIX68K pilot

MINIX68K is the most bounded candidate identified in this repository because
the CPU implementation already exists. This is a scope-selection judgment,
not evidence that its ABI is implemented or that an existing Linux runner can
execute a MINIX program unchanged.

Start with a separately named native runner and the existing C `hello` and
`integers` artifacts. The first review should cover:

1. Load the converter's actual 32-byte big-endian header, code/data/BSS and
   relocation records, with explicit bounds and malformed-image rejection.
   Preserve the emitted bytes; do not convert the test program to Linux ELF.
2. Derive initial registers, memory and argument/environment stack from the
   startup selected by [the platform build](../plat/minix68k/build.py).
   Historical alternative startup files must not silently replace it.
3. Implement and document the required `trap #0` SEND/RECEIVE/BOTH message
   behavior, including the actual [write](../plat/minix68k/libsys/_write.c),
   break/heap and exit routes used by linked target programs. Unsupported
   operations must produce explicit failures with retained diagnostics.
4. Observe real guest termination and exact stdout/stderr under instruction
   and wall-clock bounds. Independent guest controls must reject nonzero
   status, wrong output, stderr, timeout, invalid memory and unsupported calls.
   Host process success alone cannot establish guest success.

Retain executable, loader/CPU, configuration, source and raw result identities.
The pilot qualifies only the implemented application ABI and exercised
operations; it adds no complete MINIX operating-system or hardware claim.

## Expansion and stopping conditions

Only after that pilot passes should the adapter execute the 28 existing
MINIX68K cells across all seven language profiles. Keep every fixture,
expected output and optimization level unchanged. If a runtime operation or
target defect blocks a cell, preserve its failure and scope the repair before
promoting the complete target. Do not remove the cell or replace its expected
output with the observed result.

Then require a clean source-bound native/Node build, the three browser-hosted
compiler comparisons and actual target execution, independent retained-byte
verification, applicable CI and guarded delivery. Browser-produced artifacts
would execute in the native target runner; browser-side MINIX execution would
be a separate feature. Keep the existing Linux68K, DOS, CP/M and offline gates
intact throughout.

Darwin, PDP V7 and VideoCore remain separate scopes. Selecting a CPU core or
passing host-side contract tests cannot close their application execution
requirements. Mobile/webview and physical-hardware qualification also retain
their own gates in [PLAN.md](../PLAN.md).

## Shared EM/64-bit program and ownership

This plan covers missing execution of **existing** advertised targets. The
[shared roadmap](SHARED-TOOLCHAIN-ROADMAP.md) adds EM01–EM06 and W64-1–W64-4
without changing these 132 exclusions or treating new native64 platforms as
already present. ACK owns loader/runtime contracts and tests; Cowgol/CrispBASIC
own their language modules and supplier adoption; downstream machine owners
own independent implementation and environment evidence.

- [ ] SC01/SC08: keep model, ISA/OS, language, image format and evidence stages
  explicit; generate current status only after retained runtime receipts pass.
- [ ] SC02/SC03/SC06: share service, semantic, trap/resource and source-debug
  protocol tests while respecting each target's actual process/clock/file ABI.
- [ ] SC04/SC05/SC07: identify optional runner/CPU libraries and reference tools
  separately from delivered compiler/application payloads; bind their versions,
  notices and configuration to exact source/artifacts and failure controls.
- [ ] EM01/EM06: use external frontend/native ABI fixtures only after the
  EM44/Linux i386 pilot; none bypasses the missing loader/startup/message/OS
  services described here. EM02–EM05 consumer/browser work has its own gates.
- [ ] W64-1/W64-4: qualify exact64 values/helpers for each feasible existing
  model with bounds and conversion tests. W64-2's format/model extension and
  W64-3's Linux x86_64/AArch64 platforms are separate planned increments;
  legacy Darwin/PDP/VideoCore qualification does not follow from those ports.

**Done:** each promoted existing target retains unchanged fixture expectations,
actual guest output/termination and malformed-image, unsupported-service,
timeout and provenance controls. A scoped C pilot cannot promote other
languages, full OS behavior, browser guest execution or physical hardware.
