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
  Turbo/FPC character code literals (`#10`, `#13#10`, `'line'#10`).
- Conditional compilation and compiler directives (`{$IFDEF}`, `{$IFNDEF}`,
  `{$ELSE}`, `{$ENDIF}`, `{$MODE ...}`, `{$R+}`, `{$INLINE ON}`, etc.;
  `FPC`/`WINDOWS`/`DELPHI` are undefined by default).
- Headerless programs (optional `program Name;` and implicit `input`/`output`).

### Declarations & Type System

- Repeated, reordered, and post-routine (`late`) `const`, `type`, and `var`
  sections.
- Constant expressions in `const` and subrange bounds, including constant string
  `+` concatenation (`const s = 'a' + 'b';`).
- **Typed constants:** scalar, string, and structured 1D/multi-dimensional fixed
  arrays (both global and local, emitted as static initialized data):
  `const m: array[0..1, 0..1] of double = ((1.5, 2.5), (3.0, 4.0));`
- Initialized variables (`var x: integer = 42;`, including reals, strings,
  booleans, and `nil`).
- **Turbo Pascal short strings:** `string` (`string[255]`), `string[n]`
  (`1..255`), `string(n)` (ISO 10206 spelling), `ShortString`, `AnsiString`,
  `WideString`, `UnicodeString` (mapped to 255-byte short strings), `+`
  concatenation, lexicographical comparisons of differing lengths, `s[0]` length
  byte, `s[i]` indexing, truncating assignment, and `readln(f, s)` / `write(s)`.
- **Dynamic and open arrays:** `array of T` (1D and 2D), `SetLength(a, n[, m])`,
  `Length(a)`, `High(a)`, `Low(a)`, `a[i]` indexing, `nil` compatibility, local
  zero-initialization, and passing dynamic arrays to open array parameters.
- **Structured function return types:** functions may return `string`, `record`,
  static `array`, `set`, and dynamic `array of T`.
- **Function result alias:** implicit `Result` local variable inside functions
  (unless shadowed by an explicit local named `result`).
- **Parameter modifiers and directives:** `const` read-only parameters, empty
  parameter lists `p()`, `inline;` procedure/function directive (parsed and
  accepted).
- **Predeclared scalar & pointer aliases:** `Byte`, `ShortInt`, `SmallInt`,
  `Word`, `LongWord`, `Cardinal`, `DWord`, `LongInt`, `Int8`/`UInt8`,
  `Int16`/`UInt16`, `Int32`/`UInt32`, `Int64`/`UInt64`/`QWord` (mapped to target
  wide integer), `NativeInt`/`NativeUInt`, `SizeInt`/`SizeUInt`,
  `PtrInt`/`PtrUInt`, `Single`/`Double`/`Extended`/`Currency`,
  `AnsiChar`/`WideChar`, `TBytes`, `Pointer` (untyped generic pointer), `PChar`,
  `PByte`, `PBoolean`, `PShortInt`/`PInt8`, `PSmallInt`/`PInt16`,
  `PWord`/`PUInt16`, `PInteger`, `PLongInt`, `PUInt32`/`PLongWord`/`PCardinal`/
  `PDWord`, `PNativeInt`/`PNativeUInt`, `PInt64`/`PUInt64`/`PQWord`,
  `PSingle`/`PDouble`/`PExtended`, `PString`.
- **Built-in unit shims (`uses`):** `System`, `SysUtils`, `Math`, `StrUtils`,
  `Crt`, `Dos`, `Types` (including Delphi dotted names like `System.SysUtils`)
  and unit-qualified lookups (`SysUtils.StrToIntDef`, `Math.Power`,
  `SysUtils.GetTickCount64`, etc.).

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

- **Strings:** `Length`, `Copy`, `Pos`, `Delete`, `Insert`, `Concat`, `UpCase`
  (char and string), `LowerCase` (char and string), `IntToStr`, `StrToInt`,
  `StrToIntDef`, `Str`, `Val`, `SetLength(s, n)`.
- **Arrays & memory:** `SetLength(a, n[, m])`, `Length` (strings, static,
  conformant, and dynamic arrays), `High`, `Low`, `SizeOf`, `FillChar`, `Move`.
- **Math & ordinals:** `Inc`/`Dec` (1- or 2-arg, ordinals and pointers),
  `Pred`/`Succ` (1- or 2-arg), `Floor`, `Ceil`, `Power`, `Min`, `Max`,
  `Random` / `Random(n)`, `Randomize`, `Pi`.
