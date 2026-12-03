# Completed W64 / SC01 / PC86 qualification at 2bb507e4

This checkpoint records actual source `2bb507e47fb596ac3484b3312cafc6d5ddc727f9`,
tree `beb057a9e7f3204e1446e94450f2329f678ad632`. The original PR checkout
`53493b99d0c7ebe9825f8f5f2930c0461c54d8b4` has the same tree. The later
documentation-only head `ea129f119539f2d4b784058c444cd88123d2fdd0`, concurrent
main #145, and eventual integration commits are separate identities.

## Observed gates

- Linux push run `47157505082`, job `144435460511`: success, 77 steps.
- Numerical push `47157505263` and PR `47157527520`: success, 15 steps each.
- Consumer push `47157505018` and PR `47157527417`: both jobs in each succeeded.
  The fork-head compiler is the candidate; the consumer-pin compiler is
  `7afa32a0a0f13e865fa2e8104e442689005cd627`. These are compile outcomes, not
  target-program executions. Actual checkouts and outcomes are retained in the
  earlier sibling `numerical/` checkpoint.
- Full Wasm `47157505095`, job `144435459770`: success, 71 steps.
- Windows PR `47157527451`, job `144435546248`: success, 145 frontend controls
  and two process controls. The native workflow aggregate is **failure** because
  Mac job `144435546006` was cancelled before executing any steps. Its explicit
  cancellation reason is unknown; no Mac artifact exists. No current Mac pass
  or executed compiler failure is inferred.

The earlier successful Mac job `144395986675` at actual checkout `6f155abf`
remains bound to tree `ce4efc81`. `mac-source-composition.json` independently
compares its native implementation, build recipes and executed test payloads
with `2bb507e4`; whole-source provenance inputs and host environments differ.
That bounded composition is not an exact-final Mac run and cannot replace a
required successful GitHub check. The read-only policy observation found no
enabled branch protection or rulesets; no policy was changed.

## Independent audits

The complete downloaded Wasm artifact `15756229195` is 209,050,755 bytes,
SHA-256 `83a3311ba929bd07f926d0e4a33be0253c065a73f0775050cbc2b44ab5f59079`.
Package/layout, PC86 receipt and target-matrix auditors all passed against those
original bytes. They did not re-run the compiler or target programs.

- 150 package payload files, 551 filesystem payloads, and 24 actual descriptors
  checked against Git. The 23-target layout grid retains 46 positive links and
  46 genuine frontend refusals, with no failed cells.
- Manifest SHA-256 `a08b0f8927b2b0b4ede010e32f389e392f8811867d42e12475bbe625ac13f0e7`.
  Nested package: 13,733,233 bytes, SHA-256
  `3ddbe7bd6b8f9397b796b82f5764df6e4c02f751091bb7083431a6782ac6bd53`.
  The reported source inventory hash is preserved, not independently recomputed
  over every historical tracked blob.
- 25 external-EM controls, including PC86 readable O0/O1 and compact input,
  exact expected output receipts and readable native-byte equality. Raw
  external-EM images/stdout were absent, so this is receipt verification, not
  replay. PC86 boot execution used the native emulator, not a browser runner.
- 23 targets, seven languages and 592 cells per compiler column: 460 checked
  native-runner execution outcomes and 132 explicit exclusions. Node, Chromium,
  Firefox and WebKit artifacts matched native bytes in 2,368 comparisons;
  4,144 retained artifact instances, 1,184 cross-report native comparisons and
  9,324 retained files were independently checked. 412 outcomes per column
  retain guest exit status; 48 PC86/Z80bench contracts do not. The 132 exclusions
  remain compilation evidence only. Hosted compilers do not imply target
  execution inside browsers.

The separately retained numerical PR archive establishes 84 native W64 runtime
cells and 147 constant checks per target, with six wrong-oracle controls.
It does not establish Wasm execution of the new wide-integer fixture suite.

The final Windows raw archive is retained here. Its source is `53493b99`,
raw tree is `null`, and status contains `?? ack-setup.exe`; the tracked-diff
digest is empty. The independent Git tree comparison does not populate that
missing field. OS is `nt`; no architecture or native target-runtime execution
is claimed. Compiler fingerprints are receipt identities, not independent
rehashes of absent compiler binaries.

## Retention and limits

`raw-reports-index.json` identifies original CI report bytes preserved through
deterministic gzip. Those reports, independent auditor programs/results, workflow
snapshots, the raw Windows ZIP and its verifier are durable evidence. This
selection does not contain the complete 209 MB hosted archive or its nested
package; their original artifact IDs and independently verified hashes are
retained for retrieval. A repeat byte-level archive audit requires that archive.

No later source, including #145's changed DOS runner and native EM22 route, is
qualified merely by receiving these earlier result counts. Its integration
requires a separate source comparison and relevant controls. Broad SC01/W64,
MINIX68K, six-cell desktop delivery, integer64 full-interpreter semantics,
address64 and native64-output work remain open.
