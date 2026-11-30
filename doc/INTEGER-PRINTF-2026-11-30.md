# Integer printf fields — 30 November 2026

Status: complete for the scoped integer repair. All six required workflows
and nine active jobs passed at `eb8c7e668`; [PR #28](https://github.com/CrispStrobe/ack/pull/28)
is merged. Work started on `codex/integer-printf-20261130` from
`126d56ecb2cf87861b05ce50e881b27622e0fb9c` (tree
`5024c7cb4018ac44eb1ae8e413ec74bf23d36adb`). This is a scoped continuation
of A4 in [PLAN.md](../PLAN.md); the earlier scanner and IEEE qualifications
retain their own revision boundaries.

## Scope and regression oracle

The baseline ANSI C integer formatter silently clamped precision to 128 digits.
A production-source native probe showed that `%.129d` with value 7 emitted and
returned 128 characters, and `%.256llu` with value 42 also emitted and returned
128 characters. Integer precision is the minimum digit count, so the required
results are 128 zeroes followed by `7`, and 254 zeroes followed by `42`,
respectively; see [WG14 N1570, section 7.21.6.1](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n1570.pdf).
The baseline signed-long path also negated a negative value before
converting to unsigned, which cannot represent the positive magnitude of
`LONG_MIN` in signed arithmetic.

The repair keeps the integer's actual digits in bounded storage and emits
precision padding directly through the output callback. The independent
oracle is a constructed expected byte sequence, total return count, `%n`
count, destination guards, and exact output-error behavior. Cover the
127/128/129 boundary and longer fields, decimal/octal/hexadecimal and ACK's
binary extension, supported length modifiers, signed extrema, explicit and
dynamic precision, field width, signs, prefixes, zero and left padding, and
zero values at zero precision. No allocation or recursion grows with
the requested precision.

Required execution cells are C on `linux386` and `linux68k`, at default
optimization and `-O6`. Native checks must compile the production formatter
and integer conversion helpers with actual host type widths, both with and
without long-long support and floating formatting enabled. Linux actual
64-bit and 32-bit processes and macOS receive sanitizer checks. The actual
`msdos86` and `cpm` type models receive compile-only fixture controls.
Existing compiler, frontend, numeric, host, package, and DOS/CP/M comparison
gates remain required before integration.

## Boundaries

This work does not change floating formatting's retained precision limit,
the floating scanner's 512-character collection limit, runtime decimal
parsing, compiler token limits, or the supported format-specifier subset.
In particular, this repair does not add the missing `hh` modifier.
Requested precision and total output counts must remain representable by
the existing `int` API. It does not establish complete C99 conformance,
fresh DOS/CP/M guest execution, Windows installer execution, or a release.

## Evidence

The [minimal before/after receipt](audit/2026-11-30/printf/minimal-before-after.json)
replays the exact production formatter from baseline `126d56ecb` and
implementation checkpoint `29814fa0`, using one native probe with ASan and
UBSan. The baseline returns 128 for both requested precisions and terminates
on UBSan's signed `LONG_MIN` negation diagnostic. The implementation returns
129 and 256, respectively, and renders `LONG_MIN` correctly without a
sanitizer diagnostic. The [probe](audit/2026-11-30/printf/minimal.c) and raw
output/error records are retained with source hashes and commands.

An [independent native review](audit/2026-11-30/printf/native-review/receipt.json)
also passed 67,536 checks against host `snprintf` and exact output-callback
failure controls under ASan/UBSan on Linux LP64. Its
[reproducible probe](audit/2026-11-30/printf/native-review/differential.c)
covers valid standard integer formats, precision through 4,096 digits,
widths, signed/unsigned extrema, counts, and following arguments. This is
native integer formatter evidence, not target ABI or floating-conversion
qualification.

The [permanent regression](../tests/inttypes/printf-fields.c) has 291 target
checks with long-long support, and 242 without it. The native adapter adds
48 output-callback failure checks per configuration. The
[same-fixture native comparison](audit/2026-11-30/printf/printf-native-before-after.json)
records 159 failures among 311 field checks against the original formatter,
a separate `LONG_MIN` sanitizer failure, and all 1,258 checks passing across
the four repaired LP64 feature configurations. The
[native runner](../tests/inttypes/check-printf-native.py) accepts an immutable
`--formatter-source` and separate `--suite fields` / `--suite minimum`
arguments so these comparisons do not modify the production checkout.
Float-enabled native configurations test integer dispatch only; an aborting
float stub prevents substitution of host floating conversion. Actual target
floating width/sign controls are in the existing
[`printf-ll` fixture](../tests/printf/printf-ll.c).

The target runner requires exact fixture output before printing PASS. An
[isolated mock check](audit/2026-11-30/printf/gate-mock-validation.json)
confirmed that a wrong output with zero process status fails all four
affected cells and the overall gate. This validates the gate's control
flow only, separately from real compiler and target execution.

## Qualification

The qualified implementation candidate is
[`eb8c7e6686d8a16eb1bac75a5ed7ca06765d16cf`](https://github.com/CrispStrobe/ack/commit/eb8c7e6686d8a16eb1bac75a5ed7ca06765d16cf),
tree `df664b900111b76a34002b490b119453b2875a22`. The PR jobs checked out
`75d10f81cf90c8d8f3f6ddb169fb637bc008645e`, whose entire Git tree matches that
candidate. All six required workflows and nine active jobs passed. Closing
changes are confined to `README.md`, `PLAN.md`, and `doc/`; every implementation,
test, script, and workflow entry is preserved exactly.

| Required workflow | Run | Status |
| --- | --- | --- |
| Linux compiler, actual native ABIs, and package relocation | [46380521715](https://github.com/CrispStrobe/ack/actions/runs/46380521715) | Passed |
| macOS and Windows compiler qualification | [46380591215](https://github.com/CrispStrobe/ack/actions/runs/46380591215) | Passed |
| i386/m68k runtime, branch push | [46380521667](https://github.com/CrispStrobe/ack/actions/runs/46380521667) | Passed |
| i386/m68k runtime, PR | [46380578792](https://github.com/CrispStrobe/ack/actions/runs/46380578792) | Passed |
| DOS/CP/M comparison, branch push | [46380521621](https://github.com/CrispStrobe/ack/actions/runs/46380521621) | Passed |
| DOS/CP/M comparison, PR | [46380578670](https://github.com/CrispStrobe/ack/actions/runs/46380578670) | Passed |

The initial unlabelled PR compiler workflow was skipped by its configured
conditions; it is not counted as a passing host run. Earlier development
checkpoints were superseded by this candidate. The named successful runs and
their actual checkout identities are retained in the
[qualification record](audit/2026-11-30/printf/qualification.json),
[host receipt](audit/2026-11-30/printf/host-qualification.json),
[runtime receipt](audit/2026-11-30/printf/runtime-qualification.json), and
[DOS/CP/M comparison receipt](audit/2026-11-30/printf/compile-qualification.json).
All nine full successful job logs are preserved as compressed files with
original and compressed hashes in the
[log manifest](audit/2026-11-30/printf/job-logs/manifest.json).

| Gate at this candidate | Observed result |
| --- | --- |
| Native formatter, Linux LP64 | 1,258 checks over four feature configurations; ASan/UBSan |
| Native formatter, actual Linux 32-bit process | 1,258 checks over four feature configurations; ASan/UBSan |
| Native formatter, macOS ARM64 LP64 | 1,258 checks over four feature configurations; ASan/UBSan |
| Windows UCRT64 | Compiler/installer and existing numerical/host checks passed; no new native formatter or scanner execution |
| Numeric/library matrix, each runtime workflow | 36 executions across linux386/linux68k and default/`-O6`, including four formatter runs with 291 checks each |
| Shared floating output layout | Four `printf-ll` executions, each including the three new sign/space/zero/left-padding controls |
| Existing scanner and IEEE controls, each runtime workflow | Four scanner runs with 1,324 checks each; four IEEE runs with 2,250 checks each |
| Frontends, each runtime workflow | 30 executions, two link-only controls, 50 required rejections, and six compile-only controls; 44 reported checks per platform |
| Err/warn and source state, each runtime workflow | 36 behavior checks; source checkout clean |
| Compile-only controls in numeric runtime script | 13 objects: four header routes, four DOS/CP/M formatted-I/O fixtures, and five MIPS controls |
| DOS/CP/M comparison, each workflow | 40 compilation/link cells across candidate and retained compiler, plus 28 receipt tests; no guest execution |

Native formatter totals are **3,774 checks** over twelve actual ABI/feature
configurations. The target controls use the complete target libc and driver;
the native adapter has a separate host calling convention. Floating dispatch
being enabled in the native matrix does not qualify floating conversion.

These fresh runtime gates also cover the previously separate PR #26 BASIC
DATA and MCG case-generation changes already present in the starting main.
Their expanded frontend controls are part of this candidate's results; the
earlier scanner qualifications keep their original narrower source boundary.

The four DOS/CP/M comparison jobs total 80 compilation/link cells. Each job
checks eight language smoke programs and twelve BASIC FOR controls. The
retained compiler remains `7afa32a0a0f13e865fa2e8104e442689005cd627`, tree
`e1b9b4a64d76981859adcfb3dfa55db6501652ce`; fixtures and helper scripts come
from the current qualified candidate. The receipt separates those identities.

### Downloaded packages and execution artifacts

The [Linux package verification](audit/2026-11-30/printf/linux-package-verification.json)
and [Windows package verification](audit/2026-11-30/printf/windows-package-verification.json)
independently check downloaded provider ZIPs, CRCs, payload/manifest checksum
lists, and source identities. The Linux archive has 497 installed regular
files and matching embedded source/license notices. Its payload SHA-256 is
`816fa2badd17cce22eb2b2187d9b4701e7c5dcf408376d0d7507236ad89d3f1a`.
The Windows installer payload SHA-256 is
`71293be0d696734652c18c3d6ee297efb42767b2fd478c78043925a47a3dbe09`.
The installer was inspected as bytes, not installed or executed.

The [full Linux relocation receipt](audit/2026-11-30/printf/relocation.json)
and [independent archive verification](audit/2026-11-30/printf/relocation-verification.json)
confirm 32 links and 16 exact-output executions while original staging was
hidden, with staging restored afterward. All 48 bounded command logs, the
downloaded package identity, installation inventory, and source fixture
hashes match. Execution used QEMU 10.2.1; runner versions and binary hashes
are in the receipt.

The [runtime artifact verification](audit/2026-11-30/printf/runtime-artifact-verification.json)
checks all 36 archived executable/output pairs, ELF target identities, exact
outputs, and corresponding successful CI entries, including the four new
formatter binaries. It also checks the two 16-bit formatter objects and empty
source-status artifact. This local inspection does not execute the binaries
again. A separate [downloaded DOS/CP/M smoke artifact](audit/2026-11-30/printf/compile-artifact-verification.json)
records eight compiled programs with matching source and output hashes;
their guest-execution status remains `not-run`.
An independently [downloaded retained-pin smoke artifact](audit/2026-11-30/printf/consumer-pin-artifact-verification.json)
also verifies all eight product sizes and hashes against the unchanged
consumer compiler. Neither smoke artifact establishes guest execution.

### Completion boundary

The scoped repair and required qualification are complete, with implementation
integrated at `eb8c7e668` through PR #28. Documentation and evidence checkpoints
preserve the tested implementation, fixture, script, and workflow content.
The [content-identity record](audit/2026-11-30/printf/closing-content-identity.json)
compares immutable closing checkpoint
`1be5aad9c4d645c14c5462a363f699f48a628c23`, tree
`4308374829295e690f870ffc7b0c8a8c771837d8`, with the tested candidate.
All 7,237 tree entries outside `README.md`, `PLAN.md`, and `doc/` are identical;
their serialized SHA-256 is
`9a70f07b929e60435db0c9197bc097b54c9ba49a587a5840d0a0b0061388af70`.
The subsequent documentation-only commit adds that receipt and these links.
Broader A4 integer modifiers, floating formatting/collection/parsing, B3's
other-host installation work, and new guest/device routes remain open.
