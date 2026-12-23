# AVR (ATmega328P: Arduino Nano/Uno) feasibility for ACK

Status: research note, 6 December 2026, for `T-AVR` in `PLAN.md` P3. Everything
under "measured on this Mac" was actually run; the commands and their real
output are quoted in [NOTES-AVR.md](../NOTES-AVR.md). This note records facts
only: no board is claimed and no user-visible ACK target exists yet.

## 1. Summary

* The ATmega328P is a natural EM22 target: 16-bit int and 16-bit pointers,
  32 KiB flash, 2 KiB SRAM. `mcg` fits (the table needs one RESTRICTION:
  one EM word is 16 bits, so an integer register is an AVR *pair*).
* Tooling is already installed on this Mac: avr-gcc 9.5.0 (with avr-as,
  avr-ld, avr-objdump, avr-objcopy from GNU Binutils 2.47), simavr, avrdude.
  `avr8js` 0.21.1 is on npm and executes ACK-shaped AVR code with a UART
  model (measured, §9).
* The hard part is the same as on Thumb: `mach/avr/as` does not exist. The
  instruction encoding is variable-length and immediate/register dependent.
* The second hard part is the runtime: no divide, no 32-bit arithmetic, no
  FPU, and only 2 KiB of RAM where the stack, globals and every buffer live.

## 2. The AVR core as seen from the assembler

Measured with GNU avr-as 2.47 (`avr-as -mmcu=atmega328p`) and the avr-libc
device header `avr/iom328p.h` from Homebrew AVR GCC 9.5.0:

| Fact | Value |
| --- | --- |
| general registers | r0-r31, 8-bit |
| pointer registers | X = r26:r27, Y = r28:r29, Z = r30:r31 (16-bit, data space) |
| memory | Harvard: code in flash (32 KiB = 0x0000-0x3FFF *words*), data in SRAM 0x0100-0x08FF (2 KiB), EEPROM 0x000-0x3FF (1 KiB) |
| stack pointer | SPL 0x3D, SPH 0x3E in I/O space (0x5D/0x5E in data space), grows down from RAMEND |
| status | SREG at I/O 0x3F; C, Z, N, V, S, H, T, I bits |
| multiply | `MUL Rd, Rr` = 8x8 -> 16 bits in r1:r0; 16-bit product = 3 MULs (measured, §4) |
| divide | **none**; avr-gcc calls `__divmodhi4` (16-bit) |
| 32-bit | no 32-bit instructions; avr-gcc calls `__mulsi3` and friends |
| float | no FPU; avr-gcc calls `__addsf3` (soft float) |
| immediate | LDI 8-bit only (16-bit constants are two LDIs with `lo8()`/`hi8()`) |
| load/store | LDD/STD `Y+q` with unsigned 6-bit q (0..63), X/Y/Z indexed and post-inc/dec, `LPM` reads flash |
| branches | `RJMP`/`RCALL` 12-bit signed *word* offset (+-2046 words), `JMP`/`CALL` 22-bit word address |
| USART0 | UDR0 at 0xC6 (memory-mapped), UCSR0A/B/C at 0xC0/0xC1/0xC2, UBRR0L/H at 0xC4/0xC5 |
| reset | PC = 0, execution starts at the first instruction; no vector table needed for a bare test |

Consequences for a backend: X/Y/Z are the only 16-bit pointer registers, so
the frame pointer is Y and Z is the natural scratch for pointer arithmetic;
every 16-bit value occupies two 8-bit registers, so "one EM word" is a pair.

## 3. Data model: EM22

`plat/em22/descr` declares `var w=2 var p=2 var s=2 var l=4 var f=4 var d=8
var x=8`. On the ATmega328P `int` and pointers are 16 bits, `long` 32 bits,
`double` 8 bytes — the same shape, so EM22 is the right model and
`lang/cem/libcc.ansi/+lib_em22` (already built for the 6502 and em22 targets)
is the library to reuse. This matches the P3 table entry, which already says
"EM22 model".

