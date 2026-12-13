# The wide model as work items (PLAN P2-3 / P3 wave D)

Owner decision, 6 December 2026: **adopt EM44W (`w=4`, `p=8`)** and start it
after the stack that is in flight lands, gated on the spike in W1. The
reasoning is in `doc/WIDE-MODEL-DECISION.md`; this file is the work.

Nothing here is a delivery date. Each item names what it produces, what must
be true before it starts, and the check that proves it is done. An item is
finished when its check runs in CI or in the target matrix, not when the code
is written.

| ID | Item | Produces | Starts after | Done when |
| --- | --- | --- | --- | --- |
| W1 | Spike: one 8-byte-pointer program on AArch64 | A hello + printf program with `p=8` linked against a wide EM library and run under `qemu-aarch64`, plus a written verdict on the estimate | This stack (#193, #195, #202, #207, #208, #213, #214, #215, #216) merged | qemu prints the expected output; the verdict says go/no-go and revises the 8–12 week estimate |
| W2 | Object format and the shared tools | `O_STAMP_WIDE`, `RELO8`, the size gates in `util/ass`, `util/int` and `util/led`, and a refusal for a wide image met by a narrow tool | W1 = go | The two-object byte oracle, independent 4/8 loadfile decoder, shared-interpreter call and startup witnesses, narrow refusals and compatibility checks, and `spec-check.py` pass. Document the supported scope separately from production qualification. |
| W3 | Optimizer | `util/ego`'s pointer paths exercised by 8-byte pointers (the two-word path exists for `w=2, p=4`; it has never seen 4/8) | W2 | The egg file and the emitted code agree for a program with pointer arithmetic, pointer parameters and pointer arrays |
| W4 | C data models and headers | LP64 and LLP64 selected by the platform descriptor; `size_t`, `intptr_t`, `ptrdiff_t`, `INT_MAX`, `LONG_MAX`, `printf("%zu"/"%p")` correct per model | W2 | A probe program prints the same widths as the host `cc` on Linux (LP64) and, in the Windows job, as `mingw` (LLP64); a wrong `long` size fails a test rather than a program |
| W5 | AArch64 backend and `plat/linuxarm64` | `mcg` AArch64 backend, ELF64 writer, SysV AArch64 platform: UART/console first, then the C library | W3, W4 | The target kit runs on `qemu-aarch64` with exact output; sizes, stack and cycles recorded; one matrix entry |
| W6 | x86-64 backend and `plat/linuxamd64` | `mcg` x86-64 backend (with the W64-2/W64-3 wide models), ELF64 platform | W5 (the second backend is cheaper than the first) | As W5, under `qemu-x86_64` and on this Mac's Rosetta-free host where possible |
| W7 | Windows x64 | PE32+ writer (extend `apelod`), LLP64 descriptor, `plat/win64` console platform | W6 | The Windows job builds the images and runs them natively, the way `plat/win32` already does |
| W8 | macOS arm64 and x86-64 | Mach-O 64 writer with an ad-hoc code signature, `plat/osxarm64` | W5 (AArch64 code selection) | The macOS job builds a console program, `codesign -v` accepts it, and it runs on the runner |
| W9 | Qualification | target-matrix entries and runners for every new platform, receipts attached to the release | each of W5–W8 | `scripts/target-matrix.py` reports PASS (not SKIP) for each, and the release carries the receipt |

## W2: object/linker, loadfile-emission and bounded execution increments

The full Linux C/C++ CI job runs the object, loadfile, bounded interpreter,
shared call-tracer and startup/stdout witnesses using the freshly staged
tools. The quick PR job stays unchanged. This gate qualifies the bounded
checkpoint on that runner; it does not qualify general runtime services,
the optimizer, or native64 output.

- Local object gate: `tests/wide-model/object-link.py` synthesizes two plain
  ACK objects, compares the linked bytes with a Python oracle, and checks
  refusal by default `led` and narrow object readers. W1 linked through
  external ELF tools and did not exercise this path.
- Local loadfile-emission gate: `em_ass --wide` emits a version-3 loadfile from
  4/8 compact EM. `tests/wide-model/loadfile.py` independently decodes the
  header, text, pointer/repetition records and procedure descriptors, checks
  image-offset versus slot-width limits, and compares narrow files against
  the pre-change assembler. This is the bounded subset described in
  `WIDE-EM-SPEC.md`, not an ACK object producer or 4/8 runtime.
- Local interpreter gate: `tests/wide-model/interpreter.py` runs assembler-
  emitted 4/8 fixtures with `em_int --wide`. The pointer comparison observes
  upper bits without dereferencing the synthetic pointer; a separate load
  uses a relocated, in-range pointer. Default `em_int` refuses 4/8 and
  still runs all three narrow layouts in the emission gate.
- The [interpreter architecture audit](WIDE-EM-INTERPRETER-AUDIT.md) records
  local shared-engine 4/8 arithmetic and nested calls (Phase B), and the
  first Phase C gate, `tests/wide-model/startup-argv.py`: packed `argc`/`argv`
  and an empty `envp` in explicit, bounded `--wide-shared` mode. The frozen
  runner and default refusals remain unchanged.
- `tests/wide-model/startup-c-argv.py` runs an **ACK-compiled** C
  `main(int argc, char **argv)` against the same bounded engine. It adds
  `loi 1`/`loi 8` with an `n`-byte source extent check and `adi 4` with a
  two-word operand check; all other widths and opcodes keep their refusals.
  The entry is a five-instruction test shim forwarding the packed frame to
  `$main`, so that fixture qualifies the argument path only.
- Bounded shared execution also handles the signed `CII` 4-to-8 and `MLI 8`
  sequence emitted for dynamic pointer-array indexing. The C argv witness
  selects two different pointers at runtime. The width controls compare both
  words and distinguish signed overflow from the masked, wrapped result.
  Other `CII` widths, other `MLI` widths in the shared mode, and the default
  4/8 loadfile refusal are unchanged. This enables testing optimized wide
  array code; it does not qualify EGO's descriptor selection (W3).
- `tests/wide-model/startup-exit.py` then runs unmodified ACK `head_ac.e`,
  ACK-compiled C `main` and `environ.c`, and actual libc `exit.c` plus EM
  `_exit.e` in the status-only subset. This covers the no-callback path
  with empty guest `envp`.
- `tests/wide-model/startup-stdout.py` extends that closure to the actual
  ACK EM `write.e` success ABI: only fd 1, only initialized guest image or
  startup data, at most 256 output bytes per run, and no legacy monitor.
  Nonempty guest environment, stdio and exit callbacks, indirect/lexical
  control, trap/return and nonlocal unwind, and other monitor I/O remain
  separate production gates.

## W3: bounded optimizer gate

EGO now checks that a module's size declaration agrees with the selected
descriptor before optimizing. The EM44 driver keeps the 4/4 default;
select the staged 4/8 descriptor explicitly, as shown in the
[optimizer reproduction](../tests/wide-model/ego-preflight.md). The full
Linux job checks model agreement and executes fixed and dynamic pointer-array
fixtures both before and after EGO, with exact expected exit statuses.
This is a regression gate for the tested packed-call, pointer arithmetic
and array cases, not a claim that every EGO pass or target is wide-qualified.

## W4: C model checkpoints

The full Linux job runs the [LP64 header and width witness](../tests/wide-model/c-lp64.md)
against a host C compiler and the [LLP64 header, compact EM and execution
witness](../tests/wide-model/c-llp64.md) with a header-free Windows Clang
cross-target oracle. Stock EM44 still uses 4/4. The LLP64 execution witness
uses the shared bounded interpreter with a guest stack above 4 GiB; it is
not a native Windows run.
The Windows job separately builds and runs `c-llp64-mingw.c` with its UCRT64
MinGW compiler. It checks exact width output and requires the deliberately
wrong eight-byte `long` assertion to fail. This is the native reference,
not ACK-generated Windows code; that remains W7.

The separate [wide formatter reproduction](../tests/wide-model/printf-wide.md)
checks exact `%zu` and `%p` output plus adjacent arguments in QEMU, using the
W1 test lowerer and a minimal syscall bridge. It is not part of this Linux
CI step and does not supply a native platform, Windows ABI or full libc.

## What is deliberately not here

* **`w=8` (ILP64).** Rejected in the decision record: no target in scope uses
  it, and it would re-qualify every 32-bit image for a second word width.
* **x32 / ilp32 ABIs.** Linux only, deprecated, absent from mainstream
  distributions, and no Windows equivalent.
* **Replacing EM with another IR.** Out of scope: the value of EM44W is that
  it is the model this toolchain already half-understands.
* **Interop with the host libc.** Every ACK program is statically linked
  against ACK's own libc, so no struct layout has to match a system library.
  That is what keeps W4 to headers and `printf` rather than an ABI project.

## Parallel work that this does not block

The wide model and exact 64-bit *values* have separate acceptance criteria.
The full-EM value increments now include [signed conversion](EM64-SIGNED-CONVERSIONS.md),
[multiplication](EM64-SIGNED-MULTIPLICATION.md), [left shift](EM64-SIGNED-LEFT-SHIFT.md)
and [division](EM64-SIGNED-DIVISION.md) on the existing EM22/24/44 models.
Signed remainder, mixed signed/unsigned conversions, formatted I/O such as
`printf("%lld")`, and small-target helpers remain in
[W64-1](SHARED-TOOLCHAIN-ROADMAP.md#w64-1). The historical measurements in
`NOTES-WIDE.md` do not qualify these later operation increments or native64 output.
