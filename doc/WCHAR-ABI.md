# Wide-character ABI decision

**Status:** architectural note; no implementation change in this fork yet.

## Current behaviour

ACK's ANSI headers define `wchar_t` as a one-byte type. Consequently:

- `L"..."` does not have platform `wchar_t` semantics on targets whose C ABI
  uses a 32-bit wide character.
- `wchar.h`/`wctype.h` facilities are not advertised as a complete Unicode
  implementation.
- Narrow UTF-8 source text and string literals are accepted, but the compiler
  does not decode wide strings into code points.

## Why this is not a local backend patch

Changing `wchar_t` changes the ABI of a translation unit:

- object layout and alignment for arrays and structs containing wide
  characters;
- the calling convention for functions taking or returning wide strings;
- libc's `wcs*`/`wprintf`/`wscanf` families and the format-string ABI;
- static initializers and the way literals are emitted into `.data`/`.rom`;
- compatibility with existing ACK objects and historical target runtimes.

Doing it for one target while leaving the front end and libraries unchanged
would create silent cross-target type mismatches.

## Options

1. **Keep the one-byte default.** This is the current supported state. It is
   explicit in the documentation and avoids pretending to provide Unicode
   wide-character semantics.
2. **Per-target 4-byte mode.** Add a platform description variable and compile
   the front end and libc wide-character code with the same setting. This
   requires target runtimes and object compatibility policy, plus a dedicated
   conformance suite.
3. **Front-end-only flag.** Teach the front end to emit 4-byte literals without
   changing libc. This is not a valid ABI mode; it is only useful as a parser
   experiment and should not be exposed as a supported option.

## Recommendation

Keep option 1 for the current corpus and compiler work. A future wide-character
project should start with option 2, gated by an explicit platform/ABI version,
and must include runtime and link qualification before any `-fwide-char`-style
user-facing switch is added.
