# Exact object-size totals — 14 December 2026

[PR #376](https://github.com/CrispStrobe/ack/pull/376) merged reviewed source
`d0ab24ad0c755a5095d6ba567f14728ac230fca2` at
`fa73dddef50924b568ca21bbd4393dfda3701f51`. The reviewed source, host-matrix
checkout `4e1c36293971a53bfe14debf6d351c653d2dd7be` and merge all have tree
`1841d129c5072bc753f0cf6c0af071984aeb5b8d`.

The [machine-readable receipt](qualification.json) records the source gate,
artifact identities and scoped results. `SHA256SUMS` covers the retained files.

## Correction and original observations

`asize` now accumulates unsigned 32-bit section sizes in `uint64_t` and uses
the corresponding decimal and hexadecimal formats. Its original signed
host-`long` accumulator produced these observed long32 results:

| Section sizes | Original total | Corrected total |
| --- | --- | --- |
| `2147483648` | `-2147483648 = 0x80000000` | `2147483648 = 0x80000000` |
| `2147483648 + 2147483648` | `0 = 0x0` | `4294967296 = 0x100000000` |
| 64 sections of `4294967295` bytes | `-64 = 0xffffffc0` | `274877906880 = 0x3fffffffc0` |

The fixtures are valid classic relocatable objects containing uninitialized
sections. Their declared target storage does not require large input files;
the largest file is 1,300 bytes. The 13 exact-output checks cover 11 distinct
fixtures, default `a.out` input and multiple inputs with independent totals.
Object fields, reader limits and target address admission are unchanged.

## Qualification

The [exact-head full push run](https://github.com/CrispStrobe/ack/actions/runs/49250717113)
passed all **128 Linux steps** before merge. The original source, jobs,
artifact listing and merged PR records are retained under [api/](api/).
The [host-width run](https://github.com/CrispStrobe/ack/actions/runs/49250790032)
provides the separately identified native and Wasm observations below.

| Profile or observation | Result | Retained report |
| --- | --- | --- |
| Linux ILP32, actual `gcc -m32`, fatal UBSan | 13 candidate outputs correct; all 13 original-source outputs match historical long32 arithmetic, including eight incorrect results | [ci-ilp32.json](reports/ci-ilp32.json) |
| CI-installed Linux tool | 13 correct outputs | [ci-installed.json](reports/ci-installed.json) |
| Linux LP64, fatal UBSan | 13 correct outputs | [ci-linux.json](reports/ci-linux.json) |
| Intel macOS LP64 | 13 correct outputs | [ci-intel-macos.json](reports/ci-intel-macos.json) |
| Windows x64 LLP64 | 13 correct outputs | [ci-windows.json](reports/ci-windows.json) |
| Emscripten wasm32, fatal UBSan | 13 correct outputs | [ci-wasm.json](reports/ci-wasm.json) |
| Fresh replay of the downloaded Linux SDK tool | 13 correct outputs, matching the CI-installed report and binary hash | [downloaded-sdk.json](reports/downloaded-sdk.json) |
| Local LP64 candidate and original source | Both pass 13 checks; no historical LP64 output change | [local-lp64.json](reports/local-lp64.json) |
| Historical `891e676b` Linux SDK tool | 13 LP64 controls pass; this is the original implementation | [original-891e676b-sdk.json](reports/original-891e676b-sdk.json) |

The original producer is pinned to source
`1057486a2f5492ca6e1821f1b41387612fef87f2`; its `asize.c` SHA-256 is
`09179463bc68ad2222b443847498d4b538ed6361451b3f26d8454683a77df8cf`.
The corrected file's SHA-256 is
`c68b2939f3d4175d3550c3a45da5ae2641f89fc1639856437df2bf1ec662f1d6`.
An independent read-only review re-created every fixture hash and complete
output string from the first Linux reports and checked the exact original
long32 results. All later successful host candidate dictionaries and fixture
identities match those independently checked results.

## Downloaded SDK and retained scope

Original Linux SDK artifact `16734718228` has ZIP SHA-256
`8df21543949a4de9adf5bff8dca7cf4301591528d5adf6415a0993398c8b9cd1`.
Its 24,371,317-byte package has SHA-256
`59170991a9d1ebb74d756aff97f8eb965ee211fa357144c376dabe5488d6505c`.
The repository's native-package verifier accepted its exact revision, host,
manifest and package identity. The selected `ack/bin/asize` was extracted
from that actual package, not rebuilt. Its SHA-256 before and after the
fresh replay is `9175591861baf82a8413d0f8362a174eaabed819c1267d5b126e20d5d48a5f7e`,
matching the CI-installed tool. Original manifest, checksums and embedded
source metadata are retained under [package/](package/).

The small original CI-report ZIPs are retained under [artifacts/](artifacts/)
with their API identities. The complete Linux SDK ZIP and extracted binary
were verified during collection but are not duplicated in this evidence
directory. The fresh local execution covers the selected `asize` tool;
it is not a new whole-SDK runtime or installation qualification.
The original Windows report retains its CRLF line endings so its extracted
bytes remain identical to the ZIP member.

Apple Silicon was unassigned and queued in the original host snapshot. The
[final host snapshot](api/final-host-jobs.json) records its later cancellation
with runner ID zero and no steps. It contributes no execution claim. The required full source gate, native
long32 before/after result and four other host profiles are complete.

The frozen release candidate `891e676b` predates this correction and remains
unchanged. A versioned SDK containing this new tool must identify and qualify
its own source and packages; these observations do not update the earlier
release rehearsal retroactively.
