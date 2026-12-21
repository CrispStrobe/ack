# ATmega328P startup qualification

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

`plat/atmega328p/descr` and `probe-driver.sh` are an opt-in prototype for one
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
boot copy/clear did not produce `0x1234` and zero. `boot.s` keeps its original
SRAM behavior and exports an `avr_terminal` label at its `rjmp .-2` loop; the
replay stops only at that terminal PC and reads `main`'s r24:r25 return word
directly (never through SRAM). For the 382-byte fixture, the linker showed
`probe_word`/`begdata` at 0x100 and `probe_bss` at 0x108 inside the cleared
`begbss`..`endbss` range 0x108..0x10a. The check reported UART `"AVR\n"`, exit
42, 382 bytes flash, checksum 0x0000bb2f, a checked final EOF record, 8 bytes
peak stack and 30084 instructions to the terminal; simavr reported
`cycles=55118 exit=42 uart="AVR\n" bytes=4`. Wrong terminal PC, exit word and
expected UART line are refused by both replay paths.

Limitations of this prototype (deliberately not platform registration):

* `descr` is not installed by the default build and is not in `PLATS`; the
  host `probe-driver.sh` creates the overlay. A real `plat/atmega328p/build.py`,
  installed `libsys`/`libc`/`libend` archives and release/CI inclusion remain
  open.
* No full libc, stdio/printf/scanf, floating point, or soft-float; only the
  boot UART (`avr_putc`) and the current AVR `libem` helpers are linked.
* `.rom` constants are not copied or read through LPM yet, so the fixture
  avoids string literals and read-only tables; `.data`/`.bss` copy/clear is
  covered by the fixture and `boot.s`.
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
BASIC requires its console and string routines. The general target also
needs a scheme for constants that the compiler addresses as ordinary data.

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
| ACK EM BASIC `PRINT` | `AVR` | 326 B | 32 B | 10 B |
| ACK Pascal external UART call | `P` | 350 B | 46 B | 14 B |

These measurements use the small assembly runtime in
`console-probe-runtime.s`. Its entry points implement the operations the two
fixtures exercise, including reading a BASIC string descriptor from flash.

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

Both board replays used CrispLib `25438d1` and bw-board `c35b7c38`.

## Wired SPI and I²C devices

The [CrispLib AVR bus recipe](https://github.com/CrispStrobe/CrispLib/blob/main/docs/atmega328p-spi-sensors.md)
reuses this platform's reset, startup and UART routines. Both ACK languages
ran the named MAX7219, MCP3008, BH1750, AS5600, and SSD1306 checks on the
simulated Uno R3 and classic Nano. The Arduino images exercise indirect
calls returning an integer or long, byte coercions, 32-bit subtraction
under register pressure, and high-byte relocation of a local flash
address. The AVR assembler tests check the high-byte carry independently.
