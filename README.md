# Amsterdam Compiler Kit (ACK)

ACK is a multi-language compiler toolchain for retrocomputers, historical Unix
systems, EM virtual machines and small embedded targets. C, Pascal, Modula-2,
ACK BASIC, Fortran 77, Occam 1 and Algol 68S share an intermediate language,
optimizers, machine backends, assemblers, linkers and target runtimes.

This [CrispStrobe fork](https://github.com/CrispStrobe/ack) continues the
[upstream project](https://github.com/davidgiven/ack) with language/runtime
repairs, native 8051/STC support and a WebAssembly-hosted version of the real
compiler. It is useful independently through the `ack` command, and can also
be embedded in applications such as Brickwright.

- **Compile natively:** choose a platform with `ack -m...` and get that
  platform's executable, firmware image or EM load image.
- **Compile in a browser:** the packaged JavaScript API runs the same compiler
  stages in workers and returns target bytes and diagnostics.
- **Run supported artifacts:** a separate browser worker executes 8080 CP/M
  programs; native and Wasm builds also contain the full EM interpreter.
  Other outputs need the matching machine and operating-system environment.
- **Study or extend a compiler:** frontend, EM, backend, platform and language
  runtime boundaries are visible in the source and historical manuals.

**Start here:** [build and run](#build-and-run) · [languages](#languages) ·
[targets](#targets) · [browser use](#browser-use) ·
[documentation](doc/README.md) · [development plan](PLAN.md) ·
[shared EM and 64-bit roadmap](doc/SHARED-TOOLCHAIN-ROADMAP.md)

## Architecture

The common intermediate language is **EM, the Encoding Machine**, a typed,
stack-oriented machine model. A frontend translates source into EM; common
optimization stages operate on it; a machine backend lowers it to the selected
processor. The platform supplies startup, system calls or device services,
headers, runtime libraries and the final output format. An EM interpreter is
another execution route through the same intermediate language.

| Source area | Responsibility |
| --- | --- |
| [`lang/`](lang) | Language frontends and language-specific libraries |
| [`lib/descr/fe`](lib/descr/fe), [`util/ack/`](util/ack) | Stage selection and the native compiler driver |
| [`util/opt/`](util/opt), [`util/ego/`](util/ego) | EM optimization |
| [`mach/`](mach) | Processor code generators, assemblers and machine runtime helpers |
| [`plat/`](plat) | Platform ABI, startup, system libraries and image conversion |
| [`util/int/`](util/int), [`util/emvm/`](util/emvm) | Full EM interpreter and the separate compact interpreter |
| [`wasm/`](wasm) | Worker APIs, capability catalog, editor and offline package integration |

EM has explicit word/pointer models and target-dependent representations.
Selecting a profile is part of compilation and linking; a single EM image is
not automatically portable across every target. Readable `.e` files, compact
EM modules and linked executable load images are different formats. The native
driver's `-c.e` option emits readable EM; `em_ass` links compact modules into
the image consumed by the full interpreter. See the [EM manuals](doc/em),
[driver manual](util/ack/ack.1.X) and [assembler contract](util/ass/em_ass.6).

External compiler producers can use the bounded
[native EM44 ingress contract](doc/EXTERNAL-EM.md) with explicit C startup and
runtime selection for the full interpreter or Linux i386 output. Its wrapper
checks the selected model and runtime; EM22/EM24, other destinations and public
browser ingress retain their separate qualification gates.

## Build and run

The current POSIX CI build uses GCC, GNU Make 4+, Ninja, flex, bison, Lua,
Python 3, libconfig and pkg-config. From a checkout on Debian/Ubuntu:

```sh
sudo apt-get update
sudo apt-get install build-essential ninja-build flex bison m4 lua5.3 lua-posix \
    libconfig-dev pkg-config python3 python3-pip qemu-user
python3 -m pip install --target .obj/python-deps libconf==2.0.1
export PYTHONPATH="$PWD/.obj/python-deps${PYTHONPATH:+:$PYTHONPATH}"
make
```

Build products stay under `.obj/`. `make` builds the configured platforms and
runs the inherited test suites. Set `ACKDIR` to use the staged installation,
then compile and run the supplied Linux/i386 smoke program:

```sh
export ACKDIR="$PWD/.obj/staging"
"$ACKDIR/bin/ack" -mlinux386 -ansi -o .obj/hello examples/brickwright/smoke.c
qemu-i386 .obj/hello
```

The expected output is `ACK smoke ok`. Using `qemu-i386` explicitly avoids
depending on the host's native 32-bit execution configuration. The
`-mlinux68k` route uses `qemu-m68k` and targets a 68020 Linux environment.

On a POSIX build with the full EM platforms, the same source can produce a
readable intermediate or a linked EM44 program:

```sh
"$ACKDIR/bin/ack" -mem44 -c.e examples/brickwright/smoke.c -o .obj/smoke.e
"$ACKDIR/bin/ack" -mem44 examples/brickwright/smoke.c -o .obj/smoke.out
"$ACKDIR/lib/ack/em_int" .obj/smoke.out
```

The interpreter executes `smoke.out`; `smoke.e` is an intermediate for
inspection or further compiler stages. EM44 uses four-byte words and pointers.
See [the interpreter manual](util/int/int.1) for diagnostics, trace/stop
options and resource settings.

For focused runtime/frontend verification after a build:

```sh
bash scripts/check-c-runtime.sh
python3 tests/frontend/check.py --ack .obj/staging/bin/ack \
    --platform linux386 --runner qemu-i386
python3 tests/frontend/check.py --ack .obj/staging/bin/ack \
    --platform linux68k --runner qemu-m68k
python3 scripts/test-wide-integers.py --staging .obj/staging \
    --compiler-source . --target linux386 --target linux68k \
    --output .obj/wide-integers
```

The [wide-integer gate](tests/wide-integers/README.md) checks exact C
`long long` values on those existing 32-bit targets. Its
[boundary audit](doc/W64-INTEGER-BOUNDARIES-2026-12-03.md) and
[EM transport inventory](doc/W64-EM-TRANSPORT-2026-12-03.md) distinguish tested
native operations from the remaining full-interpreter and wider-model work.

The [release guide](doc/RELEASING.md) explains package manifests, checksums,
`ACKDIR`, host prerequisites and relocation evidence. Historical build notes
are preserved in [README](README).

## Languages

The native driver normally selects the frontend from the source suffix:

| Language | Source suffix | Current scope |
| --- | --- | --- |
| C | `.c` | ANSI-era C with selected later language/library extensions |
| Pascal | `.p` | Historical ACK Pascal, with explicit target layout/runtime limits |
| Modula-2 | `.mod` | Historical ACK frontend and module libraries |
| ACK BASIC | `.bas` | Line-numbered Microsoft-style BASIC-EM; a distinct dialect from BBC BASIC |
| Fortran 77 | `.f` | Bundled f2c route; integer-scoped profiles on constrained destinations |
| Occam 1 | `.ocm` | Historical dialect with real platform adapters and explicit service limits |
| Algol 68S | `.8`, `.a68` | Restored 2/4 and 4/4 compiler/runtime models on ten destinations |

Common native options include `-c` for an object, `-c.s` for assembly, `-c.e`
for readable EM, and `-O` through `-O6` for optimization. The browser API has
its own deliberately bounded option surface. ACK object files use ACK's object
format; they cannot be mixed directly with arbitrary GCC, Clang or SDCC objects.
The [language reference index](doc/README.md#language-references) links the
manuals and qualification notes.

## Targets

There are **23 maintained platform definitions** and **148 advertised
language/platform pairs** in the [current capability catalog](wasm/targets.json).
The catalog records language profiles and explicit unsupported combinations.
Buildability, linking, execution and physical-machine qualification remain
separate properties.

| `ack -m...` platform | Output and environment |
| --- | --- |
| `cpm` | Intel 8080 CP/M `.COM` |
| `msdos86`, `msdos386` | 8086 DOS `.COM`; i386 DOS DPMI `.EXE` |
| `linux386`, `linux68k`, `linuxmips`, `linuxppc` | Linux ELF for i386, 68020, little-endian MIPS32r2 and 32-bit PowerPC |
| `osx386`, `osxppc` | Historical i386/PowerPC Mac OS X Mach-O |
| `minix68k`, `pdpv7` | 68000 MINIX; PDP-11 Version 7 Unix |
| `em22`, `em24`, `em44` | Full EM load images with word/pointer sizes 2/2, 2/4 and 4/4 bytes |
| `emvm` | Integer-only EM22 profile for the compact interpreter route |
| `stc12`, `stc15`, `stc15w`, `stc89`, `mcs51` | Native 8051 Intel HEX for named STC parts or the generic 8052 contract |
| `pc86`, `z80bench` | Bootable 8086 floppy image; 8080-code ROM for the Z80 bench machine |
| `rpi` | Raspberry Pi VideoCore IV **GPU** code; not ARM or RP2040 firmware |

Six language profiles exist on every maintained target; Algol 68S has ten
compatible routes. Small MCU and Fortran/Occam profiles deliberately limit
features or services. A descriptor's floating sizes do not prove floating-point
execution: CP/M floating point is unsupported, and the compact `emvm` runtime
is integer-only. Full EM profiles are a separate route with floating support.

`PLATS = all` selects maintained platforms on supported POSIX hosts. Windows
omits CP/M and the full EM interpreter/Algol bootstrap routes that require
POSIX. Other directories under `plat/` include shared support and historical
experiments. An existing backend does not supply a new board's startup,
loader, peripherals or operating-system ABI automatically.

### 8051 and STC

For example, `ack -mstc12 blink.c -o blink.ihx` produces native Intel HEX.
The five platforms cover STC12C5A60S2, STC15F2K60S2, STC15W408AS, STC89C52RC
and a generic 8052 with external RAM. The backend includes register allocation,
internal-RAM placement and linker-proven static-frame overlays with fallback
for cases that need stack frames. Part data, interrupts and SFR access are
defined per chip.

ACK provides its own assembler/linker, ASM51/Keil A51 and sdas8051 syntax
converters, and source/debug maps through `-Gline` and
[`scripts/i51-debuginfo.py`](scripts/i51-debuginfo.py). Existing stc-compiler and
emu8051 integration uses explicit address-space fields. Optional ucsim parity,
broader editor integration and physical-board gates remain separately tracked.

For supported Keil C51 source, the external
[stc-compiler](https://github.com/CrispStrobe/stc-compiler) `keil2ack` adapter
maps declarations and extensions onto ACK's part conventions. Its
[integration record](https://github.com/CrispStrobe/ack/pull/88) describes that
source-conversion route separately from assembly conversion.

Floating point is binary32 on this route, including C `double`; denormals are
flushed. Floating formatted I/O requires `-fp` and sufficient code/xdata space.
Small parts cannot fit every language/runtime feature. See the
[machine guide](mach/i51/README), [part inventory](mach/i51/parts/README),
[examples](mach/i51/examples/README), [plan](doc/I51-PLAN.md) and
[browser compatibility API](doc/WASM-I51.md).

The 8051 route retains its clean-room policy: implementation comes from public
specifications and manufacturer datasheets, with references to those sources.
SDCC, Keil and other toolchain implementation code, headers, libraries and
startup files are not copied or adapted. SDCC, sdas8051 and ASEM-51 serve as
black-box test references; fixtures retain their applicable licenses.

## Browser use

The Wasm package hosts ACK's real driver and compiler stages. Its JavaScript
API accepts multiple source files, selects a target/language and returns bytes,
diagnostics and a filename. Dedicated workers enforce request/output limits,
deadlines and cancellation. The editor supports target selection, artifact
downloads and verified offline installation.

Extract a qualified package into your application's static assets and serve it
over HTTP(S). This example compiles and executes a Pascal CP/M program with
separate compiler and execution workers:

```js
import { createCompiler } from "./ack-wasm/ack.mjs";
import { createCpmRunner } from "./ack-wasm/cpm.mjs";

const compiler = createCompiler();
const runner = createCpmRunner({ timeoutMs: 30000 });
try {
  const compiled = await compiler.compile({
    target: "cpm",
    language: "pascal",
    files: { "main.p": "program hello(output); begin writeln('Hello') end.\n" },
  });
  const result = await runner.run({ artifact: compiled.artifact });
  console.log(result.exitCode, new TextDecoder().decode(result.stdout));
} finally {
  compiler.dispose();
  runner.dispose();
}
```

The runner preserves binary console bytes and uses fresh ephemeral files and
memory for each run. Its exit status and output remain available for your own
acceptance checks. Selecting another compiler target returns that target's
artifact; it does not switch the CP/M worker into a different machine.

The package also contains the full EM interpreter stage used by native/Wasm
qualification. Public `.e`/compact-module ingress and a general EM run/session
facade are **planned** in [EM05](doc/SHARED-TOOLCHAIN-ROADMAP.md#em05), alongside
complete Cowgol/CrispBASIC integrations. They are distinct from a direct
WebAssembly application-output backend.

See [WASM.md](doc/WASM.md) for capability queries, API limits, package layout,
the pinned Emscripten build and offline setup. The i51/Z80 compatibility API
uses the same canonical compiler package through thin adapters.

## Qualification and limitations

As reviewed on **3 December 2026**, the
[DOS386 matrix at qualifying source `51c3e61b`](doc/WASM-DOS386-MATRIX-2026-12-03.md)
records **592 native-byte comparisons, 460 checked target executions and 132
explicit exclusions in each of Node, Chromium, Firefox and WebKit**. These
are two fixtures at two optimization levels for each of 148 pairs. Some
browser-produced artifacts execute in native test runners, including DOSBox-X;
the counts do not claim every guest machine runs in the browser.

The later [DOS386 loader repair](https://github.com/CrispStrobe/ack/commit/13eee468bcae3f8374efb3413ed8f4cd4b340a1b)
is merged. Those earlier results retain their original source scope;
[the development plan](PLAN.md) tracks current qualification and delivery.

The [published Wasm package](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-4c9ee7a2d19df66f12568a034bdc3f3c14e91806)
retains source identity `4c9ee7a2`. Compiler/runtime payload comparisons and
archive regeneration evidence are recorded in the
[delivery history](doc/WASM-DELIVERY-2026-12-02.md) and
[archive reproducibility report](doc/WASM-ARCHIVE-ORDER-2026-12-02.md).
No later source or complete cross-host package is qualified merely by sharing
that release's name or passing its earlier fixtures.

- **Dialect and library limits:** C is not a complete C99/C11/POSIX or Unicode
  implementation; `wchar_t` remains byte-sized. Other frontends retain their
  documented historical dialects. ACK BASIC is not BBC BASIC.
- **Numeric models:** exact64 integer support is not complete across ACK.
  Existing native long-long paths, binary64 floating point, four-byte EM words
  and a 64-bit compiler host are different capabilities. Full IEEE behavior,
  formatted floating precision and small-target capacity have separate limits.
- **Platform services:** files, clock, terminal modes and EOF behavior depend
  on the target profile. Unavailable services remain explicit failures.
- **Execution coverage:** the remaining full-matrix exclusions are MINIX68K,
  both legacy Darwin targets, PDP V7 and VideoCore. A bounded MINIX68K C pilot
  is open work; helper instruction tests do not establish full OS execution.
- **Host/package coverage:** Intel macOS has scoped qualification; ARM64 macOS,
  Windows installer execution, macOS package relocation and mobile/webview
  qualification remain open.

The companion [ANSI C corpus](https://github.com/CrispStrobe/ansi-c-corpus) and
[Pascal/BASIC corpus](https://github.com/CrispStrobe/pascal-basic-corpus) retain
source/license inventories, diagnostics and revision-bound research reports.
Their object-build counts are not linking, execution or language-wide
conformance results; access and redistribution terms can vary.

## Development direction

The [development plan](PLAN.md) keeps current correctness, package, corpus,
remaining-execution and integration work visible. The
[shared ACK/Cowgol/CrispBASIC roadmap](doc/SHARED-TOOLCHAIN-ROADMAP.md) scopes:

- common capability, runtime/session, semantic-test, debugger, dependency and
  source/artifact qualification contracts;
- a direct Cowgol EM backend, compact then rich CrispBASIC EM routes, complete
  browser toolchains and qualified native/mixed-language boundaries;
- exact signed/unsigned64 values and helpers throughout ACK, followed by
  separate 64-bit word/pointer/address models and versioned images;
- separately qualified Linux x86_64 and AArch64 targets, with macOS/Windows
  ports and consumer adoption staged behind their own ABI/runtime gates.

These are planned work, not new advertised capabilities. The MINIX68K C pilot
remains open; the DOS386 downstream-loader repair is merged. Each retains its
own source and acceptance boundary in the specialized plans. Earlier matrix
counts and the published package do not establish qualification of the changed
loader, and this documentation update adds no execution evidence.

## History

ACK grew from compiler research at the Vrije Universiteit Amsterdam in the
early 1980s. Andrew S. Tanenbaum, Hans van Staveren, E. G. Keizer and Johan W.
Stevenson described the portable toolkit architecture in
[*A Practical Tool Kit for Making Portable Compilers*](https://tack.sourceforge.net/olddocs/toolkit.pdf).
The [upstream history](https://tack.sourceforge.net/about.html) also credits
Ceriel Jacobs and describes ACK's period as a commercial product and its
release under a BSD license in 2003.

ACK was the default toolchain for **MINIX 1 and MINIX 2**, as recorded by the
[upstream project](https://tack.sourceforge.net/). Its language and machine
independence made it useful across many small and historical systems. The
[David Given continuation](https://github.com/davidgiven/ack) carries that work
forward; this fork builds on it and preserves the original manuals, copyright
notices and contributor attribution.

## Contributing and license

For a compiler/runtime issue, include the smallest licensed reproducer,
language/target/profile, optimization flags, expected and actual output, and
compiler/runner identity. Keep source acceptance, linking, execution and
observable correctness separate. A fix should include a regression that fails
before it and passes afterward; target or runtime changes need their relevant
qualification gates. See [PLAN.md](PLAN.md) for ownership and definitions of
done, and [doc/README.md](doc/README.md) for technical references.

The top-level [Copyright](Copyright) contains ACK's BSD-style terms; component
notices and third-party fixture/runtime terms remain applicable. Build tools,
optional SDKs, reference compilers and shipped runtime payloads have different
roles and must be inventoried separately. Current GNU build prerequisites do
not disappear because ACK has a BSD-style license. The planned
[dependency work](doc/SHARED-TOOLCHAIN-ROADMAP.md#sc05) records those roles and
qualified replacements while preserving attribution and clean-room boundaries.
