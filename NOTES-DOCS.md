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
ack        partly outdated   17002 bytes  <- doc/ack.doc
em         partly outdated  142926 bytes  <- doc/em/title.nr (+15)
ncg        current           86575 bytes  <- doc/ncg.doc
...                                            (28 papers in total)
val        historical        12575 bytes  <- doc/val.doc
v7bugs     historical         6609 bytes  <- doc/v7bugs.doc
$ wc -l doc/papers/*.md | tail -1
   19947 total
```

28 papers converted (the set `doc/Makefile` lists as RESFILES); `doc/sparc/`
is not in that set and no SPARC back end is built, so it stayed unconverted.
The byte counts above are from the final generator; running the script again
must reproduce them exactly (checked with `git status` after a rerun).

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

## M3 — man pages

Rendered and lint-checked every page that changed with
`mandoc -man -T lint <page>` (mandoc auto-detects mdoc otherwise and reports
".TH: skipping unknown macro"); all are clean apart from two pre-existing
80-column style notes, which were fixed.

Build used for the behaviour checks: the TASK-DOCS command, 4519/4519 steps:

```
$ ls .obj/nat/staging/bin
aal ack aelflod anm ashow asize aslod astrip
$ .obj/nat/staging/bin/ack -mem44 t.c -o t.e && .obj/nat/staging/lib/ack/em_int t.e; echo $?
42
```

### util/ack/ack.1.X

- Added a **TARGETS** section. The page named no target at all. It now lists
  the 23 platforms that have a `plat/*/build.py` (the build derives `PLATS`
  from exactly those), with backend and assembler, and says so; `plat/qemuppc`
  has a descriptor but no build file and is called out separately. Verified:
  `ls plat/*/build.py | wc -l` = 23, `ls plat/*/descr | wc -l` = 24.
- Descriptor location corrected to `{EM}/share/ack/descr/<target>`
  (`Makefile: PLATIND = $(INSDIR)/share/ack`); confirmed by
  `ls .obj/nat/staging/share/ack/descr` (cpm em22 em44 fe) after the build.
- `-O4` phase list was missing `CF`; `util/ego/em_ego/em_ego.c` has
  `O4phases[] = { IL, CF, CS, SR, CJ, BO, SP, UD, LV, RA, 0 }`.
- The page referred to "the table at the end of this manual page" for
  optimizer names, but has no such table. Replaced by naming the
  transformations: `opt`, `ego`, `opt2` (`grep -n '^name ' lib/descr/fe`).
- `SA` (a phase name that does not exist) → `RA` in the phase-ordering rules.
- The `-.suffix` paragraph listed `abc` (not a call name any more) and missed
  the current ones; now names `f2c acc apc pc m2 ocm basic a68s` from
  `lib/descr/fe`.
- Re-wrapped the two >80-column lines.

Checked but left unchanged: `-O0` really does select the same path as leaving
`-O` out —

```
$ ack -mem44 -c o.c -o /tmp/o_none.e ; ack -mem44 -O0 -c o.c -o /tmp/o_O0.e
$ md5 /tmp/o_none.e /tmp/o_O0.e
MD5 (/tmp/o_none.e) = 6de64a5a15dd9e108db11f592b77bf93
MD5 (/tmp/o_O0.e)  = 6de64a5a15dd9e108db11f592b77bf93
```
(and bare `-O` differs, `d570496eac4c1982ca234d79372937c3`).

### util/int/int.1

Already documents `-E`, `-B`, `-S`, `-n`, `-i`… `-W`. Verified against the
built interpreter instead of editing:

```
$ em_int t.e ; echo $?                          # 42 = the program's return value
$ em_int -n5 t.e ; echo $?
em_int: instruction limit of 5 exceeded (5 executed, next EM PC 13)
152                                             # SIGXCPU, as documented
$ em_int -n0 t.e ; echo $?
42                                              # -n0 means no limit
$ em_int -n abc123 t.e ; echo $?
em_int: bad instruction limit: -n
1
$ em_int -B4 l.e ; echo $?
em_int: line stop: event 2, instructions 13, line 4, frame 2147483572, next EM PC 28, file .obj/probe/l.c
152
$ em_int -B4:.obj/probe/l.c l.e ; echo $?      # file-qualified form
152
$ em_int -E2 -B4 l.e ; echo $?
42                                              # -E2 skips the event that -B4 wanted
```
The message file default (`int.mess`, `main.c:42`), the `int.tally` name
(`tally.c:116`) and `e.out` default (`main.c:55`) match the page. No edit.

### lang/pc/comp/em_pc.6

All documented options are live (`DoOption` in `options.c` plus the
`options[]` table read all over `lang/pc/comp`). No Turbo Pascal extensions
exist in the code, so a paragraph now says they are proposed in an open pull
request and are deliberately not documented here until merged — no
duplication of the PR's work.

### util/led/led.6

`-S` (statistics) existed in `main.c` but was undocumented; added, and
described from `do_statistics()` (prints `mem 0: full .., free ..` per memory
area on stderr). `-O` (i51 static frames) checked against `util/led/ovl.c`
(`ovl_pass0`), so the text stays.

### util/arch/aal.1

`l` ("put temporary files in the local directory") is no longer implemented:
`archiver.c`'s option switch has no `l` and unknown keys reach `usage()`.
Temporary files come from `sys_maketempfile()` (`archiver.c:501`), i.e. from
the host temp directory. Removed the `l` paragraph; documented `u` (only with
`r`, `archiver.c:512`/`:733`), `p` (print members) and `s` (accepted and
ignored under `#ifdef AAL`), which were missing.

