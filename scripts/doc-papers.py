#!/usr/bin/env python3
"""Build doc/papers/*.md from the troff white papers in doc/.

Uses scripts/doc-troff2md.py for the mechanical conversion and adds, per
paper, a "Status in this fork" box.  The status text is written by hand from
checks against this tree; every claim names the file or command that was used
to verify it, so a reader can re-check it.

    python3 scripts/doc-papers.py            # write doc/papers/
    python3 scripts/doc-papers.py --check    # do not write, only report
"""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib.util

_spec = importlib.util.spec_from_file_location(
    "troff2md", os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "doc-troff2md.py"))
troff2md = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(troff2md)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC = os.path.join(ROOT, "doc")
OUT = os.path.join(DOC, "papers")

# name -> (sources, status, body lines)
# Chapter order for the multi-file papers follows the original proto.make.
PAPERS = [
    ("ack", ["doc/ack.doc"], "partly outdated", [
        "The model still describes the driver. Descriptions are still compiled",
        "in: `util/ack/build.py` runs `mktables` over `lib/descr/fe` and links the",
        "resulting `intable.c`/`dmach.c` into `ack`, and the front-end table is",
        "also installed as `$PLATIND/descr/fe`.",
        "Changed: only `fe` is embedded now, not the old \"pdp, i86, m68k2, vax2",
        "and int\" set, and back ends are looked up in `plat/<plat>/descr` (24",
        "descriptors, 23 of them with a `build.py`: `ls plat/*/descr`, `ls",
        "plat/*/build.py`). `lib/descr/fe` defines 11 call names",
        "(`grep -c callname lib/descr/fe`).",
    ]),
    ("em", ["doc/em/title.nr", "doc/em/intro.nr", "doc/em/mem.nr",
            "doc/em/ispace.nr", "doc/em/dspace.nr", "doc/em/mapping.nr",
            "doc/em/types.nr", "doc/em/descr.nr", "doc/em/env.nr",
            "doc/em/traps.nr", "doc/em/mach.nr", "doc/em/assem.nr",
            "doc/em/em.i", "doc/em/app.codes.nr", "doc/em/app.exam.nr",
            "doc/em/cont.nr"], "partly outdated", [
        "The description of the abstract machine (word/pointer sizes carried in",
        "the descriptors, the compact and readable encodings, the message",
        "instructions) still matches the tree: `modules/src/read_em`, the",
        "assembler `util/ass` and the converters in `util/misc` implement it, and",
        "`em_decode.6`/`em_encode` are still built (`util/misc/build.py`).",
        "The three models named here exist as platforms: `plat/em22`, `plat/em24`",
        "and `plat/em44` with their `descr` files (`var w`/`var p` = 2/2, 2/4,",
        "4/4).",
        "Not covered: the fork's exact-64 support (EM64 constants, comparisons",
        "and unsigned arithmetic) — see doc/EM64-QUALIFICATION-2026-12-04.md.",
    ]),
    ("ncg", ["doc/ncg.doc"], "current", [
        "This is the code-generator system the fork builds: `util/ncgg` compiles",
        "a `table` into a code generator (`util/ncgg/build.py`), the shared",
        "driver is `mach/proto/ncg`, and per-machine tables live in",
        "`mach/<arch>/ncg/table`.",
        "Platforms that use it: cpm/z80bench (arch i80), linux386/msdos386/",
        "osx386 (i386), msdos86/pc86 (i86), linux68k (m68020), minix68k",
        "(m68k2), linuxppc/osxppc (powerpc), rpi (vc4) — see the `build_ncg()`",
        "calls in `plat/*/build.py`.",
        "The paper's table syntax is still the input format; nothing in this",
        "tree contradicts it.",
    ]),
    ("cg", ["doc/cg.doc"], "partly outdated", [
        "The old table-driven code generator this manual describes still exists",
        "as `mach/proto/cg` and is still used by exactly one platform:",
        "`plat/pdpv7/build.py` calls `build_cg(name=\"cg\", arch=\"pdp\")`.",
        "Everywhere else NCG replaced it (`build_ncg()` in the other",
        "`plat/*/build.py`), and no platform table for 6500/6800/6805/6809/i86/",
        "z80/z8000/pdp is referenced by any `build.py`.",
        "Read it as the historical design document of the PDP-11 route.",
    ]),
    ("peep", ["doc/peep.doc"], "historical", [
        "Describes the pre-`em_opt` peephole pass. There is no `peep` program in",
        "this tree; the peephole optimizer that is built is `em_opt`",
        "(`util/opt/build.py`), documented in nopt.md and em_opt.6.",
    ]),
    ("nopt", ["doc/nopt.doc"], "partly outdated", [
        "`em_opt` is still built from `util/opt` (`util/opt/build.py`, part of",
        "the `common` target in `build.py`) and is the second pass of the",
        "default `-O` route in `lib/descr/fe`.",
        "The optimisation patterns it describes are still in `util/opt/patterns`.",
        "Changed: the fork also ships `modules/src/em_opt` (`em_nopt`), which is",
        "not built; the installed optimizer is the `util/opt` one.",
    ]),
    ("ego", ["doc/ego/intro/intro1", "doc/ego/ov/ov1", "doc/ego/ic/ic1",
             "doc/ego/ic/ic2", "doc/ego/ic/ic3", "doc/ego/ic/ic4",
             "doc/ego/ic/ic5", "doc/ego/cf/cf1", "doc/ego/cf/cf2",
             "doc/ego/cf/cf3", "doc/ego/cf/cf4", "doc/ego/cf/cf5",
             "doc/ego/cf/cf6", "doc/ego/il/il1", "doc/ego/il/il2",
             "doc/ego/il/il3", "doc/ego/il/il4", "doc/ego/il/il5",
             "doc/ego/il/il6", "doc/ego/sr/sr1", "doc/ego/sr/sr2",
             "doc/ego/sr/sr3", "doc/ego/sr/sr4", "doc/ego/cs/cs1",
             "doc/ego/cs/cs2", "doc/ego/cs/cs3", "doc/ego/cs/cs4",
             "doc/ego/cs/cs5", "doc/ego/sp/sp1", "doc/ego/cj/cj1",
             "doc/ego/bo/bo1", "doc/ego/ud/ud1", "doc/ego/ud/ud2",
             "doc/ego/ud/ud3", "doc/ego/ud/ud4", "doc/ego/ud/ud5",
             "doc/ego/lv/lv1", "doc/ego/ra/ra1", "doc/ego/ra/ra2",
             "doc/ego/ra/ra3", "doc/ego/ra/ra4", "doc/ego/ca/ca1"],
     "partly outdated", [
        "The optimizer is built and shipped: `util/ego/build.py`, part of the",
        "`common` target in `build.py`. Every phase the book documents has a",
        "directory here: bo, ca, cf, cj, cs, ic, il, lv, ov, ra, sp, sr, ud",
        "(`ls util/ego`).",
        "Its descriptions are not embedded: `util/ego/descr/*.descr` has one per",
        "EM model and architecture (em22, em24, em44, i386, i86, i51, m68020,",
        "m68k2, m68k4, pdp, powerpc, sparc, vax4).",
        "Changed: the fork runs ego only behind `-O` and only for targets with a",
        "description file; the paper predates EM64 and the i51 backend.",
    ]),
    ("top", ["doc/top/top.n"], "partly outdated", [
        "The target optimizer generator is built: `util/topgen/build.py`, driven",
        "per architecture by `mach/proto/top` with the machine's `.s` file.",
        "Platforms that use it: cpm, z80bench, pdpv7, linuxmips, linuxppc,",
        "osxppc (`build_top()` in `plat/*/build.py`).",
        "Changed: several targets (i386, m68020, i86, vc4) build no target",
        "optimizer at all, so the paper's \"each target machine has its own\" no",
        "longer holds.",
    ]),
    ("ceg", ["doc/ceg/ceg.tr"], "historical", [
        "The code expander generator is present as `util/ceg` but has no",
        "`build.py` and nothing depends on it: no `plat/*/build.py` references",
        "`util.ceg` or `mach.proto.ce` for a new target.",
        "What remains of the idea is the per-architecture `ce` directory (code",
        "expander) next to the NCG table — e.g. `mach/i386/ce` — which no",
        "`build.py` references any more: `mach/proto/ncg` took over.",
    ]),
    ("regadd", ["doc/regadd.doc"], "historical", [
        "Describes how to add register variables to a `cg` table. The only `cg`",
        "table left in the build is `mach/pdp/cg/table` (used by `plat/pdpv7`),",
        "and NCG (`mach/<arch>/ncg/table` with `regvar`) is the route used by",
        "all other targets — see ncg.md.",
    ]),
    ("i80", ["doc/i80.doc"], "partly outdated", [
        "The 8080 backend is built for two platforms: `plat/cpm` and",
        "`plat/z80bench`, both via `build_ncg(name=\"ncg\", arch=\"i80\")` and",
        "`build_as(name=\"as\", arch=\"i80\")`.",
        "Changed: the paper describes the old table-driven (`cg`) backend for",
        "the 8080. The current backend for the same instruction set is the NCG",
        "table `mach/i80/ncg/table`; the assembler is still `mach/i80/as`.",
        "The monitor-call and file-I/O limits described at the end are",
        "platform properties now recorded in `plat/cpm` and `plat/z80bench`.",
    ]),
    ("z80", ["doc/z80.doc"], "historical", [
        "There is no `mach/z80` in this tree. Z80 code is produced by the 8080",
        "backend: `plat/z80bench/build.py` builds `build_ncg(arch=\"i80\")` and",
        "`build_as(arch=\"i80\")` with the Z80 platform descriptor",
        "`plat/z80bench/descr`.",
        "So the table this paper describes was never revived; the platform named",
        "after the Z80 uses the i80 table instead, exactly as the paper's own",
        "conclusion suggests (\"the i80 table could be used, for that can run on",
        "every z80 too\").",
    ]),
    ("6500", ["doc/6500.doc"], "historical", [
        "Backend source is present (`mach/6500`: as, cg, libem, libend, libmon,",
        "dl) but no `build.py` in `plat/` or elsewhere references it",
        "(`grep -rn 6500 --include=build.py .` finds nothing).",
        "The paper describes a `cg`-era table; reviving it would mean writing an",
        "NCG table or restoring `mach/proto/cg` for this architecture.",
    ]),
    ("m68020", ["doc/m68020.doc"], "partly outdated", [
        "The 68020 backend is built and used: `plat/linux68k`",
        "(`build_ncg(arch=\"m68020\")`) and `plat/minix68k` (NCG for m68020,",
        "assembler m68k2), plus its libraries in `mach/m68020`.",
        "Changed: minix68k assembles with the 68000 assembler `m68k2_as`",
        "(`mach/m68k2`), not the 68020 assembler the paper describes, and the",
        "libraries in `mach/m68020` (libem, libfp, libdb, libsys) are the fork's",
        "repaired ones — see doc/INDEX.md for the dated notes.",
    ]),
    ("ansi_C", ["doc/ansi_C.doc"], "partly outdated", [
        "The front end is the one built today: `lang/cem/cemcom.ansi`, in the",
        "`common` target of `build.py`, with `lang/cem/cpp.ansi` as preprocessor.",
        "The compliance statements still describe that code, but the paper stops",
        "at ANS X3.159-1989: it does not mention the fork's C library work",
        "(POSIX headers, IEEE constants, `printf`/`scanf` repairs) recorded in",
        "doc/POSIX-HEADERS-2026-12-01.md and neighbours.",
    ]),
    ("crefman", ["doc/crefman.doc"], "historical", [
        "A reference manual for the pre-ANSI C front end (`lang/cem/cemcom`).",
        "That front end still builds, but `-ansi` (cemcom.ansi) is the default",
        "route in `lib/descr/fe`, so use ansi_C.md and the C standard for",
        "current behaviour.",
    ]),
    ("pcref", ["doc/pcref.doc"], "partly outdated", [
        "The Pascal reference for the compiler in `lang/pc/comp`, which is still",
        "built and installed (see `lang/pc/comp/build.py`).",
        "Changed: the runtime (`lang/pc/libpc`) and the EM models it runs on have",
        "had fork repairs — signed division, pointer widths, I/O widths; see",
        "doc/PASCAL-DIVISION-2026-11-30.md, doc/PASCAL-POINTER-WIDTHS-2026-12-01.md",
        "and doc/MODULA2-IO-WIDTHS-2026-12-01.md.",
    ]),
    ("pascal", ["doc/pascal/ab+intro.doc", "doc/pascal/internal.doc",
                "doc/pascal/transpem.doc", "doc/pascal/conf.doc",
                "doc/pascal/options.doc", "doc/pascal/extensions.doc",
                "doc/pascal/deviations.doc", "doc/pascal/hints.doc",
                "doc/pascal/test.doc", "doc/pascal/compar.doc",
                "doc/pascal/improv.doc", "doc/pascal/his.doc",
                "doc/pascal/reference.doc", "doc/pascal/syntax.doc",
                "doc/pascal/rtl.doc", "doc/pascal/example.doc"],
     "partly outdated", [
        "The compiler manual for `lang/pc/comp` (built: see its `build.py`) and",
        "its runtime `lang/pc/libpc`.",
        "Still useful: the options chapter matches the flags `em_pc` accepts",
        "today (compare `lang/pc/comp/em_pc.6`).",
        "Changed: the deviations chapter predates the ISO-7185 corrections and",
        "the Turbo/ISO-10206 extensions that `em_pc.6` documents; the runtime",
        "numbers moved with the fork's width and division repairs.",
    ]),
    ("basic", ["doc/basic.doc"], "partly outdated", [
        "ACK BASIC is still built: `lang/basic/src+all` is in the `common`",
        "target of `build.py`, with the runtime in `lang/basic/lib`.",
        "Changed: the paper predates the Wasm/Brickwright route and the",
        "language/platform matrix in doc/WASM.md; statements and the",
        "implementation notes still match `lang/basic`.",
    ]),
    ("m2ref", ["doc/m2ref.doc"], "partly outdated", [
        "The Modula-2 reference for `lang/m2/comp` (built: `lang/m2/comp/build.py`",
        "and `em_m2.6`), with the runtime in `lang/m2/libm2`.",
        "Changed: foreign I/O widths and EM-model behaviour were repaired in the",
        "fork — see doc/MODULA2-IO-WIDTHS-2026-12-01.md.",
    ]),
    ("occam", ["doc/occam/p0", "doc/occam/p1", "doc/occam/p2", "doc/occam/p3",
               "doc/occam/p4", "doc/occam/p5", "doc/occam/p6", "doc/occam/p7",
               "doc/occam/p8", "doc/occam/p9", "doc/occam/ctot"],
     "partly outdated", [
        "The front end still exists as `lang/occam` and was restored to a",
        "working state in this fork (doc/OCCAM-RESTORE-2026-11-30.md); the",
        "compiler is in the `common` target of `build.py`.",
        "Changed: the runtimes the paper describes as machine-specific are now",
        "per-platform adapters qualified one by one (CP/M, DOS, EM22/EM44, the",
        "compact EM host, 8051, VideoCore, Darwin, MINIX) — see the `OCCAM-*`",
        "notes in doc/INDEX.md.",
    ]),
    ("int", ["doc/int/cover", "doc/int/txt1", "doc/int/txt2", "doc/int/txt3",
             "doc/int/appA", "doc/int/appB", "doc/int/bib"],
     "partly outdated", [
        "The interpreter it describes is built: `util/int` (target",
        "`+em-interpreter` in `build.py`), man page `util/int/int.1`.",
        "Changed: the fork added options and monitor extensions that the book",
        "does not describe — `-E`/`-B`/`-S` line stops, `-n` instruction",
        "budgets, the Version 7 monitor ABI, exact-64 trap handling; see",
        "doc/EM-MONITOR-EXTENSIONS.md and `int.1`.",
    ]),
    ("lint", ["doc/lint/frontpage", "doc/lint/abstract", "doc/lint/contents",
              "doc/lint/chap1", "doc/lint/chap2", "doc/lint/chap3",
              "doc/lint/chap4", "doc/lint/chap5", "doc/lint/chap6",
              "doc/lint/chap7", "doc/lint/chap8", "doc/lint/chap9",
              "doc/lint/appendix_A", "doc/lint/appendix_B"],
     "historical", [
        "The sources are in `lang/cem/lint` (lpass1, lpass1.ansi, lpass2, llib)",
        "but no `build.py` builds them and nothing installs the `lint.1` man",
        "page, so `lint` is not part of this fork's toolchain.",
        "Kept as the design document of the C checker.",
    ]),
    ("LLgen", ["doc/LLgen/LLgen.n"], "partly outdated", [
        "LLgen is built: `util/LLgen/build.py` (with `doc/LLgen.1` installed).",
        "The parsers it generates are built from `.g` files in `lang/pc/comp`,",
        "`lang/occam/comp`, `lang/basic/src`, `lang/m2/comp`, `lang/cem/",
        "cemcom.ansi` and `lang/cem/cpp.ansi` (`grep -rln LLgen --include=",
        "build.py .`); the generator itself lives in `util/LLgen/src`.",
        "Changed: the paper predates the `formatter.py`/`bootstrap.sh` additions",
        "in `util/LLgen` and the `-m` memory options in `LLgen.1`.",
    ]),
    ("install", ["doc/install.doc"], "historical", [
        "Superseded. Building is now driven by `build.py`/`plat/*/build.py`",
        "(see doc/WORKFLOWS.md); packaging and releases are described in",
        "doc/RELEASING.md. The `proto.make`/`Action` machinery it describes is",
        "still present for reference but no longer drives the build.",
    ]),
    ("toolkit", ["doc/toolkit.doc"], "partly outdated", [
        "The toolkit it describes — writing a front end against `modules/src`",
        "(read_em, em_code, alloc, string, system, em_mes) — is still the",
        "interface in use; see the section-3 man pages in doc/INDEX.md.",
        "Changed: front ends now declare their build in a `build.py`",
        "(e.g. `lang/pc/comp/build.py`) instead of `proto.make`/`Action`, and",
        "the driver reads `lib/descr/fe`; the paper's makefile mechanics are",
        "obsolete.",
    ]),
    ("val", ["doc/val.doc"], "historical", [
        "A 1980s Pascal processor validation report: which ISO-7185 conformance",
        "and deviance tests the compiler passed, with per-item detail.",
        "Kept as evidence of the original validation; it says nothing about the",
        "fork's Pascal runtime or the current `lang/pc` code.",
    ]),
    ("v7bugs", ["doc/v7bugs.doc"], "historical", [
        "Errata and additions to the Version 7 UNIX manuals as they related to",
        "ACK: corrections to the old manual pages, some of which (e.g. the",
        "assembler and linker pages) are still shipped here.",
        "Historical; the corrected text is in the current man pages, not here.",
    ]),
]

