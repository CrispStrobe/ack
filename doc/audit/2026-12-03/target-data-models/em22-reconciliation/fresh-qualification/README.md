# SC01 reconciliation: source composition and fresh qualification

This checkpoint follows the local preflight and original-package replay in the
parent directory. It keeps implementation identity, workflow identity and
artifact identity separate.

## Reviewed source composition

Candidate `88234b3245355ddece977cda4cb10a8d9ef58cdc`, Git tree
`be33470099592bc4b9b55b0f802da986d4a74323`, merges the fresh qualification
source `08dbcd67e99a40c3768cd7ae060afabd4e8b82dc` and current main
`fcb1bb595a5f8d8a50963127993ff999cd42dead`. It preserves merged roadmap
PR #139 and the concurrent assembler-reference checks from PR #143.

[source-composition.json](source-composition.json) records every changed leaf
with its before/after Git identity. Exactly fourteen Markdown files and four
inherited test/workflow files change. All 9,506 entries remaining after those
explicit exclusions match by mode, object type and blob identity. All four
inherited files equal merged main without modification. The same comparison
was independently reviewed before recording this checkpoint.

Compiler/runtime source, descriptors, Wasm implementation, metadata validation,
fixtures and package-building code therefore remain unchanged from `08dbcd67`.
The source-composition check is not an exact-candidate hosted execution. The
builder inventories the complete tracked source tree, including documentation
and tests: a rebuild at `88234b32` would produce a different source receipt,
manifest and archive identity. Preserve each retained report's actual source.

## Applicable qualification identities

| Source | Gate | Scope |
| --- | --- | --- |
| `08dbcd67` | [Wasm](https://github.com/CrispStrobe/ack/actions/runs/47138711025) | Fresh reconciled compiler, new package metadata/layout reports and existing browser/runtime checks |
| `08dbcd67` | [Linux compiler](https://github.com/CrispStrobe/ack/actions/runs/47138709730) | Fresh native build and existing native compatibility gates |
| `08dbcd67` | [Numerical](https://github.com/CrispStrobe/ack/actions/runs/47138710126) | Numerical/integer compatibility |
| `4b3465d7` | [Consumers](https://github.com/CrispStrobe/ack/actions/runs/47137608986) | Both consumer jobs; the only following `08dbcd67` change is retaining two CI report paths |
| `5a29457d` | [PR #143 Linux](https://github.com/CrispStrobe/ack/actions/runs/47135434238) | The four inherited test/workflow files, including independent asm51 reference checks |

At this checkpoint numerical, both consumer jobs and PR #143's Linux gate
passed. Fresh `08dbcd67` Linux and Wasm runs are still in progress; the new
descriptor/live-layout step has passed. Final workflow outcomes and inspection
of the newly retained artifact remain required before integration. This is not
a merge or compatibility-branch promotion receipt.

## Next independent increment

[w64-next-increment-review.md](w64-next-increment-review.md) is a read-only
readiness review of existing PR #134. It preserves historical qualifying sources,
the two documentation conflicts and the missing macOS execution gate. It does
not implement, integrate or freshly qualify the W64 repairs.
