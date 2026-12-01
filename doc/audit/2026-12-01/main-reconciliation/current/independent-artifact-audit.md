# Independent artifact audit — 1 December 2026

## Result and audit boundary

The completed read-only audit found no inconsistency between the clean combined
source, package, native inventory, completed assembly controls, or retained native
evidence. The full hosted matrix was still running. A final observation at
**2026-12-01 13:31:15 UTC** again recorded `status: running`, `requestedHosts:
["node"]`, and no completed engine report. This report does not claim a completed
Node matrix, a fresh browser qualification, remote CI completion, or integration
into `main`/`default`.

## Exact source and package identities

| Item | Verified identity |
| --- | --- |
| Combined source revision | `c8d8746cdd82163e4365132f6030e19a713abe2d` |
| Git tree | `fa56f2b03dc1842f940e053052edb53ed9323dc2` |
| Source content inventory SHA-256 | `7a71ec23c41d75122b4233d7a9ba5108249aeb90c95fbc7381ecac3c4741a9b2` |
| Source files | 9,084; clean working tree at verification |
| Package ZIP | 11,435,828 bytes; 146 files |
| Package ZIP SHA-256 | `d56708a7791121d4ddb97a1a6633d926ff4e73790e07c6f437eb2743cf2bb4e1` |
| Manifest SHA-256 | `d1543e0038e3fed77a494a529d6821e6d811abc2e450d4ba7ea0911d0a24f7b3` |
| Build receipt SHA-256 | `08be7bf667db315a60654218d70682e41c39d26109acc8c4bc1c9adfc9244b5d` |
| Native staging inventory SHA-256 | `52ad20f4a3dba5ce0515477eebef4677acb5501962b9d7e28bbf481b5b7f455c` |
| Native staging files | 638 |
| Native evidence archive SHA-256 | `4b50985923d9fe006540eedcb1bba7e0922e9e68af8ee0652f0e074e08b91ad5` |

The source inventory was independently recomputed from actual file bytes and
modes using the declared exclusions: `.obj`, `.ninja_log`,
`compile_commands.json`, and `bdos.img`. Its identity matches the manifest,
build receipt, matrix receipt, and checkpoint summary.

All 145 manifest-listed package files have the declared sizes and hashes. The
package contains exactly those files plus `manifest.json`; all 146 ZIP members
match the local package bytes, with no duplicate or extra members. The native
staging inventory was independently recomputed and matches both the manifest and
the matrix receipt.

All 542 embedded filesystem records decode to their declared lengths and SHA-256
values. Every corresponding `nativeSha256` matches the current native staging
file. **218 `.a` archives have different packaged and native hashes.** The build
receipt declares normalization of archive timestamps, ownership, and modes. The
audit verifies the recorded identities; it does not describe every embedded
payload as literally byte-identical to its native archive.

## Completed evidence verified

| Gate | Verified result | Original source boundary |
| --- | --- | --- |
| RAM boundaries | 45/45 cases and 5/5 startup contracts | `8e1014dfe4e402b2e37b3f091a8f7fec047a6872` |
| Interrupt-stack controls | 40/40 controls | `8e1014dfe4e402b2e37b3f091a8f7fec047a6872` |
| Pascal output | 18/18 cases | `8e1014dfe4e402b2e37b3f091a8f7fec047a6872` |
| Constrained profiles | 104/104 controls | `8e1014dfe4e402b2e37b3f091a8f7fec047a6872` |
| Five native suites | 305 successful executions; 33 explicit capacity exclusions; 2 skips | `cef738d19d1633d6d1c8f57536bf3c528af22afe` |
| Capacity classifier | One positive and eleven negative assertions | `cef738d19d1633d6d1c8f57536bf3c528af22afe` |
| Native/WASM assembly controls | 75/75: 72 positive comparisons and 3 malformed-input rejections | Current package and native tool hashes at `c8d8746cdd82163e4365132f6030e19a713abe2d` |

The native suite totals were recalculated from individual case classifications:
MCS51 68 passed; STC12 64 passed and 4 capacity exclusions; STC15 65 passed and
3 exclusions; STC89 and STC15W each 54 passed, 13 exclusions, and one skip.
Retained suite image hashes were verified. Capacity exclusions and skips are not
successful application executions.

For all 75 assembly controls, the retained input hashes, native/WASM stdout and
stderr, output hashes, and current tool hashes were checked independently. The
three malformed-input controls have the expected failure status; they are not
positive compilation results.

All checkpoint files present in `summary.json` match its recorded sizes and
hashes. The native evidence archive matches **2,596 qualification files plus all
six retained logs** byte for byte. It preserves the original failing suite
observations as well as their subsequent corrected classification. The earlier
native gates retain their own source revisions; they are not relabeled as fresh
executions at the combined revision.

## Matrix snapshot and limits

The package advertises **23 targets and 148 language/target pairs**. At the final
observation, its native matrix had completed **592/592 compilations**, including
**408 checked executions and 184 explicitly unexecuted cells**. Node was the only
requested hosted engine and its final report was pending.

The pending receipt explicitly limits its claims to fixed fixtures, distinguishes
execution from compilation and byte identity, and records that hosted artifacts
execute in native target runners. The public packaged application runner remains
CP/M-specific. No physical-board, mobile, embedded-webview, or general language
conformance result follows from these checks.

The manifest records compiler-stage memory limits of 16 MiB initial memory,
128 MiB maximum memory, and a 4 MiB stack. These are configuration limits, not
measurements of peak memory consumption.

Before a later final checkpoint claims completion, retain the finished hosted
matrix receipt and report its actual hosts and counts separately from this audit's
pending observation.
