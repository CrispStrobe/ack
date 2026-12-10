# plat/rp2040 — Raspberry Pi Pico (RP2040) support for ACK

The first board-shaped target of the Thumb backend (`PLAN.md` P3, T-THUMB).
A program built here is a real Pico image: `boot2` with the bootrom CRC32 at
flash+0x000, the Cortex-M0+ vector table at flash+0x100, `boot2`-programmed
XIP_SSI, `.data` copied from flash to SRAM, `.bss` cleared, UART0 as the
console, and a UF2 (family `0xe48bff56`) for the ROM's mass-storage boot.

    plat/rp2040/boot2.s           256-byte second stage, ACK assembly
    plat/rp2040/boot.s            vector table, startup, VTOR, fault trap
    plat/rp2040/libsys/write.s    UART0 PL011 console, _exit convention
    plat/rp2040/descr             memory map, linker bases, `cv` -> aout2uf2
    plat/rp2040/build.py          assembles/link/checksum boot2, builds assets
    plat/rp2040/tools/boot2crc.py bootrom CRC32 (pad to 252 + checksum)
    plat/rp2040/tools/rp2040-run.mjs   runs a UF2 on two RP2040 engines
    plat/rp2040/tools/rp2040js-hooks.mjs  module resolve hook for rp2040js

## Building

    make plat/rp2040/+all

installs into `.obj/nat/staging/share/ack/rp2040/`: `boot.o`, `boot2.bin`,
`libsys.a`, `libem.a`, `libend.a` and the headers, plus `as`/`mcg` under
`lib/ack/rp2040/` and `descr/rp2040`.

## Building a program with the ACK driver

    ACKDIR=$PWD/.obj/nat/staging .obj/nat/staging/bin/ack -mrp2040 hello.c -o hello.uf2

The target also links the Pascal runtime and the bare-board startup shim.

    ACKDIR=$PWD/.obj/nat/staging .obj/nat/staging/bin/ack -mrp2040 -.p hello.p -o hello.uf2

Pascal console output and C interop have simulator coverage. The RP2040
runtime omits Pascal's `encaps` procedure because the Thumb backend cannot
lower its register shuffle. The bare-board port provides UART0 console I/O
and has no filesystem or Unix signal delivery.

## Running

The runner loads the bw-board checkout at `.obj/bw-board`. Set `BW_BOARD`
when using a checkout at another path.

    node plat/rp2040/tools/rp2040-run.mjs --uf2 hello.uf2 --engine both
    node plat/rp2040/tools/rp2040-run.mjs --uf2 hello.uf2 --engine rp2040js --json
    node plat/rp2040/tools/rp2040-run.mjs --uf2 hello.uf2 --dump 0x20041000:16

* `rp2040js` — bw-board's `src/rp2040js-adapter.js` imported directly (the
  solve hook maps its bare `rp2040js` import to the copy installed here), with
  `bootFromFlash()`, so boot2 executes and then hands over at flash+0x100.
* `labwired` — the same UF2 converted with bw-board's `uf2ToElf()`, run by the
  `labwired` CLI (v0.26.0, `--chip <rp2040 descriptor>`) with labwired-core's
  rp2040 chip model, which does not execute boot2 (`reset_vector_offset: 0x100`).

Both report the UART0 bytes and the exit status; `--engine both` exits 1 if
they differ.  Exit status 77 means no engine was installed.

`rp2040js` is a Node dependency of this directory (`npm install` here) — the
tests also accept a copy under `.obj/tools/npm/node_modules`.  `labwired` is
looked up at `.obj/tools/labwired` or in `$LABWIRED`.

## The exit convention

`_exit(status)` stores the status at `0x20041FFC`, writes `exit <status>\n`
followed by a single `0x04` (EOT) byte to UART0, and parks.  A runner stops on
the EOT and reads the word; the text lets two emulators be compared byte for
byte.  A fault stores `0xDEAD` there instead and parks.

## Tests

    python3 tests/rp2040/run-tests.py .

compiles the C programs (42, 48, fib, arrays, structs, initialised data,
switch, a `write` console test, integer division), runs each on both engines,
and checks the boot2 checksum, the vector table, the UF2 decode and the Intel
HEX round-trip.
