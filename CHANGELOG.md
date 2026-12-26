# Changelog

This is the changelog of the CrispStrobe fork of the Amsterdam Compiler Kit.
Upstream history is in [HISTORY.md](HISTORY.md), [CHANGES](CHANGES) and the
historical [README](README). Versions follow `vMAJOR.MINOR.PATCH`, with a
`-rc.N` suffix for release candidates; `ack --version` prints the version
recorded in `util/ack/version.h`, and a release tag must match it.

## v0.1.0-rc.9

Wrong code in v0.1.0-rc.8 that is fixed:

- ARM: `i--` and `i++` of a variable whose address is taken could give the old
  value where the variable is used next (since rc.5).
- ARM at `-O1` and higher: arguments of a function could change places (new in
  rc.8).
- Cortex-M: `x * x`, `x / x` and `x % x` of a `long long` could be wrong (new in
  rc.8).
- i386: an argument could be overwritten when an `int` before it becomes a
  `long long`.
- m68k: an `unsigned short` above 32767 divided by a power of two.
- PowerPC at `-O3` and higher: a function could get a `float` in place of a
  `double`.
- The constant `-(-2147483647 - 1)` had the wrong sign as a `long long`.

Also new: Cortex-M code passes arguments in registers for calls within a file.

See the [release notes](doc/RELEASE-NOTES-0.1.0-rc.9.md) for package verification
and scope.

## v0.1.0-rc.8

- Fix wrong code at `-O2` and higher on all targets: a call could get wrong
  arguments if one of them uses a `short` but is always 0. This error is in
  rc.7.
- Fix the conversion of `double` and `float` to `long long` on x86, and add the
  other conversions between them on x86, ARM and the 68020.
- Fix `*p++` and the upper half of a `long long` on the 68020 at all levels.
- Fix `signal()` and `raise()` on the Linux targets, and comparisons with a NaN
  on ARM, MIPS and PowerPC.
- Fix the start of programs and the serial port on a Raspberry Pi Pico, and
  `longjmp()` on all Cortex-M targets.
- Fix multiplication on the 8080 if both numbers need more than 8 bits.
- Add floating point for ARM and Cortex-M, and `long long` for Cortex-M.
- Make Cortex-M code much shorter with an optimizer for whole functions.
- Make ARM code shorter and faster: values stay in registers for longer, loops
  such as `while (n--)` need fewer instructions, and `-fregister-arguments`
  passes arguments in registers.
- Divide by powers of two and by the size of an element without a division.

See the [release notes](doc/RELEASE-NOTES-0.1.0-rc.8.md) for package verification
and scope.

## v0.1.0-rc.7

- Fix wrong code on ARM at `-O1` and higher: a function with variables on the
  stack could store the registers of its caller in the wrong order, and lose
  the first value that it pushed. This error is in rc.5 and rc.6.
- Fix wrong code on ARM at `-O2` and higher: a loop with a constant and the
  address of a table could use the constant as the address, and crash. This
  error is in rc.5 and rc.6.
- Fix wrong code at `-O3` and higher on all targets: the value stored last in a
  `volatile` global was used instead of reading it again, so that
  `flag = 0; while (flag == 0);` never ended.
- Make ARM code shorter: share the last lines of two paths, do not load a
  constant again that is still in its register, and call through a pointer
  without a helper routine.
- Make 64-bit arithmetic on ARM faster and shorter: variables of 64 bits can be
  in registers, and constants of 64 bits are no longer loaded from memory.

See the [release notes](doc/RELEASE-NOTES-0.1.0-rc.7.md) for package verification
and scope.

## v0.1.0-rc.6

- Fix wrong code on ARM at `-O1` and higher: a call could read its arguments
  from the wrong place if one of them left an unused value on the stack, as in
  `f(65 - (0 & x), y)`. v0.1.0-rc.5 has this error.
- Make ARM code shorter and faster in loops, `switch` statements, 64-bit
  arithmetic and calls through pointers.

## v0.1.0-rc.5

This release has no compiler packages.

The tag v0.1.0-rc.4 exists, but no release was published for it. This entry
covers all changes since rc.3.

- Fix wrong code from the global optimizer at `-O2` and higher, and on ARM,
  MIPS and PowerPC.
