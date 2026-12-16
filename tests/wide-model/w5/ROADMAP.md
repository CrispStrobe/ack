# EM44W: five milestones from probes to a supported Apple Silicon C target

ACK-generated 4/8 instructions already execute on Apple Silicon. The
current witnesses use Apple's assembler and linker, a private packed ACK
calling convention, and small Darwin shims. They do not constitute an
installed target or full C compatibility. W2 and W3/W4 have separate
review branches (#257 and #258); the backend work is on draft #265.

| # | Milestone | Acceptance |
|---|---|---|
| 1 | Reusable native console build | Compile separate ACK C translation units, link via one Darwin entry stub, ad-hoc sign, and run with real argv/envp, exact stdout, and a checked exit status. Use Apple tools for this first step. |
| 2 | Code generation and ABI closure | Run pressure tests including spill-slot moves/swaps and prove packed calls, aggregates, floating-point, and required ABI crossings with external compiler controls. Keep unsupported forms failing explicitly. |
| 3 | Installable `ack -mosxarm64` | Ship a model-aligned descriptor, startup and libraries. Build and run ordinary C console programs using the installed driver, without fixture-specific commands. Apple tools can remain dependencies for this milestone. |
| 4 | ACK-native object and output path | Generate and link Mach-O 64 using ACK's own object/output path; prove relocations and signing, and compare representative binaries against the Apple-tool route. |
| 5 | Release qualification | Pass a locally executable target kit and the full hosted macOS gate, plus narrow compatibility controls. Package and verify a relocatable release. Keep PR quick CI unchanged. |

Milestone 1 passed locally with `test-console-macos.py`; it is not a hosted
or release qualification. The staged driver now builds and signs the console
fixture directly with Apple tools, with and without `-O`. Milestone 3 still
needs broader runtime and standard I/O coverage. Four ACK string/memory
routines and the shared unbuffered output path now link automatically.
The lean shared formatter covers tested integer, string and pointer output.
Unbuffered I/O works on inherited streams and on named files opened for
reading, writing or appending. The tested unbuffered update and 64-bit seek
paths work. Word-sized case selectors now lower correctly with wide
descriptor pointers, and integer/string formatted input passes through the
shared scanner. Opt-in buffering and cleanup at exit pass the console gate.
Floating formatting/scanning remain open.
Four milestones remain. These are acceptance
milestones, not time estimates. Start 2 and 3 in
parallel where the console subset allows. An installable Apple-tool-backed
target is milestone 3; the self-contained, release-qualified target is 5.

For the broader EM44W roadmap, see `../../../doc/WIDE-MODEL-TASKS.md`.
Linux/AArch64 still needs its production ELF64 platform. Keep x86-64 and
Windows 11 x64 as a second delivery track (W6/W7): first run an ACK-built
x86-64 ELF console program, then build and run an LLP64 PE32+ console
program natively on Windows. Reuse the portable libc and EM44W fixtures,
with explicit LP64/LLP64 expectations; do not reuse Darwin assembly or its
call bridges. Intel macOS likewise needs x86-64 codegen and its own ABI
qualification, even though the Mach-O tooling can be shared. The bounded
interpreter is a separate gate from all native targets.
