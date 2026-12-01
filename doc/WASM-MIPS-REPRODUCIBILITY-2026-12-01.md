# Reproducible MIPS assembler generation — 1 December 2026

## Scope

The [recovery investigation](audit/2026-12-01/wasm-recovery/mips-repro/README.md)
isolated a package reproducibility defect: `mach/mips/as/mktables.lua` emitted
221 keyword declarations in Lua hash-table iteration order. That order changed
Bison token numbers and parser tables, and consequently the MIPS assembler's
WebAssembly bytes, between otherwise equivalent builds.

This follow-up collects the keyword names once, sorts that list, and uses the
same order for both the token declarations and the keyword lookup table.
Instruction alternatives and their encoding actions remain in input order.
The repair does not change the MIPS instruction definitions, the compiler API,
the target catalog, or another architecture's implementation.

The starting source is PR #68 at
`dcd315fa89833e6e5ff27c50e789e87a4f137667`. It already contains current main
`ce51d6d6`, PR #63 `573334e4`, and the earlier WASM recovery branches. The separate
local recovery closeout `91001a23` has the same complete Git tree as `dcd315fa`;
there was no additional implementation to recover from it.

## Regression oracle

`scripts/test-mips-table-reproducibility.py` runs the real generator in six
separate Lua processes for each of two fixtures. Three runs use ordinary Lua
iteration; three supply legal ascending, descending and rotated keyword-table
iteration orders. The latter guarantee detection of an order-dependent
generator even on a host where ordinary hash iteration happens to repeat.

All three generated files must be byte-identical across those runs. Independent
small-input expectations check token names and lookup associations, dotted
keywords, deduplication, grammar alternative order, opcode constants and field
shifts/masks. The complete MIPS instruction input additionally checks the
keyword inventory, unique declarations and declared grammar references.

The control suite retains the exact generator, fixture inputs, generated files,
logs, Lua version and SHA-256 identities. The `--generator` option permits
reproduction against the unchanged baseline generator. Linux, macOS, Windows
and the hosted-compiler workflow run this gate and retain its receipts.

The first Windows CI attempt exposed a provenance-command portability error:
the `HEAD^{tree}` argument reached Git as `HEAD^tree`, so the harness stopped
before the compiler build. The harness now obtains the same tree identity with
`git show -s --format=%T HEAD`, without that revision expression. The
[failure receipt](audit/2026-12-01/mips-reproducibility/windows-harness-failure.json)
and [local repair check](audit/2026-12-01/mips-reproducibility/windows-harness-portability.json)
retain that boundary. The repaired harness passes all 12 local controls; a
successful replacement Windows CI job is still required. This metadata-only
change leaves the generator, its oracles and compiler inputs unchanged.

## Selected-target build correction

The first fresh `--targets linuxmips` build exposed a separate prerequisite
bug: the builder always requested `util/emvm/+emvm`, even when the selected
platform graph did not define or need that compact runner. The all-target
build had hidden this error. The native compiler and CP/M runner completed,
then Make stopped on that missing goal.

The compact runner is now requested only for the selected `em22` and `emvm`
profiles. Algol bootstrap and the full EM data models retain their separate
checked-interpreter requirement; the Occam compact host retains its own goal.
Command-selection controls cover single and mixed platform sets as well as
the complete catalog. The original clean-build failure is retained separately
from successful results after this correction.

```sh
python3 tests/wasm/build.py
python3 scripts/test-mips-table-reproducibility.py
python3 scripts/build-wasm.py --targets linuxmips
python3 scripts/test-wasm-targets.py --targets linuxmips
python3 tests/mips/check-data-layout.py --ack .obj/wasm/native/staging/bin/ack
python3 scripts/test-mips-frexp.py --staging .obj/wasm/native/staging
```

## Qualification status

The complete local qualification passes at clean source
`8df614309fe278f6f96042edb91d2a08bdb34b38`, Git tree
`37f43de22d9c06373ba0bab7dd460f58b6c0e311`, with source-inventory SHA-256
`4cfe7e7893cb7032f3edf1a986748a0dba354e3668e08e5e38ef61a761895bfc`.
The [summary](audit/2026-12-01/mips-reproducibility/summary.json),
[index](audit/2026-12-01/mips-reproducibility/evidence-index.json) and
[raw evidence](audit/2026-12-01/mips-reproducibility/qualification-evidence.tar.xz)
preserve the following distinct results.

