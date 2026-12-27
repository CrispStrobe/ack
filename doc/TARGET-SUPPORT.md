# Target and emulator support

This guide describes ACK source on `main`. A driver target selects a
runtime, ABI and output format. A package advertises the targets and
languages included in that particular build. A runner result covers the
programs, machine configuration and observed behavior named in its
test. Use the [release guide](RELEASING.md) to check a downloaded SDK
and the [target data models](TARGET-DATA-MODELS.md) to check ABI widths.

## Target coverage

| Family | What can run | Scope of the evidence |
| --- | --- | --- |
| Full EM | `em22`, `em24` and `em44` load in `em_int`. The built-in Node and browser full runner supports EM22 and EM44. | EM interpreters preserve the configured word and pointer widths. Checked arithmetic, trap and host I/O behavior are model-dependent. The Wasm compiler can emit EM24 even though the built-in runner covers EM22 and EM44. [Wasm capabilities](WASM.md) |
| Compact EM | `emvm`, plus `emvm-mul` as an opt-in direct multiplication profile. | The compact VM has its own instruction subset and overflow policies. Use the full interpreter for tests of the full EM trap contract. [Compact VM profiles](EGO-WORD-RECURRENCES.md) |
| 8080 and Z80 | `cpm` emits CP/M-80 COM programs, `z80bench` exercises the compatible 8080 path, and `z80native` exercises the Z80-specific backend. | The CP/M console suites use a CP/M runner or guest. A warm boot in the ACK CP/M runner supplies a console oracle without a process exit code. [Qualification runner definitions](../tests/targets/runners.json) |
| x86 | `pc86` boots as a PC/XT image, `msdos86` runs under DOS, `msdos386` uses protected-mode DOS, [`linux386`](../plat/linux386/README) emits Linux ELF with separate code and data mappings, and `win32` builds PE32 console binaries. | Test under the corresponding guest or OS. DOS386 requires a 32-bit DPMI host. [Floating-point tests](WASM-DOS386-LOADER-QUALIFICATION.md#floating-point-execution) also check x87 behavior. The Windows target is 32-bit x86. Windows x64 SDK hosting is a separate capability. [DOS386 execution](WASM-DOS386-MATRIX-2026-12-03.md) · [Native Windows console suite](../HISTORY.md#2026-12-12--windows-console-programs) |
| MOS 6502 and W65C02 | `eater65c02` emits a 32 KiB ROM for a W65C02 and VIA serial console. | The [two-core tests](../plat/eater65c02/tests/README.md) cover C, Pascal and a BASIC integer PRINT example. NES needs its own startup, mapper and device contract. [ROM test suite](../plat/eater65c02/tests/) · [NES inventory](NES-6500-SOURCE-INVENTORY.md) |
| Motorola 6800 | `e6800` runs integer and console examples in the external emu6800 emulator. | Experimental target. The suite covers C, Pascal and Modula-2 examples. Floating point and guest file I/O are outside the current runtime scope. [Platform notes](../plat/e6800/README) |
| Motorola 68k | `linux68000` emits baseline 68000 Linux ELF. `linux68k` targets 68020-class Linux. `minix68k` uses the MINIX executable and system interface. | The Linux and MINIX runners have separate fixtures. MINIX has a bounded software floating-point profile. A bare Amiga machine is separate work. [MINIX browser and native checks](audit/2026-12-26/minix68k/README.md) · [Amiga preflight](AMIGA-68000-CPU-PREFLIGHT.md) |
| ARM Linux and classic ports | `linuxarm`, `linuxmips`, and `linuxppc` use the corresponding QEMU user-mode runner. `qemuppc`, `osx386`, `osxppc`, `pdpv7` and `rpi` retain their own platform routes. | The current matrix has execution rows for the Linux targets. A descriptor or Wasm compile row can exist without a matching packaged runner. The `rpi` descriptor targets VideoCore IV, the original Raspberry Pi GPU. [Target matrix](../scripts/target-matrix.py) · [Wasm catalog](../wasm/targets.json) |
| Cortex-M | `mps2an385`, `microbit1`, `stm32f1`, `stm32f2` and `stm32f4` build bare-metal firmware for the QEMU machine layouts below. | Startup, memory initialization, semihosting and fault fixtures establish control-flow and console behavior. Board peripherals and real-time timing need their own tests. [Cortex-M tests](../tests/cortex-m/) |
| RP2040 | `rp2040` makes a UF2 for Pico-style flash boot. C, ACK BASIC and Pascal fixtures use the board startup and UART. | The native suite checks boot layout and runs the image in rp2040js. The same UF2 can also be compared with the LabWired CLI. The runtime and tests are board-specific. Pico BOOTSEL is the intended deployment path. Record cold boot on physical hardware separately. [RP2040 tests](../tests/rp2040/run-tests.py) |
| 8051 and STC | `mcs51` and the four STC targets emit Intel HEX with part-specific memory layouts. | Language, memory limits, interrupts and measured cycle counts are reported for individual parts. The wired LED test checks the modeled MCU pin and circuit. [Language coverage](I51-LANGUAGES.md) · [8051 parity](I51-PARITY.md) |
| AVR | `atmega328p` compiles integer C to Intel HEX for the Uno R3 and classic Nano, with a bounded C library and UART output. Pascal and BASIC examples use the circuit runtime. | Experimental target. Programs run in avr8js and simavr, and random C programs are compared with avr-gcc. Floating point, a heap, files and input are outside the library. No physical board has been tested. [ATmega328P guide](../plat/atmega328p/README.md) |
| AArch64 | `gmake OBJ=.obj/osxarm64 +osxarm64` enables the Apple Silicon Mach-O64 console preview and its scoped C runtime. Use Apple tools for the native Darwin route. | This is opt-in on `main`. Host SDKs for Apple Silicon and an ACK-generated native64 program have different qualification. Linux AArch64 and general native64 SDK promotion have their own gates. [Apple Silicon test guide](../tests/wide-model/w5/README.md) · [Native64 tasks](WIDE-MODEL-TASKS.md) · [Merged preview](https://github.com/CrispStrobe/ack/pull/265) |

The per-language runner inventory is in [the qualification kit](../tests/targets/runners.json).
Run `python3 scripts/target-matrix.py --list` to see the automated platform
matrix. Supply `--staging /path/to/sdk` and one or more `--platform`
options to rerun selected cases. A skipped case identifies a missing tool,
artifact or runner.

## Emulators and circuits

### QEMU

QEMU user mode runs the Linux ELF fixtures. QEMU system mode runs Cortex-M
boards with the reset vector, flash and SRAM layout expected by each ACK
descriptor. The Cortex-M harness checks a simple return, formatted console
output, initialized `.data`, zeroed BSS and the fault path.

| ACK target | QEMU machine | Firmware channel |
| --- | --- | --- |
| `mps2an385` | `mps2-an385` | Cortex-M evaluation-board startup and console |
| `microbit1` | `microbit` | nRF51822 raw image at address zero, semihosting |
| `stm32f1` | `stm32vldiscovery` | STM32F103-class raw flash at `0x08000000`, semihosting |
| `stm32f2` | `netduino2` | STM32F205-class raw flash at `0x08000000`, semihosting |
| `stm32f4` | `netduinoplus2` | STM32F407-class raw flash at `0x08000000`, semihosting |

The fixtures observe guest completion through the emulator. Board I/O and
hardware timings require a model or hardware test for the actual peripherals.
[Build and runner commands](WORKFLOWS.md#choose-a-target-and-runner)

### LabWired

ACK compiles one firmware image per board and runs that same image under QEMU
and the cw-board LabWired adapter. The comparison covers `microbit1`,
`stm32f1` and `stm32f4`. It checks exact semihosting console output and
guest status, plus halt reason, the lack of further execution after exit, and
clearing the exit status on reset. It runs with the LabWired JIT disabled and
enabled. STM32F2 is covered by the QEMU suite.

The runner wraps the raw flash image in an ELF container at the board's load
address. On micro:bit v1 it uses the full 256 KiB nRF51822 flash map so ACK owns
the reset vectors. Use a Node Wasm artifact that exposes
`firmware_exit_code()` and a compatible cw-board adapter. The qualification
used LabWired `eb76403a` and cw-board `5d479028`. These are fixture and
integration results, with no cycle-accuracy claim. The LabWired engine has
other CPU and peripheral profiles, including RISC-V. ACK RV32 code
generation remains a roadmap item. [ACK comparison command](WORKFLOWS.md#compare-cortex-m-firmware-in-qemu-and-labwired) ·
[LabWired revision](https://github.com/CrispStrobe/labwired-core/tree/eb76403ad36a4a24309d40f3201eac549ae17105) ·
[cw-board revision](https://github.com/CrispStrobe/cw-board/tree/5d479028886f67c7c046ef72abac71b9966be921)

A separate RP2040 runner can compare UART bytes and exit status from the same
UF2 in rp2040js and a compatible LabWired CLI. The adapter converts UF2 to ELF
for LabWired, which starts at the application vectors. rp2040js executes
boot2. The suite checks boot2's checksum and the UF2 layout independently.
The dual-engine console result has a limited fidelity scope. Flash boot ROM,
QSPI transactions, peripheral timing and physical board behavior have their
own validation. [RP2040 runner](../plat/rp2040/tools/rp2040-run.mjs) ·
[RP2040 build and replay notes](../NOTES-RP2040.md#4-m4--the-runners)

### cw-board (bw-board)

cw-board powers firmware and circuit simulation in CrispWright. Its machine
adapters load the appropriate ROM, HEX, UF2 or guest artifact and connect
modeled device pins to a circuit. Circuit analysis, debugger controls and
peripheral coverage depend on the selected adapter and component models.
[Engine and supported workflows](https://github.com/CrispStrobe/cw-board)

| ACK artifact | How it is exercised |
| --- | --- |
| Eater 65C02 ROM | The W65C02/VIA machine runs the ROM and records serial output. [C matrix and stack measurements](../tests/targets/README.md#eater-65c02) · [Platform examples](../plat/eater65c02/tests/run-tests.sh) |
| 8051/STC Intel HEX | The emu8051-stc bridge drives a modeled LED circuit. The ACK workflow checks the pin and LED behavior on the five part profiles. [ACK circuit check](../scripts/i51-circuit.mjs) |
| Pico UF2 | ACK runs the firmware in rp2040js. cw-board also provides an RP2040 adapter based on that core. [ACK Pico tests](../tests/rp2040/run-tests.py) |
| Uno/Nano fixture Intel HEX | The freestanding AVR examples exercise hardware startup, UART and Timer 1, plus selected motor, SPI and I²C devices with the circuit runtime. [AVR fixture commands](../plat/atmega328p/README.md) |
| Cortex-M raw image | The LabWired bridge adapts the image for a selected debug target as described above. |
| Retro guest programs | cw-board also has Z80 and x86 machine paths. Use the applicable guest and loader for CP/M, DOS or boot images. [cw-board guest loading guide](https://github.com/CrispStrobe/cw-board/blob/master/docs/WORKFLOWS.md#select-a-machine-and-load-an-artifact) |

ACK scripts and older checkouts still use the name `bw-board` and the
`BW_BOARD` environment variable.

### Renode

The opt-in STM32F4 check runs the same ACK raw flash image on Renode's
STM32F4 Discovery model and QEMU's Netduino Plus 2 model. Both start
with nonzero values in the fixture's data and BSS slots. The runner
checks that the boot code restores initialized data and clears BSS,
then compares the exact semihosting console output and guest exit
status. Renode reports the status in the semihosting log. The host
process status reports whether the monitor completed.

This check covers startup and console behavior on the two models.
Peripheral traffic, interrupt timing and physical boards need their own
fixtures. Renode's platform descriptions and Robot Framework support can
be used to add those checks. [ACK runner setup](WORKFLOWS.md#compare-stm32f4-firmware-in-qemu-and-renode) ·
[Renode platform descriptions](https://renode.readthedocs.io/en/latest/advanced/platform_description_format.html) ·
[Renode test harness](https://renode.readthedocs.io/en/latest/introduction/testing.html)

## Where to find verification and release history

- [WORKFLOWS.md](WORKFLOWS.md) has build prerequisites and reproducible runner commands.
- [RELEASING.md](RELEASING.md) and the [published releases](https://github.com/CrispStrobe/ack/releases) describe the assets users can install. Release notes are tied to the source they describe.
- [HISTORY.md](../HISTORY.md) and linked audits retain run IDs, source revisions, artifact receipts and predecessor results.
- [PLAN.md](../PLAN.md) tracks current claims, unfinished targets and qualification work.
