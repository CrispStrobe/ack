# Algol 68 uses real invocation frames

The restored 4/4 Algol compiler now emits a normal entry procedure that retains
the original C arguments and calls the Algol body with its complete invocation
metadata. The body declares its actual local storage. Startup records its real
local base and the original argument base; it never relocates LB or a return
status block into global data.

Historical global-variable offsets are rebased through one pointer cell to the
real main frame. This preserves global access and standard-prelude state across
nested calls while making the layout valid for the checked EM interpreter.
The existing external-file adapter still receives the genuine argc/argv/envp
block. The compiler explicitly exports the pointer cell, including programs
with no user global references.

## Intermediate lexical levels

A new nested-procedure fixture exposed another old assumption: `SETNSTAT`
constructed fictitious frame addresses when a procedure did not capture all
its enclosing levels. Checked EM correctly rejected LPB on those addresses.
The runtime now creates real recursive activations, links them into the static
chain, and returns through a correctly sized opaque copy of the RNSTART return
block. The size is retained in an argument slot, so adjusting SP and pushing
copy operands cannot overwrite it. No interpreter check is weakened.

The fixture verifies a three-level nested procedure with captured outer
parameters, a pure nested procedure that omits intermediate environments, and
a noncapturing procedure returned from a creator that has already exited.
Its exact output is `nested:55:49`. The prior fabricated-frame trap and its
full diagnostic listing are preserved alongside the successful receipts.

## Qualification and build integration

The source-bound audit at `doc/audit/2026-12-01/a68-real-frames/` records
**60/60 passing runtime cells**: full checked EM44 plus Linux i386, m68k,
PowerPC and MIPS, at O0 and O1. Each target rebuilt all 119 historical runtime
objects. The cells cover hello, 18 arithmetic/string/array/real checks, an
incorrect arithmetic expectation, nested/returned procedures, and actual
integer/real input through all five transput entry points with changed-input
oracles. All stdout bytes and process statuses are checked.

The complete source bootstrap also reran all five paired initialization passes
and rebuilt the actual nine-module compiler as EM44, without a target CPU
emulator. Linux MIPS joins the normal Algol build profiles and driver recipes.
Its separately repaired MCG backend is a prerequisite. The installed archives
include the external-file adapter as a 120th member.

`scripts/test-a68-runtime.py` now includes the nested fixture alongside the
existing input and source-rejection controls: 16 controls per target. The final
combined package repeats that installed-driver gate and native/Wasm artifact
comparison. The previous normal staging remains unchanged; the new component
staging binds the rebuilt image, initialization data and five target archives.

The checked VM still reports shadow diagnostics for deliberate raw-address
operations and opaque return-block movement. Stack, frame, pointer and program
counter violations continue to trap. These successful executions do not claim
that every shadow warning has been eliminated.

The main-frame change is an internal compiler/runtime ABI change: rebuild the
Algol image and its target archives together. The wrapper CLI, init-image path,
source suffixes and public language interface are unchanged. Darwin and DOS
remain subject to their existing final-artifact linking qualification; this
report claims execution only for the five targets listed above.
