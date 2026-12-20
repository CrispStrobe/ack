# Thumb / Cortex-M feasibility for ACK

Status: research note, 6 December 2026. This records what was measured and
what was merely read. Everything under "Measured on this Mac" was run; the
commands are repeatable and quoted verbatim in
[NOTES-THUMB.md](../NOTES-THUMB.md). No claim is made about physical boards.

Target: `T-THUMB` in `PLAN.md` P3 — one Thumb backend serving RP2040,
STM32, micro:bit and nRF52.

## 1. Summary

* **Feasible, with three real constraints.** The `mcg` model fits: EM44 is
  the right data model, the table language needs no new features, and
  qemu-system-arm on this Mac executes Thumb code with a usable console and
  exit status (proved below). The work is in the assembler and the runtime,
  not in the code generator.
* The three constraints are (a) no hardware divide on M0/M0+ and no 64-bit
  multiply at all, so a soft-division/multiplication runtime is mandatory;
  (b) ARMv6-M has a very small instruction set and a 5-bit word-scaled
  load/store offset, which shows up directly in `platform.c` and in the
  table; (c) the ACK assembler has no Thumb encoder today, and Thumb's
  PC-relative literal pool and split `BL` encoding need new relocation
  kinds.
* A skeleton backend now compiles and emits correct Thumb for
  `int main(void){return 6*7;}`; see §8.

## 2. ARMv6-M as seen from the assembler

`arm-none-eabi-as` 16.1.0 is installed at /opt/homebrew/bin (GNU binutils for
arm-none-eabi, with `as`, `ld`, `objdump`, `readelf`). It was used as the
instruction oracle: a one-instruction file was assembled with
`-mcpu=cortex-m0` and accepted/rejected recorded. Results (`probe.sh` in the
scratch dir, reproduced in NOTES-THUMB.md):

| Instruction | ARMv6-M | Note |
| --- | --- | --- |
| `movs Rd, #imm8` | yes | 0..255 only |
| `adds Rd, Rn, #imm3` | yes | 0..7 only |
| `movw` / `movt` | **no** | no 16-bit immediate materialisation at all |
| `ldr/str Rd, [Rn, #imm5*4]` | yes | 0..124, non-negative, word-scaled |
| `ldr/str Rd, [sp, #imm8*4]` | yes | 0..1020 |
| `add Rd, sp, #imm8*4` | yes | 0..1020 (how `fp` is built) |
| `sub sp, #imm` / `sub sp, sp, Rm` | **no** | only `add sp, #imm` and `add sp, Rm` |
| `ldr Rt, [pc, #imm8*4]` | yes | literal pool, +0..+1020, word aligned |
| `udiv` / `sdiv` | **no** | M0/M0+ have no divide; M3+ do |
| `muls Rd, Rm, Rd` | yes | 32x32 -> low 32 |
| `umull` / `smull` / `mla` | **no** | 64-bit products need a helper |
| `it` blocks | **no** | one-instruction conditionals only |
| `cbz` / `cbnz` | **no** | these are ARMv6T2/ARMv7-M |
| `clz`, `rbit` | **no** | |
| `rev`, `rev16`, `revsh` | yes | |
| `uxtb/sxtb/uxth/sxth` | yes | |
| `push/pop` reglist r0-r7 (+lr / +pc) | yes | 16-bit, no r8-r12 |
| `b.n` (11-bit signed) | yes | ±2046 bytes |
| `bl` (32-bit) | yes | ±16 MiB |
| `blx Rm`, `bx Rm` | yes | |
| `mrs/msr primask`, `cpsid i`, `dmb/dsb/isb`, `wfe`, `nop`, `svc`, `bkpt` | yes | |
| `ldrsb/ldrsh/strh/ldrb/strb [Rn, Rm]` | yes | register offset only; `ldrsh #imm` is not v6-M |
| high registers in 16-bit data ops | **no** | `movs r0, r8` and `adds r0, r8, #1` are rejected |
| `ldrd/strd` | **no** | 64-bit memory access is two words |

Consequences for a backend:

