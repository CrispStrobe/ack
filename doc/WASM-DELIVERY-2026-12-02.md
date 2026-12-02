# WASM delivery qualification — 2 December 2026

**Delivery completed on 3 December 2026: all applicable qualification gates
for implementation `4c9ee7a2`, after #121 and #122, have passed.** Full
WASM/browser qualification passed at that exact source and separately at
reconciled PR source `2f2f75c6`; both
audited packages match the published `4c9ee7a2` release's delivered content.
Linux, the Windows compiler job, numerical and consumer checks are complete.
The exact-source Intel macOS retry
[46987421479](https://github.com/CrispStrobe/ack/actions/runs/46987421479) passed
all 14 steps and its independent artifact audit. Documentation PR #123
integration and guarded `main`/`default` alignment are complete at observed
delivery checkpoint `4d6f67e0`. Earlier qualification and failure records
retain their original identities. Intel success does not qualify arm64 macOS.

## Completed delivery checkpoint

The [completed delivery receipt](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/delivery-review/completed-delivery.json)
records PR #123 merged as `4d6f67e0a363d6a17b347c17566799007dd54711`,
tree `e22e6d8e09740966544f7c948bcc2896b34b2533`, identical to reviewed
candidate `fbef38a77591d85502a1ec20fe84954d0f48d8bc`. Its parents preserve
qualified implementation `4c9ee7a2` and the reviewed evidence branch. All
7,995 implementation entries remain identical to the qualified source.

`default` advanced from `4ce1a9b19285771b14a86b104b3f97285de3052d` without
forcing. Both remote refs and the merged PR were verified on 3 December 2026
at **00:16:32 CET** (2 December, 23:16:32 UTC). This is the observed delivery
checkpoint; subsequent documentation closeout preserves that boundary rather
than changing the source identity of the published `4c9ee7a2` package.

The next priority is the [scoped 24-cell DOS86 matrix adapter](WASM-DOS-MATRIX-PLAN.md).
It remains planned and unimplemented. The qualified full matrix still records
408 checked executions and 184 unexecuted cells per host; arm64 macOS,
mobile/webviews and physical hardware remain separate qualification work.

## Resumed combined-source qualification

PR #122 merged as `4c9ee7a2d19df66f12568a034bdc3f3c14e91806`, tree
`e27db8a8af3c55047fb039f924e5cc19737e8903`. Its five-path delta changes the
C frontend's odd-sized local-initializer copy, registers and supplies the
regression, and updates two i51 documents. Reconciliation checkpoint
`2f2f75c6f97761e40ab838044d310585dd8cfabc` merges this main history into #123;
all compiler, runtime, test and workflow leaves remain exactly those of main.

Current-source runs are [full WASM 46960853697](https://github.com/CrispStrobe/ack/actions/runs/46960853697),
[Linux 46960853643](https://github.com/CrispStrobe/ack/actions/runs/46960853643),
[numerical 46960853618](https://github.com/CrispStrobe/ack/actions/runs/46960853618),
[consumer 46960853661](https://github.com/CrispStrobe/ack/actions/runs/46960853661)
and [native packages 46960853665](https://github.com/CrispStrobe/ack/actions/runs/46960853665).
The already-existing [Brickwright release dispatch 46961761423](https://github.com/CrispStrobe/ack/actions/runs/46961761423)
also targets this source; it is not duplicated. Ordinary pushes skip macOS
and Windows compiler jobs. Applying `ci:compiler` to #123 requested those
current-source jobs in [run 46962288066](https://github.com/CrispStrobe/ack/actions/runs/46962288066).
Its immutable run head is `2f2f75c6`; the observed Windows merge checkout
`068b39fd` has the same complete tree as that head and all 7,995 implementation
leaves equal qualified source `4c9ee7a2`. The source receipts are retained
separately in the
[native-host audit](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/README.md).
The early source receipt alone does not establish a completed native job.
The Windows job has since completed as recorded below; the
[final API snapshot](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/delivery-review/windows-final-aggregate.json)
records its multi-host aggregate as `completed` with conclusion `failure`
after the arm64 failures. Both arm64 macOS
attempts were cancelled before receiving a runner or running any steps. The
second attempt's [public annotations](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/macos-attempt-2-browser-annotations.json)
report a hosted-runner acquisition failure and an arm64 capacity warning.
The first isolated Intel replay in
[run 46979284131](https://github.com/CrispStrobe/ack/actions/runs/46979284131)
was cancelled after reaching its 30-minute job limit, confirmed by its
[public annotations](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-fallback/browser-timeout-annotations.json).
Its actual host is
macOS 15.7.9 on x86-64, and its clean checkout is exact source `4c9ee7a2`.
The MIPS and source/host artifacts are retained, but no optimizer or EM
metadata artifact was produced. The [bounded retry](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-retry/README.md)
retains all 17 exact commands, adds a command-log artifact, and uses a 60-minute
job limit with a 55-minute make-step limit. Workflow head `cfef448b` produced
run `46987421479`, job `143844855144`, which passed all 14 steps on Intel
macOS 15.7.9, build 24G830, x86-64. Its
[independent audit](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-retry/audit/retry-audit.json)
verifies the complete successful job, all five artifact identities, the exact
original script, all 17 ordered command traces and the retained host, MIPS
and regression evidence. The compiled checkout remains exact `4c9ee7a2`;
the isolated workflow overlay is not part of the compiler or PR #123.

The first retained-regression audit failure is
[preserved](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-retry/first-audit-failure/README.md).
The [full source-inventory reconciliation](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-retry/audit/source-inventory-reconciliation.json)
independently checks all 9,148 paths against pinned Git: all 9,140 regular
files match in type, permissions, size and content, and all eight symlink
paths and targets match. macOS recorded those link permissions as `0755`,
while the existing Git verifier constructs canonical `0777`. The retry
adapter authenticates the complete EM artifact before reading the inventories,
requires both retained C and Algol inventories to agree, and permits only
those eight mode fields to normalize. Their raw digest
`cdc24eee709aaef755a00266ed7e1f054de11539e055a249725c7a6466775777`
remains distinct from the reconstructed Git digest
`1bc60c269ef3cad9f8eb7508af450d0ed7270e028ddb377a0da440235b6f180c`.
The raw inventory bytes and earlier verifiers remain unchanged. All
[25 checker controls](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-retry/checker-controls.json)
pass, including rejection of changed regular bytes or modes, link targets,
entry membership/order and unexpected link metadata even after the raw digest
is repaired. These controls validate the auditor; they add no target executions.

The latest branch reconciliation also found
[`checkpoint/intel-retry-alternative-20261202-2245` at `af524bf1`](https://github.com/CrispStrobe/ack/blob/af524bf101f9ffc57b6fb2a8c88f523ca38eb604/doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-retry-unpublished-alternative/README.md).
Its 14 documentation/evidence additions preserve an unexecuted alternative
with bounded 16 MiB log retention. It recognizes the already-published
`cfef448b` retry and requests no duplicate run. This archival branch is kept
separately; its prepared workflow is neither merged nor replayed as passing
host evidence.

The [pre-integration branch inventory](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/delivery-review/remote-branches.json)
checked all 126 remote heads and the sole then-open PR, #123. The
[implementation comparison](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/delivery-review/implementation-identity.json)
verifies that all 7,995 non-documentation Git entries still equal the qualified
source. The isolated retry workflow is not an ancestor of the delivery branch.

### Completed combined-source gates and delivery

| Check | Current result and evidence |
| --- | --- |
| Linux compiler/runtime | Run `46960853643`, job `143748137460`: all 72 actual steps passed. The [package audit](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-linux/README.md) verifies 770 files, 32 unique compile/link receipts and 16 expected-output executions, with the original staging tree hidden during relocation. |
| Numerical runtime and consumers | Numerical run `46960853618`: all 13 actual steps passed. Both consumer jobs in `46960853661` passed; each has nine successful steps and a skipped optional failure-artifact step. [Exact run/job snapshots](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/numerical-consumer-ci.json) retain the source identities. |
| Generic Windows package | The package job in `46960853665` passed all seven steps. The [installer audit](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-windows/README.md) verifies the wrapper, checksums, source receipt and x86-64 PE bytes; it does not install or execute the installer, or substitute for native compiler CI. |
| Public WASM release | Run `46961761423` passed all 14 package and four publication steps. The [strict release audit](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/brickwright-release/README.md) verifies all 146 entries, 551 decoded payloads, 218 canonical archives, the exact source tag and all four public API asset identities against downloaded workflow bytes. |
| Focused #122 initializer regression | The [retained replay](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/wasm/initializer-replay-summary.json) compares six native/WASM binaries and checks twelve executions across CP/M's two-byte and EM44's four-byte models. Positive `-O0`/`-O1` cases and deliberate failures pass their explicit contracts. |
| Full WASM/browser qualification of the identical implementation | Run `46962273125` passed all 69 steps at `2f2f75c6`. The [independent audit](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/implementation-equivalent-2f2f75c6/README.md) reconstructs all 9,235 source leaves and verifies the actual packages, complete 148-pair/four-host matrix, strict membership and 2,460-member/34-archive EM regeneration. Each full host retains 184 explicitly unexecuted cells. |
| Full original-main WASM/browser gate | Run `46960853697`, job `143748137870`, passed all 69 actual steps at exact source `4c9ee7a2`. Its [independent artifact audit](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/wasm/completed-main/README.md) verifies all 9,148 source leaves, complete package and matrix membership, retained executable bytes and EM regeneration. All 145 non-manifest files, 551 payloads and 218 normalized archives match the separately audited published release. |
| Windows compiler host | Job `143753388064` in run `46962288066` passed all eleven steps; the aggregate run has conclusion `failure` after the arm64 failures. Its [source-bound summary](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/windows-job-summary.json) and separately downloaded installer audit corroborate checkout `068b39fd`, whose implementation is identical to qualified source `4c9ee7a2`. The installer remains labelled with its actual checkout, and no installer execution is claimed. |
| Intel macOS compiler host | Retry run `46987421479`, job `143844855144`, passed all 14 steps at exact source `4c9ee7a2`. Its [independent audit](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-retry/audit/retry-audit.json) checks all five actual artifacts, the original 17 commands and the source/host, MIPS, optimizer and metadata evidence. The [source reconciliation](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-retry/audit/source-inventory-reconciliation.json) preserves raw and canonical inventories. Both failed arm64 attempts and the first Intel timeout remain recorded above; arm64 is unqualified. |
| Documentation integration and default alignment | Complete: the [delivery receipt](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/delivery-review/completed-delivery.json) records PR #123's merge with the identical reviewed tree and non-forced `main`/`default` alignment at observed checkpoint `4d6f67e0`. The qualified implementation and published package retain source `4c9ee7a2`. |

The Intel artifact audits cover 12 MIPS generator controls, four binary
optimizer cells, 90 C metadata candidate cells, 18 archive-padding controls
and 42 Algol metadata members. The retained regressions include 894 original
files and 1,169 reference-digest checks. They do not claim full native EM
library regeneration on macOS; the 2,460-member/34-archive regeneration
remains part of the separately audited Linux/WASM evidence.

The completed [reconciliation-source run 46962273125](https://github.com/CrispStrobe/ack/actions/runs/46962273125)
and its [source-specific audit](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/implementation-equivalent-2f2f75c6/README.md)
remain bound to `2f2f75c6`; they do not relabel the original-main workflow.
Its actual artifact `15657141190` is 195,962,013 bytes, SHA-256
`f2c8ea5856fe3816eac94a819b8ff1639872e4424adb502632554c7177915dd6`.
The [actual package comparison](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/implementation-equivalent-2f2f75c6/release-package-comparison.json)
confirms all 145 non-manifest files, 551 decoded payloads and 218 complete
normalized archives are byte-identical to the independently audited published
`4c9ee7a2` package. Functional manifest metadata agrees. The complete source
trees, manifests, native staging provenance and ZIP bytes retain their distinct
identities; the implementation comparison covers all 7,995 leaves.

The original-main artifact `15659160158` is independently downloaded and
verified at **195,957,982 bytes**, SHA-256
`18266504fe1decb81f700dc85b6e091ff7254762972f9d35aa914ca79b78f772`.
Its [completed audit](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/wasm/completed-main/README.md)
reconstructs the exact 9,148-leaf source inventory and preserves a compact
585,852-byte receipt bundle. Each of Node, Chromium, Firefox and WebKit has
592 native-byte matches, 408 checked executions and 184 explicitly unexecuted
cells. The [24-cell DOS86 expansion](WASM-DOS-MATRIX-PLAN.md) is planned and
unimplemented; it adds no executed cells to these totals. Isolated MIPS
covers native and Node only. The earlier stalled
observation and [resumption record](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/wasm/resumed-workflow-observation.json)
remain historical evidence and do not establish the delay's cause.

The initializer replay uses the exact pinned core fixture and header with a
documented entry-point rename and a small failure-count driver. Its negative
CP/M control requires exact failure output plus the target's normal warm-return
termination; ordinary CP/M startup does not propagate C `exit(9)` through the
runner's separate BDOS status extension. The initial mistaken status assumption
and corrected target-specific contract are preserved. EM44's negative control
requires exit 9. These twelve Node/native observations are separate from the
four-host matrix and do not claim new browser or language-conformance coverage.

The artifact audit also applies source-derived matrix membership and a
[supplemental package check](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/wasm/completed-main/checker-controls/README.md).
The latter requires unique inventories and actual full/MIPS byte equality.
Its real predecessor control passes; a deliberately changed MIPS module and
a duplicate payload-inventory row, both accepted by the older verifier after
their wrapper hashes were repaired, are rejected. Those synthetic controls
validate the checker and do not qualify the current compiler or add executions.

The earlier integration `d2da1324` now has successful Linux, numerical,
consumer, full WASM, native-package and Brickwright publication workflows.
Its [full WASM run 46946428844](https://github.com/CrispStrobe/ack/actions/runs/46946428844)
produced artifact `15646048082`, 195,933,754 bytes, SHA-256
`0cb7e708f8ca7561f87cde04750048ca71b638b5fc95bcf10d3e6051e1c8098f`.
Independent verification reconstructs source identity and checks its retained
package, executable comparisons and EM regeneration. The separate
[candidate/main comparison](audit/2026-12-02/runtime-archive-order/integrated-main-d2da1324/candidate-main-comparison/result.json)
and [published-release audit](audit/2026-12-02/runtime-archive-order/integrated-main-d2da1324/brickwright-release/COMPLETED-AUDIT.md)
are complete: all 145 non-manifest assets, 551 decoded payloads and 218 complete
normalized runtime archives match across the independently built packages.
Neither those results
nor #121's completed macOS/Windows checks are relabelled as evidence for #122.

## Qualified #121 source boundaries

| Boundary | Source and status |
| --- | --- |
| Delivered #108 integration | `4ce1a9b19285771b14a86b104b3f97285de3052d`, tree `499afd3317c8e86dfe3e2a4b8bb9ca0db885f087`; applicable CI and retained-package audit complete |
| Verified `default` at continuation start | `4ce1a9b19285771b14a86b104b3f97285de3052d` |
| Main incorporated into #121 | `21d71c8f6e3efe2e33ec997646c0b92cebebe0fa`, including #119's shared C/optimizer and i51 constant-folding changes |
| Existing archive repair | #121 at `7dffb7982ff64109c60263814eb150064f5acef4`; its [full WASM run 46922891549](https://github.com/CrispStrobe/ack/actions/runs/46922891549) passed before reconciliation |
| Combined implementation | `4824d11ee55cde078fabeabac2f33cccf014ff18`, tree `31c00ba989fa2047a400f3ed568d51a9216e86bf`; preserves main and #121 ancestry and adds ordinary WASM CI coverage for archive-order and release-package controls |
| Integrated #121 | `d2da1324bdf929dd35e86f4195ad20beeaf6c145`, exactly the same complete tree; all seven applicable candidate jobs passed before merge |

The prior [integrated-source audit](https://github.com/CrispStrobe/ack/blob/ee0048699bdac77fbf98f66ff52772b8598bed90/doc/audit/2026-12-02/final-main-4ce1a9b1-ci-audit/summary.json)
and [guarded alignment receipt](https://github.com/CrispStrobe/ack/blob/ee0048699bdac77fbf98f66ff52772b8598bed90/doc/audit/2026-12-02/final-main-4ce1a9b1-ci-audit/default-alignment.json)
record the completed delivery. The earlier external #108 merge preceded full
qualification; its later passing results do not turn it into an all-green
pre-merge event. The retained audit states its own limits, including that its
source-inventory digest was not independently recomputed.

The [archive-order report](WASM-ARCHIVE-ORDER-2026-12-02.md) records the current
repair, regression observations and source boundaries. The reviewed main changes
and #121 changes were disjoint, but main changes shared compiler behavior;
passing results from `7dffb798` cannot qualify their combination. The current
candidate has now completed [WASM run 46932513879](https://github.com/CrispStrobe/ack/actions/runs/46932513879),
job `143644976952`, with all 69 actual steps passing. This includes its own
148-pair/four-host matrix, editor/embedding/offline checks, EM-library
regeneration and premerge release smoke. The independent
[artifact audit](audit/2026-12-02/runtime-archive-order/candidate-4824d11e/wasm/README.md)
retains the source and package identities and replay instructions.

| Current-source check | Verified scope at `4824d11e` |
| --- | --- |
| Git source inventory | 9,147 leaves independently read and hashed |
| Full package | 146 entries, 551 decoded payloads, 218 runtime archives |
| Retained executables | 2,396 actual hosted/native byte comparisons; each full host retains 184 explicitly unexecuted cells |
| EM regeneration | 2,460 members, 34 archives and 2,528 executed recipes; ordered payloads and normalized package bytes match |
| Independent full/MIPS builds | All 103 common decoded payloads and 17 common WASM modules match |
| Fresh local package smoke | Four CP/M language runs, ten C/8051 runs and two MINIX68K links pass |

The 551 full-package and 103 MIPS payloads include the newly packaged
`/ack/share/ack/ego/i51.descr` from #119; predecessor `7dffb798` had 550 and
102 respectively. The [byte audit](audit/2026-12-02/runtime-archive-order/candidate-4824d11e/wasm/summary.json)
checks retained CI evidence rather than rerunning browsers. The separate
[local smoke](audit/2026-12-02/runtime-archive-order/candidate-4824d11e/wasm/package-smoke.json)
records fresh Node and CPU-emulator executions. Its MINIX68K checks link
`execn` and `execnl` together at `-O0` and `-O1`; they do not execute MINIX.
The full/MIPS comparison is within one Linux job, not a cross-host or
whole-package reproducibility claim.

Ordinary pushes deliberately skip `ccpp.yml`'s macOS and Windows jobs.
The existing `ci:compiler` and `ci:full` labels request those jobs for #121.
Linux, numerical and both consumer jobs passed on `4824d11e`.
In [native run 46936223826](https://github.com/CrispStrobe/ack/actions/runs/46936223826),
[macOS job 143658518974](https://github.com/CrispStrobe/ack/actions/runs/46936223826/job/143658518974)
completed all 11 actual steps at 18:26:42 UTC;
[Windows job 143658519584](https://github.com/CrispStrobe/ack/actions/runs/46936223826/job/143658519584)
passed at 18:34:17 UTC. Both checkout logs identify prospective merge
`af50756e0d7920d4670487e0462517520c935183`; its complete tree
`31c00ba989fa2047a400f3ed568d51a9216e86bf` equals the candidate's tree.
The [native receipt](audit/2026-12-02/runtime-archive-order/candidate-4824d11e/native-hosts/README.md)
also verifies the downloaded Windows installer's source and bytes; it does
not claim installer execution. All seven applicable candidate jobs were
successful when the unchanged refs and prospective merge were rechecked.
The separate
8051 implementation remains with its existing owner, and archival evidence
branches remain preserved.

### Earlier integrated-main boundary

PR #121 merged at `d2da1324bdf929dd35e86f4195ad20beeaf6c145` on
2 December 2026 at 19:35:42 CET. Its parents are the verified main `21d71c8f`
and candidate `4824d11e`; the complete tree remains
`31c00ba989fa2047a400f3ed568d51a9216e86bf`.
The [integration receipt](audit/2026-12-02/runtime-archive-order/integrated-main-d2da1324/initial-integration.json)
records that boundary and the unchanged `default` ref.

At that integration checkpoint, the main push was expected to run Linux,
numerical, two consumer jobs, full
WASM, generic package source/Windows jobs and the source-addressed Brickwright
package/publish jobs. Those workflows subsequently passed; the completed broad
WASM, package comparison and published-release audits are linked above. The
later #122 merge introduced the current `4c9ee7a2` qualification boundary.
That combined source's applicable qualification gates are complete. PR #123's
evidence integration and non-forced default update completed at observed
delivery checkpoint `4d6f67e0`, recorded above. Published package provenance
stays bound to the exact implementation revision it built.

### Historical interruption checkpoint

At 2026-12-02 18:53:22 UTC, direct main check-runs and workflow-run APIs returned zero
entries for `d2da1324`. GitHub's observed status update reported Actions recovery
with delayed background work. The local execution environment also became
unavailable before any main artifact could be audited. This is an infrastructure
boundary, not a passing main result.

Completed candidate receipts are retained in remote checkpoint
`7c649fc2295bd18022264750cc9c7078c37d3450`. The
[resumption record](audit/2026-12-02/runtime-archive-order/integrated-main-d2da1324/README.md)
preserves remaining gates, prepared native helpers, review limits and a release
audit recovery recipe. Two unfinished convenience helper drafts were not
recovered; no completed qualification depends on them. At that checkpoint,
PR #123 targeted main as a draft and `default` stayed at `4ce1a9b1`.

## Earlier `c97d283d` checkpoint

After #112's 8051 size changes, #110's documentation and #111's Occam evidence
controls merged, main was `c97d283d8df9c5500991f0750dde1b30de3207ed`.
The continuation recorded [native Linux](https://github.com/CrispStrobe/ack/actions/runs/46841265434),
[WASM](https://github.com/CrispStrobe/ack/actions/runs/46841265523),
[numerical runtime](https://github.com/CrispStrobe/ack/actions/runs/46841265572),
[packages](https://github.com/CrispStrobe/ack/actions/runs/46841265535) and
[consumer matrix](https://github.com/CrispStrobe/ack/actions/runs/46841265525)
runs. At that saved checkpoint the consumer jobs passed and the other gates
were running or queued. This preserves the observation made then; it is not
the status of those runs today or qualification of the later combined source.

The unmerged documentation checkpoint `ac9cba2b` and archival evidence branch
at `367032a9` were reviewed during this continuation. Their useful findings are
preserved here with their own source boundary: the
[archived native and assembly checks](https://github.com/CrispStrobe/ack/tree/b44e50b99218aa8dad89c9a0f25b0a52af897a76/doc/audit/2026-12-02/integrated-c97d283d/native-audit)
include 87 native/Node-hosted assembly and diagnostic cases for compiler
`c97d283d` and repaired oracle `5d8cb334`. The
[Windows audit](https://github.com/CrispStrobe/ack/tree/367032a9/doc/audit/2026-12-02/integrated-c97d283d/native-windows-audit)
records all 11 successful native Windows job steps at documentation source
`55ef2c5f`, whose compiler/runtime leaves equal `c97d283d`, and verifies the
downloaded installer bytes and source identity. It does not claim installation
or execution of that installer. The
[archived package and regeneration evidence](https://github.com/CrispStrobe/ack/tree/367032a9/doc/audit/2026-12-02/integrated-c97d283d)
remains available under its original revision; it is not replayed as source
changes or relabelled as evidence for #121. PR #114's section-oracle repair
has since merged and is included in the current candidate.

## Earlier #107/#108 candidate checkpoint

The following paragraphs record the state before #108's subsequent delivery.
Their open gates were historical observations; current status is recorded above.

[PR #107](https://github.com/CrispStrobe/ack/pull/107) merged externally into
`main` at `d7fc748b7f2233b71bf9dded66bce615da789813`.
[PR #108](https://github.com/CrispStrobe/ack/pull/108) incorporated that
mainline work in candidate `2c48ceb8e556025ba2ebe38a0ab510c61a7061a6`, tree
`499afd3317c8e86dfe3e2a4b8bb9ca0db885f087`. The incoming compiler/runtime
change spans 13 paths, so the passing predecessor results do not qualify
this newer source. Its applicable CI, rebuilt WASM package, matrix and
independent artifact checks remain open, including fresh qualification of
the five i51 destinations.

The independently checked merge preserves the exact union of those incoming
paths and #108's existing disjoint changes. That content check establishes
what was combined; it does not replace execution of the changed source.
Documentation PR #110 preserves both histories at `bfbbf7f9`; its subsequent
status edits do not change the implementation candidate.

Runs for that candidate include [WASM `46818077283`](https://github.com/CrispStrobe/ack/actions/runs/46818077283),
[native `46818077157`](https://github.com/CrispStrobe/ack/actions/runs/46818077157)
and [macOS/Windows `46818082796`](https://github.com/CrispStrobe/ack/actions/runs/46818082796).
These and the applicable numerical/consumer gates need their own passing
results and artifact verification. No predecessor counts below are presented
as results of these new runs.

## Qualified predecessor: source and artifact identity

| Item | Exact identity |
| --- | --- |
| Qualified predecessor | `8ae423cd8371c491ec2c30a438981b75627638c7` |
| Git tree | `85575a2e7007e6f088d93a0b6088f4af0f31c65c` |
| Source inventory | 9,132 Git entries; independently recomputed SHA-256 `2604b3ed14bef760b7b7561f1de47368bac05bf643a04bffdb066a2a40e83f28` |
| WASM workflow | [46758550996](https://github.com/CrispStrobe/ack/actions/runs/46758550996), job `143040701001`; all 67 steps pass |
| Downloaded artifact | [15555147087](https://github.com/CrispStrobe/ack/actions/runs/46758550996/artifacts/15555147087), 188,418,875 bytes |
| Artifact SHA-256 | `5546af18c872dd7c974ee18d081df7b4176f0a76197c9b7c512b05baf56543c9` |
| Full package SHA-256 | `62a5b3a2eb6b7ec09969b144d055d7f3894672276e9fb9938ebc9d6089a01da5` |
| MIPS package SHA-256 | `72c94edb836a6ec7a892346faafd00774772e6e89eefadc1816d29bd76714674` |

The predecessor source is clean. Its downloaded ZIP passes every entry CRC, with 33,105
entries and no duplicate names. The manifest's complete source inventory was
recomputed from pinned Git blobs; its hash was not merely accepted from the
manifest. The [saved audit evidence](https://github.com/CrispStrobe/ack/tree/09b2ce9ef28731f2be81bc946b0ef8a450422d4c/doc/audit/2026-12-02/wasm-cleanup-qualification)
contains the independent verifiers, reports, inventories and retained receipts.
It also preserves both exact compiler distribution ZIPs and all audited
program binaries. The compact replay repeats 2,659 matrix, public and editor
byte comparisons from retained bundles without the original Actions ZIP.

The scheduled continuation's [concurrent audit](https://github.com/CrispStrobe/ack/blob/3a2f28db737bd43643163db26406b5d9fd6345fc/doc/audit/2026-12-02/pr108-8ae423cd-ci-audit/summary.json)
is accounted for. These audits examine the same CI execution; their counts
are not added together. The complete source-inventory recomputation and
durable executable replay close limitations left in that earlier summary.

## Predecessor reconciliation

Predecessor `8ae423cd` preserves the process-group cleanup repair and main
through `4f6925d7`, including #95, #109 and #105. Its parents are `4ce7f5d7`
and `4f6925d7`. The integration review found disjoint main-side and
candidate-side changes and verified all 9,132 leaves against their expected
union. No compiler or 8051 implementation was added by the process-cleanup
repair itself. PR #107's later external integration and its inclusion in
`2c48ceb8` are recorded separately above.

#93 and #105 are already merged. #93's external merge at `4dde1323` occurred
while macOS had not passed; that historical event is not an all-green
pre-merge result. Older packages, original failures and interrupted attempts
retain the revisions recorded in the [completion history](WASM-COMPLETION-2026-12-01.md),
[EM-library repair](WASM-EM-LIBRARIES-2026-12-01.md) and
[process-cleanup report](WASM-REBUILD-PROCESS-CLEANUP-2026-12-01.md).

## Completed predecessor qualification

The predecessor's hosted workflow executed the compiler, target models,
editor, application worker and three desktop browser engines. The independent
audit then verified its downloaded bytes and retained observations; the audit
did not rerun those compiler or browser executions. Separately, the
process-control suite was run again locally from clean `8ae423cd` and passed
all 23 groups.

| Scope | Verified result |
| --- | --- |
| Full package | All 146 files and 550 decoded payloads; 23 maintained targets and 148 language/target pairs |
| Isolated MIPS package | All 58 files and 102 decoded payloads; seven language/target pairs |
| Full matrix | 592 native/hosted byte comparisons in each of Node, Chromium, Firefox and WebKit |
| Target execution receipts | 408 checked observations and 184 explicitly unexecuted cells per full-matrix host |
| MIPS subset | 28 native/Node byte comparisons and 28 checked execution observations per host |
| Retained matrix artifacts | 4,200 artifact references rehashed and 2,396 hosted/native pairs compared byte for byte |
| Public compiler contract | 111 outputs checked against retained output/exit observations; 74 hosted/native byte comparisons |
| Editor downloads | 189 downloaded artifacts compared against their exact native oracle programs |
| Occam runtime rows | All 362 retained rows checked against pinned fixture membership, source hashes and expected output/exit conditions |
| Browser application gates | Editor, compatibility API, CP/M worker, embedding and disconnected operation pass in the actual CI workflow |
| Process controls | Fresh local 23/23 pass, preserving the original two failing regression controls separately |

Expected matrix and public-program output literals were checked against pinned
fixture sources, and the packaged target catalog was compared with maintained
platform definitions. The 4,200 count is artifact references, including repeated
native references across reports; it is not a unique-program count.

## Predecessor EM-library regeneration

CI regenerated every selected library member and archive for `8ae423cd`
after the original package gates. The independent regeneration audit verifies
retained bytes and recipe evidence from that exact run:

| Item | Verified result |
| --- | --- |
| Regenerated members | 2,460: 1,862 C, 526 readable EM and 72 Modula-2 inputs |
| Archives | 34 complete normalized archive comparisons, including exact member names, order, contents and zero odd-byte padding |
| Recipes | 2,528 projected, scheduled and executed recipes |
| Retained snapshots | 2,494 baseline files, 2,528 post-rebuild outputs and 34 rebuilt archive files |
| Protected source inputs | 595 tracked Git blobs independently rehashed from exact predecessor source |
| Protected staged inputs | 88 records bound to the retained native inventory; absent executable bytes are not independently rehashed |

All 2,460 member comparisons pass. All 34 normalized original, rebuilt, staged
and packaged archives agree. The 34 native raw archive hashes change as expected
with header metadata; the normalizer retains member contents and padding.
This verifies the selected native-library regeneration using retained tools
and generated Algol inputs. It does not establish a fresh toolchain bootstrap,
whole-distribution, debug-build or cross-host reproducibility result.

## CI and remaining delivery gates

All ten applicable actual jobs for predecessor `8ae423cd` passed.
Deliberately skipped duplicate push/PR jobs are excluded from that count.
This table records the predecessor's runs, not results for later source revisions.

| Gate | Workflow run | Result |
| --- | --- | --- |
| Linux | [46758550692](https://github.com/CrispStrobe/ack/actions/runs/46758550692) | 71 steps pass |
| WASM | [46758550996](https://github.com/CrispStrobe/ack/actions/runs/46758550996) | 67 steps pass |
| Windows | [46758560055](https://github.com/CrispStrobe/ack/actions/runs/46758560055) | Pass |
| cuf64, push and PR | [46758550839](https://github.com/CrispStrobe/ack/actions/runs/46758550839), [46758560423](https://github.com/CrispStrobe/ack/actions/runs/46758560423) | Both pass |
| Consumer head and pin, push and PR | [46758550640](https://github.com/CrispStrobe/ack/actions/runs/46758550640), [46758560268](https://github.com/CrispStrobe/ack/actions/runs/46758560268) | All four pass |
| macOS | [46758560055](https://github.com/CrispStrobe/ack/actions/runs/46758560055) | Attempt 3, job `143238388524`: all 11 steps passed; earlier attempts remain recorded below |

Attempt 1 ended at 2026-12-02T00:01:22Z and attempt 2 at
2026-12-02T01:09:52Z. Both jobs report `runner_id=0` and no executed steps.
The public annotations for [attempt 1](https://api.github.com/repos/CrispStrobe/ack/check-runs/143040742314/annotations)
and [attempt 2](https://api.github.com/repos/CrispStrobe/ack/check-runs/143118291819/annotations)
identify failure to acquire a hosted runner after repeated attempts. Both
also carry a notice that macOS arm64 capacity constraints can lengthen queues.
This establishes runner-acquisition failure, not an ACK build result; the capacity notice provides context without proving
the precise allocation cause for either job. The [saved runner diagnostics](https://github.com/CrispStrobe/ack/tree/29ff1caf59307e0e005c5378d317e34a99e37b76/doc/audit/2026-12-02/macos-runner-diagnostics)
preserve both job responses and their annotations.

After inspecting these previously unexamined annotations on 2 December, one
targeted retry of cancelled job `143118291819` was requested. The predecessor,
`macos-latest` runner selection, 30-minute job timeout and required checks were
unchanged, preserving the nine other passing jobs. At the saved
2026-12-02T05:19:56Z observation, the replacement had received a runner, passed
setup and MIPS-table controls, and was executing the native build/regression
step. That saved partial observation remains distinct from the final result.

The third attempt, [job `143238388524`](https://github.com/CrispStrobe/ack/actions/runs/46758560055/job/143238388524),
subsequently passed all 11 steps at 2026-12-02T05:33:29Z. Its synthetic PR
checkout `79ccac4a33e9cb6af72667d0df1b06e34f285632` has tree
`85575a2e7007e6f088d93a0b6088f4af0f31c65c`, exactly matching predecessor
`8ae423cd`. This closes the missing macOS gate for that predecessor; it does
not qualify the later `2c48ceb8` compiler/runtime changes.

The documentation-content comparison recorded for `44eb57e2` remains bound
to that seven-path checkpoint on the predecessor. Later documentation merges
and status corrections keep their own source boundaries; the earlier
comparison does not automatically cover them.

At that checkpoint, `main` was `d7fc748b`, `default` was `92e02dc9`, and
#108 was open at `2c48ceb8`. Applicable CI and independent package verification,
integration and guarded default alignment were still required. Those steps
were subsequently completed at `4ce1a9b1`, as recorded above; the predecessor's
receipts retain their original source identity.

## Separate Occam evidence follow-up

[PR #111](https://github.com/CrispStrobe/ack/pull/111) retains actual compiler
and runtime diagnostics, file bytes and command-path bindings. Its initial
qualification at harness `9e5757b102d50f51486dd029d709ad6ee41717ec` uses the
unchanged native compiler package built from `8ae423cd`; the [immutable local
evidence](https://github.com/CrispStrobe/ack/tree/6ac159d927f5615a4b77ec661dbb333b3bf17efb/doc/audit/2026-12-02/occam-retained-evidence)
preserves both identities. PR #111 incorporated `2c48ceb8` at head
`7ac588f5814e4cac69e4f50d4bfde15737fc70ab`. The initial local EM observations
do not qualify those newer compiler/runtime inputs or retroactively add
missing bytes to the predecessor's receipts. PR #111 subsequently merged;
its changed evidence controls remain included in the current combined source.

## Predecessor evidence limits

All 91 qualification reports receive top-level/source/package linkage checks;
the matrix, public compiler, editor and Occam rows receive the deeper checks
listed above. Other runtime/helper rows are not exhaustively replayed. Native
toolchain inventories are internally checked, but absent native executables,
the original full native build graph, generated recipe bodies and generated
headers cannot be independently rehashed from this artifact.

In these `8ae423cd` receipts, Occam negative diagnostic labels and exit
conditions are checked, but actual stderr bytes are absent. Terminal/descriptor observations are retained as
booleans, and deleted file-roundtrip output cannot be rehashed. The compact
receipt and binary bundles preserve reports, all audited program bytes and
native fixture inputs; the exact compiler packages are also retained. The
complete original outer Actions ZIP is not duplicated. The 184 unexecuted
cells per full-matrix host remain explicit. Physical hardware, mobile/webviews,
Windows installer execution and macOS package relocation remain separate work.
