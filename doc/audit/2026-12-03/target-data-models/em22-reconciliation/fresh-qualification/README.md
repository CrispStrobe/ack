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

All applicable gates in the table passed. The final workflow snapshot was
observed at 17:25:16 CET on 3 December 2026: Wasm 71 successful steps, Linux
76, numerical 13, both consumer jobs successful, and the separately inherited
PR #143 checks successful. The [complete snapshot](workflow-status.json.gz)
retains every job/step and its actual source association. macOS/Windows were
policy-skipped in the SC01 Linux workflow and are not new native-host passes.
This checkpoint qualifies the reviewed composition; branch delivery remains
a separate recorded operation.

## Retained native receipts

[native-retained-review.json](native-retained-review.json) checks the original
GitHub artifact digests and raw native reports at `08dbcd67`. The relocated
package passed 32 compile checks: 16 Linux i386/m68k executions with exact
output, plus 16 CP/M/DOS compile-only checks. The original staging directory
was hidden during relocation and restored afterward. External-EM reports
record all 20 expected cases passing, with both fixture hashes matched against
pinned Git. The original [external-EM ZIP](native-external-em.zip) and
[package-check ZIP](native-package-check.zip) preserve the raw observations.
This review does not rerun programs or independently download the native
compiler package; pc86 keeps its framed-console convention.

## Fresh retained package and matrix audits

Artifact `15747353843`, from run `47138711025` / job `144368161067`, is exactly
209,011,959 bytes with SHA-256
`ecf0764215e654469a465b99cd4c0ef169907bb1b560327f34df325d49614884`.
The complete package is source-bound to clean `08dbcd67`, with 9,645 source
entries and recorded source-inventory SHA-256
`d22de87ab6739fccc93f73388f27ccf30a9cb94aa1e8f6497f331c49ce1d01b6`.
The complete source-inventory hash is retained, not independently recomputed.

[verification.json](verification.json) records the independent inspection of
150 payload assets plus the manifest, all 551 decoded filesystem payloads,
24 descriptors matched against pinned Git, and every raw layout observation.
The actual `ack-wasm-cpm.zip` consumed by the live gate equals the distributable
`ack-wasm.zip`: 13,732,654 bytes, SHA-256
`c855159e3d4cfbba86cd2b3789fc4c7fb32d2f3897bf00c08908fcced03c848d`.
All 46 positive links and 46 deliberate C-frontend refusals pass independent
source, request, stage, diagnostic and embedded-artifact checks. This confirms
retained compilation/link observations; it does not execute those layout images.

[target-matrix-review.json](target-matrix-review.json) independently reconstructs
23 targets, seven languages, 148 language-target pairs, 26 fixtures and two
optimization levels from pinned source. All 4,144 retained artifact instances
were rehashed, all 2,368 hosted binaries equal actual native and raw hosted
output bytes, and all three native reference groups agree. Each compiler host
has 592 successful compilation cells, 460 checked executions, zero execution
failures and 132 explicit exclusions. The four hosted compiler engines are
Node, Chromium, Firefox and WebKit.

The 132 exclusions remain MINIX68K 28, OS X 386 28, OS X PPC 28, PDPv7 24 and
RPi 24. Execution checks use native runners on the qualification host; they
are not all execution inside browsers. Of each group's 460 checked executions,
412 provide guest exit status and 48 do not: 24 PC86 terminal-loop observations
and 24 Z80bench observations. All 364 retained DOS guest receipts, 560 EM logs
and 168 PC86 observations were checked. Native staging and complete runner
executables are receipt-bound where the original ZIP does not retain them.

[retained-report-index.json](retained-report-index.json) identifies the original
CI members and deterministic gzip copies, including full descriptor, layout,
build, external-EM and three target-matrix reports. These newly retained layout
reports correct the original workflow's upload-list omission. Original e4f3a179
replay evidence stays in the parent directory and retains its separate source.

Reproduce the two independent artifact inspections with the original ZIP:

```sh
python3 verify-hosted-artifact.py --artifact /path/to/ack-sc01-08dbcd67-wasm.zip \
  --repository /path/to/ack --revision 08dbcd67e99a40c3768cd7ae060afabd4e8b82dc \
  --output verification-replay.json
python3 review-target-matrix.py --zip /path/to/ack-sc01-08dbcd67-wasm.zip \
  --repo /path/to/ack --output target-matrix-review-replay.json
```

## Next independent increment

[w64-next-increment-review.md](w64-next-increment-review.md) is a read-only
readiness review of existing PR #134. It preserves historical qualifying sources,
the two documentation conflicts and the missing macOS execution gate. It does
not implement, integrate or freshly qualify the W64 repairs.

The readiness review was subsequently followed by W64 candidate `a8e10344`
and its [separate reconciliation evidence](https://github.com/CrispStrobe/ack/tree/e5d8c27111cd701d392b252807a17caeb25819e7/doc/audit/2026-12-03/w64-integers/reconciliation).
SC01 receipts do not qualify the additional W64 production changes.