- Fix the start of programs on the `mps2an385` board in QEMU.
- Make ARM code shorter and faster.
- Keep `volatile` locals in memory on all targets.
- Add an experimental ATmega328P target for integer C.
- **Changed:** C names in AVR assembly now start with `_`.
- Add STM32F1, STM32F2 and micro:bit v1 targets for QEMU.
- Compare random C programs with GCC in CI.

## v0.1.0-rc.3

- Fix Windows installation paths and uninstall cleanup.
- Add an experimental STM32F4 target for QEMU.
- Correct Pascal runtime symbol collisions, C function-pointer initializers,
  and MC6800 byte relocations.
- Fix archive timestamps, conditional replacement, and multi-member output.

See the [release notes](doc/RELEASE-NOTES-0.1.0-rc.3.md) for package verification
and scope.

## v0.1.0-rc.2

- Add the experimental `e6800` emulator target and its explicit test suite.
- Apply `-x` language options per input and fix unoptimized i386 and i86
  comparisons.
- Link long EM procedure identifiers, bound ignored EM set operations, and
  preserve correct source locations for Modula-2 warnings.
- Fix CP/M console newline handling and signed switch bounds, and add Linux
  `rename()`.

See the [release notes](doc/RELEASE-NOTES-0.1.0-rc.2.md) for the Linux
SDK, standalone interpreter, and package verification instructions.

## Current SDK candidate

