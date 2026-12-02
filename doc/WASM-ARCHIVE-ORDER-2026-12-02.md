# Runtime archive ordering and combined WASM qualification — 2 December 2026

[PR #121](https://github.com/CrispStrobe/ack/pull/121) makes runtime archive
source discovery deterministic and repairs duplicate MINIX68K `execn`
providers. This continuation preserves that work, incorporates the latest
main changes and records its pre-integration regressions and later delivery
qualification. Combined implementation `4c9ee7a2` passed all applicable
qualification gates. PR #123 evidence integration and guarded
`main`/`default` alignment are complete at observed delivery checkpoint
`4d6f67e0`, verified on 3 December 2026 at 00:16:32 CET in the
[delivery receipt](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/delivery-review/completed-delivery.json).
The next scoped DOS86 matrix adapter remains planned and unimplemented.

## Reconciled source

| Boundary | Identity and result |
| --- | --- |
| Existing repair | `7dffb7982ff64109c60263814eb150064f5acef4` |
| Main incorporated | `21d71c8f6e3efe2e33ec997646c0b92cebebe0fa` |
| Combined implementation | `4824d11ee55cde078fabeabac2f33cccf014ff18`, tree `31c00ba989fa2047a400f3ed568d51a9216e86bf`; preserves both histories and adds the premerge gates |
| Completed predecessor workflow | [WASM run 46922891549](https://github.com/CrispStrobe/ack/actions/runs/46922891549), bound to `7dffb798` |
| Default at continuation start | `4ce1a9b19285771b14a86b104b3f97285de3052d`; preserved as the predecessor delivery boundary |
| #121 candidate/integration qualification | All seven applicable candidate jobs, independent artifact audits and fresh local smoke passed; integrated at `d2da1324` with the identical complete tree. The later #122 merge creates the current boundary tracked in the [delivery record](WASM-DELIVERY-2026-12-02.md). |
| Qualified #122 combined implementation | `4c9ee7a2d19df66f12568a034bdc3f3c14e91806`: all applicable qualification gates and independent artifact audits pass, including the complete Intel macOS retry; the published package retains this source identity. |
| Completed #123 delivery checkpoint | `4d6f67e0a363d6a17b347c17566799007dd54711`, tree `e22e6d8e09740966544f7c948bcc2896b34b2533`, identical to reviewed candidate `fbef38a7`. Both refs were verified here after non-forced default alignment; subsequent documentation closeout preserves this observed boundary. |

The main-side changes and #121's changes have disjoint paths. Main nevertheless
includes substantive compiler changes, notably #119's C frontend and optimizer
repairs, so the predecessor workflow cannot qualify the combined source.
Earlier merged work includes #115's static frames, #117's runtime matrix,
#118's five-target release execution gate and #120's emulator checkout repair.
Their histories are retained instead of replaying the old branches.

At the candidate checkpoint, the branch inventory also identified
`feat/cem-odd-local-init` at `af6fb08a`, then preserved in draft
[PR #122](https://github.com/CrispStrobe/ack/pull/122). It was outside this
candidate and unqualified here; its subsequent integration is recorded below.
The documentation checkpoint
`checkpoint/wasm-delivery-notes-20261202` at `ac9cba2b` and archival evidence
`evidence/wasm-integrated-delivery-20261202` at `367032a9` preserve earlier
`c97d283d` package, native, Windows and assembly-oracle audits. Their useful
source-bound findings are linked from the [delivery record](WASM-DELIVERY-2026-12-02.md);
archival branches and stale live-status paragraphs are not imported wholesale.

## Archive repair

Filesystem wildcard enumeration has no stable order. The existing recipes
passed its result into ACK's archive member list. The original #121 report
identified 30 differing runtime archives in two builds whose named object
payloads were otherwise identical.

`build/archive.py` supplies `sorted_glob()`. The 28 affected libsys/libem
recipes sort each wildcard group separately, retaining the explicitly declared
order between groups. `build/c.py` then preserves that sequence through object
collection and archive creation. This avoids changing the intended precedence
of platform-specific and shared source groups.

The regression in `tests/wasm/runtime-archive-order.py` executes the real recipe
source under forward and reversed directory enumeration. During review, the
same test was run with recipe contents loaded directly from the pinned Git
revisions, without changing the checkout:

| Recipe source | Observed result |
| --- | --- |
| Main `21d71c8f` before the repair | Rejected at `mach/i386/libem/build.py` because the source lists differ |
| Repair `7dffb798` | All 28 recipes preserve their source order |

The saved [independent replay](audit/2026-12-02/runtime-archive-order/replay-recipe-order.py)
reconstructs both revisions in temporary trees from verified Git blobs. Its
[receipt](audit/2026-12-02/runtime-archive-order/recipe-order-controls.json)
checks that all 733 globbed source paths, modes and contents are identical
between the two inputs, and retains the actual failure and passing logs.

This controls source enumeration. It does not by itself establish equality
of fresh complete packages, cross-host reproducibility or unchanged program
behavior after archive reordering; those require the build and runtime gates.

## MINIX68K provider repair

`execnl.s` already exports both `_execn` and `_execnl`, and `_execnl.c`
implements both operations. Including the standalone `execn.s` and `_execn.c`
adds duplicate providers when a program references both interfaces. The
MINIX68K recipe now excludes those two standalone files and retains the
combined providers. Both C implementations of `execn` use the same `_callm1`
arguments and a static zero-initialized stack of three pointer widths.

`tests/wasm/brickwright-package.mjs` compiles a C fixture that calls both
interfaces at `-O0` and `-O1` and requires a nonempty MINIX68K artifact. This
is a compile/link gate; no MINIX operating-system execution is claimed.

## Premerge qualification

Originally, the new ordering and MINIX68K regressions ran only in the
source-addressed release workflow, whose jobs run on main or release tags.
That meant an otherwise green branch workflow did not exercise these checks
before integration. The continuation adds them to ordinary `wasm.yml`:

- Run the 28-recipe ordering control with the early unit gates.
- Run the existing release-package smoke suite against the freshly extracted
  package and pinned emulator after those prerequisites are built. It checks
  the package source/bytes, four CP/M language executions, the two MINIX68K
  links and ten C executions across five 8051 targets at both optimization
  levels.

The [clean-source preflight](audit/2026-12-02/runtime-archive-order/current-preflight/summary.json)
at `4824d11e` passes all seven command groups: 28 recipe controls, 31 builder
tests, 23 rebuild/process controls, five assembly-output controls, 50 target
API controls, 22 request controls and 20 offline contracts. This does not
replace a native toolchain rebuild or the hosted/browser qualification.

The existing `ci:compiler` and `ci:full` PR labels request macOS and Windows
native jobs, which ordinary pushes deliberately skip. At the initial 17:25 UTC
checkpoint, the Linux, WASM, numerical and consumer push jobs were queued,
and no current-source macOS or Windows job was visible. That saved observation
is historical; completed candidate qualification and delivery are recorded
below. The successful `7dffb798` run retains its own source
boundary.

The saved [current-source gate snapshot](audit/2026-12-02/runtime-archive-order/current-qualification.json)
records actual job states and unchanged main/default refs. The separate
documentation branch preserves all 7,994 compiler, runtime, test and workflow
entries from `4824d11e`, as checked by its
[content-identity record](audit/2026-12-02/runtime-archive-order/documentation-content-identity.json).
Its evidence updates therefore leave the implementation under CI unchanged.

### Historical candidate continuation

The [implementation review](audit/2026-12-02/runtime-archive-order/candidate-4824d11e/implementation-review.json)
checks the complete 33-file delta against main `21d71c8f` and finds no blocking
defect. All 28 source-order controls pass. At that checkpoint, draft #122
changed disjoint paths, but its cross-target C frontend change required new
qualification before delivery. It is not part of this candidate; the later
combined source `4c9ee7a2` is qualified separately.

The [initial CI snapshot](audit/2026-12-02/runtime-archive-order/candidate-4824d11e/initial-ci.json)
recorded passing Linux, numerical and both consumer jobs at `4824d11e`, while
the WASM job had passed the new release-package smoke and was still running
its broad matrix. An apparently active native PR run checked an older merge:
its [actual checkout log](audit/2026-12-02/runtime-archive-order/candidate-4824d11e/predecessor-native-checkout.json)
identifies `032a2a1f`, combining `7dffb798` with `94edd736`, not the current
candidate. Reapplying `ci:compiler` at 17:50:31 UTC requested the missing
current-source host jobs without changing the source under qualification.
That request is not a passing native result.

The retained-byte verifier now accepts a complete explicit source/artifact
identity for later builds while preserving the original default replay.
Revision, artifact digest, byte length, artifact ID and run ID must be supplied
together; partial identities are rejected. The original source-bound audit
and its limitations remain unchanged.

The current-source [Linux package audit](audit/2026-12-02/runtime-archive-order/candidate-4824d11e/native-linux/linux-package-audit.json)
independently verifies downloaded artifact `15635226987`, the exact source
tree, package checksums, license/source notices and all 770 regular files in
its 906-member archive. The separate retained relocation artifact
`15636227915` verifies 32 unique compiler links and 16 output-checked
executions with the original staging directory hidden and restored. These
are checked CI observations, not fresh local executions; that receipt
artifact does not retain the 32 compiled executable files for rehashing.
The audit helper accepts explicit repository, artifact and output paths.

Since the native-label request had not produced a current-source run by
17:55 UTC, #121 was temporarily converted to draft and restored to ready for
review at 17:55:05 UTC to invoke its existing native-job trigger. Its source
remained `4824d11e`, and its final state is ready. This is a second request,
not an observed macOS/Windows pass.

GitHub's [Actions/Webhooks incident](https://www.githubstatus.com/incidents/121bhnw0ptrb)
reported delayed or missing workflow starts and degraded pull-request processing.
The [source and observation record](audit/2026-12-02/runtime-archive-order/candidate-4824d11e/github-incident.json)
keeps that service status separate from this repository's actual job states.
At that checkpoint the compiler remained unchanged while its gates ran; an
absent current-source host result was not replaced by a predecessor pass.

The new [package comparator](audit/2026-12-02/runtime-archive-order/compare-packages.py)
will compare the independently audited candidate and eventual integration
packages. It reconstructs both Git source inventories, requires identical
implementation leaves, checks all manifest file hashes and compares every
delivered file and decoded runtime payload byte for byte. It does not normalize
archives. Its [saved controls](audit/2026-12-02/runtime-archive-order/candidate-4824d11e/comparator-controls/REPLAY.md)
reject both a mislabeled source and a runtime archive whose first two members
have been swapped even after its manifest hashes are updated. The successful
self-comparison is only a check of the verifier; no new two-build or cross-host
repeatability result is claimed before actual independent packages are compared.

### Completed candidate WASM qualification

[Run 46932513879](https://github.com/CrispStrobe/ack/actions/runs/46932513879),
job `143644976952`, completed all 69 actual steps successfully at clean
`4824d11e`. The [saved final status](audit/2026-12-02/runtime-archive-order/candidate-4824d11e/wasm/wasm-job-final-status.json)
includes the release smoke, complete four-host matrix, three-engine
editor/embedding/offline gates and actual EM-library regeneration.

The independent [audit and replay record](audit/2026-12-02/runtime-archive-order/candidate-4824d11e/wasm/README.md)
and [summary](audit/2026-12-02/runtime-archive-order/candidate-4824d11e/wasm/summary.json)
verify artifact `15638330457` and reconstruct all 9,147 source leaves from Git.
They check the full package's 146 entries, 551 decoded payloads and 218
runtime archives, plus 2,396 retained hosted/native executable byte
comparisons, 2,460 regenerated EM members, 34 archives and 2,528 recipes.
Each full-matrix host still records 184 unexecuted cells. This audits retained
CI evidence; it is not another browser run.

The independent full and isolated MIPS builds agree on all 103 common
decoded payloads and 17 common WASM modules. Both now include
`/ack/share/ack/ego/i51.descr` from #119: the candidate's full/MIPS payload
counts are 551/103, compared with predecessor `7dffb798`'s 550/102. This is a
same-job, separate-build comparison, not cross-host or whole-package
reproducibility. The separately retained
[fresh local smoke](audit/2026-12-02/runtime-archive-order/candidate-4824d11e/wasm/package-smoke.json)
passes four CP/M language executions, ten C/8051 emulator executions and two
MINIX68K links using the audited candidate package. MINIX68K remains link-only.

Linux, numerical and both consumer jobs have passed. In
[native run 46936223826](https://github.com/CrispStrobe/ack/actions/runs/46936223826),
[macOS job 143658518974](https://github.com/CrispStrobe/ack/actions/runs/46936223826/job/143658518974)
completed all 11 actual steps at 18:26:42 UTC, while
[Windows job 143658519584](https://github.com/CrispStrobe/ack/actions/runs/46936223826/job/143658519584)
passed at 18:34:17 UTC. Both checkout logs identify merge
`af50756e0d7920d4670487e0462517520c935183`; its complete tree
`31c00ba989fa2047a400f3ed568d51a9216e86bf` equals `4824d11e`'s tree.
The [native audit](audit/2026-12-02/runtime-archive-order/candidate-4824d11e/native-hosts/README.md)
also verifies the downloaded Windows installer's exact source, checksums and
x86-64 PE structure without installing it. The
[final candidate checks](audit/2026-12-02/runtime-archive-order/candidate-4824d11e/final-ci.json)
record all seven applicable jobs successful before integration.

PR #121 merged at `d2da1324bdf929dd35e86f4195ad20beeaf6c145`, preserving
both verified parents and the exact complete candidate tree. The
[integration receipt](audit/2026-12-02/runtime-archive-order/integrated-main-d2da1324/initial-integration.json)
recorded final main qualification and guarded default alignment as open at
that checkpoint.

## Resumed integration audit and real build repeatability

The delayed `d2da1324` main workflow
[46946428844](https://github.com/CrispStrobe/ack/actions/runs/46946428844)
completed all 69 steps. Its independently downloaded artifact and full
source inventory pass the [integrated audit](audit/2026-12-02/runtime-archive-order/integrated-main-d2da1324/wasm/README.md).
The [candidate/main comparison](audit/2026-12-02/runtime-archive-order/integrated-main-d2da1324/candidate-main-comparison/README.md)
then compares two actual separate Linux builds, requiring equality of all
145 non-manifest distribution files, 551 decoded filesystem payloads and
218 complete normalized runtime archives. Every comparison passes. The
comparator does not reorder or normalize archives to obtain that result.

The independently built
[source-addressed release](audit/2026-12-02/runtime-archive-order/integrated-main-d2da1324/brickwright-release/COMPLETED-AUDIT.md)
has the same delivered contents. Its four downloaded workflow files match
the public API asset sizes/digests, and the lightweight tag resolves to the
expected `d2da1324` source. Public asset URLs were not downloaded a second
time. Manifest provenance, native fingerprints and ZIP-byte differences are
retained; these comparisons establish delivered-content repeatability across
these Linux builds, not cross-host or whole-bootstrap reproducibility.

PR #122 has subsequently merged as `4c9ee7a2`, changing the shared C
frontend's local-initializer copy. Documentation PR #123 includes that history
without modifying its implementation. The newer source's native, hosted,
package and publication gates have now passed, as separately tracked in the
[delivery record](WASM-DELIVERY-2026-12-02.md). The complete Intel macOS retry
`46987421479`, job `143844855144`, passed all 14 steps at exact compiler source
`4c9ee7a2`. Its [independent audit](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-retry/audit/retry-audit.json)
verifies all five artifacts and the 17 original command traces. The
[source-inventory reconciliation](audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-retry/audit/source-inventory-reconciliation.json)
independently checks all 9,140 regular files and eight symlink paths/targets,
retaining macOS's observed `0755` link modes separately from the canonical
`0777` Git inventory. The original failed audit is preserved.

Intel macOS alone is qualified: two arm64 attempts never acquired a runner,
and the first Intel job's 30-minute timeout remains recorded. The separate
Windows compiler job passed; its earlier multi-host aggregate remains
failed after the arm64 failures. Each full WASM matrix host still records
408 checked executions and 184 unexecuted cells; the
[DOS86 matrix plan](WASM-DOS-MATRIX-PLAN.md) is the next priority and remains
unimplemented. PR #123 evidence integration and guarded `main`/`default`
alignment completed at observed checkpoint `4d6f67e0`: the reviewed tree was
preserved, and `default` advanced from `4ce1a9b1` without forcing. The
published package retains its exact `4c9ee7a2` source identity, and no earlier
pass is reassigned to the changed frontend.

## Audited predecessor and local replay

The [independent artifact audit](audit/2026-12-02/runtime-archive-order/README.md)
and [machine-readable results](audit/2026-12-02/runtime-archive-order/summary.json)
verify the completed `7dffb798` build. All 33,471 outer ZIP entries pass CRC
checks; the 9,144-file source inventory was independently reconstructed from
Git. The audit checks 204 package entries, 652 decoded filesystem payloads,
4,200 retained matrix artifact references and 2,396 actual hosted/native byte
comparisons, plus 2,460 regenerated EM members, 34 archives and 2,528 recipes.
Expected execution results are verified against retained receipts; this is
not a new browser run, and 184 cells per full-matrix host remain unexecuted.

The independently built full and isolated MIPS packages have identical bytes
for all 102 common payloads, including ten runtime archives, and all 17
common WASM modules. This comparison uses separate native build directories
within one Linux job; cross-host and whole-package reproducibility remain open.

The existing release smoke was also executed locally against that audited
package using the pinned emulator. Its
[source-bound receipt](audit/2026-12-02/runtime-archive-order/local-package-smoke.json)
and [output](audit/2026-12-02/runtime-archive-order/package-smoke.log) record four
successful CP/M language executions, two MINIX68K links and ten 8051 emulator
executions. These new local observations still use compiler `7dffb798`; they
remain separate from the candidate's completed checks recorded above.

For current delivery and historical audits, see the
[delivery record](WASM-DELIVERY-2026-12-02.md). The separate 8051 implementation
remains with its existing owner. Mobile/webviews, physical hardware and
whole-distribution cross-host reproducibility remain separate work.
