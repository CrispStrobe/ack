# Integer scanf fields — 30 November 2026

Status: scoped scanner repair qualified at `3c045fa4` and merged as PR #22.
Qualification of the later combined integration is in progress; see below.

This is the next scoped A4 repair in [PLAN.md](../PLAN.md). It starts from
`5ae409d220c5af8ed5e9cad5291fbf6a59e7e54b`, including PR #19's MIPS conversion
repair and the concurrent hardware-roadmap documentation. The earlier IEEE
qualification remains recorded separately.

## Scope and regression oracle

The ANSI C runtime's integer scanner currently buffers at most 512 input
characters. Both an omitted field width and an explicit width above 512 are
silently reduced to that limit. Long leading-zero fields can therefore return
a successful conversion with the wrong value, wrong `%n`, and unread numeric
input. The affected conversions are `%d`, `%i`, `%u`, `%o`, `%x`, `%X`, `%p`,
and ACK's existing `%b` extension, including assignment suppression and the
supported integer length modifiers.

The implementation consumes the complete integer field while retaining a
bounded canonical spelling for the existing integer conversion routines.
Leading zeroes do not require storage; after more significant binary digits
than the widest supported integer can hold, overflow is already certain.
This preserves existing integer conversion/range behavior without allocation
or an input-length buffer. Field widths and consumed-character counts need a
counter wider than a 16-bit `int`. Explicit widths must stop collection without
reading the following character; an omitted width must not introduce another
fixed collection limit.

The independent oracle is a fixture's known representable integer value,
literal input length, assignment count, destination guards, and exact next
unread byte. The fixture runs through both string and actual file input.
Boundary cases include 511/512/513 characters, thousands of leading zeroes,
width boundaries, signed/base-prefixed forms, suppression, whitespace, EOF,
and incomplete prefixes. Suppressed oversized fields are tested without
assigning an unrepresentable value. Assigned out-of-range `scanf` inputs are
not treated as portable C conformance controls.

Required execution cells are C on `linux386` and `linux68k`, at default
optimization and `-O6`, plus the actual scanner built with host headers and
sanitizers. The no-long-long path and the `msdos86`/`cpm` target builds receive
separate compile/native controls; they do not establish fresh DOS/CP/M guest
execution. Relevant existing build, runtime, frontend, package, and
DOS/CP/M comparison gates remain required. Evidence must identify the exact
candidate, fixture content, commands, failures before repair, and results.

## Boundaries

This repair does not remove the floating scanner's 512-character buffer,
change runtime floating-point decimal parsing, or remove compiler token
limits. It does not add complete C99 scanning, locale extensions, a new
integer overflow contract, or a release/version tag. Broader A4 integer work
and the other open roadmap lanes remain separate.

Explicit widths are accumulated in the widest supported unsigned integer
counter (`unsigned long long` where available, otherwise `unsigned long`).
An explicit width larger than that type can represent saturates at its maximum
instead of wrapping to a small number. An omitted integer width is unrestricted
by that counter. As with other scanning, a `%n` destination must be able to
represent the consumed count.

Incomplete hexadecimal input items, such as `0xZ`, consume the `0x` prefix
and fail the conversion while leaving `Z` unread. A width of one instead
completes the initial zero and leaves `x` unread. This follows the input-item
and matching-failure rules in [WG14 N1570, section 7.21.6.2](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n1570.pdf).
The string wrapper also returns bytes as unsigned values, so an input byte
`0xff` cannot be confused with EOF.

## Implementation checkpoint

The [collector](../lang/cem/libcc.ansi/core/scanf/doscan.c) uses a separate
integer buffer bounded by the widest type's bit count plus sign/terminator
space. It leaves the floating buffer unchanged. The
[regression](../tests/inttypes/scanf-fields.c) includes string and real-file
routes, exact-width controls, suppressed oversized integers, high input bytes,
and a generated 70,000-zero field with `%ln`.

The [native runner](../tests/inttypes/check-native.py) now compiles the actual
production string/file wrappers and integer conversion routines, with renamed
symbols for the host ABI. It checks both enabled/disabled long-long support
and enabled/disabled floating scanning. A compiled size probe verifies the
actual native ABI, including the separate Linux `-m32` invocation. Each
configuration requires exact output: 1,324 field checks with long long or
1,288 without it, plus the existing modifier fixture and header controls.

The [target gate](../scripts/check-c-runtime.sh) adds this fixture to the
linux386/linux68k execution matrix at both optimization settings and compiles
it under the actual msdos86/cpm type models. The latter cells are compile-only.
Linux 64-bit/32-bit and macOS native scanner gates run with ASan and UBSan;
Windows still validates target libc through its full compiler build.

## Evidence

