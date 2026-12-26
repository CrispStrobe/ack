# Exact wide-value regression scope

Run the installed native compiler on the existing **32-bit** `linux386` and
`linux68k` targets. This gate exercises their 64-bit C `long long` values; it
does not add or qualify a 64-bit target ABI.

```sh
python3 scripts/test-wide-integers.py \
  --staging /absolute/compiler/staging \
  --compiler-source /absolute/compiler/source \
  --target linux386 --target linux68k \
  --output /absolute/fresh/evidence
```

The named QEMU user-mode runners must be available on `PATH`. Missing tools,
compilation failures, signals, timeouts, wrong output and nonzero guest status
are failed cells. The script continues after individual failures and writes a
JSON report after every cell. Each evidence directory contains its actual
generated/copied inputs, exact expected output, command logs and executable.
It also records the harness/compiler source identities, staged-file inventory,
runner hashes and artifact hashes. `--compiler-source` records the supplied
checkout; the caller must retain the build evidence that binds it to staging.

The default requires all 14 fixtures at `-O0`, `-O1` and `-O6`. Two targets
therefore make 84 cells. Explicit fixture/optimization selection narrows the
recorded scope. The eight inherited `tests/plat/long-long` fixtures retain
their existing `test.c`/`test.h` oracle and EM startup convention (`-.e` at
linking), requiring exactly `@@FINISHED\n` without failure messages.

The other six fixtures cover literal spellings and exact static values,
constant/runtime arithmetic, unsigned constant/variable shifts, large unsigned
and signed divisors, narrow/wide conversions, separate-unit calls with live
caller values and four live pointers across division helpers, and
`printf`/`scanf`. Python arbitrary-precision arithmetic
computes the expected values. The target observer reads bytes through unsigned
characters, so target 64-bit formatting, shifting, comparisons and repeated
target-side expected constants do not implement that oracle. The separate
formatted-I/O fixture checks those interfaces explicitly. A real compiled
control must match its correct expectation and reject a deliberately changed
expected value.

New cases use defined arithmetic: unsigned overflow is reduced modulo 2^64,
shift counts stay in 0..63, signed quotients truncate toward zero, and
`INT64_MIN / -1` (including remainder) is excluded. Historical inherited
fixtures keep their original dialect assumptions. No language-wide conformance
or coverage of every 64-bit operand is inferred from this bounded gate.

## Constant-expression diagnostics

The separate frontend gate checks invalid constant division, remainder and
shift counts before the compiler performs host arithmetic. It also checks
valid promotions and operands that must remain unevaluated, including `sizeof`,
short-circuit expressions and conditional branches:

```sh
python3 tests/wide-integers/constant-errors.py \
  --ack /absolute/compiler/staging/bin/ack \
  --compiler-source "$(git rev-parse HEAD)" \
  --platform linux386 --runner qemu-i386 \
  --output /absolute/fresh/constant-evidence
```

Repeat with `--platform linux68k --runner qemu-m68k` for the other target.
Each target has 48 required diagnostics, 97 accepted frontend controls and
two linked execution checks at `-O0`/`-O6`. Omitting `--runner` runs the 145
frontend checks only; that is the native macOS/Windows CI scope. The source
revision is caller-declared and recorded separately from the harness revision
and actual driver/frontend hashes. A compiler crash, timeout or sanitizer
failure never counts as a successful diagnostic. Reports and generated inputs
remain in the selected fresh output directory even on failure.

Run the diagnostic capture controls independently with:

```sh
python3 tests/wide-integers/process-controls.py \
  --output /absolute/fresh/process-evidence
```

This exercises real parent/child processes and checks for writes after cleanup
returns. Windows runs normal/timeout controls; POSIX also checks a signaled
parent. Output capture uses files and bounded waits. Unconfirmed process-tree
cleanup fails the diagnostic gate and leaves potentially changing output
unhashed. The Windows compiler job runs these controls before its build.

The [first boundary audit](../../doc/W64-INTEGER-BOUNDARIES-2026-12-03.md)
records failures before the repairs, qualification results and remaining W64
work. The [EM transport audit](../../doc/W64-EM-TRANSPORT-2026-12-03.md) records
the distinct full-EM load-image and interpreter limits.

