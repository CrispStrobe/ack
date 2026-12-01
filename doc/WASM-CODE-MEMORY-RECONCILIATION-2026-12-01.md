# WASM code-memory integration — 2026-12-01

The other 8051 session merged PR #96 into main at
`f3c8709f608602c0c4301aea494694899daef657`, then integrated it into the canonical
WASM branch at `52d106741e87c04c917cbf7431690a6686260524` (parents `6e2c31b4` and
`f3c8709f`). This continuation adopts that integration. It preserves the code
window implementation and the existing 32-byte interrupt reservation, Pascal
buffer profiles, `0xb0` small-board DATA+BSS limits, portable emitter, strict
capacity classification and retained CI evidence.

## Output-buffer integration defect

The merge retained `emitf` and its explicit procedure buffer but introduced 13
new assembly-writing `printf` calls: two in `mach/i51/be/be.c` and eleven in
`mach/i51/be/ra.h`. Those calls bypass the buffer while procedure assembly is
being captured for the peephole pass. The symbol-address helper uses that path
even without `-c`, so emitted instructions can precede their procedure on
ordinary targets as well as code-window targets.

The correction routes those assembly writes through `emitf`. It leaves the
incoming code-memory algorithms and their instruction strings unchanged.
The assembly regression retains all earlier controls and adds explicit
code-window and library-mode coverage with independent placement assertions;
matching two compiler outputs alone would not detect a shared ordering defect.

The first controlled check rebuilds native backends before and after the
13-call correction using unchanged retained reader/support libraries. With the
code window disabled, the corrected backend matches the previously qualified
`c8d8746c` WASM backend in all 75 existing assembly controls. Adding the unfixed
`52d10674` backend as a comparison fails 16 of those 75 controls. The original
failed outputs are retained. This establishes ordinary-mode byte compatibility
and reproduces the integration defect; it is not fresh code-window package
qualification.

The default gate now has 87 controls: the original 75 plus 12 code-window
cells (`-c` and `-c -l`, two optimization settings, three backend modes).
Each emitted code-window output receives 15 independent placement/data
assertions. The corrected native backend passes all 12; the unfixed merge is
rejected in all four buffered/default cells, while its eight unbuffered/legacy
controls pass. The [controlled summary](audit/2026-12-01/code-memory-reconciliation/prototype-summary.json)
and [raw before/after evidence](audit/2026-12-01/code-memory-reconciliation/prototype-evidence.tar.xz)
retain the exact commands, source/tool hashes and original failures. Fresh
native/WASM byte comparisons for this code-window group remain required.

Two documentation conflicts also required correction: the small-board reserve
is still 32 bytes, and the hardware stack contains saved registers and spills
in addition to return addresses. PR #96's original small-board measurements
used a different reserve, so its capacity promotions require fresh proof here.

## Preserved qualification boundary

The preceding complete package is bound to clean `c8d8746c`, before PR #96.
It passes the full native/Node matrix: 592 compilations per host, all 592 byte
comparisons, 408 checked executions per host, and 184 explicitly unexecuted
cells per host. Its 75 assembly controls and 12 MIPS repeatability controls
also pass. The package, manifests, build log, all 1,184 retained matrix outputs,
raw receipts and independent artifact audit are archived on the
[evidence branch](https://github.com/CrispStrobe/ack/tree/29ab41a0e7ae955f8e9714c8786f0c968d10f5a9/doc/audit/2026-12-01/main-reconciliation/current).

Those results do not qualify the new code-memory implementation. Current
source/package identities, fresh execution results and required CI remain
tracked in [PR #68](https://github.com/CrispStrobe/ack/pull/68) and its stacked
[MIPS continuation](https://github.com/CrispStrobe/ack/pull/93). Physical-board,
mobile and embedded-webview qualification remain separate.
