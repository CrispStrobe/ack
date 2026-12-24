# ATmega328P platform

## C programs

This experimental platform compiles integer C for a 16 MHz Uno R3 or classic
Nano. It has been tested in simulators and not yet on a board. Release packages
and the default build include it. To build only this platform and compile a
program to Intel HEX:

```sh
make plat/atmega328p/+all
ACKDIR=.obj/staging .obj/staging/bin/ack -matmega328p -O -o hello.hex hello.c
```

`printf`, `puts` and `write` send to UART0 at 9600 baud, 8N1. A newline is one
byte, without a carriage return. The C library has no input, heap, files, time
or floating point, and a program that needs one of them does not link. String
literals and other constants use SRAM as well as flash.

`printf` and `qsort` together make a 6 KB image. `avr_putc` and `write` are
much smaller.

Test an extracted copy of the installed SDK in avr8js:

```sh
ACKDIR=.obj/staging AVR8JS_DIR=.obj/avrjs sh tests/atmega328p/run-sdk.sh
```

### Test a real board

`tests/atmega328p/board.c` checks arithmetic, division, `long`, structs, calls
and `longjmp` on an Uno R3 or a classic Nano. It overwrites the program on the
board. Nothing has to be connected to the pins.

```sh
ack -matmega328p -O -o board.hex tests/atmega328p/board.c
avrdude -p m328p -c arduino -b 115200 -P /dev/ttyACM0 -U flash:w:board.hex:i
```

The port of a Nano is often `/dev/ttyUSB0`, and one with the old bootloader
needs `-b 57600`. On macOS the port is `/dev/cu.usbmodem...` or
`/dev/cu.usbserial...`, on Windows `COM3` or similar.

Then open the port at 9600 baud, for example in the serial monitor of the
Arduino IDE. Opening it restarts the program. It prints one line for each
check and `7 passed, 0 failed`. The LED `L` stays on if all checks passed and
blinks if one failed.

[AVR notes](../../NOTES-AVR.md) section 22 lists the parts and measurements.

## Startup qualification

This freestanding startup example targets the 16 MHz Uno R3 and classic
Nano CPU profile. The ACK assembler, linker and Intel HEX writer produce the
image. avr8js starts with deliberately incorrect values in SP, the zero
register and SRAM. The probe verifies the reset code, .data, .bss and UART0
and measures the Timer 1 pulse on D9.

Set `OBJ` to an ACK native build directory and `AVR8JS_DIR` to a directory
with a local `node_modules/avr8js`. Run these commands from the ACK checkout.

```sh
work=$(mktemp -d)
"$OBJ/mach/avr/+as/as" -o "$work/boot.o" plat/atmega328p/boot.s
"$OBJ/mach/avr/+as/as" -o "$work/probe.o" plat/atmega328p/startup-smoke.s
"$OBJ/staging/lib/ack/em_led" -a0:2 -a1:2 -a2:1 -a3:1 -b0:0 -b2:0x100 \
    -o "$work/probe.out" "$work/boot.o" "$work/probe.o"
"$OBJ/staging/bin/aout2hex" -b 0 -r "$work/probe.out" "$work/probe.hex"
node plat/atmega328p/replay-startup.mjs "$work/probe.hex" "$AVR8JS_DIR"
```

The measured D9 pulse is 9.9964 ms. This 165-byte fixture uses one
initialized byte and one zero-initialized byte of SRAM.

## Experimental ACK driver prototype

`plat/atmega328p/probe-descr` and `probe-driver.sh` are the earlier prototype of one
ATmega328P ACK driver command. The script stages a temporary `ACKDIR` overlay
from an existing ACK native build, assembles the platform boot/probe objects,
and runs `ack -matmega328p -o driver-probe.hex driver-probe.c`; the ACK driver
then runs `cpp`, `cem`, `opt`, `be` (`mcg`), `as`, `led` and `cv` (`aout2hex
-b 0 -r`). The resulting Intel HEX image is replayed by `replay-driver.mjs`
on avr8js and, when `cc`, `pkg-config`, libsimavr and libelf are installed, by
`simavr-hex.c` on simavr. An installed simavr that fails to build or replay
is a test failure; only absent dependencies skip the simavr check.

```sh
OBJ=/path/to/ack-build AVR8JS_DIR=/path/to/avr8js \
    sh plat/atmega328p/probe-driver.sh
```

The fixture `driver-probe.c` is integer-only and emits `AVR\n` through the
boot console (`avr_putc`). It also keeps an initialized word in `.data` and a
zero-initialized word in `.bss` and returns distinct failure words if the
boot copy and clear routines fail to produce `0x1234` and zero. Both replays
fill SRAM with `0xa5` before reset so the fixture exercises both routines.
The replays read `main`'s return word from r24:r25 at the linked
`avr_terminal` loop and allow two UART frame times for pending output.
`rom-literal.c` checks that a string literal reads back through an ordinary
pointer. It prints `ROM\n` and returns 42, or 2 if the literal is wrong.
The `driver-probe.c` fixture produced UART `AVR\n`, exit 42, 260 bytes of flash and 8 bytes
of peak stack. Both replays reject an incorrect terminal PC, exit word or
UART line. The avr8js replay also rejects missing EOF and non-HEX text.

The `atmega328p-driver-probe` row in the target matrix runs this same script
with the staged host tools and pinned avr8js. These limits apply to the
prototype.

