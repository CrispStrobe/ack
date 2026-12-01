# Amsterdam Compiler Kit (ACK) — CrispStrobe fork

ACK is a native multi-language cross-compiler toolchain. Its C, Pascal,
Modula-2 and BASIC front ends share the EM intermediate representation,
optimizers, code generators, assemblers, linkers and target runtimes. This
fork extends the [original Amsterdam Compiler Kit](https://github.com/davidgiven/ack)
with new targets, language/runtime repairs, two large review corpora, an
8051/STC microcontroller route and a four-language WebAssembly compiler for
CP/M.

The [WebAssembly target expansion](doc/WASM-TARGETS-2026-11-30.md) extends the
hosted compiler to the feasible language/platform pairs of all 21 targets.

**At a glance**

- **Four compiled languages** — ANSI-era C, Pascal, Modula-2 and ACK BASIC.
- **21 configured target platforms** — from CP/M and MS-DOS to Linux, macOS,
  8051/STC microcontrollers, a Z80 bench machine and the Raspberry Pi GPU.
- **8051/STC route** — native `i51` backend, part data, Intel HEX output and
  ASM51/sdas8051 assembly converters.
- **WebAssembly compilers** — the ACK driver and four language front ends run
  in Node and browsers for CP/M, the 8051/STC parts and z80bench, with compiler
  workers and a bounded CP/M runner.
- **Review corpora** — a 21-target ANSI C corpus and a 21-target Pascal/BASIC
  corpus, with per-file provenance, licensing tiers and reproducible reports.

**Start here:** [development plan](PLAN.md) · [8051/STC plan](doc/I51-PLAN.md)
· [documentation index](doc/README.md) · [Wasm compiler](doc/WASM.md) ·
[package and release guide](doc/RELEASING.md)

## Quick start

The CI build uses GCC, GNU Make 4+, Ninja, flex, bison, Lua, Python 3,
libconfig and pkg-config. On Debian/Ubuntu:

```sh
sudo apt-get update
sudo apt-get install build-essential ninja-build flex bison m4 lua5.3 lua-posix \
    libconfig-dev pkg-config python3 python3-pip qemu-user
python3 -m pip install --target .obj/python-deps libconf==2.0.1
export PYTHONPATH="$PWD/.obj/python-deps${PYTHONPATH:+:$PYTHONPATH}"
make
```

Build products stay under `.obj/`. Point `ACKDIR` at the staged compiler and
build a Linux/i386 program:

```sh
export ACKDIR="$PWD/.obj/staging"
"$ACKDIR/bin/ack" -mlinux386 -ansi -o .obj/hello examples/brickwright/smoke.c
qemu-i386 .obj/hello
```

The example prints `ACK smoke ok`. Use `qemu-i386` explicitly because not every
modern host enables native 32-bit execution; use `-mlinux68k` and `qemu-m68k`
for the 68000 route.

`make` builds all configured platforms and runs the inherited test suites.
For focused qualification after a build:

```sh
bash scripts/check-c-runtime.sh
python3 tests/frontend/check.py --ack .obj/staging/bin/ack \
    --platform linux386 --runner qemu-i386
python3 tests/frontend/check.py --ack .obj/staging/bin/ack \
    --platform linux68k --runner qemu-m68k
```

## Languages

The `ack` driver selects a front end from the source suffix:

| Language | Source | Notes |
| --- | --- | --- |
| ANSI C | `.c` | ANSI-era C with selected later library and language extensions |
| Pascal | `.p` | Historical ACK Pascal; ISO 7185 Level 0/1 conformance work is complete |
| Modula-2 | `.mod` | Historical ACK Modula-2 front end |
| ACK BASIC | `.bas` | Line-numbered Microsoft-style ACK BASIC (BASIC-EM), not GW-BASIC |

Common options are `-c` for an ACK object, `-c.s` for assembly, `-c.e` for EM,
and `-O` through `-O6` for optimization. ACK objects use ACK's own object
format and cannot be mixed directly with arbitrary host-compiler objects.
See the [language reference index](doc/README.md#language-references).

## Targets

ACK currently has **21 configured target platforms**. A target entry in this
table means the platform description and build definition exist; object-build
and execution qualification are tracked separately below.

| `ack -m...` target | Intended output / machine |
| --- | --- |
| `cpm` | Intel 8080 CP/M `.COM` program |
| `em22` | EM22 bytecode file |
| `emvm` | EM22 bytecode for the `util/emvm` interpreter route |
| `linux386` | i386 Linux ELF executable |
| `linux68k` | Motorola 68020 Linux ELF executable |
| `linuxmips` | Little-endian MIPS32r2 Linux ELF executable |
| `linuxppc` | PowerPC Linux ELF executable |
| `mcs51` | Native 8051 Intel HEX image for a generic 8052 contract |
| `minix68k` | Motorola 68000 Minix executable |
| `msdos86` | Intel 8086 MS-DOS `.COM` program |
| `msdos386` | i386 MS-DOS DPMI `.EXE` executable |
| `osx386` | i386 Mac OS X Mach-O executable |
| `osxppc` | PowerPC Mac OS X Mach-O executable |
| `pc86` | Bootable 8086 PC floppy-disk image |
| `pdpv7` | PDP-11 Version 7 Unix binary |
| `rpi` | Raspberry Pi **VideoCore IV GPU** code, not ARM or RP2040 firmware |
| `stc12` | Native 8051 Intel HEX image for STC12C5A60S2 |
| `stc15` | Native 8051 Intel HEX image for STC15F2K60S2 |
| `stc15w` | Native 8051 Intel HEX image for STC15W408AS |
| `stc89` | Native 8051 Intel HEX image for STC89C52RC |
| `z80bench` | Raw ROM image (up to 32 KiB) with 8080 code for the Z80 bench machine |

The build's example matrix covers C, Pascal, Modula-2 and BASIC for most
targets, but language and runtime support varies. CP/M is intentionally omitted
on Windows. A backend or platform directory is not by itself evidence that a
language runtime or generated executable works on hardware.

## Qualification and review corpora

Compile results are revision-bound. The companion reports record the exact ACK
baseline, commands and per-file diagnostics; a newer compiler can change the
numbers.

| Corpus | Inputs | Last recorded result |
| --- | --- | --- |
| [ANSI C corpus](https://github.com/CrispStrobe/ansi-c-corpus) | 2,757 files / 2,683 unique | **17,527 / 20,055** object builds (87.4%) across 21 targets |
| Pascal, in [Pascal/BASIC corpus](https://github.com/CrispStrobe/pascal-basic-corpus) | 3,349 files / 2,573 unique | **15,613 / 15,645** object builds (99.8%) |
| BASIC, in [Pascal/BASIC corpus](https://github.com/CrispStrobe/pascal-basic-corpus) | 2,913 files / 2,748 unique | **10,137 / 10,143** object builds (99.9%) |

The ANSI C corpus is license-tiered (free, copyleft, research-only/unclear) and
records missing headers and external dependencies separately from compiler
defects. Its last full 21-target survey ranged from 802 to 856 successful
object builds out of 955 per target. The Pascal/BASIC corpus is likewise
tiered and reproducible with `tools/compile_ack.py`; the highest-percentage
targets are now complete or near-complete, while the remaining failures are
concentrated in target capacity, PDP-11 floating-point formats and 8051
compiler/assembler limits.

These are **compile-only object-build** results, not language-conformance or
runtime-qualification claims. Link and execution evidence is separate:

- `linux386` and `linux68k` are the main output-checked routes, exercised under
  `qemu-i386` and `qemu-m68k`.
- MIPS and PowerPC have compile gates; MIPS execution is opt-in because GitHub's
  `qemu-mipsel` is unreliable, and PowerPC large-frame execution is recorded
  separately. 8051 examples and tests run under the pinned `emu8051-stc` runner.
- DOS and CP/M gates include link checks and bounded guest runs; a successful
  link is not a claim that every guest program runs.
- The Raspberry Pi GPU target currently has broad object-build coverage but an
  incomplete link/runtime library, and is not hardware-qualified.

The [ANSI C gap report](https://github.com/CrispStrobe/ansi-c-corpus/blob/main/reports/GAP_ANALYSIS.md)
and [Pascal/BASIC gap report](https://github.com/CrispStrobe/pascal-basic-corpus/blob/main/reports/GAP_ANALYSIS.md)
contain the current per-target tables and failure samples.

## 8051 / STC microcontrollers

`ack -mstc12 blink.c -o blink.ihx` compiles C, Pascal, Modula-2 or BASIC to an
Intel HEX image for an STC 8051 part. The route is measured against SDCC 4.2.0
as a black-box reference.

| Platform | Part | Core |
| --- | --- | --- |
| `stc12` | STC12C5A60S2 | 1T |
| `stc15` | STC15F2K60S2 | 1T |
| `stc15w` | STC15W408AS | 1T |
| `stc89` | STC89C52RC | 12T |
| `mcs51` | Generic 8052 with 32 KB external RAM | 12T |

- **Backend** (`mach/i51`): native code with a held top of stack, register
  allocation, register arguments, leaf locals in internal RAM and frameless
  leaf procedures. On the benchmark sweep the output is about 1.51x SDCC's
  code size and runs in about 1.09x its cycles.
- **Floating point** (`mach/i51/libem/float.s`): `float`, `double` and
  `long double` are 4-byte IEEE-754 binary32, matching SDCC's 8051 choice.
  Arithmetic rounds to nearest with ties to even; denormals flush to zero;
  infinities and NaNs propagate. `-fp` adds `%e`/`%f`/`%g` `printf`/`scanf`
  through `libfp.a`; it is practical on `mcs51` with 32 KB of xdata and is
  usually too large for the 1 KB parts. The bit-exact float suite and a
  160,000-result differential check are in CI.
- **Part data** (`mach/i51/parts`): SFRs, bits, vectors and memory sizes per
  part, extracted from manufacturer datasheets.
- **Interrupts and SFR access** from C through the part headers.
- **Assembly**: ACK's own `i51` assembler and linker, plus converters for
  existing sources. `scripts/asm51toack.py` handles Intel ASM51 / Keil A51 /
  ASEM-51 syntax (macros, `REPT`/`IRP`/`IRPC`, conditionals, relocatable
  modules); `scripts/sdas2ack.py` handles sdas8051 syntax. Of the ASEM-51
  reference files that assemble, ACK assembles 95 of 99, and all 101 compared
  images are byte-identical; the four remaining cases are overlapping ORGs,
  an SFR outside the 8052 part data, and an ASEM-only feature demo. Converter
  fixtures also reproduce sdas8051 bytes.
- **Keil C51 input** (M5.3): stc-compiler's `keil2ack` maps Keil `sbit`,
  `sfr`, `bit`, memory-space keywords, `_at_`, `interrupt N` and
  `<intrins.h>` onto ACK's part convention. On a 597-project Keil benchmark,
  500 compile with the ACK route and 540 with the SDCC route.
- **Tooling**: Intel HEX output, line labels for source-level debugging
  (`-Gline`), a register-clobber check, a differential fuzzer against SDCC and
  test suites run on an 8051 emulator.
- **Browser compiler** (`wasm/i51`): the same driver chain compiles C, Pascal,
  Modula-2 and BASIC for `stc12`, `stc15`, `stc15w`, `stc89`, `mcs51` and
  `z80bench`, with an in-memory filesystem and Intel HEX / raw-image output.
  In Node, 43 of 54 fixtures are byte-identical to native and the other 11 are
  rejected by both; headless Chromium passes six fixtures across four
  languages. The API is compile-only and single-source. See
  [WASM-I51.md](doc/WASM-I51.md).
- **Still open**: the spec-004 space mapping in the stc-compiler/emulator
  debug-symbol integration, and broader browser/mobile coverage. See the
  [plan](doc/I51-PLAN.md).

### Clean-room policy

Everything in the 8051/STC route is written from public specifications, not
from other toolchains' code:

- No source code, headers, libraries or startup files of SDCC, Keil C51/A51 or
  any other 8051 compiler or assembler are copied, adapted or used as input.
  Accepting a tool's documented assembly syntax is not the same as using its
  implementation.
- SDCC, ASEM-51 and sdas8051 are used only as black boxes: their output bytes,
  sizes and cycle counts are references in tests.
- Part data comes from manufacturer datasheets, each value with a page
  reference.
- Test fixtures are our own or third-party code under permissive licenses,
  with license files kept next to them.

## WebAssembly compilers

The four-language CP/M compiler runs in Node and browsers through the existing
`ack` driver. It provides dedicated compiler workers for C, Pascal, Modula-2
and ACK BASIC, diagnostics, cancellation, request limits and a self-contained
compiler ZIP. A separate 8080 application worker runs emitted CP/M programs
with buffered console input/output, ephemeral files, instruction/output/file
limits and deadlines. The packaged editor supports online execution and a
verified offline installation.

A second package, `wasm/i51`, runs the same driver architecture for `stc12`,
`stc15`, `stc15w`, `stc89`, `mcs51` and `z80bench`. It compiles the four
languages to Intel HEX (or a raw Z80 image) in Node and the browser; the API
returns the stc-compiler-compatible result shape and the demo page compiles in
a worker. The package is about 10.5 MB raw / 3.0 MB gzip, and a first
single-platform compile loads about 1.0 MB gzip. Its current limits are one
source file per compile, no `-c`, no listings through the API and no execution
of the emitted image.

Fixed-fixture CI compares hosted output with native ACK output; the editor has
separate Chromium, Firefox and WebKit checks. Broader language/target coverage
and mobile/webview qualification remain open. The [Wasm guide](doc/WASM.md),
the [i51/Z80 browser guide](doc/WASM-I51.md) and the revision-bound reports
linked from the [documentation index](doc/README.md) define the supported
surface. WebAssembly *application* output is not a shipped capability.

## Repairs and added support

- **Pascal ISO 7185** — Level 0 CONFORM 221/221, Level 1 CONFORMANCE 16/16,
  Level 1 DEVIANCE 26/26 rejected, and the unmodified 5,465-line ISO 7185 PAT
  compiles and runs. Frontend regressions cover headings, type/scope rules,
  conformant arrays, packed records and standard-procedure redefinition.
- **VideoCore IV (`rpi`)** — added range-check (`rck`), block compare (`cms`),
  empty-set (`zer`), set complement, deep static-chain (`lxl`), and large /
  variable block duplication (`dup`/`dus`) support. The Pascal/BASIC corpus now
  compiles 745/745 Pascal and 483/483 BASIC sources on `rpi`.
- **C runtime and libraries** — scoped `err`/`errx`/`warn`/`warnx`,
  `strtoll`/`strtoull`, selected `inttypes.h` and `printf`/`scanf` length
  modifiers, `libgen.h` `basename`/`dirname`, Linux wait-status macros, and C99
  math (`trunc`, `round`, `fmax`, `fmin`, `log2`, `cbrt`, `isinf`, `signbit`).
- **Numbers and host tooling** — exact-rational decimal literals, binary32/
  binary64 rounding, IEEE constants and signed zero, streamed integer
  `printf`/`scanf` fields, BASIC integer `FOR`, and bounded temporary-file and
  subprocess handling. See [REPAIRS-2026-11-29.md](doc/REPAIRS-2026-11-29.md),
  [IEEE-CONSTANTS-2026-11-30.md](doc/IEEE-CONSTANTS-2026-11-30.md),
  [SCANF-INTEGER-FIELDS-2026-11-30.md](doc/SCANF-INTEGER-FIELDS-2026-11-30.md)
  and [INTEGER-PRINTF-2026-11-30.md](doc/INTEGER-PRINTF-2026-11-30.md).
- **Large stack frames** — MIPS and PowerPC large-frame support is built;
  MIPS execution is opt-in on working QEMU hosts, and PowerPC has a compile
  gate. m68k short local string initialization is covered by a regression.
- **Packages** — CI-built Linux archives and Windows installers with
  source-identity manifests and SHA-256 checksums. No versioned release has
  been published yet.

## Known limits

- **C** is not a complete C99, C11 or POSIX implementation. `wchar_t` remains
  byte-sized; wide literals do not decode Unicode. C11 atomics/alignment and
  arbitrary 16-bit-target capacity are out of scope for incremental work.
  `powl` delegates to double precision, floating `printf`/`scanf` retain
  separate precision limits, and nonfinite constant casts to integers are
  diagnosed rather than silently converted.
- **Pascal** now passes the ISO 7185 Level 0/1 suites, but the front end remains
  a historical ACK dialect. Target runtimes differ: the PDP-11 route rejects
  some special floating-point values, several 16-bit targets hit capacity
  limits, and the VideoCore IV link/runtime library is incomplete even though
  its object builds are complete.
- **Modula-2 and BASIC** are historical ACK dialects, not modern-language
  compatibility claims. ACK BASIC is not GW-BASIC or BBC BASIC.
- **8051/STC** floating point is binary32 only; denormals are flushed and
  `%e`/`%f`/`%g` require `-fp` plus enough xdata. The browser compiler is
  compile-only and single-source, and the remaining stc-compiler debug-symbol
  space mapping is external work.
- **Wasm** broader target/language coverage is tracked in the plan and open PR
  queue; mobile and embedded-webview qualification remains open.

A passing compile is not a passing link, and a passing link is not a checked
execution. Keep those stages separate when reporting a result.

## Project status

The maintained priorities are:

1. Complete the 8051 debug-symbol space mapping and broaden browser coverage.
2. Complete Wasm target/language coverage and mobile/webview qualification.
3. Broaden runtime and link qualification beyond the Linux i386/m68k package
   gate.
4. Continue reducing corpus failures that are genuine compiler or runtime
   defects rather than target capacity or dialect mismatches.

See [PLAN.md](PLAN.md) for the detailed roadmap and the
[documentation index](doc/README.md) for reports. The companion corpora are
research inputs, not necessarily redistributable source; access may be
restricted.

## Contributing

Include a minimized reproducer, exact language/target/optimization settings,
expected and observed behavior, and a regression oracle. Record source
acceptance, linking, execution and observed output separately. Third-party
corpus findings should be linked with license information; do not copy sources
unless their license permits it.

## License

ACK originated at the Vrije Universiteit, Amsterdam and has many contributors,
including the [upstream project](https://github.com/davidgiven/ack). This fork
retains upstream copyright and attribution. See [Copyright](Copyright) for the
BSD-style license and the preserved historical [README](README) for the
original introduction.