1. Every allocatable register must be r0-r7. That is fine (7 usable plus
   r0), but it means 64-bit values cannot be allocated in pairs (no `ldrd`,
   no `push {r8-r11}`) and must live in memory or be handled by helpers.
2. `platform_move` cannot use a frame pointer with negative offsets: v6-M
   load/store immediates are non-negative. The skeleton addresses spill slots
   as `[sp, #offset]` (sp is the bottom of the frame), which keeps every
   offset positive and inside the 0..124 window; larger frames need an
   address built in a scratch register (`add rN, sp, #imm8*4` covers 1020).
3. The frame is carved with `movs r0, #n; rsbs r0, r0, #0; add sp, sp, r0`
   in 255-byte steps, because there is no `sub sp, sp, #imm`. (Verified: the
   three-instruction sequence assembles and runs.)
4. Constant materialisation is the biggest code-size risk: there is no
   `movw`/`movt`, so any constant above 255 is a literal-pool load
   (`ldr Rd, =value` in assembly terms), which makes the assembler's literal
   pool a mandatory feature, not an optimisation.

## 3. What `mcg` needs from the backend

From `doc/MCG-BACKEND-GUIDE.md`:

* a table covering every IR node the front end can emit for the claimed
  language set — no fallbacks exist (`burm_panic_cannot_match`);
* six platform hooks, of which `platform_move` and the prologue/epilogue are
  the architecture-specific ones;
* an assembler that understands the emitted syntax, plus the data directives
  from `mach/proto/mcg/data.c`: `.sect .text|.rom|.data|.bss`, `.align`,
  `.data<size>`, `.dataf4`/`.dataf8`, `.ascii`, `.space`,
  and `<label> = <label>` aliases;
* the EM-level helper library for anything the table calls.

None of these needs a change to `mach/proto/mcg` or `util/mcgg`: the two live
backends already exercise the whole feature set the Thumb table would use
(register classes, `named`/`aliases`, `PAIR`, `PUSH`/`POP`, `when`/`with`,
`emit` with `%H`/`$` patterns).

## 4. Data model: EM44