| Gate | Recorded result |
| --- | --- |
| Original generator under the new controls | 11 of 12 controls fail; exit 1 |
| Repaired generator | 12/12 pass; all 221 keyword associations preserved; `rules.y` unchanged |
| Builder unit suite | 31/31 pass; the original builder fails five selected-target omission controls |
| Fresh individual native build graphs | 23/23 contain every requested Make goal; this is graph validation, not 23 complete package builds |
| Linux MIPS native compiler | 28/28 artifacts built and output-checked under QEMU MIPS |
| Linux MIPS Node-hosted compiler | 28/28 artifacts match native bytes; all 28 execute with checked output |
| Retained pre-repair compiler at `4cfe2bbb` | 28/28 executable byte matches against both new hosts; all 28 baseline executions pass |
| Fresh table/parser/native/Wasm regeneration | 12/12 files byte-identical; 58/58 canonical commands match after disclosed output-path normalization |
| Focused MIPS runtime | Two aggregate-layout executions, two positive arithmetic executions, two expected-failure controls and an independent instruction-encoding check pass |

The matrix covers C, Pascal, Modula-2, ACK BASIC, Fortran, Occam and Algol 68S,
with two fixtures per language at both `-O0` and `-O1`. There are no unexecuted
cells in this scoped Linux MIPS matrix. Hosted binaries run under the native
QEMU target runner; these results do not claim local browser execution.

The repeatability check deletes only the three known generated MIPS table
outputs, rebuilds their dependent Bison parser and native assembler through the
existing Ninja graph, then recompiles 52 Wasm C objects, five archives and the
assembler link through the canonical builder. It checks all shared compiler
inputs, source state and original package remain unchanged. The regenerated
89,408-byte Wasm assembler has SHA-256
`4a82a2e65c5ed5f5d0edb93c3d282c9761a702f3bbd921027549d4d6b6546734`.
The native assembler is 250,160 bytes, SHA-256
`9ed54e005e127f1a06379ef9fa81f4ca3482220a2c52ff68d431a91347f110e3`.

## Retained package and evidence

The [standalone MIPS package](audit/2026-12-01/mips-reproducibility/ack-wasm-linuxmips.zip)
contains 58 files and all seven language profiles. Its 1,701,886 bytes have
SHA-256 `ca38ee412942acc0e5158d8138c73e366fc6cd6bfcf2ff5064723fd1cd873f8c`.
The [manifest](audit/2026-12-01/mips-reproducibility/manifest.json) and
[build receipt](audit/2026-12-01/mips-reproducibility/build-receipt.json)
bind it to `8df61430`. It is a MIPS-only distribution, separate from the broader
23-target package in PR #68.

The normalized evidence archive is 2,536,628 bytes, SHA-256
`1fc8864c7ba84abc4537d3bb816feac1f5b6becd1a5f2e7fa5b026d14d4593fc`.
All 632 regular-file members were verified against the index and original
bytes; an independent second archive was identical. It retains the failing
controls, graph checks, commands, generated files, native and hosted artifacts,
runtime observations and reproduction scripts. Environment-variable dumps and
intermediate object caches are excluded. Historical failing controls preserve
their original revision and dirty-state metadata.

## Remote delivery boundary

[PR #93](https://github.com/CrispStrobe/ack/pull/93) is the scoped continuation
on PR #68. Its final checkpoint adds a CI step that builds a MIPS-only package
in a new detached worktree and runs the same 28-cell native/Node matrix. This
guards the real clean-build failure that the all-target graph had concealed;
the two builds have separate staging directories and source-bound receipts.

Required remote CI, final artifact readback and guarded integration remain
pending. Later documentation, workflow and harness-provenance checkpoints do
not relabel the local `8df61430` package or earlier PR #68 receipts. The
[content-identity record](audit/2026-12-01/mips-reproducibility/closing-content-identity.json)
identifies every exclusion from the unchanged qualified source. Current CI progress and
the verified final delivery result belong in the PR metadata, with exact
source and package identities.

This is a scoped assembler reproducibility repair. It does not by itself prove
fresh-build reproducibility of the complete ACK distribution, cross-version
toolchain identity, physical hardware support or language-wide conformance.
