# ACK Architecture and Codebase Guide

This guide explains how ACK turns source code into an executable or firmware
image and where each subsystem lives in the repository. For command-line flags
and build variables, see [TOOLS.md](TOOLS.md). For step-by-step build and run
recipes, see [WORKFLOWS.md](WORKFLOWS.md). Historical design papers from the
Vrije Universiteit are converted to Markdown under [`papers/`](papers/README.md).

---

## Repository layout

| Directory | Contents |
| --- | --- |
| `util/` | Core host toolchain: driver (`ack`), EM assembler/linker (`ass`), EM peephole and global optimizers (`opt`, `ego`), `ack.out` link editor (`led`), archiver (`arch`/`aal`), object/image utilities (`amisc`), EM interpreters (`int`, `emvm`), EM encoder/decoder (`misc`), and code-generator table compilers (`ncgg`, `mcgg`, `cgg`, `topgen`, `LLgen`). |
| `lang/` | Language front ends and standard runtime libraries: ANSI C & preprocessor (`cem`), Pascal (`pc`), Modula-2 (`m2`), BASIC (`basic`), Fortran 77 (`fortran`), Occam 1 (`occam`), and Algol 68S (`a68s`). |
| `mach/` | Architecture-specific back ends (`ncg`, `mcg`, `cg`, `be`), target assembly optimizers (`top`), universal assemblers (`as`), and per-CPU EM support libraries (`libem`, `libend`), plus shared prototypes under `mach/proto/`. |
| `plat/` | Platform definitions: each `plat/<target>/` contains a `descr` file, `build.py`, startup/OS glue (`libsys`), platform headers (`include`), and target tests. |
| `lib/descr/` | Shared front-end pipeline descriptor (`lib/descr/fe`) read by `ack`. |
| `modules/src/` | Reusable C support libraries linked into ACK tools (`alloc`, `data`, `em_code`, `em_data`, `em_hostio`, `em_mes`, `flt_arith`, `idf`, `input`, `object`, `read_em`, `string`, `system`). |
| `h/` & `etc/` | Shared headers (`em_spec.h`, `em_initializer.h`, `out.h`) and specification tables (`etc/ip_spec.t`, `etc/traps`). |
| `build/` | Python-based Ninja build generator (`ab.mk`, `ab.py`, `c.py`, `ack.py`, `utils.py`). |
| `wasm/` | WebAssembly compiler packaging, worker API, target catalog (`targets.json`), and browser/Node runners. |
| `scripts/` & `tests/` | Test runner (`scripts/ack-test.py`), tool hardening suites (`scripts/test-*.py`), differential tests, and target test suites. |
| `doc/` | User guides, references, architecture notes, converted papers, and historical audit records. |

---

## One driver, two description files

There is a single command-line driver, `ack` (`util/ack`). Rather than
hard-coding compiler pipelines in C, `ack` reads two description files and
chains the programs they declare:

1. **Front-end description** — `lib/descr/fe`, installed as
   `$ACKDIR/share/ack/descr/fe`. Defines all source-language front ends
   (`.c`, `.p`/`.pas`, `.mod`/`.def`, `.bas`, `.f`, `.ocm`, `.8`/`.a68`),
   preprocessing (`cpp`), EM encoding/decoding (`encode`, `decode`), and the
   target-independent EM optimizers (`opt`, `ego`, `opt2`).
2. **Platform description** — `plat/<target>/descr`, installed as
   `$ACKDIR/share/ack/descr/<target>`. Defines target data-model widths
   (`w`, `p`, `s`, `l`, `f`, `d` and alignments), include paths, runtime
   libraries, and target stages (`be`, `asopt`, `as`, `led`, `cv`, or `asld`
   on EM targets).

`ack` resolves a transformation path from each input file's suffix (or `-x`
language override) to the requested stop suffix (`-c.<suffix>`) or final
combiner/converter.

### Default compilation pipeline

For a native or embedded target:

```text
.c ─[cpp.ansi]─▶ .i ─[em_cemcom.ansi]─▶ .k ─[em_opt]─▶ .m ─[em_ego]─▶ .gk
   ─[em_opt2]─▶ .g ─[be: ncg/mcg/cg/be]─▶ .s ─[top]─▶ .so ─[as]─▶ .o
   ─[em_led]─▶ a.out ─[converter]─▶ ELF / PE32 / COM / HEX / UF2 / ROM
```

For EM interpreter targets (`em22`, `em24`, `em44`, `emvm`), the back end,
assembler, and `em_led` are replaced by a single `asld` phase running `em_ass`,
which links compact EM modules (`.k`/`.m`/`.g`) and EM libraries directly into
an `e.out` load image.

---

## Stages, programs, and sources

