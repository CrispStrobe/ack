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

## 6. M2 skeleton: EM22 from the ACK front end into the AVR table

    $ .obj/nat/staging/bin/ack -mem22 -c prog.c -o prog.o      # prog.c: int main(void){return 6*7;}
    (exit 0; prog.o is 53 bytes of EM)

    $ .obj/nat/lib/ack/em_decode prog.o
    mes 2,2,2
     exp $main
     pro $main,0
     mes 9,0
     loc 42
     bra *1
    2
     asp -2
    1
     ret 2
     end 0
     mes 4,1,'prog.c\000'

    $ .obj/nat/mach/avr/+mcg/mcg prog.o
    .sect .text
    .sect .rom
    .sect .data
    .sect .bss
    .extern main

    .sect .text
    main:
    ! locals_size = 0
    ! spills_size = 0
    ! saved_size = 0
    ! params @ Y+4
    push r28
    push r29
    in r28, 0x3d
    in r29, 0x3e
    in r0, 0x3f
    cli
    out 0x3e, r29
    out 0x3f, r0
    out 0x3d, r28
    ldi r18, lo8(42)
    ldi r19, hi8(42)
    rjmp .main_I1
    .main_I1:
    mov r24, r18
    mov r25, r19
    ! setret.i: value already in r24:r25
    rjmp .anon_bb_0
    .anon_bb_0:
    out 0x3d, r28
    out 0x3e, r29
    pop r29
    pop r28
    ret

Two notes on the table language: `named("r18","r19")` works for an `int`
register (the register data keeps a name per index, there is no check that the
class is two words), and the fragments are `%in.0`/`%in.1`, not `%0H` (the
digit-prefix spelling exists only for `hop_add_insel` in platform.c; the table
scanner only accepts `%name` and `%name.N`).

## 7. Oracle: GNU avr-as accepts the emitted code, avr8js executes it

`mach/avr/tests/run.sh` does: `ack -mem22 -c` -> `mcg` -> syntax mapping
(`.sect` -> `.section`, `!` -> `;`, `.global main`) -> `avr-gcc -mmcu=atmega328p
-nostartfiles -nostdlib stub.s prog.gas.s` -> `avr-objcopy -O ihex` ->
`node mach/avr/tests/avr-run.mjs`.

    $ sh mach/avr/tests/run.sh
    ACK mcg: instructions=25 exit=42
    avr-gcc: instructions=8 exit=42
    PASS: both images exit with 42

`stub.s` stands in for a platform: `call main`, store r24:r25 at SRAM 0x0100,
`rjmp .-2`. The avr-gcc control costs 8 instructions, ACK's output 25 (two
`mov`s for the constant, two `rjmp`s between blocks, the full prologue).

The USART0 write path was verified the same way (a hand-written probe that
sets UBRR0/UCSR0C/UCSR0B and stores `A`, `B` to UDR0):

    $ AVR8JS_DIR=$PWD/.obj/avrjs node mach/avr/tests/avr-run.mjs uart.hex
    uart="AB"
    instructions=14 exit=0

simavr runs the same ELF but has no exit status in this build:

    $ timeout 3 simavr -m atmega328p -f 16000000 ack.elf
    Loaded 56 .text at address 0x0
    Loaded 0 .data
    signal caught, simavr terminating

That is why the pass/fail gate is avr8js.

## 8. Assemble/execute details that cost time

* avr8js's `CPU` takes *16-bit words* (`cpu.progMem[pc]` is one instruction);
  handing it the raw Intel HEX bytes executes 0x00 (NOP) at every address.
  `cpu.pc` is a word address and the SP setter is `cpu.SP` (data-space 0x5D).
* Its ESM build has extensionless imports, so `import 'avr8js'` fails under
  node's ESM resolver; `createRequire(...)('avr8js')` loads the CJS build.
* GNU as wants `main` declared global: the ACK assembler exports symbols by
  default, GNU as does not, hence the `.global main` line in the mapping.
* `stub.s` must link *first*: avr8js starts at program word 0 and GNU ld puts
  the first input file at address 0.
## 9. Encodings measured for the assembler plan (M3)

Assembled by `avr-as -mmcu=atmega328p`, disassembled by `avr-objdump -d`
(probe `enc.s`, 52 instructions):

    ldi r24,0x2a    8a e2      ldd r24,Y+5     8d 81
    ldi r16,0x10    00 e1      std Y+5,r24     8d 83
    mov r24,r18     82 2f      ld  r24,Y       88 81
    movw r24,r18    c9 01      st  Y,r24       88 83
    add r24,r18     82 0f      lds r24,0x0100  80 91 00 01
    adc r25,r19     93 1f      sts 0x0100,r24  80 93 00 01
    sub r24,r18     82 1b      sbiw r28,8      28 97
    sbc r25,r19     93 0b      adiw r28,8      28 96
    and r24,r18     82 23      in  r24,0x3d    8d b7
    or  r24,r18     82 2b      out 0x3d,r24    8d bf
    eor r24,r18     82 27      push r24        8f 93
    com r24         80 95      pop  r24        8f 91
    neg r24         81 95      ret             08 95
    inc r24         83 95      rjmp lbl        00 c0
    dec r24         8a 95      rcall lbl       00 d0
    cp  r24,r18     82 17      jmp lbl         0c 94 00 00
    cpc r25,r19     93 07      call lbl        0e 94 00 00
    cpi r24,42      8a 32      breq .+0        01 f0 (7-bit word offset)
    subi r24,1      81 50      brne .+0        01 f4
    sbci r25,0      90 40      brcs .+0        00 f0
    andi r24,0xf0   80 7f      brcc .+0        00 f4
    ori  r24,0x0f   8f 60      brlt .+0        04 f0
    swap r24        82 95      brge .+0        04 f4
    bst r24,3       83 fb      brpl .+0        02 f4
    bld r24,3       83 f9      brmi .+0        02 f0
    sbrc r24,3      83 fd      reti            18 95
    sbrs r24,3      83 ff      nop             00 00

Pseudos avr-as assembles to different instructions: `lsl r24` -> `add r24,r24`
(88 0f), `rol r24` -> `adc r24,r24` (88 1f), `tst r24` -> `and r24,r24`,
`clr r24` -> `eor r24,r24`, `ser r24` -> `ldi r24,0xff` (8f ef). LDI's
immediate is split `1110 KKKK dddd KKKK` (high nibble in bits 11..8, low in
3..0); SBIW/ADIW's 6-bit immediate is split `(K & 0x30) << 2 | (K & 0xf)`.

## 10. Tooling gap found while preparing M3

