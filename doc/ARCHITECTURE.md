# ACK architecture in this tree

How a source file becomes a running program, and where each step lives. Every
statement here can be checked in the named file; the historical design
documents are in [`papers/`](papers/README.md).

## One driver, two description files

There is exactly one command-line driver, `util/ack`. It does not contain the
compilation logic: it reads two description files and executes the
programs they name.

- **Front-end description** — `lib/descr/fe`, installed as
  `$ACKDIR/share/ack/descr/fe` (`util/ack/build.py`, and `Makefile`:
  `PLATIND = $(INSDIR)/share/ack`). It defines the source-language
  transformations: `.c` → `.i` (cpp), `.i` → `.k` (C front end), `.p` →
  `.k`, `.f` → `.c`, `.ocm` → `.k`, `.mod` → `.k`, `.b` → `.k` (and the
  Algol 68 route), plus `encode`, `opt`, `ego`, `opt2` and `decode`.
- **Platform description** — `plat/<target>/descr`, installed as
  `$ACKDIR/share/ack/descr/<target>`. It defines the target: data-model
  sizes, include paths, and the `be`, `asopt`, `as`, `led` and `cv`
  transformations.

`ack` chains them: each transformation consumes a suffix and produces the next
one, until the request (`-c.suffix`) or the combiner is reached. The manual of
this mechanism is [`papers/ack.md`](papers/ack.md) (source `doc/ack.doc`).

The default C route on a platform is therefore:

```
.c --cpp--> .i --C front end--> .k --em_opt--> .m --em_ego--> .gk
    --em_opt2--> .g --back end--> .s --top--> .so --as--> .o --led--> a.out
```

(`lib/descr/fe` names `cpp`, `cem`, `pc`, `m2`, `ocm`, `basic`, `a68s`,
`encode`, `opt`, `ego`, `opt2`, `decode`; `plat/cpm/descr` names `be`,
`asopt`, `as`, `led`, `cv`. The EM platforms replace the last three with a
single `asld` transformation, `from .k.m.a.g` to `e.out`, which runs
`em_ass`.)

## Stages, programs and sources

| Stage | Program | Built from | Reference |
| --- | --- | --- | --- |
| Driver | `ack` | `util/ack` | `papers/ack.md`, `ack.1` |
| Preprocessor | `cpp.ansi` | `lang/cem/cpp.ansi` | `ncpp.6` |
| C front end | `em_cemcom.ansi` | `lang/cem/cemcom.ansi` | `cemcom.ansi.1`, `papers/ansi_C.md` |
| Pascal front end | `em_pc` | `lang/pc/comp` | `em_pc.6`, `papers/pascal.md` |
| Modula-2 front end | `em_m2` | `lang/m2/comp` | `em_m2.6`, `papers/m2ref.md` |
| BASIC front end | `em_bem` | `lang/basic/src` | `papers/basic.md` |
| Fortran front end | `f2c` | `lang/fortran/comp` | `f2c.6` |
| Occam front end | `em_occam` | `lang/occam/comp` | `papers/occam.md` |
| Algol 68 front end | `em_a68s{w}{p}` | `lang/a68s` | `a68s.1` |
| EM peephole optimiser | `em_opt` | `util/opt` | `em_opt.6`, `papers/nopt.md` |
| EM global optimiser | `em_ego` (+ phases) | `util/ego` | `papers/ego.md` |
| EM peephole, post-ego | `em_opt2` | `util/opt` (`-DGLOBAL_OPT`) | `em_opt.6` |
| NCG code generator | `ncg` | `mach/proto/ncg` + `mach/<arch>/ncg/table` via `util/ncgg` | `papers/ncg.md` |
| MCG code generator (MIPS) | `mcg` | `mach/proto/mcg` + `mach/mips/mcg/table` via `util/mcgg` | — |
| Old code generator (PDP-11) | `cg` | `mach/proto/cg` + `mach/pdp/cg/table` via `util/cgg` | `papers/cg.md` |
| 8051 back end | `be` | `mach/i51/be` (hand-written) | `I51-PLAN.md` |
| Target optimiser | `top` | `mach/proto/top` + `mach/<arch>/top/table` via `util/topgen` | `papers/top.md` |
| Assembler | `as` | `mach/proto/as` + `mach/<arch>/as` | `uni_ass.6` |
| Linker (`ack.out`) | `em_led` | `util/led` | `led.6`, `ack.out.5` |
| Linker (`e.out`) | `em_ass` | `util/ass` | `em_ass.6` |
| Converter | `cvmach`, `aslod`, `aelflod` | `plat/osx/cvmach`, `util/amisc` | `cvmach.6`, `aslod.1` |
| Archive tool | `aal` | `util/arch` | `aal.1` |
| Object tools | `anm`, `ashow`, `asize`, `astrip` | `util/amisc` | `anm.1` … |
| Full EM interpreter | `em_int` | `util/int` | `int.1`, `papers/int.md` |
| Compact EM interpreter | `emvm` | `util/emvm` | `papers/em.md` |
| Shared runtime support | — | `modules/src` (`read_em`, `em_code`, `object`, `alloc`, `string`, `system`, …) | `papers/toolkit.md`, section-3 man pages in [INDEX.md](INDEX.md) |