FALLBACK_TITLES = {
    "em": "The EM abstract machine",
    "ego": "The design and implementation of the EM Global Optimizer",
    "pascal": "The ACK Pascal Compiler",
    "occam": "An Occam Compiler",
    "int": "The EM Interpreter",
    "lint": "Lint, a C Program Checker",
    "ceg": "The Code Expander Generator",
    "top": "The ACK Target Optimizer",
    "LLgen": "LLgen, an extended LL(1) parser generator",
    "6500": "A backend table for the 6500 microprocessor",
}

INTRO = """<!-- Generated by scripts/doc-papers.py from {sources}.
     Do not edit by hand; edit the status box in scripts/doc-papers.py. -->

"""

BOX = """> **Status in this fork — {status}**
>
{body}
"""


def bump_headings(blocks):
    out = []
    for b in blocks:
        if b.startswith("#"):
            out.append("#" + b)
        else:
            out.append(b)
    return out


def build_paper(name, sources, status, body):
    convs = []
    for src in sources:
        path = os.path.join(ROOT, src)
        convs.append(troff2md.convert_file(path))
    first = convs[0]
    title = first.title or FALLBACK_TITLES.get(name) or name
    pieces = [INTRO.format(sources=", ".join(sources))]
    pieces.append("# " + title + "\n")
    meta = []
    if first.authors:
        meta.append("*" + ", ".join(first.authors) + "*")
    if first.date:
        meta.append(first.date)
    if meta:
        pieces.append("\n".join(meta) + "\n")
    box_lines = ["  " + ln if ln else ">" for ln in body]
    pieces.append(BOX.format(status=status, body="\n".join(
        ("> " + ln) if ln else ">" for ln in body)) + "\n")
    if first.abstract:
        text = re.sub(r"[ \t]+", " ", troff2md.inline(" ".join(first.abstract)))
        pieces.append("\n".join("> " + ln for ln in troff2md.textwrap_lines(text, 78))
                      + "\n")
    for idx, c in enumerate(convs):
        blocks = c.blocks
        if idx > 0:
            if c.title:
                pieces.append("## " + c.title + "\n")
            blocks = bump_headings(blocks)
        pieces.append("\n\n".join(blocks) + "\n")
    return "\n".join(pieces)


def main(argv):
    check = "--check" in argv
    os.makedirs(OUT, exist_ok=True)
    index = []
    for name, sources, status, body in PAPERS:
        missing = [s for s in sources if not os.path.exists(os.path.join(ROOT, s))]
        if missing:
            print("SKIP %s: missing %s" % (name, missing))
            continue
        text = build_paper(name, sources, status, body)
        text = re.sub(r"\n{3,}", "\n\n", text)
        if not check:
            with open(os.path.join(OUT, name + ".md"), "w") as f:
                f.write(text)
        index.append((name, status, sources))
        print("%-10s %-16s %6d bytes  <- %s" % (
            name, status, len(text), sources[0] + (" (+%d)" % (len(sources) - 1)
                                                   if len(sources) > 1 else "")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
