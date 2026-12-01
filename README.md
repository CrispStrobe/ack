# Amsterdam Compiler Kit (ACK) — CrispStrobe fork

ACK is a native multi-language cross-compiler toolchain: C, Pascal,
Modula-2 and BASIC front ends share the EM intermediate code, optimizers,
code generators, assembler/linker tools and target runtimes. This fork
extends the [original Amsterdam Compiler Kit](https://github.com/davidgiven/ack)
with new targets, repairs and a WebAssembly build.

**Start here:** [development plan](PLAN.md) · [8051/STC plan](doc/I51-PLAN.md)
· [documentation index](doc/README.md) · [Wasm compiler](doc/WASM.md) ·
[package/release guide](doc/RELEASING.md)

## What this fork adds

- **8051 / STC microcontrollers** — a native `i51` backend with the
  platforms `stc12`, `stc15`, `stc15w`, `stc89` and `mcs51`
  ([below](#8051--stc-microcontrollers)).
- **WebAssembly compiler** — the four-language CP/M compiler runs in Node
  and browsers with a worker API, cancellation, an offline editor package
  and a CP/M program runner. Details and qualification:
  [WASM.md](doc/WASM.md), [four-language report](doc/WASM-LANGUAGES-2026-11-30.md),
  [offline package](doc/WASM-OFFLINE-2026-11-30.md),
  [CP/M runner](doc/WASM-CPM-RUNNER-2026-11-30.md).
- **Runtime and numeric repairs** — [foundation audit](doc/AUDIT-2026-11-29.md),
  [numerical and host repairs](doc/REPAIRS-2026-11-29.md),
  [IEEE constants and signed zero](doc/IEEE-CONSTANTS-2026-11-30.md),
  [integer scanf](doc/SCANF-INTEGER-FIELDS-2026-11-30.md),
  [integer printf](doc/INTEGER-PRINTF-2026-11-30.md).
- **Packages** — CI-built Linux archives and Windows installers with
  source-identity manifests ([RELEASING.md](doc/RELEASING.md)). No versioned
  release has been published yet.

## 8051 / STC microcontrollers

`ack -mstc12 blink.c -o blink.ihx` compiles C, Pascal, Modula-2 or BASIC
to an Intel HEX image for an STC 8051 part. The goal is to cover what the
SDCC route does for these chips, measured against SDCC 4.2.0 as a black box.

| platform | part | core |
| --- | --- | --- |
| `stc12` | STC12C5A60S2 | 1T |
| `stc15` | STC15F2K60S2 | 1T |
| `stc15w` | STC15W408AS | 1T |
| `stc89` | STC89C52RC | 12T |
| `mcs51` | generic 8052 with 32 KB external RAM | 12T |

- **Backend** (`mach/i51`): native code with a held top of stack, a
  register allocator, register arguments, leaf locals in internal RAM and
  frameless leaf procedures. On the benchmark sweep the code is 1.51x
  SDCC's size and runs in 1.09x its cycles.
- **Part headers and data** (`mach/i51/parts`): SFRs, bits, vectors and
  memory sizes per part, extracted from the manufacturers' datasheets.
- **Interrupts and SFR access** from C through the part headers.
- **Assembly**: ACK's own `i51` assembler and linker, plus converters for
  existing sources — `scripts/asm51toack.py` for Intel ASM51 / Keil A51 /
  ASEM-51 syntax (macros, conditionals, relocatable modules) and
  `scripts/sdas2ack.py` for sdas8051 syntax. Their fixtures assemble to
  the same bytes as ASEM-51 and sdas8051.
- **Tooling**: Intel HEX output, line labels for source-level debugging
  (`-Gline`), a register-clobber check, a differential fuzzer against
  SDCC, and test suites run on an 8051 emulator.
- **Not yet**: floating point on the 8051 (in progress) and a browser
  build of the 8051 route. Status per milestone is in the
  [plan](doc/I51-PLAN.md).

### Clean-room policy

Everything in the 8051/STC route is written from public specifications,
not from other toolchains' code:

- No source code, headers, libraries or startup files of SDCC, Keil C51/A51
  or any other 8051 compiler or assembler are copied, adapted or used as
  input. Accepting a tool's *syntax* (for example Keil A51 assembly) is
  implemented from the language's documented form only.
- SDCC, ASEM-51 and sdas8051 are used only as black boxes: their output
  bytes, sizes and cycle counts serve as references in tests.
- Part data comes from the manufacturers' datasheets, each value with its
  page reference.
- Test fixtures are our own or third-party code under permissive licenses
  (MIT), with their license files kept next to them.

## Available capabilities

- **Four compiled languages:** ANSI-era C, Pascal, Modula-2, and the historical
  ACK BASIC (BASIC-EM) dialect. They use the native `ack` command and the
  shared EM/backend toolchain; see [language references](doc/README.md#language-references).
- **Cross-target tools:** native `ack` driver, EM optimizers, assemblers,
  linkers, target libraries, and many inherited machine descriptions.
  The qualified routes below are a subset of the source tree's platform inventory.
- **Wasm-hosted compiler:** a JavaScript API and dedicated compiler worker for
  C, Pascal, Modula-2 and ACK BASIC to CP/M, with diagnostics, cancellation,
  request limits, and a self-contained compiler ZIP. Fixed Node and Chromium
  fixtures have exact native-byte and target-output comparisons; the separate
  desktop editor tests exercise real artifact downloads. See the
  [API guide](doc/WASM.md) and
  [revision-bound qualification](doc/WASM-LANGUAGES-2026-11-30.md).

- **Local CP/M execution:** a separate 8080 application worker, buffered console
  input/output and ephemeral files, with instruction/output/file limits,
  deadlines and cancellation. The packaged editor runs compiled artifacts
  online or after verified offline installation. See the
  [source-bound runner report](doc/WASM-CPM-RUNNER-2026-11-30.md) for measured
  hosts and the existing C main-return-status limitation.
- **Compiler and runtime improvements:** reviewed i386/m68k unsigned 64-bit
  conversions; C integer formatting, scanning, parsing, and constant handling;
  exact-rational decimal literal conversion and binary32/binary64 target rounding;
  BASIC integer `FOR` lowering; and Pascal invalid-set recovery.
- **IEEE constants:** explicit signed infinities, quiet NaNs, signed zero, and
  static `NAN`/`INFINITY` initializers for binary32/binary64. The Linux
  i386/m68k C routes also distinguish unordered runtime comparisons.
- **Additional library support:** scoped `err`/`errx`/`warn`/`warnx`,
  `strtoll`/`strtoull`, selected `inttypes.h` facilities and `printf`/`scanf`
  length modifiers, with explicit compatibility limits.
- **Hardened native tooling:** checked temporary files, bounded filesystem
  failures, subprocess argument handling on supported hosts, and regression
  controls for failures that previously hung or corrupted outputs.
- **Repeatable qualification:** bounded native and target tests, negative
  compiler controls, artifact hashes, source/fixture identities, and retained
  diagnostic evidence. Compilation, linking, execution, and checked output
  are recorded separately.

### Platform target inventory

ACK has **21 configured target platforms**, not just the four in the
qualification table below. Each has a platform build definition under
`plat/<name>/build.py`; the normal `Makefile` uses `PLATS = all` and the
example build includes target-specific programs. Platform descriptions and
successful example builds are **not** by themselves proof that every language,
runtime function, or generated executable works on hardware.

| `ack -m...` target | Intended output / machine |
| --- | --- |
| `cpm` | Intel 8080 CP/M `.COM` program |
| `em22` | EM22 bytecode file; interpreter/runtime qualification is recorded separately |
| `emvm` | EM22 bytecode with smaller language runtimes for the `util/emvm` interpreter route |
| `linux386` | i386 Linux ELF executable |
| `linux68k` | Motorola 68020 Linux ELF executable |
| `linuxmips` | Little-endian MIPS32r2 Linux ELF executable |
| `linuxppc` | PowerPC Linux ELF executable |
| `mcs51` | Native 8051 Intel HEX `.ihx` image for the generic 8052 contract |
| `minix68k` | Motorola 68000 Minix executable |
| `msdos386` | i386 MS-DOS DPMI `.EXE` executable |
| `msdos86` | Intel 8086 MS-DOS `.COM` program |
| `osx386` | i386 Mac OS X Mach-O executable |
| `osxppc` | PowerPC Mac OS X Mach-O executable |
| `pc86` | Bootable 8086 PC floppy-disk image |
| `pdpv7` | PDP-11 Version 7 Unix binary |
| `rpi` | Raspberry Pi **VideoCore IV GPU** code, *not* ARM or RP2040 firmware |
| `stc12` | Native 8051 Intel HEX `.ihx` image for the STC12C5A60S2 contract |
| `stc15` | Native 8051 Intel HEX `.ihx` image for the STC15F2K60S2 contract |
| `stc15w` | Native 8051 Intel HEX `.ihx` image for the STC15W408AS contract |
| `stc89` | Native 8051 Intel HEX `.ihx` image for the STC89C52RC contract |
| `z80bench` | Raw ROM image (up to 32 KiB) with 8080 code for the Z80 bench machine |

The build's [example matrix](examples/build.py) includes C, Pascal, Modula-2
and BASIC examples for most targets, but individual language support varies:
`rpi` examples are C-only, and `em22` excludes Pascal because of a library
conflict. The per-platform test selection also covers `cpm`, `linux68k`,
`linuxppc`, `em22`, `emvm`, `pc86` and `z80bench`; this is different from the
four-route *extracted package* test described next.

The added EM VM and STC routes have their own memory, runtime and execution
boundaries in the [8051/Z80 plan](doc/I51-PLAN.md). Their presence in this
source inventory is not evidence of physical-board execution.
The `mcs51`, `stc89` and `stc15w` definitions were added by PR #48. This table
records their source presence and intended output; the CP/M Wasm evidence
does not qualify their runtime execution or hardware behavior. Consult the
separate route evidence in the 8051/Z80 plan for those qualification levels.

`PLATS = all` includes the 21 configured platforms on non-Windows hosts; the
build intentionally omits `cpm` on Windows. Some other directories under
`plat/` contain shared support or historical experiments rather than
independent configured targets (for example `qemuppc` lacks a `build.py`).

See the [historical platform inventory](README),
[platform-specific notes](doc/README.md#targets-and-execution) and
[examples/build.py](examples/build.py) before selecting a toolchain route.
The future capability catalog will distinguish buildable, compile-qualified
and execution-qualified combinations.

### Verified compiler routes

The extracted **Linux-hosted** compiler package was checked with the original
build staging directory hidden. The same four-language smoke fixture set
was linked at default optimization and `-O6`:

| Target option | C / Pascal / Modula-2 / BASIC | Execution evidence |
| --- | --- | --- |
| `-mlinux386` | Linked at both settings | Executed under `qemu-i386`; expected output checked |
| `-mlinux68k` | Linked at both settings | Executed under `qemu-m68k`; expected output checked |
| `-mmsdos86` | Linked at both settings | **Link checks only** in this package gate |
| `-mcpm` | Linked at both settings | **Link checks only** in this package gate |

That is **32 successful links** (four languages × four targets × two settings),
including **16 output-checked Linux executions**. This verifies the named
smoke programs, not full language or platform conformance. Separate historical
DOS/CP/M guest results apply only to their recorded compiler/emulator versions;
they do not automatically qualify the current compiler. The wider DOS/CP/M
CI matrix also checks 40 compilation cells across a candidate and a retained
consumer pin, without executing those programs.

These statements are tied to the [29 November 2026 qualification report](doc/REPAIRS-2026-11-29.md),
[validation record](doc/audit/2026-11-29/followup-validation.json), and
[package relocation receipt](doc/audit/2026-11-29/followup-relocation.json)
for compiler candidate `8ef2b7bd`, integrated through
[PR #17](https://github.com/CrispStrobe/ack/pull/17).
The verified source identity and individual results are in those records.

The same package matrix passed again at `ed1c6d4c`, with 32 successful links
and 16 output-checked Linux executions. The
[IEEE follow-up qualification](doc/IEEE-CONSTANTS-2026-11-30.md#qualification),
[validation record](doc/audit/2026-11-30/validation.json), and
[relocation receipt](doc/audit/2026-11-30/relocation.json) bind this
requalification to its exact compiler revision, source tree, and outputs.

The same matrix also passed at the integer formatter candidate `eb8c7e668`.
Its [qualification report](doc/INTEGER-PRINTF-2026-11-30.md#qualification),
[validation record](doc/audit/2026-11-30/printf/qualification.json), and
[relocation receipt](doc/audit/2026-11-30/printf/relocation.json) identify the
verified Linux archive, Windows installer bytes, and exact execution scope.

### Native hosts and packages

Linux builds and the extracted Linux archive have passed the scoped checks
above. CI has also built ACK on macOS and produced a Windows MSYS2/UCRT64
NSIS installer, with verified package/source checksums. **The Windows installer
has not been installation-tested, and macOS package relocation has not been
qualified.** A passing host build is not a guarantee of working programs on
every target. See [release and package qualification](doc/RELEASING.md).

The inherited [historical README](README) describes additional platform
constraints and historical interfaces. The presence of a backend, platform
directory, or historical branch does not by itself establish a working
application route.

## Build on Linux

The CI build uses GCC, GNU Make 4+, Ninja, flex, bison, Lua, Python 3, libconfig,
and pkg-config. One Debian/Ubuntu setup is:

```sh
sudo apt-get update
sudo apt-get install build-essential ninja-build flex bison m4 lua5.3 lua-posix \
    libconfig-dev pkg-config python3 python3-pip qemu-user
python3 -m pip install --target .obj/python-deps libconf==2.0.1
export PYTHONPATH="$PWD/.obj/python-deps${PYTHONPATH:+:$PYTHONPATH}"
make
```

`make` builds the configured platforms and the existing automated tests. Build
products stay under `.obj/`. Set `ACKDIR` to use the staged compiler directly:

```sh
export ACKDIR="$PWD/.obj/staging"
"$ACKDIR/bin/ack" -mlinux386 -ansi -o .obj/hello-linux386 examples/brickwright/smoke.c
qemu-i386 .obj/hello-linux386
```

The example should print `ACK smoke ok`. `qemu-i386` is used explicitly because
not every modern Linux host enables native 32-bit executable support. The m68k
route uses `-mlinux68k` and `qemu-m68k`.

Native tools need an existing writable temporary directory. Set `TMPDIR` when
the system default is unavailable; the driver and both assemblers use this
selection. Missing directories, denied access, full filesystems, and exhausted
file descriptors produce bounded failures. See the
[host temporary-file requirements](doc/HOST-TEMPFILES.md).

The default `make` target builds all configured platforms. To limit the normal
build, edit `PLATS` in the Makefile as its instructions describe; the inherited
build rejects a `PLATS=...` command-line override. For the established DOS/CP/M
subset, the helper below creates a derived Makefile without editing tracked
sources.

### DOS86 and CP/M compilation

```sh
python3 scripts/build-brickwright.py
python3 scripts/brickwright-smoke.py
python3 scripts/brickwright-basic-for.py
```

These commands produce eight language/platform smoke programs, twelve separate
BASIC regression/control programs, and JSON compile receipts under `.obj/`.
They do **not** execute those programs. The [integration plan](doc/BRICKWRIGHT-PLAN.md)
describes the consumer handoff and retained guest evidence. The helpers remain
useful independently of the hosted service.

### Windows and macOS

Windows builds use MSYS2 UCRT64; the [workflow](.github/workflows/release.yml)
records exact dependencies and creates an NSIS installer. The inherited build
skips CP/M on Windows. macOS and expanded Windows compiler qualification remain
available through the opt-in CI routes documented in the
[release guide](doc/RELEASING.md). Only claim a host supported by the qualification
attached to its particular package.

## Use the native compiler driver

The platform option is `-m<platform>`. The driver selects a frontend from the
source suffix:

| Language | Source | Example |
| --- | --- | --- |
| ANSI C | `.c` | `ack -mmsdos86 -ansi -o hello.com examples/brickwright/smoke.c` |
| Pascal | `.p` | `ack -mmsdos86 -o hello.com examples/brickwright/smoke.p` |
| Modula-2 | `.mod` | `ack -mcpm -o hello.com examples/brickwright/smoke.mod` |
| ACK BASIC | `.bas` | `ack -mcpm -o hello.com examples/brickwright/smoke.bas` |

Use `-c` for an ACK object, `-c.s` for assembly, and `-O` through `-O6` for
optimization. ACK objects use ACK's own format and cannot be mixed directly
with arbitrary host-compiler objects. Historical language suffixes and platform
details are described in the original manuals.

## Language compatibility and known limits

The frontends implement historical ACK language dialects, rather than promising
compatibility with every modern compiler or interpreter:

- **C:** The frontend starts from ANSI-era C, with selected later extensions.
  It is not a complete C99, POSIX, or Unicode implementation. UTF-8 bytes are
  accepted in source strings/comments, but the byte-sized `wchar_t` and wide
  literals do not decode Unicode.
- **BASIC:** ACK's BASIC-EM is a line-numbered, Microsoft-BASIC-derived compiler
  dialect, **not** GW-BASIC or BBC BASIC compatibility. Consult the
  [BASIC language manual](doc/basic.doc) and
  [BASIC regression sources](lang/basic/test). The tested integer `FOR` path
  avoids requiring floating-point support; integer overflow remains a limit.
- **Pascal and Modula-2:** These are the historical ACK frontends. Pascal
  invalid-set handling has additional regression coverage, but neither
  frontend is being advertised as universally compatible with modern dialects.
  See the [language reference index](doc/README.md#language-references).

Current implementation boundaries include:

- ANSI C integer `printf` precision streams past the former 128-digit cutoff
  with bounded digit storage, preserving signs, prefixes, widths, `%n`, and
  output errors. Signed minimum values use unsigned magnitude arithmetic.
  The [repair and qualification](doc/INTEGER-PRINTF-2026-11-30.md) cover actual
  Linux 32-/64-bit and macOS native sanitizer checks and linux386/linux68k
  target execution at default optimization and `-O6`. Floating formatting
  retains its separate precision limit, and this repair adds no new modifiers.
- ANSI C integer `scanf` fields stream past the former 512-character cutoff,
  preserving explicit widths, `%n`, assignment suppression, and the next unread
  byte. The scanner uses fixed storage and the existing integer conversion
  routines. The [repair and qualification](doc/SCANF-INTEGER-FIELDS-2026-11-30.md)
  cover native scanner checks and linux386/linux68k execution at both
  optimization settings. Floating `scanf` fields retain their separate
  512-character limit; this is not complete C99 scanning support.
- `NAN` and `INFINITY` are float-typed compiler constants and can initialize
  static objects with IEEE binary32/binary64 formats. The folder represents
  quiet NaNs and signed infinities explicitly, preserves signed zero, and
  rounds an overflowing source type before widening it. Nonfinite constant
  casts to integers and unsupported special-value formats are diagnosed.
  C runtime NaN comparisons use dedicated helpers selected only by the
  `linux386`/`linux68k` platform descriptions; the historical EM comparison ABI
  remains in place for other languages and platforms. See the
  [implementation and exact qualification scope](doc/IEEE-CONSTANTS-2026-11-30.md).
  This does not add floating-environment control, signaling NaNs, NaN payloads,
  directed rounding, or full C99/IEC 60559 conformance.
- `powl` delegates to double-precision `pow` and does not add extended
  precision. The tested unsigned 64-bit conversions do not establish full
  `long long` support across every backend.
- Compiler decimal literals use exact-rational input and round-to-odd
  intermediate arithmetic followed by target rounding for binary32/binary64.
  IEEE EM emission rounds to nearest, with ties to even, before packing bytes.
  The intermediate range, frontend token limits, and tested scope appear in the
  [numeric regression notes](tests/cuf64/README.md). This does not establish
  correctly rounded runtime libc parsing or general Modula-2 floating-point
  conformance.
- `err.h` currently supplies `err`, `errx`, `warn`, and `warnx` but omits the
  BSD program-name prefix and `va_list` variants; see its
  [compatibility scope](tests/err/README.md).
- CP/M floating point in the established integration route remains
  unsupported. DOS floating execution requires a suitable x87 implementation;
  successful compilation is not guest execution.

When evaluating code acceptance, distinguish dialect mismatch, missing runtime
features, compiler defects, and execution problems. The
[qualification plan](PLAN.md) tracks wider language-corpus and runtime work.

## Run the focused regression checks

After building the compiler:

```sh
python3 scripts/test-brickwright-smoke.py
python3 scripts/test-brickwright-basic-for.py
python3 scripts/test-native-numerics.py
python3 scripts/test-decimal-conversion.py
python3 scripts/test-ieee-emission.py
python3 scripts/test-em-float-transport.py
python3 scripts/test-assembler-floats.py
python3 scripts/test-m2-specials.py --platform linux386
python3 scripts/test-m2-specials.py --platform linux68k
python3 scripts/test-host-subprocess.py
python3 scripts/test-host-tempfiles.py --ack .obj/staging/bin/ack
python3 scripts/test-stdlib-conversions.py
python3 tests/inttypes/check-native.py
python3 tests/inttypes/check-printf-native.py
python3 tests/err/check.py --native
bash scripts/check-c-runtime.sh
python3 tests/frontend/check.py --ack .obj/staging/bin/ack --platform linux386 --runner qemu-i386
python3 tests/frontend/check.py --ack .obj/staging/bin/ack --platform linux68k --runner qemu-m68k
```

The first two commands test receipt behavior using simulated drivers. The native
checks exercise algorithms, header configurations, and injected failures with
sanitizers; their adapters do not qualify a target ABI. The temporary-file check
also links real programs with the staged compiler. The runtime and frontend commands
compile and execute real target programs with time limits. Runtime diagnostic
artifacts are retained by the associated workflow.

## Packages, project status, and next steps

CI produces downloadable Linux compiler archives and Windows installer
artifacts, with source-identity manifests and SHA-256 checksums. Versioned
release publication is configured for explicit immutable tags on `main`;
ordinary pushes do not publish a release or move a shared `dev` tag.
**A first versioned release has not yet been published or qualified.**
See [RELEASING.md](doc/RELEASING.md) to verify and use CI artifacts and to
understand host installation limits.

The [roadmap](PLAN.md) distinguishes completed work from future plans:

- **Completed:** M0 reviewed foundation (A1–A3 and B1), release *infrastructure*
  (B2), host filesystem repairs (A5), and A4's decimal-conversion and scoped
  IEEE/static-value/signed-zero and integer scanner/formatter substeps. The
  [IEEE qualification](doc/IEEE-CONSTANTS-2026-11-30.md#qualification) passed
  all six workflows at `ed1c6d4c`, and the
  [integer scanner qualification](doc/SCANF-INTEGER-FIELDS-2026-11-30.md#combined-integration-qualification)
  passed all six at `7b60771b`. The
  [integer formatter qualification](doc/INTEGER-PRINTF-2026-11-30.md#qualification)
  passed all six workflows and nine active jobs at `eb8c7e668`, including
  the BASIC DATA/MCG changes already present in its starting main. Broader
  integer compatibility and floating formatting/parsing remain open in A4.
- **Partly qualified:** M1 native distribution (Linux package relocation works;
  other-host installation, reproducible compiler builds, first release and the
  machine-readable capability catalog remain open); M2 language/runtime
  qualification (focused suites work; broader reproducible corpora and guest
  execution are still needed).
- **Implemented and fixture-qualified Wasm work:** E1's architecture and the four-language CP/M
  compiler route, with a packaged worker API, diagnostics, cancellation,
  request limits, and fixed-fixture native-byte and checked-output comparisons.
  The [continuation report](doc/WASM-LANGUAGES-2026-11-30.md) separates the
  complete Node/Chromium API suite from the narrower per-engine editor tests
  and records the verified downloaded Wasm package and local/CI content
  comparison. The report records PR #43's external merge while native gates
  were pending and keeps newer PR #48 source qualification separate.
  [Closing PR #52](https://github.com/CrispStrobe/ack/pull/52) tracks current
  full native CI and delivery status.
- **Next Wasm implementation work:** complete the remaining
  [Wasm application/browser qualification](doc/WASM.md), including mobile or
  embedded webviews. The offline implementation and local browser checks are
  recorded in the [offline report](doc/WASM-OFFLINE-2026-11-30.md), with final
  combined CI tracked in PR #55. The broader M3 milestone remains open.
- **Planned or under research, not shipped:** browser EM execution or WebAssembly
  application output; additional Wasm compiler targets; new 6502/65C02,
  bare-metal 68000, RP2040 or RV32 routes; and a shared cross-language
  hardware/graphics API. Historical source directories or experiments do not
  count as qualified product support.

For contributions, include a minimized reproducer, exact
language/target/optimization settings, expected and observed behavior, and a
regression oracle. Link third-party corpus findings without copying sources
unless their license permits it. Record source acceptance, linking, execution,
and observed output separately.

ACK originated at the Vrije Universiteit, Amsterdam and has been maintained by
many contributors, including the [upstream project](https://github.com/davidgiven/ack).
This fork retains upstream copyright and attribution; see
[Copyright](Copyright) for the BSD-style license and [README](README) for
the preserved historical introduction.
