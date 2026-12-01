# Amsterdam Compiler Kit (ACK) — CrispStrobe fork

**Current continuation:** [Completing the WebAssembly language/platform matrix](doc/WASM-COMPLETION-2026-12-01.md)
packages a candidate **148 language/platform pairs across all 23 maintained
targets**. All seven supplied language families have real compiler routes;
per-target runtime and constrained integer profiles are explicit. EM24 and both
Algol data models, compact/full EM Occam, CP/M and VideoCore Occam are included.
Occam now has a measured profile on every target. The clean combined
native/browser gates are in progress.
Earlier reports retain their original revision and qualification boundaries.

ACK is a **working, native multi-language cross-compiler toolchain** for retro
and legacy machines. Its C, Pascal, Modula-2, BASIC and restored historical frontends share the
EM intermediate representation, optimizers, machine-code generators, linker
tools, and target runtimes. This repository extends the
[original Amsterdam Compiler Kit](https://github.com/davidgiven/ack).

**Available today:** build definitions for 23 target platforms, native compiler
builds and selected target linking, output-checked execution on Linux/i386 and
Linux/m68k, regression-tested compiler/runtime repairs, and downloadable
CI-built packages. See the platform inventory and exact qualification levels
below. The **multi-target WebAssembly compiler** provides a JavaScript API
and dedicated workers for the advertised language/target profiles, with CP/M
as the default. Its separate local application worker runs the emitted CP/M
programs from all six CP/M languages, and its editor supports explicit offline
installation. Start with the
[download and embedding guide](doc/WASM.md), the
[CP/M runner qualification](doc/WASM-CPM-RUNNER-2026-11-30.md), or the
[continuation report](doc/WASM-LANGUAGES-2026-11-30.md) for exact source,
package and qualification status. WebAssembly application output remains
roadmap work; target build definitions and hardware qualification are distinct.

**Start here:** [development plan](PLAN.md) · [documentation index](doc/README.md)
· [foundation audit](doc/AUDIT-2026-11-29.md) ·
[numerical and host repairs](doc/REPAIRS-2026-11-29.md) ·
[IEEE constants and signed zero](doc/IEEE-CONSTANTS-2026-11-30.md) ·
[integer scanner repair](doc/SCANF-INTEGER-FIELDS-2026-11-30.md) ·
[integer printf repair](doc/INTEGER-PRINTF-2026-11-30.md) ·
[Wasm compiler](doc/WASM.md) ·
[four-language Wasm qualification](doc/WASM-LANGUAGES-2026-11-30.md) ·
[offline compiler continuation](doc/WASM-OFFLINE-2026-11-30.md) ·
[CP/M execution in Wasm](doc/WASM-CPM-RUNNER-2026-11-30.md) ·
[historical C pilot qualification](doc/WASM-2026-11-30.md) ·
[package/release guide](doc/RELEASING.md)

**Current development priority:** host the existing ACK compiler in
WebAssembly for in-app and browser use. The [CP/M runner continuation](doc/WASM-CPM-RUNNER-2026-11-30.md)
adds Compile/Run/Cancel to the packaged editor and a `createCpmRunner()` API.
Clean source `0317e3c3` passes local execution in Node, Chromium, Firefox and
WebKit, with 29 programs and 63 controls per host. Each browser also compiles
and runs seven selected programs after a cold restart with the origin stopped.
The qualified 45-file package is retained; PR #57 is integrated as `bb92962b`; that external merge preceded its full
native completion. [PR #63](https://github.com/CrispStrobe/ack/pull/63) tracks
fresh combined target-expansion qualification and delivery.

The earlier [four-language compiler route](doc/WASM.md)
preserves the `ack` driver and emits existing CP/M `.COM` programs at `-O0`
and `-O1`. Integrated main `92e02dc9` passes the hosted-compiler CI gate with 29 fixed
cells in each of native ACK, Node and Chromium: 87 exact-output executions, 58 hosted/native byte
comparisons, and 62 API controls per JavaScript host. The separate editor
embedding gate passes Compile/Cancel/Download interactions in Chromium,
Firefox and WebKit using a smaller single-source `-O0` fixture set; each
engine has its own result. The
[continuation report](doc/WASM-LANGUAGES-2026-11-30.md) records required CI,
engine versions, delivery status and verified package identities. All 34
non-manifest distribution files and 68 decoded target files match the separately
qualified `bf7e6db1` CI package; the manifests preserve different source/build
provenance, and the ZIP hashes differ. The report preserves the external PR #43
merge before full native completion and the newer PR #48 source boundary.
See [closing PR #52](https://github.com/CrispStrobe/ack/pull/52) for current
full native CI and delivery status.
The [offline continuation](doc/WASM-OFFLINE-2026-11-30.md) adds a packaged
editor, explicit verified caching, and a cold browser restart gate with the
HTTP origin stopped. The report preserves local three-engine passes, exact
package identities and the diagnosed Playwright WebKit storage repair.
The implementation is integrated through PR #57, and PR #55 is closed as
superseded. Current combined qualification and delivery are tracked in
[PR #63](https://github.com/CrispStrobe/ack/pull/63). Mobile/webview
qualification remains open. Historical C-only evidence remains
bound to its original revisions in the [earlier report](doc/WASM-2026-11-30.md).

## Available capabilities

- **Compiled languages:** ANSI-era C, Pascal, Modula-2, historical
  ACK BASIC (BASIC-EM), restored fixed-form Fortran 77 through bundled f2c,
  the supplied Occam dialect with real target adapters, and Algol 68S on selected
  2-byte-word/4-byte-pointer and 4-byte-word/4-byte-pointer platforms. They use the native `ack` command and the
  shared EM/backend toolchain; see [language references](doc/README.md#language-references).
- **Cross-target tools:** native `ack` driver, EM optimizers, assemblers,
  linkers, target libraries, and many inherited machine descriptions.
  The qualified routes below are a subset of the source tree's platform inventory.
- **Wasm-hosted compiler:** a JavaScript API and dedicated compiler worker for
  the advertised language/target combinations, with diagnostics, cancellation,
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

ACK has **22 configured target platforms**, not just the four in the
qualification table below. Each has a platform build definition under
`plat/<name>/build.py`; the normal `Makefile` uses `PLATS = all` and the
example build includes target-specific programs. Platform descriptions and
successful example builds are **not** by themselves proof that every language,
runtime function, or generated executable works on hardware.

| `ack -m...` target | Intended output / machine |
| --- | --- |
| `cpm` | Intel 8080 CP/M `.COM` program |
| `em22` | EM22 bytecode file; interpreter/runtime qualification is recorded separately |
| `em44` | EM 4-byte-word/4-byte-pointer load image for the restored full interpreter |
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

`PLATS = all` includes the 22 configured platforms on non-Windows hosts; the
build intentionally omits `cpm`, `em44` and the native Algol bootstrap on Windows.
The full interpreter currently requires a POSIX host; the WebAssembly-hosted
compiler has its own qualified environment. Some other directories under
`plat/` contain shared support or historical experiments rather than
independent configured targets (for example `qemuppc` lacks a `build.py`).

See the [historical platform inventory](README),
[platform-specific notes](doc/README.md#targets-and-execution) and
[examples/build.py](examples/build.py) before selecting a toolchain route.
The [capability catalog](wasm/targets.json) and
[restoration report](doc/WASM-RESTORATION-2026-11-30.md) distinguish scoped
compile/byte-identity results from CPU execution and hardware qualification.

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
