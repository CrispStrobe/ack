# The wide model as work items (PLAN P2-3 / parallel native64 desktop lane)

Owner decision, 6 December 2026: **adopt EM44W (`w=4`, `p=8`)** and start it
after the original stack, gated on the W1 feasibility spike. This is the
*historical* start condition, not a dependency on unrelated retro/MCU waves
finishing now. The adopted profile is EM44W (`w=4`, `p=8`), not ILP64; see
`doc/WIDE-MODEL-DECISION.md`. This file owns W1–W9 and their bounded slices.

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
| W6 | x86-64 backend and `plat/linuxamd64` | x86-64 `mcg`, SysV ABI, Linux ELF64 console | W2–W4 and a reviewed native ISA feasibility result; not full W5 release | W6a–d: real executable, exact native output/ABI negatives, runtime and relocation |
| W7 | Windows x64 | `plat/win64`, Microsoft x64 ABI, LLP64 and PE32+ console | W4, W6 machine code and ABI proof | W7a–d: native Windows x64 console execution and package; current PE32 `win32` does not count |
| W8a | macOS Apple Silicon | `plat/osxarm64` AArch64/LP64 Darwin ABI, runtime and Mach-O64 | AArch64 codegen proof and W4; full Linux AArch64 release not required | W8a.1–2: native current-source Apple Silicon execution, ad-hoc sign and relocation |
| W8b | macOS Intel x86-64 | Separate Darwin x86-64 ABI/platform, Mach-O64, runtime | W6 x86-64 codegen and W4 LP64 | W8b.1–2: actual Intel execution; legacy `osx386` or Rosetta does not count |
| W8 | macOS native64 parent | W8a and W8b as independent architecture cells, optional universal `.app` afterwards | W8a and W8b may progress in parallel once their ISA proof exists | Both native CPUs pass; universal/signing/notarization each have separate receipts |
| W9 | Per-platform qualification and publication | source-bound matrix entries and package receipts **per advertised** new platform | selected W5–W8 cell | Never count SKIP/cancelled as PASS; a smaller explicitly named passing platform subset may ship first |

## Native64 desktop implementation slices (open unless cited as qualified)

