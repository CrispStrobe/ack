# Remaining hosted-matrix target execution

## MINIX68K browser replay — 26 December 2026

Firefox and WebKit each compiled all 28 cases with the published rc.3
Wasm package. The 56 images matched the Linux native binaries byte for
byte. The tag-built native runner passed 64 executions including a
second load address for each Algol 68 image. The [replay and observations](audit/2026-12-26/minix68k/README.md)
document the browser versions, reference data and runner identity.
This completes the remaining compiler hosts for that profile. The earlier
planning sections below retain their original scope and dates.

## Historical reconciliation

The **3 December 2026** baseline was main
`bb0d1663938393261f4fec6c9434c8d1d2c0e217`. Original scope at `ea20570b`
and later DOS386 #128 merge at `13eee468` retain their historical boundaries.
The [qualifying source `51c3e61b`](WASM-DOS386-MATRIX-2026-12-03.md)
records 132 excluded execution cells across the five targets below. The merged
public EM22/EM44 ingress, runner, publication and instruction-budget work does
not close any of these missing guest environments.

[PR #168](https://github.com/CrispStrobe/ack/pull/168) includes
[#127's bounded native MINIX68K pilot](WASM-MINIX68K-PILOT-2026-12-03.md).
Its two C fixtures run with two explicit driver flags. The historical
four runs produced two distinct executables and used the level-one driver
path for each. The combined qualification checks both driver selections
and retains the full set of guest, loader and process controls.
The larger 28-cell hosted MINIX matrix remains open. DOS386 #128 keeps its own changed-source/downstream-runtime
gate; old matrix and `4c9ee7a2` package receipts do not qualify it by inheritance.
Current published Wasm versus native CI/package boundaries and other open
candidates are recorded in [PLAN.md](../PLAN.md) and
[RELEASING.md](RELEASING.md#desktop-delivery-checkpoint). This documentation
update adds no execution results.

## MINIX68K rc.3 replay — 20 December 2026

A scoped build at `792d96093` passed all 28 maintained cases on native ACK,
Node and Chromium. Both hosted compilers produced byte-identical images.
The native bounded guest runner checked exact stdout, empty stderr and
guest exit zero, including both Fortran and both Algol 68 fixtures at
`-O0` and `-O1`. Eight additional native runtime cases, two link controls
and 28 loader and process controls also passed. See the
[qualification receipt](audit/2026-12-20/minix68k-rc3.json).

## MINIX68K console preflight — 15 December 2026

The original 28 matrix cases produced byte-identical native, Node and Chromium
images using the rehearsal packages at `31da8062`. The current C pilot runner
executed eight C and Occam cells to the expected output and exit. It stopped
the four Pascal cells at FS `CLOSE` after the expected console output. The
console-close increment tracks the three process descriptors and returns MINIX
`EBADF` for repeated/invalid closes or writes to closed output descriptors.
The runner also returns guest `ENOSYS` for MM `SIGNAL`, which lets the BASIC
and Modula-2 runtimes continue after failed signal registration. The dedicated
gate exercises both fixtures per language at both optimization levels. Two
independent C programs check descriptor state and the guest-visible signal error.

```sh
python3 scripts/test-minix68k-console.py --staging "$ACKDIR" \
  --runner "$MINIX68K_RUNNER" --output "$EVIDENCE_DIR"
```

The [close-only preflight](audit/2026-12-15/minix68k-console-close.json)
passed twelve of the 28 images. The [console and signal-error
replay](audit/2026-12-15/minix68k-console-signal.json) passed twenty images
from each compiler host with the expected output and guest exit zero.
Both Fortran fixtures still fail, including an integer fixture that prints
`STOP 1` on stderr despite reporting exit zero. Algol 68 hello reaches a
Line-F exception on opcode `0xf22f`. The Algol 68 runtime image reserves
460 stack bytes, below the runner's 4 KiB minimum. A diagnostic rebuild
with a larger stack passed the loader and reached the same Line-F exception.
The full hosted execution gate remains open.

### MINIX68K Fortran follow-up

The two-byte-word 68000 backend emitted eight-byte records for four-byte
integer initializers. Fortran indexed its initialized array in four-byte
steps and read the wrong values. The same issue shifted the fields in its
formatted I/O descriptors. The corrected backend emits each multiword
constant at the declared width. An independent guest fixture checks exact
bytes for adjacent signed and unsigned 32-bit constants.

The Fortran runtime also probes the console's seekability. The bounded
runner reports guest `ESPIPE` for an open console descriptor and `EBADF`
for a closed or invalid one. Both maintained Fortran fixtures pass at
`-O0` and `-O1` with the corrected tools. Algol 68 has its own execution
gap. Enlarging the runtime fixture's stack reservation reaches the same
Line-F exception as hello. A symbol lookup places the runtime failure inside
`.cif8` from the linked 68881 library.

The [source-built base-68000 profile](MINIX68K-ALGOL-BINARY64-PREFLIGHT.md#source-built-base-68000-profile)
selects software helpers and a 16 KiB stack and heap reservation for Algol 68.
The native console gate runs all 28 maintained cases along with the descriptor,
signal, and binary64 controls. The hosted compiler workflow also requires
native byte equality and bounded MINIX guest runs for those 28 maintained
fixtures from Node and each tested browser.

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

## Original MINIX68K pilot proposal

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

## Relationship to modern desktop delivery

ACK owns the guest execution gaps above and the modern full-runtime/backend
work as separate obligations. The
[integrated EM44 milestone](SHARED-TOOLCHAIN-ROADMAP.md#integrated-em44-and-desktop-delivery)
can ship a useful full native/Wasm runner and complete consumer applications
without waiting for every legacy OS. That sequencing must not remove failed
or excluded cells from this plan.

- [ ] SC01/SC07/SC08: distinguish modern compiler/runner host cells, existing
  guest ISA/OS execution, new native-output targets and release availability in
  catalog adapters and reports. Legacy `osx386`/`osxppc` are not modern macOS
  Intel/Apple Silicon ABIs; a macOS-hosted EM runner does not execute them.
- [ ] SC02/SC03/SC06 and EM01/EM05/EM06: share service, malformed-image,
  budget, debugger and semantic tests where contracts overlap. Preserve each
  machine's loader/process/syscall requirements and genuine exit/trace oracle;
  full EM execution cannot substitute for a CPU/OS application's observation.
- [ ] SC04/SC05/SC07: publish immutable SDK/runner/application products with
  source-bound provenance, installed/relocated launch and dependency roles.
  Default MIT/BSD/Apache replacement work and optional/reference copyleft
  runner choices retain independent feasibility and conformance checks.
- [ ] W64-1–W64-4: keep exact integer values, wide word/pointer/image formats
  and modern native64 Linux/macOS/Windows ports independent of the 132
  historical exclusions. Conditional Linux RV64, FreeBSD and RP2350 proposals
  enter only through the canonical use-case/ABI/dependency/architecture gates;
  they add no supported-target or physical-board evidence here.

**Acceptance:** every newly promoted guest has its own current-source retained
execution evidence; every desktop product has its separate host/release receipt.
Neither a native compiler build nor the full EM interpreter may turn an
unimplemented guest environment into a passing cell.
