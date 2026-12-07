# m68k4 (plain MC68000) backend revival — working notes

Worktree: /Users/christianstrobele/code/local/ack-m68k4
Branch: feat/m68k4-backend (from origin/main)
Task: TASK-M68K4.md

All results below are from commands actually run in this worktree; inline
output is copied from the terminal.

## Build setup

Host: macOS arm64.  Build directory `.obj/nat`, Makefile copy with

    mkdir -p .obj/nat/tmp
    sed 's/^PLATS = all$/PLATS = linux68k linux68000 em44 cpm/' Makefile > .obj/nat/Makefile
    TMPDIR=$PWD/.obj/nat/tmp \
      PYTHONPATH=/Users/christianstrobele/code/local/ack/.obj/python-deps \
      gmake -f .obj/nat/Makefile OBJ=.obj/nat PREFIX=$PWD/.obj/nat/staging \
      LUA=lua NINJA='ninja -j3' AB_SANDBOX=no +compiler +em-interpreter

Final build result:

    EXIT=0
    0 FAILED lines
    [90/90] EXPORT util/int/+all/.obj/nat/staging/lib/ack/em_int

`gmake` regenerates `.obj/nat/build.ninja` only when its environment
changes; after adding new source files to a glob (e.g. a new libem .s file)
remove `.obj/nat/build.ninja .obj/nat/build.targets` to force reconfigure.

## M1 — code generator from the m68020 table in 68000 mode

Wiring added:

* `mach/m68k4/ncg/build.py` — uses the m68020 `mach.c` / `mach.h` /
  `instrmacs.h`, which contain the TBL68000/TBL68020 conditionals.
* `mach/proto/ncg/build.py` — `build_ncg()` grew an optional `table=`
  argument so `mach/m68k4` can reuse `mach/m68020/ncg/table`.
* `mach/m68k4/libem/build.py`, `mach/m68k4/libend/build.py` — build the
  existing 68000 assembly library for every selected platform.
* `util/ego/build.py` — export the existing `util/ego/descr/m68k4.descr`
  (needed by `-O` for ARCH=m68k4).
* `plat/linux68000/` — the platform used to build and test the generator:
  `build.py` calls
  `build_ncg(name="ncg", arch="m68k4", table="mach/m68020/ncg/table",
  cflags=["-DWORD_SIZE=4","-DTBL68000=1"])`.
  TBL68881 is deliberately not defined; there is no FPU on a plain 68000.
* Assembler: the m68k4 table prints the traditional MC68000 syntax
  (`-40(sp)`, bare absolute operands), so the platform uses the 68000-only
  assembler `mach/m68k2/as` (`build_as(arch="m68k2")`).  It rejects
  MC68020-only mnemonics and errors on out-of-range 16-bit branches instead
  of emitting a 32-bit 68020 branch.

libem fixes needed for the revived 68000 code (all bugs predate this work,
introduced by the 1986 "made re-entrant" conversion):

* `mlu.s`: `add.l d3,a0` corrupted an address register instead of adding the
  cross term to the high result word; now `add.l d3,d0`.
* `csa.s`, `csb.s`: used `ECASE` without defining it (`ECASE = 20`).
* `trp.s`: used the legacy `.trpim` mask; the Linux platforms define
  `.ignmask` (see `plat/linux68k/boot.s`); switched to `.ignmask`.
* `dvi.s`, `dvu.s`: pushed a word error number while `trp.s` reads a long;
  now push a long.
* `cmfu.s` (new): defines `___ack_cmf4u` / `___ack_cmf8u`, which the C front
  end emits for IEEE unordered comparisons (normally supplied by an FPU
  library).  A plain 68000 has no FPU and no soft-float libfp is linked yet,
  so these report EFUND through `.trp`.

libfp: `mach/m68k4/libfp` contains only `byte_order.h`; the prototype
soft-float library `mach/proto/fp` has no assembly interface in the current
tree and is not built for any platform.  Nothing to wire as `libfp.a` yet;
floating-point EM instructions trap as documented in `doc/m68020.doc`.

