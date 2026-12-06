# NOTES-Z80 — reviving the Zilog Z80 backend (mach/z80)

Worktree: /Users/christianstrobele/code/local/ack-z80, branch feat/z80-backend,
off origin/main of CrispStrobe/ack. Build host: macOS arm64.

## Build recipe

    mkdir -p .obj/nat/tmp
    sed 's/^PLATS = all$/PLATS = em22 em44 cpm z80bench z80native/' Makefile > .obj/nat/Makefile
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
  `pro name,<cst>`).  When cg is fed a plain EM22 object (e.g.
  `ack -mem22 -c hilo.p`), fillem.c's ps_pro does getarg(cst_ptyp)
  unconditionally and dies with `Error: bad argument type 255`; the same
  Pascal source through the z80native driver builds and runs fine even
  without -O (hilo.p, hello.p), so the driver's old-backend pipeline emits
  the local counts cg needs.  The EM22-object failure is therefore an
  artifact of feeding cg objects from an ncg-oriented driver, not a
  limitation of the platform.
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

## M3 - plat/z80native (done)

Chosen option: a sibling platform, not an ARCH switch in plat/z80bench.  The
bench runtime (boot.s, libsys) is written in 8080 mnemonics and mach/z80/as
only accepts Z80 mnemonics, so either option needs translated sources; a
sibling leaves the working i80 route intact for the M4 A/B comparison and
keeps the memory map and port contract identical.

    PLATS = em22 em44 cpm z80bench z80native

Files: plat/z80native/{descr,boot.s,README,build.py,include/,libsys/}.  The
C part of libsys is unchanged; the assembly files were translated one
instruction at a time (lxi h -> ld hl, mov a,m -> ld a,(hl), sta -> ld (x),a,
in 0 -> in a,0, out 0 -> out 0,a, hlt -> halt, ...).  boot.s runs in .text
(ROM) and copies .data from endrom to RAM exactly like z80bench.

descr changes from z80bench: ARCH=z80, PLATFORM=z80native, CPP_F
-D__z80native, be runs cg instead of ncg, and there is no asopt step
(mach/z80/top/table is an 8080 peephole table that rewrites ld pairs into
`mov`, which the Z80 assembler would reject).

Runtime fixes (old sources, minimal):
* mach/z80/libend/em_end.s did not define `endrom` (the i80 one does); added
  `.sect .rom / endrom:`.
* mach/z80/libem/{trp,unim}.s read the global `ignmask` without the dot while
  boot defined `.ignmask`; the platform boot now defines `ignmask` and
  libsys/_trap.s uses it.

Full build of the platform's libraries runs every C source through
cg + as + aal:

    TMPDIR=$PWD/.obj/nat/tmp PYTHONPATH=... gmake ... +compiler
    [383/383] EXPORT plat/z80native/+all/.../include/ack/plat.h
    no errors; libc.a, libpascal.a, libmodula2.a, libbasic.a, libfortran.a,
    libem.a (from mach/z80/libem), libend.a, libsys.a, boot.o all built.

First program:

    ACKDIR=$PWD/.obj/nat/staging .obj/nat/staging/bin/ack -mz80native \
        hello.c -o hello-z80.bin
    .obj/z80venv/bin/python scripts/z80native-run.py hello-z80.bin
    hello 42
    cycles 200002

(for `#include <stdio.h>; int main(void){printf("hello %d\n",42);}`)

Execution: plat/z80bench/emu is an 8080 core and cannot run these images - it
treats the 0xDD/0xED/0xFD prefixes (IX/IY/ED), DJNZ and JR as undefined
no-ops, so hello-z80.bin loops there until the instruction budget
(`emu: instruction budget of 100000000 exhausted`, exit 2).  scripts/
z80native-run.py runs the image on the `z80` Python package's Z80Machine
(the core scripts/z80bench-parity.py uses for its ack-z80 column) with the
same memory map and port-0 contract, prints stdout bytes, and reports exact
T-states on stderr.  The package lives in .obj/z80venv (pip install z80) and
is only a test tool.

## M4 - C programs on both routes (done)

Fixtures in plat/z80native/tests: print42.c, print48.c (print 42, then a
rebuilt copy printing 48), fib.c (recursive fib 0..15), arrays.c (static
vector, sum and indexing), structs.c (struct passed and returned by value),
switch.c (char switch with fall-through case and a string walk).

