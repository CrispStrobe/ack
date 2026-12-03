# SC01 / EM22 reconciliation — 3 December 2026

## Implementation and review

Candidate `4b3465d7e5582d51058b7790c603d858e28fcfa1` merges the original
SC01 implementation `e4f3a179b88f6f40caed8883bd6b91a4ebf3f4f5` with main
`bb0d1663938393261f4fec6c9434c8d1d2c0e217`. It preserves merged EM22,
instruction-budget, PC/8086 and i51 work. The metadata consistency check now
uses each external model's own word/pointer widths, retaining legacy EM44
manifests, combined EM22/EM44 packages and qualified target subsets.

The local clean preflight commit `e8110329` and published candidate have the
identical Git tree `d987e9c2e3a2768e89afffdbfdb5676fcec697b2`; their commit
metadata differs. Independent read-only review confirmed the reconciliation,
existing runtime/descriptor integrity checks and focused negative controls.

Follow-up `08dbcd67e99a40c3768cd7ae060afabd4e8b82dc` changes only two artifact
upload paths. Its tree is `48615c8ccce79a6e229e8bef4885345026395910`. It retains
the source-bound descriptor and real layout/link reports discovered missing
from the original successful workflow's artifact. No check is removed or
relaxed. Compiler and runtime files equal the reviewed candidate.

## Local preflight

`local-preflight.json` binds all nine commands and their raw log hashes to the
reviewed tree. Results: 63 Python test methods; generated table for 23 targets;
124 data-model/API controls, 50 target-API controls, 22 request controls,
40 external-EM request controls and 20 offline contract controls. All pass.
The added cases independently reject wrong word and pointer widths while
accepting mixed models, subsets and legacy manifests. These are contract
checks, not a fresh application execution claim.

## Original artifact audit and replay

`original-artifact-review.json` records the downloaded artifact's exact digest,
package identity and original source. Both the GitHub artifact digest and the
nested package bytes were checked. The original package is a clean build of
`e4f3a179`; it advertises all 23 declared layouts. Its external-EM ingress is
EM44-only, as expected for that historical source.

The original artifact omitted `data-models.json` and `data-model-live.json`
despite the successful workflow step. An independent replay against those
unchanged downloaded package bytes passed all 24 source descriptor checks,
46 positive C layout links and 46 intended C frontend refusals. The complete
reconstructed observations are retained as deterministic gzip files here.
They are new replay observations of the original package, not the missing
original CI receipts or evidence for a new compiler build. The generated
programs are not executed by the layout gate.

Replay from the repository root after extracting the original package:

```sh
python3 scripts/verify-wasm-data-models.py --package PACKAGE --output descriptor-replay.json
node tests/wasm/data-model-live.mjs --package PACKAGE --output live-layout-replay.json
```

## Current qualification boundary

The fresh combined-source [Wasm workflow](https://github.com/CrispStrobe/ack/actions/runs/47138711025)
for `08dbcd67` has been requested, together with the applicable native and
numerical gates. The original successful runs retain source `e4f3a179`.
Fresh package qualification, artifact review and guarded PR #136 integration
remain open at this checkpoint. The separate W64, MINIX68K and asm51 PRs are
not incorporated. This evidence commit changes only this documentation folder.