| Stage | Program | Source location | Reference |
| --- | --- | --- | --- |
| Driver | `ack` | `util/ack` | [TOOLS.md](TOOLS.md#ack--compiler-driver), [`papers/ack.md`](papers/ack.md) |
| C preprocessor | `cpp.ansi` | `lang/cem/cpp.ansi` | `ncpp.6` |
| C front end | `em_cemcom.ansi` | `lang/cem/cemcom.ansi` | `cemcom.ansi.1`, [`papers/ansi_C.md`](papers/ansi_C.md) |
| Pascal front end | `em_pc` | `lang/pc/comp` | [PASCAL-DIALECT.md](PASCAL-DIALECT.md), `em_pc.6` |
| Modula-2 front end | `em_m2` | `lang/m2/comp` | `em_m2.6`, [`papers/m2ref.md`](papers/m2ref.md) |
| BASIC front end | `em_bem` | `lang/basic/src` | [BASIC-DIALECT.md](BASIC-DIALECT.md), [`papers/basic.md`](papers/basic.md) |
| Fortran 77 front end | `f2c` | `lang/fortran/comp` | `f2c.6` |
| Occam 1 front end | `em_occam` | `lang/occam/comp` | [`papers/occam.md`](papers/occam.md) |
| Algol 68S front end | `em_a68s{w}{p}` | `lang/a68s` | `a68s.1` |
| EM encode / decode | `em_encode`, `em_decode` | `util/misc` | [TOOLS.md](TOOLS.md#em_encode-and-em_decode) |
| EM peephole optimizer | `em_opt`, `em_opt2` | `util/opt` | [TOOLS.md](TOOLS.md#em_opt-and-em_opt2), [`papers/nopt.md`](papers/nopt.md) |
| EM global optimizer | `em_ego` (+ phases) | `util/ego` | [`papers/ego.md`](papers/ego.md) |
| NCG code generator | `ncg` | `mach/proto/ncg` + `mach/<arch>/ncg/table` via `util/ncgg` | [`papers/ncg.md`](papers/ncg.md) |
| MCG code generator | `mcg` | `mach/proto/mcg` + `mach/<arch>/mcg/table` via `util/mcgg` (MIPS, PowerPC, Thumb, AVR, AArch64) | [MCG-BACKEND-GUIDE.md](MCG-BACKEND-GUIDE.md) |
| Classic CG generator | `cg` | `mach/proto/cg` + `mach/<arch>/cg/table` via `util/cgg` (PDP-11, 6500, MC6800, Z80) | [`papers/cg.md`](papers/cg.md) |
| 8051 code generator | `be` | `mach/i51/be` (hand-written) | [I51-PLAN.md](I51-PLAN.md) |
| Target optimizer | `top` | `mach/proto/top` + `mach/<arch>/top/table` via `util/topgen` | [`papers/top.md`](papers/top.md) |
| Universal assembler | `as` | `mach/proto/as` + `mach/<arch>/as` | `uni_ass.6` |
| Link editor (`ack.out`) | `em_led` | `util/led` | [TOOLS.md](TOOLS.md#em_led--link-editor-ackout), `ack.out.5` |
| EM assembler / linker | `em_ass` | `util/ass` | [TOOLS.md](TOOLS.md#em_ass--em-assembler-and-linker), `em_ass.6` |
| Archive manager | `aal` | `util/arch` | [TOOLS.md](TOOLS.md#aal--archive-and-library-maintainer), `aal.1` |
| Object inspection | `anm`, `ashow`, `asize`, `astrip` | `util/amisc` | [TOOLS.md](TOOLS.md#object-inspection-and-format-converters-utilamisc) |
| Output converters | `aelflod`, `apelod`, `aslod`, `aslod68`, `a65lod`, `aihexlod`, `aout2bin`, `aout2hex`, `aout2uf2`, `cvmach` | `util/amisc`, `plat/osx/cvmach` | [TOOLS.md](TOOLS.md#object-inspection-and-format-converters-utilamisc) |
| Full EM interpreter | `em_int` | `util/int` | [TOOLS.md](TOOLS.md#em_int--full-checked-em-interpreter), `int.1` |
| Compact EM interpreter | `emvm` | `util/emvm` | [EXTERNAL-EM.md](EXTERNAL-EM.md) |
| Shared C support modules | — | `modules/src/*` | [`papers/toolkit.md`](papers/toolkit.md), section-3 man pages in [INDEX.md](INDEX.md) |

---

## Front ends and per-platform runtimes

All language front ends under `lang/` target the EM abstract machine rather
than a specific CPU. The driver passes the target's type sizes and alignments
from `plat/<target>/descr` via `-V...` and `-DEM_*` / `-D_EM_*` macros.

Runtime libraries are built per platform using helpers in `plat/build.py`
(`build_plat_libs`) and installed under `$ACKDIR/share/ack/<target>/`:

- `libsys.a` — platform startup (`boot.o`) and OS/hardware I/O shims (`plat/<target>/libsys`).
- `libem.a` & `libend.a` — CPU-level EM helper routines (`mach/<arch>/libem`, `mach/<arch>/libend`).
- Language runtimes — `libc.a` (`lang/cem/libcc.ansi`), `libpascal.a` (`lang/pc/libpc`), `libmodula2.a` (`lang/m2/libm2`), `libbasic.a`, `libf77.a`, `liboccam.a`, `liba68s.a`.

Because libraries are compiled per platform, an `em22` program links against
2-byte-word/2-byte-pointer EM objects, while a `linux386` program links against
32-bit x86 `ack.out` objects.

---

## EM — the intermediate language

EM is a stack-based abstract machine parameterized by word size (`w`) and
pointer size (`p`):

| Platform | Word size | Pointer size | Notes |
| --- | --- | --- | --- |
| `em22` | 2 bytes | 2 bytes | 16-bit words and addresses (`plat/em22/descr`) |
| `em24` | 2 bytes | 4 bytes | 16-bit words, 32-bit addresses (`plat/em24/descr`) |
| `em44` | 4 bytes | 4 bytes | 32-bit words and addresses (`plat/em44/descr`) |
| `emvm` | 2 bytes | 2 bytes | Compact VM image (`plat/emvm/descr`) |

EM has two wire encodings:

- **Readable EM (`.e`)** — plain text assembly for inspection, debugging, and external producers ([EXTERNAL-EM.md](EXTERNAL-EM.md)).
- **Compact EM (`.k`)** — compact binary bytecode passed between front ends, optimizers, code generators, and `em_ass`.

Use `em_encode` and `em_decode` (`util/misc`) to translate between `.e` and
`.k`, or pass `-c.e` to `ack` to stop at readable EM.

---

## Optimizers

ACK runs up to four optimization stages in order:

1. **`em_opt` (`util/opt`)** — Peephole optimizer on compact EM driven by pattern tables in `util/opt/patterns`. Enabled at `-O1` and above.
2. **`em_ego` (`util/ego`)** — Interprocedural/global EM optimizer composed of modular phases (`bo`, `ca`, `cf`, `cj`, `cs`, `ic`, `il`, `lv`, `ov`, `ra`, `sp`, `sr`, `ud`) driven by per-architecture descriptions in `util/ego/descr/*.descr`. Enabled at `-O2` and above.
3. **`em_opt2` (`util/opt`, `-DGLOBAL_OPT`)** — Post-global EM peephole cleanup.
4. **`top` (`mach/proto/top` + `mach/<arch>/top/table`)** — Optional target-specific assembly peephole optimizer used on selected architectures (such as `arm`, `i80`, `m68020`, `mips`, `powerpc`, `thumb`, `z80`).

---

## Platform descriptors and target catalog

Every target platform has a directory `plat/<name>/` containing a `build.py`
and a `descr` file. `build.py` at the repository root discovers platforms
automatically from `plat/*/build.py` (**37** platform build definitions: 36
included in `PLATS=all` plus the opt-in `osxarm64` Apple Silicon preview;
`plat/qemuppc` also retains a descriptor).

A platform `descr` file defines:

- Data-model variables (`w`, `p`, `s`, `l`, `f`, `d` and alignment variables `wa`, `pa`, `sa`, `la`, `fa`, `da`, `x`, `xa`).
- Architecture and platform macros (`ARCH`, `PLATFORM`, `PLATFORMDIR`).
- Platform-specific include paths and flags (`SYSINCLUDES`, `INCLUDES`).
- Back-end, optimizer, assembler, linker, and output-converter transformation blocks.

Data-model tables derived from every platform descriptor are generated into
[TARGET-DATA-MODELS.md](TARGET-DATA-MODELS.md) by
`scripts/generate-target-data-models.py`. For runtime availability and emulator
support per target, see [TARGET-SUPPORT.md](TARGET-SUPPORT.md).

---

## Build system overview

ACK uses a lightweight two-stage build driven by `Makefile` and `build/ab.mk`:

1. **Rule generation** — Python reads `build.py` at the root and every
   referenced subdirectory `build.py` to emit `$(OBJ)/build.ninja`. Variable
   changes (such as `PLATS`, `CC`, `ACK_SANITIZE`, `ACK_WERROR`) are tracked in
   `$(OBJ)/vars.txt` and trigger automatic regeneration.
2. **Execution** — `ninja` builds host tools, target compilers, libraries, and
   test targets under `$(OBJ)/` and installs runnable artifacts into
   `$(OBJ)/staging/` (`bin/`, `lib/ack/`, `share/ack/`).

You can build any single component or run its test target directly without
rebuilding the entire tree:

```sh
make util/ass/+ass util/ass/+test
make OBJ=.obj/san ACK_SANITIZE=1 ACK_WERROR=1 util/int/+test
```

---

## Further reading

- [TOOLS.md](TOOLS.md) — Complete CLI flags, environment variables, and `make` parameters.
- [WORKFLOWS.md](WORKFLOWS.md) — Building, cross-compiling, debugging, and testing how-to guides.
- [TARGET-SUPPORT.md](TARGET-SUPPORT.md) — Supported platforms, emulators, and board coverage.
- [MCG-BACKEND-GUIDE.md](MCG-BACKEND-GUIDE.md) — Writing a new `mcg` code-generator backend.
- [EXTERNAL-EM.md](EXTERNAL-EM.md) — Targeting ACK from external language front ends.
- [INDEX.md](INDEX.md) — Full index of manuals, white papers, and engineering records.
