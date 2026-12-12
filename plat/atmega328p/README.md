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
| ACK EM BASIC `PRINT` | `AVR` | 318 B | 32 B | 10 B |
| ACK Pascal external UART call | `P` | 342 B | 46 B | 14 B |

These measurements use the small assembly runtime in
`console-probe-runtime.s`. Its entry points implement the operations the two
fixtures exercise, including reading a BASIC string descriptor from flash.