EM44 means 4-byte EM words and 4-byte pointers (`doc/TARGET-DATA-MODELS.md`,
and `descr`'s `w`/`p` are both 4 on `linuxmips`, `linuxppc`). Cortex-M is a
32-bit machine with identical int/long/pointer widths, so:

    var w=4  var p=4  var s=2  var l=4  var d=8  var x=8

EM44 is also what the rest of ACK's 32-bit targets use, so `libem`, `libsys`
and the language runtimes need no new data model. `long`/`long long` and
`double` are still 8 bytes and on M0/M0+ every one of those operations is a
helper call. ARMv7-M (M3/M4/M33) can use `udiv`/`sdiv`, `umull` and `ldrd`
directly; that is a *variant table*, not a second backend.

## 5. Relocations

Two new kinds are needed, and both fit the existing scheme in `h/out.h`
(one nibble of relocation type, plus `RELPC` for pc-relative).

**BL / BLX branch pair.** The Thumb `BL` is two 16-bit halfwords whose 11-bit
signed offset is split: `S` and `J1`/`J2` bits live in the first halfword,
bits 10..1 in the second. A relocation kind (say `RELO_THUMB_BL`)
must pack 24 bits of displacement into that shape in `led`'s `putvalu`
(`util/led/relocate.c`), read it back in `getvalu`, and range-check ±16 MiB.
The assembler side emits the placeholder and calls `newrelo()` like
`mach/mips/as/mach5.c` does for `RELO2HI`.

**Literal pool, PC-relative.** `ldr Rt, [pc, #imm]` wants
`target - (address_of_pool_word + 4)`, and the pool word address is only known
after assembly, so the assembler must emit a word-sized relocation
(`RELO4 | RELPC` already exists) *and* remember to place the literal in a
pool. The pool itself is an assembler feature: `as` collects `.ltorg`-style
requests and emits them at the end of the section (or after a branch). ACK's
`as` framework already has a three-pass structure with a fixup queue
(`mach/mips/as/mach0.c` sets `THREE_PASS`), which is exactly where that
belongs; the work is new code in `mach/thumb/as`, not new machinery in
`util/led`.

`RELO2`/`RELO4`/`RELO2HI` cover the rest (data addresses in `.data<size>`),
and `RELPC` makes them pc-relative, so no other kinds are required for a
first bring-up.

## 6. Output path

    .o (ACK a.out)  --em_led-->  .out  --aelflod -m40-->  ELF32 (EM_ARM=40)
                                        |
                                        +--llvm-objcopy -O binary--> .bin
                                        +--picotool uf2 convert   --> .uf2
                                        +--objcopy -O ihex        --> .hex

Measured facts on this Mac:

* `util/amisc/aelflod` takes `-m<machine>`; 40 is `EM_ARM`, so no writer
  change is needed for ELF (`plat/linuxmips/descr` uses `-m8`, linuxppc
  `-m20`).
* `llvm-objcopy`, `llvm-objdump`, `llvm-readobj` are present
  (/opt/homebrew/opt/llvm/bin), so ELF->bin/hex and independent reading of
  the result are covered with existing tools.
* `picotool` is installed (`/opt/homebrew/bin/picotool`), which does
  ELF->UF2 and can also verify a UF2 against the ELF.
* `uf2conv` / `picotool uf2` is **not** required for a first bring-up: a
  bare `.bin` at address 0x10000000 for RP2040 and a raw image for STM32
  both load directly in the emulators below.
* RP2040 additionally needs `boot2` (a 256-byte stage-2 boot block) in front
  of the application image. That is a platform asset, like `boot.s`, not a
  backend concern.

## 7. Runtime helpers needed

Everything here follows the `mach/mips/libem` pattern: EM-level assembly
routines, arguments and results on the EM stack, entered with `bl .name`.

| IR / operation | ARMv6-M M0/M0+ | ARMv7-M M3/M4/M33 |
| --- | --- | --- |
| `DIV`/`MOD` signed | `__aeabi_idivmod`-style helper | `sdiv` + `mls` |
| `DIVU`/`MODU` | `__aeabi_uidivmod`-style helper | `udiv` + `mls` |
| `ASR`/`LSR`/`LSL` by variable | 16-bit register shifts exist; 64-bit ones need helpers | same |
| 64-bit add/sub/negate | helper | helper (or inline with carry) |
| 64-bit multiply | helper (`umull` unavailable) | `umull` |
| 64-bit shifts | helper loop | helper loop |
| `FROMUI`/`FROMSI`/`FROMUL`/`FROMSL` (int<->long) | helper-free sign extend only needs `asrs` | same |
| float/double | soft float (`T-S4`), no FPU on M0/M0+; M4F has one but the first target does not | soft float for now |

The first useful programs (`return 42`, integer arithmetic, comparisons)
need none of these. The first *useful* runtime (printf on a UART) needs the
divide helpers, because `%d` divides by 10.

## 8. Runners

### qemu-system-arm on this Mac — works, measured

    brew list qemu        -> /opt/homebrew/Cellar/qemu/11.0.2/...
    qemu-system-arm --version -> QEMU emulator version 11.0.2

Machines that matter and are present (`qemu-system-arm -M help`):

    microbit            BBC micro:bit (Cortex-M0)          [nRF51]
    stm32vldiscovery    ST STM32VLDISCOVERY (Cortex-M3)
    netduino2           Netduino 2 (Cortex-M3)
    netduinoplus2       Netduino Plus 2 (Cortex-M4)
    olimex-stm32-h405   Olimex STM32-H405 (Cortex-M4)
    mps2-an385          ARM MPS2 with AN385 (Cortex-M3)
    lm3s6965evb / lm3s811evb   Stellaris boards (Cortex-M3)

Console and exit status:

* **UART.** On `mps2-an385` the CMSDK UART at 0x40004000 prints with
  `qemu-system-arm -M mps2-an385 -nographic -kernel x.elf` after writing
  CTRL (0x8) = 3 and BAUDDIV (0xc) = 16, then DATA (0x0). Verified: a
  Thumb-1 program printed `A`.
* **Semihosting.** `-semihosting-config enable=on,target=native` works on
  `microbit`, `mps2-an385` and `mps2-an511`: `SYS_WRITE0` (r0=4, r1=string)
  printed `SEMIHOST-OK`, and `SYS_EXIT_EXTENDED` (r0=0x20, r1=pointer to
  `{0x20026, code}`) produced that exit status — a program returning 42
  exited with status 42. Plain `SYS_EXIT` (0x18) exits with status 1, so
  use the extended call.
* **microbit UART.** Writing the nRF51 UART registers (0x40002500 block:
  BAUDRATE, PSELTXD, ENABLE, TXD) produced no output on the `microbit`
  machine in 11.0.2. Semihosting is the working console there.
* STM32 boards and semihosting: the same `SYS_WRITE0` / `SYS_EXIT_EXTENDED`
  semihosting calls work on `netduinoplus2`, `olimex-stm32-h405` and
  `stm32vldiscovery` when the raw image starts with a vector table at
  0x08000000. The exit status block must live in writable SRAM because flash
  writes are ignored under QEMU, so `plat/stm32f4` initialises it in `.data`
  and the startup copies it before the first call. The STM32 boards' own USART
  is a later hardware/UART check.

Boot requirements: `qemu ... -kernel` loads at address 0 and takes the
initial SP from word 0 and the reset vector from word 1, so the image must
begin with a vector table (`SP`, `reset+1`). A Thumb program without it
lockups ("can't escalate 3 to HardFault") — measured.

### rp2040js

    npm view rp2040js version          -> 1.4.3     (works, npm 11.17.0, node v26.4.0)
    npm view @wokwi/rp2040js version   -> 404       (no such package)

rp2040js is a browser/node RP2040 simulator with a UART and GPIO model; it
is the only way to run RP2040 code here short of hardware. Wokwi's online
simulator embeds it. It has no notion of `-kernel`, so the runner must feed
it a UF2/binary at 0x10000000 and read the UART stream from its API.

### VPS

    ssh vps: x86_64 Ubuntu, 4 cores, 7751 MB RAM (689 MB free), qemu-arm present
             (`/usr/bin/qemu-arm`), 13 qemu packages installed
             qemu-system-arm: not installed

`qemu-arm` (user mode) is useless for bare-metal Thumb; `qemu-system-arm`
would need `apt install qemu-system-arm`. Given the Mac already runs it,
the VPS is only interesting for long batch runs.

## 9. Why the assembler is the real work

`mach/mips/as` is 32-bit-fixed-width: instructions are bit patterns with
named fields (`instructions.dat` + `mktables.lua`), which is a natural fit
for Thumb-2 but *not* for Thumb-1, where an instruction is 16 bits and the
encoding depends on the register numbers (low vs high) and on the immediate
width. Two workable approaches:

1. **Encode in the assembler's grammar**, like `mach/mips/as/mach4.c` does
   for pseudo-instructions: write `mach/thumb/as/instructions.dat` entries
   for each 16-bit form with operand classes (`Rd` low register, `#imm8`,
   `#imm3`…) and let `mktables.lua` generate the grammar. The generator
   already supports variable-width fields, so 16-bit patterns work if the
   table file's bit-string length is allowed to be 16 (it currently asserts
   32 — that is the one change needed in `mktables.lua`).