## Front ends and runtimes

Front ends live under `lang/`: `lang/cem` (C, preprocessor, C library
`libcc.ansi`), `lang/pc` (Pascal compiler and `libpc`), `lang/m2`
(Modula-2 and `libm2`), `lang/basic`, `lang/fortran`, `lang/occam`,
`lang/a68s`. They all emit EM; none of them knows the target machine.

Per-platform runtime libraries are built by `plat/build.py` helpers
(`build_plat_libs`) from `plat/<target>/libsys` and the language runtimes,
and are installed under `$ACKDIR/share/ack/<target>/`.

The C library is built once per selected platform, not once for all:
`lang/cem/libcc.ansi/build.py` exports `all_<plat>` for every platform in
`PLATS` (installing `libc.a` and `c-ansi.o`, with the suffix `.m` instead of
`.o` on the `em*` platforms), so an EM22 program links against EM22 objects.

## EM, the intermediate language

EM is a family, not a single machine: the word size and pointer size are
parameters. This tree builds and uses three members, plus a compact encoding:

| Platform | Words | Pointers | Where |
| --- | --- | --- | --- |
| `em22` | 2 | 2 | `plat/em22/descr` (`var w=2`, `var p=2`), libraries in `mach/em22` |
| `em24` | 2 | 4 | `plat/em24/descr`, libraries in `mach/em24` |
| `em44` | 4 | 4 | `plat/em44/descr`, libraries in `mach/em44` |
| `emvm` | 2 | 2 | `plat/emvm/descr`, the compact interpreter image |

Two encodings exist: readable EM (`.e`, documented in
[`papers/em.md`](papers/em.md)) and compact EM (`.k`), converted by
`em_encode`/`em_decode` (`util/misc`). A linked EM image is `e.out`,
produced by `em_ass` (`util/ass`) and executed by `em_int` (`util/int`, the
full checked interpreter) or by the compact `emvm` (`util/emvm`).

The fork extends the language beyond the paper: exact 64-bit constants,
comparisons and unsigned arithmetic (EM64 — see
[`EM64-QUALIFICATION-2026-12-04.md`](EM64-QUALIFICATION-2026-12-04.md)) and a
maintained monitor ABI ([`EM-MONITOR-EXTENSIONS.md`](EM-MONITOR-EXTENSIONS.md)).

## Optimisers

Three, in pipeline order:

1. `em_opt` — peephole on compact EM, patterns in `util/opt/patterns`.
2. `em_ego` — the global optimiser (`util/ego`), a separate program per
   phase (`util/ego/bo ca cf cj cs ic il lv ov ra sp sr ud`), driven by
   `util/ego/em_ego` with per-architecture descriptions compiled from
   `util/ego/descr/*.descr` plus `share/schemachecker.py`.
3. `em_opt2` — the same peephole optimizer built with `-DGLOBAL_OPT`
   (`util/opt/build.py`), which runs after `em_ego`.

The target optimiser `top` is a fourth, later stage: it works on assembly, is
generated per architecture from `mach/<arch>/top/table`, and is used by some
platforms only (for example `cpm`, `z80bench`, `linuxmips`, `linuxppc`).

## Platform descriptors drive everything target-specific

A platform is a directory with a `descr` file, a few libraries and a
`build.py`. `descr` is a small language (see
[`papers/ack.md`](papers/ack.md)): `var` definitions and transformation
blocks. `plat/cpm/descr` is a compact example:

- data model: `var w=2 var p=2 var l=4 var f=4 var d=8`, `var ARCH=i80`,
  `var PLATFORM=cpm`, `var PLATFORMDIR={EM}/share/ack/cpm`;
- preprocessing: `-D__unix`, include paths;
- `be`: `{PLATFORMDIR}/ncg`, `need .e`;
- `asopt`: `{PLATFORMDIR}/top`;
- `as`: `{PLATFORMDIR}/as`;
- `led`: `em_led` with the runtime archives for each source language
  (`libpascal.a`, `libmodula2.a`, `libc.a`, `libem.a`, `libsys.a`,
  `libend.a`), selected by the `RTS` variable;
- `cv`: `aslod` to produce `cpm.com`.

The size variables (`w p s l f d` and their alignment forms) are what the
front ends see as `EM_WSIZE`, `EM_PSIZE`, `EM_SSIZE`, `EM_LSIZE`, `EM_FSIZE`,
`EM_DSIZE` — `lib/descr/fe` passes them to the preprocessor and also as
`_EM_*` for ANSI mode. `scripts/generate-target-data-models.py` and
[`TARGET-DATA-MODELS.md`](TARGET-DATA-MODELS.md) tabulate the resulting data
models.

## Which platforms exist

`build.py` derives `PLATS` from `plat/*/build.py`, so a platform exists when
it has a build file. There are 23; `ack.1` lists them with their back end and
assembler (section TARGETS), and `plat/qemuppc` has a descriptor but no build
file. Adding a platform means adding `plat/<name>/{build.py,descr}` and,
unless it reuses an existing architecture, a code-generator table
(`mach/<arch>/ncg/table` or `mcg`/`cg`) and an assembler (`mach/<arch>/as`).

## The interpreter and the guest routes

`em_int` is a host program (`util/int/host/main.c`) around the checked
interpreter core; it runs `e.out` images for 2/2, 2/4 and 4/4. It is the
execution engine behind the EM platforms, behind the `-NL` source-line stops
(`-E`, `-B`, `-S`, `-n`) and behind the WebAssembly package. The compact
`emvm` interpreter is the small-memory variant used for the 8051 and Wasm
routes. `papers/int.md` describes the original interpreter; `int.1` and
[`EM-MONITOR-EXTENSIONS.md`](EM-MONITOR-EXTENSIONS.md) describe what it does
now.

## Where to read on

- [`papers/ncg.md`](papers/ncg.md) — the code generator table language, still
  the input format of `mach/*/ncg/table`.
- [`papers/ego.md`](papers/ego.md) — global optimiser design, per phase.
- [`papers/em.md`](papers/em.md) — the abstract machine and its encodings.
- [`papers/ack.md`](papers/ack.md) — the description-file language.
- [`papers/toolkit.md`](papers/toolkit.md) — writing a front end against
  `modules/src`.
- [`WORKFLOWS.md`](WORKFLOWS.md) — building and running the result.
- [`INDEX.md`](INDEX.md) — everything else, with its status.
