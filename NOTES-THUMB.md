# NOTES — Thumb feasibility work (branch feat/thumb-feasibility)

All commands below were run in `/Users/christianstrobele/code/local/ack-thumb`
unless a different directory is named. Outputs are copied from the terminal,
not re-typed from memory.

## 1. Baseline build (macOS arm64)

    mkdir -p .obj/nat/tmp
    sed 's/^PLATS = all$/PLATS = em44 linuxppc linuxmips cpm/' Makefile > .obj/nat/Makefile
    TMPDIR=$PWD/.obj/nat/tmp PYTHONPATH=/Users/christianstrobele/code/local/ack/.obj/python-deps \
      gmake -f .obj/nat/Makefile OBJ=.obj/nat PREFIX=$PWD/.obj/nat/staging LUA=lua \
      NINJA='ninja -j3' AB_SANDBOX=no +compiler +em-interpreter

Result: 5449 ninja steps, exit 0, `ninja: no work to do.` at the end.
Installed tools include `.obj/nat/staging/bin/ack` and
`.obj/nat/staging/lib/ack/linuxmips/{as,mcg,top}`.

Sanity check of the existing tools:

    .obj/nat/staging/bin/ack -mlinuxmips t.c -o t.exe   -> builds
    .obj/nat/staging/bin/ack -v -mlinuxmips -c t.c -o t.o
      cpp t.c / cem t.i / opt t.k / be t.m / as t.s

## 2. Building the Thumb skeleton

    ... gmake ... mach/thumb/+mcg

First run failed with `gmake: *** No rule to make target 'mach/thumb+mcg'`;
after adding `"mach/thumb+mcg"` to `build.py`'s `all` deps (the same way
`mach/i51+as`/`+be` are listed) and using the `+mcg` form:

    [1/32] CC mach/thumb/+mcg/mach/proto/mcg/data.c
    ...
    [29/32] CC mach/thumb/+mcg/mach/thumb/mcg/platform.c
    [30/32] CC mach/thumb/+mcg/mach/thumb/+mcg/tables/tables.c
    [31/32] CC mach/thumb/+mcg/mach/proto/mcg/treebuilder.c
    [32/32] CLINK mach/thumb/+mcg
    rc=0

The one warning is pre-existing in `mach/proto/mcg/pass_ssa.c` (-Wswitch).

## 3. Compiling a real program through it

    cd /tmp/thumbrev
    printf 'int main(void){ return 6*7; }\n' > t.c
    ACKDIR=/Users/christianstrobele/code/local/ack-thumb/.obj/nat/staging
    $ACKDIR/lib/ack/em_cemcom.ansi t.c t.m           # binary EM

    .obj/nat/mach/thumb/+mcg/mcg -o t.s t.m

(`mcg` takes `-o` after the options are parsed by getopt; `mcg t.m -o t.s`
fails with `fatal: unexpected argument '-o'`.) Output:

    .sect .text
    .sect .rom
    .sect .data
    .sect .bss
    .extern _main

    .sect .data
    	.align 4
    .D1:
    	.ascii "t.c"
    	.data1 0

    .sect .text
    _main:
    ! locals_size = 0
    ! spills_size = 0
    ! saved_size = 0
    ! params @ fp+8
    push {r7, lr}
    add r7, sp, #0
    movs r0, #42
    b .main_I1
    .main_I1:
    ! setret: value already in r0
    b .anon_bb_0
    .anon_bb_0:
    mov sp, r7
    pop {r7, pc}

The C front end had already folded `6*7` to 42 (the EM contains `loc 42`),
which is why no MUL rule is needed for this program.

## 4. Running the generated code

ACK's `as` cannot encode Thumb yet, so the emitted text was translated
mechanically (`.sect .text` -> `.text`, `!` -> `@`) and assembled with GNU
binutils, with a vector table and a semihosting wrapper in front:

    arm-none-eabi-as -mcpu=cortex-m0 -o prog.o prog.s
    arm-none-eabi-ld -Ttext=0 -o prog.elf prog.o
    qemu-system-arm -M mps2-an385 -nographic \
        -semihosting-config enable=on,target=native -kernel prog.elf
    -> qemu exit code = 42

Disassembly of the generated function:

    00000024 <_main>:
      24:	b580      	push	{r7, lr}
      26:	af00      	add	r7, sp, #0
      28:	202a      	movs	r0, #42
      2a:	e7ff      	b.n	2c <.main_I1>
    0000002c <.main_I1>:
      2c:	e7ff      	b.n	2e <.anon_bb_0>
    0000002e <.anon_bb_0>:
      2e:	46bd      	mov	sp, r7
      30:	bd80      	pop	{r7, pc}

