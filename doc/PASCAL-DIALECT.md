# ACK Pascal (`em_pc` / `libpc`) Dialect Guide and Compatibility Gaps

This document describes the Pascal dialect implemented by ACK's Pascal frontend
(`em_pc`) and runtime library (`libpc`), how strict ISO mode differs from the
default mode, and where ACK Pascal currently stands compared to Free Pascal
(FPC), Delphi, Turbo Pascal 7, GNU Pascal (GPC), and ISO 10206 Extended Pascal.

## Compilation Modes

| Mode | Flag | Behavior |
| --- | --- | --- |
| **Default** | *(none)* | ISO 7185 Level 1 plus Turbo Pascal / FreePascal compatibility extensions. |
| **Strict ISO 7185** | `-Rpc-s` | Disables all non-standard extensions and enforces strict ISO 7185 Level 0 + Level 1 conformance. |
| **C-string / long** | `-Rpc-c`, `-Rpc-d` | Historical ACK options for C-compatible `string` and `long` types (disabled under `-s`). |
| **Bounds / range checks** | `-Rpc-A`, `-Rpc-R` | `-A` enables array bounds checks; `-R` disables runtime range/result-assignment checks. |
| **Target file buffer** | `-Rpc-B<n>` | Sets the target `struct file` buffer size to match the platform's `PC_BUFLEN` (default 1024; smaller on constrained 8/16-bit targets). |

### Strict ISO 7185 Conformance (`-Rpc-s`)

Under `-Rpc-s`, `em_pc` passes **100%** of the BSI Pascal Validation Suite
(PVS 5.7) compile-time suites for both Level 0 and Level 1 with zero compiler
crashes:

- Level 0 `CONFORM`: 221/221 accepted
- Level 0 `DEVIANCE`: 266/266 rejected
- Level 0 `EXTEND`: 9/9 rejected
- Level 0 `IMPDEF` / `IMPDEFB` / `IMPDEP`: 89/89 accepted
- Level 1 `CONFORMANCE`: 16/16 accepted
- Level 1 `DEVIANCE`: 26/26 rejected
- Level 1 `IMPDEF` / `IMPDEFB`: 3/3 accepted

---

## Supported Dialect (Default Mode)

Everything below is available in default mode and disabled under `-Rpc-s`
(except ISO 7185 Level 0 + Level 1 core features, which are always enabled).

### Core ISO 7185 (Level 0 + Level 1)

- Full ISO 7185 grammar, lexical rules, scoping, sets, variant records, packed
  structures (`pack`/`unpack`), pointer types (`new`/`dispose`), `with`,
  non-local `goto`, procedural/functional parameters, and Level 1 conformant
  array parameters (value and `var`, including assignment between same-schema
  conformant arrays).
- Standard I/O (`read`, `readln`, `write`, `writeln`, `get`, `put`, `reset`,
  `rewrite`, `page`, `eof`, `eoln`) on `input`, `output`, and typed/text files.

### Lexical & Preprocessor Compatibility

- Underscores in identifiers (`my_var`), `//` line comments, `{ ... }` and
  `(* ... *)` comments.
- Hexadecimal (`$1F`, `$FF`), octal (`&017`), binary (`%1010`), and ISO 10206
  based integer literals (`16#2A`, `11#a`, `2#1010`), empty string literals
  (`''`, including in `Write`/`WriteLn` with field widths), double-quoted string
  literals (`"hello"`), and Turbo/FPC character code literals (`#10`, `#$0D`,
  `#13#10`, `'line'#10`).
- Conditional compilation and compiler directives (`{$IFDEF}`, `{$IFNDEF}`,
  `{$ELSE}`, `{$ENDIF}`, `{$MODE ...}`, `{$R+}`, `{$INLINE ON}`, etc.;
  `FPC`/`WINDOWS`/`DELPHI` are undefined by default).
