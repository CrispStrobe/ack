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
