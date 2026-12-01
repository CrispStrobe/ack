# Small-board language runtime qualification — 2026-11-30

The later [PR #71 integration qualification](I51-PR71-QUALIFICATION-2026-11-30.md)
rebuilds the changed i51 backend and runtimes and records current image sizes,
execution and CI capacity scopes. The measurements below remain tied to their
earlier source revisions.

STC89 and STC15W now execute self-checking integer programs in C, Pascal,
Modula-2 and ACK BASIC. The qualification is deliberately scoped to the named
integer fixtures. Every fixture has an independently checked failure variant;
an empty program or a successful link is not the acceptance test.

The unchanged Pascal hello program also executes correctly on both targets.
The larger Pascal formatted-integer example now fits flash, but still fails
during execution because of its stack requirement. General Modula-2 `InOut`
and BASIC `PRINT` programs remain too large for these two parts. The original
capacity failures and current exclusions are retained in the audit receipts.

These are native ACK compilation and CPU-emulator results. They do not claim
physical-board testing or independently qualify the WebAssembly package.

## The actual memory limits

| Target | Maximum linked image | Xdata RAM | Main stack top | Interrupt stack reserve | Minimum stack required at reset |
| --- | ---: | ---: | ---: | ---: | ---: |
| STC89 | 8,192 bytes | 256 bytes | 224 | 32 bytes | 48 bytes |
| STC15W | 8,185 bytes | 256 bytes | 224 | 32 bytes | 48 bytes |

Initialized data, string literals, BSS and the EM stack share the xdata budget.
The remaining stack capacity is `224 - endbss`; it is not the complete 256-byte
RAM size. Reset refuses programs with less than 48 bytes remaining. Passing
that guard does not guarantee that a deeper sequence of procedure calls fits.
The limits come from the target descriptions and boot files, and the startup
guard remains unchanged:

- [STC89 description](../plat/stc89/descr) and [boot](../plat/stc89/boot.s)
- [STC15W description](../plat/stc15w/descr) and [boot](../plat/stc15w/boot.s)
- [Shared i51 startup and fatal handler](../mach/i51/libem/start.s)

The emulator's UART output includes the program exit byte. A successful quiet
program produces exactly hexadecimal `00`. Reset memory refusal produces
`ed`; an uncaught stack trap produces `10 ed`. A host emulator process exiting
with status zero is not sufficient evidence that the program succeeded.

## Qualified integer fixtures

Both `-O0` and `-O1` were compiled and executed. The image sizes below are for
the positive `-O0` cases; all positive and negative variants remain within the
target limits. Every positive fixture in this table emits exactly `00`.

| Language | Fixture | STC89 bytes | STC15W bytes | Independent failure oracle |
| --- | --- | ---: | ---: | --- |
| C | [Arithmetic](../tests/smallboard-runtime/c-arithmetic.c) | 2,447 | 2,542 | `exit(1)`, UART `01` |
| C | [Arrays](../tests/smallboard-runtime/c-arrays.c) | 2,802 | 2,897 | `exit(1)`, UART `01` |
| Pascal | [Arithmetic](../tests/smallboard-runtime/pascal-arithmetic.p) | 5,722 | 5,817 | Assertion diagnostic 68, exit 69 |
| Pascal | [Arrays](../tests/smallboard-runtime/pascal-arrays.p) | 5,773 | 5,868 | Assertion diagnostic 68, exit 69 |
| Modula-2 | [Arithmetic](../tests/smallboard-runtime/modula2-arithmetic.mod) | 4,223 | 4,318 | Diagnostic 123, exit 124 |
| Modula-2 | [Arrays](../tests/smallboard-runtime/modula2-arrays.mod) | 4,833 | 4,928 | Diagnostic 125, exit 126 |
| BASIC | [Arithmetic](../tests/smallboard-runtime/basic-arithmetic.bas) | 5,087 | 5,182 | `ERROR 3`, exit 255 |
| BASIC | [Branches](../tests/smallboard-runtime/basic-branches.bas) | 5,073 | 5,168 | `ERROR 5`, exit 255 |

These exercise procedure calls, multiplication, loops, reference/pointer
parameters, arrays, conditions and language-specific assertions/errors. The C
fixtures call `exit` explicitly so that the platform status byte proves the
result. The arithmetic result is 91 with factorial 720; the array result is 55.
The harness deliberately changes an expected result in each source and checks
the complete diagnostic and exit byte.

An additional [BASIC `ON ERROR` fixture](../tests/smallboard-runtime/basic-onerror.bas)
checks nonlocal recovery and `ERR`. Its positive case emits
`LINE 0:ERROR 3\n` followed by `00`; the failing variant also emits
`LINE 0:ERROR 5\n` followed by `ff`. It occupies 4,821/4,916 bytes.

[The integer harness](../scripts/test-smallboard-runtime.py) passed **72/72**
cells: nine fixtures, two targets, two optimization modes and positive/negative
variants. This supports an explicit integer profile on these boards; it does
not establish unrestricted standard-library support.

## Before and after, including the remaining exclusions

The baseline source tree is `8f47b283737d348289aa63c77f31c9632a9639c1`, after
reconciling PR 63 with the newer m68k change and i51 return/debug changes. The
final runtime source tree is `9464f8fdeeb65472afb45941d8fd51c16b3a756d`.
The audit also records hashes of the staged compiler executables, runtime
archives, harnesses, sources and linked artifacts, so content identity does
not depend solely on these local commit IDs.

| Program | Original STC89/STC15W bytes | Current STC89/STC15W bytes | Current execution on both small parts |
| --- | ---: | ---: | --- |
| Empty Pascal | 5,933 / 6,028 | 5,065 / 5,160 | Exit 0; measurement only |
| Empty Modula-2 | 10,469 / 10,564 | 3,752 / 3,847 | Exit 0; measurement only |
| BASIC `END` | 17,148 / 17,243 | 4,708 / 4,803 | Exit 0; measurement only |
| Pascal hello | 6,969 / 7,064 | 5,954 / 6,049 | Exact hello text and exit 0 |
| Pascal full integers | 8,201 / 8,296 | 7,225 / 7,320 | Stack trap `10 ed` |
| Pascal old compact integers | 7,609 / 7,704 | 6,594 / 6,689 | Stack trap `10 ed` |
| Modula-2 `InOut` hello | 29,279 / 29,374 | 27,283 / 27,378 | Rejected by the unchanged flash limit |
| BASIC `PRINT` hello | 28,837 / 28,932 | 28,728 / 28,823 | Rejected by the unchanged flash limit |

The previously recorded 9-byte/111-byte Pascal flash excess is resolved.
However, the original compact Pascal fixture only fitted flash: it did not
fit the board's RAM. Its baseline `endbss` was 235, above the main stack top,
and actual execution returned reset refusal `ed`. The original hello fixture
also returned `ed`, with only 38 stack bytes available. Those original failures
are preserved rather than replaced by the newer observations.

Current static/stack budgets make the remaining distinction explicit:

| Pascal fixture | Current `endbss` | Stack available below 224 | Observation |
| --- | ---: | ---: | --- |
| Hello | 115 | 109 bytes | Executes successfully |
| Full formatted integers | 154 | 70 bytes | Passes reset, traps while running |
| Old compact console arithmetic | 164 | 60 bytes | Passes reset, traps while running |

The current Modula-2 hello has `endbss=1003`; BASIC hello has `endbss=932`.
Their console examples would also exceed RAM if the flash guard were bypassed.
No oversized image was loaded into the CPU emulator. Raw linker output was
used only to inspect `endbss` for the capacity record.

## Runtime changes and preserved behavior

Pascal diagnostics stream their output instead of building a large automatic
message buffer. Numeric Modula-2 diagnostics avoid pulling the whole
`Traps`/`Arguments` console path into a minimal program. Numeric BASIC errors
use direct writes rather than `printf`. Both textual and numeric configurations
are retained. The host regression checks source names, missing context, long
filenames, signed minima, warning return and fatal status, under UBSan.

C's 32-entry `atexit` table and Modula-2's 32-entry `CallAtEnd` table now reside
in the archive members which implement registration. Programs that register no
callbacks do not pull those tables into RAM. Cleanup still supports all 32
entries, reverse registration order and registration while cleanup is running.
The tests cover empty cleanup, ordering, capacity/overflow, dynamic registration
and repeated cleanup on the host. Target execution checks both C and Modula-2
runtime interfaces on STC89, STC15W and STC12 at both optimization levels.

Only STC89 and STC15W disable Modula-2's Unix-signal setup: their bare-metal
monitor has no Unix signals. EM trap handling remains active. BASIC uses an
equivalent direct EM dispatcher on those same two targets, preserving the
monitor's mappings to `SIGFPE`, `SIGSEGV`, `SIGBUS` and `SIGSYS`, previous-handler
fallback, one-time installation and `ON ERROR` recovery. Other targets retain
the existing initialization path. Two emitted BASIC scratch slots that have no
references were removed.

The i51 backend currently emits debug labels without maintaining the historical
runtime `LIN`/`FIL` block. The two small targets therefore disable diagnostic
source-context reads, avoiding interpretation of ordinary xdata at addresses
0/4 as a filename pointer. They still emit numeric diagnostics and exit status.

Pascal's compiler descriptor and runtime now agree on eight-byte file buffers
for these two targets (`-B8` and `PC_BUFLEN=8`). `_wrs` skips a redundant wrapper
when width and length are already equal. Boolean writers are in their own
archive member, so ordinary string output does not retain the Boolean strings.
Boolean output, width padding, truncation and empty-width behavior are checked
on STC12; the unchanged hello example crosses two eight-byte buffer boundaries
on each small target. All eight console regression cells pass.

## Reproduction and audit

Build ACK normally with these platforms enabled, and build
`scripts/stc12-run/emu8051-run.c` against emu8051-stc commit
`df59238dbd557083b1270a1f8d615099431b722a`. Run the following from the repository
root, replacing the staging and runner paths with the local build locations:

```sh
python3 scripts/test-runtime-diagnostics.py
python3 scripts/test-exit-callbacks.py --staging .obj/smallboards/staging --emu8051-run .obj/emu8051-run
python3 scripts/test-smallboard-runtime.py --staging .obj/smallboards/staging --emu8051-run .obj/emu8051-run
python3 scripts/test-pascal-writes.py --staging .obj/smallboards/staging --emu8051-run .obj/emu8051-run
python3 doc/audit/2026-11-30/smallboard-runtimes/probe-capacity.py --staging .obj/smallboards/staging --runner .obj/emu8051-run --compiler-revision 9464f8fdeeb65472afb45941d8fd51c16b3a756d --output .obj/smallboards/final-capacity
```

The scripts compile each fixture under the short relative filename `main.p`,
`main.mod`, `main.bas` or `main.c`, and record its hash. This matters because
stored source filenames also consume memory on these targets. Neither compiler
optimization level can remove the deliberately failing checks in the negative
controls, as their exact diagnostic/status output demonstrates.

The [audit index](audit/2026-11-30/smallboard-runtimes/index.json) identifies the
compressed raw receipts and their hashes. It contains the original 42-cell
baseline, a repeated 40-cell baseline capacity/RAM probe, the 40-cell current
probe, 72 integer execution cells, eight Pascal output cells, nine host
diagnostic configurations and 48 callback execution cells plus their two host
runtimes. All 28 overlapping measurements in the original and repeated baseline
agree in image size; available artifact hashes and UART bytes agree as well.