Generated tools confirmed present:

    .obj/nat/staging/lib/ack/linux68000/as
    .obj/nat/staging/lib/ack/linux68000/ncg
    .obj/nat/staging/share/ack/descr/linux68000
    .obj/nat/staging/share/ack/linux68000/{libem.a,libend.a,libsys.a,libc.a,...}

### Corpus check (lang/cem/libcc.ansi)

Command:

    python3 scripts/m68k4-libc-scan.py

which compiles every `*.c` under `lang/cem/libcc.ansi` with
`ack -O -mlinux68000 -c.s` and runs `scripts/m68k4-scan-68000.py` over the
assembly.  Real output:

    compiled 163/163 C files
    scanned 163 file(s), 0 68020-only construct(s)

The scanner looks for `muls.l`/`divs.l`/`divsl.l`, `bf*` bitfield
instructions, `extb.l`, `cmp2`/`chk2`/`cas2`/`cas`, `moves`, `rtd`,
`trapcc`, `bkpt`, scaled index registers (`dN.l*2/4/8`) and memory-indirect
operands.  The same 163 files also assemble with the 68000-only m68k2
assembler (part of the normal build), which rejects 68020 mnemonics and
out-of-range branches.

Sanity check of the scanner: on m68020 output it reports

    /tmp/isalnum68k.s:14: \bextb(?:\.[bwl])?\b: extb.l d0
    scanned 1 file(s), 1 68020-only construct(s)

## M2 — plat/linux68000 tested under qemu-m68k -cpu m68000

`plat/linux68000` is the Linux/m68k ELF platform described above.  It uses

* the m68k4 ncg (m68020 table, `-DWORD_SIZE=4 -DTBL68000=1`),
* the 68000-only `mach/m68k2/as` assembler,
* `mach/m68k4/{libem,libend}`,
* its own 68000-syntax `libsys/_syscall.s` plus the shared
  `plat/linux/libsys` C stubs and `plat/linux68k` `struct stat`,
* `lang/cem/libcc.ansi` (libc, crt) built for the platform.

qemu host:

    $ ssh vps 'uname -a; qemu-m68k --version | head -2; qemu-m68k -cpu help'
    Linux ubuntu-2gb-fsn1-1 6.8.0-147-generic ... x86_64 GNU/Linux
    qemu-m68k version 8.2.2 (Debian 1:8.2.2+ds-0ubuntu1.18)
    ...
    m68000
    m68010
    m68020
    ...

First smoke test (an ELF built by the new platform):

    $ ACKDIR=$PWD/.obj/nat/staging .obj/nat/staging/bin/ack -O \
        -mlinux68000 -o /tmp/42.exe tests/m68k4/42.c
    $ file /tmp/42.exe
    ELF 32-bit MSB executable, Motorola m68k, 68020, version 1 (GNU/Linux),
    statically linked, not stripped
    $ ssh vps 'mkdir -p ~/m68k4-tests'
    $ scp -q /tmp/42.exe vps:~/m68k4-tests/42.exe
    $ ssh vps 'cd ~/m68k4-tests && qemu-m68k -cpu m68000 ./42.exe; echo EXIT=$?'
    42
    EXIT=0

(The `68020` in the `file` output is binutils' label for e_flags=0; aelflod
is invoked with `-m4`, i.e. ELF machine 4 = Motorola 68000.  qemu is run
with `-cpu m68000` explicitly, so any MC68020-only instruction faults.)

Repeatable harness:

    python3 scripts/test-linux68000.py          # builds and runs tests/m68k4/*.c
    python3 scripts/test-linux68000-plat.py --sets core,m2,bugs
    python3 scripts/test-linux68000-langs.py    # Pascal/Modula-2, M4

Reference outputs in `tests/m68k4/*.expected` were recorded with the
platform-independent EM route (see `scripts/record-expected.sh`); the ACK
plat tests use their `@@FINISHED` protocol instead.

## M3 — C programs on the 68000 route

Custom programs (`tests/m68k4/`, expected output from the em44 route):

