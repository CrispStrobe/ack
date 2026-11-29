# ACK integration plan for Brickwright

Status: implementation started, 2026-11-29. This is the compiler fork's part of
the [cross-repository language plan](https://github.com/CrispStrobe/brickwright/blob/main/docs/ACK-LANGUAGE-PLAN.md).
All work stays in the existing repositories, including this fork. A later
repository split needs a separate decision.

## Decision and baseline

Use ACK as the shared, host-built compiler for ANSI-era C, Pascal, Modula-2 and
ACK BASIC on supported retro machines. Keep GCC, SDCC, cc65 and existing device
toolchains for their supported MCUs. Keep CrispBASIC/BBCSDL as the BBC BASIC
implementation; ACK BASIC is a separate dialect and must have a distinct label.

The existing integration already builds **davidgiven/ack** at
`7afa32a0a0f13e865fa2e8104e442689005cd627`. The same commit is present in this
fork. Brickwright's Pascal service, its CP/M workflow and media-lab build recipes
must retain that immutable compiler pin while switching their source URL to
`https://github.com/CrispStrobe/ack`. Do not silently upgrade them to the fork's
moving default branch. The fork was inspected at
`f735f09412f2a6902dfd815b1be36ba8c3ac294e`; this newer compiler is a separate
qualification candidate.

Existing evidence is narrower than the compiler's advertised language list:

| Evidence | What it establishes | What it does not establish |
| --- | --- | --- |
| Brickwright Pascal service | Implemented host compiler wrapper for `-mmsdos86` and a backwards-compatible `{source}` API | A live production endpoint or every language/platform route |
| Media-lab DOS Pascal/C/Modula-2 samples | Recorded builds and guest runs of those particular samples | Full language conformance, all DOS APIs, or every CPU profile |
| Brickwright CP/M Pascal fixture/workflow | A real ACK-generated 8080 `.COM` can execute on its Z80 CP/M shim | ACK C, Modula-2 or BASIC runtime qualification on CP/M |
| Upstream examples build rules | The configured language/platform compilation matrix | A complete Brickwright run matrix |

The captured DOS Pascal proof included an `OUTPUT` close diagnostic. Preserve
that historical observation until a fresh execution receipt establishes whether
it remains; do not suppress a new diagnostic to claim a clean run.

## Division of responsibility

| Existing repository | Responsibility |
| --- | --- |
| `ack` (this fork) | Compiler provenance, upstream-compatible patches, deterministic source fixtures, reproducible host build and compile receipts |
| `brickwright` | Canonical plan, compiler service, allowlisted language/platform API, Code tab routing, source retention and honest readiness labels |
| `brickwright-media-lab` | Guest execution harness, source/binary hashes, sample packaging, captured output and qualification receipts |
| `bw-board` | CPU, DOS/BDOS and later machine support; fix runtime gaps with targeted regressions |
| `crispbasic` | BBC BASIC semantics, interpreter and qualified C99 lowering; do not route its C99 output into ACK without a separate compatibility project |
| `stc-compiler` | Existing GCC/SDCC/cc65/MCU services, complementary to ACK |
| `sb3-creator` | Any future explicitly qualified block-to-language generation; no automatic arbitrary-source roundtrip claim |

## Platforms and qualification boundaries

This inventory comes from [README](../README),
[examples/build.py](../examples/build.py), and each platform's descriptor and
README. A backend name alone is insufficient to advertise an editor target.

| ACK platform | Output / machine | Brickwright decision |
| --- | --- | --- |
| `msdos86` | 8086 DOS `.COM` by default | First supported family; prove each language on the actual DOS runner |
| `cpm` | **8080**, CP/M `.COM`, runnable by the Z80 | First supported family; exact BDOS ABI and integer-only qualification initially |
| `pc86` | Bootable 8086 floppy | Later console boot experiment; restricted I/O and tiny-model memory; floating point needs an FPU |
| `msdos386` | i386 DOS DPMI executable | Later **integer-first** experiment; needs a preloaded DPMI host; floating point needs an FPU; existing finite DPMI proofs do not prove arbitrary guests |
| `minix68k` | MC68000 Minix executable | Candidate compiler backend for future 68000 work; a bare SBC still needs startup, linker layout and system/runtime adaptation |
| `linux68k` | M68020 Linux ELF | Not interchangeable with the planned MC68000 SBC |
| `linux386` | i386 Linux ELF | A working x86 CPU alone does not supply its Linux syscall/OS ABI |
| `linuxmips` | Little-endian MIPS32r2 Linux ELF | No current matching Brickwright machine/OS qualification |
| `linuxppc` | 32-bit PowerPC Linux ELF | No current matching machine/OS qualification |
| `osx386`, `osxppc` | Legacy x86/PowerPC Mach-O | No current matching OS/runtime qualification |
| `pdpv7` | PDP-11 Unix V7 | No current matching machine/OS qualification |
| `rpi` | **VideoCore IV GPU**, not ARM or RP2040 | Not a Pico/Raspberry Pi ARM backend; upstream examples only enable C |
| `em22` | EM22 bytecode | Separate exploratory VM project; upstream disables Pascal examples because of library symbol collisions |

There is no ready maintained target here for the present 8051, AVR, 6502,
Cortex-M/RP2040/STM32/nRF, RISC-V, Xtensa, ARM64 or LEGO H8 board routes.
Creating a code generator and platform runtime would be substantial new work.

ACK's C library is roughly ANSI-era, not modern C99/POSIX. Its object files
cannot be mixed with GCC/SDCC/cc65 object files. Source compatibility, numeric
widths, memory model and library availability must be qualified independently.

**CP/M floating point is explicitly unsupported** in
[plat/cpm/README](../plat/cpm/README): using it terminates the program. Float and
double widths in a descriptor are not a support guarantee. Integer BASIC source
is only a starting fixture: its runtime might still require unsupported
floating-point operations. Successful compilation must not be called execution
support. The default DOS `.COM` and CP/M `.COM` extensions also do not make their
operating-system ABIs interchangeable.

## Delivery sequence and acceptance criteria

### 0. Record the contract and preserve provenance — started

- [x] Record this fork's responsibilities and the upstream consumer pin.
- [x] Add four deterministic source fixtures and a compile-only matrix receipt.
- [x] Add a host build helper that restricts the build to `msdos86 cpm` without
  editing the tracked upstream Makefile.
- [x] Add CI that builds the compiler and publishes compile artifacts and receipts.
- [ ] Obtain fresh real compiler and guest execution receipts for all eight cells.
- [ ] Confirm the hosted deployment revision independently from source changes.

Adding a workflow is not evidence that its remote run passed. Receipt helper unit
tests use simulated compiler processes only; they do not establish ACK support.

Initial local validation: all six receipt-integrity tests passed, including
rejection after a non-driver runtime file is changed. Python and workflow YAML
syntax were checked. A real build of the established `7afa32a` pin built its host
tools but stopped while assembling target libraries: `mach/proto/as/comm4.c`
uses libc `tmpfile()`, while the local workspace has no `/tmp`. That call does
not honor the configured `TMP`/`TMPDIR`. No pinned compiler source was patched
and no full eight-cell compilation or guest run is claimed from that attempt.
The new Ubuntu CI matrix builds both the established pin and the candidate fork
head, which remain separate compiler identities and artifacts.

The first hosted [matrix run](https://github.com/CrispStrobe/ack/actions/runs/46231521565)
found two helper defects. The retained-pin job completed all 3,386 compiler
build targets, then its source guard mistook build products for new source
because that revision has no `.gitignore`. The candidate-head job failed in
LLgen because the helper placed `TMP` inside the checkout, which upstream's
bubblewrap build hides behind each rule sandbox. The helpers now preserve the
normal host temporary-directory policy and explicitly exclude only the known
upstream build products (`.obj`, `.ninja_log`, `compile_commands.json`) from
compiler-source identity. The source receipt discloses those exclusions; a
regression checks that genuine tracked edits and new source files still change
the identity. Neither fix changes the compiler pin, disables upstream build
sandboxing, or relaxes staged-toolchain verification. Fresh compilation and
runtime receipts remain required after these corrections.

### 1. Generalize the existing host service — owned by Brickwright

Keep the existing service path and `{source}` = Pascal/DOS behavior. Introduce
explicit, allowlisted `language` (`c`, `pascal`, `modula2`, `basic`) and `platform`
(`msdos86`, `cpm`) fields. Choose the lowercase suffix server-side; allow no
caller-supplied compiler switches or paths. Return the chosen language,
platform, ABI, format, compiler provenance and diagnostics with the bytes.
Use isolated temporary work, bounded compilation and concurrency, and genuine
compiler output before reporting success. An absent deployment stays absent in
the GUI registry. Runtime verification and endpoint readiness are separate.

### 2. Qualify the eight cells — owned jointly with media-lab and bw-board

Start with the deterministic integer fixtures below. For each cell record exact
compiler revision, source and artifact hashes, build command, target ABI, runner
revision/profile, observed output, termination, step budget and unsupported
operations. A passing compile receipt is only the first stage. Require the
expected output and clean guest termination without unsupported calls or budget
exhaustion before setting any run-qualified flag.

Then add focused language coverage: C integer widths and stdio, Pascal arrays
and output cleanup, Modula-2 modules/runtime, BASIC loops/strings and dialect
documentation. Test input and file I/O separately. Keep floats disabled or
unqualified until the exact target implementation supports and passes them.
Document 64 KiB/tiny-model and actual artifact-size limits.

### 3. Expose qualified routes — owned by Brickwright

Preserve authored source and label each dialect. DOS bytes go to the DOS runner;
CP/M bytes go to the CP/M runner. Do not enable endpoint-backed editing on the
basis of a checked-in binary alone. Generate any public language/device matrix
from authoritative capability data rather than editing a generated table.

### 4. Evaluate further platforms only after the first matrix

Run an integer console `pc86` floppy; then an integer `msdos386` DPMI sample.
Verify compiler availability and actual compilation inside any Minix guest
before advertising native guest compilers. Revisit M68K only after the planned
MC68000 SBC exists; reuse a backend but design the correct bare-machine runtime.
Each is a separate evidence gate, not automatic support for all four languages.

### 5. Optional browser compiler and EM work

An ACK-to-WASM host port would still compile to guest machine code. Investigate
its subprocess-oriented driver, filesystem, separate stages, worker lifecycle,
download size, memory and parity with native outputs before committing to it.
An EM22 interpreter would execute intermediate code and is a different project;
Pascal's known EM22 library collision must be solved independently. Neither is
needed to ship the first host-based integration.

## Build and compile receipts

The helpers require Python 3.10 or later and a Unix host with a C compiler, GNU
Make, Ninja, flex, bison, Lua and pkg-config. Current fork builds also require
libconfig development headers; bison also needs GNU m4. The historical consumer pin predates the libconfig
dependency. See upstream build documentation for platform-specific details.
Use the chosen compiler commit in an isolated checkout. No system-wide install
is necessary:

```sh
python3 scripts/test-brickwright-smoke.py
python3 scripts/build-brickwright.py --jobs 4
python3 scripts/brickwright-smoke.py
```

The build goes under `.obj/brickwright`, with its driver in
`.obj/brickwright/staging/bin/ack`. A generated Makefile changes only the
selected platforms; the tracked Makefile and upstream language implementation
are untouched. `PREFIX` points at staging so the driver finds its own tools.
`share/ack/brickwright-build.json` records the actual source origin and commit,
dirty state and changed paths, source-content digest, build arguments and driver
hash. It also binds every staged compiler, descriptor, header and runtime file
by relative path, mode, size and content hash; staging symlinks are rejected.
The smoke helper recomputes and compares that complete inventory before
accepting recorded compiler provenance. It is a provenance receipt, not a
signed attestation or a proof of reproducibility across different host tools.
`sourceExcludedPaths` records the three upstream build-product paths omitted
from source identity, including when the chosen compiler predates `.gitignore`.
The complete staged compiler inventory remains covered independently.

To test the established pin with helpers from this fork branch:

```sh
git worktree add --detach .obj/consumer-pin 7afa32a0a0f13e865fa2e8104e442689005cd627
python3 scripts/build-brickwright.py --source .obj/consumer-pin
python3 scripts/brickwright-smoke.py \
  --ack .obj/consumer-pin/.obj/brickwright/staging/bin/ack \
  --output .obj/consumer-pin-smoke
```

The smoke helper compiles [four small programs](../examples/brickwright), each
checking that a loop sums 1 through 10 to 55 before printing `ACK smoke ok`.
C uses `-ansi`; all cells use `-O`. It writes `manifest.json` and separate
`msdos86/*.com` / `cpm/*.com` files. A failed, timed-out or empty compilation
cannot reuse an earlier artifact. Failed cells remain recorded and make the
command fail. Every cell begins with `run.status: "not-run"`.

The manifest schema is version 1, with `stage: "compile"`, `compiler` provenance,
separate `inputs` provenance, and eight `cells`. `inputs` records the fixture and
helper source commit, dirty state, changed paths and exact file hashes, so the
new helper checkout is never confused with the historical compiler checkout.
Recorded compilers include `toolchainSha256`, `toolchainFileCount` and
`toolchainVerified: true` after successful inventory checking. Each cell
includes `platform`, `language`, `abi`, `format`,
source hash, relative artifact path/size/hash, command/result/diagnostics,
`expectedOutput`, and the explicit unexecuted status. An external driver without
a matching build receipt has `compiler.provenance: "unrecorded"` and no asserted
compiler source revision. A stale/mismatched driver receipt is rejected.

Pass the manifest to the companion
[media-lab ACK qualification harness](https://github.com/CrispStrobe/brickwright-media-lab/tree/main/projects/ack).
That stage must check the receipt and binary hashes before executing the exact
DOS/CP/M ABI and adding independent runtime evidence. Neither helper updates a
public capability flag, deploys a service, or changes consumer compiler pins.

## Upstream policy

Keep packaging, fixtures and integration documentation separate from compiler
semantics. When a genuine compiler bug is reproduced, add a narrow upstream
regression and seek an upstreamable fix; keep the fork diff understandable.
Preserve [Copyright](../Copyright) and any linked runtime notices. Compiler
licensing is not a reason to relabel the user's own source license.