## Full EM exact64 constants and comparisons

The next bounded gate targets the full EM assembler/interpreter directly. It
adds exact `I8`/`U8` initializer bytes and signed/unsigned `CMI8`/`CMU8` comparison
on the existing EM22/EM24/EM44 pointer and address widths. The unsigned
arithmetic and signed add/subtract/negate gates exercise further operations.

Build the relevant tools and run the parser and complete native gate:

```sh
make NINJA='ninja -j2' util/misc/+all util/opt/+all util/ass/+all +em-interpreter
python3 tests/wide-integers/initializer-unit.py \
  --require-long-bits 64 --output .obj/em64-parser
python3 tests/wide-integers/em64-values.py \
  --staging .obj/staging --output .obj/em64-values
```

The parser harness compiles the actual function extracted from `assci.c` and
compares its results with Python integers. Pass both `--cflags=-m32` and
`--require-long-bits 32` to test an actual 32-bit-long host toolchain; that
requires the host's 32-bit development headers and libraries. Windows uses
`--require-long-bits 32` for its normal `long` ABI.

For before/after and compatibility proof, build the same tool targets from
exact baseline `5d761e53bfd296d1a7b65bbce55cebf550f1e4c2` in a separate checkout,
then supply both its staging path and source path:

```sh
python3 tests/wide-integers/em64-values.py \
  --staging .obj/staging \
  --baseline-staging /absolute/baseline/.obj/staging \
  --baseline-source /absolute/baseline \
  --output .obj/em64-values-with-baseline
```

This proves the original initializer/comparison refusals, unchanged narrow
images and legacy-reader acceptance of the new byte-data encoding. The normal
fixtures cover exact initializer bytes, load/store, eight-byte calls/results,
descriptor splitting, repeats and Python-oracle comparisons in plain,
`em_opt` and `em_opt2` routes. Deliberately wrong expectations and unsupported
operations must produce the exact specified status and diagnostics. Inputs,
commands, reports and runnable images remain in the output directory.

Run `node tests/wasm/em64-records.mjs` to check the JSON record format
without building the SDK. The public gate encodes the native oracle’s
decimal strings into `records.bin`, compares the bytes before execution
and decodes the returned `result.bin` against Python integer expectations.
The same runner handles a short input and a clean run between successful
file operations to detect stale results.

The public Wasm gate consumes that current-source native report and a built,
extracted package:

```sh
python3 scripts/test-wasm-em64.py \
  --package .obj/wasm/extracted \
  --native-report .obj/em64-values/qualification.json \
  --browser chromium --output .obj/em64-hosts/chromium
```

Repeat for Firefox and WebKit with `--skip-node` to avoid rerunning the Node
pass. The gate checks source and image identities before actual public-runner
execution. EM22 and EM44 execute; EM24 must refuse before execution. A native
pass does not qualify the Wasm module or any browser. The
[implementation receipt](../../doc/EM64-VALUES-2026-12-03.md) records the exact
qualified sources and outstanding gates.

## Full EM signed addition, subtraction and negation

For `SLI 8`, see the separate [signed left-shift qualification](../../doc/EM64-SIGNED-LEFT-SHIFT.md).
Its count is one signed target word. The result uses eight bytes, with checked
overflow, masked wrapping and bounded recovery for invalid shift distances.

`ADI 8`, `SBI 8` and `NGI 8` operate on eight-byte two's-complement integers.
A checked image with overflow enabled dispatches trap 3 (`EIOVFL`) for a
result outside −2⁶³ through 2⁶³−1. The instruction has consumed its operands
when the handler runs. With the overflow mask set, or the image TEST bit
clear, the result wraps modulo 2⁶⁴.

Build the tools listed above at the revision under test and, for a
before/after run, at `366bc16c4472c4d3ace4157cd4f17b7e3fbccb66`. Run the
following command from the candidate checkout. The baseline flags are optional.

