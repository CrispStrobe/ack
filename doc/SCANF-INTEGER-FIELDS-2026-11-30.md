# Integer scanf fields — 30 November 2026

Status: scoped scanner repair complete and merged as PR #22. All six required
workflows and nine active jobs also passed for the combined integration at
`7b60771b`. [PR #25](https://github.com/CrispStrobe/ack/pull/25) integrated
the combined source and its direct MIPS regressions. The completed
qualification and closing evidence are recorded below.

This is the next scoped A4 repair in [PLAN.md](../PLAN.md). It starts from
`5ae409d220c5af8ed5e9cad5291fbf6a59e7e54b`, including PR #19's MIPS conversion
repair and the concurrent hardware-roadmap documentation. The earlier IEEE
qualification remains recorded separately.

## Scope and regression oracle

Before this repair, the ANSI C runtime's integer scanner buffered at most 512
input characters. Both an omitted field width and an explicit width above 512
were silently reduced to that limit. Long leading-zero fields could return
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

The branch subsequently merged the then-current main `efdc535a`, preserving the
concurrent Pascal repair (PR #20) and BASIC repair (PR #21) with their original
histories. At this stage, the expanded frontend gate required 20 positive
executions and 50 rejections across the two execution targets. All six remote
qualification workflows passed for that integrated source at `3c045fa4`, as
recorded below.

Local LP64 native checks passed in all four long-long/floating feature
configurations. A minimized baseline control returns `value=0`, `count=512`,
and next character `0` for 600 zeroes followed by `1Z`; the required result is
`value=1`, `count=601`, and `Z`. The local full build could not initialize the
nested Bubblewrap sandbox in this environment; no sandbox policy was disabled.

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
| Target numeric/library matrix, each runtime workflow | 32 executable matrix entries with archived expected-output checks, including empty success output; new scanner gives 1,324 checks in each of four target/optimization cells |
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

PR #25 was also merged concurrently while the final receipts were being
assembled. Its merge
[`1ec4f086`](https://github.com/CrispStrobe/ack/commit/1ec4f0862040c9ae3002bbf25689c2e82179eda6)
has exactly the qualified `7b60771b` tree, as retained in the
[merge identity record](audit/2026-11-30/scanner/integration-merge-7b60771b.json).
The completed documentation and evidence were saved in checkpoint `c7db2828`
on that merge. PR #26 subsequently merged as
[`7262fb55`](https://github.com/CrispStrobe/ack/commit/7262fb5543c604576f1bff91dec70bfbe3b5928f)
while the closing PR was open. Its additional BASIC DATA/MCG work is retained
as a [separate four-path source delta](audit/2026-11-30/scanner/later-integration-7262fb55.json),
outside this scanner qualification.

### Combined integration qualification

All six required workflows and nine active jobs passed at
[`7b60771b6f43e44cfa8d8748fa81fe3cf56941a7`](https://github.com/CrispStrobe/ack/commit/7b60771b6f43e44cfa8d8748fa81fe3cf56941a7),
tree `f777cdee94112186c1f781c85fcb4526d3e3f652`. The PR jobs checked out
`a4442548fbefa28602ff383c47a21c1a321857e3`, whose entire tree matches that
candidate. The [final qualification record](audit/2026-11-30/scanner/qualification-7b60771b.json)
preserves all nine log hashes, exact checkout identities, host records,
observed results, and artifact metadata. It covers the combined source,
including PRs #23/#24 and the two new MIPS regression fixtures.

| Required workflow | Exact successful run |
| --- | --- |
| Linux compiler, native algorithms/scanner, and package relocation | [46374535830](https://github.com/CrispStrobe/ack/actions/runs/46374535830) |
| macOS and Windows compiler qualification | [46374545096](https://github.com/CrispStrobe/ack/actions/runs/46374545096) |
| i386/m68k runtime, branch push | [46374535757](https://github.com/CrispStrobe/ack/actions/runs/46374535757) |
| i386/m68k runtime, PR | [46374545175](https://github.com/CrispStrobe/ack/actions/runs/46374545175) |
| DOS/CP/M comparison, branch push | [46374535776](https://github.com/CrispStrobe/ack/actions/runs/46374535776) |
| DOS/CP/M comparison, PR | [46374545106](https://github.com/CrispStrobe/ack/actions/runs/46374545106) |

| Final gate | Observed result |
| --- | --- |
| Linux native scanner | 5,224 field checks per ABI; 10,448 across LP64 and actual 32-bit processes, with ASan and UBSan |
| macOS ARM64 native scanner | 5,224 field checks with ASan and UBSan |
| Windows | Full compiler/installer build and inherited numerical/transport checks; no native LLP64 scanner execution |
| Numeric/library matrix, each runtime workflow | 32 executions at default optimization and `-O6` across linux386/linux68k; four scanner runs with 1,324 checks each |
| Frontends, each runtime workflow | 26 positive executions, two additional link-only controls, and 50 required rejections |
| Target err/warn behavior | 36 exact status/output checks per runtime workflow |
| Compile-only controls, each runtime workflow | 11 objects: four integer-header routes, two DOS86/CP/M scanner routes, one MIPS conversion route, and four MIPS zero-pattern controls |
| DOS/CP/M comparison, each workflow | 40 compilations across candidate and retained pin, plus 14 receipt tests per job |
| Runtime source cleanliness | Both branch and PR jobs passed |

The expanded BASIC `INKEY$` checks cover EOF and one supplied input byte with
blocking stdio; they do not establish nonblocking keyboard polling. The new
MIPS controls passed at both optimization settings, resolving the four
recorded failures without claiming MIPS runtime execution.

The [final package verification](audit/2026-11-30/scanner/packages-7b60771b.json)
binds the downloaded Linux compiler and Windows installer to this exact source
tree, with provider ZIP digests, payload checksums, manifests, and source
records verified. The Linux installation contains 497 regular files. The
Windows installer was not executed.

The [final Linux relocation receipt](audit/2026-11-30/scanner/relocation-7b60771b.json)
and [independent verification](audit/2026-11-30/scanner/relocation-verification-7b60771b.json)
confirm 32 links and 16 exact-output executions with the original staging
installation hidden. All 48 archived logs and the installation inventory
match the downloaded package. The
[final runtime artifact verification](audit/2026-11-30/scanner/runtime-7b60771b.json)
checks all 201 archived files, all 32 executable/output pairs, the 11
compile-only objects, frontend controls, and source cleanliness. This
inspection did not reexecute archived binaries.

The closing documentation checkpoint
[`c7db2828`](https://github.com/CrispStrobe/ack/commit/c7db282801d4411bbfb9bf40c997023320dc028b)
differs from `7b60771b` only in documentation and evidence.
The [content-identity record](audit/2026-11-30/scanner/closing-content-identity.json)
compares all 7,233 Git entries at that checkpoint outside `README.md`,
`PLAN.md`, and `doc/`, including modes, object types, paths, and object
identities. Their content is unchanged from the qualified candidate.

The later PR #26 merge modifies three source/test paths and adds one fixture;
all other 7,230 qualified entries remain identical. The C integer scanner and
the linux386/linux68k C code-generation implementation are unchanged by that
delta. The [later integration record](audit/2026-11-30/scanner/later-integration-7262fb55.json)
preserves its exact before/after objects and scope. The six workflow runs above
do not qualify PR #26's later BASIC/MCG changes or its expanded frontend suite.

No consumer compiler pin, version tag, or public release is changed by this
work. Floating scanner collection, runtime decimal parsing, compiler token
limits, fresh DOS/CP/M guest execution, macOS relocation, and Windows installer
execution remain separate open work.

## Byte-oriented string fields and scansets

The successor scanner regression in [the C fixture](../tests/inttypes/scanf.c)
checks ordinary high-bit format bytes, scanset membership and negation, and a
range that crosses `0x7f`. Format bytes use unsigned values for ctype calls,
literal matching and scanset indices. The range endpoints use the same byte
ordering. The preceding implementation indexed the scanset table at `-128`
in the signed-char native sanitizer run.

Without an explicit width, `%s` and `%[` continue to the field delimiter or
EOF. With a width, they stop immediately after that many input bytes. The
FILE fixture checks 65,536-byte suppressed fields, `%ln` counts and the
following delimiter. It also checks that an explicit 65,535-byte width leaves
the last byte for the next conversion. Floating collection still uses its
separate historical limit.
