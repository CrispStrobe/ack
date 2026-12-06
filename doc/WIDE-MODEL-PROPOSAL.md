# The smallest EM model that reaches x86-64, AArch64 and win64

This is the P2-3 (W64-2) proposal. It answers one question: what is the
smallest change to the EM model that lets ACK emit **native** code for
Linux x86-64, Linux AArch64, macOS arm64/x86-64 and Windows x64 — and what
does each stage cost. Numbers marked *(estimate)* are engineering judgement,
not measurements; everything else cites the tree (this branch base,
`efb40a6bd`).

## What the targets actually require

| Target | Data model | int | long | pointer | Notes |
| --- | --- | --- | --- | --- | --- |
| Linux x86-64 (SysV) | LP64 | 4 | 8 | 8 | 16-byte stack alignment at calls |
| Linux AArch64 (AAPCS64) | LP64 | 4 | 8 | 8 | 16-byte SP, 8-byte min struct align |
| macOS arm64 / x86-64 | LP64 | 4 | 8 | 8 | Mach-O 64, ad-hoc signature |
| Windows x64 | LLP64 | 4 | **4** | 8 | `long long` is 8; `%ld` is 32-bit |

Two consequences that decide the model:

1. All four need an **8-byte pointer**. None of them needs a 64-bit "natural
   word": in every one, `int` is 4 bytes and the machine word (the thing EM
   calls `w`) is 8 bytes only because the registers are.
2. Windows needs `long` = 4 while Linux needs `long` = 8. That difference
   must live in the **platform descriptor** (`-Vl4.4` vs `-Vl8.8`), not in
   the EM model, or the same model cannot serve both.

## Option A — wide EM44: `w = 4`, `p = 8` ("EM44W")

Keep the EM word at 4 bytes; make the EM address 8 bytes. C sizes are then
chosen per platform: Linux/macOS `-Vi4.4l8.8p8.8`, Windows `-Vi4.4l4.4p8.8`.

Why this is the smallest option:

* **It is the next step in an existing series, not a new mechanism.** The
  toolchain already ships `w=2, p=4`: `plat/em24/descr` and
  `plat/minix68k/descr` are 2/4 models, `util/ego/share/go.c:44-46`
  explicitly accepts `ps == 2*ws`, `util/ego/ra/ra_xform.c:94-115` has the
  `psize == 2*wsize` branch (`ldl` two-word loads), and `util/int` handles
  pointer-sized stack items via `psize`. 4/8 is the same relationship one
  step up, and it needs no new stack-item class.
* **The instruction set does not change.** Pointer operands are already a
  distinct class (`p` in `h/em_table.doc`): 32 of the 145 mnemonic rows
  take or produce one. Widening `p` changes how many bytes move, not what
  the opcode means or how it is encoded. No new mnemonic, no renumbering,
  no compact-encoding change.
* **Every 32-bit target is untouched.** Word-sized instructions (`w`) keep
  moving 4 bytes, so EM22/EM24/EM44 images, the peepholes, the ego
  descriptors and all 23 existing platforms keep their current semantics.
* **The C frontend already speaks it.** `-V` is a free-form size list
  (`lang/cem/cemcom.ansi/options.c:130-200`); `-Vp8.8` and `-Vl8.8` are
  accepted today. What has to change is one invariant (see "where it hurts").

Option A costs: a new pointer width in the object format and in every place
that assumes "a pointer is one word".

## Option B — "EM64": `w = 8`, `p = 8`

Make both the word and the address 8 bytes.

This is *not* smaller. Changing `w` changes:

* every word-sized instruction's payload and stack effect (`w` is the
  default size of almost all arithmetic: `adi`, `and`, `cmi`, `loc`, `lol`,
  `stl` ...), so the compact encoder, both peepholes, the ego descriptors
  and the `libem` runtime helpers need re-qualification for a second word
  width;
* the meaning of `int`: `int_size == word_size` is enforced
  (`main.c:240`), so `w=8` forces `int` = 8 bytes = ILP64, which **no**
  target in scope uses — not even Win64;
* the EM byte code itself: an image would need its word width in the header
  (it already is: `mes 2,w,p`), so 4-byte-word and 8-byte-word images would
  be two semantics for the same opcodes, doubling every test matrix.

`w=8` would only be right if we wanted `int` to be 64 bits (ILP64) or if EM
were being replaced anyway. Neither is true. **Recommendation: Option A.**

## Option C — keep 32-bit pointers in a 64-bit process (x32 / AArch64 ILP32)

Both Linux ABIs exist (x86-64 `x32`, AArch64 `ilp32`). They avoid the wide
model entirely: `sizeof(void*) == 4`, only the ISA changes. Rejected because
(a) Windows x64 has no such ABI, so one of the three target groups stays
unreachable; (b) both Linux ABIs are deprecated/unsupported in mainline
distributions and glibc builds, so "runs on Linux x86-64" would be a
technicality; (c) it still needs a full x86-64/AArch64 backend, i.e. the
dominant cost is unchanged.