```sh
python3 tests/wide-integers/em64-values.py --signed-only \
  --staging .obj/staging --baseline-staging /path/to/baseline/.obj/staging \
  --baseline-source /path/to/baseline --output .obj/em64-signed
```

The fixture generator computes mathematical results in Python, encodes the
expected bytes independently, and checks the guest stack after normal
completion and after a handler returns. It also checks dynamic operand widths,
a deliberately wrong high bit, and the first trap in instruction sequences
that the peephole optimizer can rewrite. The same native images run through
`scripts/test-wasm-em64.py` with the public runner on EM22 and EM44. The API
must refuse EM24 before starting a worker.

The [qualification record](../../doc/audit/2026-12-05/em64-signed/qualification.json)
identifies the tested revision, tool binaries and host results. The
[optimizer comparison](../../doc/audit/2026-12-05/em64-signed/optimizer-differential.json)
holds the interpreter fixed while switching optimizer versions. The
[archived reports and signed test images](../../doc/audit/2026-12-05/em64-signed/reports.tar.xz)
include the native and public runner results, the Wasm stage build commands,
and the manifest for the tested interpreter and worker adapters.

## Full EM signed division

`DVI 8` is covered separately by the [signed division gate](../../doc/EM64-SIGNED-DIVISION.md).
The Python integer oracle checks truncation toward zero, checked overflow,
SIM recovery, returning handlers and stack effects on EM22/24/44. Run it with:

```sh
python3 tests/wide-integers/em64-dvi.py --staging .obj/staging \
  --baseline-interpreter /path/to/previous-sdk/lib/ack/em_int \
  --output .obj/em64-dvi
```

The same retained images feed the Node/Chromium/Firefox/WebKit replay gate.
The baseline is optional; when supplied it must predate `DVI 8` support.
`RMI 16` remains an unsupported-width control.

## Full EM signed remainder

Run `python3 tests/wide-integers/em64-rmi.py --staging .obj/staging --output .obj/em64-rmi`.
The [remainder gate](../../doc/EM64-SIGNED-REMAINDER.md) uses the division
suite's fixture harness, independently computes remainders with Python
integers, and checks all three classic models and optimizer routes.

## Full EM signed range checks

The full interpreter accepts `RCK 8` on EM22, EM24 and EM44. The stack
holds the eight-byte signed value below a pointer to two consecutive
eight-byte signed bounds, lower first. Both bounds are inclusive. The
instruction pops the descriptor pointer and leaves the value unchanged,
including after a handler returns with `RTT`.

With TEST set and `ERANGE` unmasked, the descriptor must span 16 bytes
in data or on the stack, aligned to the model word. Values outside
the interval raise trap 1. Clearing TEST or setting bit 1 in the ignore
mask skips descriptor access. An invalid width still traps before the
interpreter reads either operand. Width 4 remains valid on all three
models and width 2 on EM22 and EM24.

Run the suite with a fresh output directory and staged EM tools.

```sh
python3 tests/wide-integers/em64-rck.py --staging .obj/staging \
  --output .obj/em64-rck
```

The suite checks plain, `em_opt` and `em_opt2` images with immediate
and stack-supplied widths. It compares all value bytes, the stack
descriptor and a guard word, and checks trap numbers and counts.
Optionally supply `--baseline-interpreter /path/to/old/em_int` to
require the previous width refusal on the same wide images.

This is a raw EM operation. The default C descriptors for these targets
still reject `long long`. The compact EMVM has a separate instruction set.

## Full EM signed integer conversion

`CII` accepts 1/2/4/8-byte signed sources and model-word or larger
2/4/8-byte destinations. Subword sources consume one word, including the
legacy 2-byte source on EM44. Widening sign-extends. Checked narrowing
raises `ECONV` when the signed value does not fit; masked or unchecked
narrowing preserves the low destination bytes. A handled trap consumes the
operands and resumes without a result.

```sh
python3 tests/wide-integers/em64-cii.py --staging .obj/staging \
  --baseline-interpreter /path/to/previous-sdk/lib/ack/em_int \
  --output .obj/em64-cii
```

