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
- Hexadecimal integer literals (`$1F`, `$FF`), empty string literals (`''`),
  double-quoted string literals (`"hello"`), and Turbo/FPC character code
  literals (`#10`, `#13#10`, `'line'#10`).
- Conditional compilation and compiler directives (`{$IFDEF}`, `{$IFNDEF}`,
  `{$ELSE}`, `{$ENDIF}`, `{$MODE ...}`, `{$R+}`, `{$INLINE ON}`, etc.;
  `FPC`/`WINDOWS`/`DELPHI` are undefined by default).
- Headerless programs (optional `program Name;` and implicit `input`/`output`).

### Declarations & Type System

- Repeated, reordered, and post-routine (`late`) `label`, `const`, `type`, and
  `var` sections; identifier labels (`label done; ... goto done; done: ...`).
- Constant expressions in `const` and subrange bounds, including constant string
  `+` concatenation (`const s = 'a' + 'b';`), compile-time real arithmetic
  (`+`, `-`, `*`, `/`, comparisons), and compile-time folding of standard math
  and ordinal builtins (`abs`, `sqr`, `sin`, `cos`, `tan`, `arcsin`, `arccos`,
  `exp`, `ln`, `sqrt`, `arctan`, `log10`, `log2`, `frac`, `int`, `trunc`,
  `round`, `floor`, `ceil`, `power`, `intpower`, `arctan2`, `degtorad`,
  `radtodeg`, `min`, `max`, `sign`, `upcase`, `lowercase`, and 1/2-arg
  `succ`/`pred`).
- **Typed constants:** scalar, string, structured 1D/multi-dimensional fixed
  arrays, and structured records (including nested arrays of records and records
  of arrays, emitted as static initialized data):
  `const Origin: TPoint = (x: 10; y: 20; tag: 'P');`
- **Initialized variables:** global and local scalar, string, fixed-array, and
  record initializers (`var a: array[1..3] of integer = (1, 2, 3);`,
  `var p: TPoint = (x: 1; y: 2);`, including `nil` for pointers and procedural
  variables).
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
- **Dynamic and open arrays:** `array of T` (1D and 2D), `SetLength(a, n[, m])`,
  dynamic array literal assignment (`a := [10, 20, 30]`, `a := []`),
  open-array literal arguments (`foo([10, 20, 30])`), passing static arrays
  (`array[lo..hi] of T`) to both `const`/value **and** `var` `array of T`
  parameters (with automatic copy-in/copy-back for `var`), `Length(a)`,
  `High(a)`, `Low(a)`, `a[i]` indexing, `nil` compatibility, and local
  zero-initialization.
- **Structured function return types:** functions may return `string`, `record`,
  static `array`, `set`, and dynamic `array of T`.
- **Function result alias:** implicit `Result` local variable inside functions
  (unless shadowed by an explicit local named `result`), and Turbo/FPC reading of
  a parameterized function's own name as its result variable (`f := f + 1`).
- **Parameter modifiers and directives:** `const` read-only parameters, `out`
  parameters, default parameter values (`x: integer = 10`, `s: string = 'a'`),
  empty parameter lists `p()`, `inline;` procedure/function directive (parsed
  and accepted).
- **Predeclared scalar & pointer aliases:** `Byte`, `ShortInt`, `SmallInt`,
  `Word`, `LongWord`, `Cardinal`, `DWord`, `LongInt`, `Int8`/`UInt8`,
  `Int16`/`UInt16`, `Int32`/`UInt32`, `Int64`/`UInt64`/`QWord` (mapped to target
  wide integer), `NativeInt`/`NativeUInt`, `SizeInt`/`SizeUInt`,
  `PtrInt`/`PtrUInt`, `Single`/`Double`/`Extended`/`Currency`/`Comp`,
  `TDateTime`, `AnsiChar`/`WideChar`, `UTF8String`/`RawByteString`, `TextFile`,
  `TBytes`, `TIntegerArray`, `TRealArray`/`TDoubleArray`, `TStringArray`,
  `Pointer` (untyped generic pointer), `PChar`/`PAnsiChar` (supported in
  `Write`/`WriteLn`),
  `PByte`, `PBoolean`, `PShortInt`/`PInt8`, `PSmallInt`/`PInt16`,
  `PWord`/`PUInt16`, `PInteger`, `PLongInt`, `PUInt32`/`PLongWord`/`PCardinal`/
  `PDWord`, `PNativeInt`/`PNativeUInt`, `PInt64`/`PUInt64`/`PQWord`,
  `PSingle`/`PDouble`/`PExtended`, `PString`.
