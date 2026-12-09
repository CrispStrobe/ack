# Languages on the STC parts (I51-PLAN M4)

`scripts/test-i51-languages.py` (CI, `ccpp.yml`) builds and runs a cell for
every target and language on emu8051-stc at the pinned ref `df59238`. This is
level 3 (emulator). Level 5 (physical board) has not been run for any cell yet.

Each cell has three fixtures:

- **empty**: the smallest program in the language. Its size is the runtime
  floor recorded below.
- **integer**: a self-checking integer fixture that reports only through the
  exit status: `tests/smallboard-runtime/*-arithmetic.*`, or Occam's
  `tests/occam-i51/integers.ocm`. A negative control with one wrong
  expectation must take the language's own error path, with the exact
  diagnostic and status byte.
- **console**: the z80bench parity `sums` program (an integer loop and a
  call, printed through the language's console library). It is an inline
  equivalent for C, and `tests/occam/hello.ocm` for Occam.

Each result is `pass`, `no-mem` (the linker refuses the image because code is
larger than flash or data is larger than the RAM below the stack, or reset
stops with `0xED`) or `fail`. The script holds the expected result of every
cell. A failure is listed as a failure and the cell is kept. Any change,
whether a regression or an improvement, fails CI until the table and this
document are updated.

## Matrix (level 3)

| Target (flash / RAM below stack) | C | Pascal | Modula-2 | BASIC | Occam |
| --- | --- | --- | --- | --- | --- |
| stc12 (60 KB / 800 B xdata) | int, console | int, console | int, console | int, console | int, console |
| stc15 (60 KB / 1.6 KB xdata) | int, console | int, console | int, console | int, console | int, console |
| stc89 (8 KB / 256 B) | int, console | int, console | int, console | int, console | int, console |
| stc15w (8 KB / 256 B) | int, console | int, console | int, console | int, console | int, console |

Every integer cell passes with its negative control. On stc12/stc15, the
Pascal diagnostic carries the line number (`, 12: error number 68`).

## Runtime size per language

These are linked images at `-O`. "Floor" is the empty program. "endbss" is
the end of static data, where `.stacktop` is 928 on stc12, 1,696 on stc15
and 224 on stc89/stc15w.

| Language | stc12 floor / integer / console (bytes) | stc12 endbss (empty / console) | stc89 floor / integer / console | stc89 endbss (console) |
| --- | --- | --- | --- | --- |
| C | 306 / 651 / 3,974 | 22 / 94 | 309 / 713 / 4,313 | 68 |
| Pascal | 3,095 / 3,527 / 4,564 | 253 / 271 | 3,103 / 3,521 / 4,600 | 66 |
| Modula-2 | 1,791 / 2,139 / 7,849 | 73 / 443 | 1,755 / 2,082 / 7,920 | 56 |
| BASIC | 3,182 / 3,492 / 8,019 | 188 / 461 | 2,455 / 2,765 / 7,669 | 175 |
| Occam | 1,777 / 2,301 / 7,107 | 95 / 156 | 2,001 / 2,541 / 7,472 | 96 |

The full per-cell figures, including stc15 and stc15w, are in the
`qualification.json` receipt (`ack-restored-runtimes-<sha>` artifact,
`i51-languages/`). The 8 KB limit is 8,192 B on stc89 and 8,185 B on
stc15w; RAM for data ends at 0xb0 (176) there.

## Console libraries on i51

Until 2026-12-09 five console cells were no-mem: Modula-2 on stc12 (data
and bss ended at 0x4a0 against 0x320) and Modula-2 (about 20.9 KB) and
BASIC (about 18.2 KB) on the 8 KB parts. The i51 platforms now select
smaller library variants in `plat/<part>/include/ack/plat.h`; the defaults,
and so the CP/M, DOS and Linux libraries, are unchanged.

Modula-2 (all four i51 parts):

- `ACKCONF_M2_UNIX_SIGNALS 0` (already set on stc89/stc15w, now also on
  stc12/stc15): no `sigtrp` table (96 B), no signal list and no libsys
  `signal` (60 B of data). EM traps are handled as before.
- `ACKCONF_M2_INOUT_DIRECT 1`: `InOut` reads file descriptor 0 and
  writes 1 a character at a time, and reports the `ReadInt`/`ReadCard`
  number errors on 2 as `: message` (Traps.Message without a file or
  program name). It links neither `Streams` (about 4.5 KB of code and
  three buffers) nor `Traps` (whose `Message` uses two 256-byte stack
  buffers). The Open procedures accept only `-` and otherwise set
  `Done := FALSE`, as `OpenStream` fails without a file system.
- `ACKCONF_M2_STREAMS_HEAP 0` and `ACKCONF_M2_BUFSIZ 16`: a program that
  uses `Streams` itself does not link `Storage` (OpenStream reuses closed
  stream records only, otherwise `nomemory`), and the three static
  buffers are 16 B.
- On every platform, `FIF` and `FEF` moved from `EM.e` to their own member
  `EMfloat.e`: `TRP`, `SIG`, `LINO` and `FILN` no longer link the float
  runtime (about 0.8 KB on i51).

The 32 `CallAtEnd` slots (64 B) stay: `scripts/test-exit-callbacks.py`
checks the capacity on stc12, stc89 and stc15w.

BASIC (library split on every platform, no change in behaviour):

- `INKEY$` (`inkey.c`), `OPEN`/`EOF` (`opnchn.c`) and floating-point
  `PRINT`/`STR$` (`prfnum.c`) are separate members, so integer and string
  output no longer link the string runtime and allocator, `fopen`, and
  printf's float formatting. Integer `PRINT` formats its digits itself
  (byte-identical to `" %d "`/`"-%d "`, checked against sprintf for every
  value from -70,000 to 70,000 on the host). Its buffer is now 3 *
  sizeof(int) + 4 bytes instead of 40, which the 8 KB parts' EM stack
  needs.
- `ACKCONF_BASIC_CHANNELS 0` on stc89/stc15w: no user file channels (the
  table costs 10 B per channel; a channel number above it is error 27).
  Other platforms keep 15. A program with OPEN links `fopen` and is larger
  than 8 KB on these parts anyway (12.7 KB for a three-line example).

Margins on the 8 KB parts: Modula-2 console 272 B of flash on stc89 and
227 B on stc15w; BASIC console 523 B and 478 B of flash, but only 1 B of
data (ends at 0xaf against 0xb0), and the EM stack between 0xbf and 0xe0
is about 33 B. A BASIC program with more variables or a deeper call
chain on these parts runs out of RAM before flash.

## Interaction with the Pascal front-end waves

The matrix was measured against the main installation at `1cec7bc`. At
`97562156` (#237), every non-strict Pascal program gains 42 bytes of
TFormatSettings descriptors. That breaks the stc12 suite's
`core/newdispose`, which runs out of heap (error 17). A front-end fix that
makes this lazy is in progress separately. The Pascal cells above have a
margin of more than 500 B of RAM on stc12, so they are not affected.

## Level 5

This is pending hardware. One integer fixture per language (the `integer`
image above) is to be flashed to an STC12C5A60S2 and to an STC15 board, and
the exit byte is to be read on the UART.