| program | what it exercises | result |
|---|---|---|
| 42.c | startup + stdio | PASS |
| 48.c | constant arithmetic | PASS |
| fib.c | 32-bit long arithmetic loop | PASS |
| arrays.c | index arithmetic, 2-D arrays | PASS |
| structs.c | struct return/copy, pointer to member | PASS |
| switch.c | dense/sparse jump tables and strings | PASS |
| printf.c | %d %u %x %o %s %c %ld width/precision | PASS |
| larbig.c | dynamic index >32767, 400 KB BSS, 32-bit address scaling | PASS |

Real output:

    $ python3 scripts/test-linux68000.py
    PASS 42
    PASS 48
    PASS arrays
    PASS fib
    PASS printf
    PASS structs
    PASS switch
    PASS larbig
    ...
    8/8 passed

ACK plat tests (same sources and language/flag encoding as
`tests/plat/build.py`; linked against `tests/plat/lib/test.c`; each binary
run under `qemu-m68k -cpu m68000`):

    $ python3 scripts/test-linux68000-plat.py --sets core,m2
    ...
    core   newdispose         PASS       @@FINISHED
    core   pascalsets         PASS       @@FINISHED
    m2     ConvTest           PASS       @@FINISHED
    m2     NestProc           PASS       @@FINISHED
    m2     OpenArray          PASS       @@FINISHED
    m2     SemaTest           PASS       @@FINISHED
    m2     Set100             PASS       @@FINISHED
    m2     StringTest         PASS       @@FINISHED

    52/52 passed
    $ python3 scripts/test-linux68000-plat.py --sets bugs
    bugs   bug-22-inn         PASS       @@FINISHED
    ...
    6/6 passed

That is 46/46 core (44 C/EM tests plus the two Pascal tests), 6/6 m2
and 6/6 bugs (the Modula-2 bug-22-inn is included once the runner handles
.mod sources); the combined run reports 58/58.  Two libem fixes were needed to get
there, both found by `rck` and the `E*`-constant tests:

* `rck.s`, `aar.s`, `lar.s`, `lfr.s`, `ret.s`, `sar.s`, `inn.s`, `set.s`,
  `shp.s` used `ERANGE`/`EILLINS`/`ESET`/`EHEAP` without defining them.
* `trp.s` tested the ignore mask with `btst d0,.ignmask`, which inspects a
  byte at the most significant end of a big-endian long and therefore never
  saw the bit for `sim` values such as `1 << ERANGE`.  It now loads the
  long mask into d1 and uses `btst d0,d1` like the m68020 `trp.s`, and saves
  d0/d1/a0 across a returning trap handler.  `rck` went from
  `@@FAIL 0x112` + SIGSEGV to `@@FINISHED`.
* `lar.s`/`sar.s` kept the 4n-byte element size in d2 and read it again
  after calling `.mlu`, but `.mlu` destroys d2 (the 1986 conversion only
  saves d3/d4/d6), so a copied array with more than 32767 elements took the
  multi-word path and added a garbage size.  The 4n path now pushes an
  extra copy of the size below the two `.mlu` arguments and reloads it
  after the call.  Found by inspection while reviewing the multiply helper;
  the full 58-test run passes before and after the change.  (Using d5 instead made the Modula-2 tests
  fail, so d5 is not safe scratch here.)

Tests not exercised: `floats` (no FPU/soft-float libfp on this route).

## M4 — Pascal and Modula-2 on the 68000 route

Sources `tests/m68k4/writeln42.p` (`writeln(6*7)`) and
`tests/m68k4/writeln42.mod` (`InOut.WriteInt(6*7, 0); InOut.WriteLn`).

    $ python3 scripts/test-linux68000-langs.py
    program          result m68k4 output / m68020 output
    writeln42.p      PASS   [42] / [42]
    writeln42.mod    PASS   [42] / [42]

    code size (bytes)
    exe                           .text  .rodata    .data     file
    writeln42.mod.m68020.exe      21212     1912      592    30503
    writeln42.mod.m68k4.exe       20712     1380      604    29169
    writeln42.p.m68020.exe         2812     1536      440     7027
    writeln42.p.m68k4.exe          2780     1004      452     6427

Both routes run under qemu (m68k4 with `-cpu m68000`, m68020 with
`-cpu m68020`) and produce byte-identical stdout.  The Pascal line is
`         42\n` on both real 68k routes (a 10-character default field);
the em44 EM route prints `42\n`, so the language test compares the two
real 68k routes against each other rather than against em44.