`asize`, `anm`, `ashow`, `aelflod` all refuse the EM22 `.out`/`.o` built by
the `em22` platform ("bad format" / "this isn't an ack object file"): EM22 on
that platform is big-endian (`BYTES_REVERSED`). This is why the AVR port must
*not* set the byte/word reversal flags — AVR instruction halfwords and 16-bit
data are both little-endian — and then the existing host tools will read its
objects. Measured:

    $ ACKDIR=$PWD/.obj/nat/staging .obj/nat/staging/bin/ack -mem22 hello.c -o hello.out
    $ .obj/nat/staging/bin/asize hello.out
    asize: hello.out-- bad format
    $ .obj/nat/staging/bin/aelflod -m83 -l hello.out hello83.elf
    aelflod: this isn't an ack object file.

A related datum: the same `printf("hello %d\n", 42)` source runs on the em22
target (`em_int hello.exe` prints `hello 42`), and its linked `.out` is
11014 bytes including boot, libsys and debug info — a weak upper bound, not
a flash estimate.

## 11. M1: the assembler (mach/avr/as)

Six fragment files in the shape the shared assembler expects (`mach0.c`
options, `mach1.c` declarations, `mach2.c` tokens and `%type`s, `mach3.c`
keyword table, `mach4.c` grammar, `mach5.c` encoders), imported by
`mach/avr/build.py` through `mach.proto.as.build`.  No `BYTES_REVERSED`/
`WORDS_REVERSED`: an AVR halfword and its 16-bit data are little-endian.

    $ ninja -f .obj/nat/build.ninja mach/avr/+as mach/avr/+mcg util/led/+led util/amisc/+all
    [1/11] CHEADERS mach/avr/+as/arch_hdr
    ...
    [11/11] CLINK mach/avr/+as

The acceptance test compares the *linked* bytes with `avr-as
-mmcu=atmega328p` (see section 12 for why linking is necessary):

    $ python3 tests/mach-avr/run-tests.py
    PASS instructions   instructions.s .text: 416 bytes identical to GNU as
    PASS instructions   data.s .text: 44 bytes identical to GNU as
    PASS instructions   data.s .data: 20 bytes identical to GNU as

(all checks passed)

`instructions.s` has 190 instructions covering every form the grammar
encodes - the two-register group, the one-register group, `ldi`-style
immediates, `adiw`/`sbiw`, `movw`, `in`/`out`, the bit and status-register
forms, all nine pointer modes of `ld`/`st`, `ldd`/`std`, `lds`/`sts`, `lpm`,
`jmp`/`call`/`rjmp`/`rcall`, all 18 conditional branches and `brbs`/`brbc` -
plus a 100-byte backward branch.  `data.s` covers `lo8`/`hi8`/`pm_lo8`/
`pm_hi8` immediates, `.data1`/`.data2`/`.data4`, `.asciz` and `.space`, and
`pm()`/`lo8()`/`hi8()` in data directives.

Facts that cost time:

* **Keyword values are `short`s.** `word_t` is `short`, so a table value of
  `0xc000` arrives as a negative number: `opc | (rd << 4)` still works (the
  mask in `emit2` cleans it up) but `opc == 0xc000` is false.  Compare with
  `(opc & 0xffff) == 0xc000`, or give the token a small selector value.
* **`$n` counts punctuation.** `IMM8 REG ',' LOFN '(' expr ')'` has seven
  symbols, so `expr` is `$6`, not `$4`.  Bison reports the miss as
  "`$3 of operation has no declared type`", naming the `','`.
* **Two mnemonics may not share an opcode value if the encoder tests it.**
  `andi` and `cbr` both map to `0x7000`; `avr_imm8` complemented every
  `andi` immediate until `cbr` got a token of its own.
* **`ldi` and friends want r16-r31**, four bits of register in the encoding,
  so the register check is `rd < 16 || rd > 31` and the encoded field is
  `rd - 16`.
* **`ld`/`ldd` displacement forms.** GNU as for AVR does *not* accept
  `ld r0, Y+5` (only `ldd r0, Y+5`), but this assembler does, as an
  extension; the shared test file uses `ldd`/`std` so that GNU as accepts it.
* **`ldi` `<-> lo8()` interplay.** `lo8()` is not in the shared expression
  grammar (which has no call syntax), so `lo8`, `hi8`, `pm_lo8`, `pm_hi8` and
  `pm` are tokens of the *operand* grammar: `IMM8 REG ',' LOFN '(' expr ')'`.
  The code generator's `emit "ldi %out.0, lo8($value)"` therefore needs no
  change.

## 12. M2: relocations and the two-module link

The nine relocation kinds (section 11 lists them) are implemented twice: the
assembler writes the field and the record, `util/led/relocate.c` recomputes it
and `util/amisc/ashow.c` names it.  Two conventions separate the AVR from the
other targets:

* **Branches work in words, everything else in bytes.**  `RELOAVR13`/
  `RELOAVR7` store a word offset; led's `get_*` double it and the `put_*`
  halve it, so the rest of the linker keeps working in byte addresses.
* **`pc-relative` is not used.**  led's `RELPC` correction only knows the
  *referenced* section's origin; a 12-bit word offset needs the distance from
  the branch itself.  The AVR types therefore subtract `realaddress + 2` in
  `relocate()`, which works for a name in another section as well.  A target
  the assembler can already see gets no record at all: it is resolved in
  PASS_3 and refused when the field cannot hold it.
* **The lo8/hi8 family stores the encoded byte.**  The field of an LDI holds
  8 bits, so the assembler stores `lo8(x)`, `hi8(x)`, `(x>>1)&0xff` or
  `(x>>9)&0xff` and the getters shift it back onto the byte-address scale
  before the symbol's value is added.  That is exact while the code section
  base shares its alignment - the ATmega328P platform puts code at 0 - and
  the arithmetic is modulo 256/512 otherwise, which is what the field width
  allows anyway.

    $ python3 tests/mach-avr/run-tests.py
    PASS instructions   instructions.s .text: 416 bytes identical to GNU as
    PASS instructions   data.s .text: 44 bytes identical to GNU as
    PASS instructions   data.s .data: 20 bytes identical to GNU as
    PASS link           two modules .text: 54 bytes identical to GNU as
    PASS link           two modules .data: 9 bytes identical to GNU as
    PASS range-asm      refused rjmp 4 KB away: "far.s", line 7: avr: rjmp: target 4100 bytes away does not fit in 12 bits
    PASS range-asm7     refused breq 300 bytes away: "far7.s", line 6: avr: branch: target 300 bytes away does not fit in 7 bits
    PASS range-link     refused: .../led: .../fa0.o: avr rjmp/rcall at 0x0: target 0x1ffe is outside the 12-bit word range (fatal)

    all checks passed

