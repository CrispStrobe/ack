# Amsterdam Compiler Kit (ACK)

ACK compiles C, Pascal, Modula-2, BASIC, Fortran, Occam and Algol 68S
for classic computers, embedded boards and operating systems. The frontends
share an intermediate language called EM. You can run linked EM programs
with an interpreter or generate machine code for a particular target.

[Download an SDK](https://github.com/CrispStrobe/ack/releases) ·
[Build from source](doc/WORKFLOWS.md) ·
[Browse targets](doc/TARGET-SUPPORT.md) ·
[Read the documentation](doc/README.md)

## Run your first program

**With an SDK**, [check the installation](doc/WORKFLOWS.md#use-an-extracted-sdk)
and set `ACKDIR` to the absolute path of the directory containing `bin/ack`.
Choose a Linux or macOS SDK with the EM44 libraries and full interpreter.
For the macOS rc.3 and rc.9 downloads, use a path without spaces. Skip
ahead to the C program.

**From source**, install the [Linux](doc/WORKFLOWS.md#build-on-linux)
or [macOS](doc/WORKFLOWS.md#build-on-macos) dependencies. In the checkout
root, build and test the EM22 and EM44 tools. Use `gmake` on macOS.

```sh
make NINJA="ninja -j2" check-quick
export ACKDIR="$PWD/.obj/staging"
```

With either installation, run the following in a fresh directory.

```sh
cat > hello.c <<'C'
#include <stdio.h>
int main(void)
{
    puts("Hello from ACK");
    return 0;
}
C
"$ACKDIR/bin/ack" -mem44 -ansi -O1 -o hello.out hello.c
"$ACKDIR/lib/ack/em_int" hello.out
```

The program prints `Hello from ACK`. The `-mem44` option selects EM with
four-byte words and four-byte pointers. To see the instructions before
linking, run `"$ACKDIR/bin/ack" -mem44 -c.e -o hello.e hello.c` and open
`hello.e` in a text editor.

To run linked EM22 or EM44 images on another machine, download the
[standalone runner prerelease](https://github.com/CrispStrobe/ack/releases/tag/ack-em-runner-dcb0fde6cc1b08dd873a225af87e9e2d07e981f0)
for Linux x86-64 or Wasm. On Apple Silicon, use the matching SDK to
[package the native interpreter](doc/FULL-EM-RUNNER.md#produce-packages-from-an-sdk).
Node applications can [pin a standalone runner](doc/FULL-EM-RUNNER.md#pin-a-native-runner-in-node)
and verify its interpreter before each run.

For a browser or Node application, start with the
[WebAssembly SDK](doc/WASM.md). Its compiler runs in a worker. The package
provides separate runners for selected output formats. To step through
unoptimized Pascal, inspect values and cancel a paused session, see the
[EM22 and EM44 replay guide](doc/WASM.md#replay-pascal-source-stops-with-a-build-bound-map).
Use the [qualified Wasm prerelease](doc/WASM.md#check-pascal-replay-in-chromium)
for bundled EM22 and EM44 parameter reads, stepping and cancellation.
Node can also [debug trusted programs with native `em_int`](doc/FULL-EM-RUNNER.md#replay-pascal-with-a-native-interpreter).
On Linux, the Node adapter can [pass files to a guest and collect its output](doc/FULL-EM-RUNNER.md#use-guest-files-on-linux).
It checks the interpreter's file limits before writing guest data.
Both full EM adapters can [check fixed-clock support](doc/FULL-EM-RUNNER.md#fixed-guest-wall-clock)
before opening an image.

## What can I target?

Use `ack -mTARGET` to select the platform, startup code, libraries and
output format. The same source can produce very different artifacts.

| Goal | Example target | What to do with the output |
| --- | --- | --- |
| Run a program without a target OS | `em22`, `em24`, `em44` | Load the linked image with the native `em_int` interpreter. |
| Run a CP/M program | `cpm` | Load the COM file in a CP/M-80 environment. |
| Run a DOS program | `msdos86`, `msdos386` | Use DOS for 16-bit COM files. The 386 EXE needs a 32-bit DPMI host and floating-point code needs x87 support. |
| Cross-compile for Linux | `linux386`, `linuxarm`, `linux68k` | Run the ELF image on the target or in the matching QEMU user-mode emulator. Check [i386 memory permissions](tests/linux386/README.md) under a Linux kernel. |
| Build a Windows console application | `win32` | Run the x86 PE32 executable on a compatible Windows system. |
| Build firmware | `rp2040`, `stm32f4`, `stc12`, `atmega328p` | Choose the board and its image format before flashing or simulating. |

The [target guide](doc/TARGET-SUPPORT.md) also covers Z80, 6502, 6800,
MINIX 68k, other ARM boards and experimental ports. It lists runtime
limits and where a guest has actually run. An installed SDK can contain
a subset of the source targets. For Wasm, query the installed package
with [`getCompilerCapabilities()`](doc/WASM.md).

## Simulate and debug firmware

Start with the [runner setup guide](doc/WORKFLOWS.md#choose-a-target-and-runner).
The [Eater 65C02 smoke test](tests/targets/README.md#eater-65c02) checks ROM
reproducibility, serial output, cycles and stack use. The
[two-core replay](plat/eater65c02/tests/README.md) checks startup and reset
for C, Pascal and BASIC. The [Chromium check](plat/eater65c02/tests/README.md#test-a-code-package-in-chromium)
compares offline C and Pascal builds with native ROMs and boots them on
cw-board. See the [released compiler results](doc/audit/2026-12-27/eater-release.json).

The [STC12 Pascal check](doc/WASM.md#standalone-pascal-on-stc12) compiles
a CRC-16 example with the native SDK and the released Wasm compiler.
It compares Intel HEX files and checks UART output, exit status and
hardware stack use in the 8051 emulator.

The Cortex-M tests compare startup, console
output and exit status under QEMU, LabWired and Renode on selected
machines. Pico tests use rp2040js
and LabWired. The [board and circuit guide](doc/TARGET-SUPPORT.md#emulators-and-circuits)
describes the cw-board, 8051/STC, AVR and 65C02 checks and their limits.

## Documentation

- [Tools, CLI, and build reference](doc/TOOLS.md) and [build & usage workflows](doc/WORKFLOWS.md)
- [Architecture and codebase guide](doc/ARCHITECTURE.md) and [language references](doc/README.md#language-references)
- [Data models](doc/TARGET-DATA-MODELS.md) and [external EM producers](doc/EXTERNAL-EM.md)
- [Release verification](doc/RELEASING.md) and [change log](CHANGELOG.md)
- [Contributing](CONTRIBUTING.md), [local and hosted checks](doc/CI-ON-DEMAND.md), [open tasks](PLAN.md) and [completed work](HISTORY.md)

## History and license

ACK originated at the Vrije Universiteit Amsterdam and was the MINIX 1 and 2
toolchain. The CrispStrobe fork builds on the original project and David
Given's continuation. [Original project](https://tack.sourceforge.net/about.html) ·
[Upstream repository](https://github.com/davidgiven/ack) ·
[Historical README](README) · [Copyright and component notices](Copyright)
