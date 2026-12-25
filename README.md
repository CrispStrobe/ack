# Amsterdam Compiler Kit (ACK)

ACK is a retargetable compiler and assembler toolchain for classic computers,
embedded targets and modern hosts. Its C, Pascal, Modula-2, BASIC, Fortran,
Occam and Algol 68 frontends use EM, a common intermediate language.
ACK can link an EM image for an interpreter or generate machine code.
Language runtimes vary by target.

## Run your first program

[Install a native SDK](https://github.com/CrispStrobe/ack/releases) or
[build from source](doc/WORKFLOWS.md#build-on-linux). From a source
checkout, run this example with a POSIX SDK that includes the full EM
interpreter. For an extracted SDK, point `ACKDIR` at the directory
containing `bin/ack`. In extracted native archives,
`share/doc/ack/SOURCE.txt` points to matching source documentation.

```sh
export ACKDIR="$PWD/.obj/staging"
mkdir -p .obj/demo
(
    cd .obj/demo
    "$ACKDIR/bin/ack" -mem44 -O1 ../../examples/brickwright/smoke.c -o smoke.out
    "$ACKDIR/lib/ack/em_int" smoke.out
)
```

Expect `ACK smoke ok`. EM44 uses four-byte words and pointers.
The browser and Node SDK provides an alternative compile-and-run path
for EM22 and EM44. [Native workflows](doc/WORKFLOWS.md) ·
[WebAssembly SDK](doc/WASM.md)

## What can I target?

Select a driver target with `ack -mTARGET`. These rows describe the
current source tree. An SDK can contain a smaller set, and runtime,
emulator and hardware coverage vary by target.

| Architecture | Driver targets and execution |
| --- | --- |
| EM virtual machine | `em22`, `em24`, `em44` for the full interpreter. `emvm` and `emvm-mul` for the compact VM. |
| Intel 8080 and Z80 | `cpm` produces CP/M-80 COM files. `z80bench` exercises the 8080-compatible path and `z80native` generates Z80 code. |
| x86 | `pc86` PC/XT boot images, `msdos86` 16-bit DOS COM, `msdos386` protected-mode DOS, `linux386` Linux ELF, and `win32` x86 PE32 console executables. |
| 6502 and 65C02 | `eater65c02` produces ROMs for the Ben Eater-style W65C02 with a VIA console. |
| Motorola 6800 and 68k | `e6800` is an experimental integer and console target for emu6800. `linux68000` and `linux68k` produce Linux ELF. `minix68k` targets the MINIX 68k ABI. |
| ARM and Cortex-M | `linuxarm` produces 32-bit Linux ELF. `mps2an385`, `microbit1`, `stm32f1`, `stm32f2` and `stm32f4` produce QEMU-tested bare-metal images. `rp2040` produces Raspberry Pi Pico UF2. |
| 8051 and STC | `mcs51`, `stc12`, `stc15`, `stc15w` and `stc89` produce Intel HEX. The CPU and circuit tests exercise specific parts and runtime profiles. |
| AVR | `atmega328p` is an experimental integer C target for the Arduino Uno R3 and classic Nano. It produces Intel HEX and has been tested in avr8js and simavr, not on a board. [ATmega328P guide](plat/atmega328p/README.md) |
| Other classic ports | `linuxmips`, `linuxppc`, `qemuppc`, `osx386`, `osxppc`, `pdpv7` and `rpi` (original Raspberry Pi VideoCore IV GPU). Execution coverage differs by port. |
| Apple Silicon preview | `osxarm64` is an opt-in Mach-O64 console target built with Apple tools and a scoped C runtime. |

The [target and emulator guide](doc/TARGET-SUPPORT.md) describes the
artifact formats, tested behavior and gaps. See the [Wasm catalog](wasm/targets.json)
for packaged compiler and runner availability.

## Simulate and debug firmware

| Tool | What ACK exercises |
| --- | --- |
| QEMU | Linux guest execution and Cortex-M startup. The board suites check reset vectors, initialized data, BSS, semihosting output, exit status and fault handling. |
| LabWired | ACK compares the same `microbit1`, `stm32f1` and `stm32f4` images with QEMU. The Node runner checks console bytes, guest exit status and debugger halt and reset behavior with JIT disabled and enabled. A separate Pico runner compares UART and exit status with rp2040js. |
| cw-board (formerly bw-board) | ACK checks Eater 65C02 ROMs and 8051/STC LED circuits with the board engine. Freestanding AVR fixtures exercise selected UART, timer and circuit behavior. Pico uses the engine's rp2040js adapter. |
| Renode | An opt-in STM32F4 check runs the same ACK image as QEMU and compares data/BSS startup, console output and guest exit status. Peripheral coverage depends on the selected model. |

[Runner setup and fidelity limits](doc/TARGET-SUPPORT.md#emulators-and-circuits)

## Documentation

- [Builds, first programs and runner commands](doc/WORKFLOWS.md)
- [Targets, runtime limits and emulator coverage](doc/TARGET-SUPPORT.md)
- [WebAssembly embedding](doc/WASM.md) and [external EM producers](doc/EXTERNAL-EM.md)
- [Target data models](doc/TARGET-DATA-MODELS.md) and [language guides](doc/README.md)
- [Packages and release verification](doc/RELEASING.md)
- [CI workflows](doc/CI-ON-DEMAND.md) and [contributing guide](CONTRIBUTING.md)
- [Development plan](PLAN.md), [delivery history](HISTORY.md) and [changelog](CHANGELOG.md)

## History and license

ACK originated at the Vrije Universiteit Amsterdam and was the MINIX 1 and 2
toolchain. The CrispStrobe fork builds on the original project and David
Given's continuation. [Original project](https://tack.sourceforge.net/about.html) ·
[Upstream repository](https://github.com/davidgiven/ack) ·
[Historical README](README) · [Copyright and component notices](Copyright)