- Include files: `{$I name}` / `{$INCLUDE name}` read the file in place of
  the directive (anywhere, also inside a typed constant's initializer),
  looked for next to the source and then in the current directory; the
  name's case does not matter. `{$I+}`/`{$I-}` remain options.
- Headerless programs (optional `program Name;`), dotted program names
  (`program foo.pas;`), automatic provisioning of omitted `input`/`output`, and
  user shadowing of `input`/`output` in global scope without colliding with
  standard I/O.

### Declarations & Type System

- Repeated, reordered, and post-routine (`late`) `label`, `const`, `type`, and
  `var` sections; identifier labels (`label done; ... goto done; done: ...`).
- Constant expressions in `const` and subrange bounds, including constant string
  `+` concatenation (`const s = 'a' + 'b';`), constant set literals
  (`const Vowels = ['a', 'e', 'i', 'o', 'u'];`), indexing string constants
  (`HexDigits[i]`), compile-time real and power (`**`) arithmetic (`+`, `-`,
  `*`, `/`, `**`, comparisons), and compile-time folding of standard math and
  ordinal builtins (`abs`, `sqr`, `sin`, `cos`, `tan`, `arcsin`, `arccos`,
  `exp`, `ln`, `sqrt`, `arctan`, `log10`, `log2`, `frac`, `int`, `trunc`,
  `round`, `floor`, `ceil`, `power`, `intpower`, `arctan2`, `degtorad`,
  `radtodeg`, `min`, `max`, `sign`, `upcase`, `lowercase`, and 1/2-arg
  `succ`/`pred`).
- **Typed constants:** scalar, string, sets, structured 1D/multi-dimensional
  fixed arrays (including 1D/2D `array of char` initialized from string
  literals and arrays of sets), dynamic arrays (including 2D dynamic arrays and
  dynamic arrays of records: `const Cities: array of TCity = ((name: 'Lagos'; pop: 21), ...);`),
  and structured records (including nested arrays of records and records of
  arrays, emitted as static initialized data):
  `const Origin: TPoint = (x: 10; y: 20; tag: 'P');`
- **Initialized variables:** global and local scalar, string, set, fixed-array,
  dynamic-array, and record initializers (`var a: array[1..3] of integer = (1, 2, 3);`,
  `var p: TPoint = (x: 1; y: 2);`, `var s: TColorSet = [Red, Blue];`,
  including `nil` for pointers and procedural variables) and ISO 10206 `value`
  initializers (`var x: integer value 77;`, `var s: string(20) value 'hi';`).
- **Unpacked and packed `array[lo..hi] of char` parity:** assignment from string
  literals/chars/ShortStrings (with space padding), passing string literals to
  `array of char` value parameters, lexicographical comparisons, and `Read`/
  `ReadLn`/`Write`/`WriteLn`/`WriteStr` on both packed and unpacked char
  arrays.
- **Wide variant records & 0..255 sets:** sparse variant tag tables allow full
  `integer`-typed record variant selectors (`case k: integer of ...`) without
  table-size blowup (strict ISO `-Rpc-s` still enforces ISO 6.4.3.3), and
  default `set of integer` supports `0..255` (`set of Byte`).
- **Procedural and functional types:** `type TBinOp = function(a, b: integer): integer;`
  and `TAction = procedure(x: integer);`, routine assignments (`op := Add` and
  ObjFPC `op := @Mul`), `nil` assignment and `=`/`<>` comparisons, `Assigned(op)`,
  arrays/records of procedural variables (`ops[i](x, y)`), and passing procedural
  variables to higher-order routines.
- **Turbo Pascal short strings:** `string` (`string[255]`), `string[n]`
  (`1..255`), `string(n)` (ISO 10206 spelling), `ShortString`, `AnsiString`,
  `WideString`, `UnicodeString` (mapped to 255-byte short strings), `+`
  concatenation, lexicographical comparisons of differing lengths, `s[0]` length
  byte, `s[i]` indexing, truncating assignment, and `readln(f, s)` / `write(s)`.
- **Dynamic and open arrays:** `array of T` (1D, 2D, and 3D) and Delphi
  `TArray<T>`, `SetLength(a, n[, m[, k]])`, `Finalize(a)`,
  `Copy(a, start, count)`, `Concat(a, b, ...)`, `+` / `+=` array concatenation
  (`a + b`, `a += [x]`), typed constant and initialized variable dynamic arrays
  (`array of T = (...)`, including records and 2D arrays), dynamic array
  literal assignment (`a := [10, 20, 30]`, `a := []`), open-array literal
  arguments (`foo([10, 20, 30])`), passing static arrays (`array[lo..hi] of T`)
  to both `const`/value **and** `var` `array of T` parameters (with automatic
  copy-in/copy-back for `var`), `Length(a)`, `High(a)`, `Low(a)`, `a[i]`
  indexing, `nil` compatibility, and local zero-initialization.
- **Structured function return types:** functions may return `string`, `record`,
  static `array`, `set`, and dynamic `array of T`.
- **Function result alias:** implicit `Result` local variable inside functions
  (unless shadowed by an explicit local named `result`), ISO 10206 explicit
  result variable names (`function f(x: integer) = res: integer;`), and
  Turbo/FPC use of a function's own name as its result variable (`f := f + 1`,
  `f += c`, `Inc(f)`, `SetLength(f, n)`, `f[i] := ...`).
- **Parameter modifiers, forward re-specification, and directives:** `const`
  and ISO 10206 `protected` read-only parameters, `out` parameters, default
  parameter values (`x: integer = 10`, `s: string = 'a'`), repeating full
  parameter lists and return types on definitions of `forward` routines, empty
  parameter lists `p()`, `inline;` procedure/function directive (parsed and
  accepted).
- **Predeclared scalar, array & pointer aliases:** `Byte`, `ShortInt`,
  `SmallInt`, `Word`, `LongWord`, `Cardinal`, `DWord`, `LongInt`,
  `Int8`/`UInt8`, `Int16`/`UInt16`, `Int32`/`UInt32`, `Int64`/`UInt64`/`QWord`
  (mapped to target wide integer), `NativeInt`/`NativeUInt`,
  `SizeInt`/`SizeUInt`, `PtrInt`/`PtrUInt`,
  `Single`/`Double`/`Extended`/`Currency`/`Comp`, `TDateTime`,
  `AnsiChar`/`WideChar`, `UTF8String`/`RawByteString`, `TextFile`, `TBytes`,
  `TIntegerArray`, `TRealArray`/`TDoubleArray`, `TStringArray`, `Types` dynamic
  array aliases (`TIntegerDynArray`, `TStringDynArray`, `TByteDynArray`,
  `TWordDynArray`, `TDWordDynArray`, `TCardinalDynArray`, `TDoubleDynArray`,
  `TSingleDynArray`, `TRealDynArray`, `TBooleanDynArray`, `TCharDynArray`,
  `TLongIntDynArray`, `TInt64DynArray`), `TReplaceFlags` (`rfReplaceAll`,
  `rfIgnoreCase`), `Pointer` (untyped generic pointer), `PChar`/`PAnsiChar`
  (supported in `Write`/`WriteLn` and `PChar(ShortString)` casts),
  `PByte`, `PBoolean`, `PShortInt`/`PInt8`, `PSmallInt`/`PInt16`,
  `PWord`/`PUInt16`, `PInteger`, `PLongInt`, `PUInt32`/`PLongWord`/`PCardinal`/
  `PDWord`, `PNativeInt`/`PNativeUInt`, `PInt64`/`PUInt64`/`PQWord`,
  `PSingle`/`PDouble`/`PExtended`, `PString`.
- **Built-in unit shims (`uses`):** `System`, `SysUtils`, `Math`, `StrUtils`,
  `DateUtils`, `Crt`, `Dos`, `Types`, `Classes` (including Delphi dotted names
  like `System.SysUtils`) and unit-qualified lookups for routines and types
  (`SysUtils.Format`, `Math.Power`, `Types.TIntegerDynArray`, etc.).
  FPC runtime helpers without effect here (`cthreads`, `cmem`, `heaptrc`,
  `lineinfo`, `objpas`) are accepted and ignored.
