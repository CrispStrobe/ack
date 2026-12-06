# Reviving the ARM backend (mach/arm) for Linux EABI — working notes

Task: PLAN P3 T-ARM, worktree `/Users/christianstrobele/code/local/ack-arm`,
branch `feat/arm-linux-backend`.  Everything below was run in this worktree;
nothing was pushed.

Status in one line: the backend is built, wired into a new `linuxarm`
platform, emits usable ELF32 ARM code, and runs hello-world-class C and
Pascal programs under `qemu-arm`; programs that call through a function
pointer (`printf`, Modula-2 `InOut`, anything with `%u`/`%x` through
`doprnt`) still crash, with the cause identified and not yet fixed.

## Building

    mkdir -p .obj/arm/tmp
    sed 's/^PLATS = all$/PLATS = linuxarm/' Makefile > .obj/arm/Makefile
    TMPDIR=$PWD/.obj/arm/tmp \
    PYTHONPATH=/Users/christianstrobele/code/local/ack/.obj/python-deps \
      gmake -f .obj/arm/Makefile OBJ=.obj/arm PREFIX=$PWD/.obj/arm/staging \
      LUA=lua NINJA='ninja -j3' AB_SANDBOX=no +compiler

Last run: `exit=0`, 552 targets.  Products:

    .obj/arm/staging/bin/ack
    .obj/arm/staging/lib/ack/linuxarm/{as,ncg}
    .obj/arm/staging/share/ack/linuxarm/{boot.o,libsys.a,libc.a,libem.a,
                                         libend.a,libpascal.a,libmodula2.a,...}
    .obj/arm/staging/share/ack/descr/linuxarm

A baseline with `PLATS = linux386` in `.obj/nat` was built from the same
tree for comparisons.

Note: after adding a source file to `mach/arm/libem/` the member list in
the generated build file is stale; remove `.obj/arm/build.ninja` (or touch
a build.py) before rebuilding, otherwise ninja says "no work to do".

## M2 — 26-bit-specific and other defects in the 1990 backend

Read first: `mach/arm/READ_ME`, `mach/arm/ncg/table`, `mach/arm/as/*.c`,
`mach/arm/libmon/{head_em,svc}.s`.  The backend dates from ARM2/ARM3 with
the 26-bit PC/PSR model and was driven by an assembler that linked its own
output (ASLD); it was never used with em_led.

Each item below was found by a concrete failure; the failure is named.

1. **The 26-bit "MOVS PC,LR" return trick is not used.**  The backend
   returns with `MOV R15,R14` (or `LDMFD ...,{LB,PC}`), which is valid in
   32-bit user mode.  No change needed; recorded because it was the main
   thing to look for.  Writing PC from a register is unpredictable if bit
   0 is set (ARMv4), so every return address must be 4-byte aligned — true
   for BL and for the ADR-based indirect call.
2. **26-bit ADR range check** (`calcadr`: `if (tmpval & 0xFC000000) error`)
   rejected every address above 64 MB.  Removed; 32-bit ARM can build any
   address from a MOV/ADD sequence or a literal.
3. **`mach/arm/as/mach0.c` defined ASLD.**  With ASLD the assembler links
   its own output and refuses undefined symbols, so it cannot feed
   `em_led` and the per-platform archives.  Now `RELOCATION`, like i386
   and mips.  Failure: `undefined symbol .mli` / no `.o` for the linker.
4. **No relocation kinds for the ARM.**  Symbolic addresses now use an
   inline literal (`LDR rd,[PC,#0]; B .+8; .long value`) so only a plain
   32-bit absolute fixup (RELO4) is needed, and branches to another
   section or to an undefined symbol use a new `RELOARM|RELPC` (h/out.h),
   implemented in `util/led/relocate.c` and printed by `util/amisc/ashow`.
   Failure without this: the link put every branch and literal in the
   wrong place (checked with `arm-linux-gnueabihf-objdump -d`).
5. **`LDR rd,[PC,#n]` in a code stream must not fall into its literal.**
   First version loaded with `#-4` (correct address) but execution ran
   into the literal word: `Illegal instruction`.  Now `#0` followed by a
   zero-displacement branch that skips the literal.
6. **`MOV Rd,[Rn,#offset]` was a legal choice for ncgg** (the MOV
   declaration listed `address` as an operand) but the assembler has no
   register-or-memory MOV, and the unused-but-cheaper choice won:
   `"ack.ack-*.s", line 1020: syntax error` compiling Modula-2's CSP.mod.
   Removed `address` from MOV; `pat str $1==1` loads the stack pointer
   with `LDR SP,%1`.
7. **`con_mult()` rejected every size but 4.**  ncgg only calls it for
   values larger than an EM word, i.e. with 8, and the 1990 version would
   have failed on any long long.  Now `.data8`, as in mach/i386.
   Failure: `Fatal: bad icon/ucon size` on doprnt.c.
