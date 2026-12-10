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
| C | 306 / 651 / 3,979 | 22 / 94 | 309 / 713 / 4,318 | 68 |
| Pascal | 1,857 / 2,338 / 3,581 | 240 / 266 | 1,817 / 2,284 / 3,585 | 68 |
| Modula-2 | 1,536 / 1,890 / 3,907 | 56 / 132 | 1,512 / 1,845 / 3,982 | 82 |
| BASIC | 1,863 / 2,142 / 3,335 | 122 / 345 | 1,967 / 2,246 / 3,446 | 131 |
| Occam | 1,808 / 2,342 / 7,049 | 95 / 152 | 2,032 / 2,582 / 7,391 | 92 |

The full per-cell figures, including stc15 and stc15w, are in the
`qualification.json` receipt (`ack-restored-runtimes-<sha>` artifact,
`i51-languages/`). The 8 KB limit is 8,192 B on stc89 and 8,185 B on
stc15w; RAM for data ends at 0xb0 (176) there.

## Occam runtime

The i51 Occam runtime is split so that a program links only the services it
uses:

- Console channels (`file[]`) are initialised data, and the trap catcher
  writes its `TRAP` report itself (`lang/occam/lib/adapters/i51init.e`).
  An empty program has no C runtime frame code.
- `block_move` (used only by PAR), ANY and the descriptors, and the `open`,
  `close` and `exit` builtins are members of their own.
- Interprocess channels are linked only through `c_init`, which every CHAN
  declaration calls. The scheduler is linked only through `pc_begin`, which
  every PAR calls. Before, `chan_out` on the console referenced
  `resumenext`, and that linked the whole scheduler (`par`, `parco`, `co`,
  the stack copier, `malloc`). Now `channel.c` handles the console and
  reaches the interprocess code through `ocm_ipc`, which `c_init` sets.
  Console input waits through `ocm_yield`, which `pc_begin` sets.
  Both hooks and `deadlock` are in `adapters/i51hook.c`.

Images in bytes, before and after (`scripts/test-i51-languages.py`):

| Part | empty | integer | console (`hello.ocm`) |
| --- | --- | --- | --- |
| stc12 | 1,777 → 939 | 2,301 → 1,553 | 7,107 → 2,148 |
| stc15 | 1,804 → 966 | 2,328 → 1,580 | 7,134 → 2,175 |
| stc89 | 2,001 → 960 | 2,541 → 1,574 | 7,472 → 2,408 |
| stc15w | 2,039 → 998 | 2,579 → 1,612 | 7,510 → 2,446 |

Static data on stc12 drops from 95 / 109 / 156 to 65 / 79 / 86 bytes.
Programs with PAR or declared channels still link the scheduler, as before.
`scripts/test-i51-languages.py` fails an empty Occam program above
1,100 B on any target (`FLOOR_LIMIT`). Other platforms build the same
objects: the i51 paths are under `#ifdef __i51` or in i51-only members.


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
  Other platforms keep 15. With no channels, `OPEN`, `CLOSE` and `EOF`
  are their errors (27, 3, 3) and link no `fopen`/`fclose`, and a bad
  OPEN mode is error 29 without a `printf` of the mode on every platform:
  a program with OPEN, PRINT # and CLOSE is 3,252 B on stc89 (10,649 B
  before, over the 8 KB limit) and 6,910 B instead of 10,124 B on stc12.
  The `open` cell of `scripts/test-i51-languages.py` checks it on stc89
  and stc15w.

## Runtime floors: Pascal and BASIC

Measured by CI (`qualification.json`) at main `5946f47` and after the
changes below. Image bytes, empty / integer / console:

| Part | Pascal before | Pascal after | BASIC before | BASIC after |
| --- | --- | --- | --- | --- |
| stc12 | 3,050 / 3,585 / 4,455 | 2,095 / 2,664 / 3,614 | 3,191 / 3,496 / 7,909 | 2,290 / 2,595 / 3,847 |
| stc15 | 3,077 / 3,612 / 4,482 | 2,122 / 2,691 / 3,641 | 3,218 / 3,523 / 7,936 | 2,317 / 2,622 / 3,874 |
| stc89 | 3,046 / 3,491 / 4,480 | 2,058 / 2,537 / 3,618 | 2,418 / 2,723 / 7,532 | 2,418 / 2,723 / 3,982 |
| stc15w | 3,084 / 3,529 / 4,518 | 2,096 / 2,575 / 3,656 | 2,456 / 2,761 / 7,570 | 2,456 / 2,761 / 4,020 |

