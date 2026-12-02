# Prepared integrated-main Windows package audit

**Prepared only. The parameterized helper replay, wrong-source rejection control,
and integrated-main artifact audit have not run.** The local executor became
unavailable before it could start the requested replay. The successfully
completed candidate audit remains independently recorded at documentation
checkpoint `7c649fc2295bd18022264750cc9c7078c37d3450`.

At 2026-12-02 18:46:11 UTC, GitHub's commit-filtered workflow-run API returned no
runs for integrated main `d2da1324bdf929dd35e86f4195ad20beeaf6c145`. No CI trigger
or branch/reference mutation was issued during this preparation. Main macOS
is expected to be skipped by the ordinary-push policy; its actual skip has not
yet been observed. The earlier successful native job qualifies the identical
complete source tree, as recorded in `source-identity.json`.

## Source and artifact identity

The helper was reconstructed from the successful local creation patch and
the subsequent explicit x86-64 PE assertion patch. It must be replayed before
being relied on as an integrated-main verification result.

The expected artifact is
`ack-release-windows-d2da1324bdf929dd35e86f4195ad20beeaf6c145`, produced by
`.github/workflows/release.yml` on the main push. Record its actual release run
and Windows job IDs when they appear, and verify the checkout from the job log.
Save the exact artifact API object as `windows-artifact-metadata.json` and the
downloaded ZIP bytes as `windows-artifact.zip`.

```sh
python3 -B verify-windows-package.py \
  --repo /path/to/ack \
  --artifact windows-artifact.zip \
  --metadata windows-artifact-metadata.json \
  --output integrated-main-result \
  --expected-head d2da1324bdf929dd35e86f4195ad20beeaf6c145 \
  --expected-checkout d2da1324bdf929dd35e86f4195ad20beeaf6c145 \
  --expected-tree 31c00ba989fa2047a400f3ed568d51a9216e86bf \
  --equivalent-revision 4824d11ee55cde078fabeabac2f33cccf014ff18 \
  --run-id ACTUAL_RELEASE_RUN_ID \
  --job-id ACTUAL_WINDOWS_JOB_ID \
  --artifact-name ack-release-windows-d2da1324bdf929dd35e86f4195ad20beeaf6c145
```

The helper checks the API artifact size and SHA256, exact ZIP membership and
CRCs, the complete checksum file, manifest revision/tree/source URL/commit time,
installer length and digest, and a PE machine value of `0x8664` matching
`windows-x86_64`. It does not build, fetch source, install or execute an
installer, or write to GitHub. Installation and installed Windows behavior
remain outside this audit.

## Pending replay controls

First replay the helper against candidate artifact `15639434860`, supplying
run `46936223826`, Windows job `143658519584`, head
`4824d11ee55cde078fabeabac2f33cccf014ff18`, checkout
`af50756e0d7920d4670487e0462517520c935183`, the same expected tree, and artifact
name `ack-windows-af50756e0d7920d4670487e0462517520c935183`. Keep its outputs
under `candidate-replay/`; this does not produce a new main artifact result.

Then change only the expected workflow head to integrated main while retaining
the candidate artifact metadata. The helper must reject this at
`artifact run/source identity` before writing a passing audit report. Record
the actual positive/negative exit codes and rejection text once execution is
available again. These controls require no new compiler run.

## Job provenance boundary

The helper validates the artifact API object's workflow run and head, but the
supplied `--job-id` is recorded rather than checked against job metadata. Verify
that job's run membership, successful conclusion and actual checkout from
separately retained API/log evidence before attributing execution to it. The
artifact byte/source checks alone do not prove a successful CI job.
