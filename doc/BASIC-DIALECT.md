# ACK BASIC (`em_bem` / `libbasic`) Dialect Guide and Compatibility Gaps

This document describes the BASIC dialect implemented by ACK's BASIC compiler
frontend (`em_bem`) and runtime library (`libbasic`), and outlines its
capabilities and gaps compared to GW-BASIC, QBasic/QuickBASIC 4.5, FreeBASIC,
QB64, ANSI Full BASIC (True BASIC), and classic home-computer BASICs.

## Dialect Overview

ACK BASIC (`em_bem`) originated as a line-numbered Microsoft/GW-BASIC and ANSI
Minimal BASIC (X3.60) compiler targeting the EM intermediate representation.
It has been extended to cover the most widely used features across:

- **Microsoft BASIC-80 / GW-BASIC / BASICA** (classic 1970s–1980s games and
  utilities)
- **ANSI Minimal BASIC (X3.60) & ANSI Full BASIC (X3.113) / True BASIC**
  (structured control flow, `DECLARE`/`EXTERNAL FUNCTION`/`SUB`, `DEF..END DEF`,
  `SELECT CASE`, `INPUT PROMPT`)
- **QBasic / QuickBASIC** (`DO..LOOP`, block `IF..ELSEIF..ELSE..END IF`,
  `SELECT CASE`, `EXIT DO|FOR|SUB|FUNCTION`, `UCASE$`/`LCASE$`/`LTRIM$`/`RTRIM$`)
