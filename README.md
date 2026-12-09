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