- **Built-in unit shims (`uses`):** `System`, `SysUtils`, `Math`, `StrUtils`,
  `DateUtils`, `Crt`, `Dos`, `Types` (including Delphi dotted names like
  `System.SysUtils`) and unit-qualified lookups (`SysUtils.Format`,
  `Math.Power`, `DateUtils.EncodeDate`, etc.).

### Statements, Expressions & Operators

- Control flow: `break`, `continue`, `exit` and `exit(value)` inside functions,
  `halt` / `halt(code)`.
- `case` label ranges (`'a'..'z'`, `1..10`) and `else` / `otherwise` default
  clauses.
- `for v in container do stmt` over Turbo strings, string literals, static
  arrays, and dynamic arrays.
- `for` loop control variable may be a local value parameter (disallowed under
  `-Rpc-s`).
- Compound assignments `+=`, `-=`, `*=`.
- Calling functions as statements (discarding return value).
- Bitwise operators on integers: `and`, `or`, `xor`, `not`, `shl`, `shr`.
- Address-of operator `@variable` (returns `Pointer`), C-style pointer indexing
  `p[i]`, Delphi implicit pointer dereference `p.field` and `p[i]` on pointers
  to records/arrays, and pointer arithmetic via `Inc(p[, n])` / `Dec(p[, n])`.
- Scalar, ordinal, real, and pointer typecasts: `TypeId(expr)` (e.g.
  `double(n)`, `integer(ch)`, `char(65)`, `pointer(a)`).

### Built-in Procedures, Functions, Constants & Files

- **Strings & formatting:** `Format(fmt, [args...])` (supporting `%d`, `%u`,
  `%x`/`%X`, `%p`, `%f`, `%e`/`%E`, `%g`/`%G`, `%n`, `%s`, `%c`, `%%`, widths,
  precision, `-` left-align, `0` zero-pad, `*`, `%N:` indexing, and nesting),
  ISO 10206 / FPC `WriteStr(s, ...)` and `ReadStr(s, ...)`, formatted
  `Str(val[:w[:d]], s)`, `Length`, `Copy`, `Pos`, `PosEx`, `Delete`, `Insert`,
  `Concat`, `UpCase` (char and string), `LowerCase` (char and string), `Trim`,
  `TrimLeft`, `TrimRight`, `StringOfChar`, `DupeString`, `Numb2USA`, `IntToStr`,
  `IntToHex`, `FloatToStr`, `StrToInt`, `StrToIntDef`, `TryStrToInt`,
  `StrToFloat`, `Val`, `SetLength(s, n)`.
- **Arrays, sets & memory:** `SetLength(a, n[, m])`, `Length` (strings, static,
  conformant, and dynamic arrays), `High`, `Low`, `SizeOf`, `FillChar`,
  `FillWord`, `FillDWord`, `Move`, `GetMem`, `FreeMem`, `Assigned`, `Include`,
  `Exclude`.
- **Math, bits & ordinals:** `Inc`/`Dec` (1- or 2-arg, ordinals and pointers),
  `Pred`/`Succ` (1- or 2-arg), `Floor`, `Ceil`, `Frac`, `Int`, `Power`,
  `IntPower`, `ArcTan2`, `ArcSin`, `ArcCos`, `Tan`, `DegToRad`, `RadToDeg`,
  `Log10`, `Log2`, `Sign`, `SinCos`, `Sum`, `Min`, `Max`, `BsfDWord`/
  `BsfQWord`, `BsrDWord`/`BsrQWord`, `Random` / `Random(n)`, `Randomize`, `Pi`.
- **Files, dates, terminal & environment:** `Assign`/`AssignFile`,
  `Close`/`CloseFile`, `Append`, `Erase`, `Rename`, `FileExists`, `IOResult`,
  `ParamCount`, `ParamStr`, `GetTickCount64`/`GetTickCount`, `Now`, `Date`,
  `Time`, `EncodeDate`, `EncodeTime`, `DecodeDate`, `DecodeTime`, `DayOfWeek`,
  `FormatDateTime`, `ClrScr`, `GotoXY`, `KeyPressed`, `Delay`, `LineEnding`,
  `MaxLongInt`, and predeclared `stderr` text file bound to file descriptor 2
  (linked on demand from `libpascal.a` with zero overhead when unused).

---

## Comparison & Gaps vs. Other Pascal Compilers

