# Documentation refresh — working notes

Task: `TASK-DOCS.md`. Worktree `/Users/christianstrobele/code/local/ack-docs`,
branch `docs/ack-documentation-refresh` (from `origin/main`, `c28624fda`).
Everything below is a record of commands actually run and their real output.

## Environment facts

- macOS arm64, no `groff`: `command -v groff nroff troff tbl eqn` prints
  nothing (`which groff` exits 1). `mandoc` is available (`/usr/bin/mandoc`),
  `pandoc` 3.5 is available, but pandoc has no troff/ms reader.
  => the white papers had to be converted by a converter written for this tree.
- `python3` is `/Users/christianstrobele/miniconda3/bin/python3` (3.14.9).

## M1 — inventory

`doc/INDEX.md` lists every man page, every white-paper source and every
engineering note, with a one-line description and one of three statuses.

How the inventory was built (no hand-waving):

```
$ ls doc/*.md | wc -l              # 97 markdown files in doc/ (96 notes + README)
$ find . \( -name '*.1' -o -name '*.5' -o -name '*.6' \) -not -path './.obj/*' |
    grep -vE '/(test|tests)/' | wc -l   # 61 man pages
```
Coverage check (both empty):

```
$ python3 - <<'EOF'
import glob,os
idx=open('doc/INDEX.md').read()
print([os.path.basename(p) for p in glob.glob('doc/*.md')
       if os.path.basename(p)!='INDEX.md' and os.path.basename(p) not in idx])
EOF
[]
$ python3 - <<'EOF'   # every man page path appears in INDEX.md
import glob
idx=open('doc/INDEX.md').read()
man=[p for p in glob.glob('**/*.[1568]',recursive=True)
     if not p.startswith('.obj') and '/test' not in p and '/tests/' not in p]
print(len(man),[p for p in man if p not in idx])
EOF
61 []
```

Man-page descriptions come from each file's own NAME section; "status" comes
from whether the tool is built by a `build.py` in this tree (checked with
`grep -rn 'man/man' --include=build.py .` and by listing each component
directory). Only `util/ack`, `util/amisc`, `util/arch` (`aal` only),
`util/ass`, `util/led`, `util/opt`, `util/misc`, `lang/m2/comp` and
`plat/osx/cvmach` install man pages; everything else is source-only.

`README.md` gained a link to the index in the "Find a workflow" table and in
the closing paragraph.

## M2 — white papers to Markdown

No `groff`/`troff`/`tbl`/`eqn` on this host, and pandoc 3.5 has no ms reader:

```
$ command -v groff nroff troff tbl eqn
$                                   # (no output, exit 1)
$ pandoc --version | head -1
pandoc 3.5
```

So two small deterministic scripts were written:

- `scripts/doc-troff2md.py` — the converter. Handles the -ms subset these
  papers use (`TL/AU/AI/AB`, `NH/SH/CH`, `PP/LP/IP/QP/RS/RE`, `DS/DE`, `nf/fi`,
  `EQ/EN`, `TS/TE` with `tab(x)`, font requests with/without arguments,
  `\(xx`, `\e`, `\-`, `\s`, `\v`, `\h`, `\*x`, plus the macros the papers
  define themselves: em's `P1..P4/AP/QQ`, ansi_C's `NS`, `ce`, `tr ~`).
- `scripts/doc-papers.py` — fixes the chapter order from each `proto.make`
  and prepends the hand-written "Status in this fork" box.

Regeneration is reproducible:

```
$ python3 scripts/doc-papers.py
ack        partly outdated   17081 bytes  <- doc/ack.doc
...
v7bugs     historical         6609 bytes  <- doc/v7bugs.doc
$ wc -l doc/papers/*.md | tail -1
   19947 total
```

28 papers converted (the set `doc/Makefile` lists as RESFILES); `doc/sparc/`
is not in that set and no SPARC back end is built, so it stayed unconverted.

Reported starting bugs fixed during development, all visible in the output:
`.PP` was being parsed as a font request inside payloads of `.TL`/`.AB`
(`take_text` matched `.P` + `P`); `.ds` (string definition) and `.DS` (display)
collided, so one `pcref.doc` string definition swallowed the following pages;
font changes did not carry across source lines, so `\fB` on one line and its
text on the next lost the emphasis; `.ft CW` inside displays leaked into the
text; `T{`/`T}` tables mis-parsed.

Checks run over the result:

```
$ grep -c '^\.' doc/papers/*.md | grep -v ':0'      # stray troff requests
doc/papers/ceg.md:1                                  # "..icon" inside a code listing
$ python3 - <<'X'   # every link in INDEX.md and papers/README.md resolves
...
BROKEN doc/INDEX.md -> ARCHITECTURE.md               # written in M4
BROKEN README.md -> doc/ARCHITECTURE.md              # written in M4
```

Known artifacts (documented in `doc/papers/README.md`): `pic` diagrams are
kept as their pic source, `refer` citation keys stay as bare words, `eqn`
input stays in a code block, `T{`/`T}` tables stay as a code block, and source
typos are preserved unchanged.

Status claims were checked against the tree, e.g.:

```
$ grep -rn 'build_ncg' plat/*/build.py | wc -l
26
$ grep -n 'build_cg' plat/pdpv7/build.py
3:from mach.proto.cg.build import build_cg
11:build_cg(name="cg", arch="pdp")
$ ls util/ego
Action bo build.py ca cf cj cs descr em_ego ic il lv ra share sp sr ud
$ grep -rn 6500 --include=build.py . | wc -l
0
$ grep -c callname lib/descr/fe
11
```
