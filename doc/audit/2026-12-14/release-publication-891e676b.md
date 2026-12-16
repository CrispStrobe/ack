# rc1 candidate including PE32 and the full EM conversions

The fixed candidate is `891e676b8a97a133aae49a0d0fa030cb2c0bb7a4`, tree
`06c3fa36e86f3a44ef155035c48090ca208c4cd8`, on branch
`ci/release-rehearsal-rc1-891e676b`. It defines `ACK_VERSION` as
`0.1.0-rc.1` and includes all six increments after the historical
`31da8062` rehearsal: PE32 conversion #359, CUI #361, CIU #363,
CIF/CUF #365, CFF #368 and CFI/CFU #371. The two candidate changes
refresh README and release notes; production code and workflows are
unchanged from its parent `ded5cee1`.

PR [#373](https://github.com/CrispStrobe/ack/pull/373) merged at
`463584f69fd4968b98b8cd28145237533884e1f1`, with exactly this complete tree.
The [integration record](release-candidate-891e676b.json) binds its parents,
all six included increments and the full source gate before the merge.
Keep its branch and both historical rehearsal branches fixed. The original
CFI/CFU public-artifact audit retains its own implementation source and
workflow identity; it is separate from this complete SDK rehearsal.

The original CFI/CFU public audit and fresh Linux/Node evidence were then
integrated in [#374](https://github.com/CrispStrobe/ack/pull/374) at
`6688b49491da44efa14bd4b30f59312436aa77af`. That documentation/evidence merge
does not move the fixed compiler candidate or qualify a different source tree.

## Qualification

The selected [full push C/C++ CI](https://github.com/CrispStrobe/ack/actions/runs/49237808517)
passed all 126 Linux steps before integration. The actual release Linux SDK
passes [4,440 conversion checks, 74 PE32 cases and 126 fresh C compilations
and executions](linux-sdk-891e676b-replay.md). All 928 installed entries and
actual tool hashes match the package before and after the replay; no SDK
binary was rebuilt.

The [fresh release Wasm Node replay](rc1-891e676b-node/README.md) passes
2,910 EM22/44 executions, 1,506 explicit unexecuted EM24 refusals, 25 controls
and 1,569 independently checked core-bearing fixture results. It uses
Node v24.24.0 and the original release package, with source, package and
qualification-tool identities checked before and after execution. The
retained bundle labels its core-free report derivatives and preserves the
original report identities. These are Node-only observations; no fresh
Chromium, Firefox or WebKit qualification is inferred.

A separate [read-only evidence review](release-runtime-891e676b-review.json)
checked the retained native and Node bundles, original packages, complete
source/tool identities and result contracts without repeating execution.
All three documentation/reproduction clarifications from that review are
resolved; omitted raw core bodies retain the stated verification limit.

The [complete package rehearsal](https://github.com/CrispStrobe/ack/actions/runs/49237808513)
is **blocked after three terminal attempts**. Its first attempt completed with all other native packages,
all three target jobs, Wasm and staging successful. Apple Silicon was cancelled
without an assigned runner or executed steps. The first staged artifact
contains 16 payloads and explicitly records the missing arm64 package;
it is retained as partial evidence, not a complete SDK set.

The [partial-stage binding receipt](rc1-891e676b-packages/reports/partial-stage-replay-binding.json)
verifies all 16 payload checksums and directly compares eight staged Linux
and Wasm files with the original packages used in the fresh runtime replays.
All eight are byte-identical. Rendered notes match the frozen source plus
the stager's prescribed missing-arm64 notice. The [compact evidence manifest](rc1-891e676b-packages/reports/partial-evidence-file-set.json)
binds original staged artifact `16730772349`, its ZIP/extraction inventory,
the preserved checksum/notes/missing files and the helpers used. This does
not establish complete SDK qualification or replace a final-stage comparison.
The external-EM pair establishes byte identity only, not additional fresh
Node execution.

The [public job annotations](release-891e676b-arm64-ui-observation.json)
report repeated failure to acquire a hosted runner, an internal server error
and macOS arm64 capacity constraints. This is a transcribed UI observation,
separate from the original API snapshots. GitHub initially refused a retry
while the workflow was active, as the [earlier response](release-891e676b-arm64-early-retry.json)
records. After the first attempt completed, the [single-job retry request](release-891e676b-arm64-retry-request.json)
was accepted. Attempt 2 also ended with an unassigned arm64 cancellation.
Its [separately observed UI annotations](release-891e676b-arm64-retry-ui-observation.json)
report the same runner-capacity/service failure with their own correlation ID.
Attempt 3 was also cancelled at the Apple Silicon job before a runner was
assigned. It then staged a third partial archive, artifact `16861613783`.
The audit verified its original ZIP digest and all 16 listed payload hashes.
All 18 extracted members match attempt 1 by size and SHA-256, including the
eight files already bound to the Linux and Wasm replay. The macOS arm64
compiler archive, manifest and checksum sidecar are still missing.
[Third partial-stage audit](../2026-12-15/rc1-attempt3-partial-stage.json).

The [blocked closeout](rc1-891e676b-packages/reports/blocked-closeout.json)
preserves both complete attempt records, all 26 original job objects, all
13 canonical latest objects and the eight successful executions carried
forward by GitHub with new effective IDs. Those are reused executions,
not eight fresh attempt-2 runs. Failed latest records remain in the evidence.
Both partial staging jobs succeeded. Artifact `16732261024` has a distinct
outer ZIP digest, while all 18 extracted files are byte-identical to original
artifact `16730772349`. The original 12-record artifact array retains both
same-named records. Each stage has 16 payloads and the arm64 omission.

The actual arm64 result and complete final staging remain required. No
complete-package qualification is claimed. The package and original-download
verifiers under `doc/audit/2026-12-13` remain unchanged and were not invoked
against fabricated or filtered final inputs.

Previous implementation observations keep their original identities. The
126 C frontend observations above are new compilations and executions with
the release SDK, using independently verified historical fixture inputs.

## Remaining complete-package gates

These commands document the existing gates; the current evidence does not
meet their prerequisites. All three attempts failed, arm64 is absent, only 16 of
19 payloads are staged, and the original download verifier rejects the
legitimate duplicate upstream staged names produced by the retry.

After hosted arm64 capacity recovers, preserve the fixed source and complete
that platform and final staging. [PR #377](https://github.com/CrispStrobe/ack/pull/377)
now supplies [qualified retry-aware verification](../../SDK-ARTIFACT-PROVENANCE.md)
that retains the complete original artifact/job/attempt records and selects
exact IDs with original producing jobs and upload steps. Prepare its additional
selection/history inputs before running the commands below. A new clean
rehearsal at this same source is also possible and needs its actual new bytes.
Do not silently remove, rename or rewrite original API objects to make the
historical verifier accept the retry. Its unchanged package checks remain
the required acceptance floor.

Use the seven original ZIPs, exact extracted trees, original workflow/job
records and original GitHub artifact array described in the historical
[download procedure](../2026-12-13/release-publication-31da8062.md).
Use a new work directory so an old `linux-sdk` extraction cannot be reused.
Run ordinary Python without optimization; the semantic verifier uses
assertions. The selected candidate must be reachable from `origin/main`.

```sh
python3 scripts/verify-sdk-artifact-downloads.py \
  --work /path/to/891e676b-rehearsal \
  --revision 891e676b8a97a133aae49a0d0fa030cb2c0bb7a4 \
  --run-id QUALIFIED_REHEARSAL_RUN_ID

python3 doc/audit/2026-12-13/verify-sdk-rehearsal.py \
  --repo /path/to/ack --work /path/to/891e676b-rehearsal \
  --revision 891e676b8a97a133aae49a0d0fa030cb2c0bb7a4 \
  --basename release-rehearsal-891e676b-complete \
  --publication-blocker "Version tag pending until complete package audit passes."
```

## Version-tag publication

The later `asize` correction [#376](https://github.com/CrispStrobe/ack/pull/376)
is on main and is absent from this frozen candidate. Keep this branch and
its original receipts fixed. A versioned SDK intended to include that fix
needs a new explicitly selected candidate and qualification of its packages.

Maintainer authorization is already present. The authenticated `gh` session
has repository push access, and the unused tag check was repeated. Complete
Apple Silicon package qualification and final staging remain the release gates.

After qualification, an authenticated tag-capable interface must first
verify that `v0.1.0-rc.1` is unused and create it at this exact candidate.
Do not move an existing version tag. The version-tag workflow rebuilds
packages under tag-based filenames; rehearsal hashes do not qualify
those newly built bytes. Require the tag workflow's source, Linux,
Windows and target jobs, then download and verify all published assets,
the complete `SHA256SUMS`, manifests, source/version records and actual
Linux runtime. Attach passing optional assets and list any missing ones.

## Scope limits

Packages and the installer remain unsigned. A Windows installer identity
check and the native Windows target programs do not establish installation,
relocation or uninstall of the Windows SDK. Mac execution belongs to its
original native CI hosts. Any missing local `libconfig.so.9` is recorded
separately from CI's positive loader check. The package rehearsal does not
repeat the full exact64 Node/three-browser qualification; source-bound
implementation evidence and freshly built release assets remain distinct.
