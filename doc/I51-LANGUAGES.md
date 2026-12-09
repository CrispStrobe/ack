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
| stc12 (60 KB / 800 B xdata) | int, console | int, console | int; console **no-mem** (data ends at 0x4a0) | int, console | int, console |
| stc15 (60 KB / 1.6 KB xdata) | int, console | int, console | int, console | int, console | int, console |
| stc89 (8 KB / 256 B) | int, console | int, console | int; console **no-mem** (image 20,855 B) | int; console **no-mem** (image 18,231 B) | int, console |
| stc15w (8 KB / 256 B) | int, console | int, console | int; console **no-mem** (image 20,893 B) | int; console **no-mem** (image 18,269 B) | int, console |

Every integer cell passes with its negative control. On stc12/stc15, the
Pascal diagnostic carries the line number (`, 12: error number 68`).

## Runtime size per language

These are linked images at `-O`. "Floor" is the empty program. "endbss" is
the end of static data, where `.stacktop` is 928 on stc12, 1,696 on stc15
and 224 on stc89/stc15w.

| Language | stc12 floor / integer / console (bytes) | stc12 endbss (empty / console) | stc89 floor / integer |
| --- | --- | --- | --- |
| C | 306 / 651 / 3,974 | 22 / 94 | 309 / 713 |
| Pascal | 3,095 / 3,527 / 4,564 | 253 / 271 | 3,103 / 3,521 |
| Modula-2 | 4,861 / 5,209 / no-mem | 252 / (0x4a0) | 3,069 / 3,396 |
| BASIC | 3,182 / 3,492 / 17,929 | 188 / 682 | 2,455 / 2,765 |
| Occam | 1,777 / 2,301 / 7,107 | 95 / 156 | 2,001 / 2,541 |

The full per-cell figures, including stc15 and stc15w, are in the
`qualification.json` receipt (`ack-restored-runtimes-<sha>` artifact,
`i51-languages/`).

## Retained failures

- **Modula-2 console on stc12 (data)**: `InOut` pulls in `Streams`
  (three 64-byte buffers, 248 B of bss), `Storage` (248 B of data, 52 B of
  bss), `Traps`, `sigtrp` (a 96-byte signal-to-trap table), `epilogue`
  (64 B of `CallAtEnd` slots) and `Conversions`. Together they end the data
  at 0x4a0, against the 0x320 limit. Smaller buffers and fewer `CallAtEnd`
  slots would save about 190 B, which is not enough on its own. `Storage`
  and the Unix signal mapping would also have to be cut out for i51. That
  work is open. The integer profile (no `InOut`) runs.
- **Modula-2 and BASIC console on the 8 KB parts (code)**: the console
  libraries alone are larger than flash (about 20 KB and 18 KB). This is not
  a regression. These parts get the integer profile.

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