- **Built-in `gmp` unit:** `uses gmp` provides `mpz_t` and the `mpz_*`
  integer routines of Free Pascal's GMP binding (init/set/get, string
  conversion in bases 2..36, add/sub/mul, truncating/floor/ceiling division
  and remainders, `pow_ui`, `powm`, `sqrt`, `gcd`/`lcm`, comparisons,
  `probab_prime_p`, `nextprime`, 2^n shifts) and `mp_printf` with one
  argument (`%Zd`, `%Zx`, `%Zo`, `%s`), implemented in libpascal
  (`gmprt.c`), so no external library is needed. Not provided: `mpq_*`,
  `mpf_*`, the `MPInteger` / `z_*` API (it needs routine overloading) and
  bitwise `mpz_and`/`ior`/`xor`. A `gmp.pas` beside the program takes
  precedence.
- **Implicit `PChar` conversions:** a string, character string or `Char`
  assigned or passed (by value) to a `PChar` becomes a NUL-terminated copy
  on the heap; a `PChar` assigned or passed to a string is copied into it
  (up to 255 characters). `length(p)` and `write(p)` accept a `PChar`.
- **Text after the final `end.`** is ignored, as in FPC.
- **User units (separate compilation):** `unit U; interface ... implementation
  ... end.` compiles with `ack -c` to an object file. Bodies may be
  `initialization ... [finalization ...] end.`, `begin ... end.`, or plain
  `end.`. A program (or another unit) that says `uses U` reads U's interface
  from `U.pas`, `U.p` or `U.pp` beside the source (or beside the target of a
  symlinked source), then links `U.o`:
  `ack -mlinux386 -c u.pas && ack -mlinux386 prog.pas u.o -o prog`.
  Interface-level `uses` dependencies are imported first. The program calls
  each unit's initialization after opening the standard files, in dependency
  order, and the finalizations in reverse order at its end (not on `Halt`).
  Units share the program's `input` and `output` even when the program
  names either or both in its heading. The `stdin` and `stdout` aliases
  refer to those same files. Other file parameters keep their order.
  An implementation heading can repeat the interface parameters or
  inherit them. After declaring `function Sum(a, b: integer): integer;`
  in the interface, write `function Sum;` in the implementation.
  The [LocUnit example](../tests/pascal-extensions/locunit.pas) also
  uses a nested procedure to update an inherited `var` parameter.
  Use `U.Name` to qualify a type, constant, variable or routine.
  Not yet supported: compiled interface files (the unit source must be
  present) and `uses U in 'file'` paths.
- **Built-in `Classes.TStringList` / `TStrings` & `Exception`:**
  `TStringList` (`Create`, `Free`/`Destroy`, `Add`/`Append`, `Clear`, `Sort`,
  `Delete`, `IndexOf`, `Find`, `LoadFromFile`, `SaveToFile`, `Count`,
  `Strings[i]`/`sl[i]`, `Text`, `CommaText`, `DelimitedText`, `Delimiter`,
  `StrictDelimiter`, `Sorted`, `CaseSensitive`, `Duplicates`, and
  `for s in sl do`), plus `Exception` (and common `SysUtils` exception aliases)
  with `Exception.Create(msg)` and `.Message`.
- **Turbo Pascal objects:** `object` types with fields, methods (implicit
  `self`), inheritance, `constructor`/`destructor`, `virtual` methods
  dispatched through a per-type VMT (also through pointers to a base type),
  `inherited [Name[(args)]]`, `with` on an object, and the extended
  `New(p, Init(...))` / `Dispose(p, Done)` forms.
- **Delphi/FPC classes:** `class` types are references to heap instances
  with a root class providing `Create`, `Destroy`, `Free` (calls the
  overridden `Destroy`) and `ClassName`. Supported: `TFoo.Create(...)`,
  `virtual`/`override`/`abstract`, `property` with field or method
  `read`/`write` accessors, `class procedure`/`class function`, nested
  `type`/`const` sections in a class body, forward class declarations,
  `class of`, visibility sections (parsed, not enforced) and `with` on a class
  instance. `object`, `class`, `constructor` and `destructor` remain usable as
  ordinary identifiers in programs that do not declare such types.
  Not yet supported: interfaces, `is`/`as`, generics, advanced records with
  methods, method pointers (`procedure of object`) and operator overloading.

### Statements, Expressions & Operators

- Control flow: `break`, `continue`, `exit` and `exit(value)` inside functions,
  `halt` / `halt(code)`, and native EM `_gto`-backed `try .. except [on e: Exception do ...] .. end`,
  `try .. finally .. end`, and `raise [expr]` exception handling (contextually
  recognized when unshadowed so ISO programs using `try`/`raise` identifiers
  keep compiling unchanged).
- `case` label ranges (`'a'..'z'`, `1..10`) and `else` / `otherwise` default
  clauses.
- `for v in container do stmt` over Turbo strings, string literals, static
  arrays (including 2D array rows), dynamic arrays, sets, ordinal subrange/enum
  types (`for d in TDigit do`), and `TStringList`.
- `for` loop control variable may be a local value parameter (disallowed under
  `-Rpc-s`).
- Compound assignments `+=`, `-=`, `*=`, `/=`.
- Exponentiation operator `**` (integer and real), set symmetric difference
  `><` (including compile-time folding), chained unary signs (`--x`, `+-x`),
  ISO 10206 string slices (`s[lo..hi]`) and `s.capacity`.
- Calling functions and dotted/indexed method calls (`sl.Free`, `sl.Add(s)`,
  `ops[i](x, y)`) as statements.
- Bitwise operators on integers: `and`, `or`, `xor`, `not`, `shl`, `shr`.
- Boolean `and` / `or` short-circuit as in Turbo Pascal and FPC (`{$B-}`;
  ISO 7185 permits it), so `(p <> nil) and (p^.k = 0)` is safe. Under
  `-Rpc-s` both operands are evaluated.
