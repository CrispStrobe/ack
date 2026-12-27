# NOTES-6500 — MOS 6502/65C02 (mach/6500) bring-up

For current build and replay commands, see the [Eater ROM checks](plat/eater65c02/tests/README.md).
The original bring-up notes below predate the C startup correction and
the BASIC integer console tests.

## Build recipe (macOS arm64)

    mkdir -p .obj/nat/tmp
    sed 's/^PLATS = all$/PLATS = em22 em44 cpm/' Makefile > .obj/nat/Makefile
    cp -R <upstream>/.obj/python-deps .obj/python-deps   # only libconf.py is used
    TMPDIR=$PWD/.obj/nat/tmp PYTHONPATH=$PWD/.obj/python-deps \
      gmake -f .obj/nat/Makefile OBJ=.obj/nat PREFIX=$PWD/.obj/nat/staging LUA=lua \
      NINJA='ninja -j6' AB_SANDBOX=no +compiler +em-interpreter

Full baseline build: 4519 ninja steps, no errors, ~10 minutes here.

Make phony target names are the *ninja* names with `/+`, e.g.
`ninja -f .obj/nat/build.ninja mach/6500/+as mach/6500/+cg`;
`mach/6500+as` is only valid inside build.py, not on the make command line.

## M1 — build wiring (done)

* `mach/6500/build.py`: `build_as(name="as", arch="6500")` and
  `build_cg(name="cg", arch="6500")`, mirroring `mach/i51/build.py`.
* `mach/6500/cg/build.py`: 3-line `clibrary` providing mach.h/mach.c to
  `mach/proto/cg` (same as `mach/mc6800/cg/build.py`).
* `mach/6500/libem/build.py`, `libend/build.py`: `ackclibrary` loops over
  `PLATS` (mc6800 pattern) so a future platform gets `lib_<plat>.a`.
* `build.py` root: mach/6500+as and +cg added to `+all` (like mach/i51).
* The old C compiles with **zero** errors and warnings under the current
  CFLAGS (-Werror on implicit declarations / strict prototypes), and the old
  cg table preprocesses and compiles through `util/cgg` untouched.

Objectives built:

    mach/6500/+as/as      (107232 bytes)
    mach/6500/+cg/cg      (100512 bytes)

### cg smoke tests

Compile C to EM22 objects and run the cg by hand:

    ACKDIR=$PWD/.obj/nat/staging .obj/nat/staging/bin/ack -mem22 -c x.c -o x.o
    .obj/nat/mach/6500/+cg/cg x.o > x.s
    .obj/nat/mach/6500/+as/as -o x.out x.s

Note `ack -mem22 -c.e x.c` writes *textual* EM (`.k`), which cg rejects
("Bad format"); cg needs the binary EM object produced by plain `-c`.

Programs tried: arithmetic/globals, arrays (vec[10] loop), struct member
store/load, two calls with arguments and multiply, switch with 3 cases +
default, recursion (fib), pointers. All produce assembly with cg exit 0
and no assembler *syntax* errors; the only `as` diagnostics are unresolved
symbols (Pro, Lcs, Push, ..., BASE), because the libem/libmon runtime was
not linked. So the table covers everything those programs emit.

Sweep: ran cg over 150 binary EM objects from
`.obj/nat/lang/cem/libcc.ansi/+lib_em22` — 150/150 exit 0, no
`no pattern found`/table errors. The 6500 cg table therefore covers the
whole libc ANSI subset used for EM22.

The old `as` is built in **ASLD** mode (`mach/6500/as/mach0.c` defines
ASLD, not RELOCATION): it is a combined assembler+linker that resolves
externals itself and writes an out.h image with no relocation records.
`as` on a self-contained source produces correct bytes (verified
`lda #42 / ldx #0 / rts` + data at the right section offsets).

### What M2 inherits

`mach/6500/libem/trap.s` and `libmon/head_em.s` use `#[SYMBOL].h` /
`#[SYMBOL].l` immediates on *undefined* symbols (EARRAY, endbss,
PROGNAME, ...). Under RELOCATION mode the grammar's EXTENSION rule
(`mach/6500/as/mach4.c`) forces the operand to absolute and errors out;
that is exactly the READ_ME gap. Low byte alone would work with RELO1
(addend lives in the emitted byte); the high byte has no relocation type
in h/out.h.

`libmon/head_em.s` also defines BASE=240 and the zero-page pseudo
registers (LB, LBl, SP, HP, ARTH, ...) used by every libem helper; it is
BBC-Micro-specific (OSBYTE/WRCH/RDCH, `.base 0x0E02`), so plat/eater65c02
needs its own equivalent plus reset/console code.