`link-a.s`/`link-b.s` cross the module boundary with every kind: `rcall`,
`breq`, `call` and `jmp` to a name in the other module, `lo8`/`hi8` of its
data object, `pm_lo8`/`pm_hi8` of its function, and `lds`/`sts` of its data.
The linked image is byte-identical to `avr-as` + `avr-ld` with `.text` at 0
and `.data` at 0x100 (`-b0:0x0 -b1:0x100` here, a two-line linker script
there).

Facts that cost time:

* **led merges sections by position, not by name.**  `extract.c` takes
  `max(oh_nsect)` and section *i* of every module lands in the output's
  section *i*; a module that starts with `.sect .rom` puts its code into the
  `.text` of the module that starts with `.sect .text`.  Every module of a
  program must use the same section order, and an empty `.sect .text` at the
  top is the way to keep a later section at its index (see `far-b.s`).
* **GNU as defers every branch and address to the linker.**  Comparing object
  bytes is useless: `avr-as` leaves `rjmp` at `0x0000` plus `R_AVR_13_PCREL`.
  The test links both sides first.
* **`avr-objcopy -j .data` needs a linker script.**  The default AVR script
  keeps `.data` above 0x800000 and refuses 0x100 ("is not within region
  `data'"); `-T avr.ld` with the two sections at 0 and 0x100 puts them where
  the ACK side puts them, which is also what makes `hi8(buf)` comparable.
* **led does not store a section's trailing zeros**: `os_flen` < `os_size`,
  so the comparison pads with zeros to the section size.
* **A relocation must be created in every pass.**  Returning early when
  `pass != PASS_3` dropped the record for `rcall b_func` entirely; the
  assembler then linked a call to address 0 without complaint.

## 13. M3: the code generator, the platform hooks and libem

`mach/avr/mcg/table` is a complete table for EM22, not a skeleton any more:
16-bit ints in register pairs (r16-r27, six pairs), 32-bit longs in quads
(r2-r5 saved across calls, r6-r9 the return quad), Y as the frame pointer,
Z as the scratch pointer, comparisons as flag-setting `cp/cpc` with `cr`/
`ucr` fragments that carry the signedness to the branch pattern.

Two design constraints shaped it:

* **Only r16..r31 take an immediate**, so every allocatable *int* pair has to
  live there; a long quad does not need immediates (its constants are built
  in r16-r19 and moved) and can sit in r2-r9.
* **mcg has no reload for a spilled value used inside a basic block.**
  `add_input_register` accepts a stacked hreg as an instruction input, so a
  `%name` in the emit string renders `stacked_1_id_2.0` and mcg dies with
  "vreg N still in stacked hreg" (I added the hop and rule name to that
  message in `mach/proto/mcg/hop.c`).  Register width mitigates the pressure
  (four int pairs made the failure rate high; six pairs left four files).
  The remaining compile failures were fixed without a reload pass:
  `UNIQUE_SPILL_HOMES` stops phi-connected values sharing a spill slot with
  overlapping lifetimes (`qsort`, `doprnt`, `termcap`, `fwrite` compile), and
  `op_gto` now creates a fresh IR descriptor per load instead of sharing one
  node across three roots (`setjmp` used to trip the
  `walk_instructions` assertion).  A proper reload pass is still the long-term
  fix for arbitrary register pressure.

`op_ldc` was missing from `mach/proto/mcg/treebuilder.c` ("unknown ivalue
instruction 'ldc'"); it is now a 4-byte `IR_CONST`, which is what EM's `ldc`
means (see `lang/cem/cemcom.ansi/eval.c`, `load_cst`).

The sweep: every `.o` of `lang/cem/libcc.ansi/+lib_em22` (181 files) is run
through `mcg`.

    $ for f in $(find .obj/nat/lang/cem/libcc.ansi/+lib_em22 -name "*.o"); do
          .obj/nat/mach/avr/+mcg/mcg $f > /dev/null 2>&1 || echo $f; done | wc -l
    29

152 of 181 compile.  All 29 that do not are float/double code: 25 fail with
"expected an item on stack of size 8, but got 4" (`sin.c`, `pow.c`,
`fltpr.c`, `doscan.c`, ...) and 4 (`modf.c`, `powl.c`, `strtod.c`,
`difftime.c`) have no matching pattern. The backend has no float register
class and no soft-float runtime; EM22 declares `f=4 d=8`, and a program that
uses `float`/`double` is not supported yet. Every non-float C runtime object,
including `doprnt`, `termcap`, `fwrite`, `setjmp`, `mktime` and `gmtime`,
compiles. `mcg` emits `call .bls4` for the `blm` instructions in
`setjmp`/`longjmp`; with no `.bls4` in `mach/avr/libem` the linked image
failed with `.bls4` as the only undefined symbol. The helper is now
implemented and the linked setjmp/longjmp fixture returns 42 in avr8js
(section 15).

`mach/avr/libem/libem.s` provides signed and unsigned 16- and 32-bit
division and remainder, 16- and 32-bit shifts, 32-bit multiply, add,
subtract and bitwise operations, the `.bls4` block move and the trap
entries. The long binary helpers take operands from the EM stack and leave
the result there. This lets the allocator keep a live operand in its
nonvolatile long register across the call.

The linked C regression exercises `.dvi4`, `.dvu4`, `.rmi4` and `.rmu4`
in avr8js. It checks signed truncation toward zero, the dividend sign of
the remainder, signed minimum values, and the full unsigned width. The
AVR runtime uses the 16-bit helper convention for zero divisors.
An unsigned zero divisor produces an all-ones quotient and the original
dividend as remainder. Signed division applies the dividend sign to
that quotient. The signed minimum divided by minus one wraps at the
helper width and has a zero remainder.

The zero-divisor and `INT32_MIN / -1` cases are undefined in C. The table
in `mach/avr/tests/rawdivrem.py` generates 22 direct stack ABI cases for
`.dvi4`, `.dvu4`, `.rmi4` and `.rmu4`. Each case pushes the right operand
high byte first, then the left, following mcg's LONGCALL convention. It
pops all four result bytes and checks the stack pointer and each byte.
On failure it restores the entry stack pointer and reports
`0x0100 + case` for a result mismatch or `0x0200 + case` for a stack mismatch.

The 2870-byte image returned 42 in avr8js and simavr. Changing the first
expected result produced exit 257 in both emulators. Leaving one extra
byte on the stack produced exit 513 in both emulators. The suite runs
simavr when the host compiler, pkg-config, libsimavr and libelf are available.

The complete helper object assembles to 756 bytes of text.

## 14. M4 (in progress): the Intel HEX writer

`util/amisc/aihexlod` converts an absolute ack.out into Intel HEX: 16-byte
type-00 records, the two's-complement checksum and the `:00000001FF` end
record, refusing anything that would leave the 32 KiB flash window.

    $ .obj/nat/mach/avr/+as/as -o /tmp/d.o tests/mach-avr/data.s
    $ .obj/nat/util/led/+led/led -b0:0x0 -b1:0x100 -o /tmp/d.out /tmp/d.o
    $ .obj/nat/staging/bin/aihexlod -o /tmp/a.hex /tmp/d.out
    aihexlod: warning: section not flash at 0x100 is not flash; left out of the HEX file
    $ tr -d '\r' < /tmp/g.hex | diff - /tmp/a.hex   # /tmp/g.hex: avr-objcopy -O ihex
    (identical)

Three facts cost time here:

* **`struct outname` is wider than its on-disk form.**  Its union holds a
  `char*`, so on a 64-bit host `sizeof(struct outname)` > `SZ_NAME` (12) and
  reading the name table straight into it reads garbage.  aihexlod uses its
  own 12-byte `struct diskname` (offset/type/desc/value).
* **`on_foff` is a file offset, not an index into the string area** (ashow
  subtracts `OFF_CHAR` before using it).
* **A linked ack.out has no section *names*.**  led's
  `generate_section_names()` writes them with a zero name offset, so the HEX
  writer cannot tell `.text` from `.data` by name; it uses the section base
  instead (code at 0 is flash, `.data`/`.bss` at 0x100 is SRAM).
* avr-objcopy writes CRLF line endings; the comparison strips `\r`.

Still missing for M4: `plat/atmega328p` as an ACK-build platform (a `descr`,
`build.py`, `libsys` console on USART0 and `exit`, and a linked C library;
main currently carries the startup/UART and circuit probe fixtures only), the
avr8js platform runner for the C program set (42, 48, fib, arrays, structs,
switch, printf). The linked setjmp/longjmp fixture now assembles, links and
returns 42 in avr8js (`mach/avr/tests/run.sh`, section 15). The C route now
code-generates every non-float libc object (152 of
181; the 29 remaining are float/double), including `doprnt`, `termcap`,
`fwrite`, `setjmp`, `mktime` and `gmtime`. Driver and platform integration is still open.

## 15. M3 follow-up: `.bls4` and the linked setjmp/longjmp image

`mcg` turns both `blm` and `bls` into `call .bls4`
(`mach/proto/mcg/treebuilder.c`, `op_blm`/`op_bls`). For `blm` the length
word is pushed on top of the destination and source addresses, so at helper
entry the EM22 stack holds length at SP+3, destination at SP+5 and source
at SP+7 (SP+0 is the free byte below the return address, SP+1/SP+2 the
address `call` pushed). `.bls4` copies `len` bytes forward from source to
destination, moves the return address up six bytes and returns, dropping
all three operands. It handles odd lengths because `blm` lengths are byte
counts (the setjmp descriptor is 6 bytes; a struct copy can be any size).

Reproducing the failure before the helper existed: the ACK assembler needs
`-u` so its unresolved helper call stays external.  The stub, the C fixture,
`setjmp.e`'s compiled assembly, an old `libem.s` (no `.bls4`) and the trap
object were assembled that way, then linked with:

    $ .obj/nat/util/led/+led/led -a0:2 -a1:2 -a2:2 -a3:8 \
          -b0:0 -b2:0x100 -b3:0x100 -o no-bls4.out stub.o setjmp-test.a.o \
          setjmp-lib.a.o old-libem.o trap.o
    Undefined:
            .bls4
    (exit 1)
    $ .obj/nat/staging/bin/anm no-bls4.out | grep bls4
           0  U  E .bls4

After adding `.bls4` to `mach/avr/libem/libem.s`:

    $ .obj/nat/mach/avr/+as/as -u -o /tmp/libem.o mach/avr/libem/libem.s
    $ .obj/nat/staging/bin/asize /tmp/libem.o
    608+0+0+0 = 608 = 0x260

The end-to-end regression in `mach/avr/tests/run.sh` compiles
`mach/avr/tests/setjmp.c` with `ack -mem22 -c`, runs `mcg`, assembles all
four objects with ACK's `as -u`, links with `led` at `.text` 0, `.rom`
0x600, `.data` 0x100 and `.bss` 0x100, emits the flat image with
`aout2hex -b 0 -r`, and runs it in avr8js. `mach/avr/tests/setjmp-stub.s`
provides the entry point, `__trap`, and copies the one-word `.rom`
descriptor into SRAM at its data address; loading `.rom` constants is the
separate platform integration task. The linked image is 1232 bytes
(0x4d0) with `.text` 0x4c8, `.rom` 2, `.bss` 6 and returns 42:

    $ OBJ=$PWD/.obj/nat AVR8JS_DIR=$PWD/.obj/avrjs sh mach/avr/tests/run.sh
    PASS: setjmp and live-through long arithmetic compile
    .../sj.hex: 1538 bytes from 0x0
    ACK setjmp: instructions=305 exit=42
    PASS: linked setjmp/longjmp image exits with 42 in avr8js
    ACK mcg: instructions=26 exit=42
    avr-gcc: instructions=8 exit=42
    PASS: both images exit with 42

The assembler/relocation suite was re-run on the same tree:

    $ python3 tests/mach-avr/run-tests.py
    PASS instructions   instructions.s .text: 416 bytes identical to GNU as
    PASS instructions   data.s .text: 44 bytes identical to GNU as
    PASS instructions   data.s .data: 20 bytes identical to GNU as
    PASS link           two modules .text: 54 bytes identical to GNU as
    PASS link           two modules .data: 9 bytes identical to GNU as
    PASS page-carry     byte address 0x0210 and word address 0x0108
    PASS range-asm      refused rjmp 4 KB away: ...
    PASS range-asm7     refused breq 300 bytes away: ...
    PASS range-link     refused: ... outside the 12-bit word range (fatal)

    all checks passed

Platform/driver integration and soft float remain separate tasks.

## 16. Experimental ATmega328P ACK driver prototype

The opt-in prototype in `plat/atmega328p/descr` stages a temporary `ACKDIR`
overlay with the rebuilt AVR `mcg`/`as`, `em_led`, `aout2hex` and EM22
include tree, then runs one driver command for an integer-only C fixture.
The fixture verifies initialized `.data` and zero-initialized `.bss` with
SRAM preset to `0xa5` in both emulators. The replays read the r24:r25 return
word at the linked `avr_terminal` instruction and run for two more UART frame
times before comparing the captured output.

    $ OBJ=/path/to/build AVR8JS_DIR=/path/to/avr8js sh plat/atmega328p/probe-driver.sh
    driver-probe.hex: 382 bytes from 0x0
    driver symbols: probe_word/begdata=0x100 probe_bss=0x108 bss=0x108..0x10a
    ATmega328P driver probe: UART "AVR\n", exit 42, 382 bytes flash,
      checksum 0x0000bb2f, EOF ok, 8 bytes peak stack,
      30084 instructions to terminal (46724 run)
    PASS: avr8js replay refused wrong terminal PC, exit word and UART output
    PASS: avr8js replay refused missing EOF and non-HEX text
    simavr: cycles=55118 exit=42 uart="AVR\n" bytes=4
    PASS: simavr replay refused wrong terminal PC, exit word and UART output

The avr8js replay checks each Intel HEX record checksum, contiguous data
within the 32 KiB flash boundary and the final EOF record. The simavr helper
bounds the image to 32 KiB before loading it and captures bytes from simavr's
UART output IRQ. An installed simavr that fails to compile or replay fails
the probe. Missing compiler, pkg-config, libsimavr or libelf skips the simavr
check. The target matrix runs the probe in the `atmega328p-driver-probe` row.

The full runtime suite used a new temporary `WORK` directory with the rebuilt
SDK.  `mach/avr/tests/run.sh` passed: setjmp 1538 bytes, instructions=305,
exit=42; divrem 3340 bytes, instructions=16522, exit=42; ACK mcg 26/42 and
avr-gcc 8/42.  `tests/mach-avr/run-tests.py` reported all checks passed.  The
existing startup, console and frontend probes also passed: startup smoke 165
bytes and 9.9964 ms, console BASIC 326 bytes (32 B SRAM, 10 B stack), console
Pascal 350 bytes (46 B SRAM, 14 B stack), and both frontend objects assembled.

Exact limitations: the descriptor is not installed by default and there is no
`plat/atmega328p/build.py`; no full libc/stdio/scanf, float/soft-float,
ATmega2560 map or stack guard; `.rom` constants still need a flash/LPM or
startup-copy scheme, so the fixture uses character immediates only; C main is
called directly without `__m_a_i_n`, argc/argv or `exit()`/atexit handling.
The prototype keeps the platform opt-in and leaves the older division-test
commit out of this branch.

## 17. SDK boundary audit on Linux, 22 December 2026

Source: main `e45a97f74a07f43b4d5ae85f33072e2713e25ecb`, tree
`a23db144ab7594e47664795d3e1c57c21474b08f`. This revision contains ACK #498
and #499.

| Tool | Version |
| --- | --- |
| Host | Ubuntu 24.04.5 x86-64, Linux 6.8.0-155 |
| Build | gcc 13.3.0, GNU Make 4.3, ninja 1.11.1, Lua 5.3.6, Python 3.12.3, bison 3.8.2, flex 2.6.4 |
| Oracles | node 24.22.1, avr8js 0.21.1, avr-gcc 7.3.0, avr-as 2.26.20160125 |
| simavr | 1.6+dfsg-3build2 with `libsimavr-dev`; `libelf-dev` is missing |

### Build and matrix

    $ sed 's/^PLATS = all$/PLATS = em22/' Makefile > $S/Makefile.em22
    $ make -f $S/Makefile.em22 OBJ=.obj PREFIX=$PWD/.obj/staging \
        NINJA='ninja -j3' +common plat/em22/+all mach/avr/+as mach/avr/+mcg
    $ ln -s ../../avrjs .obj/avrjs
    $ python3 scripts/target-matrix.py --platform atmega328p \
        --platform atmega328p-driver-probe

`OBJ` must be a relative path when bubblewrap is installed. An absolute path
fails with `bwrap: Can't find source path`.

| Check | Result |
| --- | --- |
| `atmega328p` in avr8js | PASS: setjmp 305 instructions, divrem 16522, raw divrem 15313, `mcg` 26, all exit 42 |
| `atmega328p-driver-probe` in avr8js | PASS: `AVR\n`, exit 42, 382 bytes, checksum 0xbb2f, 8 bytes of stack |
| simavr inside both rows | SKIP: `pkg-config --exists simavr libelf` fails without `libelf.pc` |
| simavr harnesses built by hand | PASS: driver image 55118 cycles, raw divrem 17451 cycles, both exit 42 |
| `tests/mach-avr/run-tests.py` | PASS: all checks; it expects the build under `.obj/nat` |
| Startup control: `st X+, r1` in the `.data` copy | refused, `main` returned 1 |
| ABI control: `ldd r24, Z+4` in `avr_putc` | refused, UART was four NUL bytes |

The simavr harnesses only need the runtime library:

    $ cc -std=c99 -Wall -Wextra -Werror plat/atmega328p/simavr-hex.c \
        -I/usr/include/simavr -lsimavr -l:libelf.so.1 -o simavr-hex

### What an installed platform needs

| Part | State |
| --- | --- |
| Descriptor | `plat/atmega328p/descr` names the installed `as` and `mcg` paths. It links `libem.a` and probe objects, with no `c-ansi.o`, `libsys.a`, `libc.a`, `libend.a` or `-l` mapping. |
| Build | There is no `plat/atmega328p/build.py` or `include/`, which every `ackcfile` depends on, and no `mach/avr/libem/build.py` or `mach/avr/libend/`. A new `plat/*/build.py` joins `PLATS = all` and the release staging tree. `build.py` removes `osxarm64` from that set, and AVR needs the same treatment. |
| CRT | `boot.s` calls `main`. `head_ac.e` compiles to 112 bytes and needs `argc`, `argv` and `envp` on the stack, plus `main`, `exit`, `environ`, `_end` and `.ignmask`. |
| libsys | `driver-runtime.s` has `avr_putc` and `__trap`. `exit.c` needs `_exit`; stdio also needs `write` and the other file calls. |
| libend | `probe-begin.s` and `probe-end.s` define the section markers. `_end`, `_edata` and `_etext` are missing. |
| libc | `libcc.ansi+all_<plat>` includes the math files, which `mcg` cannot compile, so AVR needs its own source list. The string files, `abs`, `atoi`, `strtol`, `exit`, `atexit`, `puts` and `malloc` compile and assemble. |

Two code generation limits stop other libc files. Neither came from #498
or #499.

* `long f(long a) { return -a; }` does not assemble. `NEG.L` emits `sbci` on
  r2-r5, which accepts only r16-r31. `doprnt.c` stops here.
* `extern int x[]; ... x[1]` does not assemble. The assembler refuses
  `hi8(x+2)` for an external symbol because the relocation would lose the low
  byte of the addend. `flushbuf.c` stops here. It affects a constant offset
  into any object defined in another module.

### Flash constants

The C front end puts string literals and switch descriptors in `.rom` and
`const` objects in `.data`. `led` places `.rom` behind `.text` in flash, but
`mcg` loads every pointer with `ld` or `lds`, which read SRAM. A C pointer
does not record its address space, so using LPM for literals would break
functions that accept both literals and buffers.

The fixture for the first slice, `rom-literal.c`:

```c
extern void avr_putc(int c);

static const char *literal = "ROM\n";
static const int table[2] = { 0x1234, -2 };

int main(void)
{
    volatile int index = 0;
    const char *s = literal;

    if (table[index] != 0x1234)
        return 1;
    if (s[index] != 'R')
        return 2;
    for (; index < 4; index++)
        avr_putc(s[index]);
    return 42;
}
```

The prototype column filters the `mcg` output with
`sed '5,$s/^\.sect \.rom$/.sect .data/'`. Lines 1 to 4 keep the section
order that `led` relies on.

| | Current layout | Prototype |
| --- | --- | --- |
| avr8js | exit 2, no UART | exit 42, `ROM\n`, 30214 instructions, 16 bytes of stack |
| simavr | exit 2, no UART | exit 42, `ROM\n`, 55284 cycles |
| Flash | 406 B | 406 B |
| `.rom` / `.data` | 6 B / 6 B | 0 B / 12 B |

The existing boot copy handles the moved bytes, so `boot.s`, `led` and
`aout2hex` stay as they are. The change belongs in `section_to_str` in
`mach/proto/mcg/data.c`, behind a hook that only AVR sets. Each literal then
costs its size in SRAM. `errlist.c` alone would take 666 of the 2048 bytes,
so the bounded libc should leave it out.

## 18. Constants in data space, 22 December 2026

The `CONSTANTS_IN_DATA` option in `mach/avr/mcg/table` makes
`mach/proto/mcg/data.c` place read-only data in `.data`. `boot.s`, `led` and
`aout2hex` are unchanged. Two consumers had relied on flash constants:

* `_prstr` in `console-probe-runtime.s` read the BASIC string descriptor with
  `lpm`. It now uses `ld`.
* `setjmp-stub.s` copied the setjmp descriptor from a fixed `.rom` address.
  It now copies `.data` in the same way as `boot.s`.

CrispLib `f25dda7` uses `lpm` only on hand-written `.rom` tables, which stay in
flash, and in `ack-read-char.s`, which handles SRAM and flash addresses.

| Check | Before | After |
| --- | --- | --- |
| `rom-literal.c` in avr8js and simavr | exit 2 | `ROM\n`, exit 42, 406 bytes |
| `driver-probe.c` | 382 bytes, checksum 0xbb2f | the same |
| Linked setjmp | 305 instructions, 1538 bytes | 310 instructions, 1380 bytes |
| Console BASIC / Pascal static SRAM | 32 / 46 bytes | 48 / 62 bytes |
| L293D BASIC / Pascal static SRAM | 60 / 54 bytes | 124 / 174 bytes |
| EM22 libc modules that `mcg` compiles | 152 of 181 | 152 of 181, only section and alignment lines differ |
| Thumb output for the same 181 modules | | identical |

The two simavr runs used the harness built by hand in section 17.

`mcg` turns a switch into compares but still emits its descriptor, which
nothing reads. A switch with four cases wastes 14 bytes, now in SRAM:

```c
int f(int n) { switch (n) { case 1: return 10; case 2: return 20;
               case 3: return 30; case 4: return 41; } return 0; }
```

## 19. Cross-module offsets and long negation, 22 December 2026

This closes the two code generation limits listed in section 17.

* **Offsets.** `lds` and `sts` hold a full address, so `int` and `char`
  accesses use `lds x+2` directly. Other accesses load the label into Z and
  then add the offset with `subi`/`sbci`, because an `hi8` relocation has no
  room for the low byte of an addend. The assembler still refuses that form.
* **Negation.** `NEG.L` complements the value and subtracts 0xffffffff, with
  0xff in scratch r30, because r2-r9 take no immediates.

`modules.c` and `modules-data.c` in `mach/avr/tests` are compiled separately
and linked. `longs[63]` starts 252 bytes into an array at 0x106, so its
address needs a carry.

| Check | Result |
| --- | --- |
| Code generator before the change | `modules.ack.s` does not assemble |
| After the change in avr8js | exit 42, 3984 instructions, 3956 bytes |
| After the change in simavr, run by hand | exit 42, 5981 cycles |
| Carry removed from the generated code | exit 7 |
| EM22 libc modules that assemble | 141 of 152 before, 151 of 152 after |

`sleep.c` still fails at `.extern sleep`. `platform_label` for AVR returns C
names unchanged, so a name that is also an instruction, a register or an
operator such as `lo8` is a syntax error. `add`, `swap`, `push`, `call` and
`r1` all fail this way.

## 20. Prefix for C names, 22 December 2026

`platform_label` in `mach/avr/mcg/platform.c` now returns `_name` for C,
Pascal and BASIC names. Names that start with a dot are unchanged. Assembly
code follows these rules:

* A routine that C calls is defined as `_name`, and a C function is called as
  `_name`. A C name that already starts with `_` gets a second one, so BASIC's
  `_prstr` is `__prstr`.
* The boot console routine takes its byte in r24. It is now `.avr_putc`,
  because `_avr_putc` is the assembly name of the C function `avr_putc`.
* The reset label is `avr_start`, because `_start` is the assembly name of a
  C function called `start`.
* `avr_probe_init`, `avr_terminal`, `endrom` and the other section markers are
  used only by assembly and tools, and keep their names.

### CrispLib edits

The [patch](doc/audit/2026-12-22/crisplib-avr-prefix.patch) applies to CrispLib
`f25dda7`. CrispLib and ACK have to change together. `bmp280`, `gpio` and
`oled-text` stop with undefined symbols when only ACK is updated.

| File | Edit |
| --- | --- |
| `examples/circuit/atmega328p/ack-bmp280-entry.s` | `crisp_bmp280_decode` gets `_` |
| `examples/circuit/atmega328p/ack-console-capture.s` | `crisp_atmega328p_console_put` gets `_`; `_avr_putc` and `_avr_uart_putc` become `.avr_putc` and `.avr_uart_putc` |
| `examples/circuit/atmega328p/ack-gpio-phase.s` | `clstep` gets `_` |
| `examples/circuit/atmega328p/ack-i2c-runtime.s` | `i2cok`, `i2cheld`, `i2cerror` and `crisp_atmega328p_circuit_init` get `_`; `_avr_uart_putc` becomes `.avr_uart_putc` |
| `examples/circuit/atmega328p/ack-read-char.s` | `ack_avr_read_char` gets `_` |
| `examples/circuit/atmega328p/ack-snapshot-runtime.s` | `sensorreport` and `crisp_atmega328p_circuit_init` get `_`; `_avr_putc` becomes `.avr_putc` |
| `tools/build-atmega328p-ack-circuit.sh` | `liveok` gets `_`; both `sed` commands match `[.]avr_putc` and write `.avr_uart_putc` |
| `tools/emit-oled-font.py` | `crisp_avr_glyph_row` gets `_` in the AVR output only |

### Checks

| Check | Result |
| --- | --- |
| `names.c` with the previous code generator | does not assemble |
| `names.c` | exit 42 in avr8js, 505 instructions, and in simavr, 767 cycles |
| CrispLib examples before and after the rename | 51 of 51 build; 93 of 102 images are identical and 9 differ only in a temporary source path |
| L293D images before and after | BASIC is identical, Pascal differs only in the source path |
| EM22 libc modules that assemble | 152 of 152 |

These images show the cost of section 18. 90 of the 102 also build with the
original code generator, and their mean static SRAM rose from 200 to 367
bytes. The largest is the Pascal `sh1106-text` image, which went from 1190 to
1390 bytes and leaves 658 for the stack.

## 21. Switch descriptors, 22 December 2026

`mcg` turns `csa` and `csb` into compares, so nothing reads their descriptors.
The table option `DROP_SWITCH_DESCRIPTORS` holds labelled constants back until
all code is generated, and leaves out a descriptor that no code, data word or
other module names. Only AVR sets it.

| Check | Result |
| --- | --- |
| `mach/avr/tests/switch.c` with the previous code generator | descriptors emitted, test fails |
| `mach/avr/tests/switch.c` | no initialized data, exit 42 in avr8js and simavr |
| Mean static SRAM of the 90 CrispLib images in section 20 | 367 to 271 bytes |
| Pascal `sh1106-text` | 1390 to 1358 bytes |
| Thumb `mcg` output for 181 libc modules | identical |

## 22. Installed C platform, 22 December 2026

`make plat/atmega328p/+all` installs the platform. `OPT_IN_PLATS` in
`build.py` keeps it out of `+compiler` and `+all`, and so out of releases.

| Part | Contents |
| --- | --- |
| `boot.o` | `boot.s` with the section start markers, calling `__m_a_i_n` instead of `_main` |
| `c-ansi.o` | `head_avr.s`: `exit(main(0, NULL, NULL))` |
| `libsys.a` | `write` to UART0 for descriptors 1 and 2, `avr_putc`, `_exit`, `errno`, trap stop |
| `libem.a`, `libend.a` | `libem.s` as one member; end-of-section markers |
| `libc.a` | the 79 members built from `BOUNDED_LIBC` in `lang/cem/libcc.ansi/build.py` |

`_exit` stops at `avr_terminal` with the status in r24:r25. A trap stops at a
different address. The libc has ctype, string, integer stdlib, `qsort`,
`setjmp`, `atexit` and `printf` without floating point. It has no heap, input,
files, time, signals, `assert`, `abort` or floating point. A program that uses
one of these fails to link.

### longjmp

`setjmp` saves the address of the caller's top stack byte. The AVR's SP points
one byte below that, and `gto` loaded the address into SP unchanged. `gto`
also passed a byte address to `ijmp`, which takes a word address.
`mach/avr/tests/setjmp.c` still returned 42, because the wrong address
happened to work. The table now converts both. `stackptr.c` never returned
with the old code generator and returns 42 now.

`r1` is scratch in ACK's AVR code, and `mul` leaves a value there. The replay
used to require zero in `r1` at the end of a program. It now checks `r1` at
the first call from `boot.s`.

### Measurements

avr8js 0.21.1, with the SDK extracted in a new directory. simavr 1.6 gave the
same output and status when run by hand.

| Program | UART | Exit | Flash | Static SRAM | Peak stack |
| --- | --- | ---: | ---: | ---: | ---: |
| `minimal.c` | none | 42 | 408 B | 4 B | 20 B |
| `exit.c`: `longjmp`, then `exit` | `exit` | 9 | 2166 B | 36 B | 50 B |
| `console.c`: `printf`, `qsort`, `atexit` | three exact lines | 42 | 17227 B | 470 B | 502 B |

All 79 libc members link in one image with no undefined symbol. A program that
calls `malloc` stops with an undefined symbol.

### Circuit replays

Images built with this code generator and the patched CrispLib `f25dda7` ran
on the simulated Uno and Nano circuits of the CrispWright gallery `e870986fb`.
Each verifier first passed with the images that the gallery publishes.

| Circuit | BASIC | Pascal |
| --- | --- | --- |
| L293D motor | pass | pass |
| DS1307, MCP23017, DS1621, ADXL345, SHT3x | pass | pass |
| `spi-sensors`, `sensor-snapshots`, `gpio-peripherals` | larger than flash | pass |

The three BASIC images are 33,456 to 36,248 bytes, and the chip has 32,768. In
all, 21 of the 102 CrispLib images are too large, and their build does not
report it. ACK is not the cause: where the generator from main `e45a97f74`
builds them, they are the same size or up to 180 bytes larger. With it the
`gpio-peripherals` BASIC image grew from 26,482 bytes at CrispLib `f53f707` to
33,636 at `6426f56`. The BASIC images of all three pass on both boards when
they are built with this code generator and CrispLib `b306bb0`.

## 23. Code size, 22 December 2026

A program with `printf` and `qsort` took 17,227 bytes of flash and takes
6,179 now. The 102 CrispLib images take 31% of what they did.

### Measurements

`Before` is `b038e03`. The CrispLib images are `f25dda7` with the prefix patch:
51 examples in BASIC and Pascal. Section 22 has the UART output, which is the
same.

| Program | Flash before | Flash now | Peak stack before | Peak stack now |
| --- | ---: | ---: | ---: | ---: |
| `minimal.c` | 408 B | 280 B | 20 B | 18 B |
| `exit.c` | 2166 B | 760 B | 50 B | 42 B |
| `console.c` | 17227 B | 6179 B | 502 B | 144 B |

| CrispLib images | Before | Without sharing | Now |
| --- | ---: | ---: | ---: |
| Total | 2,724,962 B | 992,160 B | 833,200 B |
| Median | 27,739 B | 9,837 B | 8,390 B |
| Largest | 40,273 B | 14,785 B | 12,105 B |
| Over 32,768 B, the flash | 21 | 0 | 0 |
| Over 32,256 B, with a 512-byte boot loader | 22 | 0 | 0 |
| Over 30,720 B, with a 2 KB boot loader | 27 | 0 | 0 |
| `spi-sensors` BASIC | 36,248 B | 13,286 B | 9,522 B |
| `sensor-snapshots` BASIC | 35,176 B | 12,820 B | 8,956 B |
| `gpio-peripherals` BASIC | 33,456 B | 12,122 B | 10,114 B |

[The full table](doc/audit/2026-12-22/avr-code-size.tsv) has every image.
Static SRAM did not change in the three SDK programs.

The code is also faster. `console.c` needs 58,164 cycles instead of 80,666
when the UART never makes it wait. Over 55 generated C programs the old code
took 4.0 times as many cycles (geometric mean; the smallest ratio is 1.65).

### Design

The table used to print AVR instructions one operation at a time, and nothing
looked at them again. It now prints operations such as `ld2 r16, fp, -4`,
listed at the top of `mach/avr/mcg/expand.c`. When the whole module has been
read, these stages turn them into instructions:

| File | Work |
| --- | --- |
| `expand.c` | reads the text into instructions on single bytes, and a flow graph |
| `simplify.c` | value numbering, dead code, renaming to avoid moves, frame bytes kept in registers or sharing a place |
| `lower.c` | frame or no frame, argument area, addresses in Z, compares |
| `outline.c` | one copy of sequences that the module repeats |
| `layout.c` | equal block ends, block order, branch sizes, output |

`lower.c` tries each procedure without a frame, with a frame and stored
arguments, and with a frame and pushed arguments, and keeps the smallest. In a
frame, Y is the hardware SP, so every offset is positive and `ldd` and `std`
reach 63 bytes. A procedure that `gto` can enter keeps Y at the EM frame base.

Branches are sized within the module. Calls and jumps to other modules stay
4 bytes, because the linker does not relax them.

A shared sequence never touches SP, and may contain a call only as its last
instruction, which becomes a jump. The procedure then finds its arguments at
the usual place.

The register interface of `libem` changed; `libem.s` describes it. The file
still assembles as a whole, which CrispLib relies on. `libem.a` has a member
for each `! member` line.

The shared `mcg` has three new options that only the AVR table sets:
`WORD_SHIFT_COUNT`, `PLATFORM_EMITS_CODE` and `PLATFORM_PARALLEL_MOVES`. For
360 C files at word size 4 the Thumb output is the same as before. The other
`mcg` targets were not compared.

### Errors found on the way

* A shift of a long took its count as four bytes from the stack, where EM has
  a word. `shifts.c` returned 99 with the old code generator.
* A `switch` in code that is never reached left a descriptor with labels that
  did not exist, so the module did not assemble.

* An `int` read through a pointer could take its second byte from the wrong
  address. A load through a pointer keeps its base in `Z`, or else uses `Z` as
  scratch. The simplifier gave the first load another base while the second
  still needed `Z`. This was in the first version of the optimising stage; the
  random programs of that time had no pointers to structures. `pointers.c`
  returns 1 without the correction.
* A statement that only reads a volatile object, such as `SPSR;`, produced no
  load. Three places dropped it: the C front end for `*p;` and `(void)v;`, the
  peephole optimiser for a word, and the shared tree builder for any size. The
  front end now marks the access with `nop` before it removes the value, and
  the tree builder keeps a load with that mark. `reads.c` has the cases.

A review of the new code found more. `addresses.c` has the cases:

* New with the size work: the result of a load overlapping its own address
  register lost the high byte (`int *p = &x; return *p;`); an array of which
  only the end address is taken was packed; an address below the locals was
  moved like a spill; and a store to `p[65535u]` did not reach a later `p[-1]`.
* Older, in the shared mcg: a pointer initialiser such as `int *pa = arr + 2;`
  lost the offset, and in a function without a result on one path the arguments
  of a last call were taken for that result.
* Older, for AVR: `TCNT1 = v` wrote the low byte first. A numeric address and
  one in a pointer variable now take the high byte first.
* A volatile local could live in a register, and reads of it whose value is not
  used were dropped. The C front end now gives no register message for it, on
  every target, and the simplifier keeps the reads. `volatile.c` has both.
* Older, for every target with `ego`: `ra` aborted in `common_dom` on some
  programs at `-O4`. A block that cannot be reached, such as a statement before
  the first `case` of a `switch`, has no dominator. `unreachable.c` has a case.

### Checks

avr8js 0.21.1 ran everything, and simavr 1.6 the images that have a check for
it. The rows
`atmega328p`, `atmega328p-driver-probe` and `atmega328p-sdk` pass. New fixtures
in `mach/avr/tests` cover offsets around 63, arguments and results of many
sizes, locals across a `longjmp`, branches around 128 bytes and 4 KB, and
volatile stores. Each fixture except `landing.c` failed with a code generator
that was broken on purpose at that point.

Random C programs were compiled with avr-gcc and with ACK, and their output
compared. The final code generator agreed on all of more than 1,300 programs.
In a few, avr-gcc at `-O1` and `-O0` disagreed with each other, and ACK agreed
with `-O0`. The programs have no function pointers, variable arguments,
recursion or `setjmp`; the fixtures have those. After the pointer error, 200
programs that reach structures through plain and volatile pointers agreed with
avr-gcc; 23 of 34 such programs differed before.

Three more independent emulators ran 79 random programs, and agreed with
avr8js and avr-gcc on all of them. They also found the same 7 of 10 pointer
programs wrong that avr8js did with the compiler before the correction.

* [AVRemu](https://github.com/MuellerA/AVRemu) (MIT) prints each I/O access.
  It drops the last byte of an image with an odd length; pad the image.
* [Litz](https://github.com/Litz-Sim/litz) (Apache-2.0) 0.17.0, from the npm
  package `@litz-sim/litz`. Its serial output is text: bytes that are not UTF-8
  are replaced, so these were not compared.
* [fastavr](https://github.com/squell/fastavr) (GPL-2.0), an x86 assembly core.
  It has to be assembled for the ATmega328P, and its own `tester` needs a
  32-bit C library.

QEMU 8.2.2 (`qemu-system-avr -M uno`) runs the three SDK programs, but it is
not usable as a check of larger programs: it can stop for ever at, or take the
wrong side of, a skip such as `sbrs` directly after a call returns, where the
others go on.
