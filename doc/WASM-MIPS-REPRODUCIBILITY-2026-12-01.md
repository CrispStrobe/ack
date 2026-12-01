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

Initial development controls reproduce the baseline failure and pass with the
repair. Fresh generated-parser/native/Wasm stage repeatability, native/hosted
artifact comparisons, runtime results and remote CI are still being qualified.
The closing evidence must name the exact tested source and package.

This is a scoped assembler reproducibility repair. It does not by itself prove
fresh-build reproducibility of the complete ACK distribution, cross-version
toolchain identity, physical hardware support or language-wide conformance.