## M2 — byte-half relocations and a linked image (done)

The 6500 assembler was ASLD (combined assembler+linker) and therefore had
no relocations at all.  It is now a normal RELOCATION assembler
(`mach/6500/as/mach0.c`) so led links it like every other machine.

* New relocation type `RELO1HI` (11) in `h/out.h`: the byte holds bits
  15..8 of the addend; led adds the symbol's address and writes the high
  byte.  `RELO1` (1 byte) already covers the low byte, addend in the byte.
* `RELO1HC` (12): the byte is a 0..255 addend; led computes
  (symbol + byte) and writes the high byte, so the carry is exact.  The
  cg's `lae sym+1` (external data blocks) needs this.  Offsets up to 255
  use RELO1HC, page-aligned offsets use RELO1HI, and an unaligned offset
  above 255 is refused (it cannot be expressed in one byte).
* `as`: the `.l`/`.h` operators on a relocatable value are now allowed
  (`mach/6500/as/mach4.c`); `.h` sets a new expression flag `S_HBYTE`
  (mach/proto/as/comm0.h), which `newrelo` strips and `relo_byte()`
  (mach5.c) turns into RELO1HI.  If the value is an *undefined external or
  a common* and its offset has a non-zero low byte, the assembler refuses:
  the byte can only carry the high half of the offset and the lost low
  half could carry into it.  A *section-relative* value (local label,
  `_i_` data label) is exact for any offset provided the section base and
  the module's offset in it are 256-byte aligned.
* `led` (util/led/relocate.c) reads/writes RELO1HI and refuses (fatal)
  a high-byte relocation into a section whose `os_base` or module
  `org_size` is not 256-byte aligned.  Section-symbol relocations get the
  check; name-based ones do not need it because the assembler already
  guaranteed a page-aligned addend.
* cg output now declares its runtime imports: `modhead` in
  mach/6500/cg/mach.h emits `BASE = 240`, `F_DUM = 0` and `.extern` for
  every libem/libmon helper the table can emit.  Without this the strict
  (non-ASLD) assembler rejects `jsr Pro` etc.  `Cmu`, `Rolw`, `Rorw` are
  declared but do not exist in libem: those are the table's unsupported
  cases (cmu/rol/ror with a size other than 2 or 4) and the link fails
  loudly if they are ever used.
* New tool `util/amisc/a65lod`: reads an absolute out file (no relocs),
  requires the 6500 section order (.zero .text .rom .data .bss [.end]),
  copies only .text/.rom into a base/size window (default 32 KiB at
  0x8000) and refuses contents anywhere else.  `-v` prints the section
  map and the CRC-32 of the image; `-x` writes Intel HEX.
* `ashow` names RELO1HI.  Sanity note: `rd_sect()` must be called once
  for all sections; calling it per section leaves `offset[]` wrong and
  `rd_emit` then reads from the file header (found the hard way).

Tests: `mach/6500/tests/run-link-test.sh` (needs the three binaries in
.obj/nat; uses .obj/6500-link-test for scratch):

    sh mach/6500/tests/run-link-test.sh
    ok two-module link: a980a2074c0780eaa980a20060
    ok section-relative high byte: a991a20460
    ok assembler refuses .h of external symbol + offset: ... cannot be relocated
    ok led refuses unaligned high-byte target: ... must both be 256-byte aligned

The two modules are at 0x8000 and 0x8007 and reference each other through
`.h`, `.l` and a 16-bit jmp; the section-relative case puts a label 0x104
into .rom at 0x9000 so the high byte must come out as 0x91 while the low
byte is 0x04.  All six C programs still assemble under the stricter rules.

### M2 follow-up: the cg emits `.h sym+off`

`printf` in libc made the first real requirement visible: the code
generator emits `lda #>___ctype+1` for external data blocks.  That offset
cannot be carried by RELO1HI (high half only), so `RELO1HC` was added
(byte = 0..255 addend, led adds it to the symbol and writes the high
byte, carry included).  `.h` of a section-relative symbol still uses
RELO1HI with the high half of the offset, and the assembler now sets
`ALIGNSECT 256`: led pads every module's contribution to every section to
a page, which is what makes that relocation exact.  Consequence: every
module starts on a 256-byte boundary, which costs up to 255 bytes per
module per section.

The strict assembler also needed `-u` in the platform descriptor: the cg
names external data labels without declaring them (it relied on the old
combined assembler/linker).  The machine's `modhead` no longer emits a
fixed `.extern` list: declaring the whole runtime in every module made
led extract every library member (and then fail on Mon/Cmu/Rolw/Rorw,
which libem does not implement).  `modhead` now only defines BASE/F_DUM
and the section order.

