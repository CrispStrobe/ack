# Declared target data models

This SC01 increment exposes the default layouts already selected by ACK's
platform descriptors. It is being implemented on top of `4dd50ab9a`, which
includes the merged external-EM browser work in PR #133. The independent W64
repairs (#134), i51 performance changes (#131) and MINIX68K pilot (#127) remain
separate implementation and qualification work.

## Scope

The existing `wasm/targets.json` catalog remains authoritative for target IDs,
languages, fixture profiles and artifact limits. A bounded adapter reads
`plat/<target>/descr` and the C frontend argument contract in `lib/descr/fe`.
It records EM word and pointer sizes, the backend architecture ID, and the
default C type sizes and alignments. Both input files retain their SHA-256
identities in the resulting metadata.

The adapter describes declarations, not demonstrated arithmetic or execution
support. A declared eight-byte `double` does not mean floating point executes
on CP/M or the compact EMVM. A declared `long long` does not complete W64-1.
Four-byte pointers remain four-byte pointers even when an eight-byte integer
type is enabled. C layouts do not describe the representations of every
other language, and user-supplied native `-V` overrides have a separate scope.

## Implementation gate

The intended additive package extension is versioned independently from the
existing package manifest. New packages must describe every advertised target;
existing packages without the extension remain readable. Validation must
reject unknown versions, incomplete or inconsistent layouts, swapped target
profiles, and metadata that no longer matches the descriptor bytes.

The completion gate is a real 23-target inventory, independent known-layout
expectations, malformed/stale metadata controls, package/API compatibility,
and a reproducible reference table with a drift check. Build/link/runtime
evidence, endianness, overflow and conversion semantics, dependencies, device
budgets, and the shared Cowgol/CrispBASIC adapters remain later SC01 work.

## Generated reference

Regenerate this section with `python3 scripts/generate-target-data-models.py`.
Use `--check` to detect drift, or `--json` for a source-bound, machine-readable
inventory. The JSON is a projection of the native catalog and descriptors;
it is not a new compiler driver or a replacement for their definitions.

<!-- BEGIN GENERATED DATA MODELS -->

All sizes and alignments below are in **bytes**. C columns show
`size/alignment`; `—` means the default driver does not explicitly select
a long-long layout. EM columns show `word/pointer` sizes. These are source
declarations, with arithmetic and execution support qualified separately.

| Platform | Architecture | EM W/P | C short | C int | C long | C pointer | C long long | C float | C double | C long double |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [`cpm`](../plat/cpm/descr) | `i80` | 2/2 | 2/2 | 2/2 | 4/2 | 2/2 | — | 4/2 | 8/2 | 8/2 |
| [`em22`](../plat/em22/descr) | `em22` | 2/2 | 2/2 | 2/2 | 4/2 | 2/2 | — | 4/2 | 8/2 | 8/2 |
| [`em24`](../plat/em24/descr) | `em24` | 2/4 | 2/2 | 2/2 | 4/2 | 4/2 | — | 4/2 | 8/2 | 8/2 |
| [`em44`](../plat/em44/descr) | `em44` | 4/4 | 2/2 | 4/4 | 4/4 | 4/4 | — | 4/4 | 8/4 | 8/4 |
| [`emvm`](../plat/emvm/descr) | `em22` | 2/2 | 2/2 | 2/2 | 4/2 | 2/2 | — | 4/2 | 8/2 | 8/2 |
| [`linux386`](../plat/linux386/descr) | `i386` | 4/4 | 2/2 | 4/4 | 4/4 | 4/4 | 8/4 | 4/4 | 8/8 | 8/8 |
| [`linux68k`](../plat/linux68k/descr) | `m68020` | 4/4 | 2/2 | 4/4 | 4/4 | 4/4 | 8/4 | 4/4 | 8/8 | 8/8 |
| [`linuxmips`](../plat/linuxmips/descr) | `mips` | 4/4 | 2/2 | 4/4 | 4/4 | 4/4 | — | 4/4 | 8/8 | 8/8 |
| [`linuxppc`](../plat/linuxppc/descr) | `powerpc` | 4/4 | 2/2 | 4/4 | 4/4 | 4/4 | — | 4/4 | 8/8 | 8/8 |
| [`mcs51`](../plat/mcs51/descr) | `i51` | 2/2 | 2/2 | 2/2 | 4/2 | 2/2 | — | 4/2 | 4/2 | 4/2 |
| [`minix68k`](../plat/minix68k/descr) | `m68k2` | 2/4 | 2/2 | 2/2 | 4/2 | 4/2 | — | 4/2 | 8/2 | 8/2 |
| [`msdos386`](../plat/msdos386/descr) | `i386` | 4/4 | 2/2 | 4/2 | 4/2 | 4/2 | 8/4 | 4/2 | 8/2 | 8/2 |
| [`msdos86`](../plat/msdos86/descr) | `i86` | 2/2 | 2/2 | 2/2 | 4/2 | 2/2 | — | 4/2 | 8/2 | 8/2 |
| [`osx386`](../plat/osx386/descr) | `i386` | 4/4 | 2/2 | 4/4 | 4/4 | 4/4 | 8/4 | 4/4 | 8/8 | 8/8 |
| [`osxppc`](../plat/osxppc/descr) | `powerpc` | 4/4 | 2/2 | 4/4 | 4/4 | 4/4 | — | 4/4 | 8/4 | 8/4 |
| [`pc86`](../plat/pc86/descr) | `i86` | 2/2 | 2/2 | 2/2 | 4/2 | 2/2 | — | 4/2 | 8/2 | 8/2 |
| [`pdpv7`](../plat/pdpv7/descr) | `pdp` | 2/2 | 2/2 | 2/2 | 4/2 | 2/2 | — | 4/2 | 8/2 | 8/2 |
| [`rpi`](../plat/rpi/descr) | `vc4` | 4/4 | 2/2 | 4/4 | 4/4 | 4/4 | — | 4/4 | 4/4 | 4/4 |
| [`stc12`](../plat/stc12/descr) | `i51` | 2/2 | 2/2 | 2/2 | 4/2 | 2/2 | — | 4/2 | 4/2 | 4/2 |
| [`stc15`](../plat/stc15/descr) | `i51` | 2/2 | 2/2 | 2/2 | 4/2 | 2/2 | — | 4/2 | 4/2 | 4/2 |
| [`stc15w`](../plat/stc15w/descr) | `i51` | 2/2 | 2/2 | 2/2 | 4/2 | 2/2 | — | 4/2 | 4/2 | 4/2 |
| [`stc89`](../plat/stc89/descr) | `i51` | 2/2 | 2/2 | 2/2 | 4/2 | 2/2 | — | 4/2 | 4/2 | 4/2 |
| [`z80bench`](../plat/z80bench/descr) | `i80` | 2/2 | 2/2 | 2/2 | 4/2 | 2/2 | — | 4/2 | 8/2 | 8/2 |

<!-- END GENERATED DATA MODELS -->
