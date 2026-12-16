# External EM ingress (EM44 and EM22 contract)

ACK's lower pipeline — EM encoding, optimisation, code generation, assembly,
linking and the EM interpreter — can serve compilers that are not part of
ACK. Such a producer emits **readable EM** (`.e`) and lets ACK do the rest.
This document is the contract those producers (Cowgol's EM backend,
CrispBASIC's compact EM route) build against. Both have bounded native EM44
pilots; their exact integration/evidence boundaries and remaining complete
toolchain gates are tracked under [EM02](SHARED-TOOLCHAIN-ROADMAP.md#em02) and
[EM03](SHARED-TOOLCHAIN-ROADMAP.md#em03).

## Artifacts

| Artifact | Produced by | Meaning |
| --- | --- | --- |
| `.e` | the external producer, or `ack -c.e` | Human-readable EM assembly. |
| `.k` | `ack -c.k` (`em_encode`) | Compact binary encoding of one EM module. |
| `.m` | `ack -c.m` (`em_opt`) | Optimised compact EM. |
| EM load image | `ack -mem44`/`-mem22` with a runtime | Linked EM image (`e.out` header, magic `0x0EAD`) for `em_int`. |
| Native executable | `ack -mlinux386`/`-mcpm` with a runtime | The same EM through a native code generator and linker. |

A `.k` module is not executable; it must be linked with a runtime.

## The models

Two models are qualified, each with its own module header:

| Model | Word | Pointer | Header |
| --- | --- | --- | --- |
| `em44` | 4 | 4 | `mes 2,4,4` |
| `em22` | 2 | 2 | `mes 2,2,2` |

Every readable module must start with its model's header. ACK itself
refuses a module without one (`EM code should start with mes 2`) and a module
whose sizes do not match the platform (`Inconsistent word size`). The full interpreter supports 8-byte signed and unsigned initializers,
signed and unsigned comparisons, and unsigned add, subtract, multiply,
divide and remainder. External producers must lower other 64-bit operations
to supported instructions or helpers, or report them as unsupported. In EM22, 4-byte integers
are two-word values: use the double-word forms (`ldc`, `lde`/`sde`,
`ldl`/`sdl`, `loi 4`/`sti 4`, `adu 4`, `cmi 4`/`cmu 4`, `dvi 4` and so on)
and `cii`/`cuu` to convert between one and two words.

Modules may be built for these destinations:

| Model | Destination | Executed by | Exit status | `\n` on the console |
| --- | --- | --- | --- | --- |
| `em44` | `em44` | `lib/ack/em_int` (the full EM interpreter) | main's result | LF |
| `em44` | `linux386` | Linux i386 (or `qemu-i386`) | main's result | LF |
| `em22` | `em22` | `lib/ack/em_int` | main's result | LF |
| `em22` | `cpm` | an 8080 CP/M system (ACK's `plat/cpm/emu` in the checks) | **not available** | CR LF |
| `em22` | `pc86` | a PC booting the 8086 floppy image (ACK's `plat/pc86/emu` in the checks) | **not available** | LF CR |
| `em22` | `msdos86` | MS-DOS running the 8086 `.COM` program (pinned DOSBox-X in the checks) | DOS exit code | CR LF |

CP/M has no process exit status: ACK's CP/M startup returns to the command
processor, so main's result is not observable there. ACK's CP/M library also
writes each `\n` to the console as CR LF. A `pc86` program is a bare boot
image: the console shows `ACKBOOT`, one dot per loaded sector and `Running.`,
then the program's output with each `\n` written as LF CR, and after main
returns `Halted.` before a terminal loop. The checks require that exact frame
and stop the emulator at the halt marker; an 8086 fault such as a divide
overflow ends the emulator with an error before it. Producers that need a
result on CP/M or `pc86` must print it.

`msdos86` writes a raw `.COM` program. The checks run it with the shared
INT 21h launcher in `scripts/dos_execution.py` under the hash-pinned DOSBox-X
from `scripts/fetch-dos-test-deps.py`: standard output and standard error go
to separate files, and the launcher records the actual DOS termination word
(INT 21h function 4Dh). Main's result is the exit code in that word, with a
normal termination type; DOSBox's own process status is not used.

Other destinations may work but are not part of this contract until they
have their own execution checks. The models are separate: an EM44 module is
never reinterpreted as EM22 or the reverse, and EM24 is not qualified.

## The runtime must be explicit

ACK selects startup code and libraries from the source-language suffix.
An external `.e` file has no such suffix. For a module that exports
`$main`, use `ack -mem44 -.c prog.e` so the C startup supplies the EM
entry procedure `$_m_a_i_n`. Without the startup, the linker reports
the missing entry on stderr and leaves no new image. Older versions
could start at procedure zero and silently lose the return value.

The supported runtime is **`c`**: ACK's ANSI C startup and libc, selected with
the driver flag `-.c`. The producer then provides:

* an exported procedure `$main` using the C calling convention
  (`pro $main,N` ... `ret <word>`); its result is the process exit status
  where the destination has one;
* calls to libc/libsys procedures with the C convention: arguments pushed
  last-first, `cal $name`, `asp <bytes>` to drop them, `lfr <size>` for the
  result (for example `$write`, `$read`, `$_exit`).

Inside its own module a producer is free to use any convention that EM
supports — for example a static workspace with procedures that take no EM
parameters (as Cowgol does) — as long as calls *into* the runtime follow the
C convention above. Names without `$`/`.` prefixes must not collide with
libc symbols; declare module-private data with `ina`.

The native wrapper links one or more EM modules with optional ANSI C sources
in the order supplied. From the repository root, these commands build the
same example for the EM44 interpreter and for DOS:

```sh
python3 scripts/external-em.py --ack .obj/staging/bin/ack \
    --model em44 --runtime c -o mixed.out \
    tests/external-em/mixed44.e tests/external-em/mixed_c.c
python3 scripts/external-em.py --ack .obj/staging/bin/ack \
    --model em22 --runtime c --target msdos86 -O -o mixed.com \
    tests/external-em/mixed22.e tests/external-em/mixed_c.c
```

A single `.e`, `.k` or `.m` still works. Every readable `.e` must declare the
selected model. To include a C translation unit, pass its `.c` path as another
argument. Give each input a distinct basename before the extension, even when
the inputs live in different directories, and avoid leading hyphens in these
names. ACK derives intermediate filenames from them.

Relative driver, SDK and temporary-directory paths start at the invoking
directory. ACK uses the first nonempty setting among `TMPDIR`, `TMP`, `temp`
and `TEMP` for temporary files. The wrapper
builds in a private temporary directory beside the requested output and
publishes the result after the link and applicable format checks succeed.
A failed build preserves any previous output.

## Qualification

`tests/external-em/check.py` contains unit checks of the driver and live
checks with two language-neutral fixtures. `program.e` (EM44) uses a static
workspace with two output values, byte and halfword wrap-around, signed
division and remainder, procedure parameters, an indirect call via
`lpi`/`cai`, and an exit status of 42. `program22.e` (EM22) covers the same
ground at 2-byte words and adds two-word (32-bit) addition, subtraction,
unsigned decimal conversion and signed division and remainder. The live
checks require exact output on every destination (each with and without
`-O`; framed console output on `pc86`) and status 42 where the destination
has one (the DOS termination word `2a 00` on `msdos86`), deterministic `.k`
encoding and execution of the encoded module for both models, and the
negative controls above, including an EM44 module refused by `em22`. CI runs
it in the Linux job of `ccpp.yml`.

The mixed fixture calls C from EM to print `mixed from C`, then calls back
into EM to compute the result 42. The native CLI gate builds it in both input
orders on all six destinations, with and without `-O`. Each image must match
the bytes of a direct ACK link in the same order and produce the expected
console output. The EM interpreter, Linux and DOS also report the program's
exit status.

The staging tree needs the `em44`, `linux386`, `em22` and `cpm` platforms
plus `pc86` and `msdos86` (the default `PLATS = all` has them), the CP/M and
pc86 emulators, and the pinned DOSBox-X:

```sh
make +compiler +em-interpreter plat/cpm/emu/+emu plat/pc86/emu/+emu
python3 scripts/fetch-dos-test-deps.py --output .obj/dos-test-deps
source .obj/dos-test-deps/env.sh
python3 tests/external-em/check.py --staging .obj/staging \
    --runner "$(command -v qemu-i386)" --cpm-emu .obj/plat/cpm/emu/+emu/emu \
    --pc86-emu .obj/plat/pc86/emu/+emu/emu --dosbox "$ACK_DOSBOX" --output .obj/external-em
```

## In the browser (Wasm package)

The hosted compiler accepts `language: 'em'`, `runtime: 'c'` and an explicit
model. EM22 can target `em22`, `cpm`, `pc86`, or `msdos86`. EM44 can target
`em44` or `linux386`. A package advertises its available targets per model.
The Wasm API accepts readable `.e` and compact `.k` entrypoints with optional
C modules. It validates readable headers, compact magic, model, runtime and
target before starting a worker and rejects preprocessor defines on EM
requests. The native wrapper additionally accepts optimized `.m` modules.
Readable input runs through the packaged `em_encode` stage. The
public `createEmRunner()` (`em.mjs`) executes EM22 and EM44 load images in the
full EM interpreter. Use `createCpmRunner()` for the CP/M `.COM` output. See
[the Wasm guide](WASM.md#run-an-external-em-program).
`tests/wasm/external-em.mjs` checks byte equality with native ACK for all six
targets at `-O0`/`-O1`, compact input, and fixture output/status through the
available runners. The full EM worker checks timeout, cancellation, output
limits, instruction limits (`instructionLimit`, `INSTRUCTION_LIMIT`) and
recovery in Node. On budget exhaustion the public error carries numeric
`instructionsExecuted` and `nextPC`. The count includes the last dispatched
instruction. The PC is the byte offset in the linked image’s EM text segment
where the interpreter would fetch the next instruction. Native `em_int -nN`
reports the same count and offset. Older Wasm interpreter modules can signal
`INSTRUCTION_LIMIT` without supplying either field. CI includes those checks in the Wasm
release workflow. A local Chromium check covered EM44 compile, run, timeout,
and recovery.

### Source line stops

A request's optional `lineStop` (`{after, breakpoints,
step, frame}`) maps to `em_int -E/-B/-S` (see `int.1`). The run ends at the first
line event after `after` events that is a breakpoint line or satisfies `step`
(`'into'`, or `'over'`/`'out'` relative to `frame`). That outcome is a result,
not an error: `result.lineStop` carries `events`, `instructionsExecuted`,
`line`, `file`, `frame` and `nextPC`, `exitCode` is `null`, and the output
written so far is kept. When the program ends first, `result.lineStop` is
`null`. A LIN repeated for the same line and file with no instruction in
between (unoptimized C emits one per statement and expression) counts once.
Line events exist only in code compiled with line information
(`ack -NL`). A debugger resumes by running again with `after` set to the
stopped event; the input is fixed per request, so the replay is exact.

Each of the 64 breakpoint slots accepts a line number or a `{file, line}`
pair. A number matches that line in any source file. A pair also matches the
exact, case-sensitive filename recorded by the image's EM `FIL` instruction.
For example, `{breakpoints: [{file: 'lib/check.c', line: 5}]}` skips line 5
in the caller and stops when line 5 in `lib/check.c` executes. The native
equivalent is `em_int -B5:lib/check.c program.out`. The filename may contain
1–240 printable ASCII characters, including spaces, slashes and colons.
Quote the whole argument in a shell if needed.

Use the filename reported by a previous stop or supplied by the compiler's
debug information. An image with line events and no current source filename
still supports numeric breakpoints. Mapping a concatenated source back to its
original includes requires additional compiler or consumer information.

For a bounded read of the current frame's locals, include
`locals: {offset: -8, length: 8}` alongside a breakpoint or step in
`lineStop`. The native option is `-V8:8`. Offsets are relative to the
Local Base and the requested span must stay below it. On a stop,
`result.lineStop.locals` gives the requested offset, length, and `hex` as
bytes in increasing address order. Each uninitialized byte appears as
`??`. A span outside the current procedure's live local storage returns
`hex: null` (the native diagnostic prints `unavailable`). Read at most
64 bytes per stop. Interpret the byte order and type using the matching
source map and target model.

`scripts/test-em-int-lines.py` checks the native interpreter: the step trace,
breakpoints, over/into/out against frames, unchanged runs without a stop,
and refusal of malformed options.

### Building the external-EM-only Wasm package

From a checkout with the native ACK prerequisites and pinned Emscripten SDK
activated, run:

```sh
python3 scripts/build-wasm.py --profile external-em
```

The distributable is `.obj/wasm/profiles/external-em/ack-external-em-wasm.zip`
with its own source and toolchain receipt beside it. Source-addressed releases
publish the archive with `external-em-manifest.json`, `external-em-build-receipt.json`,
`external-em-qualification.json`, and `external-em-SHA256SUMS`. Verify the
downloaded files with `sha256sum -c external-em-SHA256SUMS`. The producer builds the
driver, readable-EM encoder, optimizer, target backends and two runners. Its
virtual filesystem exports the native descriptors, C startup and target
runtime libraries for the six destinations above. The C compiler and headers
are native build inputs for those libraries. The distributed compiler accepts
only external EM entrypoints. Both standalone C and mixed C/EM requests return
`UNSUPPORTED_LANGUAGE`. Use the general package for mixed C/EM.

Extract the archive and serve the flat directory. Import `ack.mjs`, `em.mjs`
or `cpm.mjs` from it. The manifest reports `capabilities.profile` as
`external-em` and `capabilities.languages` as `["em"]`. Hashes of both the
physical files and the decoded target libraries are included. The archive
includes the original notices for the target C library, CPU core and host
toolchain components. No editor or offline installer is bundled in this profile.

### Linking C with EM in the general Wasm package

Include the C source in the request’s `entrypoints`,
for example `['prog.e', 'helper.c']`. ACK compiles both for the selected
target and links them in a single driver invocation. The native equivalent
is `ack -m<target> -.c prog.e helper.c`. At least one entrypoint must be
`.e` or `.k`. Other entrypoints may be ANSI C. Give each entrypoint a
distinct basename because ACK uses it to name intermediate files. A C file
supplied outside `entrypoints` remains an auxiliary input. The
`mixed22.e`, `mixed44.e` and `mixed_c.c` fixtures exercise calls from EM
to C and from C back into EM using the C calling convention.

The Wasm compiler emits a PC86 boot image or an MS-DOS `.COM` program.
The package checks compare both formats with native ACK output at the same
optimization level. PC86 execution uses the native 8086 emulator and checks
the guest console up to its terminal loop. The native DOS86 qualification
uses DOSBox-X and checks stdout, stderr and the DOS termination word
`2a 00` for the external EM fixture. Browser execution for those two machines,
public EM24, mixed-language modules beyond C, and the complete three-browser
external-producer pipeline remain open.

The reconciliation at main `bb0d1663938393261f4fec6c9434c8d1d2c0e217`
preserves merged [#137](https://github.com/CrispStrobe/ack/pull/137) native
EM22/CP-M, [#140](https://github.com/CrispStrobe/ack/pull/140) Wasm EM22,
[#141](https://github.com/CrispStrobe/ack/pull/141) native pc86 and
[#138](https://github.com/CrispStrobe/ack/pull/138) instruction budgeting.
The earlier #133/#135 EM44 API and publication gate remain part of that
history. Current source and historical release observations are separated in
[the plan](../PLAN.md) and [release guide](RELEASING.md#desktop-delivery-checkpoint).

## Full interpreter and compact EMVM

To deploy a linked EM22 or EM44 program with the full interpreter, see the
[standalone Linux and Wasm runner guide](FULL-EM-RUNNER.md).

These are different execution profiles and products. Their source is already
present; the next work packages and qualifies the full core consistently
across hosts rather than inventing another interpreter.

| Route | Current model and useful behavior | Boundary |
| --- | --- | --- |
| Native full `em_int` (`util/int`) | EM22/EM24/EM44 on supported POSIX builds; real language-runtime, file/clock/terminal, argument and diagnostic facilities. | Profile-dependent representations and services; native Windows full-runtime port and the six-cell release matrix are not yet qualified. |
| Full interpreter in Wasm | The existing packaged interpreter core is used by language/runtime qualification. Public `em.mjs` accepts linked EM22/EM44 images, buffered console/arguments/files and an optional instruction budget. | EM24 public ingress and a source-debug session protocol remain open. No host directories or general process API are exposed; working-file quotas need enforcement during guest operations. |
| Compact `emvm_host` | Integer-only EM22, two-byte word/pointers, constrained memory, POSIX/Wasm file/clock/terminal adapter. | Separate capability and capacity contract; no floating or other pointer models. It is not the native Windows full interpreter. |
| Original compact UART/embedded `emvm` | Small interpreter core, including original host/embedded build routes and measured constrained fixtures. | Preserve device-specific memory budgets and service restrictions. A host test or a full-runtime desktop release does not qualify a physical MCU. |

The [public runner adapter](../wasm/em-runtime.mjs) currently checks returned
working-file sizes and counts after execution. Enforcing those limits during
guest file growth remains part of bounded host-service work; the interpreter's
instruction counter and wall deadline are separate limits.

`createEmRunner().run()` reads the linked image header before starting its
worker. The assembler writes format version **3**, also exported as
`EM_LOAD_IMAGE_VERSION` by `em.mjs`. A different version raises
`UNSUPPORTED_IMAGE_VERSION`. Unresolved references and incomplete headers
raise `INVALID_REQUEST`. As in the native interpreter, the first eight
little-endian 16-bit fields are followed by eight pointer-sized fields.
The complete header occupies 32 bytes for EM22 and 48 bytes for EM44.
The worker's interpreter reads the image contents and executes the program.

The full route is already useful beyond minimal bytecode examples. Existing
[C I/O](../scripts/test-em-io-widths.py),
[Pascal pointer](../scripts/test-pascal-pointer-widths.py),
[Modula-2 I/O](../scripts/test-m2-io-widths.py),
[Fortran](../scripts/test-fortran-runtime.py),
[Occam](../scripts/test-occam-runtime.py) and
[Algol 68S](../scripts/test-a68-runtime.py) checks execute installed runtime
programs in their declared models. Six language profiles are cataloged on
EM22; Algol 68S additionally uses EM24/44 rather than EM22. These fixtures
establish their named behavior, not arbitrary POSIX or language conformance.

Use the full interpreter for deterministic language/runtime comparisons,
cross-language experiments, historical software, teaching and applications
whose measured performance and service requirements fit the profile. Measure
execution, startup/download and memory costs before selecting it for an
application. EM44 uses four-byte words and pointers. The
[exact64 qualification](EM64-QUALIFICATION-2026-12-04.md) covers the integer
operations listed above. Signed arithmetic, shifts, conversions and wider
addresses have separate [W64 milestones](SHARED-TOOLCHAIN-ROADMAP.md#w64-1).

## Planned shared full-runtime delivery

ACK owns this work under EM01/EM05 and SC01/SC02/SC04/SC06/SC07/SC08; language
consumers own their bindings and independent expected results. The
[desktop milestone](SHARED-TOOLCHAIN-ROADMAP.md#integrated-em44-and-desktop-delivery)
starts with EM44 and can ship before wide-address/native64 backends.

- [ ] Keep one maintained full-interpreter semantic core and version its
  image/model, runtime/host services and CLI/worker/debug interfaces separately.
  Define accepted legacy versions and explicit refusal of mixed profile,
  wrong runtime, malformed lengths, unsupported operations and stale assets.
- [ ] Build usable native and Wasm runner products with equivalent supported
  console/files/arguments/status/traps and observable bounds. Port native
  Windows services and qualify Apple Silicon, Linux AArch64 and the other
  desktop cells; a compiler-host build alone is insufficient. Preserve the
  compact EMVM's independent resource profile and refusal behavior.
- [ ] Extend budget-stop reporting to guest traps and bound host operations while retaining deadline/cancel termination. Prove
  exact boundary behavior, infinite-loop rejection, pending I/O cancellation,
  clean restart and no memory/file/session leakage.
- [ ] Adapt existing `fil`/`lin`, trace/stop/dump and i51 source metadata into
  SC06's versioned breakpoint/step/frame/value protocol. Begin with unoptimized
  EM44 in native and Wasm sessions; reject stale maps and unavailable values,
  and serialize wide values exactly when W64-1 enables them.
- [ ] Qualify the actual Cowgol 8/16/32-bit and compact CrispBASIC producer
  pipelines in CLI, Node and Chromium/Firefox/WebKit. Include all compiler,
  encoder/optimizer/linker and runtime assets in verified offline packages;
  preserve their independent arithmetic/error/ownership oracles.
- [ ] Publish source-bound standalone runner, SDK and named application
  releases with fresh-machine execution, relocation and signing/verification
  evidence for every advertised host. Use [the release gates](RELEASING.md#planned-desktop-release-qualification).

Exact64 values and helpers (W64-1/W64-4), 64-bit word/pointer/address models
with versioned images (W64-2), and native Linux/macOS/Windows ISA/ABI outputs
(W64-3/EM06) remain separate projects. Eight-byte constants surviving an
encoder, or a full interpreter running on a 64-bit OS, closes none of those
operation/model/backend gates.