## M3 — plat/eater65c02 (mostly done)

New platform `plat/eater65c02` for the bw-board GPASCAL machine
(`bw-board/src/m6502-machine.js`): RAM `$0000-$3FFF`, 32 KiB ROM
`$8000-$FFFF`, VIA at `$7FF0`, bit-banged 4800 8N1 serial on PA1.

Memory map / descriptor:

    sections (fixed order in every module, cg modhead and boot.s agree):
      0 .text  1 .rom  2 .data  3 .bss  4 .end  5 .zero  6 .vectors  7 .datacopy
    -a0:256 -a1:256 -a2:256 -a3:256 -a4:256 -a5:256 -a6:1 -a7:256
    -b0:0x8000  -b2:0x0200  -b5:0x0000  -b6:0xFFFA  -b7:0xF000

* `.text`/`.rom` live in ROM, `.vectors` is the 6502 vector table at
  `$FFFA` (six bytes, NMI/RESET/IRQ pointing at `__irq`/`__start`).
* `.zero` holds the zero-page pseudo registers (BASE=240, LB/LBl/SP/...;
  layout copied from libmon/head_em.s, 145 bytes incl. the free monitor
  area).  `.zero` is not zeroed by the startup but the emulator RAM starts
  at 0 and the startup initialises every register it uses.
* `.data` is at `$0200` in RAM; its image is stored in ROM at the
  `.datacopy` address `$F000` and copied by `__start`.
* `.bss` follows `.data`; `__start` clears `begbss..endbss`.
* software stack: `[SP]=0x3F00`, Y=0xF0, so it starts at `$3FF0` and grows
  down; the hardware stack is page 1.  The heap (`sbrk`, used by stdio
  when buffering is on) starts at `endbss` and fails at `$3F00`.
* `ARCH=mos6500` in the descr: the driver passes `-D{ARCH}` to cpp, so
  the architecture name has to be a C identifier (mach/6500 is not).

Console: the board's own bit-banged VIA serial, no debug port, so the
same ROM runs on the breadboard and in the machine model.  PA1 is driven
at 4800 baud (`1e6/4800 = 208` cycles/bit); `txdelay` is an LDY-looped
busy wait tuned so one bit is ~208 cycles.  Gotchas found the hard way:

* set the port A output level high *before* enabling DDRA, otherwise the
  DDR write's 0->1 transition is a spurious start bit;
* each data bit must clear PA1 (`and #$FD`) before OR-ing it back for a
  1, or every bit after the first 1 stays high;
* the C runtime's `putc_raw` reads its argument at `BASE+2` from `LBl`
  like any cg procedure.

libsys (`plat/eater65c02/libsys`): `head.s` (zero page, Push/Pop,
`__start`, `__irq`, `__exit`, `sbrk`, `putc_raw`, txchar) and `console.c`
(write/read/isatty/close/lseek, `int errno`).  `__start` sets argc=1,
argv={"NULL"}, envp=NULL and calls `__m_a_i_n`, which is the C runtime's
new `lang/cem/libcc.ansi/head_65.s` (calls `_main`, pops the arguments,
calls `exit`, which runs atexit/stdio cleanup and then our `_exit`).
`ACKCONF_WANT_STDIO_BUFFERING 0` in `include/ack/plat.h`: a console is
unbuffered, so stdio needs no malloc and no exit-time flush.

`ack -meater65c02 hello.c -o hello.rom` builds a 32 KiB image; a65lod's
`-v` map is `.text 8000..d7d5`, `.rom`, `.data f000..f106`, `.vectors
fffa..10000`, ~23 KiB used, and `plat/eater65c02/tools/run-rom.mjs`
prints the output and the cycle count.

## M4 — running it

Runner: `node plat/eater65c02/tools/run-rom.mjs <rom>` loads the 32 KiB
image at $8000, takes the reset vector, runs bw-board's `M6502Machine`
(GPASCAL preset) and prints the serial bytes; it stops on EOT (0x04) or
after `--max-ms`.  The emulator is read, never modified: `--bw-board`
or `$BW_BOARD` point at the checkout (default `../bw-board-master`).

Programs in `plat/eater65c02/tests`, each `ack -meater65c02 x.c -o
x.rom`:

    file        output  ROM image  bytes used  cycles
    hello42.c   42      32768      15680       65002
    (edited)    48      32768      15680       65002
    fib.c       55      32768      15680      245001   fib(10), recursion
    arrays.c    285     32768      16192      140002   sum of i*i, i<10
    structs.c   25      32768      15936      100002   struct point (3,4)
    arith.c     arith.expected 32768 17472   1425002   21 lines, see below

