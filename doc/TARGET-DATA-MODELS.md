# Declared target data models

This SC01 increment exposes the default layouts already selected by ACK's
platform descriptors. Its starting source is `4dd50ab9a`, which
includes the merged external-EM browser work in PR #133. The continuation
reconciles `main` through `fcb1bb595a5f8d8a50963127993ff999cd42dead`, including
the EM22, instruction-budget, native PC/8086 and i51 changes in #131 and
#137–#143, together with the reconciled desktop roadmap #139. The
independent W64 repairs (#134) and MINIX68K pilot (#127) retain their
separate implementation and qualification boundaries.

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

## Package and public API

New packages declare `capabilities.dataModelSchemaVersion: 1` and include
`dataModel` in every `capabilities.targetDetails[target]`. The extension is
versioned independently from the existing package manifest. Existing packages
without the extension remain readable; a missing extension means the layout
is unavailable through this API, not that the target has a different layout.

```js
import { getCompilerCapabilities } from './ack.mjs';

const capabilities = await getCompilerCapabilities();
const model = capabilities.targetDetails.em24?.dataModel;
// For a new package containing em24:
// model.em = { wordBytes: 2, pointerBytes: 4 }
// model.c.pointer = { bytes: 4, alignmentBytes: 2 }
```

Each model has its own `schemaVersion: 1`, a target-specific
`profile: "ack-<target>-default"`, the descriptor's `architecture` ID, and
the following fields:

| Field | Meaning |
| --- | --- |
| `em.wordBytes`, `em.pointerBytes` | EM storage model selected by the platform |
| `c.pointer`, `c.short`, `c.int`, `c.long`, `c.float`, `c.double`, `c.longDouble` | Default C `bytes` and `alignmentBytes` declarations |
| `c.longLong` | An explicit `-Vq` layout, or `null` when the default driver does not select one |
| `descriptor` | Canonical `plat/<target>/descr` source path and SHA-256 |
| `frontend` | Canonical `lib/descr/fe` source path and SHA-256 |

Discovery returns independent nested objects. Changing a returned layout does
not alter a future discovery result or select a different compiler ABI.
The API rejects unknown versions, missing/mixed declarations, incompatible
widths, unexpected fields, wrong target profiles and descriptor digests that
disagree with the package inventory. It also checks each external-EM model's
targets against that model's word and pointer widths: EM22 requires 2/2 and
EM44 requires 4/4. Combined packages, target subsets and older EM44 manifests
with a flat target list remain readable. It does not authenticate a remote
publisher or infer unmeasured runtime behavior.
During compilation the loader rejects aliased/duplicate filesystem paths and
verifies the selected platform and frontend descriptor payload hashes before
installing them in the compiler's virtual filesystem.
It uses Web Crypto where available and a tested local SHA-256 fallback on
ordinary HTTP origins; metadata verification does not add a secure-context
requirement to ordinary compilation. Offline installation keeps its separate
HTTPS/localhost requirement.

## Source and package verification

`scripts/target_data_model.py` recognizes the current default C argument
template, relevant descriptor variables and reviewed layout flags. Unknown
layout syntax and overrides require an explicit adapter update. The native
driver continues to select all compilation, linking and runtime stages.

The builder re-derives metadata before publishing the manifest and checks the
exported platform/frontend descriptor digests. This closes the gap between
initial catalog extraction and the later source snapshot. The frontend
descriptor is also compiled into the native driver; the existing fresh-build
recipes and whole-source provenance bind that embedded table. Hashing the
exported descriptor alone is not an independent measurement of the driver ABI.

Run the independent decoded-payload check on an extracted new package:

```sh
python3 scripts/verify-wasm-data-models.py --package .obj/wasm/extracted \
  --output .obj/wasm/data-models.json
```

It compares the full declarations with the current source, decodes the actual
packaged descriptors, checks their exact bytes and SHA-256 values, and rejects
missing/duplicate/stale entries. A failed check removes any prior success
receipt. The hosted target matrix independently compares the public metadata
with the manifest and rechecks source declarations before executing its cells.

The live Node gate uses the real packaged C frontend at `-O0` and `-O1` for
every advertised target. Each positive source checks `sizeof` and member
alignment for the declared C types and must reach the linker. The corresponding
negative source asserts a deliberately wrong integer size and must fail in
the C frontend with the intended diagnostic. It retains source, stage,
diagnostic and artifact bytes in its report:

```sh
node tests/wasm/data-model-live.mjs --package .obj/wasm/extracted \
  --output .obj/wasm/data-model-live.json
```

These are frontend layout and link checks; the generated programs are not
executed by this gate.

## Qualification and remaining SC01 scope

Local regression gates cover the 23-target inventory, independent known-layout
expectations, malformed/stale metadata controls, package/API compatibility,
and the reproducible reference table's drift check. The package corruption
fixtures contain metadata and descriptor bytes, not compiler executables.
The original implementation at `e4f3a179` passed its
[full hosted workflow](https://github.com/CrispStrobe/ack/actions/runs/47100808522),
[Linux compiler](https://github.com/CrispStrobe/ack/actions/runs/47100808540),
[numerical](https://github.com/CrispStrobe/ack/actions/runs/47100808482) and
[consumer](https://github.com/CrispStrobe/ack/actions/runs/47100808537) gates.
Those receipts retain their original source and artifact identities. The
reconciliation adds combined-model, subset, legacy-manifest and independent
word/pointer mismatch controls; fresh combined-source hosted qualification
is required before this increment is integrated.

Build/link/runtime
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