Pascal (switches in `lang/pc/include/pc_file.h`, set in every i51
`plat.h`; other platforms' libraries are byte-identical):

- `ACKCONF_PC_EXIT_FLUSH 1`: `_hlt` completes (trailing newline) and
  flushes the written program files through a pointer that `_outcpt`
  sets, and closes none. An empty program no longer links `_cls`,
  `_xcls`, `_flush`, `_outcpt` or `close()` (about 1 KB).
- `ACKCONF_PC_SMALL_INI 1`: `_ini` sets up INPUT and OUTPUT through one
  helper (the records are the same).
- With `ACKCONF_PC_FLATWRITE`, `_wsi` formats unsigned digits, so
  `-32768` needs no `_wstrin` and integer output no longer links the
  `wrs.c` member (about 0.6 KB in the console cell).

BASIC:

- Library split on every platform (output of the linux386 BASIC test
  programs, file channels and INPUT included, is unchanged): `_in`,
  `_zone` and `_tab`/`_spc` are no longer in `io.c`, and `_clochn` and
  `_closeall` are no longer in `file.c`. PRINT no longer links `fgetc`,
  `fclose` and stdio's buffer code (about 3.5 KB in the console cell).
- `_setchan` calls `fflush` only when `ACKCONF_WANT_STDIO_BUFFERING` is
  set; with unbuffered console streams (i51) there is nothing to flush.
- `ACKCONF_BASIC_EM_TRAPS 1` also on stc12/stc15: no libsys `signal()`
  table (about 0.6 KB). stc89/stc15w already had it, which is why their
  empty floor does not change.

Second round (with the link-time procedure gc of `led -O`, which drops
unreachable procedures of compiled modules but links assembly modules
whole). Image bytes, empty / integer / console:

| Part | Pascal before | Pascal after | BASIC before | BASIC after |
| --- | --- | --- | --- | --- |
| stc12 | 2,095 / 2,588 / 3,588 | 1,857 / 2,338 / 3,581 | 2,255 / 2,560 / 3,797 | 1,863 / 2,142 / 3,335 |
| stc15 | 2,122 / 2,615 / 3,615 | 1,884 / 2,365 / 3,608 | 2,282 / 2,587 / 3,824 | 1,890 / 2,169 / 3,362 |
| stc89 | 2,058 / 2,537 / 3,590 | 1,817 / 2,284 / 3,585 | 2,383 / 2,688 / 3,932 | 1,967 / 2,246 / 3,446 |
| stc15w | 2,096 / 2,575 / 3,628 | 1,855 / 2,322 / 3,623 | 2,421 / 2,726 / 3,970 | 2,005 / 2,284 / 3,484 |

- Pascal: `INPUT`/`OUTPUT` set-up moved from `_ini` to a new member
  `_inistd` (`inistd.c`). In non-strict mode every program has both
  files implicitly, so the compiler now decides by use: the main program
  branches from its start to a block after its end that calls `_inistd`
  only if some statement used `input` or `output`, and back. With
  `ACKCONF_PC_SMALL_INI 0` (every non-i51 platform) `_ini` still sets
  them up itself and `_inistd` is empty. Programs that write pay one call
  and the branch (a few bytes in the console cell).
- BASIC: the compiler emits the `setjmp` for ON ERROR (and the dispatch
  through the GOSUB return table) only when the program has an
  `ON ERROR GOTO <line>`, through the same branch to a block after the
  end of `main`; `_trap` reaches `longjmp` through a pointer that
  `_trpset` sets, in a member of its own (`trpset.c`) so that code the
  back end shares within a module cannot tie `_trap` to it. Without ON ERROR a program links no `setjmp`,
  `longjmp` or `.csa`, and a program without GOSUB, RETURN or ON ERROR
  no `returns` table.

What remains in an empty Pascal program is the start-up, `_ini`, the
trap handler and its numeric diagnostic; in BASIC the trap handlers
(`_trpfatal`, `_trap`, `error` and the EM trap hook `_setsig`).
`FLOOR_LIMIT` in `scripts/test-i51-languages.py` fails CI if an empty
Pascal program grows above 1,950 B or an empty BASIC program above
2,200 B on any part.

Margins on the 8 KB parts: BASIC console ends its data at 0x83 (131)
against the limit 0xb0 (45 B of data headroom); its flash margin is
4,746 B on stc89.

## Runtime floor: Modula-2

An empty Modula-2 program already linked none of `Storage`,
`Conversions`, `CallAtEnd`'s table (only the `_m2_epilogue` pointer) or
the Unix signal mapping (`ACKCONF_M2_UNIX_SIGNALS 0`). What it linked
besides the start-up and the trap handler:

- `killbss`, which fills the bss with 0x66 before the main module runs
  (about 45 B with its marker). `ACKCONF_M2_KILLBSS 0` (every i51
  `plat.h`) makes it empty; the bss stays as the start-up cleared it.
- `_m_a_i_n` saving `argc` and `argv`, and the trap report printing
  `argv[0]` when there is no file name. The i51 `.start` always passes
  `argc` 0, so with `ACKCONF_M2_NO_ARGS 1` `head_m2.e` saves only the
  environment and `MainLB`, and `catch` drops the `argv[0]` branch
  (`Arguments.Argc` stays 0, `Argv` returns 0 as before).
- `SIG`, called at the end of `catch` to re-install itself after the
  FOR-loop warning. `catch` now assigns `handler` directly, which is
  what `SIG` did (on every platform; the output of the M2 test programs
  on linux386 and CP/M, trap reports included, is unchanged).

Image bytes, empty / integer / console (`scripts/test-i51-languages.py`;
static data end on stc12 56 / 58 / 132, on stc89 12 / 14 / 82, each 8 B
less than before):

| Part | before | after |
| --- | --- | --- |
| stc12 | 1,688 / 2,042 / 4,059 | 1,536 / 1,890 / 3,907 |
| stc15 | 1,715 / 2,069 / 4,086 | 1,563 / 1,917 / 3,934 |
| stc89 | 1,611 / 1,944 / 4,081 | 1,512 / 1,845 / 3,982 |
| stc15w | 1,649 / 1,982 / 4,119 | 1,550 / 1,883 / 4,020 |

What remains is the start-up, `_m_a_i_n` and the EM trap hook
`trap_handler`, `catch` with its numeric diagnostic (and, on stc12 and
stc15, the file and line prefix), `halt` and `_cleanup`. Formatting the
trap number without division (subtracting powers of ten) saved 25 B in
the empty program but cost about 150 B in programs that divide anyway,
so `catch` keeps `%` and `/`. `FLOOR_LIMIT` fails CI if an empty
Modula-2 program grows above 1,650 B on any part.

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
