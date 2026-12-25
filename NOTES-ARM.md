# Reviving the ARM backend (mach/arm) for Linux EABI — working notes

Task: PLAN P3 T-ARM, worktree `/Users/christianstrobele/code/local/ack-arm`,
branch `feat/arm-linux-backend`.  Everything below was run in this worktree;
nothing was pushed.

Status in one line: the backend is built, wired into a new `linuxarm`
platform, emits usable ELF32 ARM code, and runs C, Pascal and Modula-2
programs that use stdio, malloc, printf, 64-bit arithmetic, struct
by value and open arrays under `qemu-arm`.  The two defects this note used
to end with (block copies over eight bytes, Modula-2 `InOut`) are fixed;
see "The lvalue base register" at the end.

## Building

    mkdir -p .obj/arm/tmp
    sed 's/^PLATS = all$/PLATS = linuxarm/' Makefile > .obj/arm/Makefile
    TMPDIR=$PWD/.obj/arm/tmp \
    PYTHONPATH=/Users/christianstrobele/code/local/ack/.obj/python-deps \
      gmake -f .obj/arm/Makefile OBJ=.obj/arm PREFIX=$PWD/.obj/arm/staging \
      LUA=lua NINJA='ninja -j3' AB_SANDBOX=no +compiler

Products:

    .obj/arm/staging/bin/ack
    .obj/arm/staging/lib/ack/linuxarm/{as,ncg}
    .obj/arm/staging/share/ack/linuxarm/{boot.o,libsys.a,libc.a,libem.a,
                                         libend.a,libpascal.a,libmodula2.a,...}

A baseline with `PLATS = linux386` in `.obj/nat` was built from the same
tree for comparisons.

Note: after adding a source file to `mach/arm/libem/` the member list in
the generated build file is stale; remove `.obj/arm/build.ninja` before
rebuilding, otherwise ninja says "no work to do".

## M2 — 26-bit-specific and other defects in the 1990 backend

Read first: `mach/arm/READ_ME`, `mach/arm/ncg/table`, `mach/arm/as/*.c`,
`mach/arm/libmon/{head_em,svc}.s`.  The backend dates from ARM2/ARM3 with
the 26-bit PC/PSR model and was driven by an assembler that linked its own
output (ASLD); it was never used with em_led.

Each item below was found by a concrete failure; the failure is named.

1. **The 26-bit "MOVS PC,LR" return trick is not used.**  The backend
   returns with `MOV R15,R14` (or `LDMFD ...,{LB,PC}`), which is valid in
   32-bit user mode.  No change needed; recorded because it was the main
   thing to look for.
2. **26-bit ADR range check** (`calcadr`: `if (tmpval & 0xFC000000) error`)
   rejected every address above 64 MB.  Removed.
3. **`mach/arm/as/mach0.c` defined ASLD**, so the assembler linked its own
   output and refused undefined symbols.  Now `RELOCATION`, like i386 and
   mips.  Failure: `undefined symbol .mli` / no `.o` for the linker.
4. **No relocation kinds for the ARM.**  Symbolic addresses use an inline
   literal (`LDR rd,[PC,#0]; B .+8; .long value`), so only a plain 32-bit
   absolute fixup (RELO4) is needed; branches to another section or to an
   undefined symbol use a new `RELOARM|RELPC` (h/out.h), implemented in
   `util/led/relocate.c` and printed by `util/amisc/ashow`.  Without it the
   link put every branch and literal in the wrong place.
5. **The literal must not be executed.**  First version loaded with `#-4`
   (correct address) but execution ran into the literal word: `Illegal
   instruction`.  Now `#0` followed by a zero-displacement branch.