## What changes, per file group

### `ack.out` — the object format (`h/out.h`)

The header, section and symbol records are `uint32_t`
(`out.h:23,35-39,46,58`). For a ≤4 GB image those stay valid; only the
*contents* of a pointer slot become 8 bytes. Minimal change:

* one flag bit in `oh_flags` marking "8-byte pointer slots"
  (`HF_WIDE`, e.g. `0x0010`; today only `HF_LINK 0x0004` and
  `HF_8086 0x0008` are used) and a `oh_stamp` bump so an old reader refuses
  a wide object instead of misreading it;
* one new relocation kind `RELO8` (11) in the `RELSZ` field, to be written
  where an 8-byte pointer slot is patched;
* documented limit: an image whose text+data exceeds 2^32 bytes is refused
  with a diagnostic. That is honest and cheap; a 64-bit `outhead` is a
  separable, larger project.
* `modules/src/object` needs **no** 8-byte accessor for this: relocation
  addends live in the section bytes, and the record fields stay 32-bit.
  (`ar_hdr` member offsets are 4-byte too, so an archive member is capped
  the same way.)

### `led`

`util/led/relocate.c:210-240` (`getvalu`) and `:450-490` (`putvalu`) switch
on `RELSZ`; `read4`/`write4` return `uint32_t`. Adding `RELO8` means:

* `read8`/`write8` with the same `RELBR`/`RELWR` byte-order handling;
* a 64-bit `valu` local type (`uint64_t`), since `getvalu` currently cannot
  represent an address above 4 GB. The *existing* kinds keep truncating to
  32 bits exactly as now, so a mis-emitted `RELO4` in a wide image still
  fails loudly on the overflow check;
* `or_addr` (offset inside the section) stays 32-bit — the section is
  capped, not the address *value*.

Everything else in `led` is host-side and already 64-bit clean
(`memory.h:32` `typedef size_t ind_t`).

### Relocation kinds — who has to emit `RELO8`

Nobody, in the existing tree. All 22 `mach/*/as` assemble 32-bit targets and
keep emitting `RELO4`. `RELO8` is produced only by the new backend's
assembler. That is what keeps this option small: a *new* consumer of a new
kind rather than a change to 22 shared assemblers.

### `libc`, `libpc`, `libm2` data models

* `libc` (`lang/cem/libcc.ansi/headers/stdint.h:72-90`): add the missing
  `#elif _EM_PSIZE == 8` branch for `intptr_t`, `uintptr_t`, `ptrdiff_t`,
  `size_t`, `ssize_t` and their limits. Today the header has only 2 and 4
  and says so in a comment ("Pointers can be either 16 or 32 bits").
