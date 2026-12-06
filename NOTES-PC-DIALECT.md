# em_pc dialect gaps: Turbo strings, high/low, text-file procedures

Branch: `feat/em_pc-turbo-strings` (worktree `/Users/christianstrobele/code/local/ack-pc-dialect`).
Everything below was run in this worktree; nothing was pushed.

## Build

```sh
mkdir -p .obj/nat/tmp && sed 's/^PLATS = all$/PLATS = em44 em22 cpm linux386/' Makefile > .obj/nat/Makefile
TMPDIR=$PWD/.obj/nat/tmp PYTHONPATH=/Users/christianstrobele/code/local/ack/.obj/python-deps \
  gmake -f .obj/nat/Makefile OBJ=.obj/nat PREFIX=$PWD/.obj/nat/staging LUA=lua NINJA='ninja -j3' AB_SANDBOX=no +compiler
```

The first run failed in `lang/a68s/bootstrap.py` with `RuntimeError: cpem emit a68s1s1
timed out` (the 30 s `util/int` limit) at 2630/5281 with the machine at load average
~85. Rerunning the same command resumed in ninja and finished: `[2652/2652]`. That is
the known scheduling artefact, not a regression.

## Baseline (before any change)

Harness from `~/code/pascal-basic-corpus` (read only; results written into this
worktree):

```sh
cd ~/code/pascal-basic-corpus
ACKDIR_NATIVE=/Users/christianstrobele/code/local/ack-pc-dialect/.obj/nat/staging \
  python3 tools/compare_pascal_variants.py --engines ack --jobs 6 \
  --out /Users/christianstrobele/code/local/ack-pc-dialect/.obj/corpus/ack-before.jsonl
```

Result: 2573 files, **841 build = 32.7 %** (1732 error), which reproduces the figure
in the task statement.
