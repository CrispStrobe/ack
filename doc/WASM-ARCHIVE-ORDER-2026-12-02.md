# Runtime archive ordering and combined WASM qualification — 2 December 2026

[PR #121](https://github.com/CrispStrobe/ack/pull/121) makes runtime archive
source discovery deterministic and repairs duplicate MINIX68K `execn`
providers. This continuation preserves that work, incorporates the latest
main changes and runs its new regressions before integration.

## Reconciled source

| Boundary | Identity and result |
| --- | --- |
| Existing repair | `7dffb7982ff64109c60263814eb150064f5acef4` |
| Main incorporated | `21d71c8f6e3efe2e33ec997646c0b92cebebe0fa` |
| Combined implementation | `4824d11ee55cde078fabeabac2f33cccf014ff18`, tree `31c00ba989fa2047a400f3ed568d51a9216e86bf`; preserves both histories and adds the premerge gates |
| Completed predecessor workflow | [WASM run 46922891549](https://github.com/CrispStrobe/ack/actions/runs/46922891549), bound to `7dffb798` |
| Delivered default | `4ce1a9b19285771b14a86b104b3f97285de3052d`, unchanged by this continuation |
| Current combined qualification | Pending fresh applicable CI and independent artifact verification |

The main-side changes and #121's changes have disjoint paths. Main nevertheless
includes substantive compiler changes, notably #119's C frontend and optimizer
repairs, so the predecessor workflow cannot qualify the combined source.
Earlier merged work includes #115's static frames, #117's runtime matrix,
#118's five-target release execution gate and #120's emulator checkout repair.
Their histories are retained instead of replaying the old branches.

The branch inventory also identified `feat/cem-odd-local-init` at `af6fb08a`,
now preserved in draft [PR #122](https://github.com/CrispStrobe/ack/pull/122). It remains
outside this candidate and unqualified here. The documentation checkpoint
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
native jobs, which ordinary pushes deliberately skip. At this checkpoint,
the new Linux, WASM, numerical and consumer push jobs are queued; no new
label-triggered macOS or Windows job is visible yet. The full hosted/browser matrix,
editor, embedding, offline, EM-library regeneration and applicable
native/consumer gates remain required for the combined source. Its artifacts
need independent verification before integration; the resulting main needs
qualification before a guarded default update. The successful `7dffb798` run
retains its own source boundary.

The saved [current-source gate snapshot](audit/2026-12-02/runtime-archive-order/current-qualification.json)
records actual job states and unchanged main/default refs. The separate
documentation branch preserves all 7,994 compiler, runtime, test and workflow
entries from `4824d11e`, as checked by its
[content-identity record](audit/2026-12-02/runtime-archive-order/documentation-content-identity.json).
Its evidence updates therefore leave the implementation under CI unchanged.

### Current-source continuation

The [implementation review](audit/2026-12-02/runtime-archive-order/candidate-4824d11e/implementation-review.json)
checks the complete 33-file delta against main `21d71c8f` and finds no blocking
defect. All 28 source-order controls pass. Draft #122 changes disjoint paths,
but its cross-target C frontend change would require new qualification if it
were integrated; it is not part of this candidate.

The [initial CI snapshot](audit/2026-12-02/runtime-archive-order/candidate-4824d11e/initial-ci.json)
records passing Linux, numerical and both consumer jobs at `4824d11e`. The
WASM job has passed the new release-package smoke and is still running its
broad matrix. An apparently active native PR run checks an older merge:
its [actual checkout log](audit/2026-12-02/runtime-archive-order/candidate-4824d11e/predecessor-native-checkout.json)
identifies `032a2a1f`, combining `7dffb798` with `94edd736`, not the current
candidate. Reapplying `ci:compiler` at 17:50:31 UTC requests the missing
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

GitHub's [active Actions/Webhooks incident](https://www.githubstatus.com/incidents/121bhnw0ptrb)
reports delayed or missing workflow starts and degraded pull-request processing.
The [source and observation record](audit/2026-12-02/runtime-archive-order/candidate-4824d11e/github-incident.json)
keeps that service status separate from this repository's actual job states.
The current compiler remains unchanged while its running gates finish; an
absent current-source host result is not replaced by a predecessor pass.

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
do not replace the queued qualification of `4824d11e`.

For current delivery and historical audits, see the
[delivery record](WASM-DELIVERY-2026-12-02.md). The separate 8051 implementation
remains with its existing owner. Mobile/webviews, physical hardware and
whole-distribution cross-host reproducibility remain separate work.
