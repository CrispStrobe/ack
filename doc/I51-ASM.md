# Assembling 8051 / STC code with `i51asm`

`scripts/i51asm` is the one command for hand-written 8051 assembly on ACK's
i51 target (STC12, STC15, STC15W, STC89 and generic MCS-51 parts). It accepts
three source dialects, assembles with ACK's own i51 assembler and linker, and
writes Intel HEX or a raw binary, optionally with a listing and a symbol map.
It is milestone M5.1 of the [i51 plan](I51-PLAN.md).

```
i51asm [--syntax ack|asm51|sdas] [--plat stc12|stc15|stc89|stc15w|mcs51]
       [-o out.hex|out.ihx|out.bin] [--lst] [--map] [--keep DIR] file...
```

## Quick start

```sh
export ACKDIR=/opt/ack            # the ACK install prefix (holds lib/ack/stc12/as)
scripts/i51asm blink.a51          # -> blink.hex (ASM51 syntax detected)
scripts/i51asm -o blink.bin --lst --map blink.asm
```

ACK is located through `$ACKDIR`, then `--ackdir`, then an `ack` driver on
`PATH` (its prefix is the directory above `bin/`). `--ackdir` overrides
`$ACKDIR`. If the prefix has no `lib/ack/<plat>/as` and `lib/ack/em_led`,
i51asm stops and says so.

## The three syntaxes

| `--syntax` | Dialect | How it is assembled |
| --- | --- | --- |
| `asm51` | Intel ASM51 / Keil A51, as ASEM-51 accepts it | `scripts/asm51toack.py` → ACK `as` → `em_led` → Intel HEX |
| `sdas` | sdas8051 (the assembler shipped with SDCC) | `scripts/sdas2ack.py` → ACK `as` → `em_led` (one section per `.org`) → `scripts/i51-aout2ihx.py` |
| `ack` | ACK's native i51 assembler syntax, as the C compiler emits it | ACK `as` per file → `em_led -b0:0` → `scripts/i51-aout2ihx.py` |

Without `--syntax`, i51asm picks the dialect from the source:

- a `.a51` file name, or no `.sect` line but ASM51 constructs only
  (`ORG`, `END`, `DB`/`DW`/`DS`, `EQU`/`SET`/`DATA`/`BIT`, `SEGMENT`,
  `MACRO`, `$` controls, `0FFH`-style numbers) → `asm51`;
- sdas8051 constructs only (`.area`, `.globl`, `.org`, `.db`, `.equ`, …,
  `name::`, `n$:` local labels, `0x` numbers) → `sdas`;
- a `.sect` directive → `ack`.

When both ASM51 and sdas8051 constructs appear, or neither, i51asm stops and
asks for `--syntax`. It never guesses. Every source in the repository's
fixture sets is detected correctly.

Only `ack` syntax takes several files (they are assembled separately and
linked; use `.define`/`.extern` across them). `asm51` and `sdas` take one
source file each, as their converters do.

### ASM51 / Keil A51 (`asm51`)

What `scripts/asm51toack.py` accepts. Anything else stops with the line number:

- labels `NAME:`, case-insensitive symbols, `;` comments;
- numbers `0FFH`, `1010B`, `17Q`/`17O`, `25D`, `25`, `'c'`, `$` (location counter);
- operators `+ - * / MOD SHL SHR AND OR XOR NOT HIGH LOW ( )`;
- bits `NAME.n`, `20H.n`, `SBIT NAME = P1^0`;
- `ORG`, `END`, `DB` (strings in `'…'` or `"…"`), `DW` (big-endian), `DS`,
  `NAME EQU|SET|DATA|IDATA|XDATA|BIT|CODE value` (`EQU R7` names a register),
  `USING n` (no effect);
- relocatable modules as Keil A51 writes them: `NAME`, `PUBLIC`, `EXTRN`,
  `SEGMENT CODE|DATA|IDATA|BIT|XDATA`, `RSEG`, `CSEG/DSEG/ISEG/BSEG/XSEG AT`;
- macros `MACRO`/`LOCAL`/`EXITM`/`ENDM`, `REPT`, `IRP`, `IRPC`, `&` concatenation;
- conditionals `IF`/`IFDEF`/`IFNDEF`/`ELSEIF`/`ELSE`/`ENDIF` on constants;
- controls `$INCLUDE(...)` of an MCU/SFR file, `$MOD51`/`$MOD52`/`$NOMOD51`,
  listing controls. The 8052 SFR, bit, pin and vector names are always
  predefined unless the source defines them itself.

Branches (`SJMP`, `Jcc`, `JB`/`JNB`/`JBC`, `DJNZ`, `CJNE`) are always in their
short form, as ASM51 assembles them. Generic `JMP`/`CALL` resolve as ASEM-51
resolves them (forward → `LJMP`/`LCALL`; backward → `SJMP`, `AJMP`/`ACALL`
in the same 2 KB page, else `LJMP`/`LCALL`).