| Feature / Area | ACK `em_pc` | Turbo Pascal 7 | Free Pascal (FPC) / Delphi | GNU Pascal (GPC) / ISO 10206 |
| --- | --- | --- | --- | --- |
| **Strict ISO 7185 Level 0 + 1** | **100% (`-Rpc-s`)** | Partial | Partial (`-Miso`) | Full |
| **Separate user `unit` compilation** | **Gap** (built-in shims only) | Full | Full | Full (`unit` / `module`) |
| **Short strings (`string[255]`)** | Supported | Full | Full | Full |
| **Arbitrary-length heap `AnsiString`** | **Gap** (capped at 255 bytes) | N/A | Full | Schema strings |
| **Dynamic & open arrays** | 1D/2D `SetLength`, `[e1, e2]` literals, `Length`/`High`/`Low` | Open arrays only | Full (N-D, `Copy`, `Concat`, slices) | Schemata |
| **Typed constants** | Scalar, string, N-D fixed arrays, records | Full (+ mutable scalars) | Full (+ mutable scalars) | `value` initializers |
| **True 64-bit `Int64`/`UInt64`** | **Gap** (mapped to 32-bit on 32-bit targets) | N/A | Full 64-bit | Full 64-bit |
| **OOP (`object`, `class`, `interface`)** | **Gap** | `object` | Full (`class`, properties, RTTI) | `object` |
| **Exceptions (`try..except..finally`)** | **Gap** | N/A | Full | N/A |
| **Generics & operator overloading** | **Gap** | N/A | Full | Operator overloading |
| **Procedural types / function variables** | Supported (`procedure`/`function` types, `@fn`, `nil`, arrays/records of procs) | Full | Full (+ method pointers, closures) | Full |
| **Varargs `Format(fmt, [...])` / open array constructors** | Supported (`Format(fmt, [...])`, dynamic array literals `a := [...]`, open-array args `foo([...])`, static-to-open array params) | N/A | Full | N/A |
| **Pointer arithmetic (`p + n`, `p - q`)** | Partial (`@x`, `p[i]`, `Inc`/`Dec`) | Partial | Full (`{$POINTERMATH ON}`) | Full |
| **Standard library breadth** | Core `libpc` + common `SysUtils`/`Math` | DOS/CRT/Graph/Overlay | Full RTL/FCL (`Classes`, `TStringList`, `StrUtils`, `RegExpr`, `GMP`, ...) | POSIX/GPC RTL |
| **ISO 10206 Extended Pascal** | Partial (`otherwise`, `string(n)`) | Partial | Partial | Full (`module`, `schema`, `bindable`, `pow`/`**`, slices) |
| **Multi-architecture retargetability** | **30 platforms** (8/16/32-bit, EM, CP/M, DOS, Linux, MINIX, 8051, 6502, Z80, 68k, PPC, ARM, MIPS) | x86-16 DOS | Modern 32/64-bit CPUs | GCC targets |

### Summary of Main Remaining Gaps

1. **User-defined `unit` compilation (`unit U; interface ... implementation ... end.`):**
   Only the eight built-in shim unit names are recognized in `uses`. Multi-file
   unit ecosystems (`Classes`, `GMP`, `PrimSieve`, user units) cannot be imported.
2. **Heap `AnsiString` (>255 chars):** `string` and `AnsiString` currently map
   to Turbo Pascal's 255-byte short string representation.
3. **True 64-bit integer arithmetic:** `Int64`, `UInt64`, and `QWord` currently
   alias the target's widest `em_pc` integer (`32-bit` on 32-bit targets,
   `16/32-bit` on 16-bit targets).
4. **Object-oriented & modern Delphi/FPC features:** `class`, `object`,
   `interface`, `property`, `try..except..finally`, generics, and operator
   overloading.
5. **Mutable scalar typed constants:** Structured typed constants (arrays and
   records) are emitted as writable static data; scalar typed constants are
   still treated as read-only constants.
6. **Platform constraints:** `libpascal.a` is built for 28 of ACK's 30 platforms
   (`rp2040` and `mps2an385` are C-only bare-metal targets). Small 8/16-bit
   targets (`cpm`, `mcs51`, `eater65c02`, `pdpv7`, `msdos86`) have smaller
   default address spaces and integer widths (16-bit `integer`).

## Regression Suites

- Extension compile-and-run suite (36 tests under `em_int`):
  `python3 scripts/test-pascal-extensions.py --staging .obj/staging`
- Cross-frontend suite (`linux68k` under `emu`):
  `python3 tests/frontend/check.py --ack .obj/staging/bin/ack --platform linux68k --runner .obj/plat/linux68k/emu/+emu/emu`
- Target layout, division, and pointer-width suites:
  `scripts/test-pascal-file-layout.py`, `scripts/test-pascal-division.py`,
  `scripts/test-pascal-pointer-widths.py`.
