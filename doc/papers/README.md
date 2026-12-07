# White papers in Markdown

The 28 troff white papers in `doc/` (the ACK 5.5-era set that
`doc/Makefile` lists) converted to readable Markdown. The troff sources are
unchanged and remain authoritative where this conversion is ambiguous.

Each file starts with a "Status in this fork" box: what still applies, what
changed, and how the claim was checked. Read that before citing anything here.

## Papers

| Paper | Source | Status |
| --- | --- | --- |
| [ack.md](ack.md) | `doc/ack.doc` | partly outdated |
| [em.md](em.md) | `doc/em/` | partly outdated |
| [ncg.md](ncg.md) | `doc/ncg.doc` | current |
| [cg.md](cg.md) | `doc/cg.doc` | partly outdated |
| [peep.md](peep.md) | `doc/peep.doc` | historical |
| [nopt.md](nopt.md) | `doc/nopt.doc` | partly outdated |
| [ego.md](ego.md) | `doc/ego/` | partly outdated |
| [top.md](top.md) | `doc/top/` | partly outdated |
| [ceg.md](ceg.md) | `doc/ceg/` | historical |
| [regadd.md](regadd.md) | `doc/regadd.doc` | historical |
| [i80.md](i80.md) | `doc/i80.doc` | partly outdated |
| [z80.md](z80.md) | `doc/z80.doc` | historical |
| [6500.md](6500.md) | `doc/6500.doc` | historical |
| [m68020.md](m68020.md) | `doc/m68020.doc` | partly outdated |
| [ansi_C.md](ansi_C.md) | `doc/ansi_C.doc` | partly outdated |
| [crefman.md](crefman.md) | `doc/crefman.doc` | historical |
| [pcref.md](pcref.md) | `doc/pcref.doc` | partly outdated |
| [pascal.md](pascal.md) | `doc/pascal/` | partly outdated |
| [basic.md](basic.md) | `doc/basic.doc` | partly outdated |
| [m2ref.md](m2ref.md) | `doc/m2ref.doc` | partly outdated |
| [occam.md](occam.md) | `doc/occam/` | partly outdated |
| [int.md](int.md) | `doc/int/` | partly outdated |
| [lint.md](lint.md) | `doc/lint/` | historical |
| [LLgen.md](LLgen.md) | `doc/LLgen/` | partly outdated |
| [install.md](install.md) | `doc/install.doc` | historical |
| [toolkit.md](toolkit.md) | `doc/toolkit.doc` | partly outdated |
| [val.md](val.md) | `doc/val.doc` | historical |
| [v7bugs.md](v7bugs.md) | `doc/v7bugs.doc` | historical |

Also in `doc/`: the SPARC back-end report (`doc/sparc/`) is not part of the
5.5 set and no SPARC back end is built, so it was not converted.

## How the conversion was made

```
python3 scripts/doc-troff2md.py doc/<paper>.doc     # one file to stdout
python3 scripts/doc-papers.py                        # regenerate this directory
```

`scripts/doc-troff2md.py` is a small, deterministic converter written for
these papers. It was needed because the hosts this work runs on have no
`groff`/`troff`, `pandoc` cannot read ms, and `mandoc` only knows man/mdoc.

It implements the subset of `-ms` these documents use: `.TL/.AU/.AI/.AB`,
`.NH/.SH/.CH`, `.PP/.LP/.IP/.RS/.RE`, `.DS/.DE/.nf/.fi/.EQ/.EN`, font
requests with and without arguments, the character/font escapes (`\fB`,
`\(bu`, `\e`, `\-`, ...), `tbl` tables (`tab(x)`, option lines), and the
document-specific macros the papers define (`.P1`–`.P4`, `.NS`, `.ce`).
`scripts/doc-papers.py` fixes the chapter order from the original
`proto.make` files and adds the status box.

## Known conversion artifacts

These are properties of the sources, kept rather than papered over:

- **Pictures.** `pic` diagrams (`doc/occam/`, `doc/LLgen/`) cannot be
  rendered; their `pic` source is kept in a `pic` code block.
- **`refer` citations.** Some papers were typeset with `refer`; the citation
  keys (`tanenbaum toolkit rapport`, `keizer architecture`) appear as plain
  words where a formatted reference would have been.
- **Equations.** `eqn` input is kept in a code block, unrendered.
- **Multi-line `tbl` cells.** Tables that use `T{`/`T}` blocks are kept as a
  code block (the Occam statement table), because a Markdown table cannot
  hold them.
- **Source typos and period spelling.** Kept verbatim (e.g. "requiers",
  "adaptions"); this is a conversion, not an edit.
- **Running heads and page numbers** from the original typesetting are
  dropped where they were pure page furniture.