- Address-of operator `@variable` (returns `Pointer`), C-style pointer indexing
  `p[i]`, Delphi implicit pointer dereference `p.field` and `p[i]` on pointers
  to records/arrays, `New(TPointerType)` expression form, LHS pointer-cast and
  aggregate variable typecasts (`PInteger(@x)^ := v`, `TWord2(pair)[0] := v`),
  and pointer arithmetic via `Inc(p[, n])` / `Dec(p[, n])`.
- Scalar, ordinal, real, aggregate-variable, and pointer typecasts:
  `TypeId(expr)` (e.g. `double(n)`, `integer(ch)`, `char(65)`, `pointer(a)`,
  `pchar(s)`, `TWord2(pair)`).

### Built-in Procedures, Functions, Constants & Files

- **Strings & formatting:** `Format(fmt, [args...])` (supporting `%d`, `%u`,
  `%x`/`%X`, `%p`, `%f`, `%e`/`%E`, `%g`/`%G`, `%n`, `%s`, `%c`, `%%`, widths,
  precision, `-` left-align, `0` zero-pad, `*`, `%N:` indexing, and nesting),
  ISO 10206 / FPC `WriteStr(s, ...)` and `ReadStr(s, ...)`, formatted
  `Str(val[:w[:d]], s)`, `Length` (including `char`), `Copy` (2/3-arg strings
  and dynamic arrays), `SubStr`, `Index`, `Pos`, `PosEx`, `RPos`, `CountChar`,
  `Delete`, `Insert`, `Concat` (strings and dynamic arrays), `StringReplace`,
  `AnsiReplaceStr`, `AnsiReplaceText`, `LeftStr`, `RightStr`, `ReverseString`,
  `DelChars`, `PadLeft`/`AddChar`, `PadRight`/`AddCharR`, `QuotedStr`,
  `CompareText`, `SameText`, `CompareStr`, `SameStr`, `UpCase`/`UpperCase`
  (char and string), `LowerCase` (char and string), `Trim`, `TrimLeft`,
  `TrimRight`, `StringOfChar`, `DupeString`, `Numb2USA`, `StrLen`, `IntToStr`/
  `UIntToStr`, `IntToHex`/`HexStr`, `IntToBin`/`BinStr`, `OctStr`, `Dec2Numb`,
  `Hex2Dec`, `BoolToStr`, `StrToBool`, `FloatToStr`, `FloatToStrF`, `StrToInt`/
  `StrToInt64`, `StrToIntDef`/`StrToInt64Def`, `TryStrToInt`/`TryStrToInt64`,
  `StrToFloat`, `StrToFloatDef`, `TryStrToFloat`, `Val` (2- or 3-arg, integer
  and real targets), `SetLength(s, n)`.
- **Arrays, sets & memory:** `SetLength(a, n[, m[, k]])`, `Finalize`, `Length`
  (strings, chars, static, conformant, and dynamic arrays), `High`/`Low`
  (including string constants, `TRecordType.Field`, and char-indexed arrays),
  `SizeOf`, `FillChar`, `FillWord`, `FillDWord`, `Move`, `GetMem`, `FreeMem`,
  `New(TPtrType)`, `Mark`/`Release`, `Assigned`, `Include`, `Exclude`.
- **Math, bits & ordinals:** `Inc`/`Dec` (1- or 2-arg, ordinals and pointers),
  `Pred`/`Succ` (1- or 2-arg), `DivMod`, `Floor`, `Ceil`, `Frac`, `Int`,
  `Power`/`Pow`, `IntPower`/`IPow`, `FMod`, `Hypot`, `Cosh`, `Sinh`, `Tanh`,
  `ArcTan2`, `ArcSin`, `ArcCos`, `Tan`, `DegToRad`, `RadToDeg`, `Log10`, `Log2`,
  `LogN`, `Sign`, `SinCos`, `Sum`, `Min`, `Max`, `IfThen`, `InRange`,
  `EnsureRange`, `IsNaN`, `IsInfinite`, `PopCnt`, `Hi`, `Lo`, `Swap`,
  `SwapEndian`, `NtoBE`/`BEtoN`, `NtoLE`/`LEtoN`, `BsfDWord`/`BsfQWord`,
  `BsrDWord`/`BsrQWord`, `Random`/`Random(n)`, `RandomRange`, `RandG`,
  `Randomize`, `Pi`, `MaxDouble`, `MinDouble`, `MaxExtended`, `MaxChar`.
- **Files, dates, terminal & environment:** `Assign`/`AssignFile`,
  `Close`/`CloseFile`, 2-arg `Reset(f, name)` / `Rewrite(f, name)`,
  `SetTextBuf`, `Append`, `Erase`, `Rename`, `FileExists`, `FileSize`,
  `FilePos`, `Seek`, `Truncate`, `GetTempFileName`, `ExecuteProcess`,
  `GetEnvironmentVariable`, `IOResult`, `ParamCount`, `ParamStr`,
  `GetTickCount64`/`GetTickCount`, `Clock`, `Now`, `Date`, `Time`, `EncodeDate`,
  `EncodeTime`, `DecodeDate`, `DecodeTime`, `DayOfWeek`, `IsLeapYear`,
  `DaysBetween`, `WeeksInYear`, `StrToDate`, `ScanDateTime`, `FormatDateTime`,
  `GetDate`, `GetTime`, ISO 10206 `TimeStamp`/`GetTimeStamp`,
  `DefaultFormatSettings`/`FormatSettings` (linked on demand from `libpascal.a`),
  `ClrScr`, `GotoXY`, `KeyPressed`, `ReadKey`, `Delay`/`Sleep`, `TextColor`,
  `TextBackground`, `TextMode`, `LastMode`, `NormVideo`, `HighVideo`,
  `LowVideo`, `ClrEol`, `Window`, `WhereX`, `WhereY`, Crt color constants
  (`Black`..`White`, `Blink`), `LineEnding`, `MaxLongInt`, and predeclared
  `stderr` text file bound to file descriptor 2 (linked on demand from
  `libpascal.a` with zero overhead when unused). Listing `stderr` in a
  program heading keeps that binding and consumes no command-line argument.
  In strict mode (`-Rpc-s`), `stderr` is an ordinary file parameter.