Every image is the full 32 KiB window; "bytes used" is what a65lod -v
reports for the $8000-$10000 window.  printf works for %d, %x, %c, %s
and returns the right count (fmt2: "s=xy", "d=7", "ret=4").

### What had to be fixed to get here

* `putc_raw` returned a stale RETURN word, so `putc()` looked like a
  failure after the first character and printf gave up; it returns 0 now.
* stdio is unbuffered (`ACKCONF_WANT_STDIO_BUFFERING 0`), so no malloc
  and no exit-time flush on a machine with 16 KiB of RAM.
* `mach/6500/cg/table`: `loc lol sbi` used the constant as the operand
  stack index and `lol sbi` subtracted the frame offset's high byte
  instead of the value's.  Symptom: `INT_MAX - j` was 0x8fff, so
  doprnt's `precision > INT_MAX - j - prefix` guard always fired and %d
  printed nothing.
* `mach/6500/libem/cii.s` was dead code: the cg pushes the source size
  and leaves the destination size in X, while Cii expected both on the
  stack and dispatched on X (a register it does not own).  Half of the
  2->4 conversions therefore ran the 4->2 path and produced
  value<<16 (`%x` of 255 printed "ff0000").  Rewritten; unsigned
  conversions got their own entry point `Cuu`, which the table now uses
  for cuu/cui.
* `mach/6500/libem/cmi.s` and `cmi4.s` tested only the N flag after the
  subtraction.  A signed comparison needs N xor V: 32767 - (-1) is
  0x8000 with N=1 and V=1 and it is positive, so `big > -1` was false
  and `(long)val < 0` was false for a negative long, which printed
  -200 as 4294967096.  Both now invert the sign test on overflow;
  Cmi4 takes the sign from the top byte because Sbi4 leaves its loop
  with `inx`, which overwrites N.

`plat/eater65c02/tests/arith.c` is the regression test for exactly
those two: constant minus local (`INT_MAX - j`), local minus local and
both mixed forms, a register-pair result as either operand, and signed,
unsigned and word-boundary comparisons for 2- and 4-byte values.  Its
expected output is `arith.expected` and run-tests.sh diffs the whole
output against it.

The build has one trap: the two `cg` table rules (`mach/6500/+cg` and
`plat/eater65c02/+cg`) both run `cgg` which writes `tables.c`/`tables.h`
into the working directory and then `mv`s them; under `ninja -j6` they
race and the second `mv` fails with "tables.c: No such file".  Build the
cg targets serially (`ninja -j1`) or one at a time.

## M5 — Pascal

`plat/eater65c02/tests/hello.p` (`writeln(6*7)`) builds with

    ACKDIR=$PWD/.obj/nat/staging .obj/nat/staging/bin/ack \
        -meater65c02 plat/eater65c02/tests/hello.p -o hello.rom
    node plat/eater65c02/tools/run-rom.mjs hello.rom

and prints "    42" (Pascal writes integers in a six-wide field) in
185000 cycles; the image is the same 32 KiB.  Only two symbols were
missing to link libpascal.a: `EXIT` and `Mprint`, which came from
mach/6500/libmon.  head_em.s cannot be linked here (it also defines the
zero page and `__start`), so libsys/head.s provides both: `EXIT` jumps
to `__exit` (no monitor to return to on a ROM) and `Mprint` prints the
A/X string with `txchar`, as libmon/print.s does.

### The em22 Pascal "collision"

examples/build.py lists em22 without hilo.p and says:

    # Pascal doesn't work in em22 yet; AFAICT ass doesn't allow you to
    # have multiple libraries defining the same symbol like led does, so
    # some libc symbols conflict with libpc symbols.

That comment is stale in this tree: `ack -mem22 examples/hilo.p` links
and `em_int` runs it.  On eater65c02 there is no such problem by
construction — the platform links with `led`, which pulls a library
member in only when a symbol it defines is still undefined, so libc and
libpc members that happen to export the same name never both land in the
image.  `ack -meater65c02 examples/hilo.p` runs too and produces the same
output as em22 up to the first readln:

    Hi there! I'm written in Pascal. Before we start, what is your name?
    > examples/hilo.p, 45: file INPUT: end of file

which is expected: read() returns end of file because the platform has
no input device yet (RX on PA0 with CB2 edge is not implemented).

Open: floating point is still the dum_float.s stub, so a `real` program
links but its arithmetic is not qualified; the plan wants `real` refused
with a clear diagnostic until a soft-float runtime is qualified.



