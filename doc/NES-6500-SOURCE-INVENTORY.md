# NES-06a source inventory for ACK's 6500 backend

The inspected ACK sources are from [664696a9][ack-source]. This is a feasibility
input for NES-06a. The [shared retro roadmap][retro] leaves RETRO-00 and
NES-02 open, including the final NROM geometry and the bounded Nintendo
machine runner. The observations below come from ACK source and the Eater
build records.

## Instruction selection and calling convention

- [The 6500 code-generator table](../mach/6500/cg/table) emits NMOS 6502
  mnemonics. Its EM `bra` case emits `jmp`. A source scan matched 40
  distinct mnemonic names in the quoted emission templates against the
  [assembler mnemonic table](../mach/6500/as/mach3.c). It matched 48
  distinct names across the 87 assembly helper files and Eater startup.
  The scan counts each name once per corpus. Final opcode and
  addressing-mode checks need the emitted NES image.
- [The Eater descriptor](../plat/eater65c02/descr) selects a two-byte EM
  word, C `int` and pointer, and a four-byte C `long`. In the earlier
  two-module Eater assembly preflight, the caller pushes a pointer and a
  word using `Push`. The callee reads the first argument at
  `LBl+BASE+2` and the second at `LBl+BASE+4`, uses `Cii` to widen
  the first, `Ldi` to read the long through the pointer, and `Adi4`
  to add it. Its `ldy #4; jmp Ret` returns the four bytes via
  `RETURN`. The caller releases its four argument bytes using `Asp`.
- [`Pro`](../mach/6500/libem/pro.s) saves the preceding local base on
  the software stack and sets `LB` and `LBl=LB-BASE`.
  [`Ret`](../mach/6500/libem/ret.s) restores the calling frame.
  [`Push` and `Pop`](../plat/eater65c02/libsys/head.s) cover a
  two-byte word. `SP+1` tracks the page and `SP+2` is the index
  within it. [`Cii` and `Cuu`](../mach/6500/libem/cii.s),
  [`Adi4`](../mach/6500/libem/adi4.s),
  [`Mli4`](../mach/6500/libem/mli4.s),
  [`Dvi4`](../mach/6500/libem/dvi4.s), and
  [`Dvu4`](../mach/6500/libem/dvu4.s) are the existing integer
  helper entrypoints. The C probe should exercise the selected helpers
  and record the actual archive members it draws in.
- Eater `__start` executes `cld`. The arithmetic routines use binary
  `ADC` and `SBC`. There is a `sed` in the historical
  [monitor hex printer](../mach/6500/libmon/printhex.s); keep that
  monitor routine outside the proposed 2A03 runtime. Test binary
  carry and borrow on the 2A03, including the entry and interrupt paths.

## Internal RAM budget

The table gives absolute zero-page offsets when the Eater descriptor
places `.zero` at `$0000`. These offsets follow the literal
`.space` counts in [`libsys/head.s`](../plat/eater65c02/libsys/head.s).

| Eater range | Bytes | Contents |
| --- | ---: | --- |
| `$00–$4B` | 76 | Monitor reserve |
| `$4C–$5B` | 16 | `hol0` |
| `$5C–$6E` | 19 | `IGNMASK`, `ADDR`, `LB`, `LBl`, `SP`, `HP`, `BRANCH`, `ERRPROC` |
| `$6F–$8C` | 30 | `Ytmp`, `EXG`, `ARTH`, `NBYTES`, `RETURN`, `RETSIZE`, `SIGN`, `UNSIGN`, `TRAPVAL`, `STACK` |
| `$8D–$93` | 7 | Copy pointers `CPYSRC` and `CPYDST`; VIA state `VIAOUT`, `txbyte`, `txcnt` |
| `$94–$9C` | 9 | `CVDST`, `CVSRC`, `CVAL`, `CFILL` |

The file thus reserves 157 bytes, including 76 bytes of monitor padding.
The named reservation is 81 bytes, three of which are VIA state. Peak usage
and NES zero-page placement still require a candidate link and replay.
Preserve all proven pointer pairs and account for any compiler temporaries,
boot state and interrupt scratch in the actual link map.

The 2 KiB internal CPU RAM assumption leaves 1536 bytes at
`$0200–$07FF` after reserving zero page and the hardware stack page
at `$0100–$01FF`. Initialized data, BSS, a downward software stack
and any heap share this space. Eater's `__start` initializes its EM
stack at `$3FF0` and `_sbrk` fences at `$3F00`; both are outside
internal NES RAM. Measure both stacks independently during calls and
interrupts. The 1536-byte arena is a capacity ceiling, before subtracting
alignment padding, canaries, interrupt scratch and the program's peak
stack requirements.

## ROM implications and the next gate

[`cg/mach.h`](../mach/6500/cg/mach.h),
[Eater `boot.s`](../plat/eater65c02/boot.s) and its descriptor agree on
the section indices for text, ROM, data, BSS, end, zero page, vectors and
the initialized data copy. The Eater vector anchors are at `$FFFA`,
`$FFFC` and `$FFFE`. Eater points NMI and IRQ/BRK at the same
`rti` stub. The NES fixture needs independently checked reset, NMI
and IRQ behavior and must keep VIA addresses out of the selected runtime.
Eater's byte-half relocation alignment can add up to 255 bytes per
module and section. Include that padding when measuring a candidate link.

