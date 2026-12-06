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
