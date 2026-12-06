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

## M1: Turbo Pascal strings (commit 5dcc1faf2)

`string` = `string[255]`, `string[n]` a packed array [0..n] of char with the length
in element 0.

Manual check of the golden behaviours:

```sh
ack -mem44 t9.p -o t9.out && em_int t9.out
[abcde] 5            # string[5] truncates 'abcdefgh'
[abcdeCD] 7          # concatenation, length
 true  true false  true   # 'ab'='ab', 'ab'<'ac', 'ab'<>t, t>'ab'
ab2                  # s[1]s[2], ord(s[0])
Xb                   # s[1] := 'X'
5                    # length('hello') folded
5 0 255              # high(s) low(s) high(t)
[AB] 2               # #65#66
```

```sh
python3 scripts/test-pascal-extensions.py --staging .obj/nat/staging
18/18 Pascal extension tests passed
```

Bugs found and fixed while testing (all were wrong or missing EM sequences, not
runtime faults):

- `CodePExpr` on a composite whose expression produced its address
  (a concatenation) called `CodeAddress` on a `DSG_LOADED` designator and crashed;
  it now leaves a loaded address alone.
- A character string passed to a string value parameter was copied with the
  parameter's size from a shorter read-only block: the program died with
  "addressing non existent memory".  A length-prefixed copy is made first
  (`CodeStrConstant`), and value parameters must now have equal capacities.
- `asp` after `_tcc` popped 16 of the 20 bytes pushed, and after `_wrs` of a
  string 16 of 12; the EM stack drifted and later statements produced garbage.
  Both counts are fixed (`3*pointer_size+2*int_size` for `_tcc`).
- String operands were passed as the address of element 0, so the length byte was
  copied as the first character; the character address is now `s+1`.
- The empty string was rejected by the lexer; allowed unless `-s`.

## M2: high() and low() (commit c3cf579c8)

Bound of the index type of an array or string, or of a subrange, enumeration,
char, boolean, integer, longint, or of a type identifier, folded to a constant.

```sh
ack -mem44 high_low.p -o high_low.out && em_int high_low.out
101     # high(v) low(v) for array [1..10]
30      # two-dimensional array: upper bound of the first index type
330
20
71
10
2550
2147483647-2147483647
20
71
1234567
```

`high_low` was wrong at first for a subrange *type identifier* (`1..7` gave the
integer bounds) because `BaseType()` was applied before `getbounds()`; the subrange
is now used as it is.

## M3: assign/close/reset/rewrite (commit 6dd2d0990)

```sh
ack -mem44 f1.p -o f1.out && em_int f1.out   # assign, rewrite, writeln(f), close,
[hello]                                      # assign, reset, readln(f, s), eof
[world]
$ cat out.txt
hello
world
```

- `reset` on a name that does not exist traps with `reset error` (ERESET).
- A file variable without `assign` still behaves as an ISO anonymous file with a
  temporary file behind it (`rewrite`, `writeln`, `reset`, `read` all still work).
- `readln(s)` from standard input reads a line into a string:
  `printf 'hello world\nab\n' | em_int f2.out` gives `[hello world] 11` and `[ab] 2`.
- em22: the same program compiles and runs with identical output.
- cpm: `rewrite(f)` never linked before this change (`Undefined: _unlink`, because
  `plat/cpm/libsys` had no `unlink`); `plat/cpm/libsys/unlink.c` now implements it
  with the BDOS delete call and both the ISO and the assign program link.  The
  binaries were not run: there is no CP/M boot image in this fleet.