2. **Hand-written encoder** as a normal `as` extension (the ACK `as`
   framework allows arch code in `mach<0..5>.c`), with a `Thumb1` operand
   classifier. More code, fewer surprises.

Either way the assembler must also implement the literal pool and the two
relocation kinds of §5. That places `mach/thumb/as` in the same size class
as `mach/i51/as` — an existing assembler for a variable-width 8-bit ISA that
is hand-written `mach0..mach5.c` with no instruction table at all — and is
the single largest item in `T-THUMB`.

## 10. Recommended order of work

1. `mach/thumb/as` with 16-bit encodings for the subset the skeleton emits
   plus `movs`, `add/subs`, `ldr/str [sp|Rm|#imm]`, `push/pop`, `b`, `bl`,
   `cmp`, `beq/bne`, and the literal pool. Gate: assemble the skeleton's
   `.s` and disassemble it with `arm-none-eabi-objdump` to check bytes.
2. `RELO_THUMB_BL` and the pc-relative literal relocation in
   `util/led/relocate.c` + `h/out.h`. Gate: two-module link with exact bytes.
3. `plat/rp2040` (boot2, `descr`, `libsys` with a UART `write`, startup
   vector table) and `plat/microbit1`; `aelflod -m40`; UF2 via picotool.
4. Grow the table: locals/LOCAL, loads/stores, comparisons and branches,
   calls with stack arguments, then multiply; then the divide/64-bit helper
   library in `mach/thumb/libem`.