Driver: scripts/z80native-compare.py compiles each fixture for -mz80bench
and -mz80native with -t, runs both images on the same Z80 core
(scripts/z80native-run.py), cross-checks the i80 image on the 8080 bench
runner, and prints text/rom/data sizes from the .out plus exact T-states.
fixtures that print are compared byte for byte.

    .obj/z80venv/bin/python scripts/z80native-compare.py \
        --ack .obj/nat/staging/bin/ack \
        --emu .obj/nat/plat/z80bench/emu/+emu/emu \
        --python .obj/z80venv/bin/python

    fixture   first line     route        text      rom     data   cycles
    print42   42             z80bench     7326       21       90   200000
    print42   42             z80native     9609       22      101   200000
    print48   48             z80bench     7326       21       90   200000
    print48   48             z80native     9609       22      101   200000
    fib       0              z80bench     7418       21       90  4200001
    fib       0              z80native     9756       22      101  3000003
    arrays    sum 1240 last  z80bench     7534       33       90   400000
    arrays    sum 1240 last  z80native     9818       34      101   400002
    structs   20 35          z80bench     7656       25       90   300002
    structs   20 35          z80native     9903       26      101   200000
    switch    a 1            z80bench     7517       51       90   600003
    switch    a 1            z80native    10087       52      101   600000

    ok: all outputs agree

(text/rom/data are section sizes from ashow of the linked .out; cycles are
exact T-states on the same Z80 core, both images including the same boot and
C library.  "first line" is the first line of the program's output.)

The Z80 cg emits about 31% more text than the i80 ncg (the old table is
unoptimized: no peephole, word-sized stack pushes, IX as local base).  Run
time is not worse: fib is 29% faster (recursion and 16-bit adds are cheaper),
print42 costs the same, arrays/switch about the same, structs 33% faster.
Output is identical in every case.

### Bug found and fixed: cii byte-swapped 1-to-2 conversions

The first run disagreed on switch.c and on any program mixing a char-to-int
conversion with another argument: (int)'a' printed 24832 instead of 97, and
the stack slot next to it was corrupted.  Root cause is in the 1985
mach/z80/libem/cii.s:

    dec de      ! if difference = 1, don't adjust stack pointer
    jr nz, 4f

DEC rr does not set the zero flag on a Z80 (unlike DEC r), so the one-byte
extension always took the general "move the source and grow the stack"
path, which places the extension byte below the source: 0x61 became 0x6100.
Because the cg pushes stack items as whole words, growing by one byte also
misaligned every following argument.

Fix: test de explicitly, preserving the cii/cuu flag in A:

    dec de
    push af
    ld a,d
    or e
    jr z, 6f
    pop af
    jr 4f
6:  pop af
    inc de
    jr 5f

After the fix (int)'a'=97, (int)unsigned char 200, addc('a','b')=195,
mix('a',1000)=1097, and all six fixtures agree with the i80 route.  This is
the first real code defect found by running the backend rather than building
it; it affects any Z80 platform built from these libem sources.

## M5 - Pascal and Modula-2 (done)

plat/z80native/tests/hello.p and hello.mod are the usual hello programs.
scripts/z80native-languages.sh builds each for both platforms (no -O),
runs the i80 image on the 8080 runner and the Z80 image on the Z80 core,
and requires identical output:

    sh scripts/z80native-languages.sh .obj/nat/staging/bin/ack \
        .obj/nat/plat/z80bench/emu/+emu/emu .obj/z80venv/bin/python
    ok hello.p   hello pascal
    ok hello.mod hello modula

examples/hilo.p also builds and links on -mz80native both with and without
-O (11307-byte image either way).  Earlier cg failures on Pascal objects
were from feeding cg EM22 objects produced by the em22 route
(`ack -mem22 -c`), which emits `pro name,cend`; the z80native driver's
old-backend pipeline gives cg the explicit local counts.

One more runtime symbol was needed: the Pascal runtime and modula2.o
reference `trapproc` (and libem's unim.s references `EMON`), so libsys's
trap handler now defines `trapproc` (not `.trapproc`) and exports EMON=25,
matching the old mach/z80/libsys/head_em.s names.

### CP/M (.COM)

Not done, and it is not trivial: plat/cpm is the same 8080 boot/monitor code
with CP/M BDOS calls in 8080 assembler (boot.s, libsys/mon.s, its own
libend), all of which would have to be translated to Z80 mnemonics like the
z80bench runtime was.  The task allows skipping it; the z80bench-compatible
plat/z80native already proves the backend end to end.

## Open problems

* No floating point: con_float emits dummy constants and there is no z80
  fpp.s in libem (same as cpm/z80bench).
* No asm-level optimizer: mach/z80/top/table is an 8080 peephole table, so
  plat/z80native's descr has no asopt step.  EM-level -O still works.
* The 1985 libem conversions were only partly exercised; cii is fixed, but
  cuu/long conversions should be covered by the tests/plat core set before
  trusting them broadly (no suite is wired for z80native yet: the standard
  test runner is a host binary, and the Z80 core is a Python package).
* plat/z80native is not in TEST_PLATS and has no tests/build.py, so
  `make +all` builds it but does not run it in CI.
