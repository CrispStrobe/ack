# em_pc dialect gaps: Turbo strings, high/low, text-file procedures

> **Note:** This is the historical M1–M5 / Round-2 engineering log for early
> `em_pc` Turbo Pascal extensions. For the current supported Pascal dialect,
> strict ISO 7185 (`-Rpc-s`) conformance, and compatibility gaps vs. other
> compilers, see [doc/PASCAL-DIALECT.md](doc/PASCAL-DIALECT.md) (and
> [doc/BASIC-DIALECT.md](doc/BASIC-DIALECT.md) for ACK BASIC).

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


## M4: measurement on the corpus (same 2,573 files)

The same harness, the same binary directory as the baseline, results in
`.obj/corpus/ack-before.jsonl` and `.obj/corpus/ack-final2.jsonl`
(the run of the committed tree, after the data-block-1 fix below):

```sh
ACKDIR_NATIVE=$PWD/.obj/nat/staging python3 tools/compare_pascal_variants.py \
  --engines ack --jobs 6 --out /Users/christianstrobele/code/local/ack-pc-dialect/.obj/corpus/ack-final2.jsonl
```

| run | files | build ok | rate |
| --- | ---: | ---: | ---: |
| before (main as it was) | 2573 | 841 | 32.69 % |
| after (this branch)     | 2573 | 865 | 33.62 % |

24 files build now that did not before, **none of the 841 files that built
before fails now** (set difference on `id` where `build == "ok"`).

```
github/pascal/fpc-iso/tests/test/tisoreset.pas
github/pascal/gopas/testdata/pvs/DEVIANCE/DEV094.PAS
github/pascal/lacsap/test/Basic/calcwords.pas
github/pascal/lacsap/test/Basic/wc.pas
github/pascal/lacsap/test/File/copyfile.pas
github/pascal/lacsap/test/File/copyfile2.pas
github/pascal/pascal-compiler-testing/test/shouldPass/multipleVar.pas
github/pascal/pascal-compiler-testing/test/shouldPass/vonVolker/test12.pas
github/pascal/pascal-compiler-testing/test/shouldPass/vonVolker/test13.pas
github/pascal/psharp-pc/examples/conditionals.pas
github/pascal/psharp-pc/examples/filecopy.pas
github/pascal/psharp-pc/examples/fileread.pas
github/pascal/psharp-pc/examples/filetest.pas
github/pascal/psharp-pc/examples/filewrite.pas
github/pascal/psharp-pc/examples/records.pas
github/pascal/psharp-pc/examples/students.pas
github/pascal/psharp-pc/examples/typecheck_valid.pas
rosettacode/pascal/angle-difference-between-two-bearings-1
rosettacode/pascal/leonardo-numbers-1
rosettacode/pascal/read-a-file-character-by-character-utf8
rosettacode/pascal/read-a-file-line-by-line
rosettacode/pascal/reverse-a-string-4
rosettacode/pascal/subleq
rosettacode/pascal/user-input-text
```

Of the 841 files that built in both runs, 839 print exactly the same
normalised output.  The two that differ are the same program cut short by
the harness' 10 CPU-second limit under the machine's load, not a change of
behaviour:

- `anti-primes-2` (marked "Very slow"): before, 133.7 s of wall time and output
  up to 2520; after, 10.2 s and output up to 5040.  Run by hand with
  `ulimit -t 25` it continues to 7560, so both records are prefixes of the same
  output.
- `square-free-integers-2`: `exit=1` at 108 s before, `exit=0` at 6.1 s after,
  with the same first and last lines.

`DEV094.PAS` is a PVS DEVIANCE test: it requires that `'CAT' < 'HOUND'`
(character strings of different lengths) be *rejected* by ISO 7185 6.4.5.
It is accepted by default now, like by Turbo Pascal and FPC, and rejected
again with `-Rpc-s` (`"<": incompatible types`), which `neg_strict_strings.p`
checks.

Why 24 and not the ~62 the task estimated: the corpus files that use strings
almost always use other unsupported things too.  Of the 286 still failing
files that declare a string, only two would build if only the remaining Turbo
string *helpers* were added; the first error is an undeclared identifier
(mostly `uses`d units, `pi`, `random`) in 23, a function with a string result
in 9, a compound assignment (`s += ...`) or other syntax in the rest.

## M5: tests

`scripts/test-pascal-extensions.py` (a Linux CI job runs it after the Pascal
division test) with `--staging .obj/nat/staging`:

```
20/20 Pascal extension tests passed
```

New programs in `tests/pascal-extensions/`:

- `turbo_string.p` / `.out` — truncating assignment, length, concatenation,
  the six comparisons, `s[0]`, `s[i]`, `length` of a character string and of
  the empty string.