The wrapper is:

    reset:      bl _main
                bl exit_with_r0
    exit_with_r0: mov r2, r0
                movs r0, #0x20        @ SYS_EXIT_EXTENDED
                adr r1, blk2
                str r2, [r1, #4]
                bkpt 0xab
    blk2:       .word 0x20026
                .word 0

## 5. Emulator facts, measured on this Mac

    brew list qemu                        -> /opt/homebrew/Cellar/qemu/11.0.2/...
    qemu-system-arm --version             -> QEMU emulator version 11.0.2
    qemu-system-arm -M help | grep ...
      microbit            BBC micro:bit (Cortex-M0)
      stm32vldiscovery    ST STM32VLDISCOVERY (Cortex-M3)
      netduino2           Netduino 2 Machine (Cortex-M3)
      netduinoplus2       Netduino Plus 2 Machine (Cortex-M4)
      olimex-stm32-h405   Olimex STM32-H405 (Cortex-M4)
      mps2-an385          ARM MPS2 with AN385 FPGA image for Cortex-M3
      lm3s6965evb, lm3s811evb (Cortex-M3)

UART on mps2-an385: a Thumb program that writes UART0 CTRL(0x8)=3,
BAUDDIV(0xc)=16, DATA(0)=65 prints `A` with `-nographic -kernel`.

Semihosting (all three of microbit, mps2-an385, mps2-an511):

    SYS_WRITE0 (r0=4, r1=string)            -> prints SEMIHOST-OK
    SYS_EXIT_EXTENDED (r0=0x20, blk=0x20026,code) -> host exit status = code
    SYS_EXIT (r0=0x18, r1=code)             -> host exit status = 1 (not code)

microbit UART: writes to the nRF51 UART (0x40002500 + BAUDRATE/PSELTXD/
ENABLE/TXD) produced no output under `-M microbit` in 11.0.2. Semihosting is
the working console on that machine.

Boot: `-kernel` wants word 0 = initial SP, word 1 = reset vector (reset|1).
Without it qemu reports `Lockup: can't escalate 3 to HardFault` (measured).

## 6. Tool availability

    arm-none-eabi-gcc --version     -> arm-none-eabi-gcc (GCC) 16.1.0
    which arm-none-eabi-as/ld/objdump/readelf  -> all present
    llvm-objcopy, llvm-objdump, llvm-readobj   -> present (/opt/homebrew/opt/llvm/bin)
    picotool                                   -> present (/opt/homebrew/bin/picotool)
    uf2conv / elf2uf2                          -> not installed, not needed for bring-up

    npm view rp2040js version         -> 1.4.3
    npm view @wokwi/rp2040js version  -> npm error 404
    node --version                    -> v26.4.0
    npm --version                     -> 11.17.0

## 7. VPS

    ssh vps: x86_64, nproc 4, Mem 7751 MB total / 689 MB free
    /usr/bin/qemu-arm present (user mode), 13 qemu* packages installed
    qemu-system-arm: not installed
      -> apt install qemu-system-arm would be required; not done, since the
         Mac already runs the bare-metal machines.

## 8. Instruction probes (arm-none-eabi-as, -mcpu=cortex-m0 unless noted)

Accepted: movs Rd,#255, adds Rd,Rn,#7, ldr/str [Rn,#124], ldrb [Rn,#31],
strh [Rn,#62], ldr [pc,#1020], ldr/str [sp,#1020], add Rd,sp,#1020,
add sp,#508, add sp,sp,Rm, muls Rd,Rm, rev/rev16/revsh, uxtb/sxtb/uxth/sxth,
mrs/msr primask, cpsid i, dmb/dsb/isb, wfe, nop, svc, bkpt, svc,
push {r0-r7,lr}, pop {r0-r7,pc}, stmia, ldrsh [Rn,Rm], strb [Rn,Rm],
bl, blx Rm, bx lr, mvn(s), bic(s), rsbs Rd,Rn,#0, lsls Rd,Rd,Rm,
asrs Rd,Rm,#32, mov r0,pc, mov pc,lr, mov sp,r7, add r7,sp,#0.

Rejected on -mcpu=cortex-m0: movs Rd,#256, adds Rd,Rn,#8, sub sp,#512,
sub sp,sp,Rm, ldr/str [Rn,#128] (and [sp,#1024]), udiv, sdiv, umull, mla,
movw, movt, it, cbz/cbnz, clz, adr with an unaligned target,
ldrsh [Rn,#imm], ldrsb [Rn,#imm], ldrd/strd, pld, movs r0,r8 /
adds r0,r8,#1 / ldr r8,[r0], str with a scaled index.

`cbz r0, 1f` assembles with `-mcpu=cortex-m3` (encoding 0xb100) but not with
`-mcpu=cortex-m0`; CBZ/CBNZ are ARMv6T2/ARMv7-M, not ARMv6-M.

One of these matters directly for `platform.c`: `add sp, r7, #0` is *not* a
valid instruction (`add sp` with a register takes the two-operand form) — the
epilogue uses `mov sp, r7` (encodes as 0x46bd), which is what the skeleton
emits.

## 9. Milestone commits

See `git log --oneline` on this branch: the guide, this feasibility note and
the skeleton are separate commits.

# NOTES — Thumb assembler and relocations (branch feat/thumb-assembler)

All commands below were run in
`/Users/christianstrobele/code/local/ack-thumb-as`. Outputs are copied from the
terminal, not re-typed from memory.

## 10. Building the assembler

    mkdir -p .obj/nat/tmp
    sed 's/^PLATS = all$/PLATS = em44 linuxppc cpm/' Makefile > .obj/nat/Makefile
    TMPDIR=$PWD/.obj/nat/tmp PYTHONPATH=/Users/christianstrobele/code/local/ack/.obj/python-deps \
      gmake -f .obj/nat/Makefile OBJ=.obj/nat PREFIX=$PWD/.obj/nat/staging LUA=lua \
      NINJA='ninja -j3' AB_SANDBOX=no +compiler
    ninja -f .obj/nat/build.ninja mach/thumb/+as mach/thumb/+mcg

Result: 4686 ninja steps for the first command, then

    [11/11] CLINK mach/thumb/+as
    [38/38] CLINK mach/thumb/+mcg

`bison` reports `conflicts: 1 shift/reduce`, the same single conflict the
framework grammar has for its own `.symb` rule. The binaries are
`.obj/nat/mach/thumb/+as/as` and `.obj/nat/mach/thumb/+mcg/mcg`;
`mach/thumb+as` is listed next to `mach/thumb+mcg` in the root `build.py`
`all` deps, so a plain `make all` keeps both compiling.

## 11. The assembler (mach/thumb/as)

`mach/thumb/as` is a hand-written encoder in the usual ACK `as` framework
(`comm0..comm8` from `mach/proto/as`, `mach0..mach5.c` from the backend). It
follows the `mach/i51/as` route from `doc/THUMB-FEASIBILITY.md` §9 rather
than `mktables.lua`: in Thumb-1 the encoding depends on the operand shape
(`adds rd, #imm8` versus `adds rd, rn, #imm3` versus `adds rd, rn, rm`) and
on whether a register is low (`r0-r7`) or high, so every form is a grammar
rule (`mach4.c`) and an encoder (`mach5.c`). The `instructions.dat`/lua route
would have needed a 16-bit table plus operand classes anyway.

Files:

    mach0.c   LISTING, RELOCATION, THREE_PASS; little-endian, so neither
              BYTES_REVERSED nor WORDS_REVERSED is defined
    mach1.c   encoder declarations
    mach2.c   tokens (one per mnemonic spelling; the operand form picks the
              encoding, because a keyword may occur only once in keytab)
    mach3.c   keyword table: registers r0-r15 (+ sp, lr, pc, fp), mrs/msr
              system registers, and every mnemonic
    mach4.c   the grammar
    mach5.c   the encoders, the literal pool, and the branch fixups

Covered: all 16-bit ARMv6-M forms (`lsls/lsrs/asrs` imm and register,
`adds/subs` in all three shapes, `adds/subs`/`add/sub sp` forms, `movs`,
`mov`, `cmp`, the ten data-processing opcodes, `negs`/`rsbs #0`,
`sxth/sxtb/uxth/uxtb`, `rev/rev16/revsh`, `ldr/str/ldrb/strb/ldrh/strh`
with `[Rn,#imm5]`, `[Rn,Rm]` and `[sp,#imm8]`, `ldrsb/ldrsh`, `ldr [pc,#imm]`,
`adr`, `push`/`pop` with a register list and ranges, `b`, all 14 condition
branches, `bx`, `blx`, `svc`, `bkpt`, the hint instructions, and the 32-bit
`bl`, `mrs`, `msr`, `dmb`, `dsb`, `isb`, `cpsid`/`cpsie i|f`.

Where GNU as has two encodings for one spelling the assembler follows GNU
exactly, because the test is byte equality:

* `movs rd, rm` is `lsls rd, rm, #0` (`0x0000 | rm<<3 | rd`), not the
  register-shift form;
* `cmp rn, rm` with two low registers is the ALU form (`0x4280 |`), with a
  high register the high-register form (`0x4500 |`);
* `nop` is `mov r8, r8` (`0x46c0`); the `0xbf00` hint encoding is ARMv6T2.

Three deliberate deviations, all documented in the source:

* `.align n` takes a byte count (ACK convention), GNU as takes a power of two;
* `add rd, rn, #imm` with `rn` other than sp, and `add rd, rn, rm` with `rn`
  not sp, are rejected with "use 'adds' for the three-register form", because
  the only encodings that exist set the flags;
* `i` and `f` (the mask letter of `cpsid`/`cpsie`) are keywords, so those two
  one-letter names are reserved. mcg labels are `_name` or `.name`.

## 12. Literal pool: emitted by the assembler

The choice in `doc/THUMB-FEASIBILITY.md` §5 was between an assembler-side
pool and code-generator-side pools. It is **assembler-side**, with the
placement under the programmer's control:

    ldr r1, =symbol     ! or =constant
    ...
    .ltorg              ! emit the literals collected since the last .ltorg

`ldr rd, =expr` records the expression and the address of the instruction and
emits `ldr rd, [pc, #imm8*4]` with a zero offset. `.ltorg` aligns to 4, emits
the recorded expressions as `.data4` words (each with a `RELO4` relocation,
so an external symbol or a label in another section is resolved by `led`) and
pass 2 remembers, per literal, the word's address in a small table. Pass 3
re-encodes the instruction as `(pool - ((addr+4) & ~3)) / 4` and checks that
the word is word-aligned and within 0..1020 bytes.

There is no automatic pool placement: the framework's `emit1()` writes
straight to the output file in pass 3 and has no backpatching, so the pool is
placed where the source asks for it. mcg only emits these loads for
`LABEL`/`BLOCK` constants, which the current skeleton table uses for nothing
yet, so no cg output needs a `.ltorg` today.

## 13. Relocations

Two kinds are used for Thumb, and only one is new:

* **`RELO4`** for the literal word (absolute address of the symbol), and for
  `.data4`.
* **`RELOTHUMBBL`** (11, new in `h/out.h`) with `RELPC` for a `bl` to another
  section or to an external symbol: the 24-bit signed offset is split over
  the two halfwords (`S`/`imm10` in the first, `J1`/`J2`/`imm11` in the
  second), which `util/led/relocate.c` now reads (`get_thumbbl_valu`), sign
  extends and writes (`put_thumbbl_valu`), and range-checks against
  ±16 MB before writing (`fatal("thumb bl at 0x%lx: offset 0x%lx is outside
  +/-16 MB")`). `util/amisc/ashow.c` prints the type.

A `bl` to a label in the same section is resolved by the assembler in pass 3
and gets no relocation at all, so a module-only program links without the
new kind. Which of the two happens depends only on the symbol's *type*, not
its value, and types are final from pass 2 on — that matters because `as`
counts relocations in pass 2 to size the relocation area before pass 3.

The stored value of a BL relocation is the displacement from the instruction
itself. For an external symbol `led` adds the symbol's absolute address and
subtracts the referencing section's base (`RELPC`), so the stored value is
`-(addr+4)`; for a label in another section of the same link it adds that
section's base only, so the label's own section offset is added here.

## 14. Tests

    python3 tests/mach-thumb/run-tests.py .

    PASS instructions   instructions.s: 238 bytes, identical to GNU as
    PASS instructions   pools.s: 28 bytes, identical to GNU as
    PASS link           64 bytes, identical to GNU as + ld
    PASS link-qemu      exit status 42
    PASS bl-range       refused: .../led: .../a.o: thumb bl at 0x0: offset 0x3fffffc is outside +/-16 MB (fatal)
    PASS m3-asm         14 bytes of cg output, identical to GNU as
    PASS m3             cg -> as -> led -> qemu, exit status 42

    all checks passed

`instructions.s` has one line per encodable form (108 instructions),
`pools.s` two literal pools in one section (so that a mistake in the
per-pass pool bookkeeping shows up in the bytes), and both are assembled
twice: by ACK's `as` + `led` and by
`arm-none-eabi-as -mcpu=cortex-m0`. The two `.text` byte strings must be
equal, and are. `link-a.s` + `link-b.s` are the two-module test: `_main`
calls `_f` in the other module (BL relocation) and loads the address of `_g`
in the other module's `.data` through the literal pool, then returns
30 + `_g` = 42. The linked image is compared with
`arm-none-eabi-ld -Ttext=0 -z max-page-size=4` and is identical once GNU's
Thumb-bit interworking convention (bit 0 set on the address of a function
symbol) is taken into account; ACK's Thumb is all-Thumb, so the assembler
does not set the bit. `far-a.s`/`far-b.s` link the callee into section 1 at
`-b1:0x04000000` and check that `led` refuses the 64 MB BL.

The test needs no build integration: it runs the binaries in
`.obj/nat` (or `.obj` if that is where `make` put them) and skips with exit
status 77 when `arm-none-eabi-as`/`ld`/`objcopy` or `qemu-system-arm` are
missing. `ccpp.yml` runs it as one step, after `make`.

`aout2bin.py` turns the `led` `.out` into the flat image qemu wants.
`aelflod -m40` cannot be used for that: it puts the text at file offset
`base & 0x1FFF` and refuses a base below 0x54, so the vector table cannot
land on address 0, while qemu's M-profile boot always reads SP and PC from
words 0 and 1 (measured: a program whose vector table is at 0x2000 lockups
with `R15=00000000`).

## 15. Milestone M3: cg -> as -> led -> qemu

The pipeline from `doc/THUMB-FEASIBILITY.md` §8, now entirely with ACK
tools (`tests/mach-thumb/run-tests.py` performs exactly this):

    printf 'int main(void){ return 6*7; }\n' > t.c
    $ACKDIR/lib/ack/em_cemcom.ansi t.c t.m
    .obj/nat/mach/thumb/+mcg/mcg -o t.s t.m
    .obj/nat/mach/thumb/+as/as -o start.o tests/mach-thumb/qemu-start.s
    .obj/nat/mach/thumb/+as/as -o t.o t.s
    .obj/nat/util/led/+led/led -o prog.out start.o t.o
    python3 tests/mach-thumb/aout2bin.py prog.out prog.bin
    qemu-system-arm -M mps2-an385 -nographic \
        -semihosting-config enable=on,target=native -kernel prog.bin
    -> exit status 42

`t.s` is the same text as in §3 of this note; `qemu-start.s` is the vector
table (`SP` = 0x00400000, `reset|1`) and the `SYS_EXIT_EXTENDED` wrapper of
§4, now written in ACK assembler syntax. The code generator's own `.text`
is 14 bytes and identical to GNU as.

## 16. Limits and open items

* Section sizes are `unsigned short` in the framework (`ADDR_T`), so one
  section cannot exceed 64 KB. That is enough for the bring-up programs but
  limits the eventual runtime; it is a framework-wide limit, not a Thumb one.
* `.base` is ignored without `ASLD`, so a section base can only be chosen
  with `led -b<section>:<base>`.
* The literal pool is explicit (`.ltorg`); a source that ends with pending
  literals loses them silently. A code generator that emits `ldr rd, =x` must
  therefore place `.ltorg`, or use `ldr rd, [pc, #imm]` with its own pool.
* `ldrd/strd`, `it`, `cbz/cbnz`, `udiv/sdiv`, `movw/movt` do not exist on
  ARMv6-M and are not accepted (they would need ARMv7-M).
* Unrelated and pre-existing: a full `ninja` of every target stops in
  `mach/powerpc/libend/+lib_em44` with `ack: warning, Unknown suffix in
  mach/powerpc/libend/edata.s`. The documented `+compiler` build and every
  `mach/thumb` target are clean.

# NOTES — Thumb code generation and platforms (branch feat/thumb-codegen-platform)

All commands below were run in
`/Users/christianstrobele/code/local/ack-thumb-plat`. Outputs are copied from
the terminal.

## 17. M1: the Thumb bit on function symbols

Decision: the *assembler* sets it, and it lands where GNU's does -- in the
object's symbol value, applied by the linker when it relocates.  A
`.thumb_func` directive marks the next label as a Thumb function;
`th_note_label` (called from `newlabel`) remembers the symbol, `newident`
sets bit 0 of the value it writes to the object file, and a reference the
assembler resolves *itself* (a literal-pool word, a `.data4`) gets the bit
from `th_data_value`, which looks the symbol up through the grammar's
`last_it`.

Measured with GNU as 16.1.0 as the oracle (`.obj/probe`):

    .thumb_func f: ... .word f        -> symbol value 1 (FUNC), word 0x00000000
    two modules: .word f (global)     -> linked word 0x00000001
    .data4 _f, _f in .text, same module, _f .thumb_func
                                      -> ACK writes 0x00000001 (GNU: the
                                         symbol is odd, so the linker gives 1)
    ldr r0, =_f (same)                -> 0x00000001

So a local reference resolved inside one assembly stays even in GNU (its
assembler folds the address and loses the bit); ACK gives it the bit, which
is the correct value for a function pointer.  Branches mask it off
(`th_b`, `th_bcond`, `th_bl`) and `led` masks it for a `RELOTHUMBBL`
relocation, where the target is an instruction address.

Files:

    mach/thumb/as/mach0.c   MACH_LABEL_MARK / MACH_SYMBOL_VALUE / MACH_DATA_VALUE
    mach/thumb/as/mach5.c   th_thumb_func, th_note_label, th_is_func,
                            th_data_value, branch masking
    mach/thumb/as/mach[1234].c  the .thumb_func directive (token, keyword, rule)
    mach/proto/as/comm6.c   newlabel() calls MACH_LABEL_MARK, newident() calls
                            MACH_SYMBOL_VALUE (both #ifdef'd: other assemblers
                            are unchanged)
    mach/proto/as/comm2.y   the data lists call MACH_DATA_VALUE (#ifdef'd)
    mach/proto/mcg/mcg.h    new optional hook platform_procedure_prefix()
    mach/proto/mcg/procedure.c  emits it before a procedure's entry label
    mach/thumb/mcg/platform.c   returns ".thumb_func"
    mach/mips/mcg/platform.c, mach/powerpc/mcg/platform.c   return NULL
    util/led/relocate.c     masks bit 0 of a RELOTHUMBBL target

An earlier version put the bit in the label's value itself (`newlabel`).
That breaks the framework's pass-2 invariant (`oldval - newval == DOTGAIN`)
whenever the address happens to be odd, and it also makes a same-section
reference odd where GNU's is even; moving the bit to the symbol table fixed
both.

The test (`tests/mach-thumb/thumbfunc-a.s` + `-b.s`) puts the reset vector
and a function pointer in a *different module* from the functions, so both
words go through `led`:

    python3 tests/mach-thumb/run-tests.py .
    PASS thumbfunc      56 bytes, identical to GNU as + ld
    PASS thumbfunc-qemu indirect call through a function pointer, exit status 42

The image's word 1 is 0x0000002d (the reset entry at 0x2c, Thumb bit set);
without the bit qemu locks up instead of returning 42.

## 18. M2: 32-bit section addresses

`ADDR_T` is `unsigned short` in `mach/proto/as/comm0.h` and that is what
limits one section to 64 KiB. `comm0.h` includes the arch's `mach0.c` *before*
the default, so the Thumb assembler overrides it there:

    #undef ADDR_T
    #define ADDR_T unsigned int

Two places in `mach/thumb/as/mach5.c` had the same limit in their own data:
`struct th_lit.site` and the literal-pool map (`th_map.site`/`.pool`) were
`unsigned short`, so a literal more than 64 KiB from the section start got a
truncated offset. They are `ADDR_T` now, and pass 3 correctly reports
"literal N out of reach of its ldr" instead of encoding a wrapped immediate.

Test (`tests/mach-thumb/large-a.s` + `large-b.s`): module B's `.text` is
`.space 65600` long with `_big` past the boundary and its own address as a
data word; module A's BL reaches into it across modules.

    python3 tests/mach-thumb/run-tests.py .
    PASS large          65648-byte image, _big at 0x10068 past the 64 KiB boundary
    PASS large-qemu     BL into a .text past 64 KiB, exit status 42

The linked image ends `4770202a 00010069`: `_big` at 0x10068, data word
0x10069 (Thumb bit set).

Open problem, pre-existing and framework-wide: the debug assert in
`newlabel` (`comm6.c`) that a label moves by `DOTGAIN` between pass 1 and
pass 2 does not hold when `align()` (which pass 1 calls with the pessimistic
gap `bytes-1` and pass 2 with the real gap) is followed by a `.space` in the
same section: the delayed-zero count absorbs the difference, so the label does
not move while `DOTGAIN` does. Any program that has a `.ltorg` and a
multi-KB `.space`/`.blkb` in the same section trips it (it is an `assert`, so
only a debug build). The M2 test avoids it by keeping the padded section
free of pools. Nothing in the cg's output for the sections exercised so far
combines the two; if it appears, the fix belongs in `align()`'s gain
bookkeeping, not in the Thumb backend.

## 19. M3: the table, the helpers and the sweep

`mach/thumb/mcg/table` now covers the EM44 integer set: locals and params
(fp-relative through the r6 address scratch), loads and stores of 1, 2 and 4
bytes signed and unsigned, the arithmetic and logical operations, shifts by
constant and by register, comparisons (signed and unsigned, tristate and
branching), calls by label and by register, returns, switch tables (mcg
expands a `csa`/`csb` into a chain of CJUMPEQ, so no jump-table support is
needed) and structure copies (`bls` -> `.bls4`).

Registers: r0 (iret), r1-r3 volatile, r4 and r5 callee-saved; r6 and r7 belong
to the platform (address scratch and frame pointer).  `r2r3` is also a
volatile double pair and `r4r5` a callee-saved one, saved in the prologue.

Two rules of the architecture drove the table more than anything else:

* a conditional branch reaches +/-256 bytes, so every CJUMP emits
  `b<cond> 1f / b $false / 1: b $true`: the true target is reached through an
  unconditional `b` (+/-2046 bytes), the false target directly;
* a `.ltorg` may only follow an unconditional branch.  The first version put
  one at the end of the comparison rules and the literal pool words were
  *executed*: `fib(0)` returned -1 (the tristate) because control fell into
  the pool.  The literal pools are now only at block ends (JUMP, CJUMP, the
  epilogue), and no rule that stays inside a block emits `.ltorg`.

Helpers (`mach/thumb/libem`, all in Thumb assembly, operands in r0/r1 and the
result in r0, called from the table with `corrupted(volatile)`):

    divu.s     .dvu4 .rmu4 .dvi4 .rmi4   restoring shift-and-subtract
    bls4.s     .bls4                     block move (structure assignment)
    emops.s    .and .ior .xor .com .cms .set .inn   EM set operations on the
                                         EM stack, .bls4-style .los4/.sts4,
                                         .trap_ecase
    notimp.s   .notimp                   the trap for 8-byte division
    fp*.s                                floating point, see below

Measured, on qemu:

    $A/mach/thumb/+as/as -o /tmp/divu.o mach/thumb/libem/divu.s
    ... 100 / 7 -> exit 14, 100 % 7 -> exit 2

Floating point (`mach/thumb/libem/fp*.s`) is IEEE single and double precision
in ARMv6-M instructions, rounded to nearest with ties to even. Subnormal
numbers, infinities and quiet NaNs work and nothing traps. A conversion to an
integer that does not fit gives the nearest integer, and 0 for a NaN. `cmf`
gives one of three answers, so a comparison with a NaN counts as greater;
`==` and `!=` are right.

    operands    r0 and r1 (float), r1:r0 and r3:r2 (double); result r0 or r1:r0
    changes     r0-r3 and r12; `.fif` and `.fef` work on the EM stack
    names       .adf .sbf .mlf .dvf .cmf with 4 or 8, conversions .cSSDD:
                .cif48 makes a double of an integer

A program links only the routines it uses; all of them together are 2.4 KB.
Average instructions of one call with random operands, next to the library of
gcc for the Cortex-M0+:

| | + | - | * | / | < | from int | to int |
|---|---|---|---|---|---|---|---|
| double, ACK | 128 | 133 | 203 | 622 | 48 | 58 | 32 |
| double, gcc | 154 | 159 | 338 | 649 | 76 | 56 | 50 |
| float, ACK | 88 | 92 | 95 | 251 | 32 | 54 | 21 |
| float, gcc | 90 | 96 | 132 | 375 | 46 | 57 | 31 |

A double and an 8-byte integer use the same register pairs under two names
(`r2r3` and `r2r3_l`). Each must name the other one as an alias, or the
register allocator puts two values in one pair.

All register moves of one step are made by `platform_moves()`, a word at a
time (`PLATFORM_PARALLEL_MOVES`, as on the AVR). The swaps in
`pass_registerallocator.c` go wrong when an int and a pair that contains its
register change places.

`printf` and `scanf` with `%e`, `%f` and `%g` are in `libfp.a`. A program links
them if one of its files passes a floating value, or a pointer to one, to a
variadic function (`cem -F`); `ack -fp` links them in any case, `-nofp` never.
Without them, a program that prints an integer has 7.8 KB on the STM32F4; with
them, 19.6 KB.

### `long long`

C has 8-byte integers, aligned to 4 bytes. The helpers for multiplication,
division, shifts and conversions are in `mach/thumb/libem/ll*.s`; the rest is
inline. A division by zero gives 0, as for `int`.

`printf` and `scanf` know `%lld` only in a program that needs it. `cem -F`
refers to `_doprnt_ll` in a file that passes a `long long` to a variadic
function, and `libfp.a` then supplies a formatter without floating point (9.1 KB
on the STM32F4), or the one with it if the program prints floating values too.
The order of the members in `libfp.a` decides this; see `core/printf/doprnt.c`.

### Sweep

    python3 tests/mach-thumb/sweep.py .
    111 of 130 sources compiled to Thumb assembly

(130 = `lang/cem/libcc.ansi/core`, the compiler-facing part of the C library;
`sys/` is the operating-system layer and needs `<ack/signal.h>` and friends
that only a hosted platform installs, so the sweep skips it.  The script
builds a small include overlay for `<ack/plat.h>`, `<ack/fcntl.h>`,
`<ack/signal.h>` and `<sys/types.h>`.)

The 19 that do not compile are, by cause:

* `doprnt.c` -- "no register available for phi value", `fread.c`,
  `fwrite.c`, `strtol.c`, `termcap.c`, `time/misc.c`, `strftime.c`,
  `printf/fltpr.c`, `stdlib/ext_comp.c` -- "vreg N still in stacked hreg":
  the register allocator needs a register for a phi value or an eviction at a
  block start, and ARMv6-M has only seven low registers (six after the
  address scratch).  This is the same limit that stops `printf` in M4.
* `math/asin.c`, `math/pow.c`, `mktime.c` -- `b: target out of range
  (+/-2046 bytes)`: a single function whose blocks are further apart than the
  Thumb `b` reaches.  The assembler has no branch relaxation; the cg would
  have to emit a long jump (`ldr r6, =label+1; bx r6`) for far blocks.
* `errno/strerror.c`, `locale/setlocale.c`, `stdlib/getenv.c` -- references to
  `__sys_errlist`, `_environ` and a local label that the cg emits without
  `.extern`: a source-level issue of those files on a platform with no OS
  layer, not a code generator failure.
* `scanf/doscan.c` -- `STORE.F` of a float value: float values need the same
  treatment as doubles (a 4-byte class), which is not in the table yet.
* `misc/raise.c`, `misc/abort.c`, `stdlib/environ.c` -- `cem` stops on a
  struct-tag warning in `<unistd.h>` from the platform overlay.

## 20. M4: plat/mps2-an385 on qemu

    plat/mps2-an385/descr            EM44 sizes, be=mcg, as=thumb as,
                                     led with boot.o libem.a libsys.a
                                     libc.a libend.a, cv=aout2bin
    plat/mps2-an385/boot.s           vector table (SP, reset with the Thumb
                                     bit from `.thumb_func`), `bl _main`,
                                     `push {r0}`, `bl _exit`; a fault handler
                                     that stops qemu with status 3
    plat/mps2-an385/libsys/write.s   _write (SYS_WRITE), _read (0), _exit
                                     (SYS_EXIT_EXTENDED), all semihosting
    plat/mps2-an385/include/ack/     plat.h fcntl.h signal.h sys/types.h
    util/amisc/aout2bin.c            a.out -> flat image (section gaps are
                                     zero-filled), installed as a tool

(The platform does not call `__m_a_i_n`: there are no arguments, so boot.s
calls `_main` directly and hands its result to `_exit`.  The full C runtime
needs `c-ansi.o`, which needs the whole C library to build first.)

    python3 tests/mach-thumb/run-tests.py .
    PASS plat arrays    qemu exit status 20
    PASS plat c42       qemu exit status 42
    PASS plat c48       qemu exit status 48
    PASS plat fib       qemu exit status 55
    PASS plat initialised qemu exit status 54
    PASS plat structs   qemu exit status 10
    PASS plat switch    qemu exit status 7

Each of these is cem -> mcg -> as -> led (boot.o + the program + libsys +
all of libem) -> aout2bin -> `qemu-system-arm -M mps2-an385 -nographic
-semihosting-config enable=on,target=native -kernel`, and the exit status the
test checks is the value `main` returned: 42, 48, fib(10)=55, the array sum
20, the struct copy 10, the switch 7, and 54 for initialised aggregates.

Not reached: `printf`.  Its core `doprnt.c` does not compile (see the sweep
above), so the C library cannot be built for this platform yet; the console
machinery it would use (`_write`) is in place.

Manual pipeline for one program, exactly as the test does it:

    A=.obj/nat
    $A/mach/thumb/+as/as -o boot.o plat/mps2-an385/boot.s
    $A/mach/thumb/+as/as -o sys.o  plat/mps2-an385/libsys/write.s
    for f in mach/thumb/libem/*.s; do $A/mach/thumb/+as/as -o $(basename $f .s).o $f; done
    $A/staging/lib/ack/em_cemcom.ansi t.c t.m
    $A/mach/thumb/+mcg/mcg -o t.s t.m
    $A/mach/thumb/+as/as -o t.o t.s
    $A/util/led/+led/led -o t.out boot.o t.o sys.o *.o
    python3 tests/mach-thumb/aout2bin.py t.out t.bin
    qemu-system-arm -M mps2-an385 -nographic \
        -semihosting-config enable=on,target=native -kernel t.bin

## 21. M5 and what is left

M5 (rp2040 and microbit1) was not started; M4 was described as the gate for
it.  The open items, in the order they block things:

1. `doprnt.c` and the other eight sources the allocator cannot compile: the
   phi-value/eviction limit with six allocatable registers.  Until that is
   solved there is no `printf`, and `build_plat_libs` cannot build libc.a for
   the platform (which is also why `plat/mps2-an385` is not yet in the Makefile
   PLATS list used for the driver-based builds).
2. Branch relaxation for `b` beyond +/-2046 bytes (three library files).
3. `.los4`/`.sts4`/set operations are implemented but untested on qemu; only
   `.bls4` is exercised (by `structs`).

## 22. The optimizer after the code generator (`mach/thumb/top`)

`ack -O` runs `mach/thumb/top` between `mcg` and `as` (phase `asopt` in the six
Cortex-M descriptors). It is a program of its own, not a table for
`mach/proto/top`, because it needs whole functions. The code generator writes
each pattern as if nothing else existed; the optimizer

- turns `bl` to a label of the same function into `b` or a condition, orders the
  blocks so that most jumps disappear, and uses `bl` or a skipped jump only for
  a label that is too far away;
- puts addresses into the loads and stores, relative to `r7`, `sp` or another
  register that is already there;
- removes copies, comparisons, spills and constants that are not needed;
- remembers what is in the registers at a label too, if every jump to it comes
  before it, and that a register is `n` where `cmp r, #n` found it equal;
- tests bits with one shift or with `tst`, without a copy of the value;
- delays a push to the next one and joins them, with the first value in a free
  register that has a higher number;
- loads and stores several words of an object with `ldmia` and `stmia`. An
  interrupt can make the processor start these again, so this is only done for
  an address with a name: a device register must be used through a pointer or a
  number. ACK writes no `!` after the base register, where a comment would start;
- uses `x - 8` and `x + 1` instead of `x + -8` and `cmp x, -1`: the flags are
  the same, and a negative constant takes two instructions;
- passes up to four words of arguments in registers when a function calls
  another one in the same file (`args.c`). The callee gets a second entry,
  `.r__f` for `_f`, and has each argument in the register that it would load it
  into. `_f` still takes them from the stack, for other files, pointers and
  assembly; a private function without such calls has no `_f`. A function that
  needs its arguments in memory (`&a`, `va_start`) or uses more than four words
  has only `_f`. There is no option, as nothing outside the file can see this;
- drops the frame pointer, and `lr` in a function without calls, if everything
  on the stack can be reached from `sp`;
- then keeps the most used word of the spill area in `r7`, if nothing has the
  address of a spill. Every helper has to keep `r7`, as it always had to;
- leaves out the words of the frame that nothing uses: spills, and variables if
  no variable of the function has its address taken;
- collects the constants in pools after a jump, each once per pool. The
  assembler has `ldr rd, label` for that.

Rules that must hold:

- Only a function with mcg's comment `! locals_size` is changed. One with a line
  that `thumb.c` does not know is copied as it came.
- Loads and stores of variables are never removed, doubled or reordered: the
  assembly does not say which ones are volatile. Spill slots are different: only
  mcg knows of them, and the comments say where they are.
- A helper that mcg calls with values on the stack must be known to `popped()`
  in `flow.c`; for any other the optimizer does not know where `sp` is after the
  call, and keeps the frame pointer. `.bls4` removes three words, `.fef8` leaves
  one more than it got.
- A new helper with an argument in another register than `r0`-`r3`, or one that
  does not keep `r4`, `r5` and `r7`, needs a change in `masks()`.
- `setjmp()` finds the frame of its caller through the saved `r7`. Its caller has
  a label whose address is used, and so keeps its frame pointer.

`tests/mach-thumb/run-tests.py` has small functions with the expected result
(`top/...`); the C programs of the ARM suite run on the Pico simulator in
`tests/rp2040/run-tests.py`.
