# NOTES-Z80 — reviving the Zilog Z80 backend (mach/z80)

Worktree: /Users/christianstrobele/code/local/ack-z80, branch feat/z80-backend,
off origin/main of CrispStrobe/ack. Build host: macOS arm64.

## Build recipe

    mkdir -p .obj/nat/tmp
    sed 's/^PLATS = all$/PLATS = em22 em44 cpm z80bench/' Makefile > .obj/nat/Makefile
    TMPDIR=$PWD/.obj/nat/tmp PYTHONPATH=/Users/christianstrobele/code/local/ack/.obj/python-deps \
      gmake -f .obj/nat/Makefile OBJ=.obj/nat PREFIX=$PWD/.obj/nat/staging LUA=lua \
      NINJA='ninja -j3' AB_SANDBOX=no +compiler +em-interpreter

The ninja graph is regenerated only when .obj/nat/build.ninja is missing or the
make variable set changes; delete .obj/nat/build.ninja to force a reload after
adding a build.py. Full baseline: 5956 ninja steps, no errors.

Note: the ab build system resolves `dep` strings lazily, and a build.py is only
loaded when something references one of its rules.  A new machine therefore has
to be referenced from a loaded rule (here root +all) before
`ninja -f .obj/nat/build.ninja mach/z80/+as` works at all.

## M1 - build wiring (done)

New files, all modelled on upstream commit b1b8543fa (mach/mc6800) and
plat/pdpv7/build.py (the other old-style cg backend still built):

* mach/z80/build.py: `build_as(name="as", arch="z80")` and
  `build_cg(name="cg", arch="z80")` via mach.proto.as / mach.proto.cg.
* mach/z80/cg/build.py: 3-line clibrary providing mach.h/mach.c to
  mach/proto/cg (same as mach/mc6800/cg/build.py).
* mach/z80/libem/build.py, mach/z80/libend/build.py: ackclibrary loops over
  PLATS (mc6800 pattern) so a platform gets lib_<plat>.a.
* build.py root: mach/z80+as and mach/z80+cg added to +all, like mach/i51+as.

The 1987 C compiles with zero edits and zero warnings under the current
CFLAGS (-Werror=implicit-function-declaration, strict-prototypes, ...), and
the old cgg table preprocesses and compiles untouched.

Objectives built (no source fixes needed):

    .obj/nat/mach/z80/+as/as
    .obj/nat/mach/z80/+cg/cg

    ninja -f .obj/nat/build.ninja -j3 mach/z80/+as mach/z80/+cg   -> 37 steps, ok

The libem/libend archives are wired but not yet built: ackclibrary assembles
with the platform's own assembler (`ack -m<plat>`), and no platform points at
mach/z80 yet (that is M3).  The z80 assembler itself was used directly instead:

    for f in mach/z80/libem/*.s mach/z80/libend/*.s; do
      .obj/nat/mach/z80/+as/as -u -o /tmp/z80t.o "$f"; done
    -> ok=45 bad=0

`-u` is required: the 1987 libem sources call helpers defined in other members
(.aar -> .mli2, ...) and never declare them `.extern`; without `-u` the
relocating assembler reports "undefined symbol".

### cg smoke test and sweep

    ACKDIR=$PWD/.obj/nat/staging .obj/nat/staging/bin/ack -mem22 -c t1.c -o t1.o
    .obj/nat/mach/z80/+cg/cg t1.o > t1.s

The z80 table header says EM_WSIZE=2, EM_PSIZE=2, EM_BSIZE=4; that is the em22
model, so -mem22 is the matching front-end model.

Sweep over every EM22 object of the ANSI C library plus the test programs:

    total=180 ok=180 bad=0

(180 = all .o in .obj/nat/lang/cem/libcc.ansi/+lib_em22 plus 5 hand-written
test objects; script .obj/nat/z80-sweep/sweep.py, cg errors counted verbatim.)
No "No table entry"/"no pattern found" was produced by any C object.

C examples compiled to EM22 and run through cg: dhry_2, hilo, mandelbrot,
paranoia, startrek - all cg exit 0.  mandelbrot/paranoia warn
"dummy floating constant(s)".

### Uncovered / unsupported EM found in M1

* ps_pro with **unknown local count** (pronarg: `pro name,cend` instead of
  `pro name,<cst>`).  The Pascal and Modula-2 front ends emit this unless the
  EM optimizer computed the frame; old cg's fillem.c ps_pro does
  getarg(cst_ptyp) unconditionally and dies with
  `Error: bad argument type 255`.  Verified: `ack -mem22 -c hilo.p` fails;
  `ack -mem22 -O -c hilo.p` (em_opt inserts `pro $randomise,0` and `lfr`
  instructions) passes cg with exit 0.  So the Z80 route needs -O for
  Pascal/Modula-2 code; unoptimized Pascal EM is incompatible with every
  old-style cg backend (pdpv7 has the same prolog contract), not just z80.
* Floating point constants: mach/z80/cg/mach.c con_float emits dummy
  `.data4 0` words with a warning; there is no z80 fpp.s in libem.  Float
  programs assemble and link but compute garbage (same as cpm/z80bench today).
* 4-byte integer (long) EM ops do exist in the table: a t2.c with long,
  unsigned, float, double compiled and ran cg exit 0 (single cst4 warning).

## M2 - relocatable objects and a two-module link (done)

mach/z80/as/mach0.c defines RELOCATION (no ASLD): the assembler writes
normal out.h objects with section headers and RELO1/RELO2 records, exactly
like mach/i80/as, so led needs no z80-specific knowledge. Files use the
usual four sections .text .rom .data .bss; led's -a/-b flags lay them out
and aslod converts to an image.

Test (committed as mach/z80/tests/run-link-test.sh):

    sh mach/z80/tests/run-link-test.sh
    ok z80 two-module link: 210400c9110000c3000004000000
    ok i80 assembler produces the same image: 210400c9110000c3000004000000

Two modules, each defining one symbol and referring to the other in both
text and data:

    a.s: _a: ld hl,_b / ret ; .data2 _b ; .comm _cv,4
    b.s: _b: ld de,_a / jp _a ; .data2 _a

    <as> -u -o a.o a.s ; <as> -u -o b.o b.s
    <em_led> -a0:1 -a1:1 -a2:1 -a3:1 -o out a.o b.o
    <aslod> -l 32768 out > img.bin

With default sequential bases: _a=0, _b=4, .data=0xa.  Image bytes
21 04 00 c9 11 00 00 c3 00 00 04 00 00 00: the two RELO2s in text resolve
to 0x0004 and 0x0000, the two .data2 RELO2s to 0x0004 and 0x0000, and the
.comm lands in .bss (not in the image).  ashow on the linked file shows
_d1=0x100/_d2=0x102 when bases are given explicitly, so section placement
is led's doing, not the assembler's.

The script also assembles the same program in 8080 syntax with
.obj/nat/staging/lib/ack/z80bench/as (the current i80 assembler) and checks
that the linked image is byte-identical.  It is, so z80 and i80 objects use
the same out.h format and relocation conventions.
