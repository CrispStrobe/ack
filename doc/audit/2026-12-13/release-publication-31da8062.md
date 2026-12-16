# Corrected rc1 source at 31da8062

The completed rehearsal source is `31da8062daf7d07aa9103a64e17cd454a1e29b34`, tree
`a3f08e80ffbb4338e3264e9857b6d23274a2ac5b`, on fixed branch
`ci/release-rehearsal-rc1-31da8062`. It defines `ACK_VERSION` as `0.1.0-rc.1`.
It includes signed remainder #352, ELF32 converter bounds #353 and AVR
conversion #355, plus the Intel macOS dependency repair and updated release
notes in [#357](https://github.com/CrispStrobe/ack/pull/357).

That PR merged at `70bb48319eb8c0c7491e8eb5d2adab25c71d2dc2`, with exactly
the candidate tree. The candidate is now an ancestor of `main`.

The historical `a10a6085` branch and receipts remain unchanged. Its complete
audit qualifies those original bytes; the following evidence belongs to the
corrected source.

## Later PE32 correction

[#359](https://github.com/CrispStrobe/ack/pull/359) subsequently corrects
PE32 conversion, including layout overflow, section offsets, preserved
destinations and hosted standard streams. The
[PE32 integration record](apelod-integration.json) qualifies that later
source through its full push build, five host profiles, actual Linux SDK
and native Windows execution. These results do not replace a complete
native/Wasm package rehearsal.

The [current R-1 plan](../../../PLAN.md#executable-tasks) now calls for a new
immutable candidate containing that correction and updated release notes.
Complete and audit its package rehearsal before selecting the next version
tag. Preserve this branch and all original `31da8062` receipts as historical
evidence; its archives do not contain #359.

## Qualification

- [Exact-source full push C/C++ CI](https://github.com/CrispStrobe/ack/actions/runs/49128190319): all 124 Linux steps passed.
- [Corrected rehearsal](https://github.com/CrispStrobe/ack/actions/runs/49128376124): all native packages, Wasm, target jobs and staging passed.
- [Complete downloaded audit](release-rehearsal-31da8062-complete.json): all 19 payload checksums, four native packages, both Wasm inventories, source-rendered notes, 48 original relocated executions and all three target receipts passed. No optional package is missing.
- [Original download provenance](release-artifact-downloads-31da8062.json.gz): seven original API artifact records, ZIP digests and 1,850 exact extracted files verified against the selected workflow/source identities.
- [Integration record](release-candidate-31da8062.json): source, full push gate, exact merge tree, unchanged rehearsal refs and original dependency failures retained with [raw reports](release-candidate-31da8062-reports.json.gz).
- [Fresh Linux SDK replay](linux-sdk-31da8062.json): original GitHub ZIP identities and digests, package manifest, all 928 installed entries, 144 ELF32 cases, 48 AVR cases and 336 signed remainder checks/images passed.
- [Raw Linux replay reports](linux-sdk-31da8062-reports.json.gz): retain the original CI's 32 links, 16 relocated executions and positive 104-tool runtime check, alongside the fresh local observations.

The new [download verifier](verify-sdk-artifact-downloads.py) precedes the
existing [package verifier](verify-sdk-rehearsal.py). It binds the original
GitHub API artifact IDs, names, run/source identities, sizes and digests to the
actual ZIP bytes. It rejects unsafe members and compares every extracted file
and directory with its ZIP. It also binds the selected full push CI and the
rehearsal workflow/job metadata to their respective source and run IDs.
It trusts the supplied API records; acquire them directly from GitHub and
retain the originals alongside the reports.

To replay the completed audit, the work directory must contain:

- The original `staged`, `linux-check`, `arm64-check`, `x86_64-check` and
  `targets-{linux,macos,windows}` ZIPs and their extracted directories.
- `github-artifacts-original.json`: the unmodified GitHub artifact array.
- Four `*-artifact.json` package/check records and `target-artifacts.json`:
  the seven normalized records. Each records `id`, local `name`, exact
  `upstreamName`, `bytes`, `sha256`, full `revision`, local `stem` and
  `workflowRunId`.
- `github-metadata.json`: the completed rehearsal workflow, its flat job
  list including `run_id`, and exactly those seven normalized artifact records.
- `source-ci.json`: a one-element JSON array containing the selected
  successful full push C/C++ workflow record.
- `source-ci-original.json`: `schemaVersion: 1`, the identical original
  `workflow` record, and its original flat `jobs` list including `run_id`.

Use a fresh work directory for native SDK extraction. Run both verifiers:

```sh
python3 doc/audit/2026-12-13/verify-sdk-artifact-downloads.py \
  --work /path/to/downloaded-rehearsal \
  --revision 31da8062daf7d07aa9103a64e17cd454a1e29b34 \
  --run-id 49128376124

python3 doc/audit/2026-12-13/verify-sdk-rehearsal.py \
  --repo /path/to/ack --work /path/to/downloaded-rehearsal \
  --revision 31da8062daf7d07aa9103a64e17cd454a1e29b34 \
  --basename release-rehearsal-31da8062-complete \
  --publication-blocker "No authenticated tag-capable interface is available; maintainer authorization is already present."
```

The package verifier also requires the selected source to be reachable from
`origin/main`. Rehearsal hashes qualify the named files and source only.
Later documentation commits do not replace the frozen compiler source.

## Publication

Maintainer authorization was already given. This work session can publish
branches and merge pull requests through the GitHub connector, but no tag
creation action is exposed. Git's noninteractive push preflight has no
credentials, and the earlier fallback browser was signed out. No SDK version
tag or release has been created. Package qualification for this frozen source
is complete; current R-1 requires a new candidate containing #359. Publication
needs a tag-capable authenticated interface; it does not need another
maintainer approval of the already authorized work.

Follow the current R-1 candidate-selection and rehearsal requirements first.
Once the new candidate is qualified, verify that `v0.1.0-rc.1` is still unused
and create it at that exact qualified revision through the authenticated
interface. Keep both older rehearsal branches fixed.
Do not move an existing version tag. The tag workflow rebuilds all packages
under tag-based filenames; it does not promote the rehearsal archives.

Require the tag workflow's source, Linux, Windows and target gates, then
download its published assets and verify the full `SHA256SUMS`, manifests,
embedded source/version records, Linux runtime requirements and smoke
execution. Rehearsal digests do not qualify those newly built bytes. Attach
passing optional assets, list any missing ones in the release body and
retain the new native qualification receipts.

## Scope limits

Packages remain unsigned. Windows installer byte identity and the separate
13-program target suite do not establish an installed, relocated Windows SDK
inventory. Mac executions occur on their original native CI hosts.

The local audit host lacks `libconfig.so.9`; its installed runtime checker
correctly reports the ten affected EGO tools. The original source-bound
Linux CI receipts retain the positive 104-tool loader result. The fresh
converter and signed-remainder replays do not require that library. The
remainder replay did not supply a predecessor interpreter, so the earlier
nine predecessor refusal comparisons are outside its 336-check count.