- `turbo_string_ops.p` / `.out` — strings in arrays, as value and variable
  parameters (with truncation to the formal capacity), nested concatenation,
  `firsts('')`, `ord(a[1][0])`.
- `high_low.p` / `.out` — arrays (also two-dimensional), strings, a subrange,
  an enumeration, the predefined ordinal types, and a `for` loop over
  `low(k)..high(k)`.
- `text_files.p` / `.out` — `assign`, `rewrite`, `writeln(f, ...)`, `close`,
  `assign`, `reset`, `readln(f, s)`, `eof`, and truncation of a long line.
- `neg_strict_strings.p` — rejected under `-Rpc-s`: `string`, `length`,
  `high`, and `'CAT' < 'HOUND'` (ISO 6.4.5).
- `trap_name.p` — a run-time error message must start with the source file
  name, which the runtime reads from data block 1.

Other Pascal suites of the tree, run against the same staging:

```sh
python3 scripts/test-pascal-file-layout.py --frontend .obj/nat/staging/lib/ack/em_pc
{"status": "passed", "summary": {"layoutCases": 6, "layoutCasesPassed": 6,
 "invalidFlags": 5, "invalidFlagsRejected": 5}, ...}

python3 scripts/test-pascal-division.py --staging .obj/nat/staging --target em44 \
        --em-interpreter .obj/nat/staging/lib/ack/em_int
12/12 cases passed       # linux386 cases need a Linux host, not run here

python3 scripts/test-pascal-pointer-widths.py --staging .obj/nat/staging \
        --runner .obj/nat/staging/lib/ack/em_int
passed
```

`test-pascal-writes.py` needs an 8051 emulator (`--emu8051-run`), which is not
installed here; it was not run.

### A regression the suites caught

`test-pascal-division` failed the em44 *pascal* fixture with
`, 5: assertion failed` instead of `main.p, 5: assertion failed`: the run-time
library reports `<program name>, line N: ...` and finds the name through
`fil .1`, i.e. in data block 1, which main.c fills before reading the
declarations.  Creating the predefined string[255] type in `AddRequired()`
allocated its array descriptor first and took block 1.  Fixed by emitting the
name block before `AddRequired()` (commit e7c3b692e); `trap_name.p` now guards
it, and the corpus was re-measured with the fixed compiler (same numbers).

## Open problems

- A function cannot have a `string` result (Turbo allows it); 9 of the
  remaining string-using corpus files fail there first.
- `read(f, s)` (without `ln`) is not accepted for strings, and `copy`, `pos`,
  `delete`, `insert`, `upcase`, `str`, `val` are not predefined.  Adding them
  alone would unblock only two of the 286 still failing string-using files.
- A `var` parameter of a string type still requires the same type (same
  capacity), because a variable parameter passes the address rather than a
  copy.
- Turbo units (`uses`), typed constants (`s: string = 'x'`), compound
  assignment (`s += 'x'`), `writeln` of an enumeration and FPC/Delphi syntax
  remain unsupported; they dominate the remaining corpus failures.
- The `-s` mode is checked by the tests above, but the whole 2,573-file corpus
  was not run with `-Rpc-s`; the PVS conformance suites inside it are compiled
  in default mode, so the extensions are visible to them (DEV094 now builds by
  default, which is the intended Turbo behaviour).

## Round 2: closing the measured gaps

Measurement after each batch with the same harness, `.obj/corpus/`:

| batch | files | build ok | rate | new | regressed |
| --- | ---: | ---: | ---: | ---: | ---: |
| before          | 2573 | 841 | 32.69 % | - | - |
| A: cheap builtins | 2573 | 875 | 34.01 % | 34 | 0 |
| B: "result"       | 2573 | 878 | 34.12 % | 37 | 0 |

(A's `ack-a.jsonl`, B's `ack-b2.jsonl`; both diffed against
`.obj/corpus/ack-before.jsonl` on the build verdict.)

Batch A (`f709355de`): random, random(n), randomize, sizeof, inttostr,
copy, pos, delete, insert, upcase, str, val, paramcount, paramstr, byte,
shortint, word, longword, and write of an enumerated value as its ordinal.
The runtime work is `libpc/rnd2.c` and `libpc/strfn.c`.

Batch B (`9443eeba6`, fixed by `b2ce74599`): "result" as the function result
inside a function, readable and assignable; assigning it also sets the
run-time "function result assigned" flag.  The first version defined
`result` in the function heading, which broke the two corpus programs that
declare their own `result` local (`factorial-1`, `temperature-conversion`);
the variable is now defined after the body's declarations and only when the
body did not declare one.

