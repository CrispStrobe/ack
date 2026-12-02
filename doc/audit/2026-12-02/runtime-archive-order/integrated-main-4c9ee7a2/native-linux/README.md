# Linux package and retained relocation audit: 4c9ee7a2

**Passed.** The downloaded package and relocation receipts identify exact source
`4c9ee7a2d19df66f12568a034bdc3f3c14e91806`, tree
`e27db8a8af3c55047fb039f924e5cc19737e8903`. This includes the subsequently merged
C local-initializer change; the candidate's older results are not relabeled.

[Run 46960853643](https://github.com/CrispStrobe/ack/actions/runs/46960853643),
[Linux job 143748137460](https://github.com/CrispStrobe/ack/actions/runs/46960853643/job/143748137460),
completed all 72 actual steps successfully at 20:23:25 UTC on 2 December 2026.
Raw [run](workflow-run.json), [job](workflow-jobs.json), and
[artifact](artifact-metadata.json) API responses are retained. The separate
[provenance check](job-provenance.json) verifies their source/run/name/digest
relationships; the byte verifier alone does not establish a successful job.

## Checked bytes and observations

| Scope | Result |
| --- | --- |
| Linux artifact | `15649177032`; 17,675,024 bytes; SHA-256 `45247c7cc10cef233ca8742356773c77312824046207eb882bb867e078394926` |
| Relocation receipts artifact | `15649796328`; 18,450 bytes; SHA-256 `4323d7e71147965cb4c06bbb7421aed62d80abdee6d9b4ce416cf4c810679d6d` |
| Package wrapper | Exactly three regular ZIP entries, unique names, all CRCs and both required checksum entries verified |
| Native archive | 906 tar members, all 770 regular files hashed; executable driver mode, exact-source license and source notices verified |
| Relocated installation | Complete 770-entry installation digest agrees with the retained qualification receipt |
| Fixed fixture receipts | 32 distinct compiler links across C/Pascal/Modula-2/BASIC, four targets and default/`-O6`; 16 Linux i386/m68k expected-output executions, 16 explicit DOS/CP/M link-only cases |
| Stage isolation | Receipt records original staging hidden and restored; bounded command receipts and four Git-pinned fixture hashes checked |

The [audit](linux-package-audit.json), [manifest](linux-package-manifest.json),
[compressed inventory](linux-package-members.json.gz), and
[relocation summary](linux-relocation-summary.json) retain the exact identities.
The original [small receipt ZIP](ack-package-check-4c9ee7a2.zip) is retained byte
for byte, including all 48 checked command receipts. The 17.7 MB compiler archive
is not duplicated here.

## Repaired verifier and controls

The prepared predecessor helper accepted an empty checksum file, a missing
manifest checksum, a duplicate checksum entry, and an additional unexpected
outer ZIP member. Its external API digest and nested archive checks still bound
the supplied bytes, but it did not establish the advertised checksum/membership
completeness. The current [helper](verify-linux-package.py) explicitly requires
exact wrapper membership, regular files, both unique checksum entries and the
source manifest's schema, repository, URL, version and commit time.

The [six-group control replay](verifier-controls.json) checks the real unchanged
candidate, all four false acceptances and wrong-source rejection. The inherited
helper accepts all four deliberately altered inputs; the repaired helper rejects
them and accepts the unchanged candidate. Synthetic outer sizes and hashes are
recomputed so that the test reaches the intended inner check. Those inputs are
checker controls, not additional workflow artifacts or compiler runs.
The [candidate replay](candidate-replay-audit.json) retains its own source and
[freshly fetched artifact metadata](candidate-artifacts.json).

From an ACK checkout, using the downloaded ZIP filenames in
[artifact-identity.json](artifact-identity.json):

```sh
python3 -B doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-linux/verify-linux-package.py \
  --repo . --artifacts /path/to/downloads \
  --identity doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-linux/artifact-identity.json \
  --output /path/to/replayed-main-audit
```

The controls additionally require the candidate artifact ZIPs named in the
predecessor's `candidate-replay-identity.json`:

```sh
python3 -B doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-linux/check-verifier-controls.py \
  --repo . --artifacts /path/to/candidate-downloads --output /path/to/controls.json
```

## Limits

This verifies retained CI execution observations; it does not rerun the
compiler or emulators. The relocation artifact does not retain its 32 compiled
executables, so their recorded binary hashes cannot be independently rehashed.
Two job-log download attempts returned `Transport closed`; the generic fetch
endpoint does not permit job-log retrieval. Actual checkout-log inspection is
therefore not claimed. Independently fetched run/job head SHAs, package and
receipt source identities, Git tree and commit time agree. Ordinary-push macOS
and Windows jobs were intentionally skipped; their required qualification is
tracked separately.