- **DEC BASIC-PLUS / RSTS-E & TI-99/4A** (`\` statement separator, `CHANGE`,
  `SEG$`, `&` string concatenation, `OPEN ... AS FILE`, `LINPUT`, `PRI`, `!`
  inline comments)

Programs are compiled ahead-of-time to native machine code (or EM bytecode)
across ACK's target platforms—not interpreted.

---

## Supported Dialect

### Program Structure & Lexical Rules

- **Line numbers:** `0` through `999999`; out-of-sequence line numbers are
  accepted with a warning (duplicate line numbers remain an error).
- **Comments:** `REM`, `'`, and ANSI/DEC `!` inline comments; unnumbered `REM`
  lines are tolerated once a numbered line has been seen (files with no line
  numbers at all are rejected).
- **Separators:** `:` multi-statement lines, DEC `\` statement separator
  (disambiguated from integer division `\`), and TI-99 `PRINT` newline `:`.
- **Header & hardware no-ops:** ANSI Full BASIC `PROGRAM "name"` / `PROGRAM Id`
  is accepted as a no-op; classic screen/graphics/audio statements (`CLS`,
  `LOCATE`, `COLOR`, `SCREEN`, `LINE`, `CIRCLE`, `PAINT`, `DRAW`, `PSET`,
  `PRESET`, `SOUND`, `PLAY`, `BEEP`, `KEY`, `SCROLL`, `VTAB`, `HTAB`, `HOME`,
  `DEF SEG`, `CALL CLEAR/HCHAR/VCHAR/...`, `GET`/`PUT` graphics, `TIME$`/`DATE$`
  setters) are parsed cleanly as warning no-ops so console logic still compiles.
- **Literals & identifiers:** Decimal, scientific (`E`/`D`), hexadecimal (`&H`),
  octal (`&O`), type suffixes (`%`, `!`, `#`, `$`), `DEFINT`/`DEFSNG`/`DEFDBL`/
  `DEFSTR`, doubled-quote string escapes (`""`), and classic spaceless syntax
  (e.g. `FORI=1TO10`, `IFX=1THEN100`, `GOTO100`).
- **Separate array/scalar namespaces:** `DIM T(10)` and scalar `T` may coexist
  in the same program.

### Structured & Classic Control Flow

- **Branching:** `GOTO` / `GO TO`, `GOSUB` / `GO SUB`, `RETURN`, `ON expr GOTO`
  and `ON expr GOSUB` (including empty fallthrough slots like `ON K GOTO 10,,30`).
- **Single-line `IF`:** `IF cond THEN line|stmts [ELSE line|stmts]`,
  `IF cond GOTO line`, `IF cond GOSUB line`, and `THEN`-less
  `IF cond PRINT|LET|RETURN|STOP|END`.
- **Block `IF`:** multi-line `IF cond THEN ... ELSEIF cond THEN ... ELSE ... END IF`
  (and `ENDIF`).
- **`SELECT CASE`:** `SELECT CASE expr` with `CASE v1, v2`, `CASE a TO b`,
  `CASE IS <op> expr`, `CASE ELSE`, and `END SELECT` (supports integer, float,
  double, and string selectors, and nesting).
- **Loops:** `FOR..TO..[STEP]..NEXT` (single or omitted loop variable),
  `WHILE..WEND`, `DO [WHILE|UNTIL cond] ... LOOP [WHILE|UNTIL cond]`, and
  `EXIT DO` / `EXIT FOR`.
- **Procedures & functions:**
  - Single-line `DEF FNname(args) = expr` (including forward references and
    optional space `DEF FN R(X)`).
  - Multi-line `DECLARE [EXTERNAL] FUNCTION|SUB`, `[EXTERNAL] FUNCTION name(args) ... END FUNCTION`,
    `[EXTERNAL] SUB name(args) ... END SUB`, `DEF name(args) ... END DEF`,
    `CALL subname(args)`, `EXIT FUNCTION`, `EXIT SUB`, and recursion.
- **Assignments & data:** `LET` (optional) including comma-separated
  multi-assignment `LET A = 1, B = 2`, `SWAP`, `DATA`/`READ`/`RESTORE`
  (including unquoted strings with spaces and empty items), `OPTION BASE 0|1`,
  `DIM` with constant or runtime dynamic bounds, `lo TO hi` bounds, and `[expr]`
  bracket synonym for `(expr)`.
- **DEC `CHANGE`:** `CHANGE A$ TO ARR` and `CHANGE ARR TO A$` ASCII byte-array
  conversion.

### I/O & Built-in Functions

- **Console I/O:** `PRINT` / `?` / `PRI`, `PRINT USING` (with `;`, `,`, or `:`
  separator), `TAB`, `SPC`, `INPUT` (with `;`, `,`, `:`, or omitted separator,
  and ANSI `INPUT PROMPT "str": vars`), `LINE INPUT`.
- **File I/O:** `OPEN` (`FOR INPUT|OUTPUT|APPEND AS #n`, `AS FILE #n`, and
  GW-BASIC mode-string syntax), `PRINT #n`, `WRITE #n`, `INPUT #n`,
  `LINE INPUT #n`, `INPUT$(n, #ch)`, `EOF(n)`, `CLOSE`.
- **String functions:** `LEN`, `LEFT$`, `RIGHT$`, `MID$` (function and
  statement), `SEG$`, `INSTR`, `CHR$`, `ASC`, `STR$`, `VAL`, `STRING$`,
  `SPACE$`, `HEX$`, `OCT$`, `UCASE$`, `LCASE$`, `LTRIM$`, `RTRIM$`, `TIME$`,
  `DATE$`, `INKEY$`, `&` and `+` concatenation.
- **Math & system functions:** `ABS`, `SGN`, `INT`, `FIX`, `CINT`, `CSNG`,
  `CDBL`, `SQR`, `SIN`, `COS`, `TAN`, `ATN`, `EXP`, `LOG`, `RND`, `RANDOMIZE`,
  `MOD` (infix operator and ANSI 2-arg `MOD(a, b)` function), `\`, `^`, bitwise
  `AND`/`OR`/`XOR`/`NOT`/`EQV`/`IMP`, `=>`/`=<`, `TIMER`, `CSRLIN`, `PEEK`/
  `POKE` (runtime stubs), `INP`, `SYSTEM`, `STOP`, `END`.

---

## Comparison & Gaps vs. Other BASIC Implementations

| Feature / Area | ACK `em_bem` | GW-BASIC / BASICA | QBasic / QB 4.5 | FreeBASIC / QB64 | ANSI Full BASIC / True BASIC |
| --- | --- | --- | --- | --- | --- |
| **Line-numbered programs** | Full (`0..999999`) | Full (`0..65529`) | Optional | Optional | Optional |
| **Unnumbered / label-based programs** | **Gap** (requires line numbers) | N/A | Full | Full | Full |
| **Block `IF` / `DO..LOOP` / `SELECT CASE`** | Full | N/A | Full | Full | Full |
| **`SUB` / `FUNCTION` / `DEF..END DEF`** | Full (global/param scope) | `DEF FN` only | Full (`SHARED`/`STATIC`) | Full (+ `BYVAL`/`BYREF`, overloading) | Full (`LOCAL`/`PUBLIC`) |
| **User structs (`TYPE..END TYPE`)** | **Gap** | N/A | Full | Full (+ OOP/classes in FB) | N/A |
| **Dynamic `DIM` & `lo TO hi` bounds** | Supported | Dynamic `DIM` | Full (`REDIM PRESERVE`) | Full | Full (`MAT REDIM`) |
| **Matrix operations (`MAT READ/PRINT/+/INV`)** | **Gap** | N/A | N/A | Library | Full |
| **String slicing `S$(i TO j)` / parens-free `LEN S$`** | **Gap** (Sinclair/ZX dialect) | N/A | N/A | N/A | `S$[i:j]` |
| **Error trapping (`ON ERROR GOTO` / `RESUME`)** | **Partial** (stub only) | Full | Full | Full | `WHEN EXCEPTION IN` |
| **Random-access binary files (`FIELD`/`GET`/`PUT`/`CVD`/`MKD$`)** | Partial (`FIELD`/`LSET`/`GET`/`PUT` parsed) | Full | Full | Full | Full |
| **Graphics, sound, screen memory (`SCREEN`/`PSET`/`DRAW`/`SOUND`)** | **No-op stubs** (console logic compiles) | Full (CGA/EGA/PC speaker) | Full | Full (SDL/OpenGL) | Full |
| **Multi-architecture native compilation** | **30 platforms** (8/16/32-bit, EM, CP/M, DOS, Linux, MINIX, 68k, PPC, ARM, MIPS, ...) | Interpreter (x86-16) | x86-16 DOS | Modern 32/64-bit | Commercial VMs |

### Summary of Main Remaining Gaps

1. **Unnumbered / label-based BASIC (QBasic / FreeBASIC / QB64):** `em_bem`
   expects classic line-numbered source lines (line numbers are the basic-block
   key). Modern unnumbered `.bas` files with alphanumeric labels (`MainLoop:`)
   require line numbering before compilation.
2. **User-defined types (`TYPE..END TYPE`) and `AS <Type>` clauses:** Structs,
   typed parameter declarations (`SUB Foo(x AS INTEGER)`), and FreeBASIC
   pointers/classes are not implemented.
3. **Runtime error trapping (`ON ERROR GOTO` / `RESUME` / `ERR` / `ERL`):**
   `ON ERROR GOTO` is accepted to keep legacy programs compiling, but runtime
   exceptions still halt rather than jumping to a handler.
4. **Sinclair / ZX Spectrum syntax:** Parens-free unary builtins (`LEN S$`,
   `VAL A$`), string slicing (`A$(i TO j)`), and string-conditional
   `("S" AND N<>1)` expressions are not implemented.
5. **ANSI Full BASIC `MAT` statements:** Matrix I/O and arithmetic (`MAT A = B + C`,
   `MAT INPUT`, `MAT PRINT`) are not implemented.
6. **Hardware/interactive I/O:** Graphics (`SCREEN`, `PSET`, `LINE`, `CIRCLE`,
   `DRAW`), sound (`PLAY`, `SOUND`), `PEEK`/`POKE` hardware memory maps, and
   non-blocking raw keyboard polling (`INKEY$`) are either stubs or minimal
   POSIX fallbacks.
7. **Multi-variable `NEXT I, J` / `FOR` nesting limits:** Deeply non-structured
   spaghetti `FOR`/`NEXT` crossings (e.g. jumping out of `FOR` loops into another
   loop's `NEXT`) and some machine-specific dialect quirks (C64 `SYS`, Apple II
   `HGR`/`PR#`, TRS-80 `PRINT @`) remain outside scope.

## Regression Suites

- BASIC regression tests (`lang/basic/test/test36.bas` through `test43.bas`,
  including `test43.bas` covering GW-BASIC, DEC, TI-99, QBasic, and ANSI Full
  BASIC extensions) run via:
  `python3 tests/frontend/check.py --ack .obj/staging/bin/ack --platform linux68k --runner .obj/plat/linux68k/emu/+emu/emu`