The baseline option is optional. The suite derives 1,024 integer/raw-byte
oracle pairs over 32 model/width profiles. It covers plain assembly and both
compact optimizers, immediate/runtime sizes, signed limits, masked recovery,
handler state, first-trap order, byte stores and remaining stack bytes,
call/result transport, FRA invalidation, malformed widths and wrong-result
controls. The public Wasm replay uses its retained runtime images, admitting
EM22/44 and refusing EM24. The [operation guide](../../doc/EM64-SIGNED-CONVERSIONS.md)
explains the behavior and separate qualification gates.

## Full EM unsigned-to-signed conversion

`CUI` uses whole-word 2/4/8-byte sources and destinations on EM22/24 and
4/8-byte widths on EM44. Checked conversions reject unsigned values above
the destination's signed maximum, including equal-width conversions.
Masked and unchecked conversions preserve the low destination bytes.

```sh
python3 tests/wide-integers/em64-cui.py --staging .obj/staging \
  --baseline-interpreter /path/to/pre-cui-sdk/lib/ack/em_int \
  --output .obj/em64-cui
```

The baseline flag is optional. `--interpreter` permits a focused component
preflight against an installed SDK. The independent integer/raw-byte oracle
covers legal width pairs, signed boundaries, returning handlers, malformed
widths, optimizer routes and stack state. The retained images also feed the
public Node/browser gate. See the [operation guide](../../doc/EM64-UNSIGNED-TO-SIGNED-CONVERSIONS.md)
for the exact semantics, qualification gates and remaining scope.

## Full EM signed-to-unsigned conversion

Raw `CIU` accepts whole-word 2/4/8-byte widths on EM22/24 and 4/8-byte
widths on EM44. Widening zero-extends the source bits, equal widths preserve
bits, and narrowing keeps the low destination bytes. This unchecked value
conversion never raises `ECONV`. C's negative signed widening is provided
by the frontend's `CII` before an equal-width `CIU`.

```sh
python3 tests/wide-integers/em64-ciu.py --staging .obj/staging \
  --baseline-interpreter /path/to/pre-ciu-sdk/lib/ack/em_int \
  --output .obj/em64-ciu
```

The optional baseline proves eight-byte refusal, legacy narrow results and
the old malformed-width `3 -> 14` alias on identical linked images.
`--interpreter` selects a component interpreter while retaining the staged
assembler and both optimizers. The independent Python integer and raw-byte
oracles cover signed source representations, unsigned maxima and exact
values beyond 2^53. The suite checks all legal width pairs, runtime/literal
widths, unchecked and masked execution, stack sentinels, narrowing round
trips, partial stores, calls/results, returning handlers, first-trap order
and FRA invalidation. Wrong-byte, wrong-stack and wrong-handler controls
must fail.

Malformed widths must refuse even with TEST clear or `ECONV` masked. The
positive EM44 literal `4 -> 8` cases must run through both compact
optimizers while their direct eight-byte `LDC` control remains unsupported.
The valid two-byte-word `LDC` fold and the frontend signed-byte mask fold
have separate controls. Raw zero extension and the frontend's signed
widening sequence have independent byte expectations; the suite does not
enable C `long long` in the default descriptors.

The report retains generated sources, optimized compact files, image/tool
hashes and the public replay contracts. Native core files are omitted;
status and diagnostics remain. Public Node/browser replay uses the same
images, executing EM22/44 and preserving EM24 refusal. See the
[operation guide](../../doc/EM64-SIGNED-TO-UNSIGNED-CONVERSIONS.md) for
qualification gates and limitations.

Each CIU replay contract records `expectIgnoreMask`. Masked fixtures retain
the `ECONV` bit (1024), including malformed-width fixtures whose `EILLINS`
remains unmaskable; handler-preservation fixtures restore zero. The public
core validator requires the exact expected mask as an integer from 0 to
65535. Older suites default to zero. A separate negative control must reject
a valid core when the fixture expects a different mask, alongside malformed
expectation checks; accepting arbitrary masks would hide a trap-state defect.

## Full EM integer-to-floating conversions

