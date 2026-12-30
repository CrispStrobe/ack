# Compiler host widths and ACK archive fields

The [host check](../scripts/test-host-widths.py) compiles a
[C probe](../tests/host/widths.c) with ACK's object I/O routines and the
[arithmetic helper](../util/ego/sr/sr_word.h) used by EGO. It needs no
generated headers or staged compiler. The host ABI is independent of the
[target data model](TARGET-DATA-MODELS.md).

## What is measured

The following sizes are in bytes. The test requires eight-bit bytes.

| Host model | `int` | `long`, `arith`, EGO `offset` | pointer | in-memory `ranlib` | in-memory `outname` |
| --- | ---: | ---: | ---: | ---: | ---: |
| LP64 Linux and macOS | 4 | 8 | 8 | 16 | 16 |
| LLP64 Windows x64 | 4 | 4 | 8 | 16 | 16 |
| wasm32 | 4 | 4 | 4 | 8 | 12 |

[EM labels](../modules/h/em_label.h) are unsigned 32-bit integers.
[EGO label IDs](../util/ego/share/types.h) are signed 16-bit integers.
The probe checks both types and round-trips 0, 255, 256 and 32767 through
ACK's two-byte integer routines. This does not extend the legal compact EM
label range. Pointers in the in-memory symbol unions do not set the size
of a file offset.

## Checks and original failure

- Python independently packs 82 bytes comprising four label values, eight
  signed offsets spanning `INT32_MIN` to `INT32_MAX`, two eight-byte
  [archive index records](../h/ranlib.h) and one 26-byte
  [member header](../h/arch.h). ACK writes the records and reads them
  back. The byte comparison includes the timestamp and padding.