8. **`SEGROM` was mapped to `.data`** in `segname[]` (the 1990 file had
   `.data` twice).  Fixed to `.rom`.
9. **No eight-byte integer operations.**  The table had no `adi/sbi/ngi/
   sli/sri/sru/cmi/cmu` for size 8 and no mli/mlu/dvi/dvu/rmi/rmu 8, so
   libc would not even compile (`No table entry for 85` = ngi 8 on
   doprnt.c, then 90 = rmu 8, 82 = mlu 8, 45 = dvi 8).  Added, with
   libem routines for the multiply and divide.
10. **No trap runtime.**  The table and the front ends call `_EmTrp`,
    `_EmMon`, `_IgnoreMask`, `_TrpReg`, `_Lineno`, `_Filna`, `_RegHp`;
    1990 took them from the RiscOS monitor library.  Added in
    `mach/arm/libem/trp.s` (`Undefined: _Lineno _Filna` when linking
    Pascal).
11. **Float entry points did not exist at all** for this plat.  They are
    now defined in `mach/arm/libem/fpstub.s` and trap with EILLINS.
12. **`__syscall` clobbered R7.**  R7 is a register-variable register in
    this backend; the EABI wants the call number there.  Symptom: `puts`
    printed the whole 4 KB stdio buffer plus garbage and then trapped,
    because caller register variables (FILE pointers) were destroyed.
    The stub now saves/restores R7.
13. **The fused `*p++`/`*p--` patterns ignored register variables**
    (`pat lol dup adp stl loi/st I`, no `inreg` guard).  libc's `strlen`
    keeps `s` in a register variable and the loop then reloaded the stale
    memory copy: `strlen("")` segfaulted, `puts` wrote megabytes.  Guarded
    with `inreg($1)!=reg_any`.
14. **`ncgg` node pool overflow** after those guards were added
    (`Node overflow`).  MAXNODES 1200 -> 1600 in util/ncgg/param.h with a
    comment; no other table is near the old limit.
15. `mach.c` was K&R C (`con_part(sz, w) int sz; word w; {...}`) and does
    not compile with a modern compiler; rewritten in the style of
    mach/i386/ncg/mach.c, keeping the ARM frame conventions.

Not done, deliberately: `mach/arm/top/table` (the 1990 peephole optimiser)
is not wired — `descr` has no `asopt` step, so it is simply unused.
`mach/arm/libmon` and `mach/arm/libpc` are RiscOS-specific and unused.

## M3 — platform, hello, fib, arrays, structs, printf

