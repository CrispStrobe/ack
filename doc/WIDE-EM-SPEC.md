# Wide EM44 ("EM44W"): mnemonic, image and record specification

Status: **W2 object/linker, loadfile-emission and bounded execution increments.**
`led --wide` links independently generated wide ACK objects. `em_ass --wide` emits a
bounded 4/8 EM loadfile from compact EM; it does not produce ACK objects.
`em_int --wide` executes the subset below; default `em_int` still refuses
4/8 loadfiles. W2 is not complete.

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

`util/ass/assrl.c` writes the EM loadfile, and `util/int/read.c` reads the
narrow forms. All multibyte header fields and data/procedure records below
are little-endian. Interpreter instruction operands retain their usual
encoding (`etc/ip_spec.t`); their width is not `p`.

| Field | EM44 | EM44W | Where |
| --- | --- | --- | --- |
| magic | `sp_magic | 14<<8` | same | `h/as_spec.h:6` |
| flags | 1 by default | 1 by default | interpreter flags |
| unresolved | 0 in a complete link | 0 required | unresolved references |
| VERSION | 3 | 3 | `h/build.py` |
| word size | 4 | 4 | `mes 2` |
| pointer size | 4 | **8** | `mes 2` |
| unused ×2 | 0 | 0 | reserved |
| NTEXT, NDATA, NPROC, ENTRY, NLINES, SZDATA, unused ×2 | `p` bytes each | `p` bytes each | header part 2 |

The first eight fields are two bytes each. The next eight are pointer-sized,
so 4/8 text starts at byte 80. NTEXT counts text bytes including word padding;
NDATA counts data descriptors, not bytes. The interpreter's logical data size
(SZDATA) includes BSS and expansion of repeated descriptors. Each repetition
count (type 0), data pointer (type 4), instruction pointer (type 5), and both
fields of each procedure descriptor (local size, text offset) occupy eight
bytes in a 4/8 file. The absolute data area starts with the four-byte LIN
followed by the eight-byte FIL, occupying 12 bytes before user data.

For 4/8, both padded text plus logical data and the serialized file size
(including headers and tables) are limited to `UINT32_MAX` bytes. Symbolic
data and instruction pointers in the loadfile refer to 32-bit image offsets,
zero-extended into eight-byte slots. No ACK object stamps or `RELO8` records
occur in this format.

Use `em_ass --wide -o program.out module.k [module2.k ...]` on a host with
64-bit `long` and at least 32-bit `int`. Every module must declare 4/8, and the
link must define `$_m_a_i_n` with no unresolved references. This slice does
not support archives, `exc`, procedure initializers (`con $proc`), or compact
8-byte immediate operands (`sp_cst8`). Symbolic global operands embedded in
text must fit the nonnegative signed 32-bit immediate range, independently
of the wider records in the data area. Old assembler line-number limits
still apply. Without `--wide`, both tools accept only 2/2, 2/4 and 4/4.

### Experimental `em_int --wide` execution

Invoke `em_int --wide program.out` with no other options or guest arguments.
This path accepts flags 1, no unresolved symbols, zero reserved fields, and
one procedure at text offset zero with zero locals and no line table. Text
and expanded data are limited to 1 MiB each and the operand stack to 4 KiB;
these implementation limits are separate from the 32-bit loadfile limit.
Nonempty data descriptors 1–4, 6 and 7 are supported, with type 0 allowed
only for nonzero repetitions of a preceding non-repetition descriptor. A
type 4 relocation must designate a byte inside the actual data segment.
Instruction-pointer and float descriptors are not supported in this slice.

The read-only, straight-line instruction subset is `lde`, `cmp`, `loi 4`
and `ret 4` (the latter two in their assembler-emitted mini forms). `lde`
and `loi 4` check alignment and the full requested extent in global data
before reading. An eight-byte runtime slot can carry any 64-bit pattern;
`cmp` compares two such slots as unsigned pointers without dereferencing
them. `ret 4` requires one result word, returns its low byte as the process
status and permits only word-alignment zero padding after it. There are no
guest calls, frame accesses, writes, traps, monitor I/O or debugger options.

The wide reader and executor are separate from the legacy VM. Its
`memdirect.h` pointer decoders only read two or four bytes; `mem.h` address
checks add lengths to unchecked pointers, `stack.c` biases a host pointer
by the guest memory limit and `text.h` operand fetches do not check the
whole operand before reading. Those paths must not receive a 4/8 image.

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
| EM44W `em_ass` (`p=8`) | default `em_int` | refuse: "Bad pointersize in loadfile" |
| EM44W `em_ass` | `em_int --wide` | load and run the bounded subset above; pointer slots are 8 bytes |
| Narrow EM image | default `em_int` | load and run unchanged |
| Narrow EM image | `em_int --wide` | refuse: requires a version-3 4/8 loadfile |
| 4/8 compact EM | default `em_ass` | refuse "Illegal pointer size"; use `em_ass --wide` |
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