**Product distinction:** a compiler *hosted on* macOS/Windows, a packaged full
EM interpreter, an ACK-generated native64 **console executable**, and a
compiled **graphical application** are different deliverables. SC04/SC05/SC07/
SC08 SDK or interpreter success does not complete W6–W8. Modern compiled
graphical applications use the independent
[CrispBASIC CBAPP C99/Clang route](https://github.com/CrispStrobe/crispbasic/blob/main/COMPILED-APP-ROADMAP.md)
and [Brickwright NA](https://github.com/CrispStrobe/brickwright/blob/main/docs/NATIVE-APP-COMPILATION-ROADMAP.md);
ACK native64 is not their prerequisite. Each target receipt records language,
ISA, OS/CPU, model, ABI and separate emission/link/execution/package outcomes.

**W5, AArch64/Linux foundation.** Close instruction selection, register
pressure/spills, control flow, scalar/aggregate calls and wide-pointer cases
against independent references (W5a). Link a genuine multi-unit Linux AArch64
console program through a pinned external assembler/linker initially, or a
separately qualified owned ELF64 route (W5b). Add startup, stdio, heap/files,
optimized execution, negative cases and installed-package relocation (W5c);
then qualify each advertised non-C language separately. The
[Apple Silicon W5 spike](https://github.com/CrispStrobe/ack/pull/265) is
**draft evidence**, not a merged Linux AArch64 release. A bounded backend
proof may unblock W8a without waiting for W5c.

**W6, x86-64 backend and first Linux executable.**

- [ ] **W6a — instruction selection/registers:** 4/8 addressing, arithmetic,
  branches, float, spills and saved registers; independent disassembly and
  output controls, including unsupported EM shapes and register pressure.
- [ ] **W6b — SysV ABI:** stack alignment, integer/floating/pointer/aggregate
  args/results, varargs, indirect calls/callbacks, recursion and frame policy;
  compare with independent Clang-generated ABI fixtures and reject mismatches.
- [ ] **W6c — ELF64 toolchain:** installed descriptor, startup, versioned object
  interface and relocations; choose/pin external assembler+linker first or
  prove owned output. Inspect real ELF64 and overflow/wrong-machine refusals.
- [ ] **W6d — executed C console/runtime:** two ACK translation units,
  argv/environment, stdout/status, heap/files and `-O`, natively on x86-64
  with independently recorded emulator comparison as useful; relocate a clean
  console package. Old 32-bit images must remain unchanged.

**W7, Windows x64 and LLP64.**

- [ ] **W7a — Microsoft x64 ABI:** four-byte `long`, eight-byte pointers,
  shadow space, alignment/register saves, integer/FP/aggregate calls and
  returns, varargs, callbacks, stack probes and documented unwind policy;
  compare against an independent Win64 compiler with bad-signature negatives.
- [ ] **W7b — PE32+ link path:** use pinned external tools initially or extend
  `apelod` with its own tests; inspect actual PE32+ machine/subsystem,
  imports, sections, relocations and loader refusals. PE32 is not PE32+.
- [ ] **W7c — Windows runtime:** startup/termination, wide paths, environment,
  console/file/heap/time/error services, explicit CRT/OS bridge, supported
  headers, imports and dependency licenses; no hidden POSIX stubs.
- [ ] **W7d — native Windows x64 proof:** install selected SDK, build/link/run
  multi-unit C with/without optimizer on real Windows x64, compare output/
  status/files and negative ABI cases; relocate portable console ZIP. Native
  ARM64, GUI subsystem, installer and Authenticode are distinct later gates.

**W8a Apple Silicon and W8b Intel macOS.**

- [ ] **W8a.1 — AArch64 source/ABI:** continue the
  [opt-in draft #265](https://github.com/CrispStrobe/ack/pull/265);
  make spilling/call limitations explicit, qualify C runtime/archive and
  fixed-signature Darwin bridges. The packed ACK ABI is not automatically
  AAPCS64 or an arbitrary Apple framework ABI.
- [ ] **W8a.2 — installed ARM64 console:** with Apple tools as a valid first
  link route, run current-source `-mosxarm64` in normal/`-O` modes on a real
  Apple Silicon host, check Mach-O64, argv/files/status, ad-hoc signature and
  package relocation. Owned Mach-O64 is an independent later gate.
- [ ] **W8b.1 — Intel platform:** reuse W6's x86-64 backend but add the Darwin
  x86-64 calling convention, startup, runtime/headers, Mach-O64 link path and
  selected OS-library bridge; name and version its descriptor.
- [ ] **W8b.2 — native Intel execution:** optimized and unoptimized multi-unit
  C on real Intel macOS, with signed/relocated Mach-O64, imports, file/heap/
  status checks and pinned minimum macOS/SDK. Rosetta is narrower evidence.
- [ ] **W8 distribution:** build a universal archive only after both native
  slices pass. Developer ID signing, notarization/stapling and downloaded
  signed assets have independent gates, not blockers for local ad-hoc runs.

**W64-3/EM06 native application-library boundary.** ACK's own libc suffices
for console pilots. SDL/GUI/OS-framework services require a *selected* C ABI
and foreign-library strategy, not just W4 headers: fixed-signature shims or a
separately qualified foreign-object path, alignment/structs, strings/owned
buffers, pointers, callbacks in both directions, lifetime/error propagation
and loader/import behavior. Execute a minimal external C library call and
callback for each claimed OS/CPU with deliberately mismatched ABI, missing
library and wrong-architecture negatives. Do not equate ACK objects with
arbitrary GCC/Clang objects. Graphical host/presentation/asset tests remain
owned by the corresponding CBAPP/NA product.

**W9 qualification and scheduling.** Preserve source/SDK/OS/CPU, ABI, expected
output, binary hashes and download/relocation records for *each* passing cell.
An unassigned or cancelled runner supplies no native execution evidence.
Runner-capacity shortages do **not** prevent independent implementation, CI
on available hosts, reproducible cross-compilation, review or integration;
record the specific native cell as pending until executed on a matching host.
Run W6 in parallel with W5/W8a where their shared model contracts are ready;
unrelated MCU/retro wave completion is not a dependency.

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
* **Interop with arbitrary host libc/foreign objects in W4.** W4 intentionally
  checks headers and owned C runtime only. The optional W64-3/EM06 application-
  library bridge above is independently scoped; a fixed-signature OS shim is
  not arbitrary GCC/Clang object compatibility.

## Parallel work that this does not block

The wide model and exact 64-bit *values* have separate acceptance criteria.
The full-EM value increments now include [signed conversion](EM64-SIGNED-CONVERSIONS.md),
[multiplication](EM64-SIGNED-MULTIPLICATION.md), [left shift](EM64-SIGNED-LEFT-SHIFT.md)
and [division](EM64-SIGNED-DIVISION.md) on the existing EM22/24/44 models.
[Signed remainder](EM64-SIGNED-REMAINDER.md) and [mixed signed/unsigned
conversions](EM64-MIXED-CONVERSIONS-PLAN.md) also have qualified full-interpreter
increments. Target formatted I/O such as `printf("%lld")`, exact file
serialization, and small-target helpers remain in
[W64-1](SHARED-TOOLCHAIN-ROADMAP.md#w64-1). The historical measurements in
`NOTES-WIDE.md` do not qualify these later operation increments or native64 output.
