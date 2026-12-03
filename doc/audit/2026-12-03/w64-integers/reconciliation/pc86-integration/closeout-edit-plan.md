# Conditional SC01/W64 closeout edit plan

**Plan only; no qualification or delivery claim.** Prepared against published
[source `2bb507e47fb596ac3484b3312cafc6d5ddc727f9`](https://github.com/CrispStrobe/ack/commit/2bb507e47fb596ac3484b3312cafc6d5ddc727f9),
Git tree `beb057a9e7f3204e1446e94450f2329f678ad632`. At assignment, the
[final full Wasm run](https://github.com/CrispStrobe/ack/actions/runs/47157505095)
was running and no fresh result was available. This document does not inspect
or predict its eventual result. The repository documentation is unchanged.

Line numbers below refer to that pinned source; the quoted paragraph openings
are the stable edit anchors if subsequent documentation changes move them.

## Conditions for applying the status edits

Apply the qualification edits only after the parent has observed all applicable
final gates passing and has retained and independently audited their artifacts.
Link actual workflow/job receipts, the immutable evidence commit/directory, and
the audit reports. A queued, cancelled, skipped or absent gate is not a pass.
Keep qualification and delivery as separate facts: only replace “open”,
“not-yet-merged” or “integration pending” with delivered wording after the
corresponding PR merge and intended remote refs have actually been verified.

Use the following evidence ledger when completing the prose:

| Fact to record | Required source and scope |
| --- | --- |
| Final tested integration | Link `2bb507e47fb596ac3484b3312cafc6d5ddc727f9` and its tree above, with each final workflow's actual checkout identity. A native-host PR merge checkout may have a separate SHA; retain it and demonstrate the matching tree/implementation where applicable. |
| Applicable gates | Actual final Linux compiler, numerical/W64, both consumer jobs, full Wasm and native-host results as required by the integration. If a gate qualifies another exact source by an independently reviewed composition, say so and link that comparison; do not relabel it as a run at `2bb507e4`. |
| SC01 retained artifacts | The CI-retained `wasm/data-models.json` and `wasm/data-model-live.json`, package/build/source receipts, descriptor and package-byte verification, nested package digest, and the 23-target positive/negative layout grid. State 129 controls, 24 descriptors and 46 positive/46 negative observations only when the final reports actually confirm them. |
| Final hosted matrix | Read host names and compile/execution/exclusion counts from the final retained matrix. The historical 592/460/132 counts must not be copied forward merely because they are expected. Preserve each runner and guest-exit boundary. |
| External EM PC86 | Retained `wasm/external-em/external-em.json`, exact 25 successful controls, readable O0/O1 and compact PC86 observations, pinned-fixture LF/CR stdout digests and readable native-byte equality. The independent PC86 audit verifies receipts and retained package/source bytes; it does not replay absent raw external-EM images/stdout. Keep any separate matrix PC86 observations distinct. |
| W64 final numerical reports | Case-level 84-cell runtime and 147-check-per-target diagnostic reports, exact compiler/harness identities, fingerprints, output/artifact verification, and whatever the actual final reports establish. Earlier before/after counts remain historical. |
| Native compiler hosts | Actual OS/ISA and source/dirty/tree fields; 145 frontend checks per native host if confirmed, plus Windows process controls if confirmed. Preserve missing/null fields, caller-declared compiler identity and generated-file dirtiness. Compiler-host diagnostics are not target-program execution or installation proof. |
| Delivery | Separate observed merge/main/default refs and merge-tree comparison after integration. These do not replace the tested source, package source, workflow head or evidence commit. |

The source metadata hashes the complete tracked snapshot, including Markdown
and test/workflow files. The eventual documentation closeout and merge commits
therefore have different source identities. Even with unchanged implementation,
do not give the old package a new manifest/source/archive identity. Preserve
`sourceTreeSha256` as reported; the independent audit does not claim a fresh
hash of every tracked historical audit blob.

## 1. PLAN.md

1. **Current scope, lines 12–18**, beginning “The reconciliation base on”.
   Keep `b98cfcae` and its tree as the intake base. Add the final tested source
   `2bb507e4` and a link to the final evidence block. After observed delivery,
   add the actual delivery refs separately and link both #134 and #136 where
   appropriate. Do not silently turn the intake base into the tested revision.

2. **Reconciled work table, lines 39–40**, rows “#134, W64-1 boundaries” and
   “#136, qualified SC01 storage adapter”. Replace the current-candidate
   references and pending qualification statements with the exact final
   tested source and bounded results. Retain `a8e10344`, `1674d257` and
   `08dbcd67` in the historical prose/audit rather than losing their roles.
   Keep “No full-interpreter integer64, address64 or native64 output claim”
   and the broader SC01 semantics/evidence boundary. The #127 row is unchanged.

3. **Current qualification paragraph, lines 43–50**, beginning “The original
   #136 head”. Keep its `e4f3a179`/`08dbcd67`/`4b3465d7` receipts and historical
   counts. Change “Fresh qualification ... now passes” to clearly historical
   wording if needed, then add a separate final-source paragraph rather than
   overwriting the old run identity. Include the immutable final evidence link
   and only the final artifact counts actually verified.

4. **PC86 paragraph, lines 57–61**, beginning “The subsequent #144
   reconciliation”. Replace “Its fresh integrated qualification will run
   with the W64 candidate” with the observed final result at `2bb507e4`,
   including 129 metadata controls and the retained external-EM/PC86 scope if
   confirmed. Preserve original package identities and native-emulator wording.

5. **Current sequencing, lines 63–69**, beginning “Continue the existing W64
   and MINIX68K candidates”. After actual integration, remove the implication
   that the bounded W64 repairs are still awaiting delivery. Continue the
   remaining W64 program and separate MINIX68K candidate. Preserve all earlier
   package/release identities and temporary-native-artifact limits.

6. **Next implementation increments, lines 81–91**. After delivery, replace
   “finish the reconciled W64-1 candidate's own gates and delivery” with a
   short acknowledgement that this bounded increment is qualified/delivered.
   Continue to the already-defined versioned interpreter, complete consumer
   chains, host services/debugging and desktop release work. Do not close W64-1.

7. **Lane C1, lines 709–727**, beginning “Bounded continuation”. Keep the
   124-control `08dbcd67` paragraph explicitly historical and append the final
   PC86-aware result (129 controls only when confirmed) and final evidence
   link. The existing checked storage-increment box can stay checked; add
   PC86 to its compatibility wording only as supported by the final receipt.
   Keep all three broader SC01 boxes at lines 729–734 open.

8. **Lane F4, lines 1239–1243**, beginning “Qualification and delivery status
   live in that audit”. Replace the `1674d257` not-yet-merged dependency and
   pending combined-source qualification with the final tested checkpoint and
   observed delivery status. Retain the full-image/refusal limits immediately
   above and all W64-1–W64-4 open boxes below.

## 2. doc/SHARED-TOOLCHAIN-ROADMAP.md

1. **Current implementation checkpoint, lines 25–37**. Retain `b98cfcae` as
   intake and the `default` branch observation as historical. Replace the
   paragraph beginning “The W64 continuation now merges SC01 candidate” with
   the final composition at `2bb507e4`, its verified qualification, and the
   actual integration status. Preserve `a8e10344`/`6f155abf` as earlier receipts.

2. **Current table, lines 44–45**, W64-1 and SC01 rows. Replace “Open #134”,
   “Candidate evidence is not merged support”, and both pending clauses only
   to the extent actual qualification/delivery has occurred. Link the final
   W64 and SC01 evidence. Keep the 08db/882/c56 historical relation; retain
   every remaining-acceptance limitation in the right column.

3. **Paragraph at lines 47–51**, beginning “Merged i51 #131”. After actual
   merge, stop grouping #134 with open #127. Record the bounded delivered W64
   increment separately, leave MINIX68K open and preserve the broader roadmap
   gates. Do not change the historical release inventory at lines 53–59.

4. **SC01 introduction, lines 199–205**, beginning “ACK's first declared
   data-model adapter”. Replace the stale implication that progress consists
   only of “generated reference and local controls” with the final qualified
   bounded storage increment and its evidence link. Retain all common-schema,
   dependency/resource/evidence and consumer-adapter tasks as open.

5. **W64-1 bounded audit progress, lines 700–709**. Add one precise sentence
   linking the final-source qualification/delivery in the integer audit. The
   existing defect/transport descriptions and entire unfinished matrix remain
   valid; avoid rewriting the technical scope or checking its task boxes.

The historical planning/source snapshots, cross-repository preflight, EM44
25-request/13-live-check historical counts and downstream candidate records
are not stale claims about this new artifact. Leave their sources/counts intact.

## 3. doc/TARGET-DATA-MODELS.md

1. **Introduction, lines 3–10**. Frame `4dd50ab9a` and the `fcb1bb59`
   reconciliation as earlier starting points, then state that the final
   qualification source `2bb507e4` also composes #144 and the bounded #134
   repairs. Keep MINIX68K separate and preserve independent SC01/W64 scope.

2. **Qualification history, lines 123–151**. Preserve all original run links,
   124-control history, 08db/4b counts, 882 composition comparison and the
   explanation that a rebuilt full source snapshot has new identities. Small
   tense changes may label these explicitly as earlier checkpoints.

3. **Current PC86 paragraph, lines 153–160**, beginning “Main #144
   subsequently added PC86”. Replace the two sentences assigning qualification
   to a pending W64 candidate with a separate final-source evidence paragraph.
   Record confirmed 129-control results and independent descriptor/layout and
   PC86 receipt verification. State that PC86 boot execution used the native
   emulator; no public PC86 browser runner was added. Keep data-model live
   checks identified as frontend/link checks, not program execution.

4. **Remaining scope, lines 162–164** remains unchanged. Do not regenerate or
   alter the generated width table as part of this status-only closeout.

## 4. doc/W64-INTEGER-BOUNDARIES-2026-12-03.md

1. **Opening status, lines 3–6**. Replace “fresh ... qualification and
   integration remain pending” with the exact final qualification and separate
   observed delivery state. Keep the first-increment disclaimer at lines 7–9.

2. **Source intake, lines 27–35**, beginning “This continuation now merges
   SC01 candidate”. Record `2bb507e4` as the final tested composition of
   `1674d257` and `a8e10344`, preserving main `b98cfcae`/#144. Replace the
   current not-yet-merged/pending wording as justified, while retaining the
   fact that the earlier receipts did not independently test this composition.

3. **Qualification table, line 147**, “Applicable hosted CI and integration”.
   Point to the new final qualification subsection and state only the observed
   final result. Do not rewrite any baseline, intermediate or earlier repaired
   run rows (lines 136–146).

4. **Earlier SC01-dependent checkpoint, lines 214–216**. Retain the separate
   `a8e10344` full-Wasm run identity and its boundary. Replace only the dangling
   present-tense “Fresh combined-source qualification remains pending” with a
   cross-reference to the new final subsection. Do not assign the final result
   to that older run.

5. **Insert a new subsection between lines 225 and 227**:
   `### Final W64/SC01/PC86 qualification`.
   Make this the detailed canonical final evidence block: tested source/tree;
   per-gate actual source, run/job and result table; immutable retained-artifact
   and audit links; verified W64/SC01/PC86 counts; package/source identities;
   reported compiler-host provenance and explicit audit limitations; then
   separately the observed integration refs. Link the final Wasm run
   `47157505095` only with its actually observed result.

   The older Mac/Windows dirty/null-tree paragraph at lines 218–225 stays
   under its earlier-checkpoint heading. Do not transplant those fields into
   the final reports or silently repair them using a Git comparison.

6. **Maintained gates, lines 229–239** need at most a final evidence/delivery
   cross-reference. Preserve their requirements and the warning that queueing
   or skipped jobs do not qualify source. **Remaining W64 work, lines 248–261,
   remains open**, including Wasm-hosted execution of the new wide fixtures
   unless that distinct fixture gate actually ran and is evidenced. Passing
   the general full-Wasm workflow alone does not close it.

## 5. Additional current-summary anchors at the published PC86 documentation checkpoint

A second read-only search used published documentation checkpoint
[`ea129f119539f2d4b784058c444cd88123d2fdd0`](https://github.com/CrispStrobe/ack/commit/ea129f119539f2d4b784058c444cd88123d2fdd0),
tree `75bb1b672d1a07b39e4c0b62ed4d9d419c84fb44`, whose sole parent is the
tested implementation source `2bb507e4`. The PC86 wording corrections are
already published there. This does not change the final test/package source
or claim a new qualification result. The following line numbers refer to
`ea129f1`; earlier sections retain their original `2bb507e4` paragraph anchors.

1. **`doc/README.md`, lines 60–68**, beginning “The current checkpoint”.
   Line 63 still says “with W64-1 and storage-model candidates still separate”.
   This is a current summary, not an earlier source-bound receipt. Once all
   final qualification and artifact audits pass, replace it with a precise
   reference to the qualified bounded W64 repairs and SC01 storage adapter at
   `2bb507e4`. If the PRs are not yet merged, say integration remains pending.
   After observed merges, describe those bounded increments as delivered and
   link the canonical final evidence/delivery block. Keep broader W64-1 and
   SC01 work open, preserve the native/Wasm PC86 compilation versus native
   emulator distinction, and retain every host/output/profile/release boundary
   in the remainder of this paragraph. Do not call all of W64-1 complete.

2. **`doc/WASM-DOS386-MATRIX-PLAN.md`, lines 126–130**, under “Modern SDK and
   full-runtime follow-up”. Its open W64-1/W64-4 task says “review open #134's
   bounded i386/m68020 native long-long work” and “That candidate adds neither
   complete EM integer64 nor wider DOS pointers”. After actual qualification
   and merge, update only those dependency-status labels: name the qualified
   bounded #134 increment with its final evidence link and use “That increment”
   instead of “That candidate”. Keep the task unchecked. The required DOS386
   operation/helper/conversion qualification and its full-EM, pointer and
   modern-ABI limitations are still unfinished; Linux i386/m68020 results do
   not qualify DOS386 by inheritance. Before merge, keep its open-PR status.

No additional W64/SC01 candidate correction is needed in the top-level
`README.md`: its lines 364–367 generically distinguish merged and candidate
work, which remains accurate with other work still open. Similarly,
`doc/README.md` line 14's “merged/candidate checkpoint” describes the roadmap
as a whole, not a claim that #134/#136 must remain candidates. General pending
work and candidate-gate descriptions in `doc/WASM.md` are not new W64/SC01
status claims and should not be globally replaced.

### Older intake snapshots found by the same search

- **`doc/BRICKWRIGHT-PLAN.md`, lines 5–23** explicitly records main `bb0d1663`
  and says #127/#134/#136 “remain open at this intake”. Preserve that intake
  observation and all older repair-candidate evidence. If a reader needs a
  current pointer after closeout, add a separate final-checkpoint sentence;
  do not rewrite which PRs were open at the old source or imply a new consumer
  pin/editor route.
- **`doc/I51-PLAN.md`, lines 59–65** starts “At main `bb0d1663`” before naming
  open #134 and separate #143 candidates. This is a source-bound snapshot;
  preserve both statuses at that source. Its existing current-inventory link
  can resolve the later state. An optional separately labeled current update
  may link the final #134 evidence and already-merged #143 without altering
  historical i51 measurements or closing its own helper/consumer tasks.
- **`doc/RELEASING.md`, lines 28–51**, especially the Windows candidate row at
  line 37, belongs to the explicit 13:35 CET intake at `a6f6d90a`. Keep its
  original merge checkout, workflow/artifact IDs, open-PR association and
  macOS cancellation/Windows success boundaries. Later #134 integration is
  not a new installation, full-runtime execution or signed-release receipt.
  Add later evidence in a separate checkpoint if needed, never in the old row.
- The DOS386 plan's opening `bb0d1663` reconciliation and its historical
  `51c3e61b`/`ea20570b`/`13eee468` delivery paragraphs also retain their source
  identities; the current follow-up task above is the status edit target.

## Historical audit files to preserve

`doc/W64-EM-TRANSPORT-2026-12-03.md` is explicitly the `c0dd3410` audit with
61 commands/49 expected-result checks; it needs no status rewrite. Preserve
its deliberate refusals, six language mappings and original source paths.
Likewise, `doc/audit/2026-12-03/w64-integers/README.md` indexes immutable original
local packages and their failures/limitations. Do not replace its identities
or promote its original POSIX-only evidence into native Windows evidence.
If discoverability needs an addition, add a short separately labeled pointer
to the final evidence index, leaving existing archive manifests untouched.

## Final bounded consistency review after application

Inspect the documentation-only diff and search the active status files named
in this plan, including `doc/README.md` and `doc/WASM-DOS386-MATRIX-PLAN.md`,
for `pending`, `not-yet-merged`, `will run`, `awaits`, `open #134` (case
insensitive), `#136`, `candidates still separate`, `That candidate`,
`1674d257`, `a8e10344`, `08dbcd67` and `124`. Each remaining occurrence must be either an
explicitly historical checkpoint or genuinely unfinished work. Do not do a
global substitution. Check that current facts link `2bb507e4` and actual
evidence, delivery refs are separately identified, generated content and
implementation are unchanged, and no broad SC01/W64 checkbox was closed.

This status edit plan does not require rerunning broad test suites. Any new
implementation change discovered during closeout would require a new source
boundary and its own appropriate qualification instead of these prose edits.
