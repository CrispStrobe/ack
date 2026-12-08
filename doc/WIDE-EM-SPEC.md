# Wide EM44 ("EM44W"): mnemonic, image and record specification

Status: **W2 object/linker increment.** `led --wide` can link independently
generated wide ACK objects. There is no ACK assembler producer or EM44W
loadfile execution in this increment. `tests/wide-model/spec-check.py` checks
the allocation in `h/out.h`, the mnemonic list and the `_EM_PSIZE == 8`
header branch; `tests/wide-model/object-link.py` exercises the linker and
explicit narrow reader refusals.

The name `EM64` is already taken in this repository for exact 64-bit
*values* (W64-1, `doc/EM64-*.md`). This document therefore calls the wide
*model* by what it is: EM44 with a 64-bit address, written `EM44W`.

## 1. The model

| Property | EM44 (today) | EM44W |
| --- | --- | --- |
| EM word `w` | 4 | 4 (unchanged) |
| EM address `p` | 4 | 8 |
| `word_size/pointer_size` in `ms_emx` | 4, 4 | 4, 8 |
| image header `mes 2,w,p` | 2,4,4 | 2,4,8 |
| C model on Linux/macOS | ILP32 | LP64 (`-Vi4.4l8.8p8.8`) |
| C model on Windows | ILP32 | LLP64 (`-Vi4.4l4.4p8.8`) after the
  frontend change described in `doc/WIDE-MODEL-PROPOSAL.md` |
| Stack slot for a pointer | 4 bytes | 8 bytes |
| Image text+data limit | 4 GB | 4 GB in this revision (documented) |

The word stays 4 bytes on purpose: every word-sized operand in the
instruction set keeps its current width and meaning, so EM22/EM24/EM44
images, the peepholes, the ego descriptors and all existing targets are
untouched. Only the pointer class widens — the same relationship that
`w=2, p=4` (em24, minix68k) already has.

## 2. Mnemonics: no change

`h/em_table` is not edited. The mnemonic names, their numbers and the
compact encoding are identical between EM44 and EM44W; the pointer width is
a property of the image (`mes 2,w,p`), exactly as it is today for the
existing 2/2, 2/4 and 4/4 models.

The only thing that changes per mnemonic is the number of bytes moved for
items the table marks `p` ("target machine address", `h/em_table.doc`).
Derived from the table by `tests/wide-model/spec-check.py`, so the list
cannot drift from the source:

<!-- BEGIN POINTER-SIZED MNEMONICS -->
```
aar adp ads blm bls cai cmp csa csb dch gto lae lal lar ldf lof loi lor
los lpb lpi lxa lxl rck sar sbs sdf sig stf sti str sts
```
<!-- END POINTER-SIZED MNEMONICS -->

32 of the 145 mnemonic rows. In EM44W each of them pops, pushes or
addresses 8 bytes where EM44 uses 4. Everything else is unchanged: `w` items
stay 4 bytes, `d` items 8, and the size-argument class `a` still carries
1/2/4/8 as encoded in the instruction.

`cii ciu cui cuu cuf cfi cfu` are the fixed eight-byte conversions (they
carry no size argument); they are unaffected by the model because they name
their widths explicitly.

## 3. Loadfile (`.out`) record

The EM loadfile header is written by `util/ass/assrl.c:135-150` and read by
`util/int/read.c:66-110`. Header words 1-8 are 2-byte fields; the second
part is `p`-byte fields.

| Field | EM44 | EM44W | Where |
| --- | --- | --- | --- |
| magic | `sp_magic | 14<<8` | same | `h/as_spec.h:6` |
| flags | 0 | 0 | `assrl.c:136` |
| unresolved | 0 | 0 | `assrl.c:137` |
| VERSION | 0 | 0 | `util/int/local.h` |
| word size | 4 | 4 | `assrl.c:139` |
| pointer size | 4 | **8** | `assrl.c:140` |
| unused ×2 | 0 | 0 | `assrl.c:141-142` |
| NTEXT, NDATA, NPROC, ENTRY, NLINES, SZDATA, ×2 | `p` bytes | `p` bytes | `assrl.c:143-150` |

Because those six fields are already written `p` bytes wide
(`xputa`, `assrl.c:143`), the record needs **no layout change**: an EM44W
image is the same format with `ptr` = 8. The two refusals that keep the
formats apart are code, not layout:

* `util/ass/assci.c:472` — `ms_emx` with a pointer size other than 2 or 4 is
  `fatal("Illegal pointer size")`. EM44W must accept 8 there.
* `util/int/read.c:81-93` — only 2/2, 2/4, 4/4 are loadable. EM44W must
  accept 4/8 (and the address arithmetic in `util/int` audited; `global.h:21`
  already makes `ptr` a host `unsigned long`).

An image whose `w/p` pair is not in {2/2, 2/4, 4/4, 4/8} must stay refused by
both.

## 4. ACK object (`.o`/`a.out`) record and relocation kinds