Pointers are byte addresses in the data space (0x0000-0x08FF), so a 16-bit
EM22 pointer is sufficient and needs no segment register. Flash addresses are
*word* addresses in the core's PC space: the same numeric address means a
different object in code and in data, which is what the `pm()` relocation
conversions exist for (§6).

## 4. avr-gcc's calling convention (the one to follow)

From `avr-gcc -mmcu=atmega328p -Os -S` on a probe file (quoted in
NOTES-AVR.md):

* return values: 8-bit in r24, 16-bit in r24:r25 (r24 = low byte), 32-bit in
  r22:r25 (r22 = lowest);
* arguments: r25:r24, then r23:r22, then r21:r20, ... (descending pairs);
* r1 is `__zero_reg__` and must be 0 except between a `MUL` and the following
  `clr r1`; r0 is `__tmp_reg__` and is call-used scratch;
* call-used: r18-r27, r30, r31 (and r0, r1); call-saved: r2-r17, r28, r29;
* frame: a static frame at Y. Prologue is `push r28; push r29; in r28,SPL;
  in r29,SPH; sbiw r28,<size>; in r0,SREG; cli; out SPH,r29; out SREG,r0;
  out SPL,r28`. Locals at positive `Y+q` (measured: `std Y+5,r18`), params
  above the frame. The two-store SP update with interrupts masked is the
  idiom to copy.
* multiplication: `mul` three times for 16x16 (measured in `mul16`);
* shifts: LSL/LSR/ASR/ROL/ROR are one-bit or one-byte instructions only, so a
  shift by a variable count is a loop (or a helper), and 32-bit shifts are
  combinations of 8-bit shifts across the four bytes;
* divide/32-bit/float have no instructions at all: each one is a helper call
  into `mach/avr/libem`, the same pattern the mips and powerpc tables use.

The skeleton deliberately does not implement all of this yet; §10 lists what
a first useful ACK program needs and §11 the order of work.

## 5. mcg and EM22: one EM word is one register pair

`mcg` sizes a register class by EM word: an `int` register is one word. On
AVR one word is 16 bits, i.e. two physical registers, so every int-class
hreg is declared with two names:

    r18 named("r18", "r19") int volatile;

and the table emits `%out.0`/`%out.1` (low/high byte). `platform_move` moves
both halves, and `PUSH.I`/`POP.I` push/pop two bytes. This is the same shape
as the powerpc/mips two-word `long` registers, just applied to `int`; the
spill slot size is `EM_wordsize` = 2 bytes, which matches.

## 6. Relocations the AVR needs

Measured with `avr-objdump -dr` on a probe that uses every form:

| source | relocation | meaning |
| --- | --- | --- |
| `rjmp lbl` / `rcall lbl` | `R_AVR_13_PCREL` | 12-bit signed displacement in *words* from PC+2, split S/k11..k0 in the two halfwords |
| `jmp lbl` / `call lbl` | `R_AVR_CALL` | 22-bit absolute *word* address, k21..k17 in the opcode's k field, k16..k0 in the next word |
| `ldi r24, lo8(lbl)` | `R_AVR_LO8_LDI` | bits 7..0 of the byte address |
| `ldi r25, hi8(lbl)` | `R_AVR_HI8_LDI` | bits 15..8 of the byte address |
| `ldi r16, pm_lo8(lbl)` | `R_AVR_LO8_LDI_PM` | bits 7..0 of the *word* address (flash) |
| `ldi r17, pm_hi8(lbl)` | `R_AVR_HI8_LDI_PM` | bits 15..8 of the word address |
| `.word lbl` | `R_AVR_16` | a plain 16-bit data word |