Why the ~100 single-letter "identifier not declared" files (batch D):
sampled by hand, they are mostly *cascades*, not a missing var handling.
`lacsap/sieve.pas` is the pattern: it has a second `var` section *after*
the procedure declarations,

    procedure Sieve; ... end;
    var i: integer;
    begin ... end.

which ISO 7185 allows nowhere and which the grammar rejects, after which
every later identifier is undeclared.  Other files in the group use `uses`
(units) or declare types the front end does not know yet.

### Batch D: declaration parts after the routines (10f3b8236)

| batch | files | build ok | rate | new | regressed |
| --- | ---: | ---: | ---: | ---: | ---: |
| before        | 2573 | 841 | 32.69 % | - | - |
| D: late decls | 2573 | 887 | 34.47 % | 9 (46 vs baseline) | 0 |

The census of the 951 files that still fail, by first non-warning
diagnostic, is now:

     73  identifier X not declared
     31  identifier deleted                       (parse)
     21  ; missing before identifier              (parse)
     21  identifier missing before end            (parse)
     19  / deleted                                (parse)
     18  : deleted                                (parse)
     15  type incompatibility in assignment
     15  identifier missing before ;              (parse)
     15  identifier missing before )
     14  , missing before identifier
     12  = deleted
     12  begin missing before identifier
     12  garbage at end of program

so the largest single group is no longer a missing builtin but the
*parser*: `identifier deleted`, `; missing`, `: deleted`, `garbage at end
of program` are mostly Turbo/P6 syntax the grammar stops at (`arrayinit`,
`default`, `inline`, `boolops`, `cap` in lacsap).  A parse-level survey of
those, one construct at a time, is the next cheap batch.

What is left of the user's list (C): typed constants, compound assignment
(`+=`), string results of user functions, string var-parameters of any
capacity, `read(f, s)`.  None of them appeared in the census's top bucket,
and each costs a compiler change of its own:

  * typed constants need initialised data (a read-only constant written to
    an EM block at load time), which the bss/data encoding does not do yet;
  * compound assignment needs a fresh designator for the right-hand side
    (the AST node is already resolved, so it cannot simply be shared);
  * a string function result needs a different calling convention (the
    caller must supply the 256-byte block), which touches CodeCall,
    CodeFuncDesig and the -nfa flag.

### Next task's brief: units

392 of the corpus files have a `uses` clause; in 17 currently-failing files
`uses` is what the compiler reports.  A unit is not a parser trick: it needs
`unit U; interface ... implementation ... end.`, a symbol table per unit,
`-u` search paths, and the archive members the linker must pull in.  Even a
stub that accepts and discards the clause only helps where the program does
not use the unit's symbols; measure that first by accepting the clause and
re-running the corpus, before deciding.

### Next task's brief: dynamic strings

135 corpus files mention `setlength`; 32 of the currently-failing files
reach it, 2 have it as their first diagnostic.  `setlength`/`length` on a
`string` with no capacity, `+`, `copy`, `delete` and the heap: this is the
dynamic-string implementation (a descriptor with capacity on the heap),
which the current Turbo string (a fixed `array[0..cap] of char`) cannot
express.  It touches the type system, codegen and libpc; not a batch, a
task of its own.

### Batch C1: compound assignment (9931808f6)

| batch | files | build ok | rate | new | regressed |
| --- | ---: | ---: | ---: | ---: | ---: |
| before          | 2573 | 841 | 32.69 % | - | - |
| C1: += -= *=    | 2573 | 888 | 34.51 % | 1 (47 vs baseline) | 0 |

`+= -= *=` for ordinals, real and Turbo strings.  One corpus file is
unblocked; the value is compatibility (93 files use it, almost none of them
build under fpc either, so it cannot move the score much).

### What is still open in C, and why it is not a batch

  * typed constants (`const s: string = 'x'; k: integer = 5;`,
    `a: array[1..3] of integer = (1,2,3)`).  39 corpus files have the
    shape.  They need *initialised* data: a variable whose contents are
    written by a rom at load time.  EM can do it (`rom` + `blm` in an
    initialisation call, or a data block copied by the startup code), but
    the compiler has no notion of a variable with an initial value today:
    BssVar() writes a zero-initialised block for every global.  The clean
    way is a new def kind (D_TYPEDCONST) with a rom image and a startup
    pass that copies it, which is also what the string form needs.
  * a string result of a user function: the caller must supply the 256
    byte block, so CodeCall, CodeFuncDesig and the -nfa flag all change.
    14 corpus files report "function has an illegal result type".
  * string var-parameters of any capacity: unsafe without passing the
    actual's capacity at run time (the callee truncates to its own
    capacity and would overrun a shorter actual), so it is left alone.
  * read(f, s): Turbo Pascal only allows read into char/integer/real;
    nothing to add.