`h/out.h` records keep their layout: `oh_nemit`, `oh_nchar`, `os_*`,
`or_addr` and `on_valu` stay `uint32_t`, so an EM44W image is capped at 4 GB
of text+data and a symbol value is a 32-bit offset. Two additions are
already in the header:

```c
#define O_STAMP_WIDE 1   /* oh_stamp for an image with 8-byte pointer slots */
#define HF_WIDE      0x0010   /* oh_flags: pointer slots are 8 bytes wide */
#define RELO8        24   /* 8 bytes, a whole pointer slot */
```

Rules:

1. A writer emitting an 8-byte pointer slot sets `HF_WIDE` in `oh_flags` and
   `O_STAMP_WIDE` in `oh_stamp`. A reader that does not know `HF_WIDE` must
   refuse the file, not guess.
2. A pointer slot is patched with a `RELO8` relocation: 8 bytes wide, in four
   16-bit words. As with `RELO4`, `RELBR` means high byte first within each
   word and `RELWR` means high word first. The addend and result are modulo
   2^64. As with `RELO4`, `RELPC` subtracts the referring module's section
   origin (including the output section base); the producer's addend already
   accounts for the relocation's offset inside its module section.
3. `RELO4` in a wide image remains legal for genuinely 4-byte fields (a
   32-bit index, a length), and its existing 32-bit overflow behaviour is
   unchanged.
4. `or_addr` is an offset inside `or_sect` and stays 32-bit; section sizes
   stay 32-bit; therefore a >4 GB image is refused with a diagnostic rather
   than silently truncated. Widening the *record* is out of scope here.
5. No new record or addend accessor is needed: addends live in section bytes.
   The shared `rd_ohead` rejects wide markers; a wide-capable consumer uses
   `rd_ohead_wide` and validates its supported mode and records.

The first `led --wide` path performs final in-memory links of plain wide
objects only (`RELO1`, `RELO2`, `RELO4` and `RELO8`); both wide markers are
required. It preserves both markers on output and refuses mixed links,
machine-specific relocations, archives, common/cross-reference symbols,
and `-r`, `-c`, `-n`, `-O` and `-u`. It checks the 32-bit container bounds
separately from slot arithmetic; host file and allocation limits may be
lower. Its output is an ACK object, not an ELF or an EM loadfile.

No existing assembler has to change: `RELO8` is emitted by the new
backend's `as` only. All 22 `mach/*/as` keep emitting `RELO4` for 32-bit
targets.

## 5. `ms_emx` and the frontends

`ms_emx` carries `(word_size, pointer_size)` and every frontend already
emits both from its `-V` values (`lang/cem/cemcom.ansi/code.c:89`,
`lang/pc/comp/main.c:127`, `lang/m2/comp/main.c:107`,
`lang/occam/comp/em.c:44`, `lang/basic/src/initialize.c:27`). An EM44W
descriptor therefore needs no frontend change to *state* `4, 8`; the
frontends need the `pa_type`/LLP64 change described in
`doc/WIDE-MODEL-PROPOSAL.md` §"places that will hurt" before a Windows
descriptor can express `int 4, long 4, ptr 8`.

## 6. Refusal matrix

| Producer | Consumer | Required behaviour |
| --- | --- | --- |
| EM44 `em_ass` | EM44 `em_int` | unchanged, 2/2 2/4 4/4 |
| EM44W `em_ass` (`p=8`) | old `em_int` | refuse: "Bad pointersize in loadfile" (today's message) |
| EM44W `em_ass` | EM44W `em_int` | load and run; `ptr`-sized fields 8 bytes |
| EM44 image | EM44W `em_int` | load and run unchanged (`p=4` in the header) |
| EM44 `em_ass` | EM44W image | refuse "Illegal pointer size" until the gate accepts 8 |
| ACK object producer | narrow object reader | refuse if either wide marker is present |

## 7. What this specification does not cover

Backends (x86-64, AArch64), the ELF64/Mach-O-64/PE32+ writers, per-OS
`libsys`, struct alignment and ABI, C library beyond the `size_t` branch,
and the ego descriptor for a 64-bit register file. Those are itemised with
estimates in `doc/WIDE-MODEL-PROPOSAL.md`; the decision is recorded in
`doc/WIDE-MODEL-DECISION.md`.

## 8. Verification in this tree

```
python3 tests/wide-model/spec-check.py
```

checks that (a) `RELO8` is 24 and does not collide with any other `RELO*`,
(b) `HF_WIDE` does not collide with `HF_LINK`/`HF_8086`, (c) the
pointer-sized mnemonic list above still equals the one derived from
`h/em_table`, (d) `stdint.h` yields 8-byte `size_t`/`intptr_t` for
`_EM_PSIZE == 8` with an 8-byte `long` or `long long`, 4-byte for
`_EM_PSIZE == 4`, and still 2-byte for `_EM_PSIZE == 2`.