Programs live in `mach/arm/tests/`.  Build and run:

    S=.obj/arm/staging
    for t in hello42 hello48 fib arrays structs printf; do
      ACKDIR=$S $S/bin/ack -mlinuxarm -O -o .obj/arm/tmp/t/$t.exe mach/arm/tests/$t.c
    done
    scp -q .obj/arm/tmp/t/*.exe vps:~/ack-arm-tests/
    ssh vps 'cd ~/ack-arm-tests && for t in hello42 hello48 fib arrays structs printf; do
      echo "=== $t"; timeout 10 qemu-arm ./$t.exe; echo "exit=$?"; done'

Real output of that run (qemu-arm 8.x, Ubuntu 24.04 on the VPS; qemu-user
was already installed, nothing was added):

    === hello42
    hello, world: 42
    exit=0
    === hello48
    hello, world: 48
    exit=0
    === fib
    qemu: uncaught target signal 11 (Segmentation fault) - core dumped
    === arrays
    static sum=31
    local[4]=16
    local[3]=9
    local[2]=4
    local[1]=1
    local[0]=0
    total=47
    exit=0
    === structs
    qemu: uncaught target signal 11 (Segmentation fault) - core dumped
    === printf
    qemu: uncaught target signal 11 (Segmentation fault) - core dumped

`arrays` output is exactly the expected one.  The file is a valid ELF32:

    $ file hello42.exe
    ELF 32-bit LSB executable, ARM, version 1 (GNU/Linux), statically linked
    $ arm-linux-gnueabihf-readelf -h hello42.exe | grep -E 'Machine|Entry'
      Machine: ARM    Entry point address: 0x8054

Smaller probes that do work (same procedure): `write(1,"one\n",4)`,
`puts`, `strlen` (`strlen 0 3 12` for "", "abc", "hello, world"),
`fputs`, `malloc`/`free` (`exit 42`), `printf("%d\n",42)`, `%u`, `%x`,
`%o`, `%c`, `%s`, three arguments at once, and `printf` in a loop.

### Open bug: indirect calls through a function pointer

`fib`, `structs`, full `printf.c` and Modula-2's `InOut` all die in
`doprnt.c`'s `put_n()`:

    put_n(int c, int n) { while (--n >= 0) if (_doprnt_put(c)) return 1; }

EM: `lol 0` (c), `loe _doprnt_put` (the pointer), `cai`.  Generated code
(from `arm-linux-gnueabihf-objdump -d`, `_put_n` at 0x8828):

    8834: ldr  r7, [sp, #12]      ; n into the register variable
    8838: sub  r7, r7, #1
    8840: blt  ...                ; while (--n >= 0)
    8844: ldr  r11, [pc]          ; ADR r11,_doprnt_put
    8848: b    8850
    884c: .word 0x0000e534
    8850: ldr  r11, [r11]         ; r11 = *_doprnt_put
    8854: ldr  r11, [sp, #8]      ; c  <-- clobbers the pointer
    8858: stmdb ip!, {r11}        ; push c
    885c: ldr  lr, [pc]           ; ADR lr,1f   (the cai return address)
    8860: b    8868
    8864: .word 0x0000886c
    8868: mov  pc, r11            ; call ... r11 now holds c
    886c: add  ip, ip, #4

Cause: ncgg keeps a value on its "stack" in a register between EM
instructions.  The 1990 table hard-codes R11 as its scratch register in
the STACKINGRULES (`from REGcon to STACK gen move %1, R11 / STMFD
{reglist1,R11}`, and the same in const4/addr_local/regconst/address
variants) and in `pat gto`.  When the live value is in R11, the push of
the next argument destroys it.

The fix has to make those rules use a register ncgg knows about, or stop
ncgg from keeping values in the SREG register.  Both are wider than the
ARM backend: STACKINGRULES cannot declare `uses GENREG`, so either ncgg
grows a scratch-register facility or every fixed-R11 use in the table is
replaced by an explicit pattern with an allocated temporary.

## M4 — Pascal and Modula-2

    $S/bin/ack -mlinuxarm -O -o .obj/arm/tmp/t/hellop.exe  mach/arm/tests/hello.p
    $S/bin/ack -mlinuxarm -O -o .obj/arm/tmp/t/hellom2.exe mach/arm/tests/hello.mod

Pascal works:

    === hellop
    hello from Pascal: 42
    exit=0

Modula-2 links but segfaults (`hellom2.exe`, 53377 bytes) — `InOut` goes
through the same indirect-call path as `put_n`, so it is blocked by the
bug above, not by anything Modula-2-specific.

Sizes of the whole static ELF (file bytes, `ls -l`): hello42.exe 29796
(C, ARM), hellop.exe 7967 (Pascal, ARM), hellom2.exe 53377 (Modula-2,
ARM).  The equivalents built for `linux386` from the same sources are
18480 / 4694 / 26100.  These are file sizes, not section sizes; a
section-level comparison was attempted but produced identical numbers for
both machines, which cannot be right, so it is **not** claimed here.

## M5 — Raspberry Pi OS 32-bit and later Pi bare metal

- The output is a normal ET_EXEC ELF32 ARM with one rwx PT_LOAD at
  0x8000 and no dynamic section.  That is what 32-bit Raspberry Pi OS
  (armhf kernel, 32-bit userland) executes; the binary can be copied to a
  Pi and run with no conversion.  It does not use Thumb, VFP, NEON, TLS,
  or any syscall below ARMv4, so it also runs on ARMv6 (Pi 1/Zero) and
  ARMv7 (Pi 2/3 with a 32-bit userland).
- The ABI it uses is the raw Linux ARM EABI syscall interface (`svc 0`,
  R7 number, R0-R2 arguments, argc/argv/envp layout on the stack).  It is
  *not* an AAPCS-conforming binary: R12 is the EM stack pointer, R13 is
  the local base and R4-R7 are register variables, so it can never call
  into Pi OS libraries and cannot use the dynamic loader.  Everything a
  program needs is linked from the ACK archives.
- For bare metal on a Pi, the same backend is reusable but the platform is
  not: `plat/rpi` is the VideoCore IV GPU (mach/vc4), not the ARM core.
  A Raspberry Pi ARM bare-metal port needs a new plat providing the boot
  stub (`start.s` at 0x8000, stack setup, uart console), a vector table,
  and a `libsys` that writes to the mini-UART at 0xFE201000 instead of
  issuing `svc`.  The backend itself only needs `boot.s` for linuxarm
  replaced; the frame conventions, the assembler and the libem routines
  are hardware-independent.  No work on this was done here.

## What is verified and what is not

Verified by running under `qemu-arm` on the VPS: build, ELF shape, hello
42/48, arrays, write/puts/strlen/fputs/malloc, single and multiple-argument
printf without a function pointer, Pascal hello.

Not verified: fib, structs, full printf, Modula-2 hello (all blocked by
the indirect-call bug); anything on real ARM hardware; float (traps by
design).