The [reproducible native before/after receipt](audit/2026-11-30/scanner/README.md)
uses immutable baseline `5ae409d2` and implementation checkpoint `d8952999`.
The baseline fails 611 of the new fixture's 1,324 checks; the candidate passes
all 1,324. Both compile the actual production scanner, wrappers, and integer
conversion routines with ASan and UBSan. The standalone minimized case
separately records the original truncation and repaired result.

The branch subsequently merged current main `efdc535a`, preserving the
concurrent Pascal repair (PR #20) and BASIC repair (PR #21) with their original
histories. The expanded frontend gate now requires 20 positive executions and
50 rejections across the two execution targets. Final remote qualification
must cover this integrated source. Pending results are not passes.

Local LP64 native checks currently pass in all four long-long/floating feature
configurations. A minimized baseline control returns `value=0`, `count=512`,
and next character `0` for 600 zeroes followed by `1Z`; the required result is
`value=1`, `count=601`, and `Z`. Remote results are being collected. The local
full build could not initialize the nested Bubblewrap sandbox in this
environment; no sandbox policy was disabled.

### Local target execution with a verified compiler package

The [target replacement receipt](audit/2026-11-30/scanner/target-replacements.json)
records a separate controlled comparison. The verified pre-repair Linux package
at `6e3daf9a` compiled the current `doscan.c` and `sscanf.c` into explicit objects,
then linked those ahead of its archived libc. The remaining scanner wrappers
and integer conversion routines are unchanged. Replacement sources came from
clean candidate `3c045fa4`, and their hashes match the native comparison.

| Target | Default optimization | `-O6` |
| --- | --- | --- |
| linux386 | 1,324 checks passed | 1,324 checks passed |
| linux68k | 1,324 checks passed | 1,324 checks passed |

The original packaged scanner also reproduced 611 failures in 1,324 checks on
each target. Both ABIs independently reproduced the minimized wrong result and
its repair. All ten expected-status/output execution controls passed under
QEMU 10.0.13, with empty stderr, bounded execution, and cleaned temporary files.
The current collector, string wrapper, and fixture also produced six objects
across msdos86 and cpm. Those two targets were not executed.

This is direct scanner replacement evidence using an existing compiler,
separate from fresh integrated compiler-build qualification. The receipt binds
the provider ZIP, payload, manifest, compiler, packaged libraries, replacement
sources, fixtures, objects, executables, emulator versions, commands, and logs.

### Failure ledger

| Observation | Classification and resolution |
| --- | --- |
| 512-character truncation and incomplete/high-byte controls | Product defects; the immutable native and target baselines fail, and the replacement passes |
| Initial FILE tests could not create `tmpfile()` in this workspace | Fixture environment; private working-directory files replaced that dependency before the retained baseline/candidate comparisons |
| Local full build could not mount Bubblewrap's temporary filesystem | Environment limitation; fresh compiler qualification runs in CI with its sandbox policy intact |
| Initial local `.o`-only link lacked C runtime symbols | Harness invocation; including the fixture C source selects the driver's C runtime. [Failure receipt](audit/2026-11-30/scanner/target-link-setup-failure.json) and [diagnostic](audit/2026-11-30/scanner/target-link-setup-failure.stderr) are retained |

### Why the bounded spelling preserves conversion

Let `B` be the storage bit count of the widest integer conversion type. Once
leading zeroes and the optional base prefix have been handled, a spelling
with `B + 1` significant digits has magnitude at least `2^B` in every supported
base. It already exceeds that type's unsigned range. Further digits cannot
make it representable. The collector therefore retains up to `B + 1` digits
and continues consuming the remaining input without storing it. Shorter
spellings preserve their exact value; longer spellings preserve the existing
conversion routine's range result. The sign remains in the spelling, the
resolved base is passed explicitly, and input counts remain separate from
stored spelling length. No allocation grows with the input field.

## Qualification

All six required workflows and nine active jobs passed at
[`3c045fa4ad6d38f3aafc1adedbdfa593ac984947`](https://github.com/CrispStrobe/ack/commit/3c045fa4ad6d38f3aafc1adedbdfa593ac984947),
tree `aef898922bc9abbcb181a05da19dbae469940aef`. The PR jobs checked out
`250489d3592d465b38808791d13a4c757337c98d`, whose entire tree matches the
candidate. The [normalized record](audit/2026-11-30/scanner/qualification-3c045fa4.json)
contains the exact run/job identities, checkout and host records, log hashes,
observed test output, and scope. Skipped matrix jobs are not counted as passes.

| Required workflow | Exact successful run |
| --- | --- |
| Linux compiler, native algorithms/scanner, and package relocation | [46369567617](https://github.com/CrispStrobe/ack/actions/runs/46369567617) |
| macOS and Windows compiler qualification | [46369574014](https://github.com/CrispStrobe/ack/actions/runs/46369574014) |
| i386/m68k runtime, branch push | [46369567636](https://github.com/CrispStrobe/ack/actions/runs/46369567636) |
| i386/m68k runtime, PR | [46369573938](https://github.com/CrispStrobe/ack/actions/runs/46369573938) |
| DOS/CP/M comparison, branch push | [46369567642](https://github.com/CrispStrobe/ack/actions/runs/46369567642) |
| DOS/CP/M comparison, PR | [46369573949](https://github.com/CrispStrobe/ack/actions/runs/46369573949) |

| Gate at this candidate | Observed result |
| --- | --- |
| Native scanner, Linux LP64 and actual Linux 32-bit | 5,224 field checks per ABI, plus modifier/header controls; ASan and UBSan |
| Native scanner, macOS ARM64 | 5,224 field checks, plus modifier/header controls; ASan and UBSan |
| Feature configurations within each native ABI | 1,324 checks with long long and 1,288 without it, each with floating scanning enabled and disabled |
| Windows | Full compiler/installer build and inherited numerical/transport checks; no native LLP64 scanner execution |
| Target numeric/library matrix, each runtime workflow | 32 output-producing executable fixtures; new scanner gives 1,324 checks in each of four target/optimization cells |
| Frontends, each runtime workflow | 20 positive executions and 50 required rejections across C, Pascal, and BASIC |
| Target err/warn behavior | 36 exact status/output checks per runtime workflow |
| Compile-only controls | Four integer-header routes, two scanner-fixture routes (DOS86/CP/M), and the MIPS conversion object |
| DOS/CP/M comparison, each workflow | 40 compilations across candidate and retained pin, plus 14 receipt tests per job |
| Source cleanliness | Both branch and PR runtime jobs passed |

The existing shared arithmetic, exact decimal conversion, IEEE byte emission,
EM/assembler transport, Modula-2 recovery, and host error-path gates also passed
in their recorded host scopes. Their regression suites remain separate from
the new scanner assertions.

### Verified packages and archived execution

The [package verification](audit/2026-11-30/scanner/packages-3c045fa4.json)
records independently downloaded provider ZIPs, payload hashes, checksum lists,
manifests, and source identities for the Linux compiler and Windows installer.
The Linux archive contains 497 installed regular files and a matching embedded
source record. The Windows installer records the synthetic PR checkout with
the identical source tree; the installer was not executed.

The [full Linux relocation receipt](audit/2026-11-30/scanner/relocation-3c045fa4.json)
and [independent verification](audit/2026-11-30/scanner/relocation-verification-3c045fa4.json)
confirm 32 links and 16 exact-output executions while the original staging
installation was hidden. The downloaded package's installation inventory
matches that receipt exactly, and all 48 archived compile/execution logs were
checked. This does not close macOS relocation or Windows installation.

The [runtime artifact verification](audit/2026-11-30/scanner/runtime-3c045fa4.json)
checks all 32 executable/output pairs, their hashes and ELF target identities,
the four exact scanner outputs, separate compile-only artifacts, frontend
logs, and the empty source-status receipt. These bytes correspond to the
successful branch runtime job. Artifact inspection did not reexecute them.

## Concurrent integration

PR #22 was merged concurrently as
[`e2559c57`](https://github.com/CrispStrobe/ack/commit/e2559c57bb7b4e70685f98e770eb7e809d880e4f)
after its qualification completed. Its first parent also contains PR #23's
BASIC data/`DEFINT`/`INKEY$` repairs and PR #24's MIPS zero-constant patterns.
These seven compiler/runtime/test file changes are not documentation-only,
so the `3c045fa4` qualification is not presented as whole-tree qualification of
that later merge.

The closing integration preserves the separate README commits `7afecdcb` and
`bf96ae8a` from `default` through a normal merge. It updates the plan and records
the scanner evidence. It also adds two direct EM controls for the MIPS zero
patterns merged in PR #24: [integer-register zero](../tests/mips/zero-long.e)
and [floating-register zero](../tests/mips/zero-double.e). The verified
`3c045fa4` compiler fails both at default optimization and `-O6` with missing
`CONST.L(0)`/`CONST.D(0)` patterns; the
[four failing-before receipts](audit/2026-11-30/scanner/mips-zero-before.json)
record the exact compiler and fixture identities. Ordinary C zero expressions
did not reproduce those missing patterns, and C long long is unsupported on
this MIPS configuration, so the controls use the actual EM `zrf 8` instruction.
These four new checks produce objects only and do not qualify MIPS execution.

Fresh qualification of that combined tree is pending.
Its expanded frontend suite requires 26 positive executions, two link-only
checks, and 50 required rejections across both targets. The `INKEY$` checks
cover EOF and one supplied input byte with blocking stdio; they do not establish
nonblocking keyboard polling. No consumer compiler pin, version tag, or public
release is changed by this work.
