# NOTES-AVR — measurements for T-AVR (ATmega328P), 6 December 2026

Every command below was run on this Mac (macOS 26.2, 8-core, load average
> 10) or, where marked, on the VPS. Outputs are quoted verbatim, only long
uninteresting runs elided with `...`.

## 1. Toolchain already present (no install was needed)

    $ which avr-gcc avr-as avr-objdump avr-objcopy avrdude simavr
    /opt/homebrew/bin/avr-gcc
    /opt/homebrew/bin/avr-as
    /opt/homebrew/bin/avr-objdump
    /opt/homebrew/bin/avr-objcopy
    /opt/homebrew/bin/avrdude
    /opt/homebrew/bin/simavr

    $ avr-gcc --version | head -1
    avr-gcc (Homebrew AVR GCC 9.5.0) 9.5.0

    $ avr-as --version | head -1
    GNU assembler (GNU Binutils) 2.47.20260726

    $ brew list --formula | grep -i 'avr\|simavr'
    avr-binutils
    avr-gcc@14
    avr-gcc@9
    avrdude
    simavr

    $ npm view avr8js version
    0.21.1

    $ node --version; npm --version
    v26.4.0
    11.17.0

VPS (`ssh vps`, x86_64 Ubuntu 24.04):

    $ apt-cache policy simavr | head -4
    simavr:
      Installed: 1.6+dfsg-3build2
      Candidate: 1.6+dfsg-3build2
    $ which avr-gcc simavr
    /usr/bin/avr-gcc
    /usr/bin/simavr