Candidate `891e676b` includes the six increments below and is integrated
through [#373](https://github.com/CrispStrobe/ack/pull/373). Its full source
CI passed all 126 steps. The [actual release Linux SDK](doc/audit/2026-12-14/linux-sdk-891e676b-replay.md)
passes 4,440 conversion checks, 74 PE32 cases and 126 fresh C compilations
and executions. The [fresh release Wasm Node replay](doc/audit/2026-12-14/rc1-891e676b-node/README.md)
passes 2,910 EM22/44 executions, 1,506 explicit EM24 refusals and 25 controls.
The complete platform package rehearsal is blocked after two unassigned
macOS arm64 cancellations caused by GitHub runner-capacity/service failures.
The other native packages, Wasm, all three target jobs and both partial staging
jobs passed. Both staged sets have 16 payloads and explicitly omit arm64;
their Linux and main Wasm bytes match the packages replayed above. Complete
qualification and version-tag publication remain open in the
[current handoff](doc/audit/2026-12-14/release-publication-891e676b.md).

## Changes after the current SDK candidate

`asize` now reports exact section-size totals on hosts with 32-bit `long`,
including sums above `2^32`. [#376](https://github.com/CrispStrobe/ack/pull/376)
is integrated at `fa73ddde`. Its [qualification](doc/audit/2026-12-14/asize-qualification/README.md)
covers the full 128-step source gate, 13 exact outputs per tested profile,
eight original ILP32 failures, four completed host profiles and a fresh replay
of the downloaded Linux SDK tool. Apple Silicon has no execution observation
in the retained snapshot. This correction is absent from the frozen
`891e676b` packages.

The [retry-aware artifact verifier](doc/SDK-ARTIFACT-PROVENANCE.md), integrated
in [#377](https://github.com/CrispStrobe/ack/pull/377), accepts duplicate upstream
names only through explicit artifact IDs bound to their original uploads and
canonical latest execution. All 28 regressions and its full 127-step source
gate pass. Historical byte/package checks remain in force, and partial or
failed rehearsals remain refused. This improves the release audit procedure;
complete current SDK package qualification and publication remain open.

## Changes after the historical corrected SDK candidate

Full EM `CFI` and `CFU` now have a deterministic
[floating-to-integer contract](doc/EM-FLOAT-INTEGER-CONVERSIONS.md) with
four/eight-byte floating sources and whole-word integer results through
eight bytes. CFI truncates before checking signed bounds; masked/unchecked
CFI and CFU retain the low finite-result bits, and use zero for nonfinite
recovery. Checked nonfinite CFI traps. CFU retains its nontrapping value
policy. Independent width validation rejects malformed decimal aliases
before reading the operand. Integer IEEE decoding avoids out-of-range
host casts on long32 and long64. [#371](https://github.com/CrispStrobe/ack/pull/371)
is integrated at `2efed95d`. Its
[qualification](doc/audit/2026-12-14/em-float-int-qualification.md) covers
all 126 full push steps, 1,320 checks on each native host width, a fresh
1,191-case installed-SDK replay and 126 fresh installed C controls. All 15
required public exact64 steps from run `49227404325` have result
`success`. The [completed original public-artifact audit](doc/audit/2026-12-14/em-float-int-public-followup.md)
verifies all four engines, 3,108 executions, 1,656 explicit EM24 refusals
and all 1,392 returned cores; the broader workflow passed. The earlier
required-step receipt remains unchanged. Native EM24 execution and public EM24 refusal remain
distinct. Formatted I/O, exact serialization and small-target capacity
refusals remain in [P0-5](PLAN.md#p0-5-finish-exact-signedunsigned-64-bit-values-w64-1);
default C long-long admission and native target ABIs have separate gates.

Full EM `CFF` now validates its source and destination widths independently
and converts IEEE binary32/binary64 representations with deterministic
nearest-even rounding, gradual underflow, signed infinity on overflow and
explicit NaN sign/payload quieting. Equal valid widths preserve all bytes.
Both compact optimizers preserve invalid-width diagnostics and retain
widening round trips, whose effect on signalling NaNs is observable.
The [operation contract](doc/EM-FLOAT-CONVERSIONS.md) and byte-level regression
cover EM22/24/44. [PR #368's qualification](doc/audit/2026-12-14/em-cff-qualification.md)
covers all 126 full push steps, both native host widths with 927 checks each,
a fresh 816-case installed-SDK replay and all 14 public exact64 gates.
The wider Wasm job passed, and the
[independent original public-artifact audit](doc/audit/2026-12-14/em-cff-public-followup.md)
verifies all four engines, every runtime contract and all 1,128 returned
cores. The later CFI/CFU increment above has its own source-bound receipts.
These changes are included in current candidate `891e676b`; complete package
qualification remains pending.

[#359](https://github.com/CrispStrobe/ack/pull/359) corrects the `apelod`
PE32 converter after the frozen `31da8062` SDK rehearsal. It checks widened
section/BSS/import layout arithmetic, honors declared physical section offsets,
validates symbol strings and import slots, and refuses invalid input before
replacing a named destination. Input/output aliases are diagnosed. Binary
standard streams use seekable temporary files, including on hosted Wasm;
short I/O and final buffered output failures are reported.

The correction passes the full source build, five host profiles, all 13
native Windows console programs and a fresh 74-case replay from the actual
Linux SDK. [Qualification and retained failures](HISTORY.md#2026-12-13--pe32-conversion-integrated-and-qualified)
remain separate from the older candidate's package receipts. Its frozen
archives do not contain this change; incorporating it in an SDK release
requires the current candidate's complete package qualification.

[#361](https://github.com/CrispStrobe/ack/pull/361) adds exact unsigned-to-signed
`CUI` conversions with whole-word widths of 2/4/8 bytes on EM22/24 and 4/8
bytes on EM44. Width operands are validated independently, including malformed
pairs previously accepted by decimal dispatch. Checked conversions enforce
the signed destination maximum at every width; masked and unchecked results
preserve low destination bits. Returning trap handlers and stack/function-result
semantics are covered by independent byte oracles and predecessor controls.

The [qualification](HISTORY.md#2026-12-13--unsigned-to-signed-conversions-integrated-and-qualified)
covers the full source build, actual long32/long64 interpreters, a fresh
804-check replay from the downloaded Linux SDK, and pinned public Node,
Chromium, Firefox and WebKit execution. The public runner continues to admit
EM22/44 and refuse EM24. All 11 required exact64 public steps and the broader
workflow passed. The [original public-artifact audit](doc/audit/2026-12-13/em64-cui-wasm-followup.md)
verifies 517 executions, 275 explicit EM24 refusals and four controls per
engine, with exact source/package/image identities and safe retained reports.
Default C long-long admission remains separate.
The frozen `31da8062` archives predate #359, #361, #363, #365, #368 and #371.
The current `891e676b` candidate includes all six and requires a complete
package rehearsal and download audit before version-tag publication.

Merged [#363's signed-to-unsigned CIU increment](doc/EM64-SIGNED-TO-UNSIGNED-CONVERSIONS.md)
extends whole-word conversions to eight bytes with exact zero extension,
low-bit narrowing and unchanged unchecked value semantics. Independent width
checks reject malformed aliases before source access. Both compact optimizers
keep the executable EM44 widening sequence instead of replacing it with an
unsupported eight-byte `LDC`. The exact source passes all 126 full push
steps, both native host profiles with 768 checks each, a fresh 693-image
installed-SDK replay and all 12 required public Node/browser gates. Public
fatal-core validation now checks each fixture's exact ignore mask and includes
a fifth negative control. The original core-oracle failure remains retained
separately. The [integration record](doc/audit/2026-12-13/em64-ciu-integration.json)
binds merge `fb95991a` to the qualified tree. The [original Wasm audit](doc/audit/2026-12-14/em64-ciu-corrected-public-followup.md)
verified all four engines and all 936 fatal cores.

[#365](https://github.com/CrispStrobe/ack/pull/365) extends full EM `CIF` and
`CUF` to eight-byte inputs on EM22/24/44. Integer values round once to the
requested binary32 or binary64 precision, including values just above a
halfway point. Illegal width combinations now raise the same error with or
without either compact optimizer. The [qualification](doc/EM64-INTEGER-FLOAT-CONVERSIONS-PLAN.md)
covers both native host widths, the installed Linux SDK and the pinned public
Node and browser steps. The [original public artifact](doc/audit/2026-12-14/em64-integer-float-public-followup.md)
also verifies 2,496 executions, 1,248 EM24 refusals and all 1,704 fatal cores
across the four engines. Default C `long long` admission is unchanged.

## Corrections after the historical SDK checkpoint

These changes are integrated on `main` after `a10a6085` and are absent from
that checkpoint's archives. The corrected source selected at `31da8062`
includes all three; its completed package qualification is recorded separately
from the historical archives.

- [#352](https://github.com/CrispStrobe/ack/pull/352) adds exact signed
  `RMI 8` to full EM22/24/44, with dividend-sign remainder, exact minimum/-1
  handling, divide-by-zero policy and returning trap-handler semantics.
- [#353](https://github.com/CrispStrobe/ack/pull/353) validates `aelflod`
  option widths, ELF32 section and segment bounds, padding and stream errors
  before accepting a converted image.
- [#355](https://github.com/CrispStrobe/ack/pull/355) removes `aihexlod`'s
  unused fixed-size symbol-table read, decodes object fields explicitly,
  checks flash and host seek limits before replacing output, and detects
  buffered output failures. Its existing base-zero flash convention remains.
- [#357](https://github.com/CrispStrobe/ack/pull/357) restores Intel macOS
  dependency installation using the exact Homebrew core revision selected
  by the runner image. Missing tap checkouts are restored at that revision;
  unexpected existing revisions are refused. Apple Silicon keeps the formula
  API, and macOS packages retain their dynamic libconfig dependency.

## 0.1.0-rc.1 (unreleased)

The corrected SDK candidate is
`31da8062daf7d07aa9103a64e17cd454a1e29b34`; no SDK version tag was published.
The historical `a10a6085` branch and package receipts remain fixed.
The release workflow builds a Linux x86_64 archive and a Windows
x86_64 installer, with optional
macOS x86_64 and arm64 archives. Each native package comes with
a JSON manifest (commit, tree, size, SHA-256) and a `.sha256` file. See
[doc/RELEASING.md](doc/RELEASING.md) for how they are built and verified.

[#329](https://github.com/CrispStrobe/ack/pull/329) includes the Linux
target matrix in `SHA256SUMS` and preserves checksums for other downloads
when adding packages to a release.

[#348](https://github.com/CrispStrobe/ack/pull/348) pins the Linux release
builder to Ubuntu 24.04, matching the regular SDK build. Both Linux packaging
workflows inspect actual ELF requirements and reject glibc symbols above
2.34 or a libconfig dependency other than `libconfig.so.9` before writing
an archive. The incompatible earlier rehearsal is retained as a refusal
control. The [frozen rehearsal at `a10a6085`](HISTORY.md#2026-12-13--complete-frozen-rc1-rehearsal-qualified)
is verified, including #349, #350 and #351. All native and Wasm package
checks, staging checksums and target receipts passed for that source.
The corrected source at `31da8062` contains #352, #353 and #355. Its
[complete rehearsal audit](doc/audit/2026-12-13/release-rehearsal-31da8062-complete.json)
verifies all 19 staged payloads, four native packages, both Wasm archives,
all target receipts and 48 original relocated executions. The actual Linux
release SDK also passes 144 ELF32 cases, 48 AVR cases and 336 signed-remainder
checks/images. Tag creation still needs an authenticated interface with that
capability. Subsequently rebuilt, published downloads require independent
verification; no SDK release has been published.

### 8051 / STC microcontrollers (new)

- New i51 code generator and runtimes, with platforms `stc12`
  (STC12C5A60S2), `stc15` (STC15F2K60S2), `stc89`, `stc15w` and generic
  `mcs51`. `ack -mstc12 -O -o prog.ihx prog.c` writes Intel HEX ready for a
  flasher.
- Five languages on every STC part: C, Pascal, Modula-2, BASIC and Occam each
  pass a self-checking integer fixture and a console program on stc12, stc15,
  stc89 and stc15w in the emulator ([doc/I51-LANGUAGES.md](doc/I51-LANGUAGES.md)).
- Against SDCC 4.2.0 (`-mmcs51 --model-large`) on the shared parity sweep, ACK
  passes 69 of 71 tests (SDCC 49); over the tests both pass, ACK's images are
  0.72x SDCC's size and take 0.78x its machine cycles
  ([doc/I51-PARITY.md](doc/I51-PARITY.md)). A checked-in baseline gates size and
  speed in CI.
- `i51asm`: one command for hand-written 8051 assembly in ACK, ASM51 or sdas
  syntax, writing Intel HEX or binary with optional listing and map
  ([doc/I51-ASM.md](doc/I51-ASM.md)). Installed under `share/ack/i51asm`.
- Qualification so far is emulator level (emu8051-stc). No physical-board
  result has been recorded yet.

### RP2040 and ARMv6-M (new)

- Thumb (ARMv6-M) assembler and `mcg` code generator; `mps2an385` (QEMU) and
  `rp2040` (Raspberry Pi Pico) platforms with C, Pascal and BASIC startup.
- `ack -mrp2040 prog.c -o prog.uf2` writes a UF2 image with boot2 in front.

### Image writers (new)

- [#350](https://github.com/CrispStrobe/ack/pull/350) corrects `a65lod` Intel
  HEX checksums at nonzero bases and rejects malformed or overflowing ROM
  window options before output creation. The 6502 window must fit in the
  16-bit address space. Explicit hexadecimal-prefix validation also avoids
  a Wasm host-library difference. The shared five-host image gate adds 57 writer cases.
- `aout2hex`, `aout2bin` and `aout2uf2` convert ACK a.out files to Intel HEX,
  raw binary and UF2, sharing one section reader and the same `-b`/`-B`/`-r`
  options. Man pages are installed.

### Full EM signed division

- [#349](https://github.com/CrispStrobe/ack/pull/349) adds exact `DVI 8` on
  EM22/24/44. Quotients truncate toward zero; checked overflow, SIM masking,
  divide-by-zero and returning trap handlers follow the existing interpreter
  policy. Signed remainder and mixed signed/unsigned conversions remain
  separate. The native-width and public-runner gates retain exact image and
  source identities.

### Other targets

- [#330](https://github.com/CrispStrobe/ack/pull/330) passes file attributes
  to DOS386 in CX. A stale register value could cause `fopen` to fail.
- [#311](https://github.com/CrispStrobe/ack/pull/311) fixes Windows startup
  for PE32 console programs by initializing the import addresses and
  omitting empty sections. All 13 programs passed the required
  [native Windows check](HISTORY.md#2026-12-12--windows-console-programs).
- 65C02 (`eater65c02`), Z80 back end (`z80native`), AVR code generator, and a
  qualification matrix that runs each target's own suite on its emulator
  (`scripts/target-matrix.py`).

### EM, interpreters and languages

- [#344](https://github.com/CrispStrobe/ack/pull/344) and
  [#346](https://github.com/CrispStrobe/ack/pull/346) add signed eight-byte
  multiplication and left shift to full EM22/24/44. Checked overflow,
  masked recovery, stack effects and optimizer behavior are qualified on
  native long32/long64 hosts and the pinned public Wasm/browser runners.
- [#347](https://github.com/CrispStrobe/ack/pull/347) adds signed `CII`
  widening and checked narrowing, preserving byte and halfword sources.
  Compact optimizer folds retain residual stack bytes after a smaller store
  and preserve literal eight-byte conversions. The combined Linux and
  native-width qualification covers multiplication, shifts and conversions.
- The [EGO archive reader](doc/audit/2026-12-13/ego-five-hosts.json)
  passes 84 checks on each of five host profiles. The [four-native-host
  replay](doc/audit/2026-12-13/hp7-four-consumers.json) verifies 1,698 file
  comparisons and 441 saved-image executions at its recorded source revision.
- [#307](https://github.com/CrispStrobe/ack/pull/307) routes unresolved
  EM references to stderr. [#316](https://github.com/CrispStrobe/ack/pull/316)
  rejects a normal link without a program entry even when optimization
  removes the last unresolved data reference. Compile Pascal units with
  `-c`. For external C modules [select the runtime explicitly](doc/EXTERNAL-EM.md#the-runtime-must-be-explicit).
- In default Pascal mode [#319](https://github.com/CrispStrobe/ack/pull/319)
  binds an explicit `stderr` to descriptor 2 without shifting subsequent
  file arguments. Strict mode still treats it as an ordinary file parameter.
- Pascal units [share explicit standard files](https://github.com/CrispStrobe/ack/pull/317)
  and [use the correct stack frame](https://github.com/CrispStrobe/ack/pull/325)
  for locals and parameters inherited from an interface heading.
  [#331](https://github.com/CrispStrobe/ack/pull/331) exercises nested
  calls on the compact runner and all three full EM profiles.
- [#322](https://github.com/CrispStrobe/ack/pull/322) reads both padding
  conventions for odd archive indexes. [#326](https://github.com/CrispStrobe/ack/pull/326)
  checks final symbol positions before replacing the original archive.
- [#315](https://github.com/CrispStrobe/ack/pull/315) removes a spurious
  `No definition for LIB` warning from `-ansi` on EM22, EM24, EM44 and EMVM.
- [#308](https://github.com/CrispStrobe/ack/pull/308) keeps ARM, Thumb
  and AVR branch relocations intact across linker buffer boundaries and
  rejects out-of-range displacements.
- The [object reader](https://github.com/CrispStrobe/ack/pull/297) preserves symbol names at offsets of 2 GiB and above
  on hosts with 64-bit `long`. Hosts with 32-bit `long` report an error for
  offsets they cannot represent. Archive high words decode without signed
  shift overflow. Both object I/O paths check the complete extent
  against the host seek limit before computing file positions.
- [#296](https://github.com/CrispStrobe/ack/pull/296) makes the generated
  ctype source records independent of the build directory.
- [#302](https://github.com/CrispStrobe/ack/pull/302)
  keeps symbol pointers intact on LLP64 and checks padded archive
  offsets before seeking. [#301](https://github.com/CrispStrobe/ack/pull/301)
  preserves the full 32-bit result of compact EM pointer subtraction.
- The [compact runtime changes](https://github.com/CrispStrobe/ack/pull/298)
  define wrapping operations, separate normal exits from traps and add
  an optional wrapping EGO profile. [#304](https://github.com/CrispStrobe/ack/pull/304)
  offers native `-memvm-mul` to retain direct multiplication with checked
  EGO settings. The default profile stays unchanged.
- C `#warning` reports an active directive without failing compilation and
  stays silent in skipped branches.
- EGO initializes the return label when inlining a fall-through callee.
  Loop optimization now uses the correct multiplier for compound indices
  and preserves wide steps. The full EM targets [keep checked signed
  arithmetic](doc/EGO-WORD-RECURRENCES.md) where reducing it could change
  overflow traps.
- Full EM interpreter `em_int` with exact 64-bit integer operations, source
  stepping and breakpoints; `emvm` targets; external EM ingestion for other
  front ends; Algol 68 (`a68s`) restored on EM24/EM44 with its own
  interpreters.
- Pascal: ISO 7185 conformance plus Turbo Pascal / Free Pascal extensions
  ([doc/PASCAL-DIALECT.md](doc/PASCAL-DIALECT.md)); BASIC: GW-BASIC, DEC and
  ANSI Full BASIC extensions ([doc/BASIC-DIALECT.md](doc/BASIC-DIALECT.md)).
- WebAssembly build of the compiler and EM runner, published separately as
  `brickwright-wasm-*` releases.

### Known limitations of the corrected candidate

- The Windows SDK requires an installation path without spaces and
  omits the POSIX `em_int` interpreter and CP/M. In the `win32` target
  C library, `unlink()` and `gettimeofday()` still return -1.
- macOS and Windows packages are not code-signed or notarized.
- `emvm`'s host runner is not installed by the packages.
