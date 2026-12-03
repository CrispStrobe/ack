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
