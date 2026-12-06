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