Limits: `ORG` areas may not overlap (ASEM-51 lets the later bytes win;
i51asm refuses). Registers outside the 8052 set (e.g. AT89C52's `T2MOD`)
must be defined by the source. A module with `EXTRN` cannot become an image
alone: i51asm writes the object next to the output (`out.o`), says which
names are external, and exits with status 3.

### sdas8051 (`sdas`)

What `scripts/sdas2ack.py` accepts:

- instructions in sdas8051's spelling; labels `name:`, `name::` (global),
  `n$:` (local between ordinary labels); `;` comments;
- numbers `0x1F`, `0h1F`, `0b101`, `0o17`, `0q17`, `0d31`, `31`, `017`
  (decimal, as sdas8051), `'c`;
- bits `NAME.n` for a bit-addressable SFR (`PSW.3`), or a plain bit address;
- `.area NAME` (ignored: one code area, `(ABS)` or plain), `.org N` (at most
  three areas), `.globl`, `.equ a, v` / `a = v` / `a == v`;
- data `.db .byte .fcb .dw .word .fdb` (`.dw` big-endian), `.ascii`,
  `.asciz`, `.ds`/`.blkb`; parentheses in expressions.

Limits: `AJMP`/`ACALL` only to a label in the same `.org` area (or an
absolute address); at most three `.org` areas; no macros, no `.include`, no
relocatable multi-module linking. Anything else is refused with the line
number rather than dropped.

### ACK native (`ack`)

The syntax of ACK's i51 `as` (see `mach/i51/README`): `!` comments,
`.sect .text/.rom/.data/.bss` (declare all four first, in that order),
`.define` for exported names, `.extern` for imported ones, `[ ]` for
grouping in expressions. The image is linked with code at address 0.

## Output

| Output | What it contains |
| --- | --- |
| `-o x.hex` / `x.ihx` (default `<first source>.hex`) | Intel HEX: exactly the bytes each area holds, at its address; nothing for gaps |
| `-o x.bin` | Raw image from address 0 to the last byte; gaps filled with `0x00` |
| `--lst` → `x.lst` | Disassembly of each contiguous area, with the code labels from the linked image |
| `--map` → `x.map` | Every named symbol: address, section (`text`, `rom`, `data`, `bss`, `abs`), name |

The listing is built from the image (it reuses the disassembler of
`scripts/i51-debuginfo.py`), so bytes defined with `DB`/`.db` are shown as
instructions. For C programs, the source-line listing and JSON map of
`scripts/i51-debuginfo.py` (M5.2) remain the tools to use.

`--keep DIR` keeps the converted source (`a.s`), the objects and the linked
`a.out` in DIR; otherwise everything intermediate lives in a temporary
directory that is removed.

Exit status: 0 success; 1 an error (the message names the file, and the line
when the converter or assembler gives one); 2 a usage error; 3 an ASM51
module with external references assembled to an object only. No output file
is written on an error.

## Relation to ASEM-51 and sdas8051

i51asm is not a copy of either assembler. ASEM-51 (V1.3) and sdas8051 were
used only as black-box references: sources were assembled with them, and
ACK's output is required to have the same bytes.

- **ASEM-51** is not part of this repository and is not redistributed. The
  reference images (`.hex`) it produced are kept beside the fixtures in
  `mach/i51/tests/asm51`; 66 MIT-licensed teaching programs and two macro
  fixtures match byte for byte.
- **sdas8051** is installed from the distribution's SDCC package in CI; the
  sdas fixtures in `mach/i51/tests/sdas` are assembled with both and compared.

## Testing

`scripts/test-i51asm.py --staging <ack prefix>` runs in the C/C++ CI
workflow, next to `test-asm51toack.py` and `test-sdas2ack.py`. It feeds the
same fixtures through i51asm, with the syntax auto-detected, and requires
the bytes those tests require: the ASEM-51 images and independent macro
controls for ASM51; sdas8051 + sdld's image for sdas (or, without them, the
converter pipeline those tools qualify); a two-file native source with known
bytes. It also checks `.bin`, `--lst`, `--map`, `--keep`, and the error
cases (missing file, ambiguous or undetectable syntax, converter errors,
bad output name, several non-ACK files, missing toolchain, bad platform).

### Three-way cross-check with asm51

`test-asm51toack.py`, `test-sdas2ack.py` and `test-i51asm.py` take an
optional `--asm51 PATH`: the independent, MIT-licensed clean-room 8051
assembler [asm51](https://github.com/CrispStrobe/asm51), which reads both
the ASM51/A51 and the sdas8051 dialect. With it, every fixture is also
assembled by asm51 and the check becomes three-way: ACK's image, asm51's
image and the stored reference (ASEM-51's `.hex`, the macro controls'
expected bytes, or sdas8051 + sdld's image) must all agree. A wrong
reference or a converter bug that happens to agree with one reference then
shows up as a disagreement with a third implementation.

```sh
git clone https://github.com/CrispStrobe/asm51 && make -C asm51
python3 scripts/test-asm51toack.py --staging <ack prefix> --asm51 asm51/asm51
python3 scripts/test-sdas2ack.py   --staging <ack prefix> --asm51 asm51/asm51
python3 scripts/test-i51asm.py     --staging <ack prefix> --asm51 asm51/asm51
```

The C/C++ CI workflow builds asm51 from a pinned commit (`ASM51_SHA` in
`.github/workflows/ccpp.yml`) and runs all three with `--asm51`.

## In the browser (WASM)

Not available yet. The WebAssembly package ([WASM.md](WASM.md),
[WASM-I51.md](WASM-I51.md)) compiles high-level languages for the i51
targets; it has no assembly-source route and does not include the Python
converters. Use the native toolchain for assembly.
