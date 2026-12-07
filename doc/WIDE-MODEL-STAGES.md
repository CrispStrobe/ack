# Which stages assume a 32-bit pointer or a 32-bit `size_t`

Measured on `feat/wide-model-design` at `efb40a6bd` (ACK fork, branch base
`origin/main`). Every row below was read in the tree, not recalled; the
citation is the file and line that decides the behaviour. This is the P2-3
(W64-2) intake: **values** of 64 bits are already implemented; **addresses**
of 64 bits are not, and the gates that stop them are short and enumerable.

## The short version

* The C frontend can already be *told* about 8-byte pointers and 8-byte
  `long` (`-Vp8.8l8.8`), and refuses only two combinations.
* The EM mnemonic set does not need to change: pointer operands are already
  a distinct stack-item class (`p` in `h/em_table`), so widening the pointer
  changes the *width* of 32 existing instructions, not their encoding.
* The hard 32-bit gates are in three places: the object file (`h/out.h`,
  `modules/src/object`), the assembler/interpreter size whitelist
  (`util/ass`, `util/int/read.c`), and the executable writers (`util/led`,
  `aelflod`, `apelod`, `cvmach`) which are ELF32/PE32/Mach-O-32 only.
* No backend has a 64-bit address register, and `util/ncgg` reads
  `EM_PSIZE` but never uses it: the width has to be implemented per backend.

## Stage by stage

| Stage | 32-bit pointer assumption | 32-bit `size_t` assumption | Already 64-bit-capable |
| --- | --- | --- | --- |
| C frontend (`lang/cem/cemcom.ansi`) | `main.c:232-237` forces `pointer_size == int_size` or `pointer_size == long_size`; `arith.c:57,222,677` and `ch3bin.c:344` switch pointer difference between `int` and `long` on `int_size != pointer_size`; `blocks.c` copies blocks with `pointer_size`-sized loads/stores | none in the frontend: sizes come from `-V`, parsed in `options.c:130-200` | `arith` values are host `long`/`long long`; `-V` accepts `p8.8 l8.8 q8.4` today |
| Platform descriptors | `plat/em44/descr` `w=4 p=4`, `ALIGN=-a0:4 ...`: 4-byte pointer, 4-byte alignment | `lib/descr/fe` passes `-Vw{w}.{wa}i{w}.{wa}p{p}.{pa}...` and `-DEM_PSIZE={p}`, so the descriptor is the only place the pointer width is chosen | `plat/linux386/descr` already selects `-Vrq8.4n1`, i.e. an 8-byte `long long` on a 32-bit pointer target |
| EM mnemonics (`h/em_table`) | 32 of the 145 mnemonic rows pop or push a `p` (pointer-sized) item — `aar adp ads blm bls cai cmp csa csb dch gto lae lal lar ldf lof loi lor los lpb lpi lxa lxl rck sar sbs sdf sig stf sti str sts`. Their *encodings* do not change with pointer width; only the number of bytes moved | the size-argument class `a` (`adi`, `loi`, `sti`, ...) already carries widths 1/2/4/8; `cii ciu cui cuu cuf cfi cfu` are fixed 8-byte conversions | `util/int/do_conv.c:345` accepts widths `wsize`, 4 and 8 for `CUU` per model |
| Module-size record (`ms_emx`) | `lang/*/comp/*.c` (e.g. `lang/cem/cemcom.ansi/code.c:89`) emit `C_ms_emx(word_size, pointer_size)` into the `.k` stream | — | the record carries both numbers, so a frontend already *states* `4/8` |
| Optimizer (`util/ego`) | `share/go.c:44-46` accepts `ps == ws` or `ps == 2*ws` only; the per-arch `descr/em44.descr` hard-codes `word_size = 4; pointer_size = 4;` | — | `ra/ra_xform.c:94-115` already has a `psize == 2*wsize` branch (loads `ldl`, two-word replacement) |
| Peephole (`util/opt` -> `em_opt`, `em_opt2`) | model-agnostic: sizes come from the instruction arguments and the `-m` machine descriptor | — | values are host `long` |
| Code generators (`util/ncgg`, `util/mcgg`, `mach/*`) | `ncgg/subr.c:235-236` reads `EM_WSIZE` and `EM_PSIZE`, but `pointersize` is declared (`var.c:20`) and **never used** anywhere in `util/ncgg`; every backend table therefore hard-codes 4-byte addressing (i386, m68020, powerpc, sparc, vc4, thumb, arm) | — | register classes can be declared `wordsize` or `2*wordsize` (`subr.c:278-280`), so an 8-byte pointer register class is expressible |
| EM assembler (`util/ass`, installed as `em_ass`) | `assci.c:472` `fatal("Illegal pointer size")` unless the module's `ms_emx` says 2 or 4; `assrl.c:140` writes `ptrsize` into a 16-bit header field and `assrl.c:143` writes psize-wide header words, so an 8 only has to pass the check | `ass00.h:74` `typedef long cons_t`: a host `long`, 8 bytes here | the loader path (`RELADR`/`RELGLO`, `assrl.c:170-200`) already adds a `ptrsize`-wide addend |
| EM interpreter (`util/int`, installed as `em_int`) | `read.c:81-93` refuses any `word size/pointer size` combination except 2/2, 2/4, 4/4 — this is the single clearest gate | — | `global.h:21` makes the EM address `unsigned long` (64 bits on the hosts we care about); values are `long`, so 8-byte push/pop already works |
| Object format (`h/out.h`, `modules/src/object`) | `os_base os_size os_foff os_flen os_lign` and `or_addr`, `on_valu`, `oh_nemit`, `oh_nchar` are `uint32_t` (`out.h:23,35-39,46,58`); relocation kinds stop at `RELO4` plus arch-specific fixups (`out.h:64-77`) | the I/O layer has `rd_int4`/`wr_int4` only — no 8-byte accessor | — |
| Linker (`util/led`, installed as `em_led`) | `relocate.c:216-237` and `453-487` switch on `RELSZ` and know `RELO1/2/4` and five arch fixups; `read4`/`write4` return `uint32_t` | host-side indices are `size_t` (`memory.h:32`), so the *linker* is not limited, only the file format | — |
| Executable writers | `util/amisc/aelflod.c` is ELF32 (`uint32_t` offsets, `elfmachine = EM_386`); `plat/osx/cvmach/cvmach.c` writes `MH_MAGIC` (32-bit Mach-O) and knows `CPU_TYPE_X86`/`CPU_TYPE_POWERPC` only; the Windows PE writer (`apelod`) is not in this tree (it belongs to the unmerged `win32` branch) | — | — |
| C library headers (`lang/cem/libcc.ansi/headers`) | `stdint.h:72-90`: "Pointers can be either 16 or 32 bits" — `#if _EM_PSIZE == 2 ... #else` with a 32-bit `intptr_t uintptr_t ptrdiff_t size_t ssize_t`; there is no `_EM_PSIZE == 8` case | same lines: `size_t` is the pointer type by construction, so it becomes 32-bit by accident of the missing branch | `setjmp.h` sizes its buffer from real pointers; `sys/malloc/malloc.c` uses `size_t`/`uintptr_t`/`INTPTR_MAX` and is width-agnostic given correct headers |
| Other runtime libraries | `lang/pc/libpc/wri.c:27` and `lang/basic/lib/random.c:27`, `lang/cem/libcc/gen/rand.c:7` are the only `EM_WSIZE == 4` conditionals in the runtimes; everything else is EM assembly with explicit sizes | — | libpc/libm2 address arithmetic is EM-level, so it follows the model |
| System-call layer (`plat/*/libsys`) | one hand-written `_syscall.s` per target (`plat/linux386/libsys/_syscall.s`), so each 64-bit OS needs its own | — | — |

