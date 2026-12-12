# Amsterdam Compiler Kit (ACK) — CrispStrobe fork

ACK is a retargetable compiler toolchain for classic machines, microcontrollers
and modern hosts. Its C, Pascal, Modula-2, BASIC, Fortran, Occam and Algol 68
frontends use EM, a common intermediate language. ACK can link EM programs for
an interpreter or compile them to machine code. Not every language has a runtime
on every target.

## What can I target?

Select a platform with `ack -mTARGET`. These are representative targets on
`main`, not a promise that every combination is packaged or tested on hardware.

| Architecture or machine | Driver targets and output |
| --- | --- |
| EM virtual machine | `em22`, `em24`, `em44`, `emvm`; interpreter images |
| Intel 8080 / Z80 | `cpm` COM, `z80bench` 8080-compatible binary, `z80native` Z80 binary |
| x86 | `msdos86` DOS COM, `pc86` PC/XT boot image, `linux386` ELF; `win32` PE is experimental and verified under Wine only |
| 6502 / 65C02 | `eater65c02` ROM for the Ben Eater-style board and bw-board emulator |
| Motorola 68k | `linux68000` and `linux68k` ELF; `minix68k` for MINIX |
| 32-bit ARM and Thumb | `linuxarm` ELF, `mps2an385` for QEMU Cortex-M, `rp2040` UF2 for Pico-class boards |
| 8051 / STC | `mcs51`, `stc12`, `stc15`, `stc15w`, `stc89`; Intel HEX, with emulator qualification |
| Other classic ports | `linuxmips`, `linuxppc`, `qemuppc`, `osx386`, `osxppc`, `pdpv7`, and `rpi` (original Pi VideoCore IV, not its ARM CPU) |

**In development:** [Apple Silicon (`osxarm64`)](https://github.com/CrispStrobe/ack/pull/265)
builds and runs a small native console program on the draft branch using Apple's
tools. It is not on `main` and does not yet have a general libc. AVR backend code
is in-tree, but that does not make Arduino Uno/Nano supported board targets.
See the [platform roadmap](PLAN.md) for STM32, micro:bit, AVR boards, RISC-V and
ESP8266, and the [runner guide](doc/WORKFLOWS.md#choose-a-target-and-runner) for
execution options.

## What this fork adds

- **Backends and boards:** revived 6502/65C02 and Z80 paths, extended 68k and ARM
  coverage, and added Thumb/Pico and Windows x86 console targets. Expanded the
  [8051/STC language runtimes](doc/I51-LANGUAGES.md) and added `i51asm` plus
  binary, Intel HEX and UF2 image writers.
- **Languages:** extended [Pascal](doc/PASCAL-DIALECT.md) and
  [BASIC](doc/BASIC-DIALECT.md), qualified ISO Pascal against the PVS suite,
  and integrated Algol 68 frontends.
- **EM and interoperability:** expanded exact 64-bit integer execution in EM.
  The separate [EM44W](doc/WIDE-MODEL-DECISION.md) effort widens addresses for
  native 64-bit targets. Added [WebAssembly builds](doc/WASM.md) for browser
  and Node embedders such as Brickwright, and an [external EM path](doc/EXTERNAL-EM.md)
  for other compilers.
- **Testing and distribution:** added target runners, regression suites,
  emulator checks and release tooling. The [cross-host comparison](doc/HOST-REPRODUCIBILITY.md)
  checks C, Pascal and Modula-2 on EM44 and CP/M at `-O0` and `-O1`.
  The native compiler checks also cover EGO at `-O2` through `-O4`.
  The Windows job covers EM44 only, with shared target files.
  See the [changelog](CHANGELOG.md) and [current plan](PLAN.md) for
  results and remaining gaps.

## Get started

Follow the [native build guide](doc/WORKFLOWS.md#build-on-linux) or the
[release guide](doc/RELEASING.md). With `ACKDIR` pointing to the staged or
installed toolchain, build the Linux/i386 smoke program:

```sh
mkdir -p .obj
"$ACKDIR/bin/ack" -mlinux386 -ansi -o .obj/hello examples/brickwright/smoke.c
qemu-i386 .obj/hello
```

Expected output: `ACK smoke ok`. For tooling and the language manuals,
start with the [documentation index](doc/INDEX.md). For the optional CrispLib
SDK, see [runtime and SDK ownership](doc/WORKFLOWS.md#runtime-and-sdk-ownership).

## History and license

ACK originated at the Vrije Universiteit Amsterdam and was the MINIX 1 and 2
toolchain. This fork builds on the [original project](https://tack.sourceforge.net/about.html)
and [David Given's continuation](https://github.com/davidgiven/ack). See the
[historical README](README) and [Copyright](Copyright) for the original
project notes, BSD-style terms and component notices.