- **Files & environment:** `Assign`/`AssignFile`, `Close`/`CloseFile`,
  `ParamCount`, `ParamStr`, `GetTickCount64`/`GetTickCount`, `LineEnding`,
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
| **Dynamic & open arrays** | 1D/2D `SetLength`, `Length`/`High`/`Low` | Open arrays only | Full (N-D, `Copy`, `Concat`, slices) | Schemata |
| **Typed constants** | Scalar, string, N-D fixed arrays | Full (+ records, mutable scalars) | Full (+ records, const arrays) | `value` initializers |
| **True 64-bit `Int64`/`UInt64`** | **Gap** (mapped to 32-bit on 32-bit targets) | N/A | Full 64-bit | Full 64-bit |
| **OOP (`object`, `class`, `interface`)** | **Gap** | `object` | Full (`class`, properties, RTTI) | `object` |
| **Exceptions (`try..except..finally`)** | **Gap** | N/A | Full | N/A |
| **Generics & operator overloading** | **Gap** | N/A | Full | Operator overloading |
| **Procedural types / function variables** | **Gap** (ISO proc/func params only) | Full | Full (+ method pointers, closures) | Full |
| **Varargs `Format(fmt, [...])` / open array constructors** | **Gap** | N/A | Full | N/A |
| **Pointer arithmetic (`p + n`, `p - q`)** | Partial (`@x`, `p[i]`, `Inc`/`Dec`) | Partial | Full (`{$POINTERMATH ON}`) | Full |
| **Standard library breadth** | Core `libpc` + common `SysUtils`/`Math` | DOS/CRT/Graph/Overlay | Full RTL/FCL (`Classes`, `TStringList`, `StrUtils`, `RegExpr`, `GMP`, ...) | POSIX/GPC RTL |
| **ISO 10206 Extended Pascal** | Partial (`otherwise`, `string(n)`) | Partial | Partial | Full (`module`, `schema`, `bindable`, `pow`/`**`, slices) |
| **Multi-architecture retargetability** | **30 platforms** (8/16/32-bit, EM, CP/M, DOS, Linux, MINIX, 8051, 6502, Z80, 68k, PPC, ARM, MIPS) | x86-16 DOS | Modern 32/64-bit CPUs | GCC targets |

### Summary of Main Remaining Gaps

1. **User-defined `unit` compilation (`unit U; interface ... implementation ... end.`):**
   Only the seven built-in shim unit names are recognized in `uses`. Multi-file
   unit ecosystems (`Classes`, `GMP`, `PrimSieve`, user units) cannot be imported.
2. **Heap `AnsiString` (>255 chars):** `string` and `AnsiString` currently map
   to Turbo Pascal's 255-byte short string representation.
3. **True 64-bit integer arithmetic:** `Int64`, `UInt64`, and `QWord` currently
   alias the target's widest `em_pc` integer (`32-bit` on 32-bit targets,
   `16/32-bit` on 16-bit targets).
4. **Object-oriented & modern Delphi/FPC features:** `class`, `object`,
   `interface`, `property`, `try..except..finally`, generics, operator
   overloading, procedural variable types (`type F = function(x: integer): integer`),
   and open-array constructors (`[a, b, c]` in `Format()`).
5. **Typed constant records & mutable scalar typed constants:** Fixed-array typed
   constants are emitted as static data; record typed constants (`const p: TPoint = (x: 1; y: 2);`)
   and mutating a scalar typed constant are not yet implemented.
6. **Platform constraints:** `libpascal.a` is built for 28 of ACK's 30 platforms
   (`rp2040` and `mps2an385` are C-only bare-metal targets). Small 8/16-bit
   targets (`cpm`, `mcs51`, `eater65c02`, `pdpv7`, `msdos86`) have smaller
   default address spaces and integer widths (16-bit `integer`).

## Regression Suites

- Extension compile-and-run suite (34 tests under `em_int`):
  `python3 scripts/test-pascal-extensions.py --staging .obj/staging`
- Cross-frontend suite (`linux68k` under `emu`):
  `python3 tests/frontend/check.py --ack .obj/staging/bin/ack --platform linux68k --runner .obj/plat/linux68k/emu/+emu/emu`
- Target layout, division, and pointer-width suites:
  `scripts/test-pascal-file-layout.py`, `scripts/test-pascal-division.py`,
  `scripts/test-pascal-pointer-widths.py`.
