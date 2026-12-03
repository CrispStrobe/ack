# Remaining hosted-matrix target execution

Status: the bounded MINIX68K C pilot is the active implementation scope.
The [DOS386 delivery](WASM-DOS386-MATRIX-2026-12-03.md) completed at `ea20570b4`;
its [delivery receipt](audit/2026-12-03/dos386-matrix/delivery-review/completed-delivery.json)
verifies both remote refs and the exact reviewed tree. The following assessment
was based on repository source reviewed at `51c3e61b`. Its source-bound full qualification
now records 132 excluded execution cells across the five targets below. Compilation and
hosted/native artifact comparisons retain their separate qualification.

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
