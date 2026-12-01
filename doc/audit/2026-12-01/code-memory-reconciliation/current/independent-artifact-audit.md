# Independent artifact audit — 1 December 2026

## Result and boundary

The fresh focused native gates and independent artifact audit pass for clean
source `338200d429b1778e0215836b32de5890b38a3362`. Verification completed at
**2026-12-01T14:13:54.181579+00:00**. No source or staging files were changed by this audit.
Commands, source/tool identities, elapsed times, stdout/stderr logs and receipt
hashes are retained in `focused-invocations.json`, `focused-summary.json` and
`focused-native-logs/`. The detailed independent checks are in
`independent-artifact-audit.json`.

The package builds all **23 maintained targets** and advertises **148
language/target pairs**. Fresh local target execution and native/Node comparison
in this continuation cover only **STC12, STC15, STC89, STC15W and MCS51**.
The earlier complete 592-cell native/Node matrix remains bound to
`c8d8746cdd82163e4365132f6030e19a713abe2d`, before the code-memory integration;
its 408 checked executions and 184 explicitly unexecuted cells per host are
not relabeled as results for this source.

## Exact identities

| Item | Independently verified identity |
| --- | --- |
| Source revision | `338200d429b1778e0215836b32de5890b38a3362` |
| Git tree | `8476d08cf3eb6eaea2f23766566b653094312d72` |
| Source content inventory SHA-256 | `c6af216728080ce8df4aec2812aa728625cb7a484f678e6e1268309397702f41` |
| Source files | 9,089; clean throughout the focused runs and audit |
| Package ZIP | 11,468,065 bytes; 146 files |
| ZIP SHA-256 | `7257df1720ba02e4705d1e9d5339006d6f7465f5968086b38f7d0bdc1305aaf9` |
| Manifest SHA-256 | `06925052e9499351fbcde8fdc47ca91a314409c4c0e54c3423c2bb2bb826547c` |
| Build receipt SHA-256 | `89513270d910f40c97fa32cce26c818a89a0bc91877afbe3ad291be826aa5d73` |
| Native staging inventory SHA-256 | `fd0d04ff6606eda61591ee48ab915037b512aa5e67b34e346e447dd0fdca9a88` |
| Native staging files | 638 |
| Native backend SHA-256 | `9a7dee21b5dc543a8fc97f2cb1a1d08eb52bea526f04919b34121823eee67ee9` |

Source and native inventories were recomputed from actual file bytes and modes.
The source exclusions are `.obj`, `.ninja_log`, `compile_commands.json` and
`bdos.img`, as declared in the manifest. The build receipt and manifest bind the
same clean source. The matrix's separate source, package and native inventories
also match.

The package contains exactly the 145 manifest-listed files plus `manifest.json`.
Every declared size and hash matches. All 146 ZIP members match the package bytes,
with no missing, duplicate or extra files, and with canonical ZIP metadata.
All declared compiler/runner modules exist.

All **542 embedded filesystem records** decode to their declared lengths and
hashes, and every `nativeSha256` matches the fresh staging file. The **324
non-archive payloads** are literally identical to native files. The **218 `.a`
archives** have different packaged/native hashes because their timestamps,
UID/GID and modes are normalized. The audit independently walks all **16,913
archive members** and verifies that the complete transformation changes only
those declared header fields: member contents, indexes, offsets and padding
remain intact. This is not a claim that normalized archives are byte-identical
to the original native archives.

## Fresh measured qualification

All rows below bind the fresh native toolchain/package at `338200d429b1778e0215836b32de5890b38a3362`.
Counts distinguish successful controls from deliberately expected errors.

| Gate | Measured result and interpretation |
| --- | --- |
| RAM boundaries | **45/45** cases: 30 accepted below/at-boundary fixtures and 15 above-boundary rejections, each checked through both the real driver and direct converter; **5/5** linked startup/descriptor contracts |
| Interrupt-stack regression | **40/40** controls: 30 ordinary/no-interrupt/small-interrupt checks and 10 deliberately wrong-argument checks |
| Pascal writes | **18/18** exact-UART cases |
| Constrained language profiles | **104/104** controls: 52 positive checks and 52 deliberately false checks with exact diagnostic/status expectations |
| Five native suites | **317** passing executions, **21** explicit capacity exclusions, **2** skips |
| Native/Wasm assembly | **87/87** controls: 84 positive byte comparisons and 3 malformed-input rejections; includes 12 code-window cells with 15 independent placement/data assertions per host |
| Affected-target matrix | **120/120** compilations per host, **120/120** native/Node byte comparisons, **120 checked executions per host**, zero failed or unexecuted cells |

Native suite counts were independently recalculated from each case: MCS51
68 passes; STC12 64 passes/4 capacity exclusions; STC15 65/3; STC89 and STC15W
60/7 each, with one skip each. Exclusions and skips are not counted as passes.

The audit verifies retained focused-gate artifact hashes and expected UART
results, including the interrupt assembly and raw UART logs. It also checks all
87 retained native/Wasm assembly pairs, input hashes, current tool hashes,
malformed-input outcomes and reported independent code-window assertions.

The matrix receipt requests only Node and the five targets listed above.
Its **240 retained target images** were read and hashed independently; each
hosted image equals its corresponding native image. Their aggregate inventory
SHA-256 is `81214e95747eea1ce8093a2f80420f0ae4220b4361639b8f2687168f575e8566`.
Execution status and expected output agree for every matrix cell. Hosted compiler
outputs execute through the native target emulator; this does not add an 8051
execution worker to the public browser application.

## Preserved memory limits and remaining scope

| Target | Maximum DATA+BSS end address | Converter code-image limit |
| --- | --- | --- |
| STC12 | `0x320` | 61,440 bytes |
| STC15 | `0x620` | 61,440 bytes |
| STC89 | `0xb0` | 8,192 bytes |
| STC15W | `0xb0` | 8,185 bytes |
| MCS51 | `0x7f20` | 65,536 bytes |

For both 256-byte parts, linked `.isrtop = 256`, `.stacktop = 224` and
`.minstack = 48` independently establish the preserved **32-byte interrupt
reservation** and the **176 (`0xb0`) DATA+BSS end-address limit**. Code-window
placement does not justify restoring the incompatible `0xc0` limit. The ISR
checks cover their named fixture frames; they do not prove that arbitrary
handlers or nested interrupts fit.

The compiler manifest configures 16 MiB initial memory, 128 MiB maximum memory
and a 4 MiB stack; these are configured bounds, not measured peak consumption.
This audit does not claim a fresh full 23-target execution matrix, fresh browser
engine/editor/offline qualification, physical-board qualification, remote CI
completion or delivery into main/default. The original source-bound receipts
retain their own scope and identities.