### Calling C through an external declaration

In the default dialect, declare a function with `extern` and link the
object providing it. For the [working example](../tests/pascal-c/README.md),
Pascal owns the program and passes a fixed array by reference. C calls
a separately compiled Pascal module to update each element. On EM44
and Linux/i386, `integer` maps to C `int` and `var value: integer` maps
to `int *`. Use `-.p` on an object-only link to select Pascal startup.

The linker resolves names without comparing parameter types. Keep both
declarations in sync. A nested procedure can require an extra static link.
See the [Pascal reference](pcref.doc) for procedure parameters and
separate compilation.

### 32-bit `LongInt` on 16-bit targets

As in Turbo Pascal and Turbo51, `LongInt` is 32 bits on the targets whose
`integer` is 16 bits (em22, msdos86, pc86, cpm, the 8051 and Z80 targets,
...) in the default mode; `-s` keeps ISO's single integer type. An integer
literal above `MaxInt` (`22118400`, `$12345678`) is a `LongInt` constant,
constant expressions fold in 32 bits (`Osc div 12 div 32 div BaudRate`), and
mixed `Integer`/`LongInt` operands are widened. As in Turbo Pascal,
`Integer * Integer` is still a 16-bit operation: widen one operand first
(`LongInt(i) * i`) when the product can exceed 16 bits.

### Turbo51 dialect on the 8051 targets

On the 8051 platforms (stc12, stc15, stc15w, stc89, mcs51; `em_pc -Y<base>`
names the SFR window) the default mode accepts the Turbo51 extensions that
drive the hardware directly
([turbo51.com](https://turbo51.com/documentation)):

- the SFRs, bits and interrupt vectors of Turbo51's System unit (`P0`..`P3`,
  `TCON`, `TMOD`, `TL0`..`TH1`, `SCON`, `SBUF`, `IE`, `IP`, `PSW`, `ACC`, `B`,
  `TR0`, `TI`, `RI`, `EA`, `ET0`, ..., `Timer0`, `Serial`, ...). They are
  predeclared only for names the program does not declare itself;
- `var X: Byte absolute $8E;` (an SFR at $80..$FF; other addresses need
  `XDATA`) and `var Led: Boolean absolute P1.7;` (one bit of an SFR or of
  another absolute byte). A constant address becomes `MOV direct`; a bit
  set to a constant becomes `SETB`/`CLR`, `Led := not Led` becomes `CPL`;
  Absolute file records require writable memory outside the SFR window.
- `DATA`/`IDATA`/`XDATA` after a variable's type, and `Volatile;` /
  `BitAddressable;` after a declaration (accepted; ACK has one data space
  and keeps no variable in a register across statements);
- `procedure P; Interrupt Timer0; Using 2;`: the routine becomes the
  handler of that vector (mach/i51 `isr_*`; the vector stub saves the
  registers, so `Using` is checked and otherwise ignored);
- `asm ... end` as a statement, and `procedure P; Assembler; asm ... end;`
  (a function too). The text is 8051 assembly in Turbo51's notation and
  goes into the procedure as it stands; in it the compiler replaces:
  - SFRs and their bits (`P1`, `SBUF`, `TI`, `P1.7`) and absolute bit
    variables by their addresses, constants and enumeration values by
    their numbers; `$hex`, `%bin`, Intel `0FFh`/`101b` and `'c'` are
    accepted;
  - global variables and record fields of them by their symbols
    (`_Name`, `_Name+offset`); a global named in an asm block is placed in
    internal RAM, so that `MOV A,Name` reaches it. Procedures (for
    `LCALL`) are replaced the same way;
  - `@Label` by a label of the block's own, a label of the statements
    around the block (declared with `label`) by that label, `AR0`..`AR7`
    by the direct addresses 0..7 of R0..R7 (register bank 0), and
    `Result` by the function result (two bytes at `.fra`, low byte first);
  - `;` separates instructions; `{...}`, `(*...*)` and `//` are comments.

  Local variables and parameters are not reachable from asm: they live on
  ACK's own stack in XDATA, not at fixed addresses as in Turbo51. Code that
  writes another procedure's parameter by address (as in Turbo51's
  `Send_I2C_Byte.Data2Send`) has to be written another way. An `Assembler`
  procedure without parameters or locals gets no frame at all: its code
  is entered with the registers as the caller left them, so a character
  passed in A arrives intact. Registers are not saved around an asm
  block: R0..R7, A, B and DPTR are free to use;
- `var Led: Boolean absolute Forward;` in a unit: the program says where
  it lives (`var Pins.Led: Boolean absolute P1.3;`). The unit is compiled
  before the address is known, so its code reads and writes the variable
  through two routines that the program defines (`t51f_led_get` and
  `t51f_led_put`: the price of separate compilation); the program's own
  code reaches it directly, a bit by `SETB`/`CLR`/`JB`. Only one-word
  ordinal types (Boolean, Char, Byte, Word, Integer) can be Forward;
- `Assign(f, WriteProc)`: text file `f` writes through a procedure, one
  character at a time: either Turbo51's kind (an `Assembler` procedure
  that takes the character in A) or a procedure with one `Char`
  parameter. A program that assigns no driver links none of it;
- `Byte`, `Char`, `Boolean`, `ShortInt` and enumerations of up to 256
  values take one byte where they are stored: global variables, array
  elements and record fields (arrays and records are packed), and what a
  pointer or a `var` parameter reaches. Values on the EM stack stay 16-bit
  words, so arithmetic is unchanged; local variables, value parameters
  and function results keep a word (mach/i51 then keeps a procedure's
  locals at fixed addresses). `SizeOf(Byte)` is 1, and
  `var B: Byte absolute W` reads the low byte of a word, as under Turbo51.
  `ack -Rpc-W` keeps the 16-bit storage (Turbo51's Example 6: 1106 bytes
  instead of 832);