`pm()` (program memory) converts a byte address to the word address the flash
is addressed with; the `_PM` relocations do the shift on the way out. ACK's
`h/out.h` already has `RELO1`, `RELO2`, `RELO2HI`, `RELO8051A`, `RELPC`; the
AVR needs new packing kinds for the LDI lo8/hi8 byte-halves (the same shape
the 6502 PR adds as `RELO1HI`/`RELO1HC`), the 12-bit PC-relative RJMP/RCALL,
and the split 22-bit CALL/JMP. `RELPC` will not serve RJMP because the
encoding is not a contiguous field.

## 7. Constants: flash or copied to SRAM

`mcg` emits `.sect .rom` for constants. On AVR, `.rom` data lives in flash
(SRAM is needed for the stack), so a constant int read by the compiled code
must be fetched with LPM through Z (or copied to SRAM at startup by the
platform). The backend now takes the second route: `CONSTANTS_IN_DATA` in
`mach/avr/mcg/table` puts constants in `.data`, which `boot.s` copies; `.data`/`.bss`/`.text`/`.rom` all
already exist in `mach/proto/mcg/data.c`.

## 8. Output, console, runners

### Output

`.text`/`.data` in an ELF built by GNU ld, then `avr-objcopy -O ihex` — the
Intel HEX format an Arduino/avrdude loader expects (measured: 10-byte data
records, `:00000001FF` EOF). ACK's own path will be
`.o -> em_led -> .out -> aovrlod (new, in util/amisc) -> .hex`, mirroring
`a65lod` from the 6502 PR.

### Console

USART0, memory-mapped: set UBRR0 (0xC4/0xC5), UCSR0C = 0x06 (8N1), set
TXEN0 in UCSR0B (bit 3), then store a byte to UDR0 (0xC6). Verified in
avr8js: two stores produced `AB` (NOTES-AVR.md §9). On the Uno/Nano this is
the USB bridge; on a bare ATmega328P it is PD1/PD0.

### ATmega328P CPU cross-check

The ACK and avr-gcc fixtures use the same startup stub. It writes the
return word to SRAM at `0x0100` and enters a self-jump. avr8js runs the
Intel HEX fixtures and reads that word. The simavr host program checks the
same loop and word in the corresponding ELF, with a bounded run.

Install the AVR tools and simavr before running the cross-check. On the Mac,
use `brew tap osx-cross/avr` and `brew install avr-gcc simavr libelf pkgconf`.
On the Ubuntu 24.04 VPS, use
`sudo apt-get install gcc-avr binutils-avr avr-libc libsimavr-dev libelf-dev pkg-config`.
Use the existing Node installation and install the pinned JavaScript runner
with `npm install --prefix .obj/avrjs --no-audit --no-fund avr8js@0.21.1`.

Run from the ACK checkout with `OBJ` pointing to the targeted AVR build.

```sh
work=$(mktemp -d)
WORK="$work" OBJ="$OBJ" AVR8JS_DIR="$PWD/.obj/avrjs" sh mach/avr/tests/run.sh
cc -std=c99 -Wall -Wextra -Werror mach/avr/tests/simavr-exit.c \
    $(pkg-config --cflags --libs simavr libelf) -o "$work/simavr-exit"
"$work/simavr-exit" "$work/ack.elf"
"$work/simavr-exit" "$work/gcc.elf"
```

On Apple Silicon, avr8js 0.21.1 on Node 26.4.0 and simavr 1.7_1 both read
42 from the ACK and avr-gcc 9.5.0 fixtures.

| Fixture | Flash text | avr8js instructions | simavr cycles |
| --- | ---: | ---: | ---: |
| ACK | 62 B | 26 | 45 |
| avr-gcc control | 22 B | 8 | 17 |

This cross-check covers the 16 MHz ATmega328P CPU and the test stub's
SRAM/exit contract. The [startup and circuit fixtures](../plat/atmega328p/README.md)
cover UART, Timer 1 and selected external devices separately. The Ubuntu
recipe and the ATmega2560 still need execution receipts.

## 9. Comparison with mach/6500 (the other 8-bit EM22 target)