- The [archive reader](../modules/src/object/rd_arhdr.c) used to shift
  the signed high word of the timestamp and size left by 16. With the old
  reader from [bf29dac](https://github.com/CrispStrobe/ack/commit/bf29dac9cd505dd294e3dfd4e8b08ae9e5535e83),
  GCC 14.2 UBSan reported left shifts of negative values `-32768` and
  `-1` for the minimum timestamp and a deliberately invalid negative
  size. Multiplying by 65536 and adding an unsigned low word preserves
  both results within the range of a 32-bit signed long. The archiver's
  existing negative-size check still applies.
- The [read](../modules/src/object/rd_bytes.c) and
  [write](../modules/src/object/wr_bytes.c) chunk limits now use
  `INT_MAX`. Clang 19 rejected the old signed shift into bit 31 with
  `-Werror=shift-sign-overflow`. The probe enables this diagnostic with
  Clang and Emscripten.
- Three synthetic wide [object headers](../modules/src/object/rd.c)
  test the declared file extent at `INT32_MAX`, at the next byte and
  beyond `UINT32_MAX`. The middle case must be rejected on 32-bit-long
  hosts. The last case must be rejected everywhere. The test verifies
  the diagnostic and callback count without creating multi-gigabyte files.
- For classic objects, placing one ten-byte relocation at `LONG_MAX`
  triggered signed overflow in both `rd_ohead` and `wr_ohead` on wasm32.
  Compute the end of the emitted data, relocations, names and strings
  in 64 bits before the first section seek. Include the archive base
  when reading. The tests accept a classic header ending exactly at
  `INT32_MAX`, move it one byte into an archive and exercise the original
  relocation case. A writer refusal must leave zero output bytes. The
  wide writer also checks the existing 32-bit file limit.
- The shared symbol reader used to sign-extend a name offset of
  `0x80000000` to `-2147483648` even on LP64. It now decodes this
  position unsigned and rejects it when it exceeds the host's
  `LONG_MAX`. Zero still means no name. Three pairs of 12-byte name
  records check that sentinel, `0x7fffffff`, `0x80000000` and
  `0x80010000` together with a high-bit symbol value. These isolated
  field checks require no large string area. The file layout, symbol
  value and in-memory union are unchanged.
- The [loop reducer](../util/ego/sr/sr_reduce.c) and probe share the
  same unsigned recurrence calculation. Six controls cover distances
  14, 15, 1 and 31, negative steps, truncation to a word and overflowing
  32-bit products. The [optimizer suite](../scripts/test-ego-strength-reduction.py)
  checks instruction selection and guest behavior separately.

## Compact EM integer initializers

CG and NCG read `ICON` and `UCON` as decimal strings with an explicit
byte count. The declared size is 1, 2, 4 or 8 bytes. Individual targets
can impose narrower limits. For a field of *n* bits the readers accept
nonnegative values through 2ⁿ − 1. `ICON` also accepts negative values
down to −2ⁿ⁻¹. The C frontend uses positive `ICON` values for unsigned
switch keys, including `4294967295I4` on EM22.

CG, NCG and [em_ass](../util/ass/assci.c) use the same
[decimal parser](../h/em_initializer.h) to check every digit.
A leading plus and leading zeros are valid. A bare sign, embedded NUL,
trailing text, negative `UCON` or out-of-range magnitude is an error.
Word values with bit 31 set can print as negative assembly operands.
For example, `4294967295U4` and `-1I4` both produce four `ff` bytes.
The [code generators](../mach/proto/compact.h) pass eight-byte
initializers to target emitters as decimal text.

For EM22 and EM44, `em_ass` accepts the same one-, two- and four-byte
bit patterns and writes the low byte first. Eight-byte `ICON` values
must fit a signed 64-bit integer. In EM44W, every `ICON` must fit the
signed range for its declared width. Use `4294967295U4` for an unsigned
all-ones word in EM44W.

Run the [reader checks](../scripts/test-compact-reader.py) from the
repository root.

```sh
make mach/z80/+cg mach/6500/+cg plat/linux386/+ncg util/ass/+ass
python3 scripts/test-compact-reader.py
```

The tests feed compact EM directly to the Z80 and 6500 CG backends,
the Linux i386 NCG backend and `em_ass`. They check assembly directives,
load-file descriptors and payloads, exit status and diagnostics. Pass
`--obj DIR` to test a build made with `OBJ=DIR`.

## NCG symbol offsets

[NCG](../mach/proto/ncg/gencode.c) allocates space for the complete
symbol and formatted offset when replacing an EM operand. A zero offset
leaves the name unchanged. Positive offsets use `name+7`, negative
offsets use `name -7` and an empty address becomes `0`.

Run `python3 scripts/test-codegen-compute.py` to check a 499-byte
symbol at both limits of the host `long` and exercise CG and NCG
arithmetic. The test uses the host C compiler with UBSan by default.

## Object-size totals

`asize` reports the sum of classic object section sizes, including
uninitialized target storage. Each `os_size` field is unsigned 32-bit;
the total is now an unsigned 64-bit value and uses the matching decimal
and hexadecimal formats. This preserves totals independently of the
compiler host's `long` width. It does not change object fields, target
addresses, reader limits or the command's existing argument/error behavior.

The previous signed-`long` accumulator could produce negative decimal
totals on Windows LLP64 and wasm32 at `2^31`, then wrap at `2^32`.
The [regression](../scripts/test-asize.py) encodes valid relocatable objects
with uninitialized sections, so large storage sizes need only small files.
Python integer sums provide an independent oracle for 13 exact output
checks: individual 32-bit boundaries, sums above 32 bits, all 64 supported
sections, the default `a.out` input and multiple inputs with independent
totals. The largest fixture is 1,300 bytes; it declares no emitted data.

```sh
python3 scripts/test-asize.py --model lp64 --cc gcc --sanitize
python3 scripts/test-asize.py --model ilp32 --cc gcc --sanitize \
  --baseline-ref 1057486a2f5492ca6e1821f1b41387612fef87f2
python3 scripts/test-asize.py --asize "$ACKDIR/bin/asize"
```

The ILP32 command needs GCC multilib and the named Git revision. The full
push gate checks both the actual installed tool and this real 32-bit build,
including the original tool's eight incorrect outputs. The separate host
matrix runs the same candidate cases on Linux, both Macs, Windows and
wasm32. Each receipt records source or installed-tool identity, fixture
hashes, full outputs and the measured host-model build constraint. A
successful LP64 comparison alone cannot establish the long32 correction.

[PR #376](https://github.com/CrispStrobe/ack/pull/376) is integrated at
`fa73ddde` after the full 128-step source gate. The
[retained qualification](audit/2026-12-14/asize-qualification/README.md)
verifies the actual ILP32 before/after outputs, Linux/Intel Mac/Windows/wasm32
reports and a fresh 13-case replay of the downloaded Linux SDK tool. Apple
Silicon was cancelled without an assigned runner or executed steps. The older frozen
release candidate retains its original source and qualification scope.

## Archive traversal

A ranlib index containing the single name `ab` can store a three-byte
string table and an external pad, or include that pad in the table.
With the first encoding, `aal t` used to read the pad as the first byte
of the next header. The [archiver regression](../tests/archiver/positions.py)
places the same object at byte 48 in both archives. It checks listings,
member selection, printing, deletion, the bytes of a rewritten archive,
and appending. Read-only operations no longer create a temporary archive.

The two archiver builds share the check for the padded end position.
Fixtures with just the magic and a 26-byte header exercise the limit of
the host's `long` for both an index and an ordinary file.

## EGO compact libraries

EGO reads `.ma` library headers separately from the shared object reader.
Its signed high-word shifts produced host-dependent date/size decoding.
The reader now decodes signed 32-bit fields without signed shifts, rejects
negative sizes and checks each member's end against both `LONG_MAX` and the
actual file length. It distinguishes a short header or read failure from
normal EOF and checks every archive seek and position query. Historical
archives may still omit a final odd member's padding byte.

Member EOF stays stable across repeated reads. Opening another archive resets
the compact-reader state, including when an archive is the first input.
Message strings use their actual length-plus-bytes format, so valid source
metadata before the exported-name message no longer hangs the optimizer.
Truncated strings/identifiers, negative lengths and unterminated messages
produce diagnostics.

The [isolated probe](../scripts/test-ego-archive.py) compiles both real reader
units and runs 84 cases, including exact signed header values, raw string
bytes, both constant formats, useful/skipped members, injected I/O failures
and a translated file origin at `LONG_MAX`. It allocates only small files.

```sh
python3 scripts/test-ego-archive.py --model lp64 --cc gcc --sanitize
python3 scripts/test-ego-archive.py --model wasm32 --cc emcc --sanitize
python3 scripts/test-ego-library.py --staging .obj/staging --output .obj/ego-library
```

Use `--model llp64 --cc gcc` on native Windows. Both macOS architectures use
`lp64` with Clang. The host-width workflow runs these profiles separately.
Optional `--baseline-ref` on the isolated probe and `--baseline-staging` on
the installed check preserve before/after witnesses.

The [local audit](audit/2026-12-12/ego-archive.json) records 84 successful
fatal-UBSan checks each on Linux LP64 and wasm32. The local Emscripten 3.1.69
check is supplementary to the pinned hosted build. Replacing only the `ic`
component of the verified SDK passed 24 C/Pascal/Modula-2/BASIC executions
on EM22/24/44 at `-O2`/`-O6`, 24 valid-library executions, 24 malformed-library
refusals and three archive-first checks. All 42 preserved images matched
the original SDK byte for byte. Hosted full builds remain a separate gate.

The [five-host audit completed on 13 December 2026](audit/2026-12-13/ego-five-hosts.json)
verifies the original artifact ZIPs and 84 reader cases per host on Linux LP64,
wasm32, Intel macOS, Apple Silicon and Windows LLP64. The reader sources match
between these receipts and the checked repository files. All 83 host-independent
case results agree. For the huge-member refusal, LP64 detects truncated data;
long32 hosts first reject the file offset. The Apple Silicon receipt is
byte-identical to Intel macOS. Linux and wasm32 used sanitizers; the other
three profiles did not. These 420 case results complete the focused reader
acceptance and preserve the wider host-conversion audit as separate work.

## Archive output

ACK reads member sizes and ranlib positions as signed 32-bit values.
`aal` counts member positions before adding the magic, index header,
entries and padded string data. It now checks the resulting positions
and index size before opening the original archive for replacement.
It also checks the final byte extent against the host seek limit.
The signed field limit applies to each indexed member's start, not
to the combined length of raw members on a 64-bit host.

The [output probe](../tests/archiver/ranlib.c) seeds two symbol records
and runs the ordinary rewrite on two short raw files. The 58-byte prefix
puts the second index entry's member at `0x7ffffffe` in the accepted
case. The test compares the serialized fields and requires an unchanged
input for `0x80000000`, a position near `LONG_MAX`, excessive symbol
and string counts, and a final extent beyond the host's range. These
synthetic offsets test arithmetic without allocating a multi-gigabyte
archive.

Run `python3 -B tests/archiver/positions.py --model lp64 --cc gcc --sanitize`
on Linux. For other hosts use the model, compiler and sanitizer options
listed under [Reproduction](#reproduction).

## From symbol offsets to host pointers

The [symbol display check](../scripts/test-host-symbols.py) builds the real
`anm` and `ashow` tools against the shared reader. It supplies a 124-byte
object with two 8086 sections, one unnamed section symbol, three different
string offsets and an absolute symbol valued `0x89abcdef`. The test checks
the sorted `anm` rows, the names in file order from `ashow` and the high-bit
value. The fixture's SHA-256 is
`4eba9fe2b3575d54909c1a18d4be3d40c5c8305e1af8158cac0c524b5250a25c`.

- `anm` used to cast a string pointer to `long` and back, losing its upper
  half on LLP64. It now subtracts the file offsets, checks the string and
  adds the relative offset to the original pointer. It also reads one
  8086 section at a time. Reading both into a single structure gave
  incorrect names and addresses even on Linux x86-64.
- `ashow` and the linker's second pass now explicitly store a null pointer
  for an unnamed symbol. In the LLP64 symbol union the zero offset occupies
  only four of the pointer's eight bytes. The other four can still hold
  the on-disk symbol type and descriptor.
- In a 28-byte archive prefix, wasm32 UBSan caught both `28 + 2147483647`
  when skipping the index and `2147483647 + 1` when rounding an odd member.
  `anm` now checks the signed size, current position and pad before
  adding. The same headers fit on LP64. The test also covers the largest
  even position below that boundary, an odd index followed by an object,
  a negative length, a truncated header and three invalid symbol names.
  A short header ends iteration even if the read error callback returns.
- If rewinding a plain object fails after the magic probe, `anm` reports
  the input path and returns a failure status after processing the other
  inputs. The host test forces the first rewind to fail and checks the
  full symbol output of the next object.
- GCC with UBSan and Clang on Linux x86-64 and Emscripten 4.0.23 with
  UBSan under Node produced identical output. The Windows x64 cross-build
  rejected the original pointer casts and linked both corrected utilities.
  Both macOS architectures also cross-linked. Native Windows and macOS
  runs remain separate. The display check does not exercise the linker's
  low-memory fallback.

### Shared reader positioning

The shared ACK object reader checks seeks before reading a different object
part. A failed seek calls the reader's error handler before reading or
advancing the part cursor. A retry seeks again to the original position.

The [host widths probe](../scripts/test-host-widths.py) injects a seek error
before a section header, emitted bytes, a relocation, a name, and a string
table. Each check verifies the destination and cursor by retrying the same
read and checking the decoded data.

### Shared writer streams

The object writer truncates the file when opening its first output stream.
It opens the remaining streams on the same file and closes any streams
already opened if another open fails. Stream close errors reach the writer
callback after the streams have been closed.

The [host widths probe](../scripts/test-host-widths.py) checks an output path
with a missing parent directory, an injected failure after two streams open,
and two injected close errors. It verifies that no streams are left open and
that a subsequent write produces the expected object header.

### Object stripping

`astrip` checks that the staged header and payload are ready to read before
opening the original for writing. The utility reports an error if flushing or
rewinding the staging file fails. It also checks the final output close and
retains a failure status when another input in the same invocation succeeds.

The [object stripping test](../scripts/test-astrip.py) compares the output of a
771-byte emitted section to independently packed bytes. It checks a short input,
a missing input in both argument orders, a failed staging open and flush, and a
failed final close. Failures before replacement leave the input intact.

## Classic load images at high addresses

The [image regression](../scripts/test-host-images.py) compiles
`aout2bin`, `aout2hex` and `aout2uf2` with their shared
[layout code](../util/amisc/aimage.c). A 257-byte section starting
at `0xffffff00` used to produce a second UF2 block at zero and a HEX
record at zero on Linux x86-64. On hosts with a 32-bit `long`, the
old symbol lookup also confused upper-half addresses with a missing
`endrom` symbol.

The writers now accept the last byte at `0xffffffff` and reject
placements beyond it before opening the output. The file offsets,
exclusive ends and size of the padded UF2 image use 64-bit arithmetic.
HEX data records stop whenever the upper 16 bits of the address change.
Classic objects retain 32-bit addresses and the writers still refuse
wide objects.

Each section's file bytes must fit its memory allocation and the emitted
area between the section headers and relocation table. A section with no
emitted bytes contributes zeroes to a flat image and occupies no space in
the ROM layout. This prevents an unused `endrom` address from adding
padding or a whole extra UF2 block.

The 57 cases cover flat images with a zero-filled tail, empty sections,
ROM data at the final page and final byte, an unaligned HEX window
crossing, one- and two-block UF2 padding, invalid command-line values,
missing symbols and declared file ranges. The test compares full output
bytes (normalizing HEX line endings) or requires the diagnostic and an
unchanged output file.
These are small synthetic objects. The check does not load an image on
physical hardware or allocate a 4 GiB buffer.

## Flat and i51 image limits

`aslod` converts classic four/five-section flat objects and seven-section
i51 objects. Its `-l`, `-m` and `-i` limits are now checked as complete
unsigned 32-bit target constants. Previously, a value such as `0x100000000`
could narrow to zero on LP64, disabling the limit. Bare hexadecimal prefixes,
negative values, trailing characters and host-library range errors are refused.
Zero explicitly retains its documented limit-disabled meaning.

The converter decodes disk words with unsigned shifts and calculates section
endpoints, alignment, RAM limits and the packed ROM size in 64 bits. Sections
must have nonzero alignment and no more initial file bytes than their memory
size. The last target byte at `0xffffffff` is valid; the exclusive endpoint
at `0x100000000` remains representable while checking limits. Flat image size
includes the padding before DATA. ROM images append DATA and i51 IDATA copies
without their RAM address gaps. Prefix bytes do not count toward `-l`, but
do count toward the 65536-byte, zero-based Intel HEX limit.

Header, layout, numeric and limit errors are detected before opening a named
destination. Missing prefix files and an oversized HEX prefix are also refused
before replacing it. The converter checks actual stream reads and writes;
an I/O failure removes a partial named output. This is a focused width and
image-limit check, not a complete validation of all ACK file-offset metadata.

Run `python3 scripts/test-aslod.py --model lp64 --cc gcc --sanitize` for the
actual-source regression, or use `--aslod /path/to/sdk/bin/aslod` to check an
installed tool without rebuilding it. The independent Python fixtures compare
complete binary and HEX bytes, padding and i51 copies, check exact limit
diagnostics, and require existing output to survive preflight failures. The
five-host width workflow runs the component check; full Linux CI repeats it
against the installed SDK alongside the existing five-platform i51 boundary
checks. Both host acceptance and SDK identity retain their own receipts.

[#351](https://github.com/CrispStrobe/ack/pull/351) integrates the exact
qualified tree at `1172fc86`, after head `a10a6085` passed all 120 steps of
the full push CI. The [installed SDK audit](audit/2026-12-13/aslod-installed-hosted.json)
verifies 139 converter cases, all 45 i51 RAM-boundary cases and five platform
contracts against the actual downloaded SDK. The converter cases comprise
51 exact outputs, 87 refusals preserving the destination and one truncated
payload failure that removes partial output.

The [profile acceptance](audit/2026-12-13/aslod-profile-acceptance.json)
checks identical complete case dictionaries across this Linux SDK, a local
Linux component under fatal UBSan, Windows LLP64, both Mac architectures and
wasm32 under fatal UBSan. The [completed hosted source-matrix audit](audit/2026-12-13/aslod-five-hosts-complete.json)
now verifies all five ZIP digests and 695 matching checks, including the final
Linux fatal-UBSan job. The original four-host checkpoint remains unchanged.
The [original preflight](audit/2026-12-13/aslod.json) retains
five predecessor failures, 23 valid predecessor controls and the independent
120-layout byte comparison of original/current components with a Python oracle.

## ELF32 field and segment limits

`aelflod` writes ELF32 executables for the six Linux targets. Its `-a`, `-m`
and `-f` options now accept complete unsigned 8-, 16- and 32-bit values,
respectively, in decimal, octal or hexadecimal. Signs, whitespace, missing
digits, trailing text and values outside the field's range are errors.

Section endpoints, alignment rounding and the complete load-segment span
are checked with 64-bit arithmetic before narrowing to ELF fields. An exclusive
virtual endpoint of `0x100000000` is allowed, but a `p_memsz` of that size
cannot be encoded in ELF32 and is rejected. Zero and non-power-of-two section
alignments, initialized bytes exceeding a section's memory size, wrapped
BSS rounding and overflowing ELF table offsets are refused. ACK symbol-table
offsets are checked before seeking or converting to host `long`; a long32
host reports an explicit limit when the required seek or name offset cannot
be represented. This is separate from complete ACK metadata validation.

The converter validates headers, layouts and symbol metadata before opening
a named destination. Those refusals preserve an existing file. A truncated
section payload or output failure removes the partial named output. Header
padding is written even when every initialized section is empty, so the file
contains the bytes advertised by `p_filesz`. Buffered output errors are checked
when flushing and closing the stream.

Run `python3 scripts/test-aelflod.py --model lp64 --cc gcc --sanitize` for the
component regression, or `--aelflod /path/to/sdk/bin/aelflod` for an installed
converter. The [local preflight](audit/2026-12-13/aelflod-preflight.json)
passes 144 independent byte/diagnostic cases under fatal GCC UBSan: 45 exact
outputs and 99 refusals. Eight predecessor failures and 19 valid predecessor
controls are retained. The [complete reports](audit/2026-12-13/aelflod-preflight-reports.json.gz)
also compare actual linked ACK outputs: all six Linux target routes and the
three clean supported debugger routes remain byte-identical. These are
conversion checks, not native execution results.

[#353](https://github.com/CrispStrobe/ack/pull/353) merged at `b03cb7a6` after
exact head `4b2a418f` passed all 122 steps in the
[full push build](https://github.com/CrispStrobe/ack/actions/runs/49105491775).
The [five-host audit](audit/2026-12-13/aelflod-five-hosts.json) verifies the
downloaded ZIPs, measured ABIs and source identities on Linux LP64, Windows
LLP64, both macOS architectures and wasm32. All five agree on all 144 cases
(720 checks); Linux and wasm32 used fatal UBSan. The
[original host reports](audit/2026-12-13/aelflod-five-hosts-reports.json.gz)
retain the per-case byte and diagnostic receipts.

The [actual packaged SDK audit](audit/2026-12-13/aelflod-installed-sdk.json)
verifies all 928 installed entries and exact source/tree identity. Its
`bin/aelflod` matches the staged executable, and a fresh 144-case replay
matches staging and all five hosts. The
[SDK reports](audit/2026-12-13/aelflod-installed-sdk-reports.json.gz) also
retain the hosted 32 relocated links and 16 output-checked executions,
separate from the fresh converter replay. These checks qualify this
post-candidate correction; they do not change the frozen `a10a6085` release.

## AVR flash conversion

`aihexlod` formerly read every symbol entry into a fixed 65-entry array,
although its output path never used symbol names. A normal object with
66 distinct symbols caused the installed predecessor to abort. The same
input now produces the independently expected Intel HEX bytes. The
converter reads only the needed little-endian header and section fields;
unused symbol and string tables no longer impose a conversion limit.

The existing address-space convention is preserved: initialized sections
at base zero are emitted as flash; nonzero initialized sections produce
warnings and are omitted. Each contributing section must fit in 32 KiB.
This change does not add SRAM initialization images, infer section names,
or change overlapping base-zero section behavior.

The converter checks the header, section table, flash lengths and host
seek offsets and reads all emitted flash bytes before producing any HEX
records. A truncated flash section leaves an existing destination intact
and produces no stdout, even if an earlier section is complete. An output
write error fails and removes a partial named output. Buffered stdout
errors also fail.

The [independent regression](../scripts/test-aihexlod.py) checks 50 cases,
including exact HEX bytes and checksums, record boundaries, full flash,
65 through 65,535 unique symbol records, unchanged warnings, destination
preservation and an incomplete section at a nonzero address. Linux also
checks buffered stdout failure, bringing its installed-tool gate to 51 cases.
HEX newlines are normalized across Windows and POSIX. Binary input hashes
remain exact. The diagnostic for an offset of `0xffffffff` depends on the
host's `long` width.

```sh
python3 scripts/test-aihexlod.py --model lp64 --cc gcc --sanitize \
  --stdout-error-device /dev/full
python3 scripts/test-aihexlod.py --model wasm32 --cc emcc --sanitize
python3 scripts/test-aihexlod.py --aihexlod /path/to/ack/bin/aihexlod \
  --stdout-error-device /dev/full
```

The [source-bound preflight](audit/2026-12-13/aihexlod-preflight.json)
retains the original SDK failures, original-source AddressSanitizer reports,
fixed fatal-UBSan results and 30 matching valid predecessor controls.
Ten original/fixed observations include a real named-output write failure
produced by a per-child file-size limit; the new converter reports failure
and removes the partial output. The five-host and full installed-SDK CI
checks qualify the published candidate separately. No AVR hardware or
complete backend qualification is implied. This is post-candidate work:
frozen release `a10a6085` retains the older converter.

The [completed five-host audit](audit/2026-12-13/aihexlod-five-hosts.json)
verifies all 235 checks from the [host-width run](https://github.com/CrispStrobe/ack/actions/runs/49119088482).
All 46 host-independent case dictionaries agree with the local preflight.
For `maximum-file-offset`, long32 profiles reject the seek before replacing
output; LP64 profiles can seek and then remove partial output after the
deliberately missing payload is detected. Linux and wasm32 use fatal UBSan.
The [raw host reports](audit/2026-12-13/aihexlod-five-hosts-reports.json.gz)
retain the original CI observations; foreign executables were not rerun here.

The [actual full-CI Linux SDK audit](audit/2026-12-13/aihexlod-installed-sdk.json)
verifies the package, embedded source and all 928 installed entries. Its
fresh 48-case converter replay exactly matches the hosted installed check
and local fatal-UBSan cases. The separate [SDK reports](audit/2026-12-13/aihexlod-installed-sdk-reports.json.gz)
retain the original 32 relocated links, 16 output-checked executions and
104-tool runtime scan. All 124 full push CI steps passed at `0e54f40b`.
The [integration receipt](audit/2026-12-13/aihexlod-integration.json)
binds that head, the synthetic CI checkout and merge `457a003f`
to the same complete tree. The historical `a10a6085` SDK remains unchanged.

## Relocations across linker blocks

The classic linker can reread a section in blocks when it cannot keep the
whole section in memory. It used to write each block before reading the
next one. A four-byte relocation beginning at section offset 32,767 then
changed only its first byte. Adding `0x12345678` to `0x7fffffff` produced
`0x7fffff77` in this path and `0x92345677` in memory.

The [second pass](../util/led/finish.c) now reads up to seven extra bytes,
enough for a pair of PowerPC instructions. It applies each relocation in
the block where it starts and carries the updated bytes into the next
block. The last read stops at the end of the section. The classic
[relocation arithmetic](../util/led/relocate.c) uses a 64-bit intermediate
before writing the target field. GCC UBSan also caught signed left shifts
in PowerPC high-half assembly and MIPS branch decoding. Both use unsigned
operations now.

The [regression](../scripts/test-host-linker.py) builds the real linker
with a [test entry point](../tests/host/led.c) that can select the
file-backed path without exhausting memory. Ten inputs cover a small
section, multiple blocks with more than 64 records, PowerPC pairs and
single branches, MIPS, signed ARM, AVR and Thumb branches, and VideoCore IV
loads and branches. Each includes an unnamed local symbol. Python
packs the expected bytes independently, including the symbol strings
and any retained relocations. The two strategies and four output modes
(default, `-s`, `-c`, `-r`) give 80 complete file comparisons. Linking
each partial object again gives another 20. Testing ARM branches at
different final bases adds 18 complete comparisons and 12 expected
refusals. Both strategies must agree on all 118 outputs and reject
misaligned and out-of-range ARM branches. Allocator
exhaustion and overlapping relocation records are outside this test.
Wide links still require the in-memory strategy.

### Linker input positioning

The classic linker checks object rewinds and archive member seeks in
both linking strategies. The i51 overlay pass checks its own input
seeks. If a seek fails, the linker reports the input path and byte offset
and stops before attempting to read from the previous position.

The [host linker suite](../scripts/test-host-linker.py) first links a
plain object and a reference resolved by an indexed archive. It then
injects an I/O failure at each input seek and checks the diagnostic,
nonzero exit, and absence of an output file. Both inputs run through
the in-memory, file-backed, and i51 overlay routes.

For an AVR branch with an addend of −2 bytes and a symbol at byte 8,
the linker must use byte 6 as the destination. Zero extension previously
added 4 GiB and caused a false range error. VideoCore IV now extends
signed fields without overflowing a signed shift. A PowerPC branch at the
end of a section needs just one instruction. Only a pair needs the next
word. The [Thumb tests](../tests/mach-thumb/run-tests.py) also check
direct and relocated calls at +4, +8 and +12 MiB. Both encoders used
to force J1 and J2 high, turning all three offsets into zero.

### Branches through partial links

`led -r` produces input for another link. It now keeps global symbols
for signed ARM, AVR and Thumb branch relocations. A narrow field can
hold the addend even when the final address would overflow it. AVR
subtracts the branch address and two bytes only at the final link.
Previously a direct link produced the AVR words `c002 f409` while a
partial link followed by a final link produced `c001 f7f9`. The `-c`
option still leaves records for inspection in a finished image.

ARM B and BL encode a signed 24-bit word displacement. The assembler
and linker check the aligned byte range from −33,554,432 through
33,554,428. The first positive overflow used to become the largest
backward jump. Thumb BL also keeps explicit addends on external symbols.
The [native regression](../tests/host/branches.py) assembles real objects
and compares a direct link with two consecutive partial links followed by
a final link. It exercises both early and late symbol definitions. After
a full Linux build, run `python3 tests/host/branches.py --obj .obj`.

## Reproduction

Run the command corresponding to the host from the repository root.
Windows uses MinGW-w64 UCRT64. Emscripten requires its activated SDK
and Node on the path.

```sh
python3 scripts/test-host-widths.py --model lp64 --cc gcc --sanitize
python3 scripts/test-host-widths.py --model lp64 --cc clang
python3 scripts/test-host-widths.py --model llp64 --cc gcc
python3 scripts/test-host-widths.py --model wasm32 --cc emcc --sanitize
```

Use the same model, compiler and sanitizer options with
`scripts/test-host-symbols.py`, `scripts/test-host-images.py` and
`scripts/test-host-linker.py`. Their reports default to
`.obj/host-symbols.json`, `.obj/host-images.json` and
`.obj/host-linker.json`.

The [workflow](../.github/workflows/host-widths.yml) saves
`.obj/host-widths.json` for each host. Use `--output` to retain separate
reports locally. The expected SHA-256 of the 82 raw bytes is
`f53d37ff8155bdc9c075417c77967d156f601ee1b7c60a9cbf54f2bc2cc1cae1`.
The expected range diagnostics appear even on a passing run.

This check covers the listed fields, arithmetic and seek limits. It leaves
the EM44W model unchanged. It does not qualify every pointer cast, every
object reader or the complete compiler pipeline on each host.
## PE32 Windows images

The `apelod` converter validates object extents and its complete PE32
layout before opening a named destination. Section addresses, alignment,
BSS, import-directory RVAs, file offsets and final image sizes use widened
arithmetic followed by explicit field and host-`long` checks. On-disk symbol
offsets remain unsigned even when the host uses LLP64. Named-import
hint/name RVAs have a separate 31-bit bound because the high bit selects an
ordinal in the [PE import lookup table](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#import-lookup-table).

Initialized bytes come from each section's declared file offset. The
converter checks short reads, terminated names, import-table extents and
the reserved null terminator. Invalid input preserves a pre-existing
destination. Same-file aliases are rejected before truncation, using file
identity on POSIX and Windows. Standard streams use binary mode on Windows.
Named input must be seekable. Standard input is copied to a temporary file,
and standard output receives a sequential copy of a temporary image.
This avoids hosted stdio implementations whose reported seeks do not
reposition inherited descriptors; see the pinned
[Emscripten Node filesystem](https://github.com/emscripten-core/emscripten/blob/4.0.23/src/lib/libnoderawfs.js).
Output failures are diagnosed and a named partial result is removed.

`scripts/test-apelod.py` constructs bounded ACK objects and independently
encodes their expected PE32 bytes. It covers padding and reordered physical
sections, empty segments, BSS rounding, exact import tables, high addresses,
the ordinal-bit boundary, malformed extents and strings, source aliases and
preserved outputs. Its optional predecessor probe distinguishes three
unchanged valid images from three precise old failures: deleting an existing
destination after a short header, copying the wrong bytes when section
offsets include padding, and silently dropping a wrapped BSS extent.

Run the component probe with `--model lp64 --cc gcc --sanitize`, or point
`--apelod` at an installed converter. The host-width workflow covers Linux,
Windows, both macOS architectures and wasm32. Full push CI additionally
tests the installed converter, a write-failing stdout device and the frozen
predecessor source. Native execution of the Windows console fixtures remains
the target-matrix gate; synthetic PE field tests do not establish that a
high-address image can load in a particular Windows process.

The [completed five-host audit](audit/2026-12-13/apelod-five-hosts.json)
checks 73 cases on each host. The 72 common result dictionaries match;
the remaining declared-file-extent case has the expected LP64/long32
diagnostic difference. The [actual installed Linux SDK](audit/2026-12-13/apelod-installed-sdk.json)
passes all 74 cases, including buffered stdout failure, and matches hosted
installed/fatal-UBSan observations. The [native Windows audit](audit/2026-12-13/apelod-windows-target.json)
verifies all 13 original program executions and PE structures. Source,
artifact and merge identities are retained in the
[integration record](audit/2026-12-13/apelod-integration.json).

This converter change is later than the fixed `31da8062` SDK rehearsal.
Its source and runtime receipts must remain separate from that candidate.