- a global variable can be a `for` control variable; `Change(S, E)`
  toggles `E` in set `S`; `Hi`/`Lo` take a pointer, and `Lo(W) := B` /
  `Hi(W) := B` store one byte of a word variable; `Ofs(T.Field[i])` is
  the offset of a component in record type `T` (a constant); `BCD(B)`
  packs 0..99 as two decimal digits; `Byte(S)` / `Word(S)` of a set of at
  most 16 elements are its bits; `High(E)`/`Low(E)` of an enumeration
  type are values of `E`; a memory type after a parameter's type
  (`Adr: Byte XDATA`) is accepted; a procedure that only a unit's
  implementation declares is private to the unit;
- range checks are off unless `{$R+}` (Turbo51's default).
- an interrupt handler that calls nothing gets mach/i51's light stub
  (`PUSH PSW`, `PUSH ACC`, only the registers it uses, `RETI`), as
  Turbo51 compiles it;
- without range checks an array element is addressed by plain arithmetic
  (no descriptor, no `lar`/`sar` call) on every target, and a Boolean
  `and`/`or` used as a condition is compiled as jumping code;
- a `case` with at most six labels is a chain of compares (no table and
  no `csa`/`csb` routine);
- `ack -Rpc-T` (em_pc `-T`) is the lean start: the main program calls
  no `_ini` and keeps no frame of its own unless a procedure jumps to one
  of its labels or it has a `try`; a `case` that matches no label (and
  has no `else`) does nothing, as in Turbo Pascal. The lean startup omits
  Pascal's diagnostic handler and argument handling. An empty program on
  stc12 takes 269 bytes. The program ends through `_exit`: its files are written
  a character at a time, and an unfinished last line gets no newline, as
  in Turbo Pascal (so the close of every file at the end is not linked).
  A number or an enumeration written without a field width takes as many
  characters as it needs (`Write(42)` writes `42`, not ISO's `    42`),
  and a Boolean is written `TRUE`/`FALSE`. A run-time error of the
  library (a file not open, a negative width) ends the program through
  `_exit`, without the EM trap and its report byte.
  When a program's only files are Assign drivers, the flush has no
  `write()` path.
- On the 8051 targets, integer `Random(n)` under `-Rpc-T` checks the
  bound before using a dedicated 15-bit remainder. It returns zero for
  nonpositive bounds and uses the same generator sequence for positive
  bounds. Checked arithmetic in separately linked modules and the
  8051 memory-window guards continue to use their normal trap handlers.

Turbo51's examples (turbo51.com/8051-code-examples, unchanged sources),
code bytes on stc12 with `-O -Rpc-T` against Turbo51's own images:

| Example | ACK | Turbo51 |
|---|---|---|
| 1 (HelloWorld, a driver text file) | 1157 | 126 |
| 2 (I2C, SAA7129 units) | 1868 | 589 |
| 4 (`{$I}` tables) | 1614 | 490 |
| 5 (I2C, PCF8583 units) | 5335 | 1834 |
| 6 (UART and timer interrupts) | 828 | 384 |

An empty program takes 269 bytes (the start-up, 133, clears and copies
data and calls the UART set-up); the rest of HelloWorld is the text-file
runtime (`_outcpt`, the driver flush, the string and number writers).

The [T51-2 linkage preflight](TURBO51-TRAP-LINKAGE.md) traces the
remaining Example 4 trap references and measures the handler, mask,
memory-window and positive-bound remainder cases.

Sets take Turbo Pascal's sizes under `-T` on the 8051 targets: a set of
an integer subrange or an enumeration takes the bytes up to its upper
bound (`Set of 0..7` is one byte, `Set of 0..31` four, so it overlays a
LongInt), where ISO mode keeps 32 bytes for any integer set. Sets of
different sizes meet in assignments, value parameters and the set
operators, which widen (zero bits) or narrow (the bits beyond dropped)
as needed. A set constructor is built at the size its elements need
(constants, or variables of a bounded type): `s = [1, 3, 7]` compares
one word, not 32 bytes, which matters on the parts with 256 bytes of
RAM.
`Include`, `Exclude` and `in` with a constant element on a set of at
most two words take its bit directly, without a runtime call.

In `asm`, an `absolute Forward` variable is the symbol the binding
program defines (`_t51a_<name>`: the bit address of a Boolean, else the
direct address), `<Function>_Result` is the function's result, and an
Assembler function with a Byte or Char result returns it in `A`, as
Turbo51's do. A unit's interface variable of at most a word (an ordinal
or a pointer) lives in internal RAM, under the same name in the unit and
wherever it is imported, so the unit's `asm` can name it. Example 5
(I2C, PCF8583 units) builds: 5586 bytes against Turbo51's 1834.

Not yet supported: `ShortPtr`/`CodePointer`, memory types on pointer
types, absolute variables in internal RAM (`absolute $24`, `$24.0`),
`MemIDATA`/`MemXDATA`, and asm that names a local variable or a
parameter, or that calls a routine with Turbo51's register and static
parameter conventions (Examples 3 and 7 use them).
`tests/turbo51` (run by `scripts/test-turbo51.py`) checks the dialect on
the emulator and reports image size and cycles.

---

## Comparison & Gaps vs. Other Pascal Compilers

The feature comparison is indicative: FPC and Delphi are grouped here only
for their overlapping language extensions, not as identical implementations.
ISO 7185 and ISO 10206 are language standards, not compiler implementations.
Platform coverage is compared separately below.

| Feature / Area | ACK `em_pc` | Turbo Pascal 7 | Free Pascal (FPC) / Delphi | GNU Pascal (GPC) |
| --- | --- | --- | --- | --- |
| **Strict ISO 7185 Level 0 + 1** | **100% of PVS 5.7 compile-time cases (`-Rpc-s`)** | Partial | Partial (FPC: `-Miso`) | ISO 7185 support |
| **Separate user `unit` compilation** | Supported (interface read from source) | Full | Full | Full (`unit` / `module`) |
| **Short strings (`string[255]`)** | Supported | Full | Full | Full |
| **Arbitrary-length heap `AnsiString`** | **Gap** (capped at 255 bytes) | N/A | Full | Schema strings |
| **Dynamic & open arrays** | 1D/2D/3D `SetLength`, `Finalize`, `TArray<T>`, `[e1, e2]` literals, `+`/`+=`, `Copy`, `Concat`, `Length`/`High`/`Low` | Open arrays only | Full (N-D, `Copy`, `Concat`, slices) | Schemata |
| **Typed constants** | Scalar, string, sets, N-D fixed & dynamic arrays (incl. records), records | Full (+ mutable scalars) | Full (+ mutable scalars) | `value` initializers |
| **True 64-bit `Int64`/`UInt64`** | **Gap** (mapped to 32-bit on 32-bit targets) | N/A | Full 64-bit | Full 64-bit |
| **OOP (`object`, `class`, `interface`)** | Partial (built-in `TStringList` & `Exception`; user `class`/`object` not yet supported) | `object` | Full (`class`, properties, RTTI) | `object` |
| **Exceptions (`try..except..finally`)** | Supported (`try..except [on e: Exc do]`, `try..finally`, `raise`, `Exception.Create`) | N/A | Full | N/A |
| **Generics & operator overloading** | **Gap** | N/A | Full | Operator overloading |
| **Procedural types / function variables** | Supported (`procedure`/`function` types, `@fn`, `nil`, arrays/records of procs) | Full | Full (+ method pointers, closures) | Full |
| **Varargs `Format(fmt, [...])` / open array constructors** | Supported (`Format(fmt, [...])`, dynamic array literals `a := [...]`, open-array args `foo([...])`, static-to-open array params) | N/A | Full | N/A |
| **Pointer arithmetic (`p + n`, `p - q`)** | Partial (`@x`, `p[i]`, `Inc`/`Dec`) | Partial | Full (`{$POINTERMATH ON}`) | Full |
| **Standard library breadth** | Core `libpc` + common `SysUtils`/`StrUtils`/`Math`/`DateUtils`/`Classes` (`TStringList`) | DOS/CRT/Graph/Overlay | Full RTL/FCL (`Classes`, `TStringList`, `StrUtils`, `RegExpr`, `GMP`, ...) | POSIX/GPC RTL |
| **ISO 10206 Extended Pascal** | Partial (`otherwise`, `protected`, `string(n)`, `s.capacity`, `value` initializers, `**`, `><`, `base#digits`, `s[lo..hi]`, `SubStr`, `Index`, `TimeStamp`/`GetTimeStamp`, `function f = r: T`, `WriteStr`/`ReadStr`) | Partial | Partial | Full (`module`, `schema`, `bindable`, `pow`/`**`, slices) |

### Target coverage and retargetability

A CPU backend, a platform (CPU + ABI + OS/board/runtime), a compiler host,
and a verified execution route are different things. Do not compare a count
of ACK platform configurations with a count of GCC CPU backends or FPC
operating systems. A complete Pascal target needs code generation,
assembly/linking, startup and a compatible Pascal runtime; execution and
language-feature coverage must then be qualified separately.

| Compiler | Platform coverage (not an exhaustive compatibility matrix) |
| --- | --- |
| **ACK Pascal** | 28 of 30 configured platform routes have Pascal runtime build support, including small 8/16-bit machines, 32-bit native targets and four EM variants. 26 routes advertise Pascal in the Wasm compiler catalog; see the breakdown below. |
| Turbo Pascal 7 | 16-bit x86 MS-DOS. |
| Free Pascal (FPC) | Broad native and cross-compiler coverage: i8086/DOS, i386, x86-64, ARM/AArch64, m68k, PowerPC, MIPS, SPARC, AVR and JVM, among others. Its development series also includes Z80, RISC-V, Xtensa and Wasm targets. Availability and maturity vary by release and platform. |
| Delphi (RAD Studio) | Selected desktop, server and mobile targets: Windows x86/x64, macOS x64/ARM64, iOS ARM64, Android 32/64-bit and Linux x64 (see the version-specific vendor matrix). |
| GNU Pascal (GPC) | 25 platform configurations reported working in its 2007 manual; legacy GCC 2.8–3.4 integration, with later patched builds reported through GCC 4.3.5. Other historical GCC backends are potential ports, not established Pascal targets. |

References: [FPC overview](https://www.freepascal.org/),
[FPC release downloads](https://www.freepascal.org/download.html),
[FPC development CPU list](https://www.freepascal.org/daily/doc/fcl/fpmkunit/tcpu.html),
[Delphi/RAD Studio Florence target matrix](https://docwiki.embarcadero.com/RADStudio/Florence/en/Supported_Target_Platforms),
and [GPC manual, version 20070904, §§3.1.2–3.1.4, pp. 19–21](https://www.gnu-pascal.de/contrib/maurice/gpc-20070904.pdf#page=38).

#### What "GCC targets" means for GNU Pascal

GPC is coupled to specific GCC internals. The 2007 manual documents
integration with GCC 2.8.1, 2.95.x, 3.2.x, 3.3.x and 3.4.x.
The [later GPC source tree's README](https://github.com/hebisch/gpc/blob/master/README)
reports test builds with 3.4.6, 4.1.2, 4.2.4 and 4.3.5 using backend patches.
It requires disabling multilib and notes additional runtime and build
limitations. GCC 4.3 is itself [an unsupported release series](https://gcc.gnu.org/gcc-4.3/).
These sources do not establish compatibility with current GCC or its targets.

The 25 historical configurations listed in the 2007 manual (pp. 20–21)
can be grouped as follows. They are reports of working GPC environments,
not a modern cross-compilation or runtime qualification matrix.

| CPU family | Reported environments | Configurations |
| --- | --- | ---: |
| 32-bit x86 | GNU/Hurd, Linux (ELF and older formats), FreeBSD, DOS/DJGPP, OS/2/EMX, Windows environments | 10 |
| x86-64 | AMD64 Linux | 1 |
| POWER/PowerPC-era systems | AIX and Mac OS X | 3 |
| MIPS | IRIX | 2 |
| SPARC | SunOS and Solaris | 6 |
| Alpha | Linux and DEC OSF/1 | 2 |
| S/390 | Linux | 1 |
| **Total** | **Historical configurations, not distinct CPUs** | **25** |

Other processors, such as ARM32, AVR, m68k and PDP-11, had backends in
the historical GCC series (see [GCC 4.3.6 target options](https://gcc.gnu.org/onlinedocs/gcc-4.3.6/gcc.pdf)).
That does not establish a working GPC frontend/runtime combination for
those targets. In particular, modern AArch64 and RISC-V GCC support cannot
be attributed to GPC on this evidence; nor does a legacy GCC backend
imply support for a particular microcontroller board. The cited GPC
documentation does not establish native 8080, Z80, 6502 or 8051 routes.
These statements concern the documented toolchains, not all possible
third-party forks or future ports.

#### ACK Pascal platform inventory

The counts below refer to the current source configuration rather than
a claim that every target passes the full Pascal validation suite.
The [Wasm target catalog](../wasm/targets.json) lists 26 Pascal-capable
compiler routes; the other two Pascal routes are native-only compiler
builds. [Platform build rules](../plat/build.py) include the Pascal runtime
and startup export from [`lang/pc/libpc`](../lang/pc/libpc/build.py).

| CPU / execution model | Pascal driver targets | Count |
| --- | --- | ---: |
| Intel 8080 / CP/M | `cpm` | 1 |
| Z80 | `z80bench`, `z80native` | 2 |
| 65C02 | `eater65c02` | 1 |
| 8051 family | `mcs51`, `stc12`, `stc15`, `stc15w`, `stc89` | 5 |
| 16-bit x86 | `msdos86`, `pc86` | 2 |
| 32-bit x86 | `linux386`, `msdos386`, `osx386`, `win32` (native-only) | 4 |
| Motorola 68k | `linux68000`, `linux68k`, `minix68k` | 3 |
| ARM32 | `linuxarm` (native-only) | 1 |
| MIPS | `linuxmips` | 1 |
| PowerPC | `linuxppc`, `osxppc` | 2 |
| PDP-11 | `pdpv7` | 1 |
| VideoCore IV GPU | `rpi` (not Raspberry Pi Pico or ARM Linux) | 1 |
| EM virtual machine / interpreter | `em22`, `em24`, `em44`, `emvm` | 4 |
| **Total** | **24 machine/platform routes + 4 EM routes** | **28** |

The remaining two configured platforms, `rp2040` and `mps2an385`, use
Thumb backends but are C-only: their build rules do not supply a Pascal
runtime. This inventory does not include native x86-64, AArch64, AVR or
RISC-V Pascal output. A 64-bit host running ACK is not the same as a
64-bit native-code target. Likewise the Wasm-hosted compiler emits the
selected target's artifact; it is not a native Pascal-to-Wasm backend.

For precise target limits, consult the catalog and
[workflow/runner documentation](WORKFLOWS.md),
[target data models](TARGET-DATA-MODELS.md) and
[remaining execution qualification](WASM-REMAINING-EXECUTION-PLAN.md).
In particular, compile/link coverage is not execution coverage; some
historical OS targets lack execution gates, and constrained STC devices
are qualified only for bounded fixtures. File I/O, floating point,
memory limits and integer widths differ between routes. ACK's distinctive
scope is its combination of small-machine backends, shared EM models,
BSD-style licensing and browser-hosted cross-compilation, not blanket
runtime parity with other compilers.

### Summary of Main Remaining Gaps

1. **Third-party units:** user units compile and import (see above), but
   library units such as `GMP`, `Windows`, `Graph`, `fgl` or
   `Generics.Collections` are not provided.
2. **Heap `AnsiString` (>255 chars):** `string` and `AnsiString` currently map
   to Turbo Pascal's 255-byte short string representation.
3. **True 64-bit integer arithmetic:** `Int64`, `UInt64`, and `QWord` currently
   alias the target's widest `em_pc` integer (`32-bit` on 32-bit targets,
   `16/32-bit` on 16-bit targets).
4. **Modern Delphi/FPC features:** objects and classes are supported (see
   above); interfaces, `is`/`as`, generics, method pointers, advanced
   records and operator/routine overloading are not.
5. **Mutable scalar typed constants:** Structured typed constants (arrays and
   records) are emitted as writable static data; scalar typed constants are
   still treated as read-only constants.
6. **Platform constraints:** See the [Pascal platform inventory](#ack-pascal-platform-inventory)
   for the 28 runtime routes and the two C-only platforms. Small 8/16-bit
   targets (`cpm`, `mcs51`, `eater65c02`, `pdpv7`, `msdos86`) have smaller
   default address spaces and integer widths (16-bit `integer`). Native
   x86-64, AArch64, AVR and RISC-V Pascal targets are not provided by the
   configured inventory.

## Regression Suites

- Extension compile-and-run suite (38 tests under `em_int`):
  `python3 scripts/test-pascal-extensions.py --staging .obj/staging`
- Cross-frontend suite (`linux68k` under `emu`):
  `python3 tests/frontend/check.py --ack .obj/staging/bin/ack --platform linux68k --runner .obj/plat/linux68k/emu/+emu/emu`
- Target layout, division, and pointer-width suites:
  `scripts/test-pascal-file-layout.py`, `scripts/test-pascal-division.py`,
  `scripts/test-pascal-pointer-widths.py`.