`mach/6500` is revived in PR #193 (cg backend + `plat/eater65c02`); this is
the closest existing target, so what it needed is the checklist for AVR:

| item | 6502 (PR #193) | AVR (this target) |
| --- | --- | --- |
| data model | EM22 (16-bit int/pointer) | EM22 |
| 16-bit values | register pair A(high):X(low) | register pair (low,high), e.g. r18:r19 |
| address formation | zero-page pseudo-registers at `BASE=240`; 16-bit pointers built from two bytes | X/Y/Z are real 16-bit pointer registers, no zero-page window |
| frame addressing | zero-page indirect | `Y+q` 6-bit displacement, so frames > 63 bytes need a scratch pointer (the mips `add_fp_access` pattern) |
| relocations added | `RELO1HI` (11), `RELO1HC` (12): high byte of a 16-bit address, page-aligned and unaligned | needs LDI byte-halves, PM word-address variants, 12-bit PC-relative and 22-bit CALL |
| assembler | was a combined assembler+linker, had to become a RELOCATION assembler | new assembler, grill size of `mach/i51/as` |
| boot/monitor | `libmon/head_em.s` defines the pseudo-registers and `BASE` | `boot.s` sets SP from RAMEND and calls `__m_a_i_n`; vector table only for the real reset |
| console | bit-banged VIA at `$7FF0` | USART0 registers (§8) |
| output | 32 KiB ROM image via `a65lod` | Intel HEX via a new `aovrlod` |
| runtime | 8-bit only, software 16-bit multiply | `MUL` for 8x8; 16-bit multiply is three MULs, divide/32-bit/float are helpers |

Two conclusions: (a) an 8-bit EM22 target does not need a new data model or a
new front end, only a table whose `int`/`long` registers are byte pairs and a
runtime that does 16/32-bit arithmetic byte by byte; (b) the relocation work
is where these targets differ, so `h/out.h`/`util/led/relocate.c` should get
the byte-half and split-field kinds once, shared by 6502 and AVR.

## 10. The skeleton as committed

`mach/avr/` contains a working `mcg` backend for one shape of program:

    mach/avr/build.py        build_mcg(name="mcg", arch="avr")
    mach/avr/mcg/table       int registers r18:r19, r20:r21, r22:r23 and
                             r24:r25 (iret) as byte pairs; PAIR, PUSH, POP,
                             SETRET, CONST, LABEL, BLOCK, ANY, JUMP
    mach/avr/mcg/platform.c  Y-based frame (bottom-of-frame convention so every
                             LDD/STD displacement is 0..63), prologue,
                             epilogue, pair moves, swap, label mangling
    mach/avr/tests/          prog.c, stub.s, avr-run.mjs, run.sh (oracle)

It is built as part of `make all` (the same way `mach/i51+as`/`+be` are listed
in the root `build.py`), so a plain build keeps it compiling.

Feeding it the EM22 of `int main(void){return 6*7;}` produces:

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
    rjmp .anon_bb_0
    .anon_bb_0:
    out 0x3d, r28
    out 0x3e, r29
    pop r29
    pop r28
    ret

and that program, assembled with `avr-gcc -mmcu=atmega328p -nostartfiles
-nostdlib stub.s prog.gas.s` and executed on avr8js, exits with 42 — the same
value as the avr-gcc control build of the same C file (NOTES-AVR.md §7):

    $ sh mach/avr/tests/run.sh
    ACK mcg: instructions=25 exit=42
    avr-gcc: instructions=8 exit=42
    PASS: both images exit with 42

Deliberate limitations: only volatile registers are allocated (so nothing is
saved across calls), no locals, no load/store, no calls, no arithmetic, no
float. `SETRET` accepts only a value already in r24:r25; the allocator puts
the constant there via two `mov`s. The non-constant path, the local-variable
path and the ACK assembler are not implemented.

The frame differs from mips/powerpc on purpose: `LDD`/`STD` take an unsigned
6-bit displacement off Y, so the backend makes Y the *bottom* of the frame
(as avr-gcc does) and reports `fp_to_ab = frame + 4`, `fp_to_sb = saved`,
`fp_to_lb = saved + spills`, every one of them a non-negative offset.
Frames above 63 bytes will need a scratch pointer, the `add_fp_access`
pattern from `mach/mips/mcg/platform.c`.

## 11. Next concrete steps

Four items, in dependency order. Each has a gate that can be checked without
hardware.

### 11.1 `mach/avr/as`: the ACK AVR assembler

Model it on `mach/i51/as` (hand-written `mach0.c`..`mach5.c`, `RELOCATION`,
`THREE_PASS`, no `instructions.dat` table), **not** on `mach/mips/as`: the
MIPS tables are fixed 32-bit patterns, while AVR instructions are 16 bits
with a few 2-word forms (`LDS`/`STS`/`JMP`/`CALL`) and the immediate and
displacement fields depend on the register number (`r16..r31` for `LDI`,
`Y+q`/`Z+q` for `LDD`/`STD`). Three passes are needed because `RJMP` range
depends on the final layout.

Byte order: one convention covers everything — instruction halfwords and
16-bit data are both little-endian, so unlike the 8051 (big-endian operands
in instructions, little-endian data) and unlike EM22's big-endian `.out`,
the AVR assembler defines neither `BYTES_REVERSED` nor `WORDS_REVERSED`.
That also means `asize`/`aelflod`/`em_led` can read an AVR `.out` on the
host, which the EM22 (`em22` plat) objects cannot.

Minimum instruction set for the skeleton plus M3 of TASK-AVR.md, with the
encodings measured from avr-as (NOTES-AVR.md §9): `LDI` (imm 8, r16+),
`MOV`, `MOVW`, `ADD`, `ADC`, `SUB`, `SBC`, `AND`, `OR`, `EOR`, `COM`, `NEG`,
`INC`, `DEC`, `CP`, `CPC`, `CPI`, `SUBI`, `SBCI`, `ANDI`, `ORI`, `PUSH`,
`POP`, `IN`, `OUT`, `LDD`/`STD Y+q|Z+q`, `LD`/`ST Y`, `LDS`/`STS` (32-bit
address), `SBIW`/`ADIW`, `BREQ`/`BRNE`/`BRCS`/`BRCC`/`BRLT`/`BRGE`/`BRPL`/
`BRMI` (7-bit word offset), `RJMP`/`RCALL` (12-bit), `JMP`/`CALL`
(22-bit), `RET`, `RETI`, `NOP`, `CLI`, `SEI`, `SLEEP`, `WDR`, `LPM`.
Pseudo-instructions to support because the table's emit strings use them
(or to spell out in the table instead): `LSL`, `LSR`, `ASR`, `ROL`, `ROR`,
`TST`, `CLR`, `SER`, `SBRC`, `SBRS`, `BST`, `BLD`.

Directives: `.sect .text|.rom|.data|.bss`, `.align`, `.space`, `.ascii`,
`.data1`/`.data2`/`.data4` (little-endian), `.extern`, label definitions,
and the `$`-less `<label> = <label>` alias form the mcg data emitter uses.

**Gate:** assemble `mcg`'s output for the fixtures with ACK's `as` and
byte-compare `.text` with `avr-as`'s result; assemble and link two modules
with `em_led` and run the `stub.s` image in avr8js.

### 11.2 Relocations: `h/out.h`, `util/led/relocate.c`, `ashow`

Five kinds, all packing: the value does not sit in a contiguous aligned
field, so `RELO2`/`RELPC` cannot express them. Numbers: PR #193 claims 11
(`RELO1HI`) and 12 (`RELO1HC`) for the 6502, so AVR should start at 13 to
keep a merged 6502 branch from colliding, or share 11/12 as `RELO1HI` if the
byte-half form is made generic.

| kind | bits | encoding |
| --- | --- | --- |
| `RELOAVR_RJ12` | 12-bit signed *word* displacement | `1100/1101 kkkk kkkk kkkk`, value = target-(pc+2), `>>1` |
| `RELOAVR_CALL` | 22-bit absolute *word* address | bits 21..17 in word0 bits 8..4, bits 16..0 in word1 |
| `RELOAVR_LDI_LO` / `_HI` | low/high 8 bits of a byte address | LDI imm field: `1110 KKKK dddd KKKK` |
| `RELOAVR_LDI_LO_PM` / `_HI_PM` | low/high 8 bits of a *word* address | same, value `>>1` before packing |
| `RELO2` (existing) | 16-bit data word | `.word lbl` tables, no new kind |

Refusals that `led` must implement rather than mis-link: RJMP displacement
outside -2046..+2046 words, CALL address above 0x3FFFFF words, an odd
`pm()` address, and a `RELPC` combined with any of the packed kinds.
`ashow` needs names for the new kinds.

**Gate (T-S3):** two-module link in both directions, exact bytes compared
against `avr-as` + `avr-ld` output, plus one refusal test per kind.

### 11.3 `plat/atmega328p`: startup, `libsys`, HEX output

* `plat/atmega328p/descr`: `w=2, p=2, s=2, l=4, d=8`; section bases
  (`-b0:0` for `.text`/`.rom` in flash, `.data` at 0x0100 in SRAM);
  `as`/`mcg`/`top`/`led`/`cv` steps.
* `boot.s` at word 0: `clr r1` (the ABI zero register), set
  `SP = RAMEND (0x08FF)`, zero `.bss` (SRAM contents are undefined after
  reset), `rcall __m_a_i_n`, then `cli; rjmp .-2` because there is no OS to
  return to. No vector table is needed until interrupts are used; the real
  reset entry is word 0.
* `libsys`: `write` polls UCSR0A bit UDRE0 (bit 5) and stores to UDR0
  (0xC6); `__syscall` refuses everything else; `exit` is the `cli`/self-jump
  above. UBRR0L = 103 for 9600 8N1 at 16 MHz (adjust for the board clock).
* `libem`/`libend` for EM22: the 16-bit helpers the table needs
  (`LDA`-style locals, 16x16 multiply using three `MUL`s, `DIV`/`MOD`
  through a helper, 32-bit long arithmetic, shifts by a variable count),
  modelled on `mach/mips/libem`; `T-S4` will add the soft float later.
* Constants in flash: `.rom` data is in flash, so the first version copies
  `.rom` to SRAM in `boot.s` if it fits (2 KiB total) and otherwise reads
  them with `LPM` through Z; decide after the first `printf` link.
* Intel HEX: ship `util/amisc/aovrlod` (`.out` -> Intel HEX, 16-byte data
  records, `:00000001FF` EOF, refuse anything outside flash/SRAM), the same
  place `a65lod` lives for the 6502. For a bootstrap check only,
  `aelflod -m83` (EM_AVR) plus GNU `avr-objcopy -O ihex` produces the same
  format, but the shipped route must not need an AVR toolchain.

**Gate:** `.out` for `hello`/`42`/`fib` links against the new `boot.o`,
`libem.a`, `libsys.a`, `libend.a`; `aovrlod` output loads in avr8js and in
simavr; sizes recorded (flash bytes, SRAM bytes, stack depth).

### 11.4 Runners and CI

* Keep `mach/avr/tests/run.sh` as the local gate; it already skips (exit
  77) when avr-gcc/avr8js are missing.
* One CI smoke step (public repo, so at most a build plus one program):
  `mach/avr+tests` that runs `run.sh` and is allowed to skip. Do not add a
  matrix.
* avr8js is a JS dependency; vendoring it in CI needs `npm install
  avr8js@0.21.1` under `.obj/avrjs`, which is why the skip path matters.