`CIF` reads a signed integer and `CUF` reads an unsigned integer. Both
accept whole-word sources of 2, 4 or 8 bytes on EM22/24 and 4 or 8 bytes on
EM44. A destination of 4 or 8 bytes selects binary32 or binary64. The
interpreter rounds once to nearest with ties to even. Loss of precision
leaves the conversion trap handler available for later instructions.

```sh
python3 tests/wide-integers/em64-integer-float.py --staging .obj/staging \
  --baseline-interpreter /path/to/pre-increment-sdk/lib/ack/em_int \
  --output .obj/em64-integer-float
```

Use a fresh output directory. The optional baseline runs the same images
to check existing narrow results, eight-byte refusals and the old malformed
width alias. The Python oracle constructs expected IEEE bytes with integers.
The two [double-rounding examples](../../doc/EM64-INTEGER-FLOAT-CONVERSIONS-PLAN.md#single-rounding-design-requirement)
also run with deliberately incorrect bytes. Decoding both compact optimizers'
output verifies that only valid zero conversions become `ZRF`.

The retained images and runtime contracts drive Node, Chromium, Firefox
and WebKit. They cover EM22/44 execution and explicit EM24 API refusal.
Native tests execute all three models. Selected cases check the function
result warning or the saved result and stack registers after a fatal trap.

## Full EM floating-width conversions

`CFF` accepts binary32 and binary64 sources and destinations on EM22/24/44.
Equal widths preserve every byte, including signalling NaNs. An actual
format change rounds finite values to nearest with ties to even, retains
gradual underflow and signed zero, and maps finite overflow to signed
infinity. NaNs retain their sign and most significant payload bits and
become quiet only when the width changes.

```sh
python3 tests/wide-integers/em-float-convert.py --staging .obj/staging \
  --baseline-interpreter /path/to/pre-cff-sdk/lib/ack/em_int \
  --baseline-staging /path/to/pre-cff-sdk \
  --output .obj/em-float-convert
```

Both baseline arguments are optional; `--baseline-staging` also selects its
interpreter unless explicitly overridden. `--interpreter` can select a focused
component build. The interpreter baseline proves unchanged finite cases
and the former malformed-width alias. The optimizer baseline processes the
same source with each old optimizer and runs it in the current interpreter,
isolating erased invalid-width diagnostics and the signalling-NaN round-trip
error. These historical images are retained separately from public replay
contracts.

The independent oracle decodes IEEE fields into exact Python fractions,
rounds to the destination grid, and checks 22 literal representation
anchors. Numeric images each batch both literal/runtime sizes and include
both signs of zero, subnormal limits, finite endpoints, midpoint neighbors,
infinities and signalling/quiet NaN payloads. Wrong-byte, wrong-stack and
wrong-handler controls must fail. Decoded optimizer output confirms legal
identity folding and retained widening round trips; malformed widths refuse
before operand access even with TEST clear or `ECONV` masked.

Typed floating initializers also check that conversion results keep their
floating shadow type through store/reload and subsequent floating reads; a
raw-integer input supplies the positive warning control. The suite also checks
call/result transport, preservation of installed handlers through nonfinite/overflow/underflow cases, first-trap
order, and function-result invalidation. Every fatal case records an exact
ignore-mask expectation, with selected cases checking saved FRA and stack
registers. Native core payloads are removed after reading those registers.
The retained images and runtime contracts drive public Node, Chromium,
Firefox and WebKit replay: EM22/44 execute and EM24 must refuse explicitly.
Native tests execute all three models. Floating-to-integer conversions have
the separate contract below; C frontend type admission remains separate work.

## Full EM floating-to-integer conversions

`CFI` and `CFU` accept four-byte binary32 or eight-byte binary64 sources.
Destinations contain whole EM words: 2, 4 or 8 bytes on EM22/24, and 4 or
8 bytes on EM44. Both operations truncate finite values toward zero. Checked
`CFI` tests the truncated integer against the signed destination range, so
both `32767.5` and `-32768.5` fit a two-byte result. An out-of-range or
nonfinite operand raises `ECONV` after consuming the source and both widths;
a returning handler resumes with no conversion result.

Masked or unchecked `CFI` retains the low destination bits of finite
truncations and maps nonfinite inputs to zero. `CFU` preserves its unchecked
instruction contract: it uses the same modulo/zero results regardless of
TEST, the conversion mask or an installed handler. See the
[operation guide](../../doc/EM-FLOAT-INTEGER-CONVERSIONS.md) for the numerical,
trap and storage limits of this increment.

```sh
python3 tests/wide-integers/em-float-int.py --staging .obj/staging \
  --baseline-interpreter /path/to/pre-float-integer-sdk/lib/ack/em_int \
  --output .obj/em-float-int
```

Use a fresh output directory. The optional baseline checks only defined old
casts: ordinary in-range results, rejected eight-byte destinations, the
positive fractional-endpoint defect, and a zero-input malformed-width alias.
It does not qualify the predecessor's undefined out-of-range host casts.
`--interpreter` can select a focused interpreter component while retaining
the staged encoder, assembler and both compact optimizers.

The independent Python oracle decodes IEEE fields into exact fractions,
divides integers to truncate toward zero, and reduces modulo the destination
width. Its 52 fixed byte anchors include signed limits, adjacent binary64
values around `2^63` and `2^64`, subnormals, both zero signs, infinities and
quiet/signalling NaNs. Batched images exercise each legal width pair with
literal and runtime sizes, checked/masked/unchecked execution and all three
optimization routes. Wrong-byte, wrong-stack and wrong-handler controls
must fail.

Additional images check returning handlers and their consumption, mask
restoration, first-trap order, call/store/reload transport, float shadow
warnings and function-result invalidation. Invalid widths fail before
operand access even with TEST clear or `ECONV` masked. Every fatal case
specifies its ignore mask; selected cases also specify exact FRA and stack
registers. Native core bodies are deleted after reading those fields.
The same retained images and runtime contracts drive public Node, Chromium,
Firefox and WebKit replay: EM22/44 execute and EM24 must refuse explicitly.
Native tests execute all three models. C type admission, formatted I/O,
serialization and small-target capacity refusals retain separate gates.

The [#371 qualification](../../doc/audit/2026-12-14/em-float-int-qualification.md)
binds reviewed head `5438a910` and merge `2efed95d` to the same complete
source tree. A run without a baseline has 1,191 candidate checks/images and
1,191 public runtime contracts: 414 EM22, 414 EM24 and 363 EM44. Supplying
the qualified native predecessor adds 129 observations, giving 1,320 checks
on each actual long32/long64 host. Those predecessor observations do not add
candidate images. The independent retained-artifact verifier checks 18,693
oracle rows across 133 profiles and all 52 literal anchors.

A fresh replay from the downloaded Linux SDK passes the same 1,191 cases.
Its separate [126 fresh C controls](../../doc/audit/2026-12-14/em-float-int-installed-sdk-retained.json)
comprise 96 ordinary compiles/executions, six wrong-byte controls that must
exit 41, and 24 unmasked conversions. Standard C startup masks conversion
errors; the unmasked controls establish the checked behavior explicitly.
These are ordinary supported C conversions and do not admit default C
`long long` or extend a target ABI.

All 15 required public steps from run `49227404325` have result
`success`. The replay contract requires 777 EM22/44 executions
and 414 EM24 refusals per engine. The original public-artifact audit is
**pending**; the qualification record keeps that audit
and the broader workflow outcome separate from the required-step gate.

## Full EM signed multiplication

`MLI 8` executes on EM22/24/44 and retains the existing EM44W behavior.
See [semantics, qualification and limits](../../doc/EM64-SIGNED-MULTIPLICATION.md).

```sh
python3 tests/wide-integers/em64-mli.py --staging .obj/staging \
  --output .obj/em64-mli
```

`--interpreter /path/to/em_int` selects a separately built interpreter
component while retaining the compiler and optimizer from `--staging`.
`--baseline-interpreter` verifies that the predecessor refuses the same
nine valid multiplication images. The output includes executable images,
Python integer/byte expectations, tool fingerprints and a public-Wasm
`runtimeCases` report. The public runner executes EM22/44 and refuses EM24.