5. Only then the T-S1 kit on `mps2-an385` and `microbit` (both semihosting)
   and a first `rp2040js` run.

## 11. Open questions

* ARMv7-M variants: is a second table (with `udiv`, `umull`, `it`) worth it
  before the M0 path is complete? Recommendation: no — one v6-M table plus
  helper calls runs on every M-profile core, which is exactly the
  "one backend, many boards" goal.
* Thumb-2 32-bit encodings (`ldr.w`, `movw`) would remove the literal pool
  load for constants and widen store offsets, at the cost of a second
  encoder. Defer.
* Position-independent images: Cortex-M code is normally linked at a fixed
  address, so no PIC support is planned.
* The stack: ACK's EM stack and the C stack are the same stack here (as on
  every other ACK target), so `sp` must stay 8-byte aligned at public
  interfaces per AAPCS if the C library ever calls ARM-compiled code. Not an
  issue until mixed linking is attempted.

## 12. The skeleton as committed

`mach/thumb/` now contains a working `mcg` backend for one shape of
program:

    mach/thumb/build.py        build_mcg(name="mcg", arch="thumb")
    mach/thumb/mcg/table       ARMv6-M registers r0-r3, PAIR, PUSH, POP,
                               SETRET, CONST, ANY, JUMP
    mach/thumb/mcg/platform.c  prologue/epilogue, move/swap, label mangling

It is built as part of `make all` (the same way `mach/i51+as`/`+be` are, in
`build.py`), so a plain build keeps it compiling. Feeding it real EM from the
C front end for `int main(void){return 6*7;}` produces:

    _main:
    push {r7, lr}
    add r7, sp, #0
    movs r0, #42
    b .main_I1
    ...

and that sequence, assembled with `arm-none-eabi-as` and run under
`qemu-system-arm -M mps2-an385`, exits with status 42 (see NOTES-THUMB.md
for the transcript). The non-constant path, the local-variable path and
calls are *not* implemented by the table yet.

The assembler and the relocations of §5 and §9 *are* implemented now
(`mach/thumb/as`, `RELOTHUMBBL`): the same program can be built with
`mcg -> as -> led` and still exits with status 42. NOTES-THUMB.md §10-§16
record the encodings, the literal pool, the relocations and the tests.

Next concrete steps, in order:

1. ~~`mach/thumb/as`~~ — done (NOTES-THUMB.md §11): the whole 16-bit
   ARMv6-M set plus BL/MRS/MSR/barriers, a literal pool and the two
   relocations, byte-identical to GNU as on a corpus of every form.
2. `LOCAL.I` and `address` rules, `LOAD`/`STORE` with `[sp,#imm]` and
   `[Rn,Rm]`, then comparisons and `CJUMP*`; that makes `if`/loops work.
3. `CALL`/`SETRET` with stack arguments, which needs `STACKADJUST` and the
   `bl` relocation kind.
4. `plat/rp2040` and `plat/microbit1` (vector table, boot2 for RP2040,
   semihosting/UART `libsys`), then `mach/thumb/libem` for divide and 64-bit
   arithmetic.
5. The T-S1 fixtures on `mps2-an385` and `microbit`, and `rp2040js` for the
   RP2040 path.