Code size: the 68000 code is smaller on both programs — Pascal text 32
bytes (-1.1%) and total ELF 600 bytes (-8.5%) smaller; Modula-2 text 500
bytes (-2.4%) and total ELF 1334 bytes (-4.4%) smaller.  Strings/rodata and the total
image are also smaller here; the reason was not analysed.

## M5 — design notes for a bare-metal 68000 platform (not implemented)

Goal: `plat/bare68k` producing a ROM image runnable on a plain 68000 board
(or `qemu-system-m68k` for testing), with the same ncg/libem/libend core as
linux68000 and a small console-only libsys.

1. Memory map and image.  Reset vectors live at address 0: vector 0 holds
   the initial supervisor stack pointer, vector 1 the initial PC.  A ROM
   image starts with the 256-entry vector table (1 KB), then startup code,
   then `.text`, `.rodata`, `.data` initialisers and the `.bss` extent.
   RAM is assumed at a fixed address (e.g. 0x00010000 upwards); the startup
   code copies `.data` from ROM to RAM and zeroes `.bss` before calling
   `__m_a_i_n`.  Because the 68000 has a 24-bit external address bus, keep
   code/data below 16 MB.

2. Vectors and traps.  Fill at least: bus error (2), address error (3),
   illegal instruction (4), zero divide (5), CHK (6), TRAPV (7), privilege
   (8), trace (9), line A (10), line F (11), spurious (24), autovectors
   IRQ1-7 (25-31), TRAP #0-15 (32-47).  Install default handlers that save
   d0-d1/a0, load the EM error number and jump to `.trp`, matching the
   `libem/trp.s` contract; `.ignmask`/`.trppc`/`_errno` live in `.bss` and
   are initialised to zero.  TRAP #0 is reserved for system calls (the
   Linux/m68k ABI happens to use it too), TRAP #1-15 stay available for EM.

3. Console.  Simplest is a polled UART (an MC6850 ACIA on many 68000
   boards, or whatever serial device the chosen QEMU machine model provides).  `libsys/write.s` sends fd 0/1/2 bytes to the
   UART transmit register after testing the status bit; `read` polls the
   receive register; `exit` disables interrupts and halts (`stop #0x2700`
   or a board-specific reset).  That is enough for libc `printf` because
   `_doprnt` ultimately calls `write(1, ...)`.  A timer or the UART can
   drive `clock()`; everything else can return ENOSYS.

4. Build wiring.  `plat/bare68k/build.py` mirrors linux68000:
   `build_as(arch="m68k2")`, `build_ncg(arch="m68k4",
   table="mach/m68020/ncg/table", cflags=["-DWORD_SIZE=4","-DTBL68000=1"])`,
   `build_plat_libs(arch="m68k4", plat="bare68k")`, plus a `descr` with
   `var ARCH=m68k4`, `var PLATFORM=bare68k`, no FPU and no host includes.
   The linker step cannot use `aelflod` (it emits Linux ELF); either add a
   raw-binary `cv` (strip the leading ELF headers, emit one flat image), or
   keep ELF and let the board loader/objcopy produce the ROM.  For an
   emulated board an ELF-loaded image is easiest for early testing; a flat
   binary plus a 1 KB vector table is needed for real ROM.

5. Startup sequence.  On reset: set SSP from vector 0, disable interrupts
   (`move.w #0x2700,sr`), clear `.bss`, copy `.data`, set A6/SP for the EM
   calling convention (the ACK boot code in `plat/linux68000/boot.s`
   expects argc/argv/envp on the stack; a bare-metal version passes
   argc=1, argv={NULL}, envp={NULL}), then `jsr __m_a_i_n`.  `EXIT` loops
   forever after writing a final newline.

6. What to test first.  The seven `tests/m68k4` C programs plus the core
   plat tests are the right smoke set; they need only write/exit and libem.
   Run them both on hardware and under `qemu-system-m68k` if that qemu
   version supports the chosen board model.  The existing linux68000 ncg can
   be reused unchanged, which is why this platform is a thin libsys/boot
   exercise rather than another back end.