6. **`MOV Rd,[Rn,#offset]` was a legal ncgg choice** (the MOV declaration
   listed `address`) but the assembler has no such MOV, and the cheaper
   choice won: `syntax error` in Modula-2's CSP.mod.  Removed; `pat str
   $1==1` loads the stack pointer with `LDR SP,%1`.
7. **`con_mult()` rejected every size but 4.**  ncgg only calls it for
   values larger than an EM word, i.e. with 8 (`Fatal: bad icon/ucon
   size` on doprnt.c).  Now `.data8`, as in mach/i386.
8. **`SEGROM` was mapped to `.data`** in `segname[]`.  Fixed to `.rom`.
9. **No eight-byte integer operations** (`No table entry for 85`, 82, 90,
   45 = ngi, mlu, rmu, dvi for size 8, all from doprnt.c).  Added, with
   libem routines for multiply and divide.
10. **No trap runtime.**  `Undefined: _Lineno _Filna` when linking Pascal.
    Added in `mach/arm/libem/trp.s`.
11. **Float entry points did not exist.**  At first they only trapped; see
    "Floating point" for the routines that replaced the traps.
12. **`__syscall` clobbered R7**, a register-variable register in this
    backend: `puts` printed the whole 4 KB stdio buffer plus garbage,
    because caller register variables (FILE pointers) were destroyed.
13. **The fused `*p++`/`*p--` patterns ignored register variables.**  libc's
    `strlen` keeps `s` in a register variable and the loop reloaded the
    stale memory copy: `strlen("")` segfaulted.  Guarded with
    `inreg($1)!=reg_any`.
14. **`ncgg` node pool overflow** (`Node overflow`) after those guards.
    MAXNODES 1200 -> 1600 in util/ncgg/param.h.
15. `mach.c` was K&R C and does not compile with a modern compiler;
    rewritten in the style of mach/i386/ncg/mach.c, keeping the ARM frame
    conventions (R12 = EM stack pointer, R13 = local base).

Not done, deliberately: `mach/arm/top/table` (the 1990 peephole optimiser)
is not wired; `mach/arm/libmon` and `mach/arm/libpc` are RiscOS-specific.

## Bugs found while getting printf to run

These all showed up as a crash or a wrong result in a program that uses
`printf`, and each one had to be fixed before the tests below could pass.

16. **`pat cai` branched through a register.**  ncgg keeps stack values in
    registers between instructions and the argument pushes use R11, the
    table's scratch register, so the callee address was overwritten
    (`_put_n` jumped to the value of `c`).  The address now stays on the EM
    stack and `.cai` (mach/arm/libem/cai.s) pops and jumps to it.
17. **The eight-byte `dvu/rmu/dvi/rmi/mli/mlu` patterns used `with STACK`
    and yielded two registers**, so ncgg pushed only one word of the 8-byte
    result and its stack model drifted.  They now declare no operands, like
    the i386 table, and the libem routines pop their arguments.
18. **`div8.s` read its operands the wrong way round** (the divisor is on
    top), saved its registers over the arguments, and used `BAL` where it
    needed `BAL.L` — in this assembler `BAL` is a plain branch and only
    `BAL.L` sets LR.
19. **`rotateleft2()` shifted a 64-bit `valu_t` without truncating to 32
    bits**, so `calcimm()` could never find the rotated 8-bit form for a
    value with bit 31 set.  `#0xCE000000` reached the assembler as a
    negative decimal immediate and was encoded wrongly (`0x80000000`
    printed as `0`).  `data()` masks a negative value to 32 bits now.
20. **The 1990 32-bit `.dvu` shifted the dividend until the top bit
    appeared** — a 26-bit trick that treats bit 31 as a sign bit, so
    `0x8fffffff / 10` was wrong and every `printf("%u")` above 2 G was
    wrong.  Replaced with a plain 32-iteration restoring division.
21. **The table rewrote `loc n dvu 4` into `loc n dvi 4`** for every
    constant divisor below 33, i.e. every unsigned division by a constant
    became a signed one — and with the wrong operand order (`.dvi` takes
    the divisor in R1, `.dvu` in R0).  Removed.
22. **`sbi`, `cmi`, `cmu` for eight-byte values had their operands
    reversed** (the second operand is on top of the stack), and the
    eight-byte `slu` pattern was missing.