## 2. ATmega328P memory map and USART0 (avr-libc header + cpp -dM)

    $ grep -n 'define UDR0\|define UCSR0A\|define UCSR0B\|define UCSR0C\|define UBRR0L\|define UBRR0H\|RAMSTART\|RAMEND\|FLASHEND' \
        /opt/homebrew/Cellar/avr-gcc@9/*/avr/include/avr/iom328p.h
    737:#define UCSR0A _SFR_MEM8(0xC0)
    747:#define UCSR0B _SFR_MEM8(0xC1)
    757:#define UCSR0C _SFR_MEM8(0xC2)
    771:#define UBRR0L _SFR_MEM8(0xC4)
    781:#define UBRR0H _SFR_MEM8(0xC5)
    787:#define UDR0 _SFR_MEM8(0xC6)
    883:#define RAMSTART     (0x100)
    884:#define RAMEND       0x8FF     /* Last On-Chip SRAM Location */
    889:#define FLASHEND     0x7FFF

    $ grep -n 'E2END' /opt/homebrew/Cellar/avr-gcc@9/*/avr/include/avr/iom328p.h
    887:#define E2END        0x3FF

    $ avr-gcc -mmcu=atmega328p -dM -E probe.c | grep -i 'SPL\|SPH\|SREG\|UDR0 '
    #define SREG _SFR_IO8(0x3F)
    #define SPH _SFR_IO8(0x3E)
    #define SPL _SFR_IO8(0x3D)
    #define UDR0 _SFR_MEM8(0xC6)

So: 2 KiB SRAM at 0x0100-0x08FF, 32 KiB flash (0x0000-0x3FFF words),
1 KiB EEPROM, USART0 data register UDR0 at 0xC6.

## 3. Instruction oracle: which relocations the AVR forms need

Probe assembled by GNU as, disassembled with relocation records:

    $ cat r.s
        .section .text
        .global _start
    _start:
        rjmp lbl
        rcall lbl
        jmp lbl
        call lbl
        ldi r24, lo8(lbl)
        ldi r25, hi8(lbl)
        ldi r16, pm_lo8(lbl)
        ldi r17, pm_hi8(lbl)
        .word lbl
        .byte lo8(0x1234), hi8(0x1234)
    lbl:
        ret
    $ avr-gcc -mmcu=atmega328p -nostdlib -nostartfiles -x assembler-with-cpp -c r.s -o r.o \
      && avr-objdump -dr r.o
    00000000 <_start>:
       0:  00 c0       rjmp    .+0     ; 0x2 <_start+0x2>
                0: R_AVR_13_PCREL       lbl
       2:  00 d0       rcall   .+0     ; 0x4 <_start+0x4>
                2: R_AVR_13_PCREL       lbl
       4:  0c 94 00 00 jmp     0       ; 0x0 <_start>
                4: R_AVR_CALL           lbl
       8:  0e 94 00 00 call    0       ; 0x0 <_start>
                8: R_AVR_CALL           lbl
       c:  80 e0       ldi     r24, 0x00
                c: R_AVR_LO8_LDI        lbl
       e:  90 e0       ldi     r25, 0x00
                e: R_AVR_HI8_LDI        lbl
      10:  00 e0       ldi     r16, 0x00
               10: R_AVR_LO8_LDI_PM     lbl
      12:  10 e0       ldi     r17, 0x00
               12: R_AVR_HI8_LDI_PM     lbl
      14:  00 00       nop
               14: R_AVR_16             lbl
      16:  34 12       cpse    r3, r20
    00000018 <lbl>:
      18:  08 95       ret

`R_AVR_13_PCREL` is a 12-bit word offset, `R_AVR_CALL` a 22-bit word
address; the `_PM` variants shift a byte address to a flash word address.

## 4. avr-gcc calling convention and helpers (measured from -S output)

    $ avr-gcc -mmcu=atmega328p -Os -S cc.c     # add/mul/div/long/float/double/store
    .file "cc.c"
    __SP_H__ = 0x3e
    __SP_L__ = 0x3d
    __SREG__ = 0x3f
    __tmp_reg__ = 0
    __zero_reg__ = 1
    add:
        add r24,r22
        adc r25,r23
        ret
    mul16:                       ; 16-bit multiply = three 8-bit MULs
        movw r18,r24
        mul r18,r22
        movw r24,r0
        mul r18,r23
        add r25,r0
        mul r19,r22
        add r25,r0
        clr r1
        ret
    divu:
        call __divmodhi4
        movw r24,r22
        ret
    lm:                          ; long multiply -> runtime helper, static frame at Y
        push r28
        push r29
        in r28,__SP_L__
        in r29,__SP_H__
        sbiw r28,8
        in __tmp_reg__,__SREG__
        cli
        out __SP_H__,r29
        out __SREG__,__tmp_reg__
        out __SP_L__,r28
        std Y+5,r18
        ...
        call __mulsi3
    fa:
        call __addsf3
    g:
        sts 256+1,r25
        sts 256,r24

16-bit return in r24:r25 (low:high), arguments r25:r24 then r23:r22, `r1`
zero register, `r0` scratch, static frame at Y, 16-bit access via `std Y+q`.

## 5. Native ACK build (this worktree)

    $ mkdir -p .obj/nat/tmp
    $ sed 's/^PLATS = all$/PLATS = em22 em44 cpm linuxppc/' Makefile > .obj/nat/Makefile
    $ TMPDIR=$PWD/.obj/nat/tmp PYTHONPATH=/Users/christianstrobele/code/local/ack/.obj/python-deps \
      gmake -f .obj/nat/Makefile OBJ=.obj/nat PREFIX=$PWD/.obj/nat/staging LUA=lua \
      NINJA='ninja -j3' AB_SANDBOX=no +compiler +em-interpreter .
    ...
    [5264/5264] EXPORT plat/linuxppc/+all/.obj/nat/staging/share/ack/linuxppc/boot.o
    ninja: no work to do.

After adding `mach/avr+mcg` to the `all` deps, `ninja -f .obj/nat/build.ninja
mach/avr/+mcg` builds the code generator (42 steps, ~20 s on this loaded
host) to `.obj/nat/mach/avr/+mcg/mcg`.

`avr8js` was installed locally, not system-wide:

    $ mkdir -p .obj/avrjs && cd .obj/avrjs && npm init -y && npm install --no-audit --no-fund avr8js@0.21.1
    added 1 package in 4s

