# ACK delivery history

ACK implementation and verification checkpoints. [PLAN.md](PLAN.md)
tracks the remaining work. Dates and revisions are the original checkpoints.
Later changes do not retroactively qualify an earlier receipt. Full narratives
and per-run data remain in the linked audit documents and in `git log -- PLAN.md`.

The [pre-cleanup roadmap snapshot](https://github.com/CrispStrobe/ack/blob/dde249757/PLAN.md)
preserves the original task wording, claims and historical measurements.
Older receipt counts remain tied to their original source, package and fixture
matrix.

## 2026-12-30 — Combined compact EM readers and signed operands (HP-6)

The quick jobs passed on the four incoming heads
[#546 at 1b16cceee](https://github.com/CrispStrobe/ack/actions/runs/52704072914),
[#547 at 929d22f26](https://github.com/CrispStrobe/ack/actions/runs/52702645386),
[#548 at ded71e560](https://github.com/CrispStrobe/ack/actions/runs/52714983636) and
[#549 at 20953c613](https://github.com/CrispStrobe/ack/actions/runs/52716060619).
The [assembler comparison](https://github.com/CrispStrobe/ack/actions/runs/52704436482)
at `1b16cceee` matched all 163 narrow cases on Linux x86-64, Linux i386
and Windows x64. Both long32 hosts refused EM44W as expected.

The [#549 host checks](https://github.com/CrispStrobe/ack/actions/runs/52716060618)
failed on data label 40000 on Linux, Windows and wasm32. The combined
tree `ac3ca8db2` reproduced this on Apple Silicon. EGO stores instruction
labels in a signed short but converts data labels to names. `4671bd095`
keeps the signed limit on instruction labels, tests data label 65535
through EGO and updates two archive diagnostics for the stricter reader.
All 93 archive checks passed on Apple Silicon with ASan and UBSan and
on wasm32 under Node. Hosted rechecks remain pending.

At `1fe12453e` the local Apple Silicon build passed 51 EGO I/O cases,
93 read_em cases, both optimizer width and refusal suites, and 401
compact reader cases. The latter also passed on the sanitized #546
binaries. The 18 new assembler checks cover signed CST2 and CST4 bounds,
sign extension and every incomplete payload length. The #546 wasm32
assembler identified below matched all 181 narrow cases including load
bytes and normalized diagnostics and refused both EM44W inputs.
The narrow comparison SHA-256 was
`9ddebb5054328e158b15033d69f880b90eeb88b76042795c8b9250aaad327285`.

## 2026-12-30 — Compact BSS and HOL audit (HP-6)

At `9b8f05505`, short initialized BSS fixtures one byte above the largest
aligned sizes for EM22 and EM44 both produced a load image with `SZDATA = 0`.
[PR #546](https://github.com/CrispStrobe/ack/pull/546) at `a06b480d0`
refused both before creating a load file, while the ordinary initialized
BSS control assembled on both revisions. The
[exact PR quick job](https://github.com/CrispStrobe/ack/actions/runs/52700481567)
passed 355 compact reader cases and the shared register suite on Linux x86-64.
Zero-length BSS and HOL still accepted flag `2`, a reserved tag and a
symbol and wrote an image on Apple Silicon.

Local follow-up `1b16cceee` (tree `f461562b75a687f2b08c28682b789b4ff3ea17d8`)
reads and validates the flag before skipping an empty block. The new
zero-length flag `2` case fails on the original PR head and passes with
the fix. On Apple Silicon, `scripts/test-compact-reader.py` passed 383
cases under ASan and UBSan with Clang 17. Deprecation and sign-compare
diagnostics remained warnings in the local build. The `tests/wide-model/loadfile.py`
replay ran byte-identical EM22, EM24 and EM44 images in `em_int` and passed
19 refusal cases and the EM44W format checks.

The Emscripten 6.0.2 wasm32 build under Node 26 matched the Apple Silicon
status, load bytes and diagnostic text after stripping executable names
for all 163 narrow cases. Both EM44W cases gave the expected wasm32
host-width refusal. The `ass.wasm` SHA-256 was
`13626372642faf4c277368bf769ab884924363df2c47db791d2bff8ecdb30b6e`.
The combined audit above records the subsequent PR and native host checks.

## 2026-12-30 — Strict builds, EM assembler decimals and NCG symbol offsets

[PR #545](https://github.com/CrispStrobe/ack/pull/545) enables strict
build flags for the shared assembler and code generators and the
EM data and input libraries. It fixes the i86 `aam`, `aad` and `clts`
encodings, checks the VideoCore IV floating-point conversion shift and
uses unsigned pattern hashing and byte copies for saved code generator
state.

On the previous Mac build, EM22 and EM44 `em_ass` silently assembled
both `1badI4` and `18446744073709551617I4` as `1`. The loader now shares
decimal validation with CG and NCG and writes the declared bytes
directly. Narrow `ICON` retains positive switch keys through the
unsigned maximum for the field. EM44W retains its signed `ICON` bounds.
The old NCG address formatter aborted on a 499-byte symbol with a
nonzero offset in the Kaggle regression. The new formatter allocates
space for the symbol, offset and terminator.

Linux x86-64 Kaggle built the integrated machine tree
`3d4bb669a8a94dfa12a317f2fa19994568ae59b1` with `ACK_WERROR=1`.
The Z80 and 6500 CG readers passed 50 cases each, i386 NCG passed 58 and
`em_ass` passed 76. The CG and NCG arithmetic and address tests passed
with UBSan. The [PR check at `351226d60`](https://github.com/CrispStrobe/ack/actions/runs/52696252002)
passed the tightened load-file assertions, i86 opcode byte checks and
shared register regressions. The first
[host comparison](https://github.com/CrispStrobe/ack/actions/runs/52696353482)
passed all assembler cases on x86-64 and reached the expected EM44W
host-width refusal on i386. The
[completed comparison](https://github.com/CrispStrobe/ack/actions/runs/52697979232)
checked out `351226d60` and matched all 74 narrow assembler cases across
Linux x86-64, Linux i386 with overflow traps, Emscripten 4.0.23 under
Node and MinGW-w64 x64 under Wine. It compared exit status, load image
bytes and diagnostic bodies. In the two EM44W cases, x86-64 accepted the
valid unsigned literal and refused the out-of-range signed literal. The
other three profiles gave the expected 64-bit `long` requirement. The
NCG address and arithmetic harness passed on all four profiles.
The fixture JSON SHA-256 was
`5dab47a250518cabddcf1704a2ef7ef9ba260e0358f8e504ea35594be1154c36`.
The LLP64 receipt covers MinGW-w64 under Wine.

## 2026-12-29 — Decimal initializers and packed words (HP-6)

At `73e98fcff`, Linux x86-64 Z80 and 6500 CG emitted `9223372036854775807`
for the four-byte initializer `18446744073709551617`. The i386 NCG
emitted `1`. All three accepted `3bad` as 3 and a lone minus as zero.
[PR #544](https://github.com/CrispStrobe/ack/pull/544) validates the full
[decimal payload](doc/HOST-WIDTHS.md#compact-em-integer-initializers)
and shifts packed bytes in an unsigned 32-bit carrier. It also makes
register selection, register saves and intentional fallthrough explicit.

Kaggle built the `03337d71c` machine tree
(`b7fcbdcd0be7517debdca479d12c35f6bc519916`). The
[reader suite](scripts/test-compact-reader.py) passed 50 Z80 CG, 50
6500 CG and 58 i386 NCG cases. The three assemblers produced the same
data bytes, `00000080ffffffffffffffff0000008013000000`, for the signed
minimum, unsigned maximum, positive all-ones ICON switch key, unsigned
high bit and `+00019`. Separate byte and halfword checks verified target
order on linux386, linuxarm, linux68k, linux68000, linuxppc, rpi and minix68k.

The optimized GCC warning sweep covered 204 compilations of shared CG
and NCG sources across 13 configurations. It used `-DNORCSID -Wall
-Wextra -Wformat=2 -Wno-unused-parameter -Werror` with the generated
build recipes. All passed. This sweep excluded generated table sources.

| Linux x86-64 tool | SHA-256 |
| --- | --- |
| 6500 CG | `791ac8a724e245630b345d8288bb959b6b9677b41a723b627dca60a67989032c` |
| Z80 CG | `ee63bbd2040ac9a6df14b2ad6b21653f842ce3f28f2b66dba14aeab09cf2e4a8` |
| i386 NCG | `f5a9d19a517eaaca33bb0f50e6f40ce149418ad476b6f9f86405b63c4fc9c184` |

The [PR quick job](https://github.com/CrispStrobe/ack/actions/runs/52602322116)
passed at `03337d71c`, including the shared register, ARM and reader suites.
The [host comparison](https://github.com/CrispStrobe/ack/actions/runs/52602401008)
matched exit status, stdout and stderr byte for byte on all 158 cases
under Linux i386 with overflow traps, Linux x86-64 and Emscripten 4.0.23
wasm32 under Node. Wine setup failed after that comparison.
The [LLP64 retry](https://github.com/CrispStrobe/ack/actions/runs/52604831913)
verified the same fixture digest and ran all three MinGW-w64 executables
under Wine. All 158 cases matched after CRLF conversion. Native Windows
execution remains unverified for this revision.

| Comparison artifact | SHA-256 |
| --- | --- |
| Inputs and expected results | `e3cc9742cb2e0771dbb2fe8ba1eddfde940a833547f83910ceb14f3e29e3502b` |
| 6500 CG wasm32 | `7317f05bc190ec18af6c7912de401db4451f8a8b5da8984e1ab7bc72c1b2a28f` |
| Z80 CG wasm32 | `9e4d1bb0004ceed0a7002d0caea647fc3148e1a82c2417b06bad45e68fa15796` |
| i386 NCG wasm32 | `6b792788fd1dbc4514f66b85612c4f1956b607e7472a53250813478965391feb` |
| 6500 CG PE32+ | `3574568e7e31ade4bc1f33acd163f14e3715a7ce5eab1b32bf1c22bbeaf3d619` |
| Z80 CG PE32+ | `df0cc17ab9c90f27b48519ed93062d2331459986acfe13453ee1802a290ff793` |
| i386 NCG PE32+ | `785be1e26273005a7a2050c7a25c892fff4d65f9342e99fe87db890096a83eda` |

## 2026-12-29 — Signed offsets in compact EM initializers (HP-6)

At `10df80949`, both Z80 CG and i386 NCG emitted `_A-7` followed by
`_A+7` for two copies of the same BSS initializer. For the minimum
32-bit offset, Z80 emitted `_A--2147483648`. Both readers accepted
truncated constants and turned missing bytes in a name into `0xff`.

[PR #543](https://github.com/CrispStrobe/ack/pull/543) preserves the
signed offset across repetitions and formats it without negating the
minimum. CG and NCG read complete operands and reject initializers
that cannot fill the requested block. NCG checks the identifier and
offset against the output buffer. The
[reader tests](scripts/test-compact-reader.py) include a block of
3,000 pointers, partial operands and exact output buffer limits.

Kaggle reproduced the failures with the `10df80949` machine sources.
With the `59c997b13` reader changes, Linux x86-64 passed 25 Z80 CG and
28 i386 NCG cases. These tests compare emitted assembly and diagnostics.

| Linux tool | SHA-256 |
| --- | --- |
| Z80 CG | `2a8fa7437bff54259469b22aace28abaab89f9865c3db11aafa8734af4106482` |
| i386 NCG | `9ed7f228464234d5778c35e94bd6e3f7e7123c6a03ac252c68c6a8712f2bd749` |

The [PR quick job](https://github.com/CrispStrobe/ack/actions/runs/52547711079)
passed the reader and shared register tests at `59c997b13`. The
[first comparison](https://github.com/CrispStrobe/ack/actions/runs/52547835075)
reproduced the sign change on the parent. Its malformed-header comparison
used different filenames in the native and Wasm diagnostics. With the
same filename on all hosts, the
[repeat comparison](https://github.com/CrispStrobe/ack/actions/runs/52552559068)
matched exit status, stdout and stderr for all 53 cases on Linux i386
with overflow traps, Linux x86-64 and Emscripten 4.0.23 wasm32 under Node.

| Comparison artifact | SHA-256 |
| --- | --- |
| Z80 CG wasm32 | `6402224efbc0f3b587f9b92c735ce5d040e7db0bbb857ee17d73af46a0fe2416` |
| i386 NCG wasm32 | `3a76e366b93eee630246f1450810f378e571c1e1739e2bdd9091308737025d3f` |
| Inputs and expected results | `e1a88b70625eb94dcd71773afe529694c27b66730810307e56643c07d21a5907` |

## 2026-12-29 — Generator error handling and register masks (HP-6)

[PR #542](https://github.com/CrispStrobe/ack/pull/542) fixes pointer
arithmetic across `realloc` in `topgen`, checks numeric pattern input,
and hardens fit tests, division and shifts in the CG and NCG evaluators.
The table generators and TOP now use stricter warning flags.

A Linux CPU run on Kaggle exercised both revisions of the generators.
At `3a17cb629`, `ncgg -o missing` printed an error and removed the caller's
`tables.c` during parser cleanup. `mcgg` accepted a 33rd register attribute
for a 32-bit mask, and `mktab` accepted a quoted identifier too long for
its buffer. At `3cf75e73b`, the [generator tests](scripts/test-generator-bounds.py)
preserved the caller's files and rejected all three inputs. They also
checked an unterminated comment, an unavailable second output, bit 31
and the longest encodable identifier. The run generated and built the
Thumb MCG and Linux i386 NCG tables. Both EM optimizers passed their
16 width cases after the table rebuild. The
[Linux quick suite](https://github.com/CrispStrobe/ack/actions/runs/52535292706)
repeated the generator, shared register and optimizer checks at `3cf75e73b`.

## 2026-12-29 — Integer literals, compact EM and host tools (HP-6)

[PR #540](https://github.com/CrispStrobe/ack/pull/540) and
[PR #541](https://github.com/CrispStrobe/ack/pull/541) share the decimal
parser at `f16cf2b41`. On Linux LP64 the previous translator read
`18446744073709551617` as 1 in an assignment and jumped to label 1 for
the same `GOTO` operand. `GOTO 0`, `ASSIGN 0 TO I` and `DO 0 I=1,2` all
terminated with SIGSEGV. The parser now checks accumulation, token length
and source label range before generating code. It accepts `-2147483648`
under unary minus. The follow-up guards absolute value, division, remainder
and negative exponents at the signed minimum.

BASIC previously emitted the same EM for `&H100000000`, `&O40000000000`
and zero. It now checks hexadecimal and octal patterns before shifting,
and handles large decimal values without overflowing the host accumulator.

The optimizer now evaluates peephole expressions with checked 64-bit
arithmetic. Both optimizers had combined two eight-byte multiplies by
65536 into a multiply by zero. The [replacement rules](util/opt/patterns)
now keep the separate instructions if a combined eight-byte constant
cannot be represented by the signed 32-bit compact `ldc` operand.
[Width tests](scripts/test-em-opt-widths.py) include legal folds and
out-of-range shifts on two- and four-byte word models.

The same integration fixes LLgen's non-correcting follow sets, rejects
negative archive offsets in the linker, checks `tabgen -F` truncation
and preserves EM interpreter state across traps. BASIC, Occam, LLgen,
the interpreter and associated utilities now build with stricter warnings.

A Linux CPU run on Kaggle used a patched source snapshot. The compiler,
runtime, build and test inputs matched `88445b50b` in the compared paths.
The Fortran README differed. The run passed 36 Fortran refusals, 44
Fortran runtime cases across EM22 and EM44, 44 Occam EM44 controls,
32 interpreter budget checks, 47 line-stop checks, the BASIC literal
suite, three `tabgen` format lengths and 16 cases per optimizer.

| Linux tool | SHA-256 |
| --- | --- |
| `f2c` | `caca373a262f98bcefbecafc3e6ff95387f9bb20b2190662881f49bca9e56f10` |
| `em_bem` | `13ea703d68be348e2c5644043739ad2a95efa53ba698d90d34f94bba7b6d3a10` |
| `em_occam` | `35f3fa980077bf155a608b0a600a882a428575e49cb9bb291488bd86db129bf7` |
| `em_int` | `f0ae19e745177a8d126ec65c3c9cf8bb70b6a7ac13b3d4bb5a30d5d8a32eb540` |
| `em_opt` | `cd2d69badc6f1a345671163d36a3f324e4bd3382f74872694f68909eccd99a15` |
| `em_opt2` | `11496cb0b389dd20c331313de3a0db104919d8b73fb4b682f65a49da30286629` |

At `d1ef1868a`, the [Linux quick suite](https://github.com/CrispStrobe/ack/actions/runs/52523393942)
and [host checks](https://github.com/CrispStrobe/ack/actions/runs/52523394097)
passed. The latter covered Windows LLP64, sanitized Linux LP64 and wasm32.
The [combined quick suite](https://github.com/CrispStrobe/ack/actions/runs/52525036533)
passed at `88445b50b`, including BASIC, Fortran and optimizer checks.

The [host comparison](https://github.com/CrispStrobe/ack/actions/runs/52525367329)
at `88445b50b` ran both optimizers on Linux i386 with signed overflow
traps, Linux x86-64 and wasm32 under Node. Both variants produced identical
bytes across all three hosts for each word model. Both Linux hosts passed
the BASIC controls and the 36 Fortran refusals. All 13 native/Wasm
Fortran cases passed, and the decimal fixture produced identical C
on the three hosts.

| Output | SHA-256 |
| --- | --- |
| EM22, 35 bytes | `8f545699fb1f8beca176c19a56a4b4f439e766b942ca4405d1d9eaa03b24ad58` |
| EM44, 438 bytes | `d083a956023822ff5d7e409bfbfeb7f8f008d66b7362ec972a36f036c8922db8` |
| Decimal fixture C | `64ce1932a60d486b1cddc9a102207c3f2cabd0289b59c5b58411f54fc8e408cb` |

## 2026-12-29 — Signed Fortran bit constants (HP-6)

At `4ed6d5325` the Linux LP64 translator folded `Z'FFFFFFFF'/2` to
2147483647 and `Z'80000000'/2` to 1073741824. It accepted the 33-bit
`Z'100000000'`. [PR #539](https://github.com/CrispStrobe/ack/pull/539)
checks significant width before shifting, interprets the 32-bit pattern
before folding and emits the signed minimum as `(-2147483647L - 1L)`
for C89 targets. The two quotients are now 0 and −1073741824.

At `9891cffce` the [quick suite](https://github.com/CrispStrobe/ack/actions/runs/52506173192)
passed the folding checks, five refusals and the warning check across 28
translation units. The [Linux verification job](https://github.com/CrispStrobe/ack/actions/runs/52507833743)
compared i386 and x86-64 translators. Both rejected all five malformed
inputs and generated identical C for the [fixture](tests/fortran/bit-constants.f)
(SHA-256 `92602a90fc59f3b93ac0ac2852190b5a3f6cef60430c0e363b026a831274b8c7`).
The wasm32 translator passed nine native comparison cases under Node,
including rejection of the 33-bit input. The checked EM interpreter
passed all 40 Fortran runtime cases across EM22 and EM44 at `-O0` and
`-O1`, including the new fixture on both targets.

## 2026-12-29 — Linux m68k differential replay (Q-2)

The [weekly run](https://github.com/CrispStrobe/ack/actions/runs/52094197565)
at `dca0891d1` recorded two failures in 30,000 checks. Both were mixed
seed 1168 on `linux68k`, covered by [PR #535](https://github.com/CrispStrobe/ack/pull/535).
On a Linux CPU worker at `4ed6d5325`, the two archived replay commands
passed under QEMU at `-O3` and `-O4`. The regenerated C matched the original
SHA-256 `20fe7fbf5674bc217644aa68c0b36354d3b469fbf092198e6480dba6a9770923`.
Mixed seeds 1240–1263 passed all 48 comparisons at the same levels.
All 50 checks had usable references.

## 2026-12-29 — EM opcode input and MON 34 diagnostics

At `cbc4206d3` both generators accepted an incomplete second row after
`nop e- 94` and emitted the previous case again. [PR #538](https://github.com/CrispStrobe/ack/pull/538)
added a shared line parser, bounded the mnemonic lookup in `mkiswitch`
and removed the empty format string. At `289fa1412` the
[interpreter checks](scripts/test-em-interpreter-build.py) rejected 18
malformed rows in `mkswitch` and 19 in `mkiswitch`. Both 471-entry tables
from [ip_spec.t](etc/ip_spec.t) matched the original bytes.

| Generated table | SHA-256 |
| --- | --- |
| DoCases | `1b564569709fa52c2e2ec4b1fe5aca9749006c01b168a93541bb2f0579f7bb9d` |
| PrCases | `2131bdff737abce633ce91209ecf70111ff0aa3179f6d87d2e31eb20dcd0c8a4` |

The [monitor specification](doc/em/env.nr) and [library wrapper](plat/em/libsys/nice.e)
give MON 34 one argument and no result. With [a test host call](tests/external-em/nice.c)
the original POSIX interpreter logged success for both a failed call
and a successful return of -1. The corrected trace distinguished the two.
EM22 and EM44 both exited with the original stack sentinel of 7.

A Linux CPU run on Kaggle with GCC 13.3 and UndefinedBehaviorSanitizer
compared the original and corrected sources. The [Linux quick job](https://github.com/CrispStrobe/ack/actions/runs/52497381187)
built the corrected interpreter and repeated the checks at `289fa1412`.

## 2026-12-29 — Standalone Windows x64 EM runner (SC02)

At `9c01dce59` the adapter refused Windows package pins. The
[UCRT64 workflow](https://github.com/CrispStrobe/ack/actions/runs/52490786891)
at `b926808b9` checked both monitor images, packaged the interpreter twice,
hid staging and extracted the archive to a path containing spaces.
The [downloaded package](https://github.com/CrispStrobe/ack/actions/runs/52490786891/artifacts/18134331344)
matched the Actions ZIP digest, archive checksums, source tree, manifest
and every payload digest. The [receipt](doc/audit/2026-12-29/windows-runner-package.json)
records the executable, internal manifest pin and Windows imports.

EM22 and EM44 passed binary input, EOF, guest exits, stop handling,
file quotas and restart. The [package tests](tests/external-em/native-package.mjs)
rejected changes to the interpreter, notices, source data, manifest and
profile. In the [first run](https://github.com/CrispStrobe/ack/actions/runs/52486646249)
the Windows test proxy exited before the pipe holder produced output.
The revised test observed the holder before cancellation and deadline
expiry, verified directory cleanup and restarted the guest. The standalone
runner check covers neither the compiler installer nor a signed release.

On macOS arm64 the existing and new packagers produced identical archives
from the rc.3 SDK with the same Python environment. The new pin, inherited
pipe and restart tests passed there as well.

## 2026-12-29 — C, Pascal and Modula-2 frontend review (HP-6)

[PR #537](https://github.com/CrispStrobe/ack/pull/537) enabled strict warnings
for the four frontends, fixed constant folding and character and integer
literal handling, and adjusted LLgen's generated C. Its [initial quick
check](https://github.com/CrispStrobe/ack/actions/runs/52480465240) passed at
`694408cc2`. Two additional probes exposed errors outside that test set.

- At `694408cc2`, 11 of 13 new [preprocessor conditions](scripts/test-cpp-warning.py)
  selected the wrong branch. At `bcecf5725` shifts preserve the left
  operand's type, comparisons and logical operators produce signed results,
  and both arms determine the type of a conditional. All 13 conditions and
  the ten existing diagnostic cases passed.
- A macOS arm64 probe built with the PR's `type.c` and UndefinedBehaviorSanitizer
  reported division by zero in `ArraySizes` after rejecting `array[1..0]`.
  At `328b70b03` the frontend checks the span, product and word alignment
  before sizing the array. The [EM22 and EM44 cases](scripts/test-pascal-array-bounds.py)
  passed with the same instrumentation. These probes reused staged objects
  outside the affected frontend files.

The [Linux quick job](https://github.com/CrispStrobe/ack/actions/runs/52487825945)
at `328b70b03` passed both new regressions and the existing controls,
including 56 Pascal extension tests. The new cases share that job.

## 2026-12-29 — Native Windows guest file quotas (SC02)

At `85b6820e4` the adapter refused file limits on Windows. The
[UCRT64 build](https://github.com/CrispStrobe/ack/actions/runs/52477840419)
at `c2e554b5e` passed the EM22 and EM44 monitor, console and
[file quota tests](tests/external-em/native-quotas.mjs). Its interpreter
SHA-256 was `8d4a6b288709dfde144b5450131edf2954a253a31fabbe373f4cb86dd64fab1c`.

With [file limits enabled](doc/FULL-EM-RUNNER.md#use-guest-files-on-linux-and-windows),
Windows accounts for up to 128 files and 5 MiB across sparse writes,
appends, truncations and unlinked files with live descriptors. The tests
distinguished quota stops from a normal exit of `0x207d`, verified that
the rejected write left an empty file and that the 129th file was absent,
and rejected hard links before the guest ran. Both models recovered
with a fresh directory. This check used the source build.

The [Linux check](https://github.com/CrispStrobe/ack/actions/runs/52478542365)
checked out the same `c2e554b5e` source. The interpreter SHA-256 was
`a63cd83093e5eeef90c96f7dc14c4a6e7b62ef3d8692991ca7bcceecb5331db9`.
Both models passed the quota and console tests. The Linux capability
probe also passed negotiation, abort, timeout and recovery controls.

## 2026-12-29 — Windows console replay and stop reporting (SC02)

At `13e2f5c7b` the native Node adapter refused Windows because a guest
could return the same status as an instruction or source stop. At
`94cd1be09` the adapter requests [tagged exit codes](doc/FULL-EM-RUNNER.md#run-a-windows-console-session).
It checks the process status before decoding interpreter diagnostics.
Invocations without `--stop-status` keep their earlier behavior.

The [Windows x64 run](https://github.com/CrispStrobe/ack/actions/runs/52467796372)
built the UCRT64 interpreter with SHA-256
`2af111a4d1cf158ee0382d1aee384901a7acd7c4951297836d937f9b421885fe`.
The native file controls and both pinned monitor images passed again.
The [Node console tests](tests/external-em/native-stops.mjs) passed on
Windows and with the staged macOS interpreter for EM22 and EM44.
They covered full-word guest exits matching the stop tags, a guest
writing an exact limit diagnostic, a breakpoint at the instruction
boundary, binary stdin and EOF, cancellation, deadline and restart.
File transport and manifest-pinned packages remain disabled on Windows.

## 2026-12-29 — Native Windows EM monitor execution (SC02)

The [first UCRT64 run](https://github.com/CrispStrobe/ack/actions/runs/52412430202)
passed the file tests, then failed to create `int.mess`. UCRT rejects
the POSIX group and other permission bits. At `1f58644cb` the interpreter
uses UCRT read/write permissions on Windows. The EM range trap also
keeps its own number when the CRT defines `ERANGE`.

The [Windows x64 run](https://github.com/CrispStrobe/ack/actions/runs/52422650321)
built `em_int.exe` with MSYS2 UCRT64 GCC 16.2.0. Its SHA-256 was
`28f0ce9f406a2b01469beaf0314259f36383087bf0d5b072a6f921987e053d14`.
Native binary file, EOF, descriptor and terminal controls passed.
Both [EM22 and EM44 images](doc/audit/2026-12-28/windows-monitor-calls.json)
passed the [monitor replay](doc/FULL-EM-RUNNER.md#qualify-the-windows-monitor)
and exited silently with status 1 on the wrong clock. This run covers
the source build. Extracted runner and quota checks remain in [PLAN.md](PLAN.md).

A Linux Colab CPU build combining `c7d2bb0cf` and `1f58644cb` reproduced
both images byte for byte and ran them successfully. The EM quick suite,
32 budget checks, 47 line-stop checks, both assembler bounds suites,
the EGO table tests and 93 LP64 archive checks passed.

## 2026-12-29 — EGO, assembler and C library audit (AUD-PR, HP-6, P1-9)

[PR #536](https://github.com/CrispStrobe/ack/pull/536) enabled strict
warnings for EGO, fixed conditional list linking and unsigned labels,
and hardened assembler arithmetic, token decoding and branch selection.
The C library clears the sign of `fabs(-0.0)` and handles uppercase
`%F` in formatted input and output.

At `d1d071047` the Z80 and Thumb assemblers accepted alignments of
2^16 and 2^32 respectively. On the LP64 host the i386 assembler also
accepted 2^32 for `.space` and `.seek`. The combined Z80 assembler and
linker missed archive members starting with `.sect`. At `570cdb991`
the bounds checks passed for Z80, MC6800, Thumb and i386 on Apple
Silicon. The combined Z80 build resolved both directive orders and
refused malformed archive headers, sizes and section lines.

The EGO generators rejected incomplete and unmatched entries and
preserved both generated tables byte for byte. The LP64 UBSan probe
passed 93 compact-library checks, including labels 255, 40000 and
65535 and every truncation of the one- and two-byte label operands.

GCC 16 reproduced the [CI failure](https://github.com/CrispStrobe/ack/actions/runs/52411877386)
in `getbblocks`. At `c7d2bb0cf` the list insertion pointer stays local.
Ubuntu GCC 13 on a Colab CPU built EGO, Thumb, the EM quick tools and
Linux ARM with strict warnings. Both table controls, the Thumb bounds
test and the EM quick suite passed. The target kit recorded 63 EM44 and
62 EM22 passes with six and seven skips respectively.

At the same revision the [quick suite](https://github.com/CrispStrobe/ack/actions/runs/52421006713)
passed the assembler and EGO regressions, native formatted I/O,
Cortex-M and ARM code generation and optimizer checks. The
[host-width checks](https://github.com/CrispStrobe/ack/actions/runs/52421006690)
passed all 93 archive cases on Windows LLP64, Linux LP64 and Wasm32.

## 2026-12-29 — Switch dominators, Thumb stack offsets and EM assembly (Q-2, HP-6)

[PR #535](https://github.com/CrispStrobe/ack/pull/535) fixed stale
immediate dominators after a switch block is folded, guarded Thumb
stack offsets and enabled strict warnings for `util/ass`. The assembler
now keeps the count and extra flags independent, preserves unresolved
data addends and decodes relocation bytes with unsigned shifts.
The [quick suite](https://github.com/CrispStrobe/ack/actions/runs/52394621557)
passed at `c4d6ea0f8`.

At `4e7069e37`, the seed 1168 regression sequences its three calls to
preserve the accumulator order. It passed under host C89, EM22 and EM44.
For `linux68k -O3`, the assembly comparison showed the previously missing
initialization of `a5` before indirect calls. The PR records the Linux
execution results for the original fixture.

The Thumb optimizer now checks the space used by the actual argument
count. All 43 optimizer cases passed, including retention of a legal
1020-byte offset and three checks against emitting 1024. The loadfile
suite passed the new flag and unresolved relocation cases, all three
narrow image comparisons, wide records and 19 refusal cases.

## 2026-12-28 — Windows single-process monitor calls (SC02)

At `42f378269`, the Windows monitor handles process identifiers, wall
and CPU time, and binary pipes. Unsupported process calls use the V7
error or trap path for their calling convention. Closed descriptors
return `EBADF`. The changed C units cross-compiled for Windows x64.
The EM22 and EM44 fixture passed on macOS and with Windows API shims.
[Verification record](doc/audit/2026-12-28/windows-monitor-calls.json)

## 2026-12-28 — Windows EM monitor file I/O (SC02)

At `d6d4c392a`, the Windows monitor opens files in binary mode and
reports CRT file errors through the EM ABI. Unsupported descriptor flags
return `EINVAL` and recognized terminal requests return `ENOTTY`.
The two adapters cross-compiled for Windows x64 against MSYS2 UCRT
headers. The Windows CRT shim, macOS file and pipe controls, and
Emscripten C shims passed. Native Windows execution remains open.
[Verification record](doc/audit/2026-12-28/windows-host-file-io.json)

## 2026-12-28 — Binary I/O startup for the Windows EM host (SC02)

At `4d3dc8462`, the Windows interpreter launcher selects binary CRT mode
for standard streams and subsequent file opens before entering the core.
The subprocess suite now builds its test child through that launcher.
Apple Silicon passed the byte, path, status and argument controls. A
Windows CRT shim checked startup order, missing stderr and refusal
when translation setup fails.
[Verification record](doc/audit/2026-12-28/windows-host-binary-io.json)

## 2026-12-28 — Native Win32 file removal and clock qualification (R-WIN32)

A single Windows job installed the checksummed rc.3 compiler SDK,
recompiled the four runtime objects and executed all 18 PE32 fixtures.
The `unlink` fixture and both optimization levels of the clock fixture
passed. The downloaded artifact matched GitHub's SHA-256 digest.
[Verification record](doc/audit/2026-12-28/win32-native-runtime.json)

## 2026-12-28 — Native adapter cancellation closes its pipes (SC02)

At `c9b5e1932`, the native Node adapter closes its local pipe ends when
stopping a run or capability query. It waits for the child to be reaped
and removes the work directory before accepting a new operation.
Simulated abort and deadline controls and a real child process passed
on Apple Silicon. Both retained SDK clock baselines still passed.
[Verification record](doc/audit/2026-12-28/native-runner-pipe-cleanup.json)

## 2026-12-28 — Win32 target UTC wall clock (R-WIN32)

At `525c22aef`, Win32 `gettimeofday` converts Kernel32 FILETIME to Unix
seconds and microseconds and reports overflow with `ERANGE`. The C
library's `time` returns and stores -1 when the clock read fails.
Mocked clock controls passed at the epoch, both signed seconds bounds
and beyond them. Both optimization levels of the new clock fixture
linked as PE32 and passed section and import checks. The staged SDK
passed the 18-image Win32 build suite and the EM44 reference checks.
[Verification record](doc/audit/2026-12-28/win32-clock.json)

## 2026-12-28 — Release-download clock qualification on Linux (SC02)

The published `dcb0fde6c` runner pair passed a fresh download and
checksum check in one Linux job. The extracted native runner passed the
EM22 and EM44 clock checks. The paired Node 22 profile check passed with
file limits enabled, and Chromium 151 passed both Wasm clock checks.
The downloaded receipts match the released interpreter and manifest.
[Verification record](doc/audit/2026-12-28/standalone-runner-release-check.json)

## 2026-12-28 — Win32 target file removal (R-WIN32)

At `c815a3f48`, Win32 `unlink` calls `DeleteFileA` and translates
common failures to ACK's `errno` values. The Win32 build suite checked
16 linked PE32 images. The removal fixture passed in EM44, and the PE32
import table contains both new Kernel32 calls. A mock verified valid
removal, argument checks and error translation. Native Windows
execution remains pending.
[Verification record](doc/audit/2026-12-28/win32-unlink.json)

## 2026-12-28 — Published Wasm runner clock checks in Chromium (SC02)

Chromium 151 on Apple Silicon passed the EM22 and EM44 fixed-clock checks
from the published `dcb0fde6c` Wasm ZIP. The archive and manifest matched
the release checksums.
[Verification record](doc/audit/2026-12-28/release-chromium-mac.json)

## 2026-12-28 — On-demand checks for published standalone runners (SC02)

At `f9c1e0170`, one manual Linux job downloads the released archives,
verifies them against the qualified checksum and runs the native and
Chromium clock checks. The workflow reuses the published binaries and
uploads three JSON receipts. The download step matched the six release
files and rejected an invalid revision and a wrong checksum before
extraction.
[First release check](https://github.com/CrispStrobe/ack/actions/runs/52262588852)

## 2026-12-28 — Published the standalone EM22 and EM44 runner pair (SC02)

The [source-addressed prerelease](https://github.com/CrispStrobe/ack/releases/tag/ack-em-runner-dcb0fde6cc1b08dd873a225af87e9e2d07e981f0)
contains the Linux x86-64 and Wasm runners built from `dcb0fde6c`.
All six published assets matched the qualified build, including the
archives, manifests and checksums. The downloaded Wasm ZIP passed the
EM22 and EM44 clock checks in Node.
[Publication record](doc/audit/2026-12-28/standalone-runner-publication.json)

## 2026-12-28 — Matched standalone runner packages (SC02)

The Colab CPU build packaged a Linux x86-64 runner and a standalone Wasm
runner from `dcb0fde6c`. The extracted archives passed the paired profile
test with Linux file limits enabled. Fixed-clock checks passed for EM22
and EM44 in native Node and Chromium 151. The Wasm packager reproduced
the archive and passed nine refusal cases. The retrieved archives matched
their manifests and checksums, and the retrieved Wasm archive passed
the clock check again in Node on Apple Silicon.
[Verification record](doc/audit/2026-12-28/standalone-runner-pair.json)

## 2026-12-28 — Source revision checks for downloaded runner pairs (SC02)

At `95cb8823c`, the paired runner test accepts a full expected Git
revision and checks both source records before executing a guest. The
matching rc.3 native and Wasm packages passed on Apple Silicon. A
mixed-revision pair, an abbreviated revision and a dirty Wasm source
record failed before execution. The unpinned comparison still accepts
independently verified packages from different revisions.
[Verification record](doc/audit/2026-12-28/runner-pair-source.json)

## 2026-12-28 — Fixed-clock qualification on Linux and Chromium (SC02)

At `dcb0fde6c`, the rebuilt Linux interpreter answered the versioned clock
query. The archived pre-clock SDK refused fixed time before guest startup,
and rc.3 passed through the legacy option probe. Both models recovered
in all three cases. The native replay matched the earlier clock, console,
source stops and file-storage results, and the file-limit negotiation
checks passed.

Chromium 151 passed clock discovery, startup refusal and recovery for
EM22 and EM44 with the current adapter and two prebuilt Wasm interpreters.
One interpreter supports fixed time and the other predates it.
[Verification record](doc/audit/2026-12-28/clock-linux-chromium.json)

## 2026-12-28 — Fixed-clock guest checks for both EM image models (SC02)

At `dcb0fde6c`, the shared clock control runs separate linked EM22 and EM44
images. Each run checks the model and exit status after a fixed-clock
request or verifies that an unsupported request starts no guest. Both
models also pass a plain run after the check. The archived native SDKs
and two Wasm fixtures passed in Node on Apple Silicon.
[Verification record](doc/audit/2026-12-28/clock-image-models.json)

## 2026-12-28 — Archived native clock baselines (SC02)

At `3faaee2ad`, the clock qualification command can test a single native
interpreter. The retained Apple Silicon SDK from before fixed-clock support
refused fixed time before guest startup and recovered with host time.
The published rc.3 SDK passed through the legacy option probe.
Both results cover EM22 and EM44. The current Linux build answered the
capability query. The two verified historical Linux SDK interpreters are
ready for the remaining comparison.
[Verification record](doc/audit/2026-12-28/native-clock-baselines.json)

## 2026-12-28 — Independent clock checks for prebuilt packages (SC02)

At `ccb310807`, the native and browser qualification tools share clock
controls. The Chromium command takes an extracted SDK and a linked fixture,
so it can run on a separate worker from the Linux interpreter build.
The paired package test also checks that a mismatched pin or profile
version prevents clock discovery before guest startup. Both refusals
passed on the prebuilt native and Wasm packages in Node on Apple Silicon.
[Verification record](doc/audit/2026-12-28/clock-verification.json)

## 2026-12-28 — Scope automatic CI to routine checks

At `d2da96412`, ordinary branch pushes retain compiler and Wasm checks
on their existing source paths. Documentation changes skip C/C++ CI.
The full target matrix and source-addressed Wasm packaging use explicit
qualification or release triggers. New matrix events replace earlier ones
for the same labelled PR. The release workflows retain their steps for
tags, rehearsals and requested artifacts. [Routing and queue audit](doc/audit/2026-12-28/ci-queue.json)

## 2026-12-28 — Fixed-clock capability discovery (SC02)

At `6ead1c0da`, the full EM adapters expose `probeClock(model)`. The Wasm
worker verifies the package and reads the interpreter's clock export.
Native `em_int --clock-capabilities` reports its protocol version and
maximum clock value. The native Node adapter also checks earlier builds
that accept `-T`. Both adapters reject a fixed-clock request before an
unsupported guest starts.

The [lightweight checks](doc/audit/2026-12-28/fixed-clock-probe.json)
used existing binaries, a published pre-clock Wasm interpreter and
fixtures for native query replies. Wrong-pin refusal, cancellation,
recovery, 60 admission checks and native C syntax passed on Apple Silicon.
Rebuilt Linux and Chromium checks remain in the plan.

## 2026-12-28 — Published EM22 and EM44 Pascal replay (SC02/SC06)

The Wasm prerelease at `1077fe444` passed the bundled replay test in
native Linux, Node and Chromium. Each model reached the same breakpoint
and step, read −7 and recovered after cancelling a pending read. The
downloaded ZIP and replay receipt matched the workflow artifact byte for
byte. Brickwright verified the release and its own Chromium debugger
before updating the pin. [Delivery record](doc/audit/2026-12-28/published-pascal-replay.json)

## 2026-12-28 — Full EM session capabilities and console recovery (SC02)

At `d677af9f4`, the native and Wasm adapters expose a versioned
`sessionCapabilities` descriptor for terminal I/O, deadlines, file transport
and interpreter-dependent clock support. The [Apple Silicon qualification](doc/audit/2026-12-28/em-session.json)
used one linked EM44 console image. The native harness timed out and
reaped the process while stdin remained open. The Node and Chromium
workers delivered the same readiness marker before timing out a spinning
guest. All three hosts returned exit 0 for byte 255 and exit 4 for EOF
in fresh runs. The Wasm tests used a local SDK and passed all 60 admission
checks in Node.

## 2026-12-27 — Pinned native and Wasm runner profiles (SC02)

At `b3100777e`, the [native Node adapter](doc/FULL-EM-RUNNER.md#pin-a-native-runner-in-node)
checks an optional pin for the internal `RUNNER.json`. The previous
adapter ran an EM22 guest with a deliberately incorrect pin. The updated
adapter refused it before startup. It checks the package host and uses
the same runtime, API, profile, image and model checks as the Wasm worker.

The [paired tests](doc/audit/2026-12-27/runner-profile.json) used the
Apple Silicon rc.3 interpreter, a Linux x86-64 build from a private CPU
worker and the Wasm runner derived from `dca0891d1`. Both models exited
7 and stopped at PC 1 with a one-instruction budget. All 12 native and
seven Wasm package refusals passed on both hosts. Each runner recovered
after its files were restored. Linux also returned the binary input file
with quotas enabled. Both hosts passed all 59 request checks. Replacing
the worker host module in a local Wasm copy reproduced the Mac results.

## 2026-12-27 — Linux file limits before guest startup (SC02)

At `575f7c10a`, [`em_int --file-limits`](doc/FULL-EM-RUNNER.md#use-guest-files-on-linux)
reports its protocol version and quotas when invoked alone. The native
Node runner checks the reply before writing the image or guest files.
A [regression](tests/external-em/native-file-limits.mjs) reproduced a
false `UNSUPPORTED_OPTION` on the previous adapter when a guest printed
the interpreter's bad-option message and exited 1. The updated adapter
preserved the message and exit status.

The [Linux x86-64 comparison](doc/audit/2026-12-27/file-limit-probe.json)
built three interpreters on a private offline Kaggle CPU worker. The
adapter refused `8a94908ae` before guest startup. Both the original
quota interface at `747b61045` and the new query matched the earlier
EM22 and EM44 replay, clock, console and file results. Incompatible
replies, timeout, cancellation and recovery passed. On macOS, requesting
Linux quotas still failed at construction.

## 2026-12-27 — Pascal replay in Chromium (SC02/SC06)

At `934c09df4`, the [browser comparison](doc/WASM.md#check-pascal-replay-in-chromium)
matched EM22 and EM44 image digests, stops and output across Chromium 151,
Node 26 and native Apple Silicon `em_int`. With the verified `dca0891d1`
SDK and the checkout helper, both models cancelled while paused and during
a step. Restart reached event 3 again and stepping reached event 4 on the
same line, advancing the program counter from 52 to 60.

The [two runs](doc/audit/2026-12-27/pascal-replay-browser.json) distinguish
the release from the local SDK. The release's own helper rejected an EM22
map and lacked EM44 session cancellation. The local package rejected stale
stops, cancelled an active parameter read and recovered the value −7 in
both models. Playwright served the assets from memory.

## 2026-12-27 — Linux replay and guest file limits (SC02)

At `d0e279524`, the [native Node runner](doc/FULL-EM-RUNNER.md#use-guest-files-on-linux)
can opt into Linux file limits. The [Linux x86-64 run](doc/audit/2026-12-27/linux-replay.json)
built `em_int` on a private offline Kaggle CPU worker. Native and Wasm
matched on EM22 and EM44 Pascal stops, parameters, stepping and cancellation.
The linked images, stops and EM44 fixed-clock results also matched the
[Apple Silicon replay](doc/audit/2026-12-27/native-replay.json). The macOS
rerun rejected the Linux option and reproduced the earlier session output.

In both Linux runners, an EM44 C program stopped on a 129th file, excess
growth, growth with an unlinked file still open and an attempt to
truncate the load image. All four fresh runs succeeded. Overwrites, truncation and closing
an unlinked file passed. These checks used Node and the local Wasm SDK.
They cover neither a published SDK nor browser execution.

## 2026-12-27 — Native Pascal replay sessions (SC02/SC06)

At `122d75dfc`, the [Node adapter](doc/FULL-EM-RUNNER.md#replay-pascal-with-a-native-interpreter)
runs trusted EM22 and EM44 images in a fresh native process for each
replay. On Apple Silicon, [both interpreters](doc/audit/2026-12-27/native-replay.json)
reached the first breakpoint after 110 instructions, read parameters
−7 and −9, stepped out and printed 323 twice. They rejected a cancelled
session and its stale stop, then recovered in a fresh session. The EM44
clock fixture matched at both fixed instants, including cancellation
during a local read.

A one-byte output limit initially rejected a silent native breakpoint.
The adapter now separates stop diagnostics from guest stderr. Binary
input, EOF, a spinning guest, cancellation, timeout, disposal and
temporary-directory cleanup passed locally. The Wasm request suite passed
59 checks. Deriving the standalone runner from the published `dca0891d1`
SDK reproduced its previous ZIP byte for byte. The session comparison
used the local SDK and previously rebuilt interpreters.

## 2026-12-27 — Pascal replay cancellation (SC02/SC06)

At `def65ee13`, the [Pascal helper](doc/WASM.md#replay-pascal-source-stops-with-a-build-bound-map)
can end a session at a source stop or during a live inspection. Cancelling
one operation leaves the session usable. Cancelling the session rejects
subsequent reads and steps with `ABORTED`. A new replay on the same runner
rejects stale stops and recovers the original frame.

The [local SDK checks](doc/audit/2026-12-27/pascal-cancel.json) used the
new helper with the previously built EM interpreters. EM22 and EM44 in
Node matched native images, steps and instruction boundaries. Chromium
loaded the EM44 clock fixture from loopback and matched Node's stops,
locals, parameters and output after cancellation. Both clock cases
matched native output. Native execution supplied the comparison for the
guest program. Session cancellation was exercised in JavaScript.

## 2026-12-27 — SDK paths in driver arguments (R-paths)

At `f22ae8560`, the driver protects the SDK root when expanding `{EM}`
and keeps each escape inside its conditional argument. On Apple Silicon
the [assembler trace and execution checks](doc/audit/2026-12-27/ackdir-paths.json)
showed four split paths before the fix. After rebuilding the two driver
files, EM22 and EM44 passed the eight expected arguments for each of five
SDK paths. All ten linked images matched their respective plain-path
baselines, printed the expected bytes and exited 42. Explicit `-lbasic`
lookup worked and `-lmissing` reported the full path without leaving an image.

The [driver optimization test](scripts/test-driver-optimization.py) now
uses SDK aliases with spaces and parentheses in its existing POSIX builds.
It failed before the fix and passed afterward, as did the language-selection
suite on the updated driver. The published Intel macOS rc.9 driver reproduced
the split under Rosetta. The [installation guide](doc/WORKFLOWS.md#use-an-extracted-sdk)
retains the workaround for it and the Apple Silicon rc.3 SDK.

## 2026-12-27 — Apple Silicon full EM runner (SC02, AUD-SDK)

At `cce240dcb`, the [native packager](doc/FULL-EM-RUNNER.md#produce-packages-from-an-sdk)
accepts a matching arm64 Mach-O interpreter on macOS. The original
[v0.1.0-rc.3 release](https://github.com/CrispStrobe/ack/releases/tag/v0.1.0-rc.3)
from `792d96093` passed the published checksum and source checks.
All 15 packaging controls passed on macOS 26.2, including refusal of a
foreign CPU and of the SDK driver substituted for the interpreter.

The [relocated SDK](doc/audit/2026-12-27/em-arm64-installed.json) and
[local standalone package](doc/audit/2026-12-27/em-arm64-standalone.json)
each passed eight EM22 and EM44 cases. Both printed the expected bytes,
exited 42, stopped after ten instructions, rejected image version 4 and
ran again. The EM44 console checks terminated spinning and blocked guests,
then verified binary input and EOF in fresh processes.

The standalone runner worked in a path containing spaces after removal
of the temporary SDK. With a space in the rc.3 SDK root, the driver split
the EM22 library arguments and linking failed. Moving the SDK to a
space-free path restored linking. This interpreter rejected
`--file-limits`. The standalone archive was derived locally and the
release assets are unchanged.

## 2026-12-27 — EM22 Pascal value parameters (PAS-04-args)

At `45a37ec03`, [Pascal replay](doc/WASM.md#replay-pascal-source-stops-with-a-build-bound-map)
reads Integer, Boolean and Char value parameters on EM22 and EM44.
The [recorded comparisons](doc/audit/2026-12-27/pascal-arguments.json)
used rebuilt native arm64 and Wasm interpreters with the rc.9 macOS
x86_64 compiler and the published `dca0891d1` compiler stages. Native
and Node agreed on the stop location and exact bytes. EM22 skipped the
two-byte static link in the nested call. Both programs printed 323 twice.

Indirect calls and wrong extents exposed no argument bytes. Misaligned
symbols and reads outside the declared area failed. Cancellation and
restart, source stepping and fixed-clock regression checks passed.
The new worker refused EM22 argument reads with the older interpreter
and retained EM44 support. The standalone packager reproduced the
previous release's runner from its original adapter and passed all nine
refusal checks. The public release was unchanged.

## 2026-12-27 — EM22 Pascal source debugging (PAS-04-next)

[Source replay](doc/WASM.md#replay-pascal-source-stops-with-a-build-bound-map)
at `81192dc2a` supports unoptimized EM22 Pascal. The public `dca0891d1`
helper refused this target with `UNSUPPORTED_DEBUG_BUILD`. The
[local replay](doc/audit/2026-12-27/pascal-debug-em22.json) used that
package's compiler and interpreter binaries with three updated JavaScript
modules. It ran under Node against the extracted macOS x86_64 rc.9 SDK
on Apple Silicon. The published package remains unchanged.

Both interpreters reached the included source at instruction 108 and
stopped on the budget at 107. Step into, over and out agreed. The frame
test read 258 and −7 from two-byte locals and printed 251. Cancellation
followed by restart restored uninitialized locals. The tests rejected
wrong targets, stale maps, invalid offsets and wrong-width types.
EM44 step and parameter regressions passed. The scalar tests covered
Boolean and Char on both models. Parameter inspection stays EM44-only.

## 2026-12-27 — Standalone Pascal CRC-16 on STC12 (PAS-03-I51)

The [qualification script](scripts/qualify-pascal-stc12.py) at `01de45027`
compared the published `dca0891d1` Wasm compiler with the extracted
macOS x86_64 rc.9 SDK under Rosetta. All [eight Intel HEX comparisons](doc/audit/2026-12-27/pascal-stc12.json)
passed. Native and Wasm builds of emu8051-stc matched on UART bytes
and cycles, including an edited input and `halt(7)`. The largest test
used 5,006 bytes of flash and 26 bytes of hardware stack.

The compiler refused the mixed C89 profile. Separate invocations with
a missing native runner, missing emulator assets and a wrong manifest
digest failed before compilation. The shared image decoder also passed
all 45 RAM boundary cases and five descriptor checks on the same SDK.
The [reproduction guide](doc/WASM.md#standalone-pascal-on-stc12)
covers the external STC12 emulator. Browser and physical board execution
remain outside this run.

## 2026-12-27 — Eater compiler released and installed in CrispWright (T-6502-Code)

[Run 52077247510](https://github.com/CrispStrobe/ack/actions/runs/52077247510)
published the [Wasm compiler at dca0891d1](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-dca0891d101e7bb0589fc38d6d3f12b7b28d75c5).
All 15 release assets matched the tested artifact. The release job
matched the native SDK on C cleanup and Pascal 48 at both optimization
levels and booted each ROM twice on Py65. A separate Linux build from
the same Git tree produced 16 ROMs matching the local reference.

[CrispWright #3053](https://github.com/CrispStrobe/crispwright/pull/3053)
merged as `6ee2777928` after eight selected checks passed. The importer
verified 168 files and both circuit manifests now reference the release.
The [replay report](doc/audit/2026-12-27/eater-release.json) records
the extracted and installed compiler comparison on cw-board `50cba17b`.
All five Node and Chromium builds matched native ROMs. Browser serial
output, RAM and cycles matched cw-board. The debugger paused after the
C exit handler printed. The release importer rejects a test-only runtime
even if its checksums match.

## 2026-12-27 — Eater ROM execution in the Wasm release job (T-6502-Code)

`4a3344c30` added [Eater execution](tests/wasm/eater65c02.mjs) to the
existing package job. The rc.9 archive passed the earlier checks and
failed the new one on the write to `$45E8`. The release check rejected
the marked test fixture. Running just the Eater tests on that fixture
matched the corrected native rc.9 SDK for C cleanup and Pascal 48 at
`-O0` and `-O1`. All eight Py65 boots passed. Sharing the adapter left
the previous eight-program, two-core replay unchanged.

## 2026-12-27 — Eater compiler comparison in Chromium (T-6502-Code)

`7922e7aed` added a [browser check](plat/eater65c02/tests/README.md#test-a-code-package-in-chromium)
for an installed or extracted compiler. Brickwright `c2aee9c399` still
reproduced the rc.9 C write to `$45E8` on both CPU cores. A local
[fixture](doc/audit/2026-12-27/eater-fixture.py) replaced the Eater
startup object in a copy of that package. Its two changed bytes matched
the object assembled from `ea10445d3`. The installed package and release
artifacts stayed unchanged.

The [report](doc/audit/2026-12-27/eater-code.json) records eight native
images across 32 cold and warm boots on cw-board and Py65. Node and
Chromium matched the corrected native rc.9 SDK byte for byte on both
C and Pascal edits and the C exit handler. Chromium
matched cw-board on all five cold boots, including serial output, RAM
and cycles. The cleanup image differed with an older rc.3 compiler.
The package check rejected an incorrect source revision. This run used
the unbundled Code modules and a test-only runtime override.

## 2026-12-27 — Eater stack cleanup, BASIC and CPU resets (T-6502)

`ea10445d3` corrects the reversed bytes of the six-byte argument size
in the [6502 C entry code](lang/cem/libcc.ansi/head_65.s). The previous
entry added 1,536 bytes to the software stack pointer, then wrote to
unmapped address `$45E8`. A serial check could pass before the damage
was visible. The new [exit handler](plat/eater65c02/tests/cleanup.c)
timed out on the original runtime and printed `cleanup ok` after the fix.
BASIC's startup signal probes now link and receive `SIG_ERR` and `EINVAL`.

The [two-core replay](plat/eater65c02/tests/README.md) used the macOS
arm64 rc.3 SDK with a rebuilt `c-ansi.o` and `signal.o` added to
`libsys.a`. It covered the 42 and 48 programs in C, Pascal and BASIC,
the cleanup and signal controls, and the full CrispLib Pascal CRC-16
test. All 36 boots on cw-board and Py65 agreed on serial bytes, final
RAM, heap end and stack spans. The [report](doc/audit/2026-12-27/eater-cores.json)
keeps each core's cycle counts. Both stopped before EOT on the short
budget. The 11 platform checks and two builds of all ten common C
programs at `-O1` also passed.

The offline Node handoff in Brickwright `c2aee9c399` produced matching
Pascal ROMs. Its packaged rc.9 C ROMs differed only in the two startup
operands. Both test adapters rejected the write to `$45E8`. This check
covered the package and media handoff without a browser or physical board.

## 2026-12-27 — Eater 65C02 C matrix (T-S1)

`e9e34a2ca` adds [repeatable ROM checks](tests/targets/README.md#eater-65c02)
to the target kit. The previous runner table skipped this target even with
the required tools installed. The macOS arm64 rc.3 SDK from `792d96093`
compiled and linked ten C fixtures for the 16-bit word and pointer model.
Each ran twice at default optimization and twice at `-O1` on cw-board
`5d4790288`. A separate local installation had a different machine source.
Its 40 runs agreed with the 40 pinned runs on all ten ROM hashes, serial
bytes, cycles, RAM writes and stack spans. The [report](doc/audit/2026-12-27/eater65c02.json)
records each distinct result once.

Changing `42` to `48` changed the ROM and serial bytes. Both programs
reached EOT after 60,955 cycles. Stopping `hello42` at 59 ms produced
the expected output without EOT and correctly failed. The recursion
fixture reached 131 bytes on the hardware stack and 378 bytes on the
software stack. These are observed write spans in the emulator. The
board protocol supplies no guest exit status. Physical hardware was
outside this run.

## 2026-12-27 — Linux/i386 ELF permissions (T-ELF)

`21bf320af` makes the [linux386 driver](plat/linux386/README) link TEXT
and ROM read/execute and DATA and BSS read/write. It requests a
non-executable stack. The new layout requires relinking. Other drivers
retain the previous converter default.

The converter passed 154 cases on macOS arm64 both normally and with
UndefinedBehaviorSanitizer. All 144 previous cases gave identical
results. For the [kernel checks](tests/linux386/README.md), a copy of
the rc.3 SDK from `792d96093` used the new converter and descriptor
with the original compiler and runtime libraries. This was a targeted
relink test without a full SDK rebuild.

On both Debian kernels under QEMU, the mapping check failed on the old
layout and passed after relinking. The signal handler returned on both
builds. Execute-disable was active on amd64
and unavailable on the non-PAE i386 kernel. All 24 Pascal/C runs matched
the [earlier transcripts](doc/audit/2026-12-27/pascal-c.json). On amd64
the 28 console runs covered all seven frontends. Each `-O0` and `-O1`
pair produced identical bytes, giving 14 distinct console images.
The [report](doc/audit/2026-12-27/linux386-elf.json) records mappings
and SHA-256 digests for the sources, converter, kernels and images.

## 2026-12-27 — Pascal and C calls on EM44 and Linux/i386 (EM06)

The [separate compilation example](tests/pascal-c/README.md) at
`5071bf4eb` uses Pascal startup and passes a fixed array to C. C calls
a Pascal module to update each element. The macOS arm64 rc.3 SDK from
`792d96093` built all three modules independently at both `-O0` and
`-O1` for both targets. Each missing provider failed the link with its
own symbol. The width check rejected EM22 at both optimization levels.

The full EM interpreter and a Debian i386 guest under QEMU agreed on
all six cases per build. All 24 runs matched exact output, empty stderr
and status, including bad version, count and delta. The two Linux builds
produced identical bytes. The two EM44 images differed. The
[receipt](doc/audit/2026-12-27/pascal-c.json) records the six shared
transcripts once. The guest kernel reported an executable stack. The
Linux ELF had one read/write/execute load segment and no `PT_GNU_STACK`.

## 2026-12-27 — DOS floating-point execution (DOS-x87)

`ae6c498d1` adds a [FreeDOS replay](tests/wasm/dos-x87/README.md)
for native ACK from `2df706b8a`. Two Linux x86-64 builds produced the
same ten files for the launcher, DPMI probe and eight child builds.
Each floating-point fixture generated identical bytes at `-O0` and
`-O1`, giving three distinct programs plus two assembly controls.

QEMU's Pentium model passed all ten boots. The Algol rectangle printed
`42`, the runtime reported 18 checks with zero failures and BASIC passed
the floating-point loop tests at both optimization levels. The guarded
cw-board 386 passed both child status controls and stopped all six
floating-point runs at the x87 guard after DPMI startup. Without CWSDPMI,
the QEMU loader control returned `ff 00` and the separate startup probe
prevented child launch. The [report](doc/audit/2026-12-27/dos-x87.json)
records input hashes and DOS output for each case.

## 2026-12-27 — SDK and source guides

The [first program](README.md#run-your-first-program) now works outside
a checkout. It printed `Hello from ACK` using the extracted macOS arm64
rc.3 SDK and staged macOS and Linux tools. The [workflow examples](doc/WORKFLOWS.md)
printed `ACK smoke ok` under EM44 and Linux/i386 QEMU, and `126` for
both Pascal and Modula-2. The Linux quick suite passed 125 cases with
13 skips. The [Wasm capability query](doc/WASM.md#start-with-a-compiler-package)
listed the installed package's targets and CP/M defaults in Node.

## 2026-12-26 — MINIX68K on Firefox and WebKit (MINIX-host)

Firefox 153.0 and WebKit 26.5 each compiled 28 cases with the published
`v0.1.0-rc.3` Wasm compiler from `792d96093`. All 56 images matched the
retained Linux binaries, including Fortran and software-float Algol 68 at
`-O0` and `-O1`. The [replay and receipt](doc/audit/2026-12-26/minix68k/README.md)
include the initial Firefox module loading failure and its path fix.

A Linux x86-64 runner built from the tagged source executed each browser's
28 images and repeated the four Algol 68 runs at a second load address.
All 64 executions produced exact stdout, empty stderr and zero guest exit.
This covers the bounded native application runner. The browser hosts
compiled the programs.

## 2026-12-26 — Full EM signed range checks (W64-1-capacity)

`4fbedb6ec` adds [eight-byte signed range checks](tests/wide-integers/README.md#full-em-signed-range-checks)
to the full interpreter. `RCK 8` consumes the descriptor pointer and
preserves the checked value, including after a returning range trap.
The default C frontends for EM22, EM24 and EM44 still compiled a
`long` control and rejected its `long long` counterpart without producing
an object at both default optimization and `-O6`.

On Linux x86-64 with GCC 13.3, the private Kaggle CPU run passed 228
images across EM22, EM24 and EM44 with plain, `em_opt` and `em_opt2`
assembly. A second interpreter built with fatal UBSan passed the same
images. Each run checked 2,160 wide operations and 414 range trap returns
in the main vector sets. Controls covered narrow values, incorrect bytes,
guard words, trap order, invalid widths, truncated descriptors, masking
and function-result invalidation. The interpreter from `b6922585b`
rejected all 27 wide vector images with the original width error.

The shared runner in `b7f555597` preserved all division and remainder
fixtures and oracles. All 354 division and 336 remainder images passed.
The quick suite passed with 63 EM44 and 62 EM22 target cases and 13
documented skips. This run covered native full EM execution only.

The interpreter SHA-256 was
`c5ae0458a4bf2c77a75dd2d863d7a921f5f095141b97143f9ef3bfa975b7bd51`.
The SHA-256 of the 228 lowercase image hashes in report order, each
followed by LF, was
`fe0524f2d8d1fe42843232a8734359c97145f605c1f625d0ef51d0d3e33a5954`.

## 2026-12-26 — Linux ARM integer stdio (W64-1-stdio)

`e5103e8d3` makes the floating-point formatter respect
`ACKCONF_WANT_STDIO_LONG_LONG=0`. With that setting, `x%lln` now
prints `xln` and leaves the destination untouched. The formatter from
`f1e8218c4` failed this check with exit 11 on Linux ARM at both default
optimization and `-O6`, and on the Linux x86-64 host.

The [C coverage inventory and reproduction steps](tests/inttypes/README.md)
cover the installed library and all four combinations of floating-point
and long-long stdio. Under QEMU ARM 7.2.22, all ten builds passed.
Six ran 28 inputs each, including signed minimum, unsigned maximum and
neighbors of 2^53. Python verified all 168 decimal and hexadecimal
round trips. The guest also checked malformed input and character counts.
Four builds checked disabled long-long conversions.

At each optimization level the existing ARM runs passed 1,324 scanner
and 291 formatter field checks, plus `printf-ll` and `inttypes/scanf`.
The native LP64 scanner and formatter suites passed with GCC 13.3,
ASan and UBSan on the private Kaggle CPU runner.

The staged Linux ARM `libc.a` SHA-256 was
`9183b755830d8efaf8e1d9e05f12eff7fc4f2bad546b0e2533b9be9b59fd9603`.
The SHA-256 of the ten lowercase image hashes in driver order, each
followed by LF, was
`f3acf2fa5db5c9b5ae2223f6644f5e16869ed3c892a9cab7cedb894846868bf4`.

## 2026-12-26 — Exact EM file records (W64-1-transport)

`9baa3530d` adds [typed decimal records](doc/WASM.md#exact-64-bit-integers-in-guest-files)
to the Wasm EM adapter. The file layout stays at eight little-endian bytes
per value. The caller supplies signedness and the expected record count.
The file checks cover numeric JSON, malformed strings, range errors,
rounded values, short and extra data, and stale output on runner reuse.

On macOS arm64, staged native ACK tools passed 27 file cases across
EM22, EM24 and EM44 with plain, `em_opt` and `em_opt2` images, plus
a clean exit and a deliberate trap. Node 26.4.0 and shared Chromium
151.0.7922.34 each passed 20 executions, nine explicit EM24 refusals
and seven controls. Each host checked 84 output records against Python
integers. Both rejected a deliberately rounded 2^53+1 result.

This local integration used the new adapter with the rc.3 interpreter
from `792d96093bec11f3f653daad558c48d932a9a160`, Wasm SHA-256
`42ab1e04720bd1d054866600b9099fd173530a550d257c234392a8253cb2b8c0`.
Release qualification remains separate. All 14 Wasm contract steps and
the TypeScript 5.9.3 declaration check passed. The standalone packager
preserved the previous adapter from both rc.3 SDK ZIPs and passed nine
refusal controls per archive.

## 2026-12-26 — Archive compatibility (ARCH-185)

The [reader inventory and decision](doc/ARCHIVE-COMPATIBILITY.md)
retains the 26-byte header. The manuals now explain the 14-byte
basename limit, update comparisons and automatic symbol indexing.

On macOS arm64, the installed `aal` passed 30 archive controls, including
a pre-1970 date, post-2038 clamping, owner bytes 128 and 255 and two
objects sharing a 14-byte prefix. `anm` listed both exported symbols.
A single name lookup selected the first member. Deliberately changing
an index offset, dropping a listing and printing signed IDs failed
exactly the three new controls. No archive encoding changed.

## 2026-12-26 — Differential replay, indirect stores and Fortran I/O (Q-2–Q-4)

The random C runner records a one-case replay command per failure. The
`--generator` filter rejects unsupported targets. A simulated wrong output
replayed one generator, target and level, including a flag containing a
space, and left the original report and source intact.

The NCG verifier checks unconditional kill sets against cached tokens
before allocating registers for the next instructions. This covers the
ARM `address` and PowerPC `MEMORY` sets used by indirect word stores.
Controls cover a stale load, a valid unrelated load, register frames,
condition codes and a set crossing the first 16-bit word.

The Fortran frontend now declares and defines `startioctl`, `ioclause`,
`endioctl` and `doio` with typed arguments and void returns. Apple Clang
17 on macOS arm64 counted 4,147 warnings across the same 27 handwritten
translation units, down from 4,158. The separate grammar check counted
70 implicit calls, down from 103. Removing the `startioctl` declaration
raised that count to 71 and failed the check.

The private Linux x86-64 CPU run used GCC 13.3 and source tree
`3ce503f6191f1abbf5d750ef0e2adfcc56faa58e` based on `df5e95b3f`. The grammar
warning gate and replay command were tested separately on macOS.
The quick run passed 63 EM44 and 62 EM22 cases with 13 documented
skips. All 36 Fortran runtime checks passed, including formatted and
list-directed input at both optimization levels on EM44 and EM22.

At `-O3`, `aliases.c` produced identical assembly with verification
enabled and disabled on each of Linux ARM and PowerPC. Suppressing
unconditional invalidation in a separate build triggered stale-token
errors for both `aliases` and `stale` on both targets. With normal
invalidation, QEMU passed those cases and `overlap` at two levels on
Linux ARM, PowerPC, i386, m68k and MIPS. Seeds 4–9 on those targets
matched GCC in 540 comparisons at levels 0 through 4 with all references
usable. No failing seed was available for Q-2.

SHA-256 digests of the unmodified builds and assembly follow.

```text
917b774e6417ad209f150e38c6753508aba8a91e5a471f6ff1eac51df4909e21  linuxarm/ncg
5c03aa2c789ccc26349ceda555985b1f13d6a6a53a48f2b4551f66caea419060  linuxppc/ncg
f6be67b1db1293e7538288412c97a8d5ca2de570980fa056957a172e532da849  f2c
ebf7d2a012486b23a359ad6996521d62e21156c6c30c2104750253243e5aca60  em_int
6e0e2f5974570c0fe87ad295fcbea46acf15922ffc30c6a630fee608560fef0f  linuxarm/aliases.s
de9d4676b90be7346ecd7c479085e66d9d90dac391ae62a43b1b165a9f4d11ce  linuxppc/aliases.s
```

## 2026-12-26 — Compiler checks and incremental builds (Q-1)

Based on `df5e95b3f`. The target kit checks guest termination, the PC86
halt marker, DOS launcher status and empty selections. Five negative
controls failed on the original runners and passed with the changes.
A real EM44 copy of `hello42.c` that returned 7 had previously passed.

Build configuration uses explicit Make variables and hashes the contents
of build definitions. The regression changes a file without changing its
length or timestamp, varies a synthetic environment variable and checks
both dry and ordinary Ninja invocations. The EM quick build skips Algol
and stages the Occam headers needed by the driver test. Full bootstrap
commands accept `ACK_A68_STEP_TIMEOUT`.

The NCG verifier compares physical register membership with the overlap
bitmap and invalidation list. The random C runner covers levels 0 through
4, records coverage and differing bytes, and tries bounded reduction on
the first wrong output. The PR job shares local suites and selects build
targets. The weekly budget changed from 400 seeds at three levels to
240 at five.

On macOS arm64, Apple Clang 17 reported 5,123 warnings before and 4,158
after for the same 27 hand-written f2c translation units, counting shared
header diagnostics per inclusion. Implicit function declaration warnings
fell from 584 to 161. A deliberate undeclared call failed the stricter
diagnostics check. All 13 Wasm contract steps passed, including the
process control that now avoids a redundant signal after pipe EOF.

Private CPU checks on Linux x86-64 used GCC and QEMU user emulators.
The clean quick build ran 63 EM44 and 62 EM22 cases with 13 documented
skips. All 36 Fortran EM checks passed. The `aliases`, `stale` and
`overlap` cases passed at two optimization levels on Linux i386, ARM,
MIPS, PowerPC and m68k. Across those targets, seeds 1–3 gave 270 matches
at five levels with no unusable references. The focused run also built
the Cortex-M and AVR targets and passed the MC6800 link checks. These
checks did not exercise physical boards or the hosted GitHub workflow.

## Earlier checkpoints transferred from PLAN.md

Antigravity reported the following results on `improve/post-519-hardening`
based on `cf4c990dd`.

- HP-6 covered host widths, bounds, allocation failures, bitfield signs and
  `strict()` warnings in `modules/src/{em_code,read_em,em_mes}` and
  `util/{ack,opt,led}`. Checks included GCC ASan/UBSan and Clang with
  `-Werror`, `test-host-{widths,symbols,images}.py` and ASan checks of
  `em_encode` and `em_decode`.
- P1-9 covered `signal` and `raise` in `mach/arm/tests/signals.c` and NaN
  ordering in `tests/plat/nan-order/nan-order,c,.c` on Linux i386, m68k,
  ARM and MIPS at `-O0`, `-O4` and `-O6`. The negative-zero fix in
  `ext_comp.c` for `strtod` and `sscanf` added `tests/cuf64/strtod-negzero.c`
  to `scripts/check-c-runtime.sh`.

The experimental ATmega328P integer C platform entered default builds and
releases in rc.6. An extracted SDK passed avr8js and simavr tests, and
generated C cases matched avr-gcc. See [AVR notes](NOTES-AVR.md), sections
17–23.

## 2026-12-23 — Random C programs and ATmega328P in releases

`scripts/test-random-c.py` compares ACK with GCC on random C programs: the
32-bit Linux targets with `gcc -m32`, and the ATmega328P with `avr-gcc` in
avr8js. Every push runs a fixed set of 40, and a weekly job runs 400 new ones.
Programs of this kind had found six code generation errors that the other
tests missed.

A `switch` on a `long` now compiles for AVR. The ATmega328P platform is part of
the default build and of releases, marked experimental, and the hosted target
matrix installs simavr for its second check. The platform was missing from the
Wasm catalog since #500, which would have stopped the Wasm build. The pull
request check now covers that.

## 2026-12-22 — Smaller AVR code

AVR `mcg` now optimises a whole module before it writes the instructions.
The 102 CrispLib images went from 2,724,962 to 833,200 bytes in total. All of
them fit the ATmega328P; 21 did not. The SDK's `console.c` went from 17,227 to
6,179 bytes and needs 28% fewer cycles.

The work found two older errors. The shift of a long took its count as four
bytes instead of two, and a `switch` in unreachable code did not assemble.
The simulated circuits have not been replayed with the new images.
[AVR notes](NOTES-AVR.md) section 23 has the details.

## 2026-12-22 — Installed ATmega328P C platform

`make plat/atmega328p/+all` installs an integer C platform: startup, `libsys`,
`libem`, `libend` and a libc of 79 members with console output only. The
default build leaves it out. `tests/atmega328p/run-sdk.sh` packs the SDK,
extracts it in a new directory and compiles three programs there. They print
the exact UART text and exit with the right status in avr8js, and in simavr
when run by hand. `atmega328p-sdk` is a new target matrix row.

The test found two errors in `longjmp` on AVR. It left SP one byte too high,
and it jumped to a byte address where `ijmp` takes a word address. The old
setjmp test returned 42 only because the wrong address happened to work.

`mcg` also leaves out switch descriptors that nothing reads. Mean static SRAM
of 90 CrispLib images fell from 367 to 271 bytes. It was 200 before constants
moved to SRAM. The motor, I²C, SPI and GPIO images passed on simulated Uno and
Nano circuits. Three BASIC images did so only with an older CrispLib, because
CrispLib `f25dda7` makes them larger than the flash.
[AVR notes](NOTES-AVR.md) sections 21 and 22 have the details.

## 2026-12-22 — AVR prefix for C names

AVR `mcg` now puts `_` in front of C names, as the Thumb, MIPS and PowerPC
backends do. C functions named `add`, `swap` or `push` were instructions to
the assembler and did not assemble. `mach/avr/tests/names.c` returns 42 in
avr8js, and in simavr when run by hand. All 152 EM22 libc modules that `mcg`
compiles now assemble.

Assembly files that share names with C must use the prefix. CrispLib needs
[this patch](doc/audit/2026-12-22/crisplib-avr-prefix.patch), made against
`f25dda7`. With it, all 51 CrispLib AVR examples build, and the 102 images
match those from before the rename apart from embedded source paths. The patch
has not been applied to CrispLib. [AVR notes](NOTES-AVR.md) section 20 lists
the edits.

## 2026-12-22 — AVR cross-module offsets and long negation

AVR code can now use a constant offset into an object from another module,
such as `x[1]`, and can negate a `long`. Neither assembled before. The new
two-module test in `mach/avr/tests/run.sh` returns 42 in avr8js, and in simavr
when run by hand. Removing the address carry makes it return 7. Of the 152
EM22 libc modules that `mcg` compiles, 151 now assemble, up from 141. The last
one, `sleep.c`, fails because its name is an AVR instruction.
[AVR notes](NOTES-AVR.md) section 19 has the details.

## 2026-12-22 — AVR string literals in data space

AVR `mcg` now puts constants in `.data`, and the boot code copies them to
SRAM. `plat/atmega328p/rom-literal.c` returned 2 with the old code generator.
It now prints `ROM\n` and returns 42 in avr8js and simavr, and the driver
probe runs it. simavr was run by hand because `libelf.pc` is missing on the
host. The other `mcg` backends do not set the option. Thumb output was
identical for all 181 EM22 libc modules.

Constants now use SRAM. The L293D Pascal image went from 54 to 174 bytes of
static SRAM and the BASIC image from 60 to 124. Both still build with CrispLib
`25438d1`, but the Brickwright motor replay was not repeated.
[AVR notes](NOTES-AVR.md) section 18 has the details.

## 2026-12-22 — AVR SDK boundary audit on Linux

The audit replayed ACK #498 and #499 together at main `e45a97f74`, tree
`a23db144a`, with tools built from that revision on Ubuntu 24.04 x86-64.
The `atmega328p` and `atmega328p-driver-probe` rows passed in avr8js 0.21.1.
The driver image was 382 bytes, printed exactly `AVR\n` and returned 42.
The helper image was 2870 bytes and returned 42.

Both rows skipped their simavr check because `libelf.pc` was missing, and
the matrix reported a plain PASS. The hosted matrix does not install simavr,
so its AVR rows skip the same check. The harnesses were built by hand against
the installed simavr 1.6 and `libelf.so.1`. They returned 42 for the same
two images. The driver harness also refused a wrong exit, UART line and
terminal address.

Storing zero in place of each `.data` byte during startup made the probe
return 1. Reading the wrong argument byte in `avr_putc` sent four NUL bytes.
The probe rejected both images for those reasons.

`scripts/target-matrix.py` now repeats the checks a passing suite skipped,
in the summary and in `skipped_checks` in the receipt. It also counts exit 77
as SKIP. It previously reported that status as FAIL, although the AVR, Thumb
and RP2040 suites use it for missing tools. `scripts/test-target-matrix.py`
fails on the old runner and passes on the new one.

The SDK trace found that string literals are read from the wrong address
space. [AVR notes](NOTES-AVR.md) section 17 has the commands, the trace and
the first T-AVR slice.

## 2026-12-22 — AVR driver probe and direct helper ABI tests

[ACK #498](https://github.com/CrispStrobe/ack/pull/498) merged at
`9dc9a78d0`. One opt-in driver command compiled and linked the 382-byte
ATmega328P Intel HEX image. avr8js and simavr both returned 42 and
emitted exactly `AVR\n`. The two replays prime SRAM before startup and
allow pending UART output to drain. The boot image used by the earlier
startup probe remained byte-identical. Pascal and BASIC console and
frontend checks passed. Wrong terminal, status, UART, malformed HEX and
broken BSS-clear controls failed as expected. The
[push CI](https://github.com/CrispStrobe/ack/actions/runs/50980717095)
and [hosted matrix](https://github.com/CrispStrobe/ack/actions/runs/50980750074)
passed on `cbfa86de4`.

[ACK #499](https://github.com/CrispStrobe/ack/pull/499) merged at
`dde249757`. Its 22 generated assembly cases check the signed and
unsigned 32-bit divide and remainder helper ABI with zero divisors and
signed minimum divided by minus one. Both emulators returned 42 on the
2870-byte image and reported case failure 257 and stack failure 513 on
deliberate mutations. The AVR assembler, relocation and runtime suites
passed locally. The
[push CI](https://github.com/CrispStrobe/ack/actions/runs/50986362834)
and [hosted matrix](https://github.com/CrispStrobe/ack/actions/runs/50986372091)
passed on `99d26d3d8`. [AVR notes](NOTES-AVR.md) preserve the fixture details.

## 2026-12-21 — rc.3 SDK and CrispWright provider handoff

The [release workflow](https://github.com/CrispStrobe/ack/actions/runs/50660678422)
published [v0.1.0-rc.3](https://github.com/CrispStrobe/ack/releases/tag/v0.1.0-rc.3)
from `792d96093`. All 20 assets matched the published sizes and SHA-256
inventory. The [release-time replay](doc/audit/2026-12-20/minix68k-rc3.json)
passed 28 MINIX68K software-float cases each on native ACK, Node and
Chromium, including Fortran and Algol at both optimization levels. The
[packaged Linux replay](https://github.com/CrispStrobe/ack/actions/runs/50778677217)
used the downloaded compiler and a tag-built runner, passed all 28
executions and matched the retained image hashes.

CrispWright replayed the EM44 checksum with the installed `2c25cc73`
pin and the published rc.3 Wasm archive. The C89 provider printed 10673
before editing and 14736 after saving and reopening the SB3 in Chromium.
[CrispWright #2936](https://github.com/CrispStrobe/crispwright/pull/2936)
restored byte identity with the sb3-creator pin. The EM22 Code route
[#2934](https://github.com/CrispStrobe/crispwright/pull/2934) and CP/M
console route [#2935](https://github.com/CrispStrobe/crispwright/pull/2935)
landed at `8a518158f` and `21836678c`. Both matched the extracted native
compiler and passed the SB3 replay and missing-runner refusal. CP/M now
uses a distinct Code matrix ID from the Z80 simulator. The revised head
passed 1,223 source tests, 11 toolbar tests and live Chromium replay.
[Production CI](https://github.com/CrispStrobe/crispwright/actions/runs/50806274158/job/156825334091)
passed the live language matrix on `189933c427`. The released rc.3 Wasm
and extracted Apple Silicon SDK also passed the Pascal debug and transport
suites for source binding, line stops, value limits and recovery.

## 2026-12-21 — AVR compiler and 32-bit runtime increments

[#485](https://github.com/CrispStrobe/ack/pull/485) merged at
`e2e46bf73`. The AVR C runtime sweep code-generated 152 of 181 EM22
objects. The remaining 29 failures involved float/double. The assembler
and relocation checks passed. ACK and avr-gcc skeleton images both
returned 42 in avr8js, and the linked 32-bit add/subtract/AND/OR/XOR and
328P startup/UART probes passed. [#488](https://github.com/CrispStrobe/ack/pull/488)
added the `.bls4` block-move helper and resolved the setjmp/longjmp link
failure. The fixture returned 42 in 305 instructions.
[#489](https://github.com/CrispStrobe/ack/pull/489) added 32-bit division
and remainder at `22c1212c1`. Its linked C regression and 520 direct
helper comparisons passed in avr8js and simavr.
[Push CI](https://github.com/CrispStrobe/ack/actions/runs/50779080742)
passed. The independent simavr runner landed in
[#490](https://github.com/CrispStrobe/ack/pull/490) at `fb3ec516b`.

## 2026-12-21 — Turbo51 driver, flush and output bookkeeping

The rc.3 replay covered 63 applicable fixtures across five parts. The
original STC12 HelloWorld used 1,157 bytes and 7,808 cycles.
[#491](https://github.com/CrispStrobe/ack/pull/491) tail-called the trap
and flush entries and reached 1,138 bytes and 7,616 cycles.
[#492](https://github.com/CrispStrobe/ack/pull/492) rejected file records
overlapping the 8051 SFR window. Its local gate covered 68 emulated runs,
ten refusals and 54 EM44 Pascal extension tests.
[#493](https://github.com/CrispStrobe/ack/pull/493) returned from the lean
Pascal main through i51 startup and reached 1,120 bytes and 7,552 cycles.
Normal completion, explicit Halt and unit finalization passed on five parts.
[#494](https://github.com/CrispStrobe/ack/pull/494) split the DPTR call
from the stack-pop path.

[#495](https://github.com/CrispStrobe/ack/pull/495) fixed Pascal-only file
callbacks with a compact flush. It passed 82 language cells, 88 Turbo51
checks and 18 UART cases. [#496](https://github.com/CrispStrobe/ack/pull/496)
used the independent DPTR call for the driver-only flush, reaching
1,052 bytes and 6,464 cycles on STC12. [#497](https://github.com/CrispStrobe/ack/pull/497)
compacted buffer advancement and reached 978 bytes and 5,120 cycles.
All five parts kept byte-identical UART. The final change passed 88
Turbo51 checks, 82 language cells and 28 exact Pascal UART cases.
[Exact push CI](https://github.com/CrispStrobe/ack/actions/runs/50899700295)
passed.

The separate guarded short-writer experiments measured as low as 598
bytes and 2,432 cycles before callback and file-buffer state controls.
The version that refreshed the callback and maintained the byte visible
via `Port^` used 618 bytes and 3,200 cycles. Unguarded XDATA assumptions
bypassed the SFR-window trap and read the wrong string bytes on STC89
and STC15W. These were local prototype measurements, separate from the
merged compiler route.

## 2026-12-21 — LabWired classic ESP32 throughput

[LabWired #323](https://github.com/CrispStrobe/labwired-core/pull/323)
merged at `390f0529f`. Coalescing the trailing rotated batch reduced
three workloads from 2.30 to about 1.58 host instructions per guest step
at fixed batch width. The event-scheduler suite passed 6,954 tests.
Stepped CPU state, stack data and cycles matched at five replay budgets
through 1,200,000 guest instructions. [Linux Core Perf](https://github.com/CrispStrobe/labwired-core/actions/runs/50779356219)
passed on `ccdc7346d`.

## 2026-12-20 — Driver widths, Cortex-M and archive follow-ups

Driver priorities, optimizer levels and numeric options retained their
full widths through [#476](https://github.com/CrispStrobe/ack/pull/476),
[#477](https://github.com/CrispStrobe/ack/pull/477) and
[#478](https://github.com/CrispStrobe/ack/pull/478). Native macOS and
wasm32 checked out-of-range values. EM44 exercised priority 65536,
summed `INT_MAX` priorities and the 65536 optimizer threshold.
Native optimizer tests also passed with UBSan.

[#470](https://github.com/CrispStrobe/ack/pull/470) integrated micro:bit v1
and STM32F1, following STM32F4 in [#465](https://github.com/CrispStrobe/ack/pull/465).
[#474](https://github.com/CrispStrobe/ack/pull/474) aligned Thumb objects
for literal pools. The two-module image matched GNU and returned 42 in
QEMU. [#475](https://github.com/CrispStrobe/ack/pull/475) added six
QEMU/LabWired comparisons across three boards with JIT on and off.
[Integration audit](doc/audit/2026-12-20/cortex-m-integration.md).

The archive work fixed `aal -u` comparison in [#467](https://github.com/CrispStrobe/ack/pull/467),
clamped dates while preserving valid legacy negatives in
[#468](https://github.com/CrispStrobe/ack/pull/468), and preserved the
original archive on replacement-source failure in
[#469](https://github.com/CrispStrobe/ack/pull/469). The latter also
enabled printing multiple members. The respective integration tests
covered 22, 25 and 27 archive controls. Date bounds also passed 84
compact-library cases. STM32F4 QEMU passed after the archive changes.
[#464](https://github.com/CrispStrobe/ack/pull/464) was superseded.
[#471](https://github.com/CrispStrobe/ack/pull/471) fixed binary mode in
the archive position test and [#466](https://github.com/CrispStrobe/ack/pull/466)
restored the release-note link test.

## 2026-12-19 — rc.2 backfills and targeted fixes

The [rc.2 release](https://github.com/CrispStrobe/ack/releases/tag/v0.1.0-rc.2)
initially published Linux x86-64 from `bd024dd3`. The extracted SDK
built and ran the e6800 sample and replayed the same EM44 image as the
standalone runner with exact output and status.
[Linux publication receipt](doc/audit/2026-12-19/rc2-linux-publication.json).
Later Windows, both macOS SDKs and two Wasm packages brought the
[verified set to 25 assets](doc/audit/2026-12-19/rc2-host-backfill.json).
Both macOS extracts passed EM22 and EM44 (Intel under Rosetta). The
released Windows installer installed, compiled and ran the exit-42
fixture and removed files. [#463](https://github.com/CrispStrobe/ack/pull/463)
fixed the discovered backslash `ACKDIR` and uninstall registry issues
for later source. Both Wasm bundles matched Node in Chromium and the
general bundle passed a cold offline restart.

MC6800 follow-ups [#459](https://github.com/CrispStrobe/ack/pull/459)
and the existing [#450 port](https://github.com/CrispStrobe/ack/pull/450)
closed issues #333 and #332. The Linux termios response to #127 was
already implemented at `84ef80047`. C function pointer offsets and
Pascal runtime names landed in [#460](https://github.com/CrispStrobe/ack/pull/460)
and [#461](https://github.com/CrispStrobe/ack/pull/461).
[#462](https://github.com/CrispStrobe/ack/pull/462) corrected tool manuals
for #190/#201. Build prerequisites already covered #339.

## 2026-12-20 — STM32F4 Renode oracle

The optional runner compares the same ACK STM32F4 image on Renode
1.17.1 and QEMU 11.0.2. The Apple Silicon replay verified initialized
data, cleared BSS, exact console bytes and semihosting guest exit 42.
The runner also rejected a fixture exiting 41 and worked from a
temporary path containing spaces. The four-board QEMU matrix and all
six pinned LabWired comparisons passed.

[Renode runner and setup](doc/WORKFLOWS.md#compare-stm32f4-firmware-in-qemu-and-renode).

## 2026-12-20 — Current target and emulator documentation

[STM32F2 #473](https://github.com/CrispStrobe/ack/pull/473) merged after a
local replay on the proposed merge tree. The QEMU matrix passed on
STM32F1, STM32F2, STM32F4 and micro:bit v1. The Cortex-M differential
passed all six combinations on LabWired `eb76403a` with cw-board
`5d479028`. The Eater 65C02 and rp2040js matrix rows passed with the
workflow's cw-board pin. The C, Pascal and Modula-2 quick-start examples
produced their documented output.

The Apple Silicon console target is an opt-in preview on main after
[#265](https://github.com/CrispStrobe/ack/pull/265). A fresh local
macOS replay checked a signed pointer above 4 GiB and the relocated
default and optimized console suites. Earlier hosted runs retain their
original Linux and Apple Silicon source boundaries.

The AVR candidate [#485](https://github.com/CrispStrobe/ack/pull/485)
at `9c86e5469` passed a live check for the new long-arithmetic helpers.
It remained unmerged during the review. A separately linked
setjmp/longjmp program required the missing `.bls4` helper.

[Target and emulator support](doc/TARGET-SUPPORT.md) ·
[Build and runner recipes](doc/WORKFLOWS.md)

## 2026-12-20 — Shared object writer reports open and close failures

The object writer now releases partially opened streams and reports
buffered close failures. The previous writer ignored close errors.
Apple Silicon and Node wasm32 with UBSan passed the failure injection
and reopen checks, 118 byte-exact linker cases, 18 refusals, and the
stripping suite. Native archive checks passed. The staged AVR assembler
and linker reported missing output directories, and the unchanged
AVR image returned 42. Four staged STC12 fixtures passed.

[Shared writer streams](doc/HOST-WIDTHS.md#shared-writer-streams).

## 2026-12-20 — Shared object reader checks seeks

A failed seek in the shared object reader invokes the error callback
before reading or advancing the part cursor. The predecessor decoded
bytes from the previous stream location. Native Apple Silicon and Node
wasm32 UBSan passed five injected seek-and-retry cases, the host symbol
suite, and 118 exact linker comparisons with 18 refusals. The staged
tools also passed the EM22 and EM44 optimizer suites and four STC12
archive fixtures. The AVR image remained byte-identical and returned 42.

[Shared reader positioning](doc/HOST-WIDTHS.md#shared-reader-positioning).

## 2026-12-20 — Object stripping reports copy and input failures

`astrip` now keeps an earlier input failure in the exit status and
checks the staging flush, rewind, and final output close. Apple Silicon
and Node wasm32 with UBSan passed a byte comparison and six error cases.
The staged macOS tool stripped two linked AVR objects in a mixed
invocation with a missing file. The converted HEX remained identical
and returned 42 in avr8js.

[Object stripping](doc/HOST-WIDTHS.md#object-stripping).

## 2026-12-20 — AVR HEX preserves existing output on short input

`aihexlod` now reads every emitted flash section before writing any
HEX records. The predecessor deleted an existing HEX file when the
second flash section was truncated. The 50-case oracle passed on
Apple Silicon and Node wasm32 with UBSan, and on the staged macOS
utility. An ACK-linked AVR image matched GNU's HEX records and returned
42 in avr8js 0.21.0. Truncating that object preserved its existing HEX
file and produced no stdout.

[AVR flash conversion](doc/HOST-WIDTHS.md#avr-flash-conversion).

## 2026-12-20 — Symbol display reports a failed object rewind

When `anm` cannot rewind a plain object after probing its magic, it
reports the file, processes subsequent inputs, and exits with failure.
The predecessor silently skipped the object and returned success.
Apple Silicon and Node wasm32 UBSan runs passed the host symbol and
linker suites. The staged macOS tool diagnosed an actual named pipe
and printed the next object's full symbol table. Four STC12 archive and
garbage-collection fixtures also passed using the staged tool.

[Host symbol and archive checks](doc/HOST-WIDTHS.md#from-symbol-offsets-to-host-pointers).

## 2026-12-20 — Linker input seek checks

The classic linker and i51 overlay pass now diagnose failed object
rewinds and archive seeks before reading again. The predecessor
reported a generic read error during a failed rewind. The host linker
suite passed 118 byte comparisons and 18 refusals on Apple Silicon with
UBSan and in Node wasm32. Six refusals inject a failed seek across the
in-memory, file-backed, and i51 overlay routes. The installed EM22 and
EM44 optimizer suites passed. Four STC12 archive and garbage-collection
fixtures linked and ran in emu8051-stc at `df59238d`.

[Linker input positioning](doc/HOST-WIDTHS.md#linker-input-positioning).

## 2026-12-15 — Qualification follow-ups later integrated

The EM22 and CP/M Pascal packages landed in
[#394](https://github.com/CrispStrobe/ack/pull/394) and
[#399](https://github.com/CrispStrobe/ack/pull/399). The original
artifacts and cold offline execution are bound in the
[Pascal package audit](doc/audit/2026-12-15/pascal-updated-packages.json).
The [published Wasm release](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-9f1cefae05848c424b7c24f94786d15487ec9ae2)
carried seven execution receipts per profile. Source/image bound debug
control landed in [#391](https://github.com/CrispStrobe/ack/pull/391)
and bounded frame inspection in [#400](https://github.com/CrispStrobe/ack/pull/400).
The later #417–#430 slices added frame, symbol, scalar, parameter, clock
and packaged-transport coverage.

[#392](https://github.com/CrispStrobe/ack/pull/392) validates destinations
before host input, and [#397](https://github.com/CrispStrobe/ack/pull/397)
added the runner package contract and blocked-read restart controls.
Linux/wasm linked header validation landed in
[#398](https://github.com/CrispStrobe/ack/pull/398), and LLgen position and
close checks landed in [#393](https://github.com/CrispStrobe/ack/pull/393).
Binary-file exact64 transport landed in
[#434](https://github.com/CrispStrobe/ack/pull/434). The
[#395 base-68000 soft-float profile](https://github.com/CrispStrobe/ack/pull/395)
passed pinned Wasm and Linux. [CrispWright #2800](https://github.com/CrispStrobe/crispwright/pull/2800)
qualified FreeDOS child status and output for the named profiles.

C scanner and formatter increments landed in
[#402](https://github.com/CrispStrobe/ack/pull/402),
[#404](https://github.com/CrispStrobe/ack/pull/404),
[#405](https://github.com/CrispStrobe/ack/pull/405),
[#406](https://github.com/CrispStrobe/ack/pull/406),
[#407](https://github.com/CrispStrobe/ack/pull/407) and
[#409](https://github.com/CrispStrobe/ack/pull/409).
Four candidate libraries passed the hosted Linux gates and 44 local
i386/m68k runs at default optimization and `-O6`, with six baseline
failures retained. [Source-bound replay](doc/audit/2026-12-15/c-runtime-linux-local.json).
[#403](https://github.com/CrispStrobe/ack/pull/403) used bounded remainder
for positive-bound Turbo51 Random. STC12 Example 4 dropped from 1,714 to
1,614 bytes and omitted `.trap` in the tested map. The lean benchmark
dropped from 240,384 to 220,352 cycles with identical output.

The [NES 6500 inventory](doc/NES-6500-SOURCE-INVENTORY.md) ran the
two-module 42-to-48 diagnostic on Ricoh 2A03 with 16 and 32 KiB PRG
images and six rejection controls. The
[Amiga CPU preflight](doc/AMIGA-68000-CPU-PREFLIGHT.md) ran four fixed-load
reset/startup cases and rejected six negative controls. These receipts
cover the CPU diagnostics and their original fixture contracts.

## 2026-12-15 — Pascal include stops and EM22 provider route integrated

[#385](https://github.com/CrispStrobe/ack/pull/385) merged at `9843fae5`.
It carries the active Pascal include filename into the EM line records and
checks stops inside includes. [Exact Linux push](https://github.com/CrispStrobe/ack/actions/runs/49487790104) ·
[Hosted Wasm qualification](https://github.com/CrispStrobe/ack/actions/runs/49487861017).

[#386](https://github.com/CrispStrobe/ack/pull/386) merged at `726edf23`.
The exact hosted revision covers the EM22 provider path in Node and offline
Chromium, plus native image parity. The published EM44 replay below retains
its original package identity. [Exact Linux push](https://github.com/CrispStrobe/ack/actions/runs/49489503356) ·
[Hosted Wasm qualification](https://github.com/CrispStrobe/ack/actions/runs/49489553559).

## 2026-12-15 — MINIX console controls and DOS386 hosted archive audit

[#388](https://github.com/CrispStrobe/ack/pull/388) merged at `449d1b08f`
after [129 Linux steps passed on the reviewed push](https://github.com/CrispStrobe/ack/actions/runs/49493274466).
The runner models console descriptor closure and returns the MINIX `ENOSYS`
value for SIGNAL. The installed C controls cover both behaviors.
[MINIX execution evidence](doc/WASM-REMAINING-EXECUTION-PLAN.md).

[#389](https://github.com/CrispStrobe/ack/pull/389) merged at `615a545c`
after its [exact full Linux push](https://github.com/CrispStrobe/ack/actions/runs/49494608714)
passed. It fixes 32-bit static initializers in the m68k code generator and
extends the bounded console route for the Fortran execution cells.

The exact #128 post-merge artifact audit verified its ZIP, 50 retained
files and five source hashes. The DOSBox-X cases returned zero and a normal
nonzero child status and preserved exact stdout, stderr and DPMI results.
[DOS386 package and artifact evidence](doc/WASM-DOS386-LOADER-QUALIFICATION.md).

## 2026-12-15 — EM archive member length validation integrated

The EM assembler now decodes each archive member length from two unsigned
16-bit words and validates it against the compact header size and signed
32-bit limit. Reviewed head `df547163c` passed the 129-step Linux push
including the installed archive regression. The focused Apple Silicon and
Wasm32 preflights matched both archive formats to direct linking and rejected
eight invalid lengths. The predecessor produced a fatal signed-shift
diagnostic under shift instrumentation. The code merged at `84004071`.
The merge and reviewed head have the same Git tree,
`eb3386a5e77284b61e8d85e88896c4bc1d9dfac8`.
[PR #387](https://github.com/CrispStrobe/ack/pull/387) ·
[Exact Linux push](https://github.com/CrispStrobe/ack/actions/runs/49490778496).

## 2026-12-15 — EM44 Pascal provider package replayed offline

- **ACK-PAS-01:** the released package declares `classical-console-v1` for
  EM44. Its native and Node receipt covers the nested-procedure, fixed-array
  and integer fixture with outputs `42` and `54`, plus three diagnostic
  refusals. Older manifests can omit the profile.
- **ACK-PAS-02:** [#172](https://github.com/CrispStrobe/ack/pull/172) merged
  the versioned C89 provider. The release receipt compares the standalone
  and C89-backed CRC programs to native linked images and covers nine
  request refusals. Both providers print `10673` and `14736` when the last
  input byte is edited, with exit zero. The [request and package
  reproduction](doc/WASM.md#released-em44-c89-provider) identify the exact
  release source, archive and runner.
- The EM44 replay verified the archive inventory, nine notices and 607
  virtual files. All seven CRC cases matched the release's linked bytes in
  Chromium 151.0.7922.34 after starting with a clean cache, closing the
  HTTP listener and restarting the browser offline. Installation with the
  interpreter module withheld failed with `OFFLINE_INSTALL_FAILED`. The
  immutable-release setting, EM22 and CP/M remain on the forward plan.

## 2026-12-14 — Object-size totals and retry-aware artifact verification integrated

[#376](https://github.com/CrispStrobe/ack/pull/376) merged at `fa73ddde`
after reviewed source `d0ab24ad` passed all 128 full push C/C++ CI steps.
`asize` now sums unsigned 32-bit section sizes in an unsigned 64-bit value.
On an actual ILP32 host, the original tool printed a `2147483648`-byte
section's total as negative and reduced a 4 GiB sum to zero. The corrected
tool passes 13 complete-output checks; all eight expected original failures
were reproduced and independently checked against their exact old strings.

The [source-bound qualification](doc/audit/2026-12-14/asize-qualification/README.md)
retains the original source and host API records, five original small report
ZIPs, independent fixture/byte checks and successful Linux, Intel Mac,
Windows LLP64 and wasm32 observations. The reviewed source, PR host checkout
and merge have the same complete tree. A fresh replay of the actual downloaded
Linux SDK tool passes all 13 checks and matches the CI-installed binary hash
before and after execution. Apple Silicon remained unassigned and was later
cancelled without executing any step; it contributes no host execution claim. The frozen `891e676b`
release candidate contains the original implementation and remains fixed.

[#377](https://github.com/CrispStrobe/ack/pull/377) then merged at `1848702f`
after reviewed source `56666d47` passed all 127 full push steps. The new
[SDK provenance verifier](doc/SDK-ARTIFACT-PROVENANCE.md) selects all seven
downloads by artifact ID, original producing job and upload step. It retains
complete original artifact/job/attempt listings and distinguishes carried
executions from new jobs. The actual retry's empty runner-group `0`/`null`
difference is handled explicitly; changed positive IDs and invalid types
remain refused.

All 28 regressions pass locally and the new required CI step passed. The
[integration record](doc/audit/2026-12-14/sdk-retry-artifact-integration/integration.json)
binds those checks to the reviewed source and clean merge atop #376. The
implementation and historical verifier bytes are preserved in the combined
tree; its local 28-case regression passes and both new CI steps are present.
The full push gate belongs to the reviewed PR head; the merge's main run is
separate follow-up evidence.

This closes the duplicate-name tooling gap recorded below. The actual two
failed release attempts and their 16-payload stages still fail complete
qualification. Ten successful required jobs, seven downloads, all 19 staged
payloads, an empty missing-assets notice and the unchanged semantic audit
remain required. No new release rehearsal or version tag was created.

## 2026-12-14 — rc1 platform rehearsal blocked by hosted arm64 capacity

Both attempts of [rehearsal 49237808513](https://github.com/CrispStrobe/ack/actions/runs/49237808513)
ended with macOS arm64 cancelled before runner assignment or any build step.
The [original](doc/audit/2026-12-14/release-891e676b-arm64-ui-observation.json)
and [retry](doc/audit/2026-12-14/release-891e676b-arm64-retry-ui-observation.json)
public GitHub annotations report hosted-runner acquisition failures, internal
service errors and arm64 capacity constraints. The frozen candidate remains
`891e676b`; no third retry was started.

Linux, Windows and Intel Mac package jobs, Wasm, all three target jobs and
both partial staging jobs passed. The [blocked closeout](doc/audit/2026-12-14/rc1-891e676b-packages/reports/blocked-closeout.json)
preserves both full attempt records, 26 original job objects, 13 canonical
latest objects and the eight successful executions carried forward by
GitHub with new effective IDs. Those executions were not repeated.

Original staged artifacts `16730772349` and `16732261024` have distinct ZIP
digests; their 18 extracted files match byte for byte. All 16 payload checksums
pass, and both stages explicitly omit arm64. The [partial-stage binding](doc/audit/2026-12-14/rc1-891e676b-packages/reports/partial-stage-replay-binding.json)
connects the tested Linux and main Wasm packages to both partial sets and
also verifies external-EM package byte identity. This adds no fresh execution.

Complete SDK qualification remains open: it requires the arm64 package and
check receipt, a successful complete workflow and all 19 staged payloads.
The original unfiltered artifact array retains both same-named staged records;
its duplicate-name handling also needs an explicit reviewed solution or a
clean rehearsal. The historical full verifiers remain unchanged and no
filtered or fabricated final inputs were used. The [current handoff](doc/audit/2026-12-14/release-publication-891e676b.md)
records these gates separately from the already integrated source/runtime
evidence. No version tag was created by this work.

## 2026-12-14 — Current rc1 source integrated and release runtimes replayed

[#373](https://github.com/CrispStrobe/ack/pull/373) integrated fixed candidate
`891e676b8a97a133aae49a0d0fa030cb2c0bb7a4` at `463584f6`, with complete tree
`06c3fa36e86f3a44ef155035c48090ca208c4cd8` unchanged. The candidate includes
PE32 #359 and all five conversion increments #361, #363, #365, #368 and #371.
Its [exact source gate](doc/audit/2026-12-14/release-candidate-891e676b.json)
passed all 126 full push steps before integration. README and release notes
now describe that candidate's capabilities and remaining scope.

The [actual release Linux SDK replay](doc/audit/2026-12-14/linux-sdk-891e676b-replay.md)
passed 4,440 conversion checks, 74 PE32 cases, and 126 fresh C compilations
and executions, using downloaded binaries and a clean, fixed source tree.
The [actual release Wasm package](doc/audit/2026-12-14/rc1-891e676b-node/README.md)
passed 2,910 fresh Node EM22/44 executions, 1,506 explicit unexecuted EM24
refusals, 25 controls and 1,569 independent core-bearing fixture checks.
Original package, tool, source and fixture hashes bind these observations;
retained report derivatives explicitly identify omitted core bodies.
The fresh Node version is v24.24.0. No fresh browser result is inferred.

The [complete package rehearsal](https://github.com/CrispStrobe/ack/actions/runs/49237808513)
was still running at this evidence checkpoint. Its Apple Silicon package
job was cancelled before assignment to a runner; retry must wait for the
containing workflow to finish. The [current handoff](doc/audit/2026-12-14/release-publication-891e676b.md)
keeps that open gate separate from successful source and runtime checks.
No version tag or published SDK release is established by this checkpoint.

## 2026-12-14 — Original CFI/CFU public evidence verified

The [completed original-artifact audit](doc/audit/2026-12-14/em-float-int-public-followup.md)
closes #371's follow-up after the broader
[Wasm workflow 49227404325](https://github.com/CrispStrobe/ack/actions/runs/49227404325)
succeeded. Original artifact `16728137328` has 267,074,277 bytes. Its ZIP
digest, complete 11,085-entry source inventory, 165 packaged payloads,
1,191 native fixtures and every engine's input hashes verify independently.
The final job retains all 15 earlier required-step objects unchanged.

Node, Chromium, Firefox and WebKit each passed 777 EM22/44 executions,
414 explicit EM24 refusals and five controls. All 1,392 returned cores,
1,368 stack depths, 72 FRA register states, 120 FRA warnings and 192
floating-shadow warnings satisfy the exact contracts. The safe ledger
omits core bodies and raw diagnostics. Its separate merged-PR binding
preserves the final run's empty PR association, and 22 deliberately
altered provenance/result controls are rejected. This audits the original
recorded executions at `5438a910`, not the later `891e676b` SDK candidate.

## 2026-12-14 — Floating-to-integer conversions integrated

[#371](https://github.com/CrispStrobe/ack/pull/371) merged at `2efed95d`.
The [integration record](doc/audit/2026-12-14/em-float-int-integration.json)
binds reviewed head `5438a910a1ca77b0804aff93deb82351a95cc7e6`, tested PR
checkout `11b85a9e9ca101764b24e9c26758e5431453287d` and the merge to complete
tree `0b593fd567e4838c912b55fb74fe3bb1d698533d`. Full EM CFI/CFU now accepts
binary32/binary64 inputs and whole-word integer results through eight bytes
on EM22/24/44. CFI truncates before checking signed bounds. Masked/unchecked
CFI and CFU retain the low finite-result bits and use zero for nonfinite
inputs; checked nonfinite CFI raises ECONV. CFU retains its nontrapping
value policy. Invalid widths refuse before reading the operand. Returning
conversion handlers resume after consuming the source with no result.

The [full push](https://github.com/CrispStrobe/ack/actions/runs/49227376835)
passed all 126 Linux steps. The [native audit](doc/audit/2026-12-14/em-float-int-native.json)
verifies 1,320 checks per actual host long width, including 129 predecessor
observations, and 1,191 identical candidate images and runtime contracts.
The [installed SDK](doc/audit/2026-12-14/em-float-int-installed-sdk.json)
passes a fresh 1,191-case replay with all 928 installed entries and original
runtime/relocation receipts verified. Its
[fresh C controls](doc/audit/2026-12-14/em-float-int-installed-sdk-retained.json) record
126 actual compiles and executions: 96 ordinary cases, six deliberately
wrong byte expectations that exit 41, and 24 cases with conversion errors
unmasked. These results remain distinct from the earlier component controls.

All 15 required [public exact64 steps](doc/audit/2026-12-14/em-float-int-public-gates.json)
from [run 49227404325](https://github.com/CrispStrobe/ack/actions/runs/49227404325)
have result `success` before integration. Native execution
includes EM24; the public contract executes EM22/44 and refuses EM24 before
execution. All 15 required public steps passed by 07:00:10 UTC on
14 December 2026. The broader Wasm job and original-artifact audit were
still pending at integration; the [subsequent completed audit](doc/audit/2026-12-14/em-float-int-public-followup.md)
retains their later success separately from that original gate snapshot.

The [qualification record](doc/audit/2026-12-14/em-float-int-qualification.md)
keeps component, native-width, installed-SDK and public-worker evidence
separate. This is the sixth increment after the frozen `31da8062` rehearsal:
#359, #361, #363, #365, #368 and #371 all require inclusion in a new complete
SDK candidate/package rehearsal. No SDK version tag is established here.
Formatted I/O, exact serialization, small-target capacity refusals, default
C long-long admission and native target ABI work remain separate.

## 2026-12-14 — Original CFF public evidence verified

The [completed original-artifact audit](doc/audit/2026-12-14/em-cff-public-followup.md)
verifies artifact `16721120220` from successful
[Wasm run 49211987159](https://github.com/CrispStrobe/ack/actions/runs/49211987159).
Its 256,326,680-byte ZIP, reviewed/tested/merged source trees, 165 package
entries, 816 native fixtures and every engine's 826 input hashes agree.
All 14 required exact64 steps and the broader workflow passed.

Node, Chromium, Firefox and WebKit each passed 544 EM22/44 executions,
272 explicit EM24 refusals and five controls. All 1,128 returned cores,
1,056 stack-depth contracts, 96 function-result register contracts,
120 function-result warnings and 96 floating-shadow warnings were checked.
Safe ledgers retain original hashes while omitting core bodies and raw
diagnostic bytes. The completed run's empty PR association was preserved;
the independently fetched complete PR object and exact Git parent/tree
checks restore its source binding, with 12 negative provenance controls.
This verifies the original recorded execution, not a new browser run or
qualification of later compiler/package revisions.

## 2026-12-14 — Floating-width conversions qualified

[#368](https://github.com/CrispStrobe/ack/pull/368), merged at `da9a666d`, repairs
CFF width validation, IEEE conversion and optimizer agreement. The
[qualification](doc/audit/2026-12-14/em-cff-qualification.md) binds reviewed
head `58095793a`, CI checkout `228d70af2` and the merged implementation to
the same complete tree. Actual width changes use exact widening and a single
nearest-even narrowing step, preserve signed zeros and infinities, and
define NaN sign, payload and quieting. Legal identities retain all bytes;
invalid widths keep their diagnostics through both compact optimizers.

The [full push](https://github.com/CrispStrobe/ack/actions/runs/49211953805)
passed all 126 Linux steps. The [native audit](doc/audit/2026-12-14/em-cff-native.json)
verifies 927 checks on each actual host width, including 111 predecessor
observations. Its 816 current fixtures match the
[fresh installed-SDK replay](doc/audit/2026-12-14/em-cff-installed-sdk.json),
with all 928 installed entries and original relocation/runtime receipts
verified. The [public gate receipt](doc/audit/2026-12-14/em-cff-public-gates.json)
records all 14 successful required steps. The wider Wasm job was still
running at integration; its original-artifact audit is
[completed in the subsequent record](doc/audit/2026-12-14/em-cff-public-followup.md).
CFI/CFU policy and a new complete SDK release remain separate tasks.

## 2026-12-14 — Original CIF/CUF public evidence verified

The [post-merge audit](doc/audit/2026-12-14/em64-integer-float-public-followup.md)
verifies artifact `16706538467` from the successful original
[Wasm run](https://github.com/CrispStrobe/ack/actions/runs/49177363062) for
[#365](https://github.com/CrispStrobe/ack/pull/365). Its ZIP digest, reviewed
and tested source identities, all 165 package entries, 936 native fixtures
and 946 browser input hashes agree. All 13 original exact64 gates passed.

Node, Chromium, Firefox and WebKit each passed 624 EM22/44 executions,
312 explicit EM24 refusals and five controls. The verifier checked all
1,704 fatal cores, including 96 masked cases, against the input images and
register expectations. It also checked 1,488 stack depths, 48 function-result
register states and 40 function-result warnings. The retained ledger omits
core bodies and raw diagnostic bytes; a separate offline check verifies the
retained contracts and omission inventories. This completes the original
public-artifact follow-up, without qualifying a later compiler or SDK release.

## 2026-12-14 — Integer-to-floating conversions integrated

[#365](https://github.com/CrispStrobe/ack/pull/365) merged at `830b4c61`.
The [integration record](doc/audit/2026-12-14/em64-integer-float-integration.json)
verifies the same complete tree for head `43dbe8b8`, test checkout
`f1a7d074` and the merge. Full EM now converts signed and unsigned
eight-byte inputs to binary32 or binary64 with a single nearest-even
rounding step. Both compact optimizers preserve illegal CIF destinations.

The [full push](https://github.com/CrispStrobe/ack/actions/runs/49177342027)
passed all 126 Linux steps. The [native audit](doc/audit/2026-12-14/em64-integer-float-native.json)
verifies 1,122 checks per host width. The [installed SDK](doc/audit/2026-12-14/em64-integer-float-sdk.json)
passed 936 generated images and 12 C frontend controls. All 13 required
[Node and browser steps](doc/audit/2026-12-14/em64-integer-float-public-gates.json)
passed before merge. The [operation guide](doc/EM64-INTEGER-FLOAT-CONVERSIONS-PLAN.md)
distinguishes the individual gates from a new release rehearsal.

## 2026-12-14 — CIU browser evidence verified

The [post-merge audit](doc/audit/2026-12-14/em64-ciu-corrected-public-followup.md)
of [#363](https://github.com/CrispStrobe/ack/pull/363) verifies the original
artifact from [run 49161755702](https://github.com/CrispStrobe/ack/actions/runs/49161755702).
All 165 package entries and 693 fixtures matched. Each engine passed 448
EM22/44 executions, 233 EM24 refusals and five controls. The verifier checked
936 fatal cores against image text and register expectations. The retained
reports omit core bodies and preserve their hashes. This completes the audit
of the corrected CIU implementation at `4160067e`.

## 2026-12-13 — i51 baseline refreshed from verified measurements

The [source-bound refresh](doc/audit/2026-12-13/em64-ciu-i51-refresh.json)
uses original artifact `16697163122` from corrected-head full push
`49161746714`. Independent downloads match its 5,032-byte ZIP and both JSON
inputs. Normalization covers 71 sweep cases and 62 language cells; the
normal gate passes against the refreshed baseline with no differences.

Nine recorded size fields improve relative to the tracked baseline:

| Target | Pascal console bytes | Pascal integer bytes |
| --- | ---: | ---: |
| stc12 | 3570 → 3454 | 2310 → 2239 |
| stc15 | 3597 → 3481 | 2337 → 2266 |
| stc15w | 3612 → 3503 | 2294 → 2223 |
| stc89 | 3574 → 3465 | 2256 → 2185 |

The ninth field is `i51/sfr`, 723 → 714 bytes. All statuses and recorded
cycle counts agree with the prior baseline, including SFR's 704 cycles.
The generated [parity report](doc/I51-PARITY.md) changes only that size row.
The existing SDCC aggregate figures remain valid: ACK passes 69/71 versus
SDCC's 49, with aggregate ratios 0.72× bytes and 0.78× cycles.

The [original-input manifest](doc/audit/2026-12-13/em64-ciu-i51-original-inputs-manifest.json),
[reports](doc/audit/2026-12-13/em64-ciu-i51-baseline-reports.tar.xz) and
[independent review](doc/audit/2026-12-13/em64-ciu-i51-independent-review.json)
retain the evidence. These measurements do not identify which earlier
change caused the size reductions.

The data-bearing commit `1a9231a2` in [#364](https://github.com/CrispStrobe/ack/pull/364)
passed all 126 Linux steps of its own
[full push](https://github.com/CrispStrobe/ack/actions/runs/49165769980).
The [independent integration audit](doc/audit/2026-12-13/em64-ciu-i51-integration.json)
verifies original artifact `16698772103` against GitHub's size and digest.
All 71 sweep cases and 62 normalized language cells agree with both
`4160067e` and the tracked refreshed baseline. The raw sweep is byte-identical;
the language report differs only in source revision. All 82 language cells,
including the 20 negative controls outside baseline normalization, agree.
The normal gate reports no change and regenerated parity matches the document
byte-for-byte. The [workflow and artifact metadata](doc/audit/2026-12-13/em64-ciu-i51-integration-github.json)
and input digests support replay from the original implementation reports.
Later receipt edits are documentation-only.

## 2026-12-13 — Signed-to-unsigned conversions integrated and qualified

[#363](https://github.com/CrispStrobe/ack/pull/363) merged at
`fb95991ad29a27a04963dd05387fed8553d78a9a` after reviewed head
`4160067e1ef91a4ac9ec4321be9442f726d28228` passed the 126-step full push,
both native host profiles, actual installed-SDK replay and all 12 required
public exact64 gates. The [integration record](doc/audit/2026-12-13/em64-ciu-integration.json)
verifies that the merge has exactly qualified tree
`77f1ebda503fad758524517b3ae6d1dc62be57f1` and the expected base/head parents.

The original candidate `4954b6e9e75c926e0171bda1f62464191952b622`, tree
`633ebf88ef589fd9399ad318b33b05b7d7647320`, implements exact eight-byte
whole-word CIU, independently validates both widths before source access,
and restricts the shared CIU-to-LDC fold to destinations of at most four
bytes. Raw widening retains zero extension; the C frontend retains its
separate CII-before-CIU signed widening. The original source passed full
push, native and installed-SDK qualification; public replay exposed the
mask-oracle defect described below. That failure and its correction retain
their original source and evidence identities.

The [source-bound local receipt](doc/audit/2026-12-13/em64-ciu-local.json)
passes 768 checks: 693 candidate images, 681 public replay contracts, 12 FRA
controls and 75 predecessor observations. Independent verification recomputes
1,990 raw byte/integer oracle rows and 70 frontend sign-extension rows,
verifies all 2,079 source/compact/image hashes, and binds all 10,946 local
source entries to the published tree. The original reports retain their
dirty checkout status; their exact source inventory matches that revision.

All 44 interpreter units are rebuilt with fatal UBSan. Both optimizers use
fresh generated pattern tables; retained dependency archives and the
optimizers are unsanitized. CII/CUI/CUU compatibility passes 570/804/168
checks. Six fresh C positive controls, six wrong-expectation controls and
six original C image replays pass. An isolated eight-observation comparison
holds the interpreter and assembler fixed: old literal-width optimizers emit
unsupported LDCs and fail, corrected optimizers succeed, and runtime-width
controls succeed with both. The [complete local bundle](doc/audit/2026-12-13/em64-ciu-local.tar.xz)
retains original reports and fixtures with the
[file manifest](doc/audit/2026-12-13/em64-ciu-local-manifest.json).

The exact head's [full push run](https://github.com/CrispStrobe/ack/actions/runs/49155928194)
passed all 126 Linux steps. The [installed SDK audit](doc/audit/2026-12-13/em64-ciu-installed-sdk.json)
verifies all three original downloads, the exact source inventory and 928
installed entries, 32 original relocated links, 16 output-checked executions
and the 104-tool runtime receipt. A fresh installed replay passes all 693
CIU images and 681 runtime contracts, with every hosted source/compact/image
hash and five execution-tool fingerprints matching. Twelve fresh C frontend
positive/negative controls pass. Both [original native host profiles](doc/audit/2026-12-13/em64-ciu-initial-native.json)
pass 768 checks, 693 images and 681 contracts with actual long32/long64
evidence. The [safe bundle](doc/audit/2026-12-13/em64-ciu-native-reports.tar.xz)
retains their original reports and provenance.
The actual downloaded package is verified independently of local components;
neither result qualifies a new complete SDK release candidate.

The [original public failure audit](doc/audit/2026-12-13/em64-ciu-original-public-failure.json)
confirms six successful exact64 steps and a CIU core-oracle failure. Node
passed 430 cases, refused 233 EM24 images and rejected 18 deliberately
masked malformed-width cores; browsers had not started. The interpreter
retained the expected mask 1024 while the oracle incorrectly required zero.
All 234 actual Node cores pass the corrected exact-mask validator, and all
234 opposite-mask expectations reject. Original ZIP/package/report identities
and hashes of 468 removed embedded core occurrences remain retained.

Correction `4160067e1ef91a4ac9ec4321be9442f726d28228`, tree
`77f1ebda503fad758524517b3ae6d1dc62be57f1`, adds explicit fixture masks, strict
16-bit integer validation and a fifth public negative control. Its
[native mask regression](doc/audit/2026-12-13/em64-ciu-mask.json) passes all
693 unchanged images and verifies 681 explicit contracts. All 339 native
fatal cores have the expected masks; all 339 wrong expectations reject.
The [focused oracle checks](doc/audit/2026-12-13/em64-ciu-mask-oracle-regression.json)
pass 26 JavaScript observations, 13 Python schema cases and all five controls
using native outputs. The corrected 10,946-file inventory matches canonical
SHA256 `e21405b83d33178eceef1c3cc86c956a13f72648b9a98652d574dbeb3b688d8e`.
Both [corrected native host profiles](doc/audit/2026-12-13/em64-ciu-corrected-native.json)
passed all 23 job steps and their original-artifact audit: 768 checks each,
693 identical images and 681 identical explicit-mask contracts, with 75
predecessor controls. The [safe corrected bundle](doc/audit/2026-12-13/em64-ciu-corrected-native-reports.tar.xz)
retains independent source, oracle, file and cross-revision verification.
The [corrected full push](https://github.com/CrispStrobe/ack/actions/runs/49161746714)
passed all 126 Linux steps. Its [actual installed SDK audit](doc/audit/2026-12-13/em64-ciu-installed-corrected-sdk.json)
verifies all original downloads and 928 installed entries, the runtime and
relocation receipts, 693 fresh CIU images and 12 C frontend controls. Fresh
fixtures, oracles and all 681 explicit-mask contracts agree with both
corrected native host artifacts. All 12 required public steps passed before
merge, as recorded by the [immutable gate receipt](doc/audit/2026-12-13/em64-ciu-corrected-public-gates.json).
At that checkpoint the broader workflow remained in progress and its original
artifact was unavailable. The [qualification record](doc/audit/2026-12-13/em64-ciu-qualification-handoff.md)
tracks the separate package/per-engine artifact audit.

The next [CIF/CUF task](doc/EM64-INTEGER-FLOAT-CONVERSIONS-PLAN.md) is scoped
from 75 existing-behavior observations and independent integer-only rounding
counterexamples. It preserves the whole-word source policy, requires
single rounding at the target precision and guards the invalid zero fold.
No integer-to-float extension is implemented by this checkpoint.

## 2026-12-13 — Original CUI public artifact audit completed

The [broader Wasm workflow](https://github.com/CrispStrobe/ack/actions/runs/49148698820)
completed successfully after CUI's earlier merge-gate checkpoint. The
[completed artifact audit](doc/audit/2026-12-13/em64-cui-wasm-followup.md)
verifies original artifact `16694815353` (245,643,004 bytes), its API digest,
checkout `fc7120ec`, reviewed tree `dab5bf91`, the 10,922-file inventory and
the actual package/runner assets. All 804 native source/compact/image sets
and 792 expected runtime cases agree with both retained native ABI bundles.

Each of Node, Chromium, Firefox and WebKit has 517 observed EM22/44
executions, 275 explicit EM24 refusals and four passing controls: 3,168
fixture outcomes across the four engines, with execution and admission
refusal counted separately. The original, retention and offline verifiers
all pass unchanged. The original audit inspects 1,116 core results before
retention removes 2,232 embedded occurrences and omits 269 standalone cores.
Ten safe report/package/receipt JSON files preserve original/derived hashes
and exact omission receipts; original source fixtures are reused from the
verified native bundle. The [publication manifest](doc/audit/2026-12-13/em64-cui-wasm-publication-manifest.json)
records every retained file identity. The transient original ZIP was removed
after both audits passed. This closes the original CUI artifact follow-up;
CIU and later SDK packages keep their own qualification requirements.

## 2026-12-13 — Unsigned-to-signed conversions integrated and qualified

[#361](https://github.com/CrispStrobe/ack/pull/361) merged at
`1930015978b2eefc1604996658505b2b3efb3d32` after reviewed head
`cac7ad18f6b1cb816b8e531e287c58339168e862` passed all 126 Linux steps in the
[full push C/C++ run](https://github.com/CrispStrobe/ack/actions/runs/49148665672).
The [integration record](doc/audit/2026-12-13/em64-cui-integration.json)
binds that head, synthetic PR checkout `fc7120ec0c6ca8edbd2b626070f8a9e80c736dec`
and merge to complete tree `dab5bf9163e23246453c7ca1dd099812a7f1a867`.

The full interpreter now supports exact `CUI` for whole-word widths 2/4/8
on EM22/24 and 4/8 on EM44. It checks each unsigned width word before reading
the source, rejecting the old malformed `3 -> 14` alias of `4 -> 4` and
negative or oversized encodings. Checked conversions compare the unsigned
source with the signed destination maximum even at equal widths. Masked
or unchecked conversions retain low destination bits. Source consumption,
returning trap handlers and function-result invalidation remain explicit.
No CUI optimizer changes were needed; lossy roundtrips and partial stores
are retained controls.

The [actual long32/long64 gate](https://github.com/CrispStrobe/ack/actions/runs/49148698848)
passes 891 checks per host: 804 candidate images and 87 predecessor
observations. The latter reproduce nine old wide refusals, nine malformed
width acceptances and 69 unchanged narrow controls. The
[native audit](doc/audit/2026-12-13/em64-cui-native.json) independently
recomputes 1,347 recorded oracle rows per host and verifies exact agreement
of all 804 source/compact/image dictionaries and 792 runtime contracts.
The [provenance audit](doc/audit/2026-12-13/em64-cui-native-provenance.json)
verifies the original artifact ZIPs and 27,034 extracted files, actual host
long widths and complete source identity. The selected
[offline bundle](doc/audit/2026-12-13/em64-cui-native-reports.tar.xz) retains
both hosts' CUI source, compact inputs and images; its semantic verifier
was replayed after extraction and reproduced the original audit exactly.

The [actual packaged Linux SDK](doc/audit/2026-12-13/em64-cui-installed-sdk.json)
passes all 928 installed-entry checks and a fresh 804-check CUI replay,
including 792 runtime cases and 12 FRA diagnostic checks. Every generated
source, compact input and image matches the hosted suite, and all five
execution-tool hashes match the package. Original receipts verify 32
relocated links, 16 output-checked executions and 104 Linux runtime tools
with the GLIBC_2.34 baseline. All three original artifact ZIP identities
are verified; this is the downloaded package, with no local ACK rebuild.

The [public Wasm run](https://github.com/CrispStrobe/ack/actions/runs/49148698820)
passes all 11 relevant exact64 steps on pinned Emscripten 4.0.23, including
the CUI step invoking Node, Chromium, Firefox and WebKit. The
[public gate receipt](doc/audit/2026-12-13/em64-cui-wasm.json) retains the
completed step observations and reviewed source binding. The public runner's
admission remains EM22/44; native EM24 execution is covered separately above.
The broader workflow is still running at this checkpoint, so original
per-engine artifact, package and case-by-case download verification remain
an explicit [follow-up](doc/audit/2026-12-13/em64-cui-wasm-followup.md).
The expected 792-case public contract is recorded separately from these
observed step statuses; no completed download audit is claimed.

The [local component preflight](doc/audit/2026-12-13/em64-cui-local.json)
retains fatal-UBSan interpreter checks, 253 existing value checks and 264
existing unsigned checks. All 44 interpreter translation units were rebuilt;
retained source-identical dependency archives were not sanitizer rebuilt.
Sparse local source inventories remain distinct from the full hosted tree.
Explicit C `-Vq8` controls pass at `-O0` on all three corrected models and
fail on the predecessor. Default EM C descriptors still refuse `long long`;
local `-O6` probes retain a missing-libconfig diagnostic and do not qualify
that route.

The next [CIU increment](doc/EM64-MIXED-CONVERSIONS-PLAN.md#ciu-checkpoint)
has [retained observations](doc/audit/2026-12-13/em64-ciu-followup.json): 63
raw-EM executions, six supported C executions and three decoded frontend
outputs. Raw `CIU 2 -> 4` zero-extends `-1`, while the C frontend first sign
extends with CII. Both compact optimizers fold a literal EM44 `CIU 4 -> 8`
to unsupported `LDC 8`; restrict that fold to at most four bytes when adding
wide CIU. The unchanged interpreter also accepts CIU's malformed `3 -> 14`
alias. These are concrete next-task controls, not changes shipped by #361.

This increment and PE32 #359 follow the fixed `31da8062` SDK rehearsal.
Its original branches and packages remain unchanged. A new complete SDK
candidate must include both changes and receive its own package qualification.
Integer/floating conversions, serialization, default C long-long admission,
EM44W and compact-runner admission retain their separate scopes.

## 2026-12-13 — PE32 conversion integrated and qualified

[#359](https://github.com/CrispStrobe/ack/pull/359) merged at
`f17f98d7d4f0368f03ad8fe5f8f60147555f45bc` after published head
`720a039eedeb062d4ffa9d570bc9e973cda91be8` passed all 126 Linux steps in the
[full push C/C++ run](https://github.com/CrispStrobe/ack/actions/runs/49139956660).
The [integration record](doc/audit/2026-12-13/apelod-integration.json)
binds the reviewed head, synthetic PR checkout and merge to complete tree
`aaa144e84518bcb991c2d6fdb934cbe548d176fe`.

The PE32 converter now validates section file extents, unsigned symbol
offsets, alignment, import tables and widened image arithmetic before
opening a named destination. It honors each section's physical file offset,
rejects BSS/layout overflow and the named-import ordinal-bit boundary,
and refuses source/output aliases. Short reads, writes, seeks and final
flush failures are checked. Standard streams use binary mode on Windows
and private seekable temporary files for input/output construction.

The [five-host audit](doc/audit/2026-12-13/apelod-five-hosts.json) verifies
73 cases each on Linux LP64, Windows LLP64, Intel macOS, Apple Silicon
and wasm32: 365 checks. All 72 common dictionaries match exactly; the
large declared-file-extent refusal preserves the expected LP64/long32
diagnostic difference. Linux and wasm32 use fatal UBSan. All archive
digests, source hashes and extracted contents are checked. The
[raw reports](doc/audit/2026-12-13/apelod-five-hosts-reports.json.gz)
retain each original host observation.

The [actual packaged Linux SDK](doc/audit/2026-12-13/apelod-installed-sdk.json)
passes all 928 installed-entry checks and a fresh 74-case converter replay,
including a failing stdout device. Its results match both the hosted
installed suite and fatal-UBSan suite. Six historical controls preserve
three unchanged valid images and reproduce three specific old failures:
short input deletes an existing destination, padded section offsets copy
incorrect bytes, and wrapped BSS is silently dropped. The
[local preflight](doc/audit/2026-12-13/apelod-preflight.json) also retains
the earlier Clang diagnostic, the hosted Wasm stream corruption, and the
narrow warning allowance needed only to compile the frozen predecessor.

The [native Windows receipt](doc/audit/2026-12-13/apelod-windows-target.json)
verifies all 13 original program executions, stdout, stderr and exit codes
against immutable expectations, and rechecks every downloaded PE image's
structure. The separate [real-input comparison](doc/audit/2026-12-13/apelod-real-inputs.json)
uses an unchanged older installed SDK with only the converter replaced:
all 11 C, one Pascal and one Modula-2 executable are byte-identical.
That local comparison does not claim Windows execution.

The [broader target receipts](doc/audit/2026-12-13/apelod-target-matrix.json)
retain Linux **16 / 0 / 2** and Intel Mac **4 / 0 / 1** pass/fail/skip rows.
Linux skips the absent linuxarm test suite and Wine-only win32 route; native
Windows execution is qualified separately above. Intel Mac skips CP/M under
the matrix's Linux-only qualification policy. The original source manifests,
archive inventories and generated-log snapshots are verified.

This increment follows the fixed `31da8062` SDK rehearsal. Its original
branches and package receipts remain unchanged; those archives do not
contain this correction. A future SDK candidate incorporating #359 needs
its own package qualification. The broader HP-6 conversion audit and P0-5
mixed signed/unsigned conversions remain open.

## 2026-12-13 — Corrected rc1 rehearsal qualified

[#357](https://github.com/CrispStrobe/ack/pull/357) merged at
`70bb48319eb8c0c7491e8eb5d2adab25c71d2dc2`, with exactly the tree of corrected source
`31da8062daf7d07aa9103a64e17cd454a1e29b34`, tree
`a3f08e80ffbb4338e3264e9857b6d23274a2ac5b`, on fixed branch
`ci/release-rehearsal-rc1-31da8062`. Its
[full push C/C++ CI](https://github.com/CrispStrobe/ack/actions/runs/49128190319)
passed all 124 Linux steps. This candidate includes signed remainder #352,
ELF32 bounds #353 and AVR conversion #355, with updated release notes.
The historical `a10a6085` branch and receipts remain unchanged.

The [preceding main macOS target job](https://github.com/CrispStrobe/ack/actions/runs/49121759860/job/151104457864)
failed before compiling ACK: current Homebrew API formulae selected Intel
source builds whose GNU dependency downloads timed out. The new shared
macOS setup helper uses the exact core snapshot selected by the official
`macos-15/20261207.0896` runner image,
`9e0071fca71f307d466b49e932a3a418931b1543`, with API installation and
automatic updates disabled on Intel. The first repair attempt detected an
absent core checkout and refused installation; the corrected helper restores
that exact revision when absent and refuses an unexpected existing revision.
Apple Silicon retains the formula API. Existing formula lists and dynamic
libconfig packaging are unchanged across all four affected workflows.

The [corrected package rehearsal](https://github.com/CrispStrobe/ack/actions/runs/49128376124)
passed every package, target and staging job. The
[complete downloaded audit](doc/audit/2026-12-13/release-rehearsal-31da8062-complete.json)
verifies all 19 staged checksums, four native package identities, both Wasm
inventories (165 and 54 payload files), source-rendered release notes and
48 original native executions after relocation. No optional package is
missing. Each Mac archive's 927 installed entries match its original native
receipt. The Linux target matrix records 16 passes and two documented skips;
the macOS subset records four passes and its Linux-only CP/M skip. All 13
native Windows PE32 observations match immutable expected output/status.

The [download provenance report](doc/audit/2026-12-13/release-artifact-downloads-31da8062.json.gz)
binds all seven original API artifact records to their actual ZIP digests
and 1,850 extracted files, with exact workflow/source/job relationships.
The supplemental [verifier](doc/audit/2026-12-13/verify-sdk-artifact-downloads.py)
passed a complete fixture and 30 negative controls before use on the real
downloads. The [integration record](doc/audit/2026-12-13/release-candidate-31da8062.json)
and [raw integration reports](doc/audit/2026-12-13/release-candidate-31da8062-reports.json.gz)
retain the original dependency failures, official image-source provenance,
the full push gate, exact merge tree and unchanged rehearsal branches.
The [actual Linux SDK replay](doc/audit/2026-12-13/linux-sdk-31da8062.json)
verifies original API identities and ZIP digests, the source/tree/version,
all 928 installed entries, 144 `aelflod` cases and 48 `aihexlod` cases,
including buffered stdout failure. The fresh installed `RMI 8` replay passes
336 checks and 336 images across native EM22/24/44 and plain/`em_opt`/`em_opt2`
routes; all nine groups of 289 remainder pairs were independently recomputed.
No predecessor interpreter was supplied, so the earlier nine predecessor
refusal checks are outside this replay's count.

The [raw Linux reports](doc/audit/2026-12-13/linux-sdk-31da8062-reports.json.gz)
retain the original CI's 32 links, 16 executions with staging hidden and
104-tool loader success. On the local audit host, the installed runtime
checker correctly identifies the ten EGO tools requiring the absent
`libconfig.so.9`; this does not establish a local positive loader result.
The complete audit also runs two fresh local smoke programs and recomputes
the 104-tool runtime inventory, including maximum requirement `GLIBC_2.34`.
The SDK binaries were downloaded and replayed, not rebuilt locally.
The [complete raw package reports](doc/audit/2026-12-13/release-rehearsal-31da8062-complete-reports.json.gz)
retain the hosted observations and local replay separately.

No SDK version tag or release was published. The
[publication handoff](doc/audit/2026-12-13/release-publication-31da8062.md)
records the remaining authenticated tag-creation capability blocker;
maintainer authorization is already present. The tag workflow will rebuild
its downloads, which must be audited independently of these rehearsal bytes.

## 2026-12-13 — AVR flash converter integrated and installed SDK verified

[#355](https://github.com/CrispStrobe/ack/pull/355) merged at
`457a003fb9a9f0cb7c8028524d0893ac18e82cde` after exact published head
`0e54f40b04339e9912e977a8333eb3fac1834bc8` passed all 124 Linux steps
in the [full push C/C++ run](https://github.com/CrispStrobe/ack/actions/runs/49119055402).
The [integration receipt](doc/audit/2026-12-13/aihexlod-integration.json)
verifies that the reviewed head, synthetic PR checkout and final merge
share complete tree `70e807052229324a9f0f7911d0b0668f367e693f`.

The [five-host audit](doc/audit/2026-12-13/aihexlod-five-hosts.json) passes
47 cases each on Linux LP64, Windows LLP64, Intel macOS, Apple Silicon
and wasm32: 235 checks total. All 46 common case dictionaries agree.
The single high-offset case correctly preserves existing output on long32
hosts and removes partial output after a short read on LP64. Linux and
wasm32 use fatal UBSan. All downloaded report ZIP digests and source hashes
match; the [raw host observations](doc/audit/2026-12-13/aihexlod-five-hosts-reports.json.gz)
remain distinct from local execution.

The [actual packaged Linux SDK](doc/audit/2026-12-13/aihexlod-installed-sdk.json)
passes package/source identity and all 928 installed-entry checks. A fresh
48-case replay against its converter exactly matches the hosted installed
gate and local fatal-UBSan observations, including the buffered stdout
failure. The [raw SDK reports](doc/audit/2026-12-13/aihexlod-installed-sdk-reports.json.gz)
also retain 32 relocated links, 16 original output-checked executions and
the 104-tool runtime baseline (`GLIBC_2.34`, `libconfig.so.9`).

The [original preflight](doc/audit/2026-12-13/aihexlod-preflight.json)
and predecessor witnesses below remain unchanged. No full local ACK build
or AVR hardware execution was performed. The historical `a10a6085` SDK
contains the old converter; R-1 now calls for a newly selected and qualified
release source containing #352, #353 and #355. Its frozen branch is preserved.

## 2026-12-13 — AVR flash converter preflight

The [aihexlod correction](doc/HOST-WIDTHS.md#avr-flash-conversion) removes
unused symbol-table reads and decodes fixed disk fields explicitly. The
actual predecessor SDK aborts on valid objects with 66 and 65,535 distinct
symbols; both now produce the independently computed HEX bytes. Flash and
seek limits are checked before replacing a destination, and stream errors
fail and remove partial named output. Section-selection behavior is preserved.

The [local preflight](doc/audit/2026-12-13/aihexlod-preflight.json) passes
48 cases under fatal GCC UBSan and warning-as-error compilation, including
34 exact outputs and 14 refusals. All 30 original valid controls match.
Ten original/fixed observations retain the symbol-table failures, preflight
preservation, truncated-input cleanup, buffered stdout failure and a real
named-output write failure under a per-child file-size limit. The
[raw reports](doc/audit/2026-12-13/aihexlod-preflight-reports.json.gz) bind
input, source and binary hashes. Independent source/oracle review passed.

The generic 47-case regression is wired into Linux, Windows, both Macs and
wasm32; installed Linux CI adds the buffered stdout case. One high offset
has intentionally different LP64 and long32 refusals. Full push CI and the
hosted package/profile audits remain pending for the published candidate.
Only the converter component was built locally. The frozen `a10a6085` SDK
retains its predecessor; release package qualification is separate from
this subsequently reproduced product limitation.

## 2026-12-13 — Complete frozen rc1 rehearsal qualified

[Rehearsal 49099645387](https://github.com/CrispStrobe/ack/actions/runs/49099645387)
completed successfully at 12:43 UTC. The selected source remains
`a10a60854d286d69be0cd4cef9a474de8de422db`, tree
`9834a041f4f6713aec88b85035db3b198db9319f`. Its full push CI is green,
it is an ancestor of main, and its tree matches the #351 integration.
The [completed audit](doc/audit/2026-12-13/release-rehearsal-a10a6085-complete.json)
and [native completion audit](doc/audit/2026-12-13/release-native-a10a6085-complete.json)
close the former partial checkpoint without changing the candidate.

- All **19** staged payload checksums verify; the inventory has no missing
  or additional payload, the release notes match the frozen source rendering,
  and all four native packages plus both Wasm archives are present.
- Linux has **928** installed entries; each Mac has **927**. All archive,
  driver, interpreter and original native relocation observations match.
  Linux retains 32 links / 16 output-checked executions; each Mac retains
  16 links / 16 executions, for **48 original native executions** in total.
- The Linux target receipt has **16 passed / 0 failed / 2 skipped**. The
  Mac receipt has **4 / 0 / 1**. The **13** original native Windows PE32
  outputs, diagnostics and statuses match the source expectations, and
  their PE structures pass a fresh check. Windows installer identity and
  the separate target runs do not establish installed-SDK relocation.
- The two Wasm manifests enumerate **165** compiler-package and **54**
  external-runner payload files. Every file's size and digest, exact ZIP
  inventory, clean source revision and build-receipt/archive identity match.
  The recorded Wasm source inventory digest is not independently rebuilt here.
- Actual Linux ELF requirements match the 104-tool runtime inventory and
  release baseline (`GLIBC_2.34`, `libconfig.so.9`). The local installed
  checker correctly detects the ten tools needing the absent external
  library. Two default/`-O1` EM44 smoke programs compile and execute locally;
  the original hosted checker and optimized relocation executions passed.
  The prior same-package **57 a65lod / 139 aslod** replays remain unchanged.

The [complete raw reports](doc/audit/2026-12-13/release-rehearsal-a10a6085-complete-reports.json.gz),
[native raw reports](doc/audit/2026-12-13/release-native-a10a6085-complete-reports.json.gz)
and [native verifier](doc/audit/2026-12-13/verify-release-native-a10a6085.py)
retain source, artifact and observation identities. Foreign binaries were
executed on their original CI hosts; this Linux audit independently checked
the bytes and observations. No full ACK build was run locally.

The `v0.1.0-rc.1` tag remains unpublished. The connected tools can publish
branches and merge PRs, but expose no tag-creation action. Command-line Git
has no authenticated push session, and the fallback browser is signed out.
The [publication handoff](doc/audit/2026-12-13/release-publication-a10a6085.md)
records the exact next action and subsequent download verification. The tag
workflow rebuilds the packages; its new files still require their own audit.
Signed remainder #352 and ELF32 correction #353 remain post-candidate work.

## 2026-12-13 — Frozen release Linux and Apple Silicon archives verified

The [partial rehearsal audit](doc/audit/2026-12-13/release-rehearsal-a10a6085-checkpoint.json)
keeps candidate `a10a60854d286d69be0cd4cef9a474de8de422db` fixed. Its
[actual Linux release SDK](doc/audit/2026-12-13/release-linux-sdk-a10a6085.json)
passes archive/manifest and all 928 installed-entry checks, retains 32
relocated links and 16 output-checked executions, and matches the 104-tool
runtime baseline. Fresh installed-tool replays pass all
[57 a65lod cases](doc/audit/2026-12-13/a65lod-release-sdk-a10a6085.json) and
[139 aslod cases](doc/audit/2026-12-13/aslod-release-sdk-a10a6085.json).

The downloaded Apple Silicon archive matches all 927 installed entries,
the arm64 driver/interpreter identities and all 16 native relocated execution
receipts. Those programs ran on the original Mac CI runner; the archive
identity and raw observations were independently checked from Linux.
The downloaded Linux target receipt has 16 passes, no failures and two
documented skips. The [checkpoint reports](doc/audit/2026-12-13/release-rehearsal-a10a6085-checkpoint-reports.json.gz)
retain the original metadata and native observations.

At the 12:20:27 UTC checkpoint, [rehearsal 49099645387](https://github.com/CrispStrobe/ack/actions/runs/49099645387)
remained in progress. Windows and Intel Mac packages and both remaining
target jobs were active. The Wasm package job had passed, but its archive
audit and the complete staged checksum/release-note inventory were pending.
No version tag or SDK release was published. Signed remainder #352 and
the ELF32 correction #353 remain separate post-candidate increments.

## 2026-12-13 — ELF32 converter integrated after SDK and five-host checks

[#353](https://github.com/CrispStrobe/ack/pull/353) merged at
`b03cb7a62233f66547a5094c0ec717cc0915eabc`. Exact head `4b2a418f`
passed all 122 steps in its [full push build](https://github.com/CrispStrobe/ack/actions/runs/49105491775)
and the [five-host source matrix](https://github.com/CrispStrobe/ack/actions/runs/49105510456).
The [downloaded host audit](doc/audit/2026-12-13/aelflod-five-hosts.json)
verifies the ZIP digests, measured ABIs, source identities and all 144
matching cases on each host (720 checks total). Linux and wasm32 used
fatal UBSan; Windows LLP64 and both macOS architectures also passed.

The [actual Linux SDK audit](doc/audit/2026-12-13/aelflod-installed-sdk.json)
binds all 928 installed entries to this source and verifies that the packaged
converter is the staged executable. A fresh replay of the actual package
passes all 144 cases and matches every host. The audit also retains the
hosted 32 relocated links / 16 output-checked executions and verifies the
104-tool runtime dependency baseline. The [host reports](doc/audit/2026-12-13/aelflod-five-hosts-reports.json.gz)
and [SDK reports](doc/audit/2026-12-13/aelflod-installed-sdk-reports.json.gz)
preserve the underlying evidence. The earlier preflight remains unchanged,
including its reproduced predecessor failures and valid compiler outputs.
This correction and signed remainder are post-candidate work; the frozen
`a10a6085` release rehearsal remains separate.

## 2026-12-13 — Signed remainder integrated after native and hosted gates

[#352](https://github.com/CrispStrobe/ack/pull/352) merged at
`0d778e24d7547862919eb4725bcda1e19d8f1e84` after exact head `dc8c431b`
passed its [full push build](https://github.com/CrispStrobe/ack/actions/runs/49101545296),
[native long32/long64 run](https://github.com/CrispStrobe/ack/actions/runs/49101590045)
and all ten relevant public Node/Chromium/Firefox/WebKit steps. The
[integration audit](doc/audit/2026-12-13/em64-rmi-integration.json) verifies
that the merge differs from the reviewed head only in the completed `aslod`
documentation checkpoint. The frozen `a10a6085` SDK candidate is unchanged.

The full interpreter now executes `RMI 8` with truncation-toward-zero remainder,
the dividend's sign and an exact zero for signed minimum rem minus one.
The narrow remainder helper also avoids host `LONG_MIN % -1` undefined behavior.
Checked/masked/unchecked execution preserves zero-divisor policy, returning
handlers, operand consumption, first-trap behavior and function-result invalidation.

The [downloaded native audit](doc/audit/2026-12-13/em64-rmi-native-and-hosted-steps.json)
verifies 345 checks and 336 retained image hashes per host, nine predecessor
refusals per host and nine independently recomputed groups of 289 operand
pairs. Both host widths agree on the images and expected bytes. Native scope
is EM22/24/44; the public runner executes EM22/44 and refuses EM24. The
[original reports and audit tools](doc/audit/2026-12-13/em64-rmi-native-and-hosted-steps.tar.xz)
retain source inventories, artifact identities and successful browser-step
observations separately from the wider Wasm job and its final per-engine
artifact audit, which were still pending when this merge was accepted.

## 2026-12-13 — ELF32 converter bounds and output preflight

The `aelflod` correction checks the actual ELF option widths and uses widened
section, alignment, symbol-offset and segment arithmetic before narrowing.
It also writes header padding for empty images, checks payload reads and
buffered writes, and preserves an existing destination until layout validation
has succeeded. The [scope and reproduction commands](doc/HOST-WIDTHS.md#elf32-field-and-segment-limits)
keep this increment separate from complete object metadata validation.

The [source-bound preflight](doc/audit/2026-12-13/aelflod-preflight.json)
passes 144 cases under fatal GCC UBSan. The actual predecessor SDK reproduces
eight failures: two overflowing memory spans, three truncated numeric fields,
an accepted option suffix, missing empty-image padding and an undetected short
payload. Nineteen valid predecessor controls pass the independent byte oracle.
Actual ACK outputs for six Linux ELF targets and three supported debugger
routes are byte-identical between original and corrected components; the
existing MIPS debugger warning is retained separately. The [full reports](doc/audit/2026-12-13/aelflod-preflight-reports.json.gz)
also retain a detected buffered stdout failure.

Only the converter component was rebuilt locally. The actual new SDK, full
push build and all five host profiles still require qualification before
integration. These conversion checks do not claim native execution, and the
frozen SDK candidate is unchanged.

## 2026-12-13 — All five hosted flat/i51 converter profiles verified

The remaining Linux fatal-UBSan job in the [host-width run](https://github.com/CrispStrobe/ack/actions/runs/49096430382)
passed. The [completed downloaded audit](doc/audit/2026-12-13/aslod-five-hosts-complete.json)
verifies all five artifact ZIP digests, the exact source hashes and identical
139-case dictionaries on Linux LP64, Windows LLP64, both macOS architectures
and Emscripten wasm32: 695 checks in total. Linux and wasm32 use fatal UBSan.
The [complete reports](doc/audit/2026-12-13/aslod-five-hosts-complete-reports.json.gz)
retain 51 exact outputs, 87 destination-preserving refusals and one removed
partial output per host. The synthetic PR checkout has the same complete
tree as reviewed head `a10a6085` and integrated merge `1172fc86`.

This closes the separately pending hosted component matrix. The earlier
four-host checkpoint below and its original files remain unchanged. The
actual installed SDK acceptance and frozen release-package qualification
remain separate; this audit does not move the release candidate.

## 2026-12-13 — Flat/i51 limits integrated and replacement SDK candidate frozen

[#351](https://github.com/CrispStrobe/ack/pull/351) merged at
`1172fc86729af4e40c9c444c9942474e66be47b5`. Its complete tree,
`9834a041f4f6713aec88b85035db3b198db9319f`, is identical to tested head
`a10a60854d286d69be0cd4cef9a474de8de422db` and the synthetic PR checkout.
The exact head's [full push CI](https://github.com/CrispStrobe/ack/actions/runs/49096412791)
passed all 120 Linux steps. The [downloaded SDK audit](doc/audit/2026-12-13/aslod-installed-hosted.json)
verifies the actual archive, manifest, all 928 installed entries, 32 relocated
links and 16 output-checked executions. Its 104-tool runtime scan retains
the `GLIBC_2.34` maximum and ten EGO passes requiring `libconfig.so.9`.

All 139 `aslod` cases pass against the installed SDK: 51 exact valid outputs,
87 refusals preserving an existing destination, and one truncated-input
failure that removes its partial output. The same SDK passes all 45 i51
RAM-boundary cases and five platform contracts. The [retained SDK reports](doc/audit/2026-12-13/aslod-installed-hosted-reports.json.gz)
bind these checks to the distributed executable and source hashes.

The [five-profile acceptance](doc/audit/2026-12-13/aslod-profile-acceptance.json)
compares complete case dictionaries from the actual Linux SDK, local Linux
fatal UBSan, Windows LLP64, Intel macOS, Apple Silicon macOS and Emscripten
wasm32 with fatal UBSan. All 139 results match. The [hosted source-matrix audit](doc/audit/2026-12-13/aslod-five-hosts.json)
verifies four downloaded host ZIPs and 556 checks; its separate Linux
sanitizer job was still queued at the final observation. That additional
matrix repetition is recorded as pending, rather than describing the whole
workflow as complete. The [four full reports](doc/audit/2026-12-13/aslod-five-hosts-reports.json.gz)
and the source-bound preflight below preserve the independent acceptance scopes.

The immutable branch `ci/release-rehearsal-rc1-a10a6085` selects the tested
head, an ancestor of main with the identical integrated tree. A [fresh release
rehearsal](https://github.com/CrispStrobe/ack/actions/runs/49099645387) now
includes the converter correction. The [candidate record](doc/audit/2026-12-13/release-candidate-a10a6085.json)
keeps full-CI acceptance separate from release-package qualification. The
new staged inventory, native receipts and actual release SDK replays of
57 `a65lod` and 139 `aslod` cases remain required before the version tag.
The previous `69d985b4` branch and receipts remain unchanged. No SDK version
tag was created, and later audit-only documentation does not move this candidate.

## 2026-12-13 — Superseded AArch64 source PR closed; native qualification retained

[#312](https://github.com/CrispStrobe/ack/pull/312) is closed as superseded,
without merging its stale branch. The [13-file source audit](doc/audit/2026-12-13/r6-supersession.json)
compares its original `222b912c` head with prototype `b439cc11`: nine files
are identical and four retain the original changes with later additions.
Catalog/build-isolation changes were adopted through `20e73d52`; `80bb05d7`
retains the opt-in workflow policy. The three DOS386 files are already on
both main and the prototype through #330 at `2807b4f3`.

This closes the redundant source PR, not the native execution milestone.
The original head passed [full push CI](https://github.com/CrispStrobe/ack/actions/runs/49007268420)
and the [Linux high-pointer check](https://github.com/CrispStrobe/ack/actions/runs/49007273428/job/150762774942).
Both Apple Silicon attempts were cancelled without any executed step. The
earlier native success at `9c707c9d` predates the newer runtime. R-6 now points
to a manual `runner=apple-silicon` dispatch on the selected current prototype;
the `ci:aarch64` label requests Linux only. No prototype is promoted to the SDK.

## 2026-12-13 — Frozen candidate Linux release archive independently verified

The [full push build](https://github.com/CrispStrobe/ack/actions/runs/49093103738)
at frozen revision `69d985b4` passed all 119 Linux steps. The separate
[release rehearsal](https://github.com/CrispStrobe/ack/actions/runs/49093104589)
also completed its Linux packaging job. The [actual release SDK audit](doc/audit/2026-12-13/release-linux-sdk-69d985b4.json)
verifies both downloaded ZIP digests, the tarball and manifest, source/tree
identity, version `0.1.0-rc.1` and all 928 installed entries against the
relocation receipt. It retains 32 successful links and 16 output-checked
executions with original staging hidden. A fresh scan of all 104 ELF tools
matches the manifest, with maximum `GLIBC_2.34` and ten EGO passes requiring
`libconfig.so.9`; the hosted loader check passed.

The [installed release converter replay](doc/audit/2026-12-13/a65lod-release-sdk-69d985b4.json)
passes all 57 `a65lod` cases: 18 exact outputs and 39 refusals preserving
existing output. The [package reports](doc/audit/2026-12-13/release-linux-sdk-69d985b4-reports.json.gz)
and [converter reports](doc/audit/2026-12-13/a65lod-release-sdk-69d985b4-reports.json.gz)
retain their original identities. This is the actual release tarball, separate
from the earlier full-CI SDK and from the newer `aslod` implementation. It
does not qualify later source or the full multi-host staged release inventory.
No SDK version tag was created by this checkpoint.

## 2026-12-13 — Flat and i51 converter limit correction

`aslod` now parses `-l`, `-m` and `-i` as complete unsigned 32-bit target
constants, decodes disk fields without signed host shifts, and widens section
endpoints and image-size arithmetic before adding. The flat image limit counts
alignment padding before DATA. ROM images preserve the packed DATA/IDATA
copies, and zero still disables an individual limit. Invalid options, headers,
section sizes, alignments and limits preserve an existing destination; stream
errors are reported and partial named output is removed.

The [source-bound preflight](doc/audit/2026-12-13/aslod.json) retains five
actual predecessor failures: a wrapped limit, an aligned image-size undercount,
a wrapped RAM endpoint, a zero-alignment fault and excessive initialized TEXT
bytes. The updated component passes 139 cases under fatal GCC UBSan and all
139 cases in a separate copy of the downloaded `69d985b4` SDK with only the
converter replaced. The installed predecessor passes 23 valid-output controls;
an independent 120-layout byte comparison agrees between original/current
components and a Python oracle. Both comparison components use fatal UBSan.
The existing i51 suite passes all 45 RAM-boundary cases and five platform
description contracts using the component-overlay SDK. A buffered stdout
write failure is also detected. The [complete reports](doc/audit/2026-12-13/aslod-reports.json.gz)
retain source, executable, fixture and output hashes and the original failures.

Only the converter component was rebuilt locally. At this preflight checkpoint,
full push CI, five-host acceptance and the actual new installed SDK replay
were still required; their completed integration is recorded above.
The [operation notes](doc/HOST-WIDTHS.md#flat-and-i51-image-limits) keep this
width/limit increment separate from complete object-file metadata validation.

## 2026-12-13 — Frozen integrated SDK candidate

After #349 and #350 merged, the release-preparation commit
`69d985b404fc510942afd07c20079e5dc437d1f6` added the intended release notes,
current roadmap and source-bound qualification records. Its tree is
`2f02717be7be92168010d8ec0be38deed4701506`. The immutable rehearsal branch
`ci/release-rehearsal-rc1-69d985b4` points to that exact revision.

The [09:32 UTC checkpoint](doc/audit/2026-12-13/release-candidate-69d985b4.json)
records the queued [full push build](https://github.com/CrispStrobe/ack/actions/runs/49093103738),
[SDK rehearsal](https://github.com/CrispStrobe/ack/actions/runs/49093104589)
and [main target matrix](https://github.com/CrispStrobe/ack/actions/runs/49093103787).
Its complete archive inventory, runtime compatibility, relocated execution
receipts and installed 57-case converter replay still require verification.
No SDK tag was created. Later audit-only documentation commits retain this
candidate; only a correction to the released product or packaging selects
a replacement source.

## 2026-12-13 — Corrected SDK packages verified and a release blocker isolated

The [replacement rehearsal](https://github.com/CrispStrobe/ack/actions/runs/49075856193)
at `81a75f95` completed every native builder, all three target jobs, Wasm
and staging. The [complete downloaded audit](doc/audit/2026-12-13/release-rehearsal-linux-baseline-complete.json)
verifies all 19 staged checksums, four native identities, both Wasm packages,
rendered release notes and complete inventory coverage. Linux's 104 actual
ELF tools require at most `GLIBC_2.34` and use `libconfig.so.9` for the ten
EGO passes. The Linux and two macOS relocation receipts bind all installed
files to their archives and preserve 64 compile checks and 48 output-checked
executions with original staging hidden. The downloaded target receipts
also retain Linux 16 pass/0 fail/2 skips, macOS 4 pass/0 fail/1 skip, and
all 13 output-checked native Windows programs with validated PE32 images.
The [compressed source-bound reports](doc/audit/2026-12-13/release-rehearsal-linux-baseline-complete-reports.json.gz)
and [replay script](doc/audit/2026-12-13/verify-sdk-rehearsal.py) retain the
independent audit. Local smoke executions pass; the local loader check
correctly reports the absent external libconfig runtime. The hosted
104-tool loader check passes with that runtime installed.

The later [integrated rehearsal](https://github.com/CrispStrobe/ack/actions/runs/49084490869)
at `67e828da` includes signed CII and the baseline correction. Its
[08:24 UTC checkpoint](doc/audit/2026-12-13/release-rehearsal-67-checkpoint.json)
verifies the downloaded Linux archive and all 32 compile/16 execution
receipts. The Apple Silicon job passed, but this checkpoint records job,
step and artifact provenance only, without re-auditing those Mac archive
bytes. Other jobs were pending or running; no complete staged inventory
was available. [Raw retained reports](doc/audit/2026-12-13/release-rehearsal-67-checkpoint-reports.json.gz)
preserve that exact scope.

The downloaded Linux SDK also reproduces the nonzero-base `a65lod` checksum
bug: `:01800000EA15` has a nonzero byte sum, whereas the required record is
`:01800000EA95`. This is a product failure despite successful package and
runtime checks. Both earlier sources are withheld from final publication;
the corrected writer is now merged in #350. Qualify the final integrated source
instead. No SDK tag or
versioned release was created by these audits.

## 2026-12-13 — Signed division and 6502 image-writer qualification

[Signed division #349](https://github.com/CrispStrobe/ack/pull/349) merged at
`59ad1349` after qualification of head `9b237080`. The merge has the exact
qualified source tree `ad8cf86b`. It adds full-EM `DVI 8` on EM22/24/44. Division uses unsigned
magnitudes, truncates toward zero and preserves checked overflow, SIM recovery,
returning trap handlers and function-result invalidation. `RMI 8` remains
separate. The [local audit](doc/audit/2026-12-13/em64-dvi-local.json)
records 2,695 checks over 2,244 runtime images, including the eight earlier
arithmetic suites and initializer-parser controls. A separate fatal-UBSan interpreter passed all 363 DVI checks
and 354 images. Nine identical images are refused by the pre-DVI interpreter.
The [original reports](doc/audit/2026-12-13/em64-dvi-local-reports.tar.xz)
preserve the component build, generated-header and SDK provenance. This archive
contains reports rather than all generated images; each image was hashed
before the reports were retained.

The exact-head [full push build](https://github.com/CrispStrobe/ack/actions/runs/49085407270)
passed all 119 steps. Both [native-width jobs](https://github.com/CrispStrobe/ack/actions/runs/49085429802)
passed 2,947 checks and 2,244 runtime images each, including 363 DVI checks
and nine predecessor refusals. The downloaded images and expected results
match across long32, long64 and the local preflight. All nine exact64
replay steps in the [public Wasm job](https://github.com/CrispStrobe/ack/actions/runs/49085429890)
passed through Node, Chromium, Firefox and WebKit before merge. Native EM24
is covered; public EM24 remains an explicit refusal. The broader Wasm job
and its later artifact audit are separate from that completed operation scope.
The [hosted receipt](doc/audit/2026-12-13/em64-dvi-hosted.json) and
[retained reports](doc/audit/2026-12-13/em64-dvi-hosted-reports.tar.xz)
verify the downloaded full-push/native images and preserve the successful
public-step metadata. At this checkpoint the wider Wasm job is still running
its language/target matrix; its final artifact has not been uploaded for
independent package/image comparison.

The host-width audit reproduced two `a65lod` defects in the SDK from
`81a75f95`. At the normal 0x8000 base, `-x` emitted `:01800000EA15` for a
single EA byte; the correct checksum is 95. Both `-b 0x100008000` and
`-l 0x100008000` silently narrowed to 0x8000 on LP64, while junk suffixes
were also accepted. The initial [#350](https://github.com/CrispStrobe/ack/pull/350)
candidate at `f9dd14ae` adds numeric endpoint/range checks and a nonempty 16-bit window
before creating output, and calculates checksums from the emitted absolute
address. Its five-host image suite adds 45 cases to the existing 57; all
102 passed locally under fatal UBSan, and the same new regression rejects
the installed predecessor's invalid checksum. Native and wasm32 acceptance
remain tied to the hosted receipts.

The [installed SDK replay](doc/audit/2026-12-13/a65lod-installed-sdk-f9dd14ae.json)
verifies the actual Linux archive from the successful [full push build](https://github.com/CrispStrobe/ack/actions/runs/49085700810)
at `f9dd14ae`. Its packaged `bin/a65lod` passes all 45 new cases: 16 valid
images and 29 refused inputs that preserve the existing output. The default
HEX record is now `:01800000EA95`. This uses the distributed binary without
rebuilding it; [retained reports](doc/audit/2026-12-13/a65lod-installed-sdk-f9dd14ae-reports.json.gz)
bind the ZIP, archive, tool, source-pinned harness and observed outputs.
The [historical audit script](doc/audit/2026-12-13/verify-a65lod-sdk-f9dd14ae.py)
is retained unchanged for hash attribution; its paths describe the original
audit environment rather than a portable command-line interface.

The initial [wasm32 host job](https://github.com/CrispStrobe/ack/actions/runs/49085718867/job/150990569445)
then exposed a libc difference: its `strtoul` consumes bare `0x` as zero.
The first parser consequently reached a section-window refusal instead of
rejecting the malformed number. The [superseded host audit](doc/audit/2026-12-13/a65lod-f9dd14ae-wasm-failure.json)
and [original reports](doc/audit/2026-12-13/a65lod-f9dd14ae-reports.json.gz)
retain that failed Wasm path alongside the three successful native profiles.
The revised candidate `76f563f8` explicitly
requires a hex digit after the prefix, accounting for an optional plus sign
and leading whitespace. Its 114-case local fatal-UBSan run includes 57
`a65lod` cases: 18 valid outputs and 39 refusals preserving existing output.
The earlier 45-case installed-SDK receipt remains evidence for `f9dd14ae`
on Linux; it does not qualify the revised source or the failed Wasm path.

The revised head's [full push build](https://github.com/CrispStrobe/ack/actions/runs/49089656811)
passed all 119 steps. Its separate [installed SDK replay](doc/audit/2026-12-13/a65lod-installed-sdk-76f563f8.json)
passes all 57 source-pinned converter cases against the distributed Linux
binary, including every bare-prefix variant. The [original reports](doc/audit/2026-12-13/a65lod-installed-sdk-76f563f8-reports.json.gz)
bind the ZIP, archive, embedded source tree, converter hash and all captured
calls. The [portable helper](doc/audit/2026-12-13/verify-a65lod-sdk.py) and
[invocation notes](doc/audit/2026-12-13/a65lod-sdk-replay.md) support replay
with explicit repository, artifact-directory and immutable-source arguments.

[#350](https://github.com/CrispStrobe/ack/pull/350) merged at `1e160f37`
after the corrected [five-host gate](https://github.com/CrispStrobe/ack/actions/runs/49089662492)
passed. The [downloaded audit](doc/audit/2026-12-13/a65lod-five-hosts.json)
verifies all five ZIP digests and 114 matching case results per host: Linux,
wasm32, Apple Silicon, Intel Mac and Windows. Linux and wasm32 used fatal
UBSan. The original 57 BIN/HEX/UF2 cases remain unchanged; the 57 converter
cases also match the installed Linux SDK replay. HEX line endings are
normalized; binary and UF2 receipts hash raw bytes. The [retained reports](doc/audit/2026-12-13/a65lod-five-hosts-reports.json.gz)
include the original ZIPs, metadata, logs and case results.

Both increments received independent source/test review. Their remote Git
trees match the local candidates exactly. They modify disjoint paths, and
the combined merge tree `116386c1` matches the independently computed clean
merge. The [integration receipt](doc/audit/2026-12-13/source-integration-gates.json)
binds both full push gates, scoped host checks and actual merge parents/trees.
The package rehearsal
at `67e828da` predates these fixes; its successful checks do not qualify them
or the broken predecessor HEX route for publication.

## 2026-12-13 — Integrated rehearsal exposed Linux runtime drift

The [integrated SDK rehearsal](https://github.com/CrispStrobe/ack/actions/runs/49030374270)
completed at `3371f474`, including native packages, Wasm, target jobs and staging.
The [downloaded audit](doc/audit/2026-12-13/release-rehearsal-integrated.json)
verifies all 19 staged checksum entries, complete inventory coverage and native
package identities. Independently checking the actual Linux binaries exposed
`libconfig.so.11` and an interpreter
requirement for `GLIBC_2.42`; the staged release notes specify `libconfig.so.9`.
The runtime compatibility check excluded this rehearsal from publication
despite the successful workflow and structural inventory checks.

The release workflow's `ubuntu-latest` builder drifted from the full C/C++
workflow's `ubuntu-24.04` baseline. [#348](https://github.com/CrispStrobe/ack/pull/348)
pins that builder and adds `--linux-release-baseline` to both Linux package
commands. The gate rejects actual ELF requirements above `GLIBC_2.34` or a
libconfig SONAME other than `libconfig.so.9` before opening the archive.
All 14 runtime tests, 35 package tests and four independent real-SDK CLI
checks passed. The original incompatible artifact is refused for both
dependency mismatches without producing payloads; the earlier SDK is accepted.
The correction merged at `67e828da` after its [full push gate](https://github.com/CrispStrobe/ack/actions/runs/49075834325)
passed on `81a75f95`. The [new rehearsal](https://github.com/CrispStrobe/ack/actions/runs/49075856193)
at that source remains required before SDK publication. It includes MLI/SLI
but predates the CII merge; its receipts cannot qualify later combined main.
No SDK tag was pushed. The original failed rehearsal at `3371f474` includes
#335 and #345 and predates all three new signed-operation increments.

The [fixed full-CI SDK audit](doc/audit/2026-12-13/linux-release-baseline-hosted.json)
verifies both downloaded ZIP digests and the archive/manifest identity at
`81a75f95`. Fresh ELF scanning finds 104 tools requiring at most `GLIBC_2.34`,
with ten EGO passes requiring `libconfig.so.9`. Hosted relocation passed
32 links, 16 executions and the installed 104-tool loader check with original
staging hidden and restored. Two local EM44 smoke runs passed; the installed
checker correctly detected the locally absent libconfig runtime. This receipt
does not claim that later combined main was rebuilt or that the separate
release rehearsal has completed. Its snapshot preserves the remaining job
states and available artifact IDs for the next audit.

## 2026-12-13 — Signed multiplication and left shift integrated

[#344](https://github.com/CrispStrobe/ack/pull/344) merged at `4d2e813f`, then
[#346](https://github.com/CrispStrobe/ack/pull/346) at `f58cee90`. Full EM22/24/44
now execute `MLI 8` and `SLI 8`, preserving checked overflow, masked and
unchecked wrapping, and the signed shift-count recovery policy. The shared
negative-word decoder correction is included. The bounded EM44W admission
policy remains separate.

| PR head qualified before merge | Full push C/C++ CI | Native long32/long64 | Pinned Wasm/browser |
| --- | --- | --- | --- |
| #344 `41bdf1c5` | [49031824709](https://github.com/CrispStrobe/ack/actions/runs/49031824709) | [49031829561](https://github.com/CrispStrobe/ack/actions/runs/49031829561) | [49031829490](https://github.com/CrispStrobe/ack/actions/runs/49031829490) |
| #346 `25688890` | [49032037657](https://github.com/CrispStrobe/ack/actions/runs/49032037657) | [49032041532](https://github.com/CrispStrobe/ack/actions/runs/49032041532) | [49032041600](https://github.com/CrispStrobe/ack/actions/runs/49032041600) |

Every linked workflow passed. The native-width jobs executed the new operation
suites, and the pinned Wasm workflows passed their Node and three-browser
steps. The full push builds also passed package and standalone-runner
qualification. These results qualify the stated PR heads; the earlier local
and supplementary Emscripten 3.1.69 receipts retain their original scope.

The SDK rehearsal at `3371f474` predates both signed operations. No SDK tag
was created by these merges. Signed divide and remainder remain separate
increments. [#347](https://github.com/CrispStrobe/ack/pull/347) subsequently
merged at `6f6384da` after its synchronized head `c3b64bf9` passed the
[full push gate](https://github.com/CrispStrobe/ack/actions/runs/49075243587),
including all 119 Linux steps. This integrates signed `CII` widening/narrowing
and both optimizer corrections while preserving the MLI/SLI suites and the
remaining `DVI`/`CUI` refusal controls.
The earlier `1457c22d` head passed its own full push, native-width and pinned
browser workflows before synchronization.

The combined [local preflight](doc/audit/2026-12-13/em64-combined-integration.json)
passed all eight exact64 commands: 2,128 checks and 1,686 executable images.
Only the combined interpreter was rebuilt; encoder, assembler and corrected
optimizers came from the verified `1457c22d` SDK. All tracked source files
matched tree `55af9b96`, every image digest verified, and the seven untracked
audit files remained unchanged throughout. Local `d36b0809` and published
`c3b64bf9` have the same complete tree and parents. The [full reports and
images](doc/audit/2026-12-13/em64-combined-integration-reports.tar.xz) preserve
the original source state. The new [native long32/long64 gate](https://github.com/CrispStrobe/ack/actions/runs/49075248273)
also passed. The full push gate passed on that exact head; all eight public
Node and three-browser exact64 steps also passed, with the wider Wasm workflow
still completing its separate target checks at this checkpoint.
The [hosted integration audit](doc/audit/2026-12-13/em64-hosted-integration.json)
retains the successful full-push receipt, both native-width artifacts and
cross-width image/oracle comparisons. Each native profile passed 2,584 checks
and 1,890 image entries, including rotations and predecessor controls. All
1,890 pairs agree across widths; the 1,686 overlapping local/hosted pairs
also agree. The actual merge has the same tree as all three tested checkouts.

## 2026-12-13 — EGO reader and host replay acceptance completed

The [EGO reader's five-host workflow](https://github.com/CrispStrobe/ack/actions/runs/49026333440)
completed, including Apple Silicon job `150799607071`. The [final audit](doc/audit/2026-12-13/ego-five-hosts.json)
verifies the size and SHA-256 of every downloaded ZIP, all reader source hashes,
and 84 successful cases per host: 420 results on Linux, wasm32, both Macs and
Windows. The 83 host-independent cases agree exactly. The huge-member case
correctly reports truncated data on LP64 and the earlier host-offset refusal
on LLP64/wasm32. Apple Silicon and Intel macOS receipts are byte-identical.
Linux and wasm32 used sanitizers. This closes the focused EGO reader acceptance;
other unchecked host-pointer and file-position conversions remain open.

The [current HP-7 run](https://github.com/CrispStrobe/ack/actions/runs/49016397946)
also completed. Its Apple Silicon retry `150813848429` was downloaded together
with the original Linux reference. ZIP, package and manifest hashes verify.
Fresh `--require-audit --rerun` execution passed 612 comparisons and 156 images
for Linux, plus 468 comparisons and 114 images for Apple Silicon. Both fresh
receipts are byte-identical to their CI originals, and the checker dependency
blobs match the earlier qualified checker.

The [complete four-native-host set](doc/audit/2026-12-13/hp7-four-consumers.json)
combines those 1,080 fresh comparisons and 270 executions with the previously
verified Intel Mac and Windows consumers, totaling 1,698 comparisons and
441 executions. Windows remains EM44-only; Linux and both Macs cover CP/M.
The tested checkout is `01ed30f4`, with the exact reference package retained.
This replays saved native outputs in Node and does not rebuild or qualify
later compiler revisions. The original audits and new compact receipts are
preserved separately.

## 2026-12-12 — Signed conversion and optimizer stack effects

The independent [P0-5 `CII` increment](doc/EM64-SIGNED-CONVERSIONS.md)
adds exact eight-byte signed widening and narrowing to EM22/24/44 while
preserving byte and halfword source semantics. It checks each width before
reading the value, sign-extends with unsigned bits, and preserves checked
conversion traps and masked/unchecked truncation.

The regression derives 1,024 value/width oracle pairs across 32 profiles.
Its native and fatal-UBSan runs each passed 579 checks over 558 images,
including nine identical-image predecessor refusals. The six exact64 CI
commands passed 1,744 checks over 1,293 runtime images. All 98 bounded EM44W
startup checks passed under UBSan. A supplementary Emscripten 3.1.69/public
Node replay passed 364 executions, 194 EM24 refusals and four result/state
controls, including 24 validated conversion-error cores. The new fixtures exposed two optimizer
problems: removing a wide conversion before a smaller store discarded
remaining stack bytes; folding EM44 `CII 4 → 8` into `LDC` produced an
unsupported instruction. Both fixes preserve the established narrow folds.
Illegal-width identity, roundtrip and related folds now retain their trap.
Holding the candidate interpreter fixed, all 16 old-optimizer partial-store
images fail with status 41 while their corrected counterparts return zero.
The [retained archive](doc/audit/2026-12-12/em64-cii-reports.tar.xz) includes
the original failed literal fold, complete reports and CII fixture images.

The source-bound [qualification record](doc/audit/2026-12-12/em64-cii.json)
keeps the normal, sanitizer, predecessor and existing-suite results separate.
Only interpreter and compact-optimizer components are rebuilt locally;
the encoder and assembler come from the verified `0212fd25` SDK. Full push
CI, native long32 and the pinned browser matrix remain integration gates.
The candidate does not enlarge EM44W admission or implement `CUI`/`CIU`.

## 2026-12-12 — Signed left shift and combined exact64 preflight

[#346](https://github.com/CrispStrobe/ack/pull/346) adds `SLI 8` to classic
EM22/24/44 with checked overflow, masked wrapping and bounded shift-count
recovery. Its negative-count tests also exposed an undefined signed shift
in the shared word reader. The corrected decoder preserves signed arithmetic
on both long32 and long64 hosts.

The new suite derives 430 value/count pairs from Python integer and byte
oracles. It passed 246 checks over 237 images normally and with fatal GCC
UBSan, including nine genuine predecessor failures. A supplementary
Emscripten 3.1.69/public Node run passed 159 executions, 78 required EM24
refusals and four result/state controls. The candidate retains its full
native and supplementary Wasm evidence, including original source identities.

The [combined preflight](doc/audit/2026-12-12/em64-combined-preflight.json)
joined main `e156df0f`, corrected multiplication `7436b94c` and left-shift
source `9129d17` at local commit `61ec60d0`. All seven exact64 CI commands
passed: 343 parser cases and 1,215 interpreter checks, covering 1,128
runtime-image entries. The production C merged cleanly. The three workflows
needed both adjacent suite steps, artifact paths and separate browser loops
preserved. Their YAML and affected shell bodies parse successfully.

Only the interpreter component was rebuilt locally against the retained
SDK at `0212fd25`. This verifies local compatibility; full push CI, native
long32 and the pinned browser matrix remain separate gates. Merge #344
before #346 after their required gates pass.

The final #346 candidate includes synchronized #344 head `41bdf1c5` and
current main `75e4c33f`, while
its PR base remains `main`. The [head mapping](doc/audit/2026-12-12/em64-combined-head.json)
verifies that all code, tests and workflows still match the tested combined
tree. The latest host receipts and candidate wording are retained from main.

## 2026-12-12 — Signed full-EM multiplication candidate

At implementation checkpoint `7436b94c`, the full interpreter executes
`MLI 8` on EM22, EM24 and EM44. Checked
classic images raise integer overflow; masking that trap or disabling the
TEST flag preserves the low eight product bytes. The bounded EM44W path
keeps its existing checked behavior. Host multiplication uses unsigned bits.

The [new gate](doc/EM64-SIGNED-MULTIPLICATION.md) passed 165 checks over
156 images, including nine predecessor refusals, with both the normal
Linux interpreter component and a fatal-UBSan build. The existing exact64
suite passed 253 checks over 237 images. The separate EM44W startup/argv
suite passed 48 checks. Compiler and optimizer tools came from the verified
SDK at `0212fd2580b1c00ae605520ba2b2652a82dafafd`; only the interpreter
component was rebuilt. The reports retain those identities. These are local
checks; hosted builds and pinned browser-package qualification remain separate.
A supplementary Emscripten 3.1.69 build at `62704b34` passed 105 public Node
executions, 51 EM24 refusals and four controls. The [audit](doc/audit/2026-12-12/em64-mli.json)
keeps its 32-bit-long toolchain, native input reports and source checkpoint separate.

## 2026-12-12 — Host replay and EGO reader integrated

[#335](https://github.com/CrispStrobe/ack/pull/335) merged at `1dce14bb`
after the full [push C/C++ CI](https://github.com/CrispStrobe/ack/actions/runs/49016392653)
passed at `aaa0f4e4`. Its clean merge onto `edadeb2e` also passed all 84
malformed-report and virtual-filesystem controls. Linux now saves its own
replay receipt, and consumers check that receipt as well as their own.
The [downloaded Linux, Intel Mac and Windows reports](doc/audit/2026-12-12/hp7-current-consumers.json)
passed 1,230 file comparisons and 327 fresh image executions using the original
Wasm package. All saved CI receipts agree; Windows differs only in text
line endings. Windows remains EM44-only. These artifacts retain their tested
merge checkout `01ed30f4`; they do not represent a new compiler build at `1dce14bb`.

[#345](https://github.com/CrispStrobe/ack/pull/345) merged at `3371f474`
after the full [push C/C++ CI](https://github.com/CrispStrobe/ack/actions/runs/49026131749)
passed at `9142e9f8`. The clean merge onto `1dce14bb` passed all
[84 actual-source archive checks](doc/audit/2026-12-12/ego-main-integration.json)
with fatal GCC UBSan and reproduced the three predecessor faults. EGO now
decodes signed archive fields explicitly, checks file extents and offsets,
keeps member EOF stable, and parses string metadata without hanging.
Its separate five-host matrix and the current HP-7 Apple Silicon consumer
remain open qualifications. The integrated trees match the local merge checks.
The cancelled HP-7 Apple Silicon job was retried as `150813848429` after
the Intel Mac job finished; that retry remains pending at this checkpoint.

The [four available EGO host receipts](doc/audit/2026-12-12/ego-four-hosts.json)
passed 84 cases each on Linux LP64, wasm32, Intel macOS and Windows LLP64.
All ZIP identities and source hashes verify. Of the 84 cases, 83 have the
same results on all four hosts. A deliberately huge member is refused
everywhere: LP64 reports truncated data, while long32 hosts detect the file
offset limit first. Linux and wasm32 used sanitizers. Apple Silicon remains
pending; these 336 results do not complete its five-host acceptance.

## 2026-12-12 — Classic image writers verified on five hosts

The [#334 host-width workflow](https://github.com/CrispStrobe/ack/actions/runs/49016398807)
completed on Linux LP64, wasm32, Intel macOS, Apple Silicon and Windows LLP64.
All five ZIP sizes and SHA-256 digests verify. The
[saved receipt comparison](doc/audit/2026-12-12/host-images-five-hosts.json)
agrees on all 57 converter cases per host: 17 BIN, 18 HEX and 22 UF2 cases,
or 285 hosted results. BIN and UF2 compare raw bytes; HEX normalizes CRLF.
The six converter/test source blobs also match the checked main revision.

The same reports agree on 118 linked images and 12 refusal results per host,
serialized field bytes and symbol displays. This closes the classic
image-writer subtask. Other host-width conversions and EGO's new archive
reader keep their separate acceptance work.

## 2026-12-12 — Completed release rehearsal and macOS archives

The [rehearsal at `81b5c7ce`](https://github.com/CrispStrobe/ack/actions/runs/49014391829)
completed all four native packages, Wasm, three target jobs and staging.
Publication and upload were correctly skipped. The
[final staged archive audit](doc/audit/2026-12-12/release-rehearsal-complete.json)
verifies all 18 checksum entries, complete inventory coverage and an empty
optional-assets omission list. `target-matrix.txt` is included. This older
revision predates release-note staging, so it has no `RELEASE-NOTES.md`.

For each Mac archive, the audit reconstructs all 927 installed-file identities,
checks the actual Mach-O driver architecture, version `0.1.0-rc.1`, source
record and executable digests, and verifies the retained native test logs.
Original staging was hidden during the relocated tests and restored afterward.
Each Mac passed 16 C/Pascal/Modula-2/BASIC executions on EM22 and EM44 at
default optimization and `-O6`, for 32 native executions altogether.

These are verified records of execution on the original Mac runners, not
new local Mach-O executions. The relocation jobs used different source paths;
their Pascal and Modula-2 image hashes differ, and the images were not retained
for a byte-level comparison. Their execution results all pass. Cross-host
byte reproducibility remains the separate HP-7 gate.

The standalone [Wasm publication](https://github.com/CrispStrobe/ack/actions/runs/49020155229)
also passed, producing [the package at `77307c1b`](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-77307c1b76adce6d862971824382d7783385637c).
The SDK prerelease still needs a rehearsal of the selected integrated main
revision, including the later Linux runtime checker and staged release notes.
The new [integrated rehearsal](https://github.com/CrispStrobe/ack/actions/runs/49030374270)
is queued at `3371f474`, through the opt-in branch
`ci/release-rehearsal-integrated-3371f474`. It includes #335 and #345 and
publishes nothing. The SDK tag remains unpushed while that run is pending.

## 2026-12-12 — Signed multiplication CI expectation corrected

The first full build of [#344](https://github.com/CrispStrobe/ack/pull/344)
failed because the unsigned suite still expected `MLI 8` to be unsupported.
The identical failing image reproduced locally. Commit `7436b94c` changes
that negative control to the still-unsupported `DVI 8`, matching the values
suite. All six exact64 CI commands then passed locally: 343 parser cases and
978 interpreter checks covering 891 runtime-image entries. The
[candidate receipt](https://github.com/CrispStrobe/ack/blob/7436b94cf7e44d70b58a1e0610d5fcdb0c2fa1e2/doc/audit/2026-12-12/em64-mli-ci-regression.json)
keeps the reused SDK/interpreter identities and failed CI artifact separate.
The implementation and corrected regression remain at `7436b94c` after
synchronization with current main. The synchronized PR head requires its own
successful full push C/C++ CI run before integration.

## 2026-12-12 — Release source validation and Wasm packages

[#333](https://github.com/CrispStrobe/ack/pull/333) merged at `77307c1b`
after the full [push build](https://github.com/CrispStrobe/ack/actions/runs/49014391964)
and [PR quick gate](https://github.com/CrispStrobe/ack/actions/runs/49014426874)
passed at `81b5c7ce`. The [rehearsal](https://github.com/CrispStrobe/ack/actions/runs/49014391829)
passed Windows and Wasm packaging and all three target-matrix jobs.
Its called Wasm workflow correctly skipped publication. Linux and macOS
SDK packaging and final staging remain pending at this checkpoint.

[#338](https://github.com/CrispStrobe/ack/pull/338) merged at `4b88a0ae`
after its full [push build](https://github.com/CrispStrobe/ack/actions/runs/49017387408)
passed. The smaller PR quick job was still queued. On the merged revision,
the [release workflow](https://github.com/CrispStrobe/ack/actions/runs/49021738977)
correctly skipped ordinary main-branch work, while the standalone
[target matrix](https://github.com/CrispStrobe/ack/actions/runs/49021738956) remained scheduled.

The [download verification](doc/audit/2026-12-12/release-wasm.json) passed
all nine checksums and both package inventories.

| Package | Files | Decoded virtual files | Stage paths |
| --- | ---: | ---: | ---: |
| Full | 166 | 607 | 71 |
| External | 55 | 39 | 16 |

The external package covers six targets. Its 30 fresh checks passed in Node,
using QEMU for Linux i386. PC86 and DOS checks cover structure and linking.
This local replay omitted native compiler comparison and browser checks.
The package evidence is bound to `81b5c7ce`. The integrated revision
`77307c1b` requires its own qualification.
The existing standalone [Wasm publication workflow on main](https://github.com/CrispStrobe/ack/actions/runs/49020155229)
is pending. No `v0.1.0-rc.1` tag has been pushed.

The [native rehearsal audit](doc/audit/2026-12-12/release-native.json)
verified the Windows installer bytes and source manifest, plus the retained
results from all three target jobs.

| Target job | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| Linux suites | 16 | 0 | 2 |
| Intel macOS suites | 4 | 0 | 1 |
| Native Windows PE32 fixtures | 13 | 0 | 0 |

Linux skipped the missing `linuxarm` test script and the Wine route. The
separate native Windows job passed its 13 fixtures. macOS skipped CP/M.
The audit preserves source records marked dirty by generated logs and
verifies their tracked source hashes. The Windows target ZIP associates
its source through GitHub metadata and has no embedded source receipt.
These checks preserve SDK installation, relocation and physical-device
qualification as separate work.

The current [#335 Linux reference](doc/audit/2026-12-12/hp7-current-linux.json)
also passed. A fresh replay with its own packaged runners reproduced
all 612 comparisons and executed all 156 images. The saved CI receipt
and new local receipt are byte-identical. The checker and fixture blobs
match PR head `aaa0f4e4`. Native consumers and the full push build remain
queued at this checkpoint, so #335 remains open.

## 2026-12-12 — EGO compact-library headers and messages

EGO's separate `.ma` reader now decodes signed 32-bit header fields
consistently, checks file positions and member extents, rejects short headers
and retains EOF at member boundaries. It accepts archive-first input and
valid string metadata before `MES ms_ext`; the earlier string case could
hang the installed optimizer. Incomplete messages and strings fail promptly.

The [local audit](doc/audit/2026-12-12/ego-archive.json) records 84 successful
checks each under fatal UBSan on Linux LP64 and supplementary wasm32.
An isolated `ic` build in the verified SDK at `0212fd25` passed 24 optimized
four-language executions, 24 valid-library executions, 24 malformed-library
refusals and three archive-first checks. All 42 preserved linked images were
byte-identical to the baseline. The original SDK accepted 18 malformed
header/extent cases and hung on valid MES string metadata. The test stops
that original hang after two seconds and cleans up its optimizer processes.
The [reproduction guide](doc/HOST-WIDTHS.md#ego-compact-libraries) distinguishes
these component checks from full hosted builds and five-host acceptance.

## 2026-12-12 — Image converters merged, host checks pending

[#334](https://github.com/CrispStrobe/ack/pull/334) merged at `e98de6d3`
after its full [push C/C++ CI](https://github.com/CrispStrobe/ack/actions/runs/49016394635)
passed at `5abb75ea`. All 57 converter cases also passed with the
[actual packaged Linux SDK](https://github.com/CrispStrobe/ack/actions/runs/49016394635/artifacts/16635149455).
The [host-width run](https://github.com/CrispStrobe/ack/actions/runs/49016398807)
has passed on Intel macOS and Windows. Linux, wasm32 and Apple Silicon
remain pending at this checkpoint. HP-6 remains open.
All 57 results match across the packaged SDK, Linux and local Wasm builds,
and the two native CI receipts. The [converter audit](doc/audit/2026-12-12/host-images.json)
records the source identities, artifact hashes and case results.
HEX comparisons normalize CRLF to LF. BIN and UF2 comparisons use raw bytes.
A further property check passed 429 cases with seed `33420261212`,
covering 229 byte comparisons and 200 exact refusal checks.

The documentation from [#340](https://github.com/CrispStrobe/ack/pull/340)
and [#341](https://github.com/CrispStrobe/ack/pull/341) is also merged.
The [48 program checks below](#2026-12-12--runtime-check-against-the-main-sdk-at-0212fd25)
retain their original SDK revision.

## 2026-12-12 — Runtime check against the main SDK at 0212fd25

The [main Linux build at `0212fd25`](https://github.com/CrispStrobe/ack/actions/runs/49014002497)
passed. After verifying the [downloaded SDK](https://github.com/CrispStrobe/ack/actions/runs/49014002497/artifacts/16635556904),
all 48 C, Pascal, Modula-2 and BASIC programs compiled and ran on EM22,
EM24 and EM44 at levels 0, 1, 2 and 6. Every execution returned zero,
printed `ACK smoke ok` with a newline and wrote no stderr. The SDK's
host tools and source record were unchanged after testing.

The checker from [#337 at `e98fbc8e`](https://github.com/CrispStrobe/ack/commit/e98fbc8ed5797c217f89b975b89709eb5af2e76a)
was tested with copied host files and a local runtime-manifest fixture.
It again identified ten helpers without libconfig and passed all 104
when Debian libconfig9 1.5-0.4 was available. The [runtime record](doc/audit/2026-12-12/linux-sdk-runtime.json)
contains the SDK, checker, library, fixture and image digests. The downloaded
archive predates the installed checker and remains separate from the
feature branch's pending full build.

## 2026-12-12 — Local checks for pending host and release fixes

The local results below were recorded before #334 and #338 merged.
The full builds for #335, #337 and #339 remain queued on the revisions shown.
These results cover focused local tests and historical CI artifacts.
Publication requires a successful rehearsal on the integrated main revision.

- [#334](https://github.com/CrispStrobe/ack/pull/334) at `5abb75ea`
  fixes image address overflow, section ranges and empty ROM placements.
  All 57 converter cases passed on Linux and Wasm. Local checks also
  compared 40 valid outputs byte for byte and passed 12 RP2040 simulations.
  The new [Intel Mac artifact](https://github.com/CrispStrobe/ack/actions/runs/49016398807/artifacts/16635530980)
  matched all 57 results after verifying its ZIP digest. Its prospective
  merge checkout was `d416a2ac`.
- [#335](https://github.com/CrispStrobe/ack/pull/335) at `aaa0f4e4`
  saves an independent Linux receipt and verifies it when checking a Mac
  or Windows consumer. All 84 rejection tests passed. Replaying the
  [artifacts from three hosts at `8c18cd20`](doc/audit/2026-12-12/hp7-integrated.json)
  passed 1,230 comparisons and 327 image runs. The earlier
  [set from four hosts](https://github.com/CrispStrobe/ack/actions/runs/48979625913),
  including Apple Silicon, passed 1,698 comparisons and 441 runs.
- [#337](https://github.com/CrispStrobe/ack/pull/337) at `e98fbc8e`
  adds `ack-check-runtime`, records Linux dependencies and tool digests,
  and checks installed files and effective execute permission before
  resolving libraries. All ten synthetic tests passed. The
  [prior Linux SDK at `4d88aa4a`](https://github.com/CrispStrobe/ack/actions/runs/49007209394/artifacts/16632842122)
  contains 104 host tools, including ten that need `libconfig.so.9`.
  Repacking that SDK for the local fixture passed 32 links and 16 QEMU
  executions. Separate runner checks passed 13 controls and eight runs.
  These checks reused the prior SDK without a new local compiler build.
- [#338](https://github.com/CrispStrobe/ack/pull/338) at `3693205a`
  skips the release workflow's source job on pushes to `main` and `default`,
  leaving the standalone target matrix to run once. Separate concurrency
  groups for each event prevent pushes from replacing pending manual
  rehearsals. Isolated workflow checks passed for tag releases, dispatches,
  backfills and rehearsal branches after #333.
- [#339](https://github.com/CrispStrobe/ack/pull/339) at `12dcef13`
  stages the versioned release notes with source-addressed document links
  and includes them in the checksum inventory. Publication uses the
  verified notes file. All 32 package tests passed on that branch.
  The local combination of #333, #334, #335, #337, #338 and #339 passed
  35 package tests and ten runtime tests. The notes checks execute the
  publication shell with valid, altered, unlisted and missing notes.

The [candidate record](doc/audit/2026-12-12/ack-candidates.json) identifies
the revisions, SDK fixture and local results. Linux GCC and Wasm32
also passed the archive, symbol, 118-link and 12-refusal tests. Both
produced the same 82 serialized field bytes. The local Wasm compiler
was Emscripten 3.1.69. Hosted CI uses 4.0.23. Clang 19 warned that
the 16-bit relocation count cannot overflow its 32-bit allocation size
in `util/led/scan.c`. This pre-existing warning did not fail the tests.

## 2026-12-12 — Pascal units and DOS386

[#331](https://github.com/CrispStrobe/ack/pull/331) merged at `bb3c3460`.
The [push job](https://github.com/CrispStrobe/ack/actions/runs/49007209394)
now runs the compact images. A nested procedure reads an inherited
parameter and writes a local variable in its parent. With that job's
Linux SDK and a separate EMVM runner, all 16 combinations of EM22, EM24,
EM44 and EMVM at levels 0, 1, 2 and 6 printed `42` and exited cleanly.
The standalone unit failed to link as expected in each case. The explicit
incomplete link and the 53 Pascal extension tests passed. The Linux
optimizer needed `libconfig.so.9` from level 2.

[#330](https://github.com/CrispStrobe/ack/pull/330) merged at `2807b4f3`.
DOS386 now takes file attributes from the argument on the stack and
passes them in CX. Both the [fix](https://github.com/CrispStrobe/ack/actions/runs/49007133098)
and the [prototype branch](https://github.com/CrispStrobe/ack/actions/runs/49007268420)
passed 64 DOSBox-X cases apiece, including four negative controls.
All 38 source digests in each report matched its revision. The [download
record](doc/audit/2026-12-12/dos-pascal.json) also includes the separate
Linux AArch64 probe. Under QEMU the wide pointer produced exit 73 and
the truncated control produced 91. Native Apple Silicon remains separate.

## 2026-12-12 — Release checksums and integrated replay

[#329](https://github.com/CrispStrobe/ack/pull/329) merged at `0212fd25`.
Its [push build](https://github.com/CrispStrobe/ack/actions/runs/49007072501)
passed. Staging takes the Linux target matrix before calculating checksums.
Adding packages requires a valid existing checksum inventory. All 24
offline package tests passed on the merged tree.

The [integrated compiler run](https://github.com/CrispStrobe/ack/actions/runs/49006738332)
at `8c18cd20` provided three [verified archives](doc/audit/2026-12-12/hp7-integrated.json)
for this checkpoint. The Linux, Intel Mac and Windows results passed
1,230 file comparisons and 327 image reruns in Node. The two consumers
included their CI receipts. For Linux the checker from [#335](https://github.com/CrispStrobe/ack/pull/335)
generated a local receipt and verified it after relocation. Each build
counts once. Windows covered EM44 only. The Apple Silicon job was
cancelled before executing any steps and is excluded from these totals.

## 2026-12-12 — Release tooling merged and compiler candidates pending

[#339](https://github.com/CrispStrobe/ack/pull/339) merged at
`ceb0b716e3690a70ef2269efb438e73a11c8c928` after the exact-head
[push C/C++ CI](https://github.com/CrispStrobe/ack/actions/runs/49018078293)
passed at `12dcef136ffbeb5270b02c022c6a6ef69b4c1faa`. Release staging
includes the reviewed notes in `SHA256SUMS`; publication verifies and uses
that same file as its body.

[#337](https://github.com/CrispStrobe/ack/pull/337) merged at
`eaa444efa7db0a033150a129c9a4709ea1d65537` after the exact-head
[push C/C++ CI](https://github.com/CrispStrobe/ack/actions/runs/49017810726)
passed at `e98fbc8ed5797c217f89b975b89709eb5af2e76a`. Its
[downloaded SDK](https://github.com/CrispStrobe/ack/actions/runs/49017810726/artifacts/16638877691)
passed package identity verification for that revision and Linux x86-64.
The installed `ack-check-runtime` detected all ten affected helpers when
`libconfig.so.9` was absent and passed all 104 tools with the library present.
The driver reported `0.1.0-rc.1`. C on EM44 at `-O2` and `-O6` printed
exactly `ACK smoke ok`, exited zero and wrote no stderr; both linked images
were identical. The [compact receipt](doc/audit/2026-12-12/linux-sdk-runtime-merged.json)
records the archive digests and execution results. These are checks of the
actual PR SDK, separate from the earlier locally repacked fixtures and the
later combined `main` revision.

The earlier [release rehearsal](https://github.com/CrispStrobe/ack/actions/runs/49014391829)
at `81b5c7ce` has now passed Linux SDK packaging, alongside Windows,
Wasm and all three target jobs. Both macOS SDK builds remain in progress.
Final staging and a rehearsal containing the newly merged fixes remain
outstanding. No `v0.1.0-rc.1` tag or SDK prerelease was published.

Current job status for the [image-converter host run](https://github.com/CrispStrobe/ack/actions/runs/49016398807)
is success on Linux LP64, wasm32, Intel macOS and Windows; Apple Silicon
remains queued. The [new HP-7 run](https://github.com/CrispStrobe/ack/actions/runs/49016397946)
has successful Linux-reference and Windows-consumer jobs; both macOS
consumers remain queued. The older
[Apple Silicon retry](https://github.com/CrispStrobe/ack/actions/runs/49006738332/job/150760650736)
was cancelled. These updates record live job status. New Linux/wasm32
host-width receipts and the Windows reproduction receipt still require
downloaded verification; the existing three-host integrated receipt is unchanged.

Two additional implementation candidates remain outside `main`:

- [#344](https://github.com/CrispStrobe/ack/pull/344) at `a11959f3`
  adds checked, masked and unchecked signed `MLI 8` for EM22/24/44 while
  preserving EM44W's existing policy. Its suite passed 165 checks over
  156 images with a normal interpreter component and again with fatal
  GCC UBSan. Existing exact64 checks passed 253 checks over 237 images;
  all 48 EM44W startup/argument checks also passed. A supplementary
  Emscripten 3.1.69 build passed 105 public Node executions, 51 EM24
  refusals and four result/state controls. The
  [source-bound receipt](https://github.com/CrispStrobe/ack/blob/a11959f3bcc874df76749ee918ae4dc4dedefb4f/doc/audit/2026-12-12/em64-mli.json)
  distinguishes those local results from the pending full push gate and
  pinned Emscripten 4.0.23/browser qualification. The `ci:full` label has
  requested the 32-/64-bit host matrix and hosted qualification. Signed division,
  remainder, left shift and the remaining conversions stay separate.
- [#345](https://github.com/CrispStrobe/ack/pull/345) at `9142e9f8`
  validates EGO's compact-library header fields, member extents and I/O;
  preserves member EOF and fixes string metadata before an export list.
  Its focused probe passed 84 checks on Linux and 84 on wasm32, both
  with fatal UBSan. The installed component passed 24 four-language
  executions, 24 valid-library executions, 24 malformed-library refusals
  and three archive-first checks. All 42 preserved images matched the
  original SDK byte for byte. The
  [source-bound receipt](https://github.com/CrispStrobe/ack/blob/9142e9f87b96b0f66de4a4a7bb37c302f8411088/doc/audit/2026-12-12/ego-archive.json)
  retains the local component identities. Full push CI and the five-host
  gate remain pending; local wasm32 used Emscripten 3.1.69. The `ci:wasm`
  label has requested packaged compiler qualification.

Both candidates reused the verified compiler SDK at `0212fd25`, rebuilding
only their affected component locally. A clean local combination with
`eaa444ef` in either merge order produced tree
`7c6ab2e018e38e872fb7f5b67d156d6daea1f01a`. This establishes merge
compatibility. Hosted execution and release acceptance remain separate gates.

## 2026-12-12 — Archive indexes on five hosts

[#322](https://github.com/CrispStrobe/ack/pull/322) merged at `3e55105d`
and [#326](https://github.com/CrispStrobe/ack/pull/326) at `6f681833`.
The [traversal](https://github.com/CrispStrobe/ack/actions/runs/48980637478)
and [output](https://github.com/CrispStrobe/ack/actions/runs/48986891159)
jobs ran on Linux x86-64, Windows x64, both Mac architectures and wasm32.
On each host, `aal` and `arch` each passed 22 commands and two byte
comparisons with 19-byte and 20-byte indexes. The second run also checked
the serialized position `0x7ffffffe`. All five invalid cases left the
original archive unchanged. These limits used synthetic offsets.

On Linux, GCC 14.2 with fatal UBSan repeated the checks on `8c18cd20`.
All 18 padding controls, 118 byte-exact links, 12 linker refusals, both
symbol displays and the 82-byte field test passed. With the new archiver
and the [Linux SDK at 123f6c39](https://github.com/CrispStrobe/ack/actions/runs/48992103181/artifacts/16625163659),
an [811-member archive](doc/audit/2026-12-12/archiver-execution.json)
linked to identical programs from direct arguments and a member list.
Both printed `aal member list ok` under QEMU i386 10.0.13 and exited 0.

## 2026-12-12 — Pascal unit frames

[#317](https://github.com/CrispStrobe/ack/pull/317) merged at `a2b3d42f`
and [#325](https://github.com/CrispStrobe/ack/pull/325) at `15d10134`.
The [push](https://github.com/CrispStrobe/ack/actions/runs/48987474145)
and [PR](https://github.com/CrispStrobe/ack/actions/runs/48987476309)
builds passed. The [local comparison](doc/audit/2026-12-12/pascal-unit-execution.json)
kept the Linux SDK at `123f6c39` fixed and replaced only `em_pc`.
On EM22, EM24, EM44 and EMVM at levels 0, 1, 2 and 6, the old frontend
failed all 16 local-variable cases. The new frontend passed all 16,
printing `12` and `42`. Both versions passed the 16 shared I/O runs.
The rebuilt frontend also passed all 53 extension tests. The compact
runs used a separately built EMVM runner.

## 2026-12-12 — Saved replay receipts

[#320](https://github.com/CrispStrobe/ack/pull/320) merged at `8c18cd20`.
All four ZIPs from its [PR run](https://github.com/CrispStrobe/ack/actions/runs/48979625913)
matched GitHub's sizes and digests. The [replay results](doc/audit/2026-12-12/hp7-receipts.json)
cover 1,698 byte comparisons and 441 image executions under Node after
download. Each Mac and Windows receipt matched all three Linux summaries
and its three native summaries. Windows covered EM44 only. The checks
rejected 59 inconsistent reports and 14 altered filesystems.

The earlier [main run at 3aeff763](https://github.com/CrispStrobe/ack/actions/runs/48976994665)
passed on all four jobs. [At f55a79b7](https://github.com/CrispStrobe/ack/actions/runs/48988891792)
the Apple Silicon job was cancelled. The other three passed. The
[post-merge run](https://github.com/CrispStrobe/ack/actions/runs/49006738332)
uses a fresh Linux reference.

## 2026-12-12 — EM diagnostics and linker portability

- A Pascal unit linked alone now fails on stderr without a new image.
  [#307](https://github.com/CrispStrobe/ack/pull/307) passed both
  [native and worker checks](https://github.com/CrispStrobe/ack/actions/runs/48966577179/job/150607604924)
  for EM44. [#316](https://github.com/CrispStrobe/ack/pull/316)
  closes the remaining case where optimization removes the references
  to the standard files. The [Linux test](https://github.com/CrispStrobe/ack/actions/runs/48976759532/job/150639896526)
  rejected 16 standalone links on EM22, EM24, EM44 and EMVM at levels
  0, 1, 2 and 6. The matching programs using the unit linked on all four
  profiles and printed `42` in all 12 full-interpreter runs.
- [#319](https://github.com/CrispStrobe/ack/pull/319) merged at
  [bb549272](https://github.com/CrispStrobe/ack/commit/bb54927254c64595f22a6568fb95dc25a9b68d53).
  The [Linux build](https://github.com/CrispStrobe/ack/actions/runs/48979472678)
  and [PR check](https://github.com/CrispStrobe/ack/actions/runs/48979624173)
  passed the Pascal suite. The new cases distinguish the default
  descriptor 2 binding from strict mode's ordinary file parameter and
  check both output streams.
- [#315](https://github.com/CrispStrobe/ack/pull/315) removed the unused
  `C_LIB` assignment that caused a driver warning with `-ansi`.
  The [Linux check](https://github.com/CrispStrobe/ack/actions/runs/48975367004/job/150635478974)
  compared eight pairs of linked images across the four EM profiles,
  at default optimization and `-O6`. All pairs matched.
- [#308](https://github.com/CrispStrobe/ack/pull/308) fixed relocations
  spanning a linker buffer boundary and preserved branch addends during
  partial links. In the [five-host run](https://github.com/CrispStrobe/ack/actions/runs/48974883519),
  Linux x86-64, Windows x64, both macOS architectures and wasm32 each
  passed 118 byte-exact links and 12 refusal checks. Each also passed
  the 82-byte field check and the two symbol display tests.
- [#321](https://github.com/CrispStrobe/ack/pull/321) merged at
  [5696e8a0](https://github.com/CrispStrobe/ack/commit/5696e8a02d745945a75909ceaafb563ed77c50ea).
  The [Linux job](https://github.com/CrispStrobe/ack/actions/runs/48979775992/job/150649652801)
  passed the four workloads and saved its own [batch results](https://github.com/CrispStrobe/ack/actions/runs/48979775992/artifacts/16621966782).
  The timings below come from the earlier Linux SDK. The job checks
  program results without applying a timing threshold.

## 2026-12-12 — AArch64 prototype on two hosts

At `9c707c9d` in [#312](https://github.com/CrispStrobe/ack/pull/312),
[Linux under QEMU](https://github.com/CrispStrobe/ack/actions/runs/48976187456/job/150638087296)
returned 73 for the full pointer and 91 for the deliberately truncated
one. The ABS64 relocation at `0x100200008` pointed to `0x100200000`.
The driver also rejected the wrong model.
[Apple Silicon](https://github.com/CrispStrobe/ack/actions/runs/48976187456/job/150638086754)
returned 73 with empty output from the signed Mach-O. Both the default
and optimized console suites passed, including the six ABI refusals.
These results apply to the prototype based on `d19bffcc`. They do not
qualify later additions to the draft or an SDK release.

At [`222b912c`](https://github.com/CrispStrobe/ack/commit/222b912cbcbcf149b3128a23afb95e79bf5f5bb3),
the same branch includes the updated Darwin runtime and the DOS386
fix proposed in [#330](https://github.com/CrispStrobe/ack/pull/330).
A focused Linux build of tree `692029f0` passed the high-address probe
under QEMU 10.0.13 with LLVM 19.1.7 and GNU Binutils 2.44. Each preserved
the relocation above, returned 73 and 91 respectively for the full and
narrowed pointers, and refused the 4/4 model. All 64 Wasm inventory and
data model tests passed. The [new hosted run](https://github.com/CrispStrobe/ack/actions/runs/49007273428)
covers the native Apple Silicon console separately.

## 2026-12-12 — Runtime inventories and package checks

The [#306 branch run](https://github.com/CrispStrobe/ack/actions/runs/48969949932)
and [PR run](https://github.com/CrispStrobe/ack/actions/runs/48969953879)
each passed 105 language, target and optimization combinations before
[the merge](https://github.com/CrispStrobe/ack/commit/69610042738d49372a1c2b0e2208fdc97a5c0385). Linux and
each Mac checked 30, Windows checked 15 on EM44. For each language the
Linux checker rejected eight compiler changes, nine runtime changes,
two duplicate keys and seven incorrectly typed fields.

The [#313 PR run](https://github.com/CrispStrobe/ack/actions/runs/48971981167)
and [#314 PR run](https://github.com/CrispStrobe/ack/actions/runs/48974337016)
each rejected 38 inconsistent reports. The second also rejected 14
inconsistent virtual filesystems. Within each run, both Macs and
Windows obtained the same Linux reference archive and reported matching
manifest and Linux summary digests for all three languages. Each Mac
compared 468 files and reran 114 images. Windows compared 150 files and
reran 57 images. The native summaries have distinct hashes on each host.

[#313 merged at 544d44b7](https://github.com/CrispStrobe/ack/commit/544d44b7ca3560fbe3a7d723c7d41361e5f0cab3)
and [#314 at f55a79b7](https://github.com/CrispStrobe/ack/commit/f55a79b7fb86cb9ab46ca9eb8a152f62ae02b354).
The [integrated comparison](https://github.com/CrispStrobe/ack/actions/runs/48988891792)
uses a fresh Linux package.

The [job records](doc/audit/2026-12-12/host-checks.json) include the
tested revisions and artifact digests for these runs, the five linker
jobs and both prototype jobs. They distinguish each PR checkout from
its source branch. Integrated main needs its own run.

## 2026-12-12 — Compact VM program timings

The [workload comparison](https://github.com/CrispStrobe/ack/pull/321)
used the [Linux SDK](https://github.com/CrispStrobe/ack/actions/runs/48966553403/artifacts/16617866023),
libconfig 1.5 and GCC 14.2 on Linux x86-64. Each of three runs built 36
images. The image digests, dispatch counts and reduction counts agreed
across all three runs. All four wrong-output controls failed as expected.
The [raw batches](doc/audit/2026-12-12/emvm-workloads.json) cover the
default at level 0 and all four combinations at levels 3 and 4.

At level 3, keeping the word multiply reduced both image size and VM
dispatches for each program. CPU time includes VM initialization, program
execution and output checks. Each value is the median of 36 batches of
64 calls to the uninstrumented VM, divided by 64. The gcov build that
counted dispatches ran separately.

| Program | Image bytes, default → direct | Dispatches, default → direct | Host CPU µs/run, default → direct |
| --- | ---: | ---: | ---: |
| C rolling hash | 2680 → 2652 | 14624 → 8992 | 173.3 → 103.1 |
| C raster | 2688 → 2658 | 9679 → 6863 | 109.1 → 73.1 |
| Pascal filter | 1637 → 1549 | 54586 → 38714 | 568.0 → 369.8 |
| Modula-2 conversion | 8851 → 8831 | 9307 → 8187 | 98.5 → 87.8 |

Wrapping EGO reduced one multiplication each in the raster and conversion
programs. It left the hash and filter unchanged. Even identical images
showed timing variation on this shared host. These results support keeping
the two options independent. They say nothing about 8051 hardware timing.

The [hosted reports](doc/audit/2026-12-12/emvm-hosted.json) from
[`c57c90dd`](https://github.com/CrispStrobe/ack/actions/runs/48979775992/artifacts/16621966782)
and [`123f6c39`](https://github.com/CrispStrobe/ack/actions/runs/48992103181/artifacts/16625209495)
matched the local image digests, byte sizes, reduction counts and dispatch
counts for all 36 cases each. All 72 hosted medians agreed with their
recorded batches. The downloads contained reports only, so image identity
here rests on recorded digests. Timing stays outside the pass criteria.

## 2026-12-12 — Archive and Pascal integration trial

The [local trial](doc/audit/2026-12-12/host-archive-integration.json)
combined 13 branch heads on `1a57abe8`. The resulting tree was `7834b015`.
It used the Linux SDK above with rebuilt Pascal frontend, linkers, archiver,
selected object tools and Win32 system object. GitHub still has to build
and test the branches and integrated main independently.

- A Pascal program listing `stderr` before an input file failed to link
  with an undefined local `_pstderr`. [#319](https://github.com/CrispStrobe/ack/pull/319)
  passed all 51 extension tests after the original SDK passed 50. The trial
  including [#317](https://github.com/CrispStrobe/ack/pull/317) passed all 52,
  the separate program-entry tests and 125 target-kit cases on EM22 and EM44
  with 13 skips.
- [#322](https://github.com/CrispStrobe/ack/pull/322) restored listing after a
  19-byte ranlib index. Both archiver builds passed 22 commands and two
  rewrite comparisons each under fatal UBSan. All 18 padding cases passed.
  Direct and list-based archives with 811 members produced identical Linux
  i386 executables. The executables were compared without running them.
  The linker passed 118 complete byte comparisons and 12 refusals.
- The [#320 checker](https://github.com/CrispStrobe/ack/pull/320) used the
  [four archived jobs from #305](https://github.com/CrispStrobe/ack/actions/runs/48962263987).
  All 1,698 comparisons and 441 image runs passed. A second replay of the
  285 native consumer images reproduced the saved local receipts exactly.
  The checker rejected 59 inconsistent reports and 14 altered packages.
- Fresh Linux and Node compilations with the earlier #305 Wasm package
  matched 468 original stage files. All 84 images reproduced the expected
  output and status. The compact runner also reproduced all 36 image hashes
  and dispatch counts from the workload comparison. All 13 Win32 images
  passed structural checks and the EM44 programs matched their references.
  Native Windows execution remains a separate gate.

## 2026-12-12 — Native compiler comparisons

The C comparison in [#299](https://github.com/CrispStrobe/ack/actions/runs/48962050108)
and the reference checks in [#303](https://github.com/CrispStrobe/ack/actions/runs/48962088819)
each passed 326 byte comparisons and 90 image reruns. Both changes merged,
at [420ccff](https://github.com/CrispStrobe/ack/commit/420ccffbe8731b15b5fedff3c798be7efcd76108)
and [f3210f7](https://github.com/CrispStrobe/ack/commit/f3210f7d8487ef20000a2865f46fe487165af5c6).

The [three-language PR run](https://github.com/CrispStrobe/ack/actions/runs/48962263987)
and the [push run](https://github.com/CrispStrobe/ack/actions/runs/48962260095)
each used tree `f11891ae` on all four jobs. Both passed before #305
merged at [3aeff763](https://github.com/CrispStrobe/ack/commit/3aeff763803ffd33017aea2cc9cf84a7a5382689).
The table gives results per workflow. Each compared multiplication programs
in C, Pascal and Modula-2 at native optimization levels 0–4. Node and
the three browsers compiled at levels 0 and 1. The browser builds ran
in the Linux job. Windows used shared EM44 target files.

| Workflow job | Targets | Byte comparisons | Image reruns |
| --- | --- | ---: | ---: |
| Linux x86-64, Node, Chromium, Firefox, WebKit | EM44, CP/M | 612 | 156 |
| macOS arm64 and Node | EM44, CP/M | 468 | 114 |
| macOS x86-64 and Node | EM44, CP/M | 468 | 114 |
| Windows x64 and Node | EM44 | 150 | 57 |
| **Total** | | **1,698** | **441** |

The [audit record](doc/audit/2026-12-12/host-native.json) identifies the
PR heads, tested checkouts, package manifests, ZIPs and language summaries.
After download, all 420 imported reference files matched the original Linux
artifacts. These comparisons are included in the table. The packaged EM44
and CP/M runners reproduced exact stdout, stderr and exit status under
Node 24.24.0, including repeat builds and reference copies. The
[archive checker at 6eadc758](https://github.com/CrispStrobe/ack/blob/6eadc75893ca3dd34bb8e5663e54b651cbb27eec/scripts/check-host-replay.py)
also accepted the three native reports from each workflow with `--rerun`.
Windows here identifies the compiler host. Native Win32 program execution
has its own target job.

Both Linux reference jobs for [#306](https://github.com/CrispStrobe/ack/pull/306)
passed on tree `13bc93b1`. The [PR](https://github.com/CrispStrobe/ack/actions/runs/48969953879)
and [push](https://github.com/CrispStrobe/ack/actions/runs/48969949932)
archives each reproduced 612 file comparisons and 156 executions. The
local checker rejected 14 altered virtual filesystems and 38 inconsistent
synthetic native reports per reference. Each language also passed the
strict inventory checks. The native jobs for #306 require their own evidence.

## 2026-12-12 — Relocated Apple Silicon SDK

[#310](https://github.com/CrispStrobe/ack/pull/310) merged at
[8f389bca](https://github.com/CrispStrobe/ack/commit/8f389bcab9967e6110cc0ed00c305ebdb385f4a9)
after the [Linux build](https://github.com/CrispStrobe/ack/actions/runs/48968294868)
and all three [PR jobs](https://github.com/CrispStrobe/ack/actions/runs/48968321929) passed.
The [macOS job](https://github.com/CrispStrobe/ack/actions/runs/48968321929/job/150613115757)
ran the extracted compiler with its original staging directory hidden.
The [package record](doc/audit/2026-12-12/macos-sdk.json) covers all 927
installed files and the arm64 Mach-O driver and interpreter. The driver
reported `0.1.0-rc.1`. All 16 EM22 and EM44 smoke programs printed
`ACK smoke ok` and exited 0. They covered C, Pascal, Modula-2 and BASIC
at the default setting and `-O6`. Four C compilations warned about an
undefined `LIB`. [#315](https://github.com/CrispStrobe/ack/pull/315)
addresses this separately. The unsigned release rehearsal remains open.

## 2026-12-12 — Windows console programs

The [older Windows matrix](https://github.com/CrispStrobe/ack/actions/runs/48958451540/artifacts/16613457882)
succeeded with an optional native step. All twelve program statuses in
the archive were 139. With initialized import addresses on
[`b19fecc8`](https://github.com/CrispStrobe/ack/actions/runs/48969893096/artifacts/16618089037),
all twelve matched the EM44 stdout, stderr and exit statuses on Windows.
The new `return42` case failed to load. The shell returned 126.

The [comparison record](doc/audit/2026-12-12/win32-native.json) includes
the program digests and the separate [follow-up](https://github.com/CrispStrobe/ack/commit/6d9c926fd4ac764c2bb50d5b1346d5c3b6c48a42).
The Linux SDK reproduced the failing image exactly. Its empty `.data`
section shared the address of `.bss`. Omitting that header left all
payload bytes and all twelve other programs unchanged at fixed paths.
The [PR job](https://github.com/CrispStrobe/ack/actions/runs/48978483021/job/150645403533)
and [merged Windows job](https://github.com/CrispStrobe/ack/actions/runs/48992103166/job/150688793602)
both passed all 13 programs. The minimal program returned 42 with empty
stdout and stderr. [Both downloaded archives](doc/audit/2026-12-12/win32-merged.json)
matched the GitHub digests and contained the same 104 files byte for byte.
The PE checks passed again and all results matched the recorded EM44
references. Native execution is now required by the target matrix.
This covers PE32 console output. The Windows SDK still omits `em_int`.

## 2026-12-12 — Local integration with the Linux SDK

The [integration record](doc/audit/2026-12-12/host-integration.json)
lists ten PR heads applied to `3aeff763` and the resulting tree
`c8423b67`. The test used the [Linux SDK from #311](https://github.com/CrispStrobe/ack/actions/runs/48969867493/artifacts/16617172557)
with rebuilt `em_ass`, `em_led` and `em_pc` and the revised EM descriptors.
The AArch64 prototype stayed separate.

All 50 Pascal extension tests, 24 Pascal pointer tests, 12 EM I/O tests
and 46 Modula-2 I/O tests passed. The standalone preprocessor and seven
driver targets each passed ten cases. With and without `-ansi`, eight
linked image pairs matched. The 13 PE32 executables matched those from
the original SDK when both builds used the same source paths.

Fresh native builds and retained Node outputs from #305 matched all
468 saved stage files. All 84 images gave the expected results with
the earlier packaged runners. A full build of the integrated sources
on GitHub is a separate check.

## 2026-12-12 — Merged compiler replay

A local Linux x86-64 rebuild used [merged ACK at `31994b83`](https://github.com/CrispStrobe/ack/commit/31994b83c9912b7b5abffadd313282fe65b9ecdf)
and the [comparison scripts at `a07c082a`](https://github.com/CrispStrobe/ack/blob/a07c082a0cf6a3c3a8fbd48888ff09ed4c253388/doc/HOST-REPRODUCIBILITY.md).
The sparse compiler checkout omitted historical audit subdirectories.
The [report](doc/audit/2026-12-12/host-main.json) records the Git trees,
source inventory, archive sizes and hashes, tools, failed attempt and
per-language counts. The release configuration and VM defaults are unchanged.

The first native build selected CP/M, EM22, EM44 and EMVM. A second
independent build used `python3 scripts/build-wasm.py --targets em44 cpm`
with Emscripten 4.0.23 and a different object directory. For each of the
18 target archives the two original hashes differed. After normalizing
member dates, owners, groups and modes, all 18 matched each other and the
packaged bytes. This includes the 91,144-byte EM44 C library from #296.
The check preserved the member index, contents and offsets.

| Comparison | Matching files | Successful executions |
| --- | ---: | ---: |
| Linux, Node, Chromium, Firefox and WebKit at levels 0 and 1 | 486 / 486 | 120 / 120 |
| Linux native EGO at levels 2 through 4 | 126 / 126 | 36 / 36 |
| Linux replay using the extracted ZIP and saved reference | 468 / 468 | 114 / 114 |

Each language used its own multiplication fixture on EM44 and CP/M.
The original Modula-2 run lost the second Firefox CP/M build at level 1.
The failed report retained 51 executions. The table uses a complete
Modula-2 rerun in a new directory on two CPU cores. Every reported stage
matched the [180 earlier hashes](https://github.com/CrispStrobe/ack/blob/a07c082a0cf6a3c3a8fbd48888ff09ed4c253388/doc/audit/2026-12-12/host-languages.json).
The replay extracted the new ZIP, verified the 176-file Linux inventory
and rejected all eight incomplete or mismatched CI references per language.
The Wasm compiler supports levels 0 and 1. Node also ran the native EGO
images at higher levels.

The separate CP/M check used `scripts/test-wasm.py --browser`. Node and
Chromium each matched all 37 native images and their expected output
across C, Pascal, Modula-2, ACK BASIC, Fortran and Occam. The two negative checks
rejected the wrong output and the deliberately changed image. This
six-language check covers final images and execution. The intermediate
file comparison above covers the three multiplication fixtures.

The original Windows jobs for [#299](https://github.com/CrispStrobe/ack/actions/runs/48947882218/job/150576421522)
and [#303](https://github.com/CrispStrobe/ack/actions/runs/48951670990/job/150576144860)
built the compiler and then failed to parse `REV^{tree}` in UCRT64.
The replacement uses `git show -s --format=%T` and accepts one 40-digit
hexadecimal tree ID. The Windows and macOS comparison jobs must still
qualify the updated stack. Stock Windows excludes CP/M.

## 2026-12-12 — Native host widths and compact VM integration

The [field matrix](https://github.com/CrispStrobe/ack/actions/runs/48948858006)
and [extended matrix](https://github.com/CrispStrobe/ack/actions/runs/48951101656)
each passed five jobs. The [reports](doc/audit/2026-12-12/host-widths-ci.json)
include the PR head, synthetic test merge, job, artifact ID and verified
ZIP digest. All ten field reports contain the same 82 bytes. All five
extended jobs agree on the 124-byte object and on the output of both
symbol tools. The fixes merged at `51560f98` and `3eae6907`.

| Runner | Bytes in long / pointer | Expected range diagnostics | Fatal UBSan |
| --- | --- | ---: | --- |
| Linux x86-64 | 8 / 8 | 2 | yes |
| [Windows x64 UCRT64](https://github.com/CrispStrobe/ack/actions/runs/48951101656/job/150558273458) | 4 / 8 | 8 | no |
| [macOS arm64](https://github.com/CrispStrobe/ack/actions/runs/48951101656/job/150558273404) | 8 / 8 | 2 | no |
| [macOS x86-64](https://github.com/CrispStrobe/ack/actions/runs/48951101656/job/150558273416) | 8 / 8 | 2 | no |
| wasm32 in Node | 4 / 4 | 8 | yes |

After a 28-byte prefix, Windows and wasm32 accept a member size of
2,147,483,618 and reject the next odd size because its padding crosses
the seek limit. These small headers test arithmetic and seeking. Large
payloads and the linker's low-memory path remain outside this check.

The full Linux jobs passed for [wrapping arithmetic](https://github.com/CrispStrobe/ack/actions/runs/48947882996),
[pointer subtraction](https://github.com/CrispStrobe/ack/actions/runs/48950773910)
and [direct multiplication](https://github.com/CrispStrobe/ack/actions/runs/48952652396).
The merge commits are `4f747530`, `98132dae` and `31994b83`. A local
replay used the compiler SDK from the last job at `bf9a0b33` and rebuilt
both compact runners from [integrated main](https://github.com/CrispStrobe/ack/commit/31994b83c9912b7b5abffadd313282fe65b9ecdf)
with fatal GCC UBSan. The pointer test passed all 210 checks. The monitor
and capacity controls passed. The arithmetic suite passed 118 builds,
236 executions and 36 expected reductions. The multiply sweep repeated
420 builds and 840 executions with report SHA-256
`8a2135ef038690c9bf8072c7979adac326f7a1715f1b0da1b103aa239fdfe663`.
This replay checks the merged runners with an earlier compiler SDK.
The full compiler rebuild on main has its own CI record.

## 2026-12-12 — Host and compact VM recheck

The [ctype source record change](https://github.com/CrispStrobe/ack/pull/296)
merged at [80e4c9e2](https://github.com/CrispStrobe/ack/commit/80e4c9e2ac69f097f478a87bb1dd655529fda916).
The [follow-up report](doc/audit/2026-12-12/host-followup.json) records
the subsequent **local** integration. To reproduce tree
`f7bc08504c53bab4540a66e894811076722bed28`, merge the listed heads
for #297 through #303 in order on that base. Use the recorded #300
revision before this documentation update. The native width runs above followed this checkpoint.

### Pointer and offset checks

- [#301](https://github.com/CrispStrobe/ack/pull/301) corrects compact
  `SBS 4`. The VM narrowed the difference of two 16-bit addresses before
  returning four bytes. This changed +32768 to −32768 and −32769 to
  +32767. Fourteen checks passed at each level from 0 to 4 on full EM22,
  compact EMVM and the hosted compact runner.
- [#302](https://github.com/CrispStrobe/ack/pull/302) removes two pointer
  conversions through 32-bit `long` in `anm` on Windows x64. The original
  Windows cross-build rejected both conversions. The corrected utility
  cross-linked for Windows x64, macOS x86-64 and macOS arm64. Linux and
  Wasm executed the two-section fixture with high-bit values and a
  nameless symbol. Both produced the same 124-byte fixture hash and
  the same 82-byte field hash under fatal UBSan.
- On wasm32 the old archive reader overflowed while padding a member
  of size 2,147,483,647 or adding the header to a padded size. A member
  of 2,147,483,618 bytes still fits after a 28-byte prefix. Increasing
  it by one requires a pad and crosses the signed host seek limit.
  The regression checks both outcomes and rejects negative sizes.

### Native and Wasm recheck

The scoped rebuild used `python3 scripts/build-wasm.py --targets em44 cpm`.
For [#299](https://github.com/CrispStrobe/ack/pull/299) with
[#303](https://github.com/CrispStrobe/ack/pull/303), Linux x86-64, Node,
Chromium, Firefox and WebKit each compiled C twice at levels 0 and 1
for both targets. All 162 file comparisons and 40 executions passed.
All 18 stage hashes matched the previous checkpoint. Replaying the
saved Linux reference with Linux and Node passed another 72 comparisons
and 20 executions. The two independently built 91,144-byte EM44 C
libraries differed in archive metadata. Canonicalizing only date,
owner, group and mode gave identical bytes, including the member index.

An incomplete Linux reference now fails validation. In a separate
negative test with a missing Firefox executable, the run failed and
marked eight executions untested. All 24 Linux, Node and Chromium
results remained available. A damaged image also leaves the results
of the surrounding images available for diagnosis.

### Two optional EMVM profiles

Adding [#304](https://github.com/CrispStrobe/ack/pull/304) produced
tree `2d6b1d3c0ca76227dda3bf30a930dc30a913e8c2` for a separate
compact VM sweep. The direct profile disables expansion of constant
multiplications while retaining checked EM22 EGO settings. Across 420
builds and 840 executions the sweep measured 140 cases on three
profiles. Repeated runs produced identical reports. Against the default,
100 cases saved both dispatches and bytes. All 40 power-of-two controls
produced byte-identical images.

| 50 iterations at level 3 | Default | Direct multiply | Wrapping EGO (#298) |
| --- | ---: | ---: | ---: |
| `7 * (i + 3)` | 1,329 / 181 | 779 / 149 | 781 / 155 |
| `63 * (i + argc + 3)` | 1,429 / 183 | 879 / 153 | 796 / 191 |

Each pair gives VM dispatches and image bytes. In the earlier C fixture
a comma expression keeps the constant on the left, avoiding the costly
expansion. Forcing that order produced identical default and direct
images at levels 3 and 4. The second loop above favors wrapping EGO
for dispatches and direct multiplication for size. Hardware timing
remains unmeasured.

## 2026-12-12 — Compiler host qualification

This checkpoint records a **local integration test** of four candidates.
On [bf29dac9](https://github.com/CrispStrobe/ack/commit/bf29dac9cd505dd294e3dfd4e8b08ae9e5535e83),
merge the heads listed below in numerical order to reproduce Git tree
`adf182c4755c753aae52821767939194006aeda6`. The JSON reports include
the full head IDs and a local merge ID. Track remaining host runs in the
[portability plan](doc/HOST-PORTABILITY-PLAN.md).

| Change | Tested head | Local result |
| --- | --- | --- |
| [#296](https://github.com/CrispStrobe/ack/pull/296) | `143eaaf2` | Generated ctype members match across build paths |
| [#297](https://github.com/CrispStrobe/ack/pull/297) | `48f5238e` | Linux and Emscripten agree on disk fields and enforce host limits |
| [#298](https://github.com/CrispStrobe/ack/pull/298) | `b66cfd8b` | Compact runtime and optional EGO profile exercised separately |
| [#299](https://github.com/CrispStrobe/ack/pull/299) | `62d4901c` | Native Linux and four Wasm hosts match from EM through execution |

### HP-6b field and arithmetic checks

The [two probe reports](doc/audit/2026-12-12/host-widths-combined.json)
cover GCC 14.2 on Linux x86-64 and Emscripten 4.0.23 in Node with
UBSan on both hosts. Both emitted the same 82 bytes. The original reader shifted two
negative archive high words. It also interpreted a symbol name at
`0x80000000` as a negative position on LP64. The corrected reader
preserves the position on LP64 and reports a range error on wasm32.
A returning error callback now has a tested zero fallback.

An additional Wasm sanitizer run caught signed overflow in both
classic object paths. Adding one relocation to a file position of
2,147,483,647 overflowed a 32-bit `long`. The reader and writer now
calculate the full extent in 64 bits before assigning file positions.
The checks exercise a header ending exactly at the limit, the same
data with a one-byte archive prefix, the original overflowing relocation
and a wide write beyond the 32-bit format. Rejected writes leave empty
files.

The 15 object-link tests, 18 archive padding tests and 15 CP/M member-list
controls passed. Both CP/M programs ran in the emulator.

The earlier probe cross-linked for Windows x64 and both Mac architectures.
Native Windows LLP64, macOS x86-64 and macOS arm64 execution remain open
for this checkpoint. The tests cover specific conversions and arithmetic,
leaving other pointer and file-position conversions for further review.

### HP-7b intermediate and image comparisons

The [original hashes and results](doc/audit/2026-12-12/host-repro-combined.json)
cover [mul.c](tests/ego/mul.c) at levels 0 and 1 on EM44 and CP/M.
Each compiler host built each case twice with shared target inputs.
Linux x86-64, Node 24.24.0, Chromium 158.0.8127.0, Firefox 153.0 and
WebKit 26.5 passed 162 byte comparisons and 40 executions. No emitted
bytes were normalized. The runners checked both output streams and
termination. EM44 returned 126 and printed `126\n`. CP/M printed
`126\r\n` and returned normally to the command processor (emulator
status 0). A Linux replay of the saved-reference path passed another
72 comparisons and 20 executions.

- A modified CP/M object differed at byte 17. Truncation and removal
  of compact EM also failed before the unchanged image. A stopped
  native build retained its surviving EM hash and first missing stage.
- EM44 links EM directly. CP/M also compares assembly, optimized
  assembly when present, the object and the linked file before conversion.
  The two native builds of EM44 `libc.a` produced 91,144 bytes apiece.
  Their raw hashes differ. Normalizing only archive timestamp, UID, GID
  and mode reproduces the packaged library exactly. The ctype test checks
  13 members each on EM22, EM24, EM44 and EMVM, with execution on the
  first three. The independent EM library pipeline passed all six cells.

Compared with the [HP-2 sample](#linux-and-wasm-sample-for-hp-7),
all CP/M files and the EM44 intermediates still match. Both EM44 load
files first differ at byte offset 16. Each shrank by 516 bytes, to
11,006 and 10,990 bytes respectively. To isolate the cause, keep the
new compiler fixed and replace only its packaged EM44 `libc.a` in a
temporary SDK. The HP-2 archive recreates both earlier images. The HP-6a
archive already produces both new hashes. All six executions agree.

Rebuilding the ten changed HP-6a members with the prior `MACHOPT_F=-m10`
reproduced their HP-2 bytes. Substituting each separately isolated
`doprnt.o` and `ext_comp.o`. Restoring those two together reproduced
both original image hashes. The 13 ctype metadata changes since HP-6a
leave these images unchanged. See `crossRevisionEm44` in the results.

### Compact EMVM

The new regression passed 118 builds, 236 executions with ordinary
and UBSan runners, and 36 confirmed reductions. The hosted runner
passed another 118 executions. A seven-iteration C loop returning 294
had been misreported as trap 38. Both normal exit paths now return
the low byte. A real divide by zero still traps.

The [loop sweep](doc/audit/2026-12-12/emvm-loop-lengths.json) varied
four programs over 13 bounds at levels 3 and 4. Two runs reproduced all
208 image hashes and dispatch counts. At 50 iterations the expression
`63 * (i + argc + 3)` dropped from 1,429 to 796 instructions for eight
extra bytes. The three `7 * (i + 3)` programs each added 15 instructions
and 38 bytes at every tested bound, even 64. Keep the profile opt-in.
These are instruction counts. Hardware speed remains unmeasured.

The checked EM22, EM24 and EM44 regression passed 388 builds, 373
executions and 86 expected reductions. Additional controls passed for
Pascal extensions (49), compact Occam (46) and Wasm preprocessing (8).
The EM44 and EM22 target kit had 125 passes and 13 skips.

## 2026-12-12 — Inlining, C diagnostics and loop arithmetic

The Linux x86-64 baseline is [a385fb53](https://github.com/CrispStrobe/ack/actions/runs/48905567488).
The native driver tests below take `--staging <extracted SDK>`.
The revisions identify the tested PR heads. The Wasm worker runs on
GitHub's separate PR merge tree.

- **HP-1** [#291](https://github.com/CrispStrobe/ack/pull/291),
  [54a9b973](https://github.com/CrispStrobe/ack/actions/runs/48934060167).
  GCC 14.2 reported the uninitialized label in `substitute` under both
  `-O2 -Werror=maybe-uninitialized` and
  `-O0 -fanalyzer -Werror=analyzer-use-of-uninitialized-value`. Both pass
  with the null initializer. No changed guest output was observed.
  `python3 scripts/test-driver-optimization.py` checks the actual
  `.m` and `.gk` intermediates. EM44 reports 1, 1 and 3 substitutions for
  fall-through, three-return and nested calls at `-O4 -Q`. Only `printf`
  remains. All 12 runs at levels 0 and 4 print and return 42. Repeated image
  bytes match within each level.
- **HP-2** [#292](https://github.com/CrispStrobe/ack/pull/292),
  [a596a18c](https://github.com/CrispStrobe/ack/actions/runs/48934108009).
  `make lang/cem/cpp.ansi/+test` and
  `python3 scripts/test-cpp-warning.py` pass 10 standalone and 40 driver
  probes. The baseline failed 7 and 28 respectively. EM44, Eater 65C02,
  Linux i386 and CP/M now produce an object and one diagnostic for an active
  warning, and silently skip inactive warnings. The tests cover header
  locations, continuations, literal text, subsequent errors and unknown
  directives. The [packaged Wasm compiler](https://github.com/CrispStrobe/ack/actions/runs/48934131455)
  at `3b5b821f` passed eight EM44 cases through
  `node tests/wasm/cpp-warning.mjs PACKAGE REPORT.json`. The native
  and Wasm builds used the same source tree (`a11d4daf`). Local replay
  with Node 24 matched the eight Node 22 results, including diagnostics
  and artifact lengths. Repeating the eight cases locally with the
  target changed and the output filename left to the worker also passed
  on Eater 65C02, Linux i386 and CP/M. The packaged compiler retains
  the updated notice.
- **HP-3–5** [#293](https://github.com/CrispStrobe/ack/pull/293),
  [d97cf7b6](https://github.com/CrispStrobe/ack/actions/runs/48934614393).
  The [seven-file review](doc/HOST-INITIALIZATION-REVIEW.md) found no
  further initialization fixes. [GCC and Clang](doc/HOST-DIAGNOSTICS.md)
  and the [on-demand GCC analyzer](https://github.com/CrispStrobe/ack/actions/runs/48934632062)
  passed 26 translation units each and rejected a private copy with the
  HP-1 initializer removed. Other warning classes remain visible.
- **HP-6, partial** [#294](https://github.com/CrispStrobe/ack/pull/294),
  [b4b92e09](https://github.com/CrispStrobe/ack/actions/runs/48937531476).
  `python3 scripts/test-ego-strength-reduction.py` exercises C, Pascal,
  Modula-2 and explicit EM on EM22, EM24 and EM44. A sum returned 102
  instead of 126 at levels 3 and 4 on the original EM22 and EM44 paths.
  A decrement of 65537 could become 1. Checked operations could gain
  or lose an overflow trap. The [updated rules](doc/EGO-WORD-RECURRENCES.md)
  pass 388 builds, 373 executions and 86 positive reduction checks.
  Fifteen out-of-range shift cases are compile-only. A local GCC 14.2
  build with undefined behavior checks on both modified optimizer files
  passed the same regression. Cross-host qualification remains open.
- **i51 verification.** The [first sweep](https://github.com/CrispStrobe/ack/actions/runs/48935305531)
  caught a slowdown from 2176 to 3200 cycles in the STC12 bug 203 test.
  Setting the i51 word overflow policy to match the backend restored
  all four reductions and the original 956 bytes at 2176 cycles. The
  [size and cycle limits](tests/i51/baseline.json) are unchanged. The
  complete 71-row sweep matches the [pre-change CI file](https://github.com/CrispStrobe/ack/actions/runs/48934614393)
  byte for byte.
  Local replay with the downloaded SDK also reproduces all 69 linked
  images exactly. The same two tests exceed memory (`core/bss` and
  `i51/floatio`).
  [The C loop](tests/ego/mul.c) also exposed the wrong sum on all five
  i51 platforms. The baseline prints and returns 102 at levels 3 and 4.
  All 25 corrected runs at levels 0 through 4 print and return 126.
  Each run at level 3 or 4 reports one strength reduction. These are
  emulator results.

To repeat the i51 sum check with the [CI runner](scripts/stc12-run/emu8051-run.c)
and the extracted SDK, use `stc12` with part 0, `stc15` with 1, `stc89`
and `mcs51` with 2, and `stc15w` with 3. The final UART byte is the status.

```sh
"$ACKDIR/bin/ack" -mstc12 -O3 -Q -o sum.ihx tests/ego/mul.c
.obj/emu8051-run -p 0 -n 1000000 sum.ihx </dev/null | od -An -tu1
# Expected bytes 49 50 54 10 126
```

### Integrated checks

[Main at 2713c7d6](https://github.com/CrispStrobe/ack/commit/2713c7d6ff011303e3cdd6bb049678dcb3e2e9fe)
matches the locally tested tree (`e4889022`). A local replay of the
26-file checks on those sources passed with GCC 14.2, the Clang 19.1.7
frontend via libclang and the GCC analyzer. All three rejected the
uninitialized control. The inliner, C warning and loop suites also
passed together with the HP-1 inliner and HP-2 preprocessor from CI
in a private copy of the HP-6 Linux SDK.

Both the HP-2 Wasm run above and the [HP-6 Wasm run](https://github.com/CrispStrobe/ack/actions/runs/48937535500)
at `613a72bb` matched 624 of 624 native images in each of Node, Chromium,
Firefox and WebKit. In each engine 492 execution checks passed and 132
cases were compile-only. The public Wasm API exposes levels 0 and 1.
The level 3 and 4 EGO results above come from native ACK.

### Linux and Wasm sample for HP-7

The two HP-2 packages above used the same Git tree. For each host,
build [the C fixture](tests/ego/mul.c) twice as `mul.c` with each setting.
Repeat with the following four lines prepended. Only line 1 emits a
warning. The SHA-256 values of the linked images matched across both
hosts, both builds and both versions of the source, without normalization.

```c
#warning board default chosen
#if 0
#warning skipped
#endif
```

| Target | Option | Bytes | SHA-256 |
| --- | --- | ---: | --- |
| EM44 | `-O0` | 11522 | `59e4328de1147b620fe92c210ea13955e0a0a569a348e515c9d43ca9953849d8` |
| EM44 | `-O1` | 11506 | `59a330f90293b8dd5606c084fde81a5cf74098758a3d10fa1f110bffbf57525a` |
| CP/M | `-O0` | 8073 | `d24080996f2130c6d3607315822198a30b16df0fd618ce375f98e60169703f21` |
| CP/M | `-O1` | 8073 | `d24080996f2130c6d3607315822198a30b16df0fd618ce375f98e60169703f21` |

All 32 runs on the packaged runners printed 126. EM44 returned 126.
The [CP/M runner](doc/WASM.md) reported 0, as expected for ordinary
C termination. The [C metadata check](tests/wasm/c-source-metadata.mjs)
also matched 90 native frontend cases. This sample leaves intermediate
EM for the loop, other native hosts and the broader HP-7 matrix open.

## 2026-12-12 — Turbo51 and wide EM integration

- T51-1 landed in [#279](https://github.com/CrispStrobe/ack/pull/279)
  at `e5d1d21e`. The [native checks](https://github.com/CrispStrobe/ack/actions/runs/48894582116)
  passed on Linux, macOS and Windows. The [Wasm compiler](https://github.com/CrispStrobe/ack/actions/runs/48894582286),
  [exact64](https://github.com/CrispStrobe/ack/actions/runs/48894582131)
  and [conversion tests](https://github.com/CrispStrobe/ack/actions/runs/48894582096)
  also passed. See the [Pascal dialect guide](doc/PASCAL-DIALECT.md)
  for the five 8051 platforms and remaining limits.
- [#257](https://github.com/CrispStrobe/ack/pull/257) and
  [#258](https://github.com/CrispStrobe/ack/pull/258) merged at `4d9817ca`
  and `a385fb53`. They cover opt-in wide objects, bounded interpretation,
  the optimizer and C data models. Native AArch64 code generation remains
  a separate prototype. The earlier [i51 fixture PR](https://github.com/CrispStrobe/ack/pull/245)
  closed without merging.

## 2026-12-06 — Full EM signed right shift qualification

- [#187](https://github.com/CrispStrobe/ack/pull/187) qualified `SRI 8` and
  repaired a compact optimizer error that could replace a shift count with
  a different data label's value. At `9deb5e63`, Linux x86-64 and i386
  produced the same 135 images. The native driver passed 90 runs and Node,
  Chromium, Firefox and WebKit each executed the 90 EM22/EM44 images.
  [Reproduction and per-host evidence](doc/audit/2026-12-06/em64-sri/README.md).

## 2026-12-05 — unsigned 64-bit EM shifts

Full EM executes `SLU 8` and `SRU 8` on EM22, EM24 and EM44. Both EM
optimizers preserve eight-byte shifts that could lose high bits during
constant folding. The [qualification](doc/audit/2026-12-05/w64-logical-shifts/README.md)
records raw-byte results for every defined count, predecessor refusals and
host coverage. [PR #181](https://github.com/CrispStrobe/ack/pull/181).

## 2026-12-05 — Pascal EM44 handoff and source stepping

- **Released EM44 Pascal package qualified.** Release `734ac299` compiles and
  runs the CrispLib checksum Pascal source offline in Chromium after a
  disconnected restart. Native Linux x86-64, Node and Chromium produce the
  same linked bytes per input; the interpreter prints exactly `10673` and
  `14736`. The CRC provider adds 556 linked bytes over the signature-matched
  stub. Evidence: [receipt](doc/audit/2026-12-05/pascal-em44/released-standalone.md),
  [machine-readable data](doc/audit/2026-12-05/pascal-em44/released-standalone.json).
- **Eight-byte rotates in full EM.** At `5be0d4c8`, `ROL 8` and `ROR 8`
  passed on EM22, EM24 and EM44. Both optimizers preserve width traps and
  the sign of a folded target word. The two native host builds produced 204
  byte-identical images. Four public Wasm hosts replayed the EM22/44 images
  and refused EM24. [Evidence and reproduction](doc/audit/2026-12-05/em64-rotates/README.md).
- **SC06 source-line stops delivered.** `em_int` stops on LIN/FIL events for
  breakpoints and stepping; the Wasm compiler accepts `lineNumbers` and emits
  `ack -NL`. The external-EM fixture covers C source stops, code on every
  line, and explicit rejection of the option for external EM. PR
  [#174](https://github.com/CrispStrobe/ack/pull/174), head `317e68128`.
- **Pascal supplier plan reconciled.** PR
  [#170](https://github.com/CrispStrobe/ack/pull/170) records the released
  EM44 evidence and the C89-provider handoff; the C89 provider itself remains
  open in PLAN.md.
- **Signed eight-byte integer operations in full EM.** At `ec9616a`, native
  EM22, EM24 and EM44 execute `ADI 8`, `SBI 8` and `NGI 8` with checked
  overflow and masked wraparound. Each host ABI passed the 232-check signed
  suite, including 27 refusals on the preceding interpreter. The optimized
  output preserves the first guest trap in all 23 targeted programs. Node,
  Chromium, Firefox and WebKit each executed 144 EM22/EM44 images and
  refused all 60 EM24 inputs at the public API boundary.
  [Qualification data](doc/audit/2026-12-05/em64-signed/qualification.json) and
  [reproduction commands](tests/wide-integers/README.md#full-em-signed-addition-subtraction-and-negation).
- **Consumer baseline.** Native ACK SDK `734ac299` compiled both Pascal
  providers for EM22, EM44, Linux i386, CP/M and DOS86 in CrispLib's
  [CRC-16 qualification](https://github.com/CrispStrobe/CrispLib/blob/main/docs/ack-crc16.md).

## 2026-12-05 — unsigned integer conversion in full EM

Full EM zero-extends and truncates unsigned values at two, four and eight
bytes, subject to the model's word size. Both compact optimizers retain traps
for unsupported widths. Linux x86-64 executed 168 linked fixtures on EM22,
EM24 and EM44. The predecessor refused all 39 wide-conversion fixtures.
[Qualification and reproduction](doc/EM64-UNSIGNED-CONVERSIONS.md) ·
[PR #182](https://github.com/CrispStrobe/ack/pull/182).

## 2026-12-04 — integrated batch: driver, mixed links, budget, runners

Merged through PR [#168](https://github.com/CrispStrobe/ack/pull/168),
two-parent commit `85c8e414`.

| Delivered | Evidence |
| --- | --- |
| Driver selects genuine level zero for explicit `-O0`; native mixed C/EM links pass in both orders on EM22, EM44, Linux i386, CP/M, pc86 and DOS | [#165](https://github.com/CrispStrobe/ack/pull/165), [#164](https://github.com/CrispStrobe/ack/pull/164) |
| Instruction count and next EM byte offset on an instruction-budget stop | [#166](https://github.com/CrispStrobe/ack/pull/166), `734ac299` |
| Reduced external-EM compiler package | [#167](https://github.com/CrispStrobe/ack/pull/167) |
| Standalone Linux/Wasm full-EM runners with integrity checks and five-host replay | [#169](https://github.com/CrispStrobe/ack/pull/169), [guide](doc/FULL-EM-RUNNER.md) |
| i51 round six: 407 retained firmware executions and 100 fresh guest runs | [receipt](https://github.com/CrispStrobe/ack/blob/776f13564f080858a53f2c311ef9777c408edc18/doc/audit/2026-12-04/i51-round-six/batch-52a30d27/README.md) |
| MINIX68K native C pilot: four guest results, 29 controls, readable EM bypassing `opt` at `-O0` | [receipt](https://github.com/CrispStrobe/ack/blob/67bcc144686358c2b317243bf6f1a488240da84d/doc/audit/2026-12-04/minix68k-driver-selection/README.md#hosted-linux-compiler-and-guest-replay-at-52a30d27) |
| W64-1 installed `EIDIVZ` handlers: masked divisor, one-shot reset, reinstall and `RTT` stack recovery | [receipt](https://github.com/CrispStrobe/ack/blob/8213899be4ab7b547084c7f64681e6a81d82ca83/doc/audit/2026-12-04/w64-installed-traps/README.md) |
| Exact64 candidate: initializers, comparisons, unsigned arithmetic, storage models | [EM64 continuation](doc/EM64-QUALIFICATION-2026-12-04.md) |

The [combined-source replay](https://github.com/CrispStrobe/ack/tree/85ff56357d4283d1d6e68e2af95bdc4266e1463e/doc/audit/2026-12-04/standalone-em-runner/combined-85c8e414)
covers mixed C/EM at both optimizer levels and the first Cowgol and compact
CrispBASIC programs on native Linux, Node, Chromium, Firefox and WebKit.

## 2026-12-03 — DOS matrices, target models, external EM

- **DOS86 matrix delivered.** Source `7da0314f` passes all applicable CI and
  independent source/package/raw-execution audits. Every full host records 432
  checked executions and 160 explicit exclusions; all 24 DOS86 cells execute
  with strict guest status/output. PR #125 merged as `5c3d21e9`.
  [Report](doc/WASM-DOS-MATRIX-2026-12-03.md),
  [delivery review](doc/audit/2026-12-03/dos86-matrix/delivery-review/completed-delivery.json).
- **DOS386 matrix delivered.** Source `51c3e61b` passes five applicable CI
  jobs and the independent original-artifact audit: 460 checked executions and
  132 exclusions per full host, plus portable full retained replay of 24,476
  files. PR #126 merged as `ea20570b`.
  [Plan](doc/WASM-DOS386-MATRIX-PLAN.md),
  [delivery review](doc/audit/2026-12-03/dos386-matrix/delivery-review/completed-delivery.json).
- **Declared data models delivered.** The adapter projects EM word/pointer
  sizes and default C widths/alignments from all 23 descriptors, exports
  versioned package metadata and generates a checked reference table. Fresh
  `08dbcd67` and later checkpoints pass metadata, mismatch and layout controls.
  [Report](doc/TARGET-DATA-MODELS.md).
- **External EM routes merged.** #130 defines the native EM44/C contract;
  #133/#135 add the public `.e`/`.k` API, full runner and publication checks;
  #137/#140 extend native/Wasm EM22 and CP/M; #141 adds native pc86; #144 adds
  Wasm compilation to PC86 boot images; #138 adds instruction budgeting.
  [Contract](doc/EXTERNAL-EM.md).
- **Exact64 transport and arithmetic.** #134 fixes native C integer
  diagnostics and existing Linux i386/m68020 paths; #149 adds exact I8/U8
  initializer transport and CMI8/CMU8 comparisons; #151 adds
  ADU8/SBU8/MLU8/DVU8/RMU8 with independent integer/raw-byte oracles.
  [Boundaries](doc/W64-INTEGER-BOUNDARIES-2026-12-03.md),
  [values](doc/EM64-VALUES-2026-12-03.md),
  [unsigned](doc/EM64-UNSIGNED-2026-12-03.md).

## 2026-12-02 — Wasm runtime and archive delivery

- PR #121 qualified at `d2da1324`; PR #122 merged as `4c9ee7a2`; documentation
  PR #123 completed guarded `main`/`default` alignment at observed checkpoint
  `4d6f67e0`.
- All 7,995 implementation entries belong to qualified source `4c9ee7a2`; the
  reviewed merge tree is `fbef38a7`.
- Intel macOS, Linux, Windows, numerical and consumer gates pass; the Windows
  installer bytes and the source-addressed Wasm release are independently
  audited. Two arm64 attempts failed before runner assignment and remain
  preserved; they are not passes.
- [Delivery record](doc/WASM-DELIVERY-2026-12-02.md),
  [archive-order report](doc/WASM-ARCHIVE-ORDER-2026-12-02.md),
  [delivery receipt](doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/delivery-review/completed-delivery.json).

## 2026-12-01 — 148-pair package, MIPS, EM libraries

- **Complete hosted matrix.** Clean `4d9cb494` covers 148 language/platform
  pairs across 23 maintained targets, including EM24. Node, Chromium, Firefox
  and WebKit each pass 592 native-byte comparisons and 408 checked executions,
  with 184 explicitly unexecuted cells per host. Package, embedding and offline
  gates are independently verified.
  [Completion report](doc/WASM-COMPLETION-2026-12-01.md).
- **MIPS reproducibility.** Clean `8df61430` passes deterministic assembler
  table controls, 31 builder tests, 23 target build-graph checks and 28
  Linux MIPS native/Node comparisons. PR #93 adds a single-target gate and a
  Windows tree-lookup repair.
  [Report](doc/WASM-MIPS-REPRODUCIBILITY-2026-12-01.md).
- **Main reconciliation.** Main through PR #94 is preserved in `5927b059`.
  The combined package at `c8d8746c` passes 592 native/Node comparisons and
  408 checked executions per host. PR #96 merged at `f3c8709f` and was
  reconciled into the canonical branch at `52d10674`.
- **EM library gates.** PR #105 fixes source metadata and archive padding;
  PR #108 fixes process-group cleanup in the regeneration harness. The
  permanent regeneration gate is wired into CI.
  [Libraries](doc/WASM-EM-LIBRARIES-2026-12-01.md),
  [process cleanup](doc/WASM-REBUILD-PROCESS-CLEANUP-2026-12-01.md).
- **CP/M and activity.** The [CP/M runner](doc/WASM-CPM-RUNNER-2026-11-30.md)
  is integrated; [measured i51 RAM profiles](doc/I51-MATRIX-CAPACITY-2026-12-01.md)
  replace unexecutable examples, and every i51 fixture now requires execution.

## 2026-11-30 — CP/M execution, offline, four languages, integer I/O

- **CP/M worker and editor Run.** Clean `0317e3c3` passes compiler, four-host
  execution and cold-offline gates: 116 application executions, 252 runner
  controls and 21 cold-offline editor executions. PR #57 merged as `bb92962b`.
  [Report](doc/WASM-CPM-RUNNER-2026-11-30.md).
- **Offline package lifecycle.** Verified caching, interrupted-download and
  damaged-cache repair, update isolation and a cold-browser gate with the HTTP
  origin stopped. [Report](doc/WASM-OFFLINE-2026-11-30.md).
- **Four-language hosted compiler.** Integrated main `92e02dc9` passes the
  29-cell/62-control suite in Node and Chromium and the editor gate in
  Chromium, Firefox and WebKit. [Report](doc/WASM-LANGUAGES-2026-11-30.md).
- **IEEE constants and signed zero.** All six workflows pass at `ed1c6d4c`;
  explicit quiet NaNs, signed infinities, signed zero and nearest-even byte
  emission are qualified on linux386/linux68k.
  [Report](doc/IEEE-CONSTANTS-2026-11-30.md).
- **Integer `scanf`.** The 512-character field limit is removed with streaming
  collection, width/count/`%n` accounting and unread-byte checks. All six
  workflows pass at `3c045fa4` (later combined `7b60771b`).
  [Report](doc/SCANF-INTEGER-FIELDS-2026-11-30.md).
- **Integer `printf`.** The 128-digit precision limit and signed `LONG_MIN`
  negation are removed. All six workflows pass at `eb8c7e668`.
  [Report](doc/INTEGER-PRINTF-2026-11-30.md).

## 2026-11-29 — foundation audit and native distribution controls

- Starting fork head `e1fe53f9`, 32 commits beyond upstream `f735f094`; all
  12 fork PRs and the historical branch inventory are accounted for.
  [Audit ledger](doc/AUDIT-2026-11-29.md),
  [branch inventory](doc/audit/2026-11-29/branch-inventory.json).
- A1–A3 and B1 complete at `f0a71544`: inventory, numeric/frontend audit,
  trustworthy bounded gates, README and documentation entry points.
- A5 complete: host temporary-file failures are bounded and actionable; the
  Linux archive passes 32 relocated links and 16 output-checked executions.
  [Repairs](doc/REPAIRS-2026-11-29.md).
- B2 complete: nightly mutation and forced `dev` updates removed; Linux
  packages and Windows installer artifacts build with checksums and source
  identity; publication is limited to explicit immutable tags.

## Closed task IDs

| Task | Closed scope |
| --- | --- |
| A1–A3 | Baseline inventory, compiler/runtime audit, bounded regression gates |
| A4 | Decimal conversion, scoped IEEE constants/signed zero, scoped integer `scanf`/`printf` |
| A5 | Host temporary-file and package-relocation repairs |
| B1–B2 | Documentation entry points, immutable release workflow |
| C1 (partial) | Versioned target data-model adapter and generated reference table |
| E1–E4 | Wasm stage map, native-identical artifacts, browser workers, CP/M execution |
| E5 (partial) | 148-pair matrix plus DOS86 and DOS386 execution matrices |
| F1 (bounded) | Native/Wasm external EM22/EM44 ingress, mixed links, budget and full runner |
| F2 (bounded) | Cowgol and compact CrispBASIC EM44 pilots |
| F4 (partial) | Exact64 initializers, comparisons, unsigned arithmetic, installed traps |
| M0, M3 | Reviewed foundation; hosted compiler and DOS execution qualified |

Residual items from these task IDs are listed as open work in
[PLAN.md](PLAN.md). In particular: broader A4 integer/floating I/O edges,
native package qualification (B3), the complete C1 catalog, mobile/webviews,
full MINIX68K execution, signed/shifted/converted exact64 operations, wide
addresses and native64 outputs.
