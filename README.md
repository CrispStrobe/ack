# Amsterdam Compiler Kit (ACK)

ACK is a retargetable compiler toolchain for modern hosts and classic machines.
Its language frontends emit EM, a common intermediate representation. The
driver can link runnable EM programs for the interpreter or translate EM
to machine code for a selected target.

This repository contains the native driver, language frontends, machine
backends and runtimes, plus a WebAssembly package for embedding the compiler
in other applications.

## Get started

Build the [native toolchain on Linux](doc/WORKFLOWS.md#build-on-linux), or
install a package using the [release guide](doc/RELEASING.md). Once
`ACKDIR` points to your installation, build and run the supplied Linux/i386
example. Create the output directory first if you installed a package.

```sh
mkdir -p .obj
"$ACKDIR/bin/ack" -mlinux386 -ansi -o .obj/hello examples/brickwright/smoke.c
qemu-i386 .obj/hello
```

The program prints `ACK smoke ok`. The [target and runner table](doc/WORKFLOWS.md#choose-a-target-and-runner)
explains how to select a guest machine or produce an EM program.

## What this fork adds

- **8051 / STC microcontrollers**: `-mstc12`, `-mstc15`, `-mstc89`,
  `-mstc15w` and `-mmcs51`, with C, Pascal, Modula-2, BASIC and Occam
  runtimes, Intel HEX output, and the `i51asm` assembler front end. See
  [languages](doc/I51-LANGUAGES.md), [parity with SDCC](doc/I51-PARITY.md)
  and [i51asm](doc/I51-ASM.md).
- **RP2040 and ARMv6-M**: `-mrp2040` writes UF2 images; `-mmps2an385` runs
  on QEMU.
- **Image writers**: `aout2hex`, `aout2bin`, `aout2uf2`.
- **More targets and EM work**: win32 (experimental, verified under wine only), 65C02, Z80, AVR, a 64-bit-exact EM
  interpreter, Algol 68, and extended Pascal and BASIC dialects.

The [changelog](CHANGELOG.md) lists each release.

## Install a release package

Download the archive for your host, its `.manifest.json` and its `.sha256` from the
[releases page](https://github.com/CrispStrobe/ack/releases),
and check them before you unpack:

```sh
sha256sum --check ack-v0.1.0-rc.1-linux-x86_64.sha256   # macOS: shasum -a 256 -c
tar xzf ack-v0.1.0-rc.1-linux-x86_64.tar.gz             # creates ./ack
export ACKDIR=$PWD/ack PATH=$PWD/ack/bin:$PATH
ack --version
```

On Windows, run `ack-<version>-windows-x86_64-setup.exe`. Install to a path
without spaces.

### Flash an STC part

ACK writes Intel HEX from address 0, which any STC flasher reads unchanged.
ACK does not ship a flasher. For example, with
[stcgal](https://github.com/grigorig/stcgal) (`pip install stcgal`):

```sh
ack -mstc12 -O -o blink.ihx blink.c
stcgal -P stc12 -p /dev/ttyUSB0 blink.ihx   # power-cycle the board when stcgal asks
```

Use `-P stc15` for STC15 parts, and `-P stc89` for STC89 parts. Assembly
sources go through `python3 "$ACKDIR/share/ack/i51asm/scripts/i51asm" file.a51`.
For RP2040, copy the `.uf2` to the board's BOOTSEL USB drive.

## Find a workflow

| I want to | Read |
| --- | --- |
| Find any document in this tree, with its status | [Documentation index](doc/INDEX.md) |
| Build and test the compiler or compile a first example | [Native workflows](doc/WORKFLOWS.md) |
| Compile and run in a browser or Node worker | [WebAssembly API and packaging](doc/WASM.md) |
| Link EM from Cowgol, CrispBASIC or another frontend | [External EM](doc/EXTERNAL-EM.md) |
| Compile Logo: CrispLogo's `logoc --target c89` emits compact C89 for ACK (EM22/EM44, CP/M, DOS, Linux/i386) | [CrispLogo compact C89](https://github.com/CrispStrobe/CrispLogo/blob/main/docs/COMPACT-C89.md) |
| Check integer widths, alignments and exact64 operations | [Target data models](doc/TARGET-DATA-MODELS.md) and [full-EM integer qualification](doc/EM64-QUALIFICATION-2026-12-04.md) |
| Understand EM instructions or interpreter options | [Language references](doc/README.md#language-references) and [interpreter manual](util/int/int.1) |
| Check supported Pascal and BASIC dialects and compatibility gaps | [Pascal dialect guide](doc/PASCAL-DIALECT.md) and [BASIC dialect guide](doc/BASIC-DIALECT.md) |
| Install, verify or publish toolchain packages | [Release workflow](doc/RELEASING.md) |
| Work on a compiler pass, runtime or backend | [Architecture and tools](doc/README.md#architecture-and-tools) |

In the standalone browser editor, choose **Run** after compiling for CP/M,
EM22 or EM44. **Download** saves the compiled image. See the
[editor guide](doc/WASM.md#offline-editor-continuation) for offline use.

The [documentation index](doc/INDEX.md) lists every man page, white paper and
engineering note with a one-line description and whether it is current, partly
outdated or historical. The [architecture note](doc/ARCHITECTURE.md) describes
the compilation pipeline. The [language, target and qualification
table](doc/README.md) collects the reference material. Include the language,
target, compiler command and a small runnable example when reporting compiler
behavior.

## History and license

ACK originated at the Vrije Universiteit Amsterdam and was the default
toolchain for MINIX 1 and MINIX 2. This work builds on the
[original project](https://tack.sourceforge.net/about.html), [see tack.sf.net](http://tack.sf.net), and
[David Given's continuation](https://github.com/davidgiven/ack).
The historical [README](README) and original manuals remain in the repository.

See [Copyright](Copyright) for the BSD-style terms and consult the component
notices when redistributing packages.
