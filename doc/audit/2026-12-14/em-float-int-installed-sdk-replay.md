# CFI/CFU installed Linux SDK audit and replay

The original full-push Linux SDK passed package identity, relocation and runtime
checks, followed by a fresh 1,191-case CFI/CFU replay and 126 fresh C frontend
compilations/executions using its actual installed tools. The audit source is
`5438a910a1ca77b0804aff93deb82351a95cc7e6`, tree
`0b593fd567e4838c912b55fb74fe3bb1d698533d`. Its 11,085-file canonical source
inventory has SHA-256
`4aadb5bae52691a97d5da90e771ce40d42c32ef83e1cb7c83973fdc933fb9a03`.

The [original SDK receipt](em-float-int-installed-sdk.json) and
[retained verification/frontend receipt](em-float-int-installed-sdk-retained.json)
describe different operations. The former records validation of the downloaded
package and actual execution. The latter rechecks the saved evidence, fixture
bytes, exact contracts and provenance without executing compiler tools.

## Original artifacts and completed workflow

[C/C++ CI run 49227376835](https://github.com/CrispStrobe/ack/actions/runs/49227376835)
was a successful `push` run for the source above. Its `build-linux` job
`151442909111` completed all 126 steps successfully. Original GitHub workflow,
job and artifact responses are retained unchanged in the archive and compressed
report collection; these are the responses observed during the original audit.

| Original artifact | ID | ZIP bytes | ZIP SHA-256 |
| --- | ---: | ---: | --- |
| Linux SDK | 16724911394 | 24,304,058 | `1db98b201e9e976c2d0ccd83a372a462f0ba64524401d574069be34fe7f97baa` |
| Package qualification | 16724406722 | 24,346 | `b74b114fd9b3af3abf1ee9697dde713b954e03dc3aa841fbd16ceacc64ea56f1` |
| Native EM64 evidence | 16724396578 | 25,650,363 | `7409aff65ce93d82cc0a045ca60c5cc3dc06066366cdee1cb98816c81db421bc` |

The packaged file
`ack-5438a910a1ca77b0804aff93deb82351a95cc7e6-linux-x86_64.tar.gz`
is 24,370,700 bytes with SHA-256
`23a1ed21e30750fb7912a0bf8d727473e239ba2e32f54f1a3c7927ed52cc9c42`.
Its manifest SHA-256 is
`8cb308bde498d5cef84a0e2cf9064cc986dd8aee6c83ec17928a22b332683e10`.
The original audit compared all 928 installed entries, including modes and
symlinks, with that package. Their inventory digest is
`3029c0e2bc24843e1a36c3ea906dbaa800d8db22aa5470636f27cd0608aae3a7`.

The original runtime receipt covers 104 SDK tools, a highest required glibc
symbol of `GLIBC_2.34`, and the hosted loader check. The original relocation
qualification hid/restored the build staging directory, linked 32 programs and
checked output from 16 executions. CP/M and DOS cases were link-only. Those
original relocation/loader executions were not repeated during retention.

## Fresh execution scopes

The installed CFI/CFU replay used the original extracted SDK without rebuilding
it. Both the original hosted report and fresh installed report have 1,191
candidate checks, 1,191 runtime contracts and 4,361 fixture files. All source,
encoded and linked-image hashes match; all oracle, anchor and expected-contract
objects match. Outcomes match after replacing only recorded interpreter and
fixture directory paths in diagnostics. The independent verifier checks 133
oracle profiles, 18,693 rows, 52 anchors, 516 numeric fatal-core observations,
507 stack-size contracts, 45 FRA warnings, 72 floating-shadow warnings and 27
FRA trap-register contracts. This installed replay has no predecessor runs.

The fresh frontend receipt covers EM22, EM24 and EM44 at `-O0` and `-O1`:

| Controls | Fresh compilations/executions | Expected result |
| --- | ---: | --- |
| Ordinary C89 signed/unsigned casts | 96 | Exit 0 |
| Deliberately wrong expected byte | 6 | Exit 41 |
| C plus explicit mask-clearing EM helper | 24 | Exit 0; mask checked before cast |

The casts use volatile binary32/binary64 values and ordinary `int`, `long`,
`unsigned int` and `unsigned long`. Default C type sizes remain unchanged; this
does not establish C `long long` support. Ordinary ACK C startup sets ignore
mask 1336, which includes conversion error 1024. The 24 separate helper controls
clear that mask and verify zero with `LIM` before signed boundary casts. The
ordinary results therefore remain distinct from the explicit unmasked evidence.

All 126 fresh images match the original component-control images. Retained
verification additionally compares all 627 source/intermediate/image files and
126 diagnostic files with those originals. Matching `.k`/`.m` bytes preserve
the originally decoded CFI/CFU instruction and width observations. The fresh
runner validates eight actual SDK tool hashes against `SOURCE.json` before and
after execution. Its interpreter hash is
`56138185c44c9d05b1b020f4d5e6451b88f227c2d75d3b237fffa01f63445133`;
this is the packaged interpreter, distinct from the local sanitized component.

The exact fresh frontend report is archive member `frontend/qualification.json`,
SHA-256 `dc3c26b504c50f15fb63eb83ee10b4714636ad834212b1c9a0e70471bb73048c`.
The standalone [retained receipt](em-float-int-installed-sdk-retained.json)
binds that member, the archive, the source and the original package audit.

## Retained files and limits

[The SDK manifest](em-float-int-installed-sdk-manifest.json) inventories the
publishable files and shared dependencies. The
[report collection](em-float-int-installed-sdk-reports.json.gz) preserves the
original metadata, installation inventory, package manifest, relocation logs,
hosted and fresh installed reports, and original independent verification.
[The source inventory](em-float-int-source-tree-inventory.json.gz) retains all
11,085 source file identities.

[The safe archive](em-float-int-installed-sdk-retained.tar.xz) retains 821 files:
exact original metadata/extraction receipts, package identity files, 53
relocation logs, exact hosted and fresh installed reports/logs, and all 754
fresh frontend files including its report. Its internal manifest records each
original path, byte length and SHA-256. It also maps all 4,361 shared CFI/CFU
fixture bodies to [the local archive](em-float-int-local.tar.xz); packaging
compared each body byte for byte with both the original hosted extraction and
fresh installed output. That avoids storing another identical fixture set.

The original GitHub ZIPs were deleted after successful validation. The SDK
tarball and installed binaries are not duplicated here. Retained verification
cannot newly establish their actual bytes or load them; reacquire the original
artifact for that operation. The original EM64 extraction records names of
158 omitted `int.core` members from other suites, without individual core
hashes. The CFI/CFU reports retain numeric trap/register observations; their
raw core bodies and individual core hashes are unavailable. No raw core body
is retained in either audit archive.

The original ordinary component-control receipt referenced an initial component
build receipt whose body was overwritten during the exact clean-source rebuild.
[The local replay document](em-float-int-local-replay.md) preserves this limit,
the identical interpreter hash, the one comment-only source difference and the
initial diagnostic-oracle correction. None of those historical results is
rewritten as a clean SDK execution. The separate fresh SDK frontend report
binds the actual installed package and completed fresh executions.

## Recheck saved evidence without execution

Place all SDK files, shared local archive, local verifier and native verifier
from the manifest in one audit directory. Use Python 3; no compiler or SDK
installation is needed. This command reads the archives in memory and prints a
new verification receipt; use an output path outside the source checkout.

```sh
ack_audit=/path/to/ack/doc/audit/2026-12-14
ack_verify_out=$(mktemp -d)
python3 -B "$ack_audit/verify-em-float-int-installed-sdk-retained.py" \
  --audit-dir "$ack_audit" \
  --archive "$ack_audit/em-float-int-installed-sdk-retained.tar.xz" \
  --local-archive "$ack_audit/em-float-int-local.tar.xz" \
  --native-verifier "$ack_audit/verify-em-float-int-native.py" \
  --local-verifier "$ack_audit/verify-em-float-int-local.py" \
  > "$ack_verify_out/retained-verification.json"
```

The independent semantic verifier operates on exact retained fixture bytes; it
does not import the regression generator. The frontend verifier rechecks the
original exact numeric expectations, decoded instructions and predecessor
observations, then binds every fresh output to its original input and expected
status. This is a new validation of saved evidence, not a new execution result.

## Replay the original SDK audit with original downloads

Use a clean detached checkout of the exact source revision above. A later
documentation commit is not the original source inventory. Set `ack_source` to
that checkout, `ack_audit` to this retained audit directory, and `ack_work` to a
new directory outside the source checkout. Obtain the three original ZIPs by
their artifact IDs using an authorized GitHub client, naming them `sdk.zip`,
`package-check.zip` and `em64-ci.zip` in `ack_work`. Verify the ZIP lengths and
hashes against the table above. Extract only `metadata/github-metadata.json`
from the validated safe archive and copy it to `ack_work/github-metadata.json`;
it is the original API response used by this historical audit.

```sh
python3 -B "$ack_audit/verify-em-float-int-installed-sdk.py" \
  --source-root "$ack_source" \
  --work "$ack_work" \
  --native-verifier "$ack_audit/verify-em-float-int-native.py"
```

This command extracts/verifies the original SDK, checks installed bytes/modes
and runtime requirements, runs its driver version command, and executes the
CFI/CFU regression if `installed-replay/qualification.json` does not already
exist. Use a new work directory for a fresh replay. It generates receipts in
that work directory and deletes the input ZIPs after success. It does not
rebuild ACK. Optional `--native-report` arguments compare the separately
retained native reports; omitting them does not repeat those comparisons.

## Fresh C frontend replay using retained local inputs

Use the actual installed SDK at `ack_work/installed/ack` after the original
package audit, or another verified extraction of the same original tarball.
Select a new output directory outside both source and SDK. The following
extracts only local frontend evidence, retaining its original filenames and
receipt bodies, and then performs fresh compilation/execution:

```sh
ack_frontend_work=$(mktemp -d)
python3 - "$ack_audit/em-float-int-local.tar.xz" "$ack_frontend_work/inputs" <<'PY'
import sys, tarfile
from pathlib import Path
destination = Path(sys.argv[2])
destination.mkdir()
with tarfile.open(sys.argv[1], 'r:xz') as archive:
    members = [member for member in archive if member.name.startswith('frontend/')]
    archive.extractall(destination, members=members, filter='data')
PY
python3 -B "$ack_audit/replay-installed-float-int-frontend.py" \
  --sdk "$ack_work/installed/ack" \
  --inputs "$ack_frontend_work/inputs/frontend" \
  --output "$ack_frontend_work/results"
```

The configurable runner uses the retained original C/helper sources and compile
arguments with the supplied SDK. It requires the exact source revision/tree in
the package, verifies installed tool bytes, compares every new linked image
with the original and writes a new `qualification.json` with actual commands,
statuses and hashes. The output directory must not already exist. The older
component scripts retain their historical absolute constants and are not the
entry points for this installed SDK replay.

Native 32/64-bit host qualification, public Node/browser execution, hardware
execution and release/version-tag publication remain separate scopes. The
retention operation itself performed no additional compiler or runtime tests.