* No full libc, stdio/printf/scanf, floating point, or soft-float; only the
  boot UART (`avr_putc`) and the current AVR `libem` helpers are linked.
* The compiler puts constants in `.data`, and `boot.s` copies them to SRAM,
  so ordinary pointers can read string literals. Each literal uses SRAM as
  well as flash. Hand-written `.rom` data stays in flash and needs LPM.
* ATmega328P at 16 MHz with USART0 at 9600 8N1 only; the CPU model sets
  RAMEND 0x08FF. No ATmega2560 memory map, boot loader protocol or stack
  overflow guard is implemented.
* C `main` is called directly by `boot.s`; there is no C runtime startup,
  argc/argv, `exit()`/atexit processing, or return-value flush. The clean exit
  convention is the boot terminal self-jump with `main`'s r24:r25 return word.
* The prototype `simavr-hex.c` bounds HEX loads to the 32 KiB ATmega328P flash,
  loads the exact bytes with `avr_loadcode`, captures UART output through
  simavr's output IRQ event and waits for the final byte inside its budget.

With the same native build, run
`OBJ=/path/to/build sh plat/atmega328p/probe-frontends.sh` to compile
and assemble one ACK Pascal external call and one ACK EM BASIC program
that prints text. The check covers AVR stack adjustment and immediate
operands emitted by both frontends. The assembler preserves references
to the platform runtime for the link step.

Native BASIC and Pascal still need the platform description and their
EM22 runtime and file startup. Pascal's default 1024-byte file buffers
produce 2076 bytes of static storage in a small program with output,
so the platform needs matched compact compiler and runtime buffer sizes.
BASIC requires its console and string routines.

Build both fixtures from source and verify native UART output by running
this from the ACK checkout.

```sh
OBJ=/path/to/build AVR8JS_DIR=/path/to/avr8js/project sh plat/atmega328p/probe-console.sh
```

The probe reports the flash image size, the SRAM span through the end of BSS
(including linker padding), and the lowest stack pointer observed through the
final output byte.

| Fixture | UART | Flash | Static SRAM | Peak stack |
| --- | --- | ---: | ---: | ---: |
| ACK EM BASIC `PRINT` | `AVR` | 318 B | 48 B | 10 B |
| ACK Pascal external UART call | `P` | 322 B | 46 B | 14 B |

These measurements use the small assembly runtime in
`console-probe-runtime.s`. Its entry points implement the operations the two
fixtures exercise, including reading a BASIC string descriptor.

## Wired L293D motor probe

Build the two Intel HEX images using the published CrispLib GPIO provider,
L293D driver, and named bindings for a 16 MHz Uno R3 or classic Nano.

```sh
OBJ=/path/to/ack-build CRISPLIB=/path/to/CrispLib \
    sh plat/atmega328p/probe-l293d.sh /path/to/firmware
```

The ACK EM BASIC program calls `clbmotorbegin`, `clbmotorforward`,
`clbmotorreverse`, `clbmotorcoast`, `clbmotorbrake`, and `clbdelayms`.
The Pascal program uses the corresponding `ClMotor*` functions and
`ClDelayMs`. Both use the Brickwright Uno/Nano L293D circuit with D9 for
enable, D4 for IN1, and D5 for IN2.

Run the existing Brickwright replay from a checkout with the pinned Circuit
runtime dependencies installed. Repeat for `uno` and `nano` with
`ack-basic.hex` and `ack-pascal.hex`.

```sh
node scripts/verify-crisplib-avr-l293d.mjs uno /path/to/firmware/ack-basic.hex
```

The replay checks two cold boots, bridge pin order, shaft direction,
250 ms forward, 260 ms reverse, and 120 ms of braking. It stalls Timer 1
under forward drive and requires the error path to release enable within
10 ms. The firmware uses a small fixture runtime and links the six exercised
CrispLib functions from the generated bindings. A general ACK AVR driver
installation still requires compiler target registration and the BASIC and
Pascal language runtimes.

| Fixture | Flash | Static SRAM | Forward / reverse / brake | Timer fault to enable low |
| --- | ---: | ---: | --- | ---: |
| ACK EM BASIC | 9,953 B | 60 B | 250.286 / 260.285 / 120.285 ms | 8.223 ms |
| ACK Pascal | 9,177 B | 54 B | 250.273 / 260.272 / 120.272 ms | 8.207 ms |

Both board replays used CrispLib `25438d1` and bw-board `c35b7c38`. They
predate constants in `.data`. With CrispLib `f25dda7` and its
[prefix patch](../../doc/audit/2026-12-22/crisplib-avr-prefix.patch), BASIC
took 14,664 bytes of flash and 100 of SRAM, and Pascal 13,852 and 142. Both
passed the same replay on both boards. The present code generator makes them
4,746 and 4,654 bytes, with 100 and 70 of SRAM. Those have not been replayed.

## Wired SPI and I²C devices

The [CrispLib AVR bus recipe](https://github.com/CrispStrobe/CrispLib/blob/main/docs/atmega328p-spi-sensors.md)
reuses this platform's reset, startup and UART routines. Both ACK languages
ran the named MAX7219, MCP3008, BH1750, AS5600, and SSD1306 checks on the
simulated Uno R3 and classic Nano. The Arduino images exercise indirect
calls returning an integer or long, byte coercions, 32-bit subtraction
under register pressure, and high-byte relocation of a local flash
address. The AVR assembler tests check the high-byte carry independently.
