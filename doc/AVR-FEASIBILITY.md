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
* multiplication: `mul` three times for 16x16 (measured in `mul16`).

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
platform). The skeleton only uses constants as immediates (`ldi lo8/hi8`), so
this is deferred to the platform work; `.data`/`.bss`/`.text`/`.rom` all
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

### Runners (measured on this Mac)

* **avr8js 0.21.1** (`npm view avr8js version` = 0.21.1, node v26.4.0):
  `CPU` + `avrInstruction` execute program words; a self-jump is the natural
  stop condition; a small UART model reproduces UDR0 writes. This is the
  runner `mach/avr/tests/run.sh` uses. No hardware needed.
* **simavr** (Homebrew `osx-cross/avr/simavr`, installed): loads and runs an
  ELF image (`Loaded 56 .text at address 0x0`) but this build has no exit
  status; it is useful for tracing, not for a pass/fail gate.
* **avr-gcc/avr-as** are the assembler oracle: emitted assembly must be
  accepted by `avr-as -mmcu=atmega328p` and produce the expected bytes.
* **VPS** (`ssh vps`, x86_64 Ubuntu 24.04): `apt-cache policy simavr` =
  `1.6+dfsg-3build2` (universe, installed already), `/usr/bin/avr-gcc`
  present. Batch runs there need no extra install.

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
