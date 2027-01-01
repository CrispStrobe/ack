# ACK documentation index

Use the [documentation guide](README.md) for a first build, language
examples and runner selection. This index covers the original Vrije
Universiteit manuals, their Markdown conversions and engineering notes
from this fork. Many `.doc`, `.nr` and manual-page files contain roff source.

**Current** entries describe the maintained interface. **Partly outdated**
entries may refer to older options, sizes or file names. **Historical**
entries describe a particular revision or retired component. Check the
[target guide](TARGET-SUPPORT.md) and [delivery history](../HISTORY.md)
when choosing a compiler or runtime for a new project.

[Man pages](#man-pages) · [White papers](#white-papers) ·
[Engineering notes](#engineering-notes) · [Plans, workflows and release
documents](#plans-workflows-and-release-documents) · [Other material](#other-material)

## Man pages

Man pages live next to the code they document and are installed by the
per-component `build.py`. Sizes are section 1 (user commands), 5 (file
formats), 6 (games/tools — ACK installs its development tools there).

### The driver and the EM tools

| Page | Tool | Description | Status |
| --- | --- | --- | --- |
| [util/ack/ack.1.X](../util/ack/ack.1.X) | `ack` | The driver: options, language/target selection, transformation table, environment variables. | partly outdated |
| [util/ass/em_ass.6](../util/ass/em_ass.6) | `em_ass` | EM assembler and EM loader (`e.out` producer). | partly outdated |
| [util/led/led.6](../util/led/led.6) | `led` | Link editor for `ack.out` object files. | partly outdated |
| [util/led/ack.out.5](../util/led/ack.out.5) | `ack.out` | Object-file and executable format. | partly outdated |
| [util/int/int.1](../util/int/int.1) | `int` | Full EM interpreter: options, monitor calls, traps, line stops. | current |
| [util/misc/em_decode.6](../util/misc/em_decode.6) | `em_decode`, `em_encode` | Convert between compact and readable EM. | current |
| [util/misc/esize.1](../util/misc/esize.1) | `esize` | Print sizes from an `e.out` header. Source only: `util/misc/build.py` installs `em_decode`/`em_encode`, not `esize`. | historical |
| [util/opt/em_opt.6](../util/opt/em_opt.6) | `em_opt` | EM peephole optimizer. | partly outdated |
| [modules/src/em_opt/em_nopt.6](../modules/src/em_opt/em_nopt.6) | `em_nopt` | Older EM peephole optimizer (source kept, not built). | historical |
| [mach/mantra/int/em.1](../mach/mantra/int/em.1), [mach/pdp/int/em.1](../mach/pdp/int/em.1) | `em` | Calling program for the compact EM interpreters. | historical |
| [mach/pdp/int/eminform.1](../mach/pdp/int/eminform.1) | `eminform` | Turn interpreter runtime information into readable form. | historical |
| [util/ncgg/ncgg.6](../util/ncgg/ncgg.6) | `cgg` | NCG code-table translator (builds `ncg` from `table`). | current |
| [man/em_ncg.6](../man/em_ncg.6) | `em_ncg` | EM-to-assembly code translator (NCG family). | partly outdated |
| [man/em_cg.6](../man/em_cg.6) | `em_cg` | Old table-driven EM-to-assembly translator. | historical |
| [man/uni_ass.6](../man/uni_ass.6) | `uni_ass` | Universal assembler framework. | partly outdated |

### Front ends

| Page | Tool | Description | Status |
| --- | --- | --- | --- |
| [lang/cem/cemcom.ansi/cemcom.ansi.1](../lang/cem/cemcom.ansi/cemcom.ansi.1) | `em_cemcom.ansi` | ANSI C to EM compiler. | current |
| [lang/cem/cemcom/cemcom.1](../lang/cem/cemcom/cemcom.1) | `em_cemcom` | K&R C to EM compiler. | partly outdated |
| [lang/cem/cpp.ansi/ncpp.6](../lang/cem/cpp.ansi/ncpp.6) | `cpp.ansi` | ANSI C preprocessor. | current |
| [lang/cem/lint/lpass2/lint.1](../lang/cem/lint/lpass2/lint.1) | `lint` | C program checker. | partly outdated |
| [lang/pc/comp/em_pc.6](../lang/pc/comp/em_pc.6) | `em_pc` | Pascal compiler. | current |
| [lang/m2/comp/em_m2.6](../lang/m2/comp/em_m2.6) | `em_m2` | Modula-2 compiler. | current |
| [lang/m2/comp/modula-2.1](../lang/m2/comp/modula-2.1) | `Modula-2` | Alternate Modula-2 manual page. | partly outdated |
| [lang/m2/m2mm/m2mm.1](../lang/m2/m2mm/m2mm.1) | `m2mm` | Modula-2 makefile generator. | partly outdated |
| [lang/fortran/comp/f2c.1](../lang/fortran/comp/f2c.1), [f2c.6](../lang/fortran/comp/f2c.6) | `f2c` | Fortran 77 to C/EM converter. | partly outdated |
| [lang/a68s/a68s.1](../lang/a68s/a68s.1) | `a68s`, `indent68` | Algol 68S compiler. | current |
| [fast/driver/afcc.1](../fast/driver/afcc.1) | `afcc` | "Fast" C compiler driver (source kept, not built). | historical |
| [fast/driver/afm2.1](../fast/driver/afm2.1) | `afm2` | "Fast" Modula-2 compiler driver (not built). | historical |
| [fast/driver/afpc.1](../fast/driver/afpc.1) | `afpc` | "Fast" Pascal compiler driver (not built). | historical |
| [fcc/driver/fcc.1](../fcc/driver/fcc.1) | `fcc` | Fast CC-compatible C compiler driver (not built). | historical |
| [util/LLgen/doc/LLgen.1](../util/LLgen/doc/LLgen.1) | `LLgen` | Extended LL(1) parser generator. | current |

### Assemblers

The `man/*_as.6` pages document the universal-assembler family. Only the
assemblers for targets that are still built are installed; see
[ARCHITECTURE.md](ARCHITECTURE.md) for the current list.

| Page | Tool | Description | Status |
| --- | --- | --- | --- |
| [man/i386_as.6](../man/i386_as.6) | `i386_as` | Intel 80386 assembler. | current |
| [man/m68020_as.6](../man/m68020_as.6) | `m68k2_as` | Motorola 68000/68020 assembler. | current |
| [man/powerpc_as.6](../man/powerpc_as.6) | `powerpc_as` | PowerPC assembler. | current |
| [man/i80_as.6](../man/i80_as.6) | `8080_as` | Intel 8080/8085 assembler. | partly outdated |
| [man/vc4_as.6](../man/vc4_as.6) | `vc4_as` | Broadcom VideoCore IV assembler. | partly outdated |
| [man/z80_as.6](../man/z80_as.6) | `z80_as` | Zilog Z80 assembler. | historical |
| [man/i86_as.6](../man/i86_as.6) | `i86_as` | Intel 8086 assembler. | historical |
| [man/pdp_as.6](../man/pdp_as.6) | `pdp_as` | PDP-11 assembler. | historical |
| [man/ns_as.6](../man/ns_as.6) | `ns_as` | National Semiconductor 16032 assembler. | historical |
| [man/z8000_as.6](../man/z8000_as.6) | `z8000_as` | Zilog Z8000 assembler. | historical |
| [man/6500_as.6](../man/6500_as.6) | `6500_as` | Mostek 6500 (6502) assembler. | historical |
| [man/6800_as.6](../man/6800_as.6) | `6800_as` | Motorola 6800 assembler. | historical |
| [man/6805_as.6](../man/6805_as.6) | `6805_as` | Motorola 6805 assembler. | historical |
| [man/6809_as.6](../man/6809_as.6) | `6809_as` | Motorola 6809 assembler. | historical |

### Object utilities

| Page | Tool | Description | Status |
| --- | --- | --- | --- |
| [util/amisc/anm.1](../util/amisc/anm.1) | `anm` | Print the name list of an ACK object file. | current |
| [util/amisc/ashow.1](../util/amisc/ashow.1) | `ashow` | Dump an ACK object file in human-readable form. | current |
| [util/amisc/asize.1](../util/amisc/asize.1) | `asize` | Print the size of an ACK object file. | current |
| [util/amisc/astrip.1](../util/amisc/astrip.1) | `astrip` | Remove symbols and relocation from an object file. | current |
| [util/amisc/aelflod.1](../util/amisc/aelflod.1) | `aelflod` | ACK ELF loader. | current |
| [util/amisc/aslod.1](../util/amisc/aslod.1) | `aslod` | ACK simple loader. | partly outdated |
| [util/arch/aal.1](../util/arch/aal.1) | `aal` | Archive and library maintainer (the built name). | current |
| [util/arch/arch.1](../util/arch/arch.1) | `arch` | Archive maintainer (historical name of `aal`). | historical |
| [util/arch/arch.5](../util/arch/arch.5) | `arch` | Archive file format. | partly outdated |
| [util/cmisc/cid.1](../util/cmisc/cid.1) | `cid` | Rename identifiers outside comments and strings. | historical |
| [util/cmisc/prid.1](../util/cmisc/prid.1) | `prid` | Print identifiers longer than a given length. | historical |
| [util/cmisc/cclash.1](../util/cmisc/cclash.1) | `cclash` | Report clashing identifiers (case-insensitive hosts). | historical |
| [util/cmisc/mkdep.1](../util/cmisc/mkdep.1) | `mkdep` | Dependency generator for C. | historical |
| [util/cmisc/tabgen.1](../util/cmisc/tabgen.1) | `tabgen` | Table generator for C (used by the build). | partly outdated |
| [util/grind/grind.1](../util/grind/grind.1) | `grind` | Source-level debugger. | historical |
| [plat/osx/cvmach/cvmach.6](../plat/osx/cvmach/cvmach.6) | `cvmach` | Convert `ack.out` to Mach-O. | partly outdated |

### Library man pages

The `modules/src` runtime-support libraries are documented in section 3; the
target libraries in section 7. These are the interfaces front ends and back
ends are written against.

| Page | Library | Description | Status |
| --- | --- | --- | --- |
| [modules/src/alloc/alloc.3](../modules/src/alloc/alloc.3) | `alloc` | `Malloc`/`Salloc`/`Realloc` and the `st_alloc` string table. | current |
| [modules/src/system/system.3](../modules/src/system/system.3) | `system` | Portable system-call interface (`sys_filesize`, `sys_lock`, ...). | current |
| [modules/src/string/string.3](../modules/src/string/string.3) | `string` | `long2str`, `str2long` and friends. | current |
| [modules/src/idf/idf.3](../modules/src/idf/idf.3) | `idf` | Identifier list module. | current |
| [modules/src/input/input.3](../modules/src/input/input.3) | `input` | Buffered input with push-back. | current |
| [modules/src/object/object.3](../modules/src/object/object.3) | `object` | Reading and writing `ack.out` object files. | current |
| [modules/src/read_em/read_em.3](../modules/src/read_em/read_em.3) | `read_em` | Reading compact/readable EM. | current |
| [modules/src/em_mes/em_mes.3](../modules/src/em_mes/em_mes.3) | `em_mes` | Generating EM messages (`mes`). | current |
| [modules/src/em_opt/em_opt.3](../modules/src/em_opt/em_opt.3) | `em_opt` | Calling the EM peephole optimizer from a front end. | partly outdated |
| [modules/src/flt_arith/flt_arith.3](../modules/src/flt_arith/flt_arith.3) | `flt_arith` | High-precision floating point for constant folding. | current |
| [man/libmon.7](../man/libmon.7) | `libmon` | The monitor-call library. | partly outdated |
| [man/libpc.7](../man/libpc.7) | `libpc` | The Pascal runtime library. | partly outdated |
| [man/pc_prlib.7](../man/pc_prlib.7) | `libpc` | The Pascal print/read library. | partly outdated |

## White papers

The ACK 5.5-era papers. The troff sources stay where they are; readable
Markdown conversions live in [papers/](papers/README.md), each with a "Status in
this fork" box stating what was verified against this tree.

| Source | Converted | Title | Status |
| --- | --- | --- | --- |
| [ack.doc](ack.doc) | [papers/ack.md](papers/ack.md) | Ack description file reference manual (Ed Keizer). | partly outdated |
| [em/](em/) | [papers/em.md](papers/em.md) | The EM assembly language, abstract machine and message formats. | partly outdated |
| [ncg.doc](ncg.doc) | [papers/ncg.md](papers/ncg.md) | The new (table-driven) code generator. | current |
| [cg.doc](cg.doc) | [papers/cg.md](papers/cg.md) | The old (table-driven) code generator manual; still used by `plat/pdpv7`. | partly outdated |
| [peep.doc](peep.doc) | [papers/peep.md](papers/peep.md) | Peephole optimization on EM (pre-`em_opt`). | historical |
| [nopt.doc](nopt.doc) | [papers/nopt.md](papers/nopt.md) | The EM peephole optimizer (`em_opt`). | partly outdated |
| [ego/](ego/) | [papers/ego.md](papers/ego.md) | The EM global optimizer: its phases and description files. | partly outdated |
| [top/](top/) | [papers/top.md](papers/top.md) | The ACK target optimizer. | partly outdated |
| [ceg/](ceg/) | [papers/ceg.md](papers/ceg.md) | The code expander generator. | historical |
| [regadd.doc](regadd.doc) | [papers/regadd.md](papers/regadd.md) | Adding register variables to a code-generator table. | historical |
| [i80.doc](i80.doc) | [papers/i80.md](papers/i80.md) | The Intel 8080 back end. | partly outdated |
| [z80.doc](z80.doc) | [papers/z80.md](papers/z80.md) | The Z80 back end table. | historical |
| [6500.doc](6500.doc) | [papers/6500.md](papers/6500.md) | The Mostek 6500 back end. | historical |
| [m68020.doc](m68020.doc) | [papers/m68020.md](papers/m68020.md) | The Motorola 68020 back end. | partly outdated |
| [ansi_C.doc](ansi_C.doc) | [papers/ansi_C.md](papers/ansi_C.md) | The ANSI C compiler (K&R and ISO front ends). | partly outdated |
| [crefman.doc](crefman.doc) | [papers/crefman.md](papers/crefman.md) | C reference manual as implemented by ACK. | historical |
| [pcref.doc](pcref.doc) | [papers/pcref.md](papers/pcref.md) | Pascal reference manual as implemented by ACK. | historical |
| [pascal/](pascal/) | [papers/pascal.md](papers/pascal.md) | The ACK Pascal compiler manual. | partly outdated |
| [basic.doc](basic.doc) | [papers/basic.md](papers/basic.md) | ACK BASIC: language and compiler. | partly outdated |
| [m2ref.doc](m2ref.doc) | [papers/m2ref.md](papers/m2ref.md) | Modula-2 reference as implemented by ACK. | partly outdated |
| [occam/](occam/) | [papers/occam.md](papers/occam.md) | An Occam compiler. | partly outdated |
| [int/](int/) | [papers/int.md](papers/int.md) | The EM interpreter. | partly outdated |
| [lint/](lint/) | [papers/lint.md](papers/lint.md) | Lint, a C program checker. | partly outdated |
| [LLgen/](LLgen/) | [papers/LLgen.md](papers/LLgen.md) | LLgen, an extended LL(1) parser generator. | partly outdated |
| [install.doc](install.doc) | [papers/install.md](papers/install.md) | Installing the Amsterdam Compiler Kit. | historical |
| [toolkit.doc](toolkit.doc) | [papers/toolkit.md](papers/toolkit.md) | A toolkit for the ACK (writing new front ends). | partly outdated |
| [val.doc](val.doc) | [papers/val.md](papers/val.md) | Pascal processor validation and conformance report. | historical |
| [v7bugs.doc](v7bugs.doc) | [papers/v7bugs.md](papers/v7bugs.md) | Additions and errata to the Version 7 manuals. | historical |

Not part of the 5.5 white-paper set but present in `doc/`: the SPARC back-end
report [`sparc/`](sparc/) (historical, no SPARC back end is built).

## Engineering notes

Dated, source-bound records written while doing the work. They are evidence,
not parallel roadmaps; do not rewrite them. Newest statements on a topic are
named in the description.

### Wasm and Brickwright

| Note | Description | Status |
| --- | --- | --- |
| [WASM.md](WASM.md) | The WebAssembly-hosted compiler: packages, worker API, target matrix, build commands. | current |
| [BRICKWRIGHT-PLAN.md](BRICKWRIGHT-PLAN.md) | Compiler pin, DOS/CP/M integration and evidence for Brickwright. | current |
| [EXTERNAL-EM.md](EXTERNAL-EM.md) | The EM22/EM44 ingress contract for foreign front ends, plus the full runner. | current |
| [FULL-EM-RUNNER.md](FULL-EM-RUNNER.md) | Standalone packages that execute a linked EM load image. | current |
| [WASM-DELIVERY-2026-12-02.md](WASM-DELIVERY-2026-12-02.md) | Delivery qualification at `4c9ee7a2`; newest whole-matrix delivery record. | partly outdated |
| [WASM-REMAINING-EXECUTION-PLAN.md](WASM-REMAINING-EXECUTION-PLAN.md) | The remaining hosted targets and the bounded MINIX68K pilot. | current |
| [WASM-DOS-MATRIX-2026-12-03.md](WASM-DOS-MATRIX-2026-12-03.md) | DOS86 execution matrix qualification. | current |
| [WASM-DOS-MATRIX-PLAN.md](WASM-DOS-MATRIX-PLAN.md) | The plan that produced the DOS86 matrix; now qualified. | partly outdated |
| [WASM-DOS386-MATRIX-2026-12-03.md](WASM-DOS386-MATRIX-2026-12-03.md) | DOS386 protected-mode execution matrix qualification. | current |
| [WASM-DOS386-LOADER-QUALIFICATION.md](WASM-DOS386-LOADER-QUALIFICATION.md) | DOS386 loader, FreeDOS child status and x87 execution checks. | current |
| [WASM-DOS386-MATRIX-PLAN.md](WASM-DOS386-MATRIX-PLAN.md) | Protected-mode scope and gates for the DOS386 cells. | partly outdated |
| [WASM-MINIX68K-PILOT-2026-12-03.md](WASM-MINIX68K-PILOT-2026-12-03.md) | 68000 loader, startup and message ABI pilot with executors. | current |
| [MINIX68K-ALGOL-BINARY64-PREFLIGHT.md](MINIX68K-ALGOL-BINARY64-PREFLIGHT.md) | Algol runtime allocation and 68000 F-line failure evidence. | current |
| [WASM-CPM-RUNNER-2026-11-30.md](WASM-CPM-RUNNER-2026-11-30.md) | Bounded CP/M execution in a worker plus the editor Run action. | partly outdated |
| [WASM-OFFLINE-2026-11-30.md](WASM-OFFLINE-2026-11-30.md) | Package caching and cold-browser startup for offline use. | partly outdated |
| [WASM-LANGUAGES-2026-11-30.md](WASM-LANGUAGES-2026-11-30.md) | Pascal, Modula-2 and BASIC qualification (four-language stage). | historical |
| [WASM-2026-11-30.md](WASM-2026-11-30.md) | The first C/CP/M Wasm host pilot. | historical |
| [WASM-TARGETS-2026-11-30.md](WASM-TARGETS-2026-11-30.md) | First target expansion; capacity/helper exclusions since removed. | historical |
| [WASM-RESTORATION-2026-11-30.md](WASM-RESTORATION-2026-11-30.md) | Restores excluded languages/runtimes, 78 → 127 pairs. | historical |
| [WASM-COMPLETION-2026-12-01.md](WASM-COMPLETION-2026-12-01.md) | Completes the maintained matrix (148 pairs). | historical |
| [WASM-MAIN-RECONCILIATION-2026-12-01.md](WASM-MAIN-RECONCILIATION-2026-12-01.md) | Reconciles the hosted candidate with PR #94. | historical |
| [WASM-RECOVERY-2026-12-01.md](WASM-RECOVERY-2026-12-01.md) | Recovers an interrupted qualification of `4d9cb494`. | historical |
| [WASM-REQUESTS-OFFLINE-2026-12-01.md](WASM-REQUESTS-OFFLINE-2026-12-01.md) | Input validation and offline completeness from PR #93. | historical |
| [WASM-EM-LIBRARIES-2026-12-01.md](WASM-EM-LIBRARIES-2026-12-01.md) | Library reproducibility: metadata, archive padding, regeneration gate. | partly outdated |
| [WASM-REBUILD-PROCESS-CLEANUP-2026-12-01.md](WASM-REBUILD-PROCESS-CLEANUP-2026-12-01.md) | Surviving-process defect in the EM rebuild, with controls. | partly outdated |
| [WASM-ARCHIVE-ORDER-2026-12-02.md](WASM-ARCHIVE-ORDER-2026-12-02.md) | Deterministic runtime-archive ordering (PR #121). | partly outdated |
| [WASM-CODE-MEMORY-RECONCILIATION-2026-12-01.md](WASM-CODE-MEMORY-RECONCILIATION-2026-12-01.md) | Integration of the i51 code-memory work (PR #96). | historical |
| [WASM-EM-INITIALIZERS-2026-12-01.md](WASM-EM-INITIALIZERS-2026-12-01.md) | Retained compiled IEEE-initializer regression (PR #98). | historical |
| [WASM-MIPS-REPRODUCIBILITY-2026-12-01.md](WASM-MIPS-REPRODUCIBILITY-2026-12-01.md) | Non-reproducible MIPS assembler generation, isolated and fixed. | historical |
| [WASM-I51.md](WASM-I51.md) | The `ack-i51.mjs` 8051/Z80 compatibility adapter. | partly outdated |

### EM, EM64 and data models

| Note | Description | Status |
| --- | --- | --- |
| [EGO-WORD-RECURRENCES.md](EGO-WORD-RECURRENCES.md) | Loop strength reduction and overflow checks in full EM, plus optional wrapping and direct multiplication in compact EMVM. | current |
| [EM64-QUALIFICATION-2026-12-04.md](EM64-QUALIFICATION-2026-12-04.md) | Reconciled SC01/W64 qualification: constants, unsigned arithmetic, i51 setjmp. | current |
| [EM64-VALUES-2026-12-03.md](EM64-VALUES-2026-12-03.md) | Exact64 constants and comparisons in full EM. | partly outdated |
| [EM64-UNSIGNED-2026-12-03.md](EM64-UNSIGNED-2026-12-03.md) | Full EM unsigned64 arithmetic. | partly outdated |
| [EM-FLOAT-CONVERSIONS.md](EM-FLOAT-CONVERSIONS.md) | Qualified full EM CFF widths, IEEE rounding, NaN and optimizer contracts. | current |
| [EM-FLOAT-INTEGER-CONVERSIONS.md](EM-FLOAT-INTEGER-CONVERSIONS.md) | Qualified full EM CFI/CFU widths, signed ranges, exact integer results and trap recovery. | current |
| [W64-INTEGER-BOUNDARIES-2026-12-03.md](W64-INTEGER-BOUNDARIES-2026-12-03.md) | C constant diagnostics and i386/m68020 long-long repairs. | partly outdated |
| [W64-EM-TRANSPORT-2026-12-03.md](W64-EM-TRANSPORT-2026-12-03.md) | Typed-constant transport and measured full-EM refusals. | partly outdated |
| [EM-MONITOR-EXTENSIONS.md](EM-MONITOR-EXTENSIONS.md) | The Version 7 monitor ABI preserved by the full interpreter. | current |
| [EM-IO-WIDTHS-2026-12-01.md](EM-IO-WIDTHS-2026-12-01.md) | `read`/`write` take pointer-sized `size_t`/`ssize_t`. | current |
| [TARGET-DATA-MODELS.md](TARGET-DATA-MODELS.md) | Generated table of EM word/pointer and C type sizes per target. | current |
| [EM24-FORTRAN-FILES-2026-12-01.md](EM24-FORTRAN-FILES-2026-12-01.md) | EM24 exclusive file creation in the Fortran runtime. | partly outdated |

### 8051 / STC and small boards

| Note | Description | Status |
| --- | --- | --- |
| [I51-PLAN.md](I51-PLAN.md) | The 8051/STC plan of record: backend, platforms, runtimes, assembler lane. | current |
| [I51-ASM.md](I51-ASM.md) | `scripts/i51asm`: ASM51/sdas8051/ACK syntax to HEX/binary. | current |
| [I51-REGALLOC.md](I51-REGALLOC.md) | Design sketch of the i51 register allocator. | current |
| [I51-PARITY.md](I51-PARITY.md) | Generated ACK-vs-SDCC parity sweep for `stc12`. | current |
| [I51-MATRIX-CAPACITY-2026-12-01.md](I51-MATRIX-CAPACITY-2026-12-01.md) | Which examples fit which 8051 RAM profile. | partly outdated |
| [I51-VOLATILE-SETJMP-2026-12-03.md](I51-VOLATILE-SETJMP-2026-12-03.md) | Volatile/setjmp repair on i51. | partly outdated |
| [I51-PR71-QUALIFICATION-2026-11-30.md](I51-PR71-QUALIFICATION-2026-11-30.md) | Qualification of the register-allocator integration. | historical |
| [I51-WASM-OUTPUT-2026-11-30.md](I51-WASM-OUTPUT-2026-11-30.md) | Portable-output repair for the Emscripten build. | historical |
| [SMALL-BOARD-RUNTIMES-2026-11-30.md](SMALL-BOARD-RUNTIMES-2026-11-30.md) | Language runtimes on small boards, pre-PR #71. | historical |
| [VC4-RUNTIME-2026-11-30.md](VC4-RUNTIME-2026-11-30.md) | Missing runtime helpers on the VideoCore IV target. | partly outdated |

### Algol 68

| Note | Description | Status |
| --- | --- | --- |
| [A68-REMAINING-MODELS-2026-12-01.md](A68-REMAINING-MODELS-2026-12-01.md) | Measured 2/2 and VideoCore boundaries for the restored front end. | current |
| [A68-EM24-NORMAL-2026-12-01.md](A68-EM24-NORMAL-2026-12-01.md) | Normal builds for the word-2/pointer-4 model. | historical |
| [A68-EM24-BOOTSTRAP-2026-12-01.md](A68-EM24-BOOTSTRAP-2026-12-01.md) | Genuine 2/4 bootstrap under the full EM interpreter. | historical |
| [A68-EM24-RUNTIME-2026-12-01.md](A68-EM24-RUNTIME-2026-12-01.md) | EM24 runtime qualification of all 16 cells. | historical |
| [A68-REAL-FRAMES-2026-12-01.md](A68-REAL-FRAMES-2026-12-01.md) | The 4/4 compiler emits real invocation frames. | historical |
| [A68-FRONTEND-RESTORATION-2026-11-30.md](A68-FRONTEND-RESTORATION-2026-11-30.md) | First working native Algol 68S front end on Linux i386. | historical |
| [A68-NATIVE-RUNTIME-RESTORATION-2026-11-30.md](A68-NATIVE-RUNTIME-RESTORATION-2026-11-30.md) | Rebuilt runtime and real execution. | historical |
| [A68-NORMAL-BUILD-2026-11-30.md](A68-NORMAL-BUILD-2026-11-30.md) | CPEM, tailor, init images and the nine-module compiler. | historical |
| [A68-PORTABLE-BOOTSTRAP-2026-11-30.md](A68-PORTABLE-BOOTSTRAP-2026-11-30.md) | Bootstrap through the native EM interpreter, no QEMU. | historical |
| [A68-BOOTSTRAP-PROBE-2026-11-30.md](A68-BOOTSTRAP-PROBE-2026-11-30.md) | The initial bounded investigation. | historical |
| [A68-TRANSPUT-2026-11-30.md](A68-TRANSPUT-2026-11-30.md) | Transput wrappers enter real procedures. | historical |
| [A68-PACKED-FIELD-REGRESSION-2026-11-30.md](A68-PACKED-FIELD-REGRESSION-2026-11-30.md) | CPEM packed-field alignment error and repair. | historical |

### Occam

| Note | Description | Status |
| --- | --- | --- |
| [OCCAM-RESTORE-2026-11-30.md](OCCAM-RESTORE-2026-11-30.md) | Restores the historical frontend and qualifies four Linux targets. | historical |
| [OCCAM-EM-2026-11-30.md](OCCAM-EM-2026-11-30.md) | File channels on the full EM22/EM44 monitor ABI. | partly outdated |
| [OCCAM-EMVM-HOST-2026-12-01.md](OCCAM-EMVM-HOST-2026-12-01.md) | Occam on the compact EM host. | partly outdated |
| [OCCAM-CPM-2026-12-01.md](OCCAM-CPM-2026-12-01.md) | CP/M Occam execution qualification. | current |
| [OCCAM-DOS-2026-12-01.md](OCCAM-DOS-2026-12-01.md) | DOS86/DOS386 Occam qualification. | current |
| [OCCAM-BARE-V7-2026-12-01.md](OCCAM-BARE-V7-2026-12-01.md) | Occam on pc86, z80bench and PDP V7. | current |
| [OCCAM-DARWIN-MINIX-2026-12-01.md](OCCAM-DARWIN-MINIX-2026-12-01.md) | Occam on osx386, osxppc and minix68k. | current |
| [OCCAM-RPI-2026-12-01.md](OCCAM-RPI-2026-12-01.md) | Occam on the Raspberry Pi VideoCore IV target. | current |
| [OCCAM-I51-2026-12-01.md](OCCAM-I51-2026-12-01.md) | Occam on the five maintained 8051 targets. | current |
| [OCCAM-RETAINED-EVIDENCE-2026-12-02.md](OCCAM-RETAINED-EVIDENCE-2026-12-02.md) | Why the retained-evidence gate was repaired. | partly outdated |

### Fortran, Pascal, BASIC, MIPS and PowerPC

| Note | Description | Status |
| --- | --- | --- |
| [PASCAL-DIALECT.md](PASCAL-DIALECT.md) | Supported ACK Pascal (`em_pc`/`libpc`) dialect, strict ISO 7185 mode, and gaps vs. FPC/Delphi/TP7/GPC. | current |
| [BASIC-DIALECT.md](BASIC-DIALECT.md) | Supported ACK BASIC (`em_bem`/`libbasic`) dialect and gaps vs. GW-BASIC/QBasic/FreeBASIC/QB64/ANSI Full BASIC. | current |
| [../NOTES-PC-DIALECT.md](../NOTES-PC-DIALECT.md) | Early `em_pc` Turbo-string/builtin bring-up log (superseded by `PASCAL-DIALECT.md`). | historical |
| [FORTRAN-NATIVE-2026-11-30.md](FORTRAN-NATIVE-2026-11-30.md) | Restored Fortran: 42 final artifacts over 21 targets. | partly outdated |
| [FORTRAN-STORAGE-2026-11-30.md](FORTRAN-STORAGE-2026-11-30.md) | Fortran runtime storage on constrained targets. | partly outdated |
| [MIPS-FORTRAN-RUNTIME-2026-11-30.md](MIPS-FORTRAN-RUNTIME-2026-11-30.md) | MIPS conversion plus the Fortran runtime suite at `-O0`/`-O1`. | partly outdated |
| [PASCAL-DIVISION-2026-11-30.md](PASCAL-DIVISION-2026-11-30.md) | Signed division and minimum integers under checked EM. | partly outdated |
| [PASCAL-POINTER-WIDTHS-2026-12-01.md](PASCAL-POINTER-WIDTHS-2026-12-01.md) | Saved and value-array pointer widths in the Pascal runtime. | partly outdated |
| [PPC-NARROW-STORES-2026-12-01.md](PPC-NARROW-STORES-2026-12-01.md) | PowerPC narrow stores defect and repair. | partly outdated |

### C and runtime correctness

| Note | Description | Status |
| --- | --- | --- |
| [IEEE-CONSTANTS-2026-11-30.md](IEEE-CONSTANTS-2026-11-30.md) | IEEE special values, signed zero and C comparisons. | partly outdated |
| [INTEGER-PRINTF-2026-11-30.md](INTEGER-PRINTF-2026-11-30.md) | Streamed precision and signed minima in `printf`. | partly outdated |
| [SCANF-INTEGER-FIELDS-2026-11-30.md](SCANF-INTEGER-FIELDS-2026-11-30.md) | Streaming integer fields in `scanf`. | partly outdated |
| [I80-RANGE-TRAPS-2026-12-01.md](I80-RANGE-TRAPS-2026-12-01.md) | Word-size range checks and resumable traps on the 8080 backend. | current |
| [I386-FRAME-REGRESSION-2026-11-30.md](I386-FRAME-REGRESSION-2026-11-30.md) | i386 NCG kept `lor 0` as a deferred EBP reference. | historical |
| [I386-SET-MEMBERSHIP-2026-11-30.md](I386-SET-MEMBERSHIP-2026-11-30.md) | i386 `inn` shifted without a bounds check. | historical |
| [MCG-HOL-2026-11-30.md](MCG-HOL-2026-11-30.md) | EM HOL and repeated initializers in MCG. | partly outdated |
| [MCG-MEMORY-2026-11-30.md](MCG-MEMORY-2026-11-30.md) | MCG scalar locals and optional storage. | historical |
| [MODULA2-IO-WIDTHS-2026-12-01.md](MODULA2-IO-WIDTHS-2026-12-01.md) | Modula-2 foreign I/O widths on all three EM models. | current |
| [POSIX-HEADERS-2026-12-01.md](POSIX-HEADERS-2026-12-01.md) | `termios.h`/`dirent.h` and why `sys/mman.h` needs stubs. | current |
| [HOST-WIDTHS.md](HOST-WIDTHS.md) | LP64, LLP64 and wasm32 field checks, archive positions and native symbol display. | current |
| [HOST-TEMPFILES.md](HOST-TEMPFILES.md) | Temporary-directory requirements and cleanup. | current |
| [WCHAR-ABI.md](WCHAR-ABI.md) | Why `wchar_t` stays byte-sized; what a 4-byte ABI needs. | current |

### Audits and reviews

| Note | Description | Status |
| --- | --- | --- |
| [HOST-INITIALIZATION-REVIEW.md](HOST-INITIALIZATION-REVIEW.md) | Control-flow review of the remaining 2013 initialization changes. | current |
| [AUDIT-2026-11-29.md](AUDIT-2026-11-29.md) | Fork delta audit: verified defects, repairs, evidence, gaps. | historical |
| [REPAIRS-2026-11-29.md](REPAIRS-2026-11-29.md) | Numerical and host-filesystem follow-up to that audit. | historical |
| [PR79-REVIEW-2026-12-01.md](PR79-REVIEW-2026-12-01.md) | Read-only review and keep decision for PR #79. | historical |
| [PR81-PR83-REVIEW-2026-12-01.md](PR81-PR83-REVIEW-2026-12-01.md) | Reconciliation review of PRs #81 and #83. | historical |
| [PR82-INTEGRATION-REVIEW-2026-12-01.md](PR82-INTEGRATION-REVIEW-2026-12-01.md) | i51 binary32 integration review. | historical |
| [PR91-INTEGRATION-REVIEW-2026-12-01.md](PR91-INTEGRATION-REVIEW-2026-12-01.md) | Small-board Pascal integration review. | historical |

## Plans, workflows and release documents

| Document | Description | Status |
| --- | --- | --- |
| [README.md](README.md) | Task guides, language references and test reports. | current |
| [TOOLS.md](TOOLS.md) | CLI flags, environment variables, `ack` phases, EM/object tools, and `make`/test parameters. | current |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Repository layout, compilation pipeline, stages, and build system overview. | current |
| [WORKFLOWS.md](WORKFLOWS.md) | Step-by-step how-tos: building, cross-compiling, libraries, EM inspection, sanitizers, and runners. | current |
| [TARGET-SUPPORT.md](TARGET-SUPPORT.md) | Target profiles, output formats and emulator coverage. | current |
| [RELEASING.md](RELEASING.md) | Packages versus releases, host cells, signing and verification. | current |
| [SHARED-TOOLCHAIN-ROADMAP.md](SHARED-TOOLCHAIN-ROADMAP.md) | Canonical ACK/Cowgol/CrispBASIC scope (SC01–SC08, EM01–EM06, W64). | current |
| [NES-6500-SOURCE-INVENTORY.md](NES-6500-SOURCE-INVENTORY.md) | 6500 code generation and existing RAM and ROM assumptions for NES feasibility. | current |
| [AMIGA-68000-CPU-PREFLIGHT.md](AMIGA-68000-CPU-PREFLIGHT.md) | Source-bound fixed-address base-68000 diagnostic before Amiga platform qualification. | current |
| [HOST-DIAGNOSTICS.md](HOST-DIAGNOSTICS.md) | Reproduce the GCC and Clang warning checks and opt-in analyzer. | current |
| [HOST-PORTABILITY-PLAN.md](HOST-PORTABILITY-PLAN.md) | EGO inlining, C diagnostics, host widths and reproducible target output (HP-1–HP-7). | current |
| [INDEX.md](INDEX.md) | This file. | current |
| [../PLAN.md](../PLAN.md) | Forward plan and scoped open tasks. | current |
| [../HISTORY.md](../HISTORY.md) | Completed work with source-bound evidence. | current |
| [../README.md](../README.md) | First program, target examples and project links. | current |

## Other material

| Path | Description |
| --- | --- |
| [audit/](audit/) | Dated audit data: JSON receipts, relocation results, Wasm recovery probes. Evidence, not prose. |
| [READ_ME](READ_ME) | Note about the state of this directory. |
| [Makefile](Makefile), [proto.make](proto.make) | Historical make fragments for typesetting/installing the papers. Not used by the current build (which is `build.py`-driven). |
| `doc/sparc/` | SPARC back-end report (troff). No SPARC back end is built in this fork. |
| `doc/LLgen/LLgen_NCER.n` | LLgen text for the *New Code Generator Reference*; superseded by `ncg.doc`. |