## What already carries 64-bit values (W64-1, on `main`)

* `util/int` implements 8-byte integer arithmetic, comparison, division and
  the conversions `CII CIU CUI CUU CUF CFI CFU` for EM22/24/44 images;
  `doc/EM64-VALUES-2026-12-03.md` and `doc/EM64-QUALIFICATION-2026-12-04.md`
  hold the receipts, `tests/wide-integers/` the byte-level gates.
* The C frontend on `linux386`/`linux68k` selects `long long` (8 bytes) with
  `-Vrq8.4n1`; `scripts/test-native-numerics.py --require-long-bits=64`
  qualifies host-side formatting/arithmetic, and `tests/wide-integers`
  qualifies target `long long` on 32-bit-pointer targets.
* `em_ass` accepts an eight-byte data initializer today: `con
  -9223372036854775808I8` and `con 4294967295U8` both assemble, as does
  `ldc 1234567890123456789` as a code operand (tested, `NOTES-WIDE.md`
  M1-4). The earlier refusal recorded in `doc/W64-EM-TRANSPORT-2026-12-03.md`
  ("Size of initializer exceeds loader capability") was measured on
  predecessor `4a8ea8ca` and no longer reproduces at this branch base.
* None of the above widens an address: `long long x;` is 8 bytes on a
  4-byte-pointer target, `sizeof(void *)` stays 4.

## Consequences for a wide model

1. `h/em_table` is the wrong place to look for a "64-bit mnemonic set": the
   mnemonic names are width-agnostic and the pointer width lives in
   `ms_emx` / the descriptor. The spec is therefore about **record and
   relocation layouts**, plus the list of pointer-sized instructions above.
2. Only two numbers change in the instruction stream: the `ms_emx` pair and
   the `VERSION`/flag word in the loadfile header. Everything else that has
   to change is tooling and backend.
3. `sizeof(size_t) == sizeof(void *)` is a *header* property today with no
   8-byte branch, so any wide model starts by failing to declare its own
   `size_t`. That is the cheapest first artefact.
4. `util/int/read.c` and `util/ass/assci.c` are one-line gates but they are
   deliberately conservative; opening them without a versioned flag would
   silently accept images that the rest of the toolchain cannot interpret.