## M3 — hello, fib, arrays, printf

Programs live in `mach/arm/tests/`.  Build and run:

    S=.obj/arm/staging
    for t in hello42 hello48 fib arrays structs printf; do
      ACKDIR=$S $S/bin/ack -mlinuxarm -O -o .obj/arm/tmp/t/$t.exe mach/arm/tests/$t.c
    done
    scp -q .obj/arm/tmp/t/*.exe vps:~/ack-arm-tests/
    ssh vps 'cd ~/ack-arm-tests && for t in ...; do timeout 10 qemu-arm ./$t.exe; done'

Real output (qemu-arm 8.x, Ubuntu 24.04 on the VPS; qemu-user was already
installed, nothing was added):

    === hello42
    hello, world: 42                     exit=0
    === hello48
    hello, world: 48                     exit=0
    === fib
    fib(0)=0 ... fib(9)=34               exit=0
    === arrays
    static sum=31 / local[4]=16 ... total=47   exit=0
    === printf
    dec=1234 neg=-1234 uns=3456789012 hex=beef HEX=BEEF oct=755
    char=Z str=ack width=[   42] left=[42   ] zero=[00042]
    percent=% done                       exit=0
    === structs
    qemu: uncaught target signal 11 (Segmentation fault)

`printf` output is byte-identical to the same program built for linux386,
and the file is a valid ELF32:

    $ file hello42.exe
    ELF 32-bit LSB executable, ARM, version 1 (GNU/Linux), statically linked
    $ arm-linux-gnueabihf-readelf -h hello42.exe | grep Entry
      Entry point address: 0x8054

Smaller probes that also pass: `write`, `puts`, `strlen`, `fputs`,
`malloc`, `printf` with `%d %u %x %o %c %s`, width/left/zero padding,
64-bit add/sub/compare/shift/div/rem (`0xCE0A6A14 / 16`, `% 10`, signed and
unsigned), and truncation of an eight-byte value.

### Remaining bug: block copies larger than eight bytes

Fixed (see the commit "block copies"): the `loi`/`sti` copy loops hard-coded
R11 as the word buffer while `%1` — the source address — is an ordinary
`GENREG` that ncgg may allocate to R11, so the base pointer was destroyed on
the first pass and the second word came from garbage.  They now use a
register ncgg allocates.  A 12-byte structure with a `char` member passed by
value (`st3` probe) works after that.

`structs.c` still crashes; it passes `struct rect { struct point lo, hi;
char tag; }` by value *and* returns a struct, and the copy loop it compiles
to is:

    SUB R11,R13,#12      ; source address into R11
    MOV R1,#12
     1:
    SUB.S R1,R1,#4
    LDR R11,[R11,R1]     ; loads *through* R11 into R11
    STMFD R12<,{R11}     ; ... and pushes it
    BGT 1b

`LDR R11,[R11,R1]` destroys the base pointer on the first iteration, so the
second word comes from garbage.  The pattern (`pat sti` / `pat loi` in
ncgg/table, offsets 1107-1131) hard-codes R11 as the scratch register while
`%1` — the source address — is an ordinary `GENREG` that ncgg may well
allocate to R11.  A structure with a `char` member is 12 bytes, so it takes
this path; a 8-byte structure is copied with `ldf`/`sdf` and works.

After the `loi`/`sti` fix the same shape of loop still appears for this
case, so something else in the by-value/by-return path is wrong as well;
that and Modula-2's `InOut` are the two remaining failures.  The next thing
to look at is the frame layout for a struct argument that is copied in one
go (the loop's source address `SUB R11,R13,#12` points into the caller's
locals, which the callee then overwrites by pushing).

Unexplained, possibly the same cause: `pat gto` (computed goto) also
hard-codes R11 while taking `%d` as a `GENREG`.

### M4 — Modula-2 open arrays (unresolved, root cause located)

`InOut.WriteString` and `InOut.WriteInt` segfault under `qemu-arm`; `InOut.WriteLn`,
an empty module, a value parameter and a `VAR` parameter are all fine, and the
same programs are correct for linux386.  Reproducers: `mach/arm/tests/m2openarray.mod`
and, smaller, `MODULE d3; PROCEDURE open1(s: ARRAY OF CHAR); ...` — a procedure
with an `ARRAY OF CHAR` (open array) parameter.  The C functions that
implement it are `new_stackptr`/`copy_array` in `lang/m2/libm2/confarray.c`.

Text EM is available: `$S/lib/ack/em_decode < x.m`.  For `new_stackptr` it is

    lol 0        /* the descriptor pointer, parameter 0 */
    lof 8        /* pdescr->highminlow */
    loc 1
    adu 4
    lol 0
    lof 12       /* pdescr->size */
    mlu 4

