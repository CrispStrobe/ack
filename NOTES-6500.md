# NOTES-6500 — MOS 6502/65C02 (mach/6500) bring-up

Worktree: /Users/christianstrobele/code/local/ack-6500, branch feat/mos6500-platform.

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