### util/amisc/anm.1

The section column can print `S` for a section symbol (`anm.c:275`) but the
page only listed `F`, `M`, `E` and `-` as type indicators; `S` added. Verified
against real output:

```
$ anm t.o
       0  3  S .bss
       0  2  S .data
       0  U  E .pro0
```

`ashow.1`, `asize.1` and `esize.1` match their programs; `esize` is not built
by `util/misc/build.py` (only `em_decode`/`em_encode` are), which the index
now records.

## M4 — doc/ARCHITECTURE.md

Written from the tree, not from the papers. Sources used:

```
$ grep -n '^name ' lib/descr/fe
12:name cpp  38:name f77  55:name cem  84:name pc  109:name m2
133:name ocm 147:name basic 163:name a68s 174:name encode 182:name opt
195:name ego 213:name opt2 224:name decode
$ sed -n '1,110p' plat/cpm/descr          # var w/p/l/f/d, be/asopt/as/led/cv
$ sed -n '20,45p' plat/em44/descr         # asld: .k.m.a.g -> e.out via em_ass
$ grep -n 'build_ncg\|build_mcg\|build_cg\|build_top' plat/*/build.py
$ sed -n '1,20p' mach/proto/ncg/build.py  # ncgg + mach/<arch>/ncg/table + mach.c
$ grep -n 'O2phases\|O3phases\|O4phases' util/ego/em_ego/em_ego.c
$ grep -n 'all_' lang/cem/libcc.ansi/build.py    # 270: name=f"all_{plat}"
```

Cross-checks that actually ran:

```
$ ack -mem44 -c prog.c && em_int prog.e ; echo $?      # EM route (asld/e.out)
42
$ ack -mcpm prog.c -o m.com && file m.com               # native route incl. cv
m.com: data                                             # 426-byte CP/M image
$ ack -mBOGUS prog.c
ack: Cannot find description for BOGUS
```

Two corrections found while writing it and applied: `em24` builds its own
libraries in `mach/em24` (not shared with `mach/em22`), and the EM platforms
have no `as`/`led`/`cv` steps — they use one `asld` transformation
(`plat/em44/descr:29-33`). The `.e` → `.e.out` claim was dropped for the
front-end description for the same reason: that route is `asld` in the
platform description, and `lib/descr/fe` has no `emass` entry.