* `libc` runtime: `sbrk`/`brk` take a pointer-sized argument in
  `plat/*/libsys`; `printf`/`scanf` need the `ll` and `z` length modifiers
  (measured gap: on today's em44 `printf("%lld\n", x)` prints `ld`), and
  `malloc`/`qsort`/`memcpy` are already written in `size_t` and follow the
  header.
* `libpc`: Pascal `integer` is the EM word (4), so only pointer-typed
  objects change. `libpc/wri.c:27` and `libbasic/lib/random.c:27` are the
  only `EM_WSIZE == 4` conditionals; both keep working at `w=4`.
* `libm2`: `SYSTEM.ADDRESS` and the I/O module's pointer-sized globals
  follow the model; a grep of the 24 files under `lang/m2/libm2` found no
  `EM_WSIZE == 4`-style size conditional (the runtime is written in
  Modula-2 and EM assembly with explicit sizes).

### `descr` and `cg` for a 64-bit address space

* A new platform descriptor, e.g. `plat/linuxamd64/descr`: `w=4`, `p=8`,
  `ALIGN=-a0:8 -a1:8 -a2:8 -a3:8` (AAPCS64/SysV want 8-byte pointer and
  16-byte stack alignment), `CC_ALIGN=-Vq8.8` and, on Windows only,
  `-Vl4.4`.
* A new ego descriptor `util/ego/descr/<arch>.descr` with
  `word_size = 4; pointer_size = 8;` — the schema validator already allows
  it (`go.c:44-46`); the `register_allocation` section describes the new
  register file.
* A new backend. `util/ncgg/subr.c:235-236` reads `EM_WSIZE` **and**
  `EM_PSIZE`, but `pointersize` is never used (`util/ncgg/var.c:20` is the
  only other occurrence), and register classes can be `wordsize` or
  `2*wordsize` (`subr.c:278-280`). So the shape exists; the table, the
  encoders and the ABI do not. On x86-64, RIP-relative addressing and
  sign-extended 32-bit displacements mean most patterns stay 4-byte; only
  `adp`/`ads`/`lar`/`lxl`/`lol`-style pointer values and `RELO8` slots are 8.
* On i386 there is no honest way to widen pointers (no 64-bit registers), so
  the existing `mach/i386` backend is not "ported" — x86-64 is a new backend
  that can share the assembler helpers and the instruction-selection table
  style.

## Per-stage estimate (one experienced engineer, tests included)

| Stage | Work | Estimate |
| --- | --- | --- |
| Spec + versioning decision (`h/out.h`, docs) | flag, `RELO8`, stamp, refusal rules | 2-3 days |
| `util/ass` (`em_ass`) | accept `psize=8` behind the wide flag; 8-byte `RELADR`/`RELGLO` addends; tests | 1 week |
| `util/int` (`em_int`) | open the 2/4 whitelist for flagged wide images; audit address arithmetic; bounded >2 GB test | 1 week |
| `h/out.h` + `util/led` | `RELO8`, 64-bit `valu`, overflow diagnostics, reader tests | 2-3 weeks |
| `util/ego` | `pointer_size=8` descriptor, audit `cs`/`ra`/`sr` at `ps=2*ws`, new descr validator entries | 2 weeks |
| `util/opt` (`em_opt`, `em_opt2`) | re-generate peepholes for the new `-m` descriptor; no code change expected | 3-5 days |
| C frontend | `pa_type` for LLP64, pointer-difference width, 8-byte struct alignment, regression on 23 targets | 1-2 weeks |
| x86-64 backend (`ncgg` table + `mach.c` + `as` + `libem` + `libend` + `libsys` + boot) | new; `mach/i386` (ncg table + `as`) is 5,020 lines today and the runtime parts are separate | 5-8 weeks |
| AArch64 backend (same, from `mach/arm` as prior art) | new | 5-8 weeks |
| ELF64 loader (`aelflod` today is ELF32) | new writer, ~1 kLOC | 1-2 weeks |
| Mach-O 64 / PE32+ writers | new, `cvmach` is `MH_MAGIC`-only | 1-2 weeks each |
| libc/libpc/libm2 + per-OS `libsys` | headers, printf length modifiers, syscall stubs | 2-4 weeks |
| Qualification (matrix cells, emulator runs, receipts) | continuous | +20-30% |

So the *model* is roughly 8-12 weeks of shared-toolchain work, and each
native64 target after that is 6-10 weeks dominated by its backend and OS
surface. Nothing in the model work blocks a W64-1 or EM44 release.

## The four places that will hurt

1. **`h/out.h` is included by 81 source files in more than 20 directories**
   (`util/led` 16, `modules/src/object` 12, `util/amisc` 6, `util/ceg` 19,
   plus three dozen per-target `as`/`ce`/`cv`/`dl` programs). A wide flag is
   a second code path in shared, load-bearing code, and every consumer needs
   a refusal test for the case it does not implement. This is where "a small
   change" stops being small.
2. **The frontend's size invariants, one of which forbids LLP64.**
   `main.c:232-237` requires `pointer_size == int_size` or
   `pointer_size == long_size`. Win64 is `int=4, long=4, pointer=8`:
   *neither*. `pa_type` must be allowed to be `lnglng` (and pointer
   differences must then be 8 bytes), and `main.c:240` still forces
   `int_size == word_size`, which is fine for `w=4` but has to be verified
   against all four `-V` combinations. Small patch, wide blast radius: every
   `int_size != pointer_size` branch in `arith.c`, `ch3bin.c` and `blocks.c`
   becomes live in a new way.
3. **There is no 8-byte-address backend, and `ncgg` will not give you one.**
   `pointersize` is read and unused; each backend must implement 8-byte
   `adp`/`ads`/`lar`, 8-byte local loads/stores, and `RELO8` emission. Two
   backends (x86-64, AArch64) plus two more (win64 can share x86-64 code
   selection but not its ABI) dominate the whole project. The wide model is
   necessary but nowhere near sufficient.
4. **Each OS is a separate ABI deliverable.** ELF64, Mach-O 64 with ad-hoc
   signatures, PE32+ with a 64-bit IAT and `.pdata`/`.xdata` unwinding, plus
   per-OS `libsys`, startup and `setjmp`. The `win32` work on branch commit
   `b5f1c8220` (not merged into this tree) lists twelve open items for
   *PE32*; a 64-bit Windows port inherits them and adds eight-byte IAT slots
   and unwind tables.

## What would have to be true to pick Option B instead

Pick `w = 8` (`p = 8`) if, and only if, at least one of these holds:

* the required C model is ILP64 (`int` = 8) — no target in scope wants it;
* EM itself is being replaced or forked, so re-qualifying a second word
  width costs nothing;
* a target's ISA cannot address memory usefully with a 4-byte index/word
  (none of x86-64, AArch64, PE32+ is like this).

Absent those, `w=8` pays re-qualification of every 32-bit target for a
property none of the three target groups needs.