[`a65lod`](../util/amisc/a65lod.c) supplies a bounded raw ROM image
and section map. Its default `$8000` base and `$8000`-byte window
make a 32 KiB PRG candidate useful for the first budget comparison.
The [Eater build notes](../NOTES-6500.md) report roughly 23 KiB used
for their console hello program. Measure the independently linked NES
runtime before admitting either 16 KiB or 32 KiB PRG. Cartridge metadata
also needs the agreed iNES format, mapper 0, explicit CHR ROM or CHR RAM,
and the matching vector locations. RETRO-00 owns the final geometry.

After RETRO-00 and NES-02, link the original 42-to-48 integer fixture
from two modules with the agreed result mechanism. Require the exact
header, vectors, initialized data and dirty-RAM BSS checks, native and
Wasm byte agreement, both stack measurements and canaries, and bounded
2A03 replay. Keep IRQ/NMI and decimal-behavior checks and retain failed
capacity observations before widening the runtime or adding Pascal.

## CPU-model feasibility replay — 15 December 2026

A local diagnostic used the checksum-verified Darwin arm64 SDK from
[rehearsal 49128376124](https://github.com/CrispStrobe/ack/actions/runs/49128376124),
source `31da8062daf7d07aa9103a64e17cd454a1e29b34`. The two original C
modules were compiled with the existing Eater descriptor through object
output. A separate diagnostic startup linked those objects with selected
`libem.a` helpers. Its `Push` and `Pop` come from the Eater runtime.
The startup uses scratch zero-page declarations, initializes the software
stack within 2 KiB RAM, copies four initialized bytes, and clears four BSS
bytes. Link symbols and instruction traces cover `Pro`, `Cii`, `Ldi`,
`Adi4`, `Ret`, and the called modules. The linked image has no VIA I/O.

The [JSNES 3.1.0 model](https://github.com/bfirsh/jsnes/releases/tag/v3.1.0)
was used as the alternate reference named by NES-02. The npm tarball
SHA-256 was
`5a7a528ae72130e8034699e6972a55754a869fd64a5b0784ffc0eec13513046b`.
Its packaged CPU source Git blob matches
[the release commit](https://github.com/bfirsh/jsnes/blob/5ee394f2091133501bb8199916a6c21c5026e696/src/cpu.js).
The replay used Node v26.4.0 and single-instruction stepping with observed
CPU-bus reads and writes. The model read the RESET vector at `$FFFC/$FFFD`.
Guest code kept D set during `$09 + $01` and `$10 - $01`, producing
`$0A` and `$0F`. Startup cleared D before entering C.

All eight combinations of 16 or 32 KiB diagnostic PRG, `-O0` or `-O1`,
and expected result 42 or 48 passed. The source change increases the
initialized C value from 36 to 42 and the linked result from 42 to 48.
Each case used 825 instructions and 2,964 modeled CPU cycles after
reset, with 42 distinct documented opcodes. The two mapper-0
diagnostic images declare zero CHR ROM banks. `a65lod` reports 2,860
used bytes at either PRG size, including reset/interrupt vectors,
the ROM copy of initialized data, and module alignment.

| Diagnostic memory observation | Size |
| --- | ---: |
| Zero-page addresses written | 51 bytes |
| Hardware stack | 9 bytes written, SP low-water mark `$F6` |
| Software stack | 16 bytes written, low-water address `$07E0` |
| Initialized C data and cleared BSS | 8 bytes written |
| Aligned data and BSS span | 512 bytes from `$0200` to the end marker at `$0400` |

Both stacks returned to their initial positions and both canaries survived.
All guest writes were inside `$0000–$07FF`. Six controls rejected an
omitted BSS clear, oversized BSS, a malformed mapper header, a wrong
reset vector, opcode `$80` outside the documented 6502 set, and an
unbounded jump. The retained local receipt SHA-256 is
`084701c40696a518af0e668aee6ba8ad639437447fae0327a6d87802ca0acebc`.

RETRO-00 and NES-02 are planned and unclaimed in the
[bw-board handoff](https://github.com/CrispStrobe/bw-board/blob/0d5c4eb6443fa4dfaaa5a69c18fad2b627ec18f7/PLAN.md).
The 2 KiB result covers this ABI fixture and its measured closure.
Before NES-06b, the owners still need to agree on final PRG and CHR
geometry, zero-page and RAM reservations, stack/heap boundaries, reset and
interrupt ownership, and an observable result convention. Full NES
acceptance requires host/Wasm compiler equality and machine-level reset,
NMI/IRQ, PPU and controller evidence from NES-02.

[ack-source]: https://github.com/CrispStrobe/ack/tree/664696a9b61536ccaa9507524f4bd07141dd54c0
[retro]: https://github.com/CrispStrobe/brickwright/blob/82d3b4eecc83bab599479645edede0154e6a2ae9/docs/NES-AMIGA-ROADMAP.md#retro-00--freeze-machineprofile-artifact-and-ownership-contracts-p0-brickwright-coordinates