and ncgg compiles the first two instructions to

    LDR R11,[R13,#8]     ; pointer, via the coercion lb_local -> GENREG
    LDR R0,[R11,#8]      ; the field
    LDR R11,[R13,#8]     ; pointer again for the second field
    ADD R11,R0,#1        ; ... but the same register is reused here
    STMFD R12<,{R11}
    LDR R11,[R11,#12]    ; pdescr->size, read through the clobbered base
    STMFD R12<,{R11}
    BAL.L .mlu

`lof` yields the *lvalue* `{regrel, reg, 8}`, so the base register has to stay
live until the token is consumed — here until the operands of `mlu` are pushed.
The coercion that materialises the other operand then picks the same register.

What was ruled out, with the evidence:

  - **Not the front end.** The EM above is identical for linux386, which runs
    the program correctly, so the difference is in the table's implementation
    of these patterns.
  - **Not the arithmetic.** Probes show `.mlu`, `.mli`, `.dvu` and the exact
    expression `((p->highminlow+1)*p->size+3) & ~3` all give correct results.
  - **Not `new_stackptr`'s own logic.** Its prologue/epilogue is balanced and
    the offsets it reads (LB+16, LB+20) are the right ones for a descriptor at
    LB+8.
  - **Folding the field offset into the local (`lof`/`adp` with
    `exact lb_local`) is wrong.** `lol` yields a *memory location*, not an
    address: `{lb_local, n}` means "the word at LB+n", so adding a field
    offset to it makes the callee read its descriptor 20 bytes off (it then
    returns a stack address as the array size, which is exactly the garbage
    `new_stackptr` returned).  This alternation was in the tree briefly and
    has been removed again.
  - **Loading the field eagerly is also wrong.** `lof` yields an lvalue that
    later instructions may store through (`lol p; lof 8; stf 4` stores into
    p->field), so dereferencing it early changes the meaning; a fused
    `pat lol lof` that loads did fix `new_stackptr` but broke printf and every
    other libc program, for this reason.
  - **Fusing `lol lof` while still yielding the token** does not help either:
    the token still keeps the base live across the next instruction's
    operand coercion.

  - **Taking R11 out of the allocatable set** (so no coercion can pick the
    register the stack-pushing rules use as scratch) was tried: it cascades
    into every instruction declaration in the table — with R11 no longer a
    `GENREG`, ncgg rejects `move %1, R11` and `{regind, R11}` with "No such
    move defined" and "Attribute regind.reg given wrong type of value" — so it
    needs the token and instruction operand types widened throughout, which is
    a rewrite of the table, not a fix.

So the defect is in ncgg's operand coercion: a register that holds the base of
a pending lvalue token is not protected while another operand of the same or a
following instruction is materialised, and the table has no way to express
that liveness (every table-side attempt either changes the semantics or needs
the whole operand-type system widened).  A real fix belongs in `util/ncgg`
(or in a backend that does not use deferred memory operands).

That conclusion was one step short; see "The lvalue base register" below.  The
liveness *is* expressed (reference counts read by `match()` and `DO_ALLOCATE`
in mach/proto/ncg); the table wrote a register behind the allocator's back.

## M4 — Pascal and Modula-2

    $S/bin/ack -mlinuxarm -O -o .obj/arm/tmp/t/hellop.exe  mach/arm/tests/hello.p
    $S/bin/ack -mlinuxarm -O -o .obj/arm/tmp/t/hellom2.exe mach/arm/tests/hello.mod

Pascal works:

    === hellop
    hello from Pascal: 42                exit=0

Modula-2 links (53324 bytes) but segfaults; `InOut.WriteString` goes through
the same block-copy path as `sti`, so it is blocked by the bug above, not by
anything Modula-2-specific.

## Code size against linux386

Same sources, same tree, same options (`ack -O`), section sizes from
`readelf -S`, and `cmp -l | wc -l` to show the two files really differ:

    prog      arm text  386 text  arm data  386 data  arm file  386 file  differing bytes
    hello42      23168     12192      1608      1588     29759     18480     17510
    fib          23236     12236      1608      1588     29819     18516     17559
    arrays       23356     12284      1640      1620     30065     18652     17705
    printf       23328     12256      1608      1588     30076     18644     17702
    hellop        3368      1668       408       388      7714      4694      4270
    hellom2      44004     18012       560       540     53324     26100     24621

The ARM text section is 1.9 to 2.0 times the i386 one: every instruction is
four bytes, every symbolic address costs five words (load, branch, literal,
plus the pool entry itself is a data word), and there are no Thumb or
pooled-literal optimisations.  Note that an earlier attempt to measure this
produced identical numbers for both machines, which is impossible; those
figures were wrong and are not repeated here.

## M5 — Raspberry Pi OS 32-bit and later Pi bare metal

- The output is a normal ET_EXEC ELF32 ARM with one rwx PT_LOAD at 0x8000
  and no dynamic section.  That is what 32-bit Raspberry Pi OS (armhf
  kernel, 32-bit userland) executes; the binary can be copied to a Pi and
  run with no conversion.  It uses no Thumb, VFP, NEON or TLS, and no
  syscall newer than ARMv4, so it also runs on ARMv6 (Pi 1/Zero) and ARMv7
  (Pi 2/3 with a 32-bit userland).
- The ABI is the raw Linux ARM EABI syscall interface (`svc 0`, number in
  R7, arguments in R0-R2, argc/argv/envp on the stack).  It is *not*
  AAPCS-conforming: R12 is the EM stack pointer, R13 the local base and
  R4-R7 are register variables, so the binary can never call into Pi OS
  libraries or use the dynamic loader.  Everything is linked from the ACK
  archives.
- For bare metal on a Pi the backend is reusable but the platform is not:
  `plat/rpi` is the VideoCore IV GPU (mach/vc4), not the ARM core.  A Pi
  ARM port needs a new plat with a boot stub at 0x8000, a vector table, and
  a `libsys` that writes to the mini-UART at 0xFE201000 instead of issuing
  `svc`.  The frame conventions, the assembler and the libem routines are
  hardware-independent.  No work on this was done here.

## Arguments in registers (`-fregister-arguments`)

Off by default. With it, a function `_f` has a second entry `.r__f` that takes
the first four words of its arguments in R0 to R3. `_f` itself still takes them
from the stack and falls through to `.r__f`.

- Calls with at most four words of arguments use the second entry. All other
  calls, calls through pointers and calls of the `printf` family use the stack.
  So old objects and assembly can call every function, and get called through
  pointers.
- A function that needs its arguments in memory (`&a`, `va_start`) has a second
  entry that pushes R0 to R3 and calls the first one. A function that uses more
  than four words has none.
- A call at the end of a function becomes a branch, if no address of the
  function's own frame can be known to the callee.
- What is dropped after a call shows how large its arguments are. So `em_ego -k`
  leaves out the phase that collects drops (SP), and the EM optimizer does not
  join a drop with a reservation on the stack.

The libraries of linuxarm are built with it, and work for programs without it.
A function in assembly, or in an object that was compiled without the option or
with `-O0`, has no second entry: a direct call from code with the option does
not link. For assembly, add the entry as in `plat/linuxarm/libsys/_syscall.s`.
The work is done in `mach/arm/top/fn_args.c`.

## What is verified and what is not

Verified by running under `qemu-arm` on the VPS: build, ELF shape, hello
42/48, fib, arrays, printf (byte-identical to linux386), write/puts/strlen/
fputs/malloc, 64-bit arithmetic including division and remainder, eight-byte
truncation, struct by value up to eight bytes, struct return by value,
Pascal hello, 12/16/24-byte structs by value and returned by value
(`structs.c`, including a struct with a `char` member), and Modula-2 hello
and open arrays (`hello.mod`, `m2openarray.mod`).

Not verified: the `gto` path and anything on real ARM hardware.

## Floating point

`mach/arm/libem/fp*.s` does IEEE single and double precision in ARMv4
instructions: no coprocessor and no `CLZ` is needed. Results are rounded to
nearest with ties to even, subnormal numbers, infinities and quiet NaNs work,
and nothing traps. A conversion to an integer that does not fit gives the
nearest integer, and 0 for a NaN.

* The operands are on the EM stack; the routine takes them from there and
  returns the result in R0, or R1:R0. Only `.fif` and `.fef` leave it on the
  stack. `pops()` in `mach/arm/top/fn_frame.c` knows how much each one takes.
* Each routine has a second entry, `.radf8` for `.adf8`, that takes the
  operands in R0 to R3. `mach/arm/top` uses it where it knows the operands
  (`routines()` in `fn_args.c`), and exchanges those of an addition or
  multiplication if that saves moving a result. Without the pass, or without
  optimization, the first entry works as before.
* Conversions are named `.cSSDD`: `.cif84` makes a float of an eight-byte
  integer. That one must not go through double, which would round twice.
* Division multiplies by an estimate of the reciprocal, never too large (tried
  for every leading word of a divisor), and corrects the last digit.
* `cmf` gives one of three answers, so a comparison with a NaN can not be
  false for `<` and for `>`: it counts as greater. `==` and `!=` are right.

Instructions for one operation, with the loads and the store, next to those of
gcc -O2 and its library for the ARM7TDMI:

| | + | - | * | / | < | int to double | double to int |
|---|---|---|---|---|---|---|---|
| double, ACK | 73 | 76 | 66 | 112 | 33 | 37 | 22 |
| double, gcc | 69 | 72 | 52 | 526 | 41 | 43 | 17 |
| float, ACK | 61 | | 48 | 80 | 32 | | |
| float, gcc | 49 | | 32 | 119 | 33 | | |

`mach/arm/tests/floats.c` compares sums over random bit patterns with those of
IEEE hardware; compile it with `-DSHOW` on such a machine to make them again.

## The lvalue base register — the real cause, and the fix

The diagnosis in "M4 — Modula-2 open arrays" was right about the mechanism
(a register holding the base of a pending lvalue is overwritten while the
second operand of the same instruction is materialised) and wrong about the
cure.  ncg does express that liveness: every token on its fake stack
reference-counts the registers it mentions (`tref`/`chrefcount`/`getrefcount`
in `mach/proto/ncg/{subr,reg}.c`), and both `match()` (`subr.c`) and the
`uses`-allocation case `DO_ALLOCATE` (`codegen.c`) refuse a register whose
count is non-zero.  What defeated the invariant is the table: 43 lines in 20
`MOVES`, `STACKINGRULES` and `COERCIONS` rules write **R11** literally ("every
push uses R11"), and R11 was also a `GENREG` member, so the allocator was free
to put values in it.

Reduced to EM (this is the shape of `new_stackptr` in
`lang/m2/libm2/confarray.c`), with the old table:

    lol 0 / lof 8 / loc 1 / adu 4 / lol 0 / lof 12 / mlu 4

    LDR R11,[R13,#8]     ; base for lof 8
    LDR R0,[R11,#8]      ; the field
    LDR R11,[R13,#8]     ; base for lof 12 -- pending lvalue
    ADD R11,R0,#1        ; 'from regconst ... to STACK' writes R11
    STMFD R12<,{R11}
    LDR R11,[R11,#12]    ; reads p->size through the clobbered base

`tests/ncgg/lvalue-liveness.py` is that reduction as a script: four EM
sequences whose generated assembly is checked for "an lvalue base register was
written before it was used", plus a static assertion that no register a `uses`
clause may allocate is written literally in a move, stacking rule or coercion.
On the old table it reports those 43 lines and the miscompiled case; it is
silent now.

The fix is in `mach/arm/ncg/table` and nowhere else.  Taking R11 out of
`GENREG` does not work (it is the *type* of every operand: `move %1,R11`,
`{regind,R11}`, `{reglist1,R11}` then fail to compile), so the two roles are
split:

    PROPERTIES
    GENREG                  /* R0-R11 -- operand and token types */
    VREG                    /* the same registers without R11 -- what `uses` asks for */
    SREG                    /* R11 */

    R0,R1,R2,R3,R8,R9,R10   :GENREG, VREG, REG .
    R4,R5,R6,R7             :GENREG, VREG regvar(reg_any).
    R11                     :GENREG, SREG .

ncg builds `reglist[property]` from the property a `uses` clause names, so no
value is ever allocated to R11 and the hard-coded scratch in the push rules
cannot collide with a live base.  `SREG` is the property the 1990 table
declared for R11 and never used.  The same sequence now compiles to

    LDR R0,[R13,#8]      ; base for lof 8
    LDR R1,[R0,#8]       ; the field
    LDR R0,[R13,#8]      ; base for lof 12
    ADD R11,R1,#1        ; scratch in a register ncgg never allocates
    STMFD R12<,{R11}
    LDR R11,[R0,#12]     ; the base survived

This removes the *reason* for the individual R11 avoidance earlier in these
notes (the `loi`/`sti` copy loops, `cai`, `gto`): they were the same bug found
one symptom at a time.  Those changes stay and are correct either way, but a
table that keeps its scratch register out of the allocation set does not need
them.  Details, the invariant and the
proof are in `doc/NCGG-LVALUE-LIVENESS.md`.

### M3 — no regression

- `PLATS = all` build on the Mac: 20965/20965 targets, no FAILED.
- Same program set (hello42, fib, arrays, printf, structs, hellop, hello.mod,
  m2openarray.mod), same `.m` input, old versus new staging, each platform's
  own code generator: **identical assembly on linux386, linux68k (m68020),
  linuxmips and linuxppc**.  ARM differs only in register assignment
  (arrays 18 lines, structs 237 of 486, hellop 6; the Modula-2 programs' own
  code is identical because the fixed code is in `libmodula2.a`).  Every ARM
  difference is a value that used to sit in R11 and now sits in R0..R3, plus
  one extra `LDR R11,[R13,#-4]` in `structs` where a parameter is reloaded
  instead of kept in R11 — an allocation decision, not a different operation.
  `mach/6500/cg` is not wired into the build system at all (no `build.py`), so
  it is unaffected by a table change elsewhere; there is nothing to compare.
- On the VPS with a native build of this tree: `tests/frontend/check.py` for
  linux386 and for linux68k, 59 checks each; `scripts/test-pascal-extensions.py`
  14/14; `mach/arm/tests/run.py --runner qemu-arm`, 9/9 programs;
  `tests/ncgg/lvalue-liveness.py`, all cases and the table assertion.
- Environment note: the VPS has gcc 13, which defaults to
  `-fno-common`; `mach/proto/as`'s `addtype` is a tentative definition in
  `mach0.c`, so the assembler only links with `-fcommon`.  Wrapping `cc` in a
  script that adds it (`~/bin/cc` first on `PATH`) is enough; no source
  change is needed or wanted for that.
