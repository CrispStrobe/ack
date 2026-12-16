# CFF installed Linux SDK replay

The [receipt](em-cff-installed-sdk.json) binds the original full-push Linux
SDK to reviewed head `58095793a2a3d509ef2c5ce62856271aee976450`, tree
`7ccc7d10409f4d266a79a97a4eada37df435f236`, and
[C/C++ CI run 49211953805](https://github.com/CrispStrobe/ack/actions/runs/49211953805).
Its Linux job `151393482235` passed all 126 steps. The fresh installed replay
passed 816 CFF cases using the downloaded SDK's six installed tools; no ACK
component was rebuilt. The receipt also checks all 928 installed entries,
the original relocation results, and the 104-tool ELF dependency inventory.

## Original inputs

The [compressed reports](em-cff-installed-sdk-reports.json.gz) preserve the
original service metadata, manifest, relocation reports, complete installed
file inventory, hosted and fresh installed CFF reports, extraction hashes,
and independent verification summaries. Check the compressed and
uncompressed SHA-256 values against `retainedReports` in the receipt before
using this material. The [source inventory](em-cff-source-tree-inventory.json.gz)
records all 11,054 source entries; its digest is recorded in the receipt.

Download the following **original ZIP bytes** through the authenticated
GitHub Actions endpoint `GET /repos/CrispStrobe/ack/actions/artifacts/{id}/zip`,
following its download redirect. Keep the filenames shown in a fresh work
directory outside the source checkout. Their exact ZIP sizes and SHA-256
values are in `artifactDownloads` in the receipt and in the original
`github.artifacts` metadata inside the compressed reports.

| Work-directory filename | Original artifact ID | ZIP bytes |
|---|---:|---:|
| `sdk.zip` | `16716989944` | 24,302,655 |
| `package-check.zip` | `16717917960` | 24,300 |
| `em64-ci.zip` | `16718160302` | 19,355,504 |

The original API metadata recorded expiration on 14 March 2027. Availability
must be checked when replaying; a locally recreated ZIP will not have the
original archive digest. The SDK tarball itself is 24,370,193 bytes with
SHA-256 `e32a9929bd4455c9996dcdcba9792211565f5a87a4ff8fb69231d4cddc0fe378`.
The tarball is an input to this replay, not embedded in the compressed
audit reports.

The verifier expects `github-metadata.json` with this structure:

```json
{
  "workflow": "original workflow-run object",
  "jobs": ["original job objects, including step results"],
  "artifacts": {
    "sdk": "original SDK artifact object",
    "package-check": "original package-check artifact object",
    "em64-ci": "original em64 artifact object"
  }
}
```

The strings above describe objects, not literal values to use. Restore the
complete original metadata from the retained report's `github` object.
It includes the run, exact head, trigger, job outcomes, artifact IDs,
original ZIP digests and sizes. Fresh API responses can independently
confirm the current service state; keep that observation separate from
the original snapshot.

## Fresh execution with the downloaded SDK

Set `audit_dir` to this document's directory in a later evidence checkout,
`source_dir` to a separate clean checkout of reviewed head `58095793a`, and
`work_dir` to the fresh external directory containing the three downloads.
The reviewed implementation predates this audit, so placing the later
receipt or verifier inside `source_dir` would dirty the source identity.
Use Linux x86-64 with Python 3, Git, `readelf`, and the runtime libraries
required by the SDK manifest. The verifier runs the installed driver and
CFF tools; its original 104-tool loader result is checked from the hosted
receipt, rather than claimed as a new local all-tools loader run.

Restore the metadata and then invoke the verifier:

```sh
python3 - "$audit_dir" "$work_dir" <<'PY'
import gzip, hashlib, json, sys
from pathlib import Path
audit, work = map(Path, sys.argv[1:])
receipt = json.loads((audit / 'em-cff-installed-sdk.json').read_bytes())
payload = (audit / receipt['retainedReports']['filename']).read_bytes()
assert hashlib.sha256(payload).hexdigest() == receipt['retainedReports']['sha256']
decoded = gzip.decompress(payload)
assert hashlib.sha256(decoded).hexdigest() == receipt['retainedReports']['uncompressedSha256']
reports = json.loads(decoded)
(work / 'github-metadata.json').write_text(json.dumps(reports['github'], indent=2) + '\n')
PY
python3 "$audit_dir/verify-em-cff-installed-sdk.py" \
  --source-root "$source_dir" --work "$work_dir" \
  --native-verifier "$audit_dir/verify-em-cff-native.py"
```

The verifier checks the clean source tree and canonical source inventory,
all three original ZIP digests, the native package manifest and checksum
file, embedded source identity, every installed entry, original relocation
logs, and actual ELF dependency requirements. It then runs CFF in
`installed-replay/`, verifies the result with the independent native helper,
and compares the hosted and fresh installed fixture dictionaries, exact
oracles, runtime contracts and observations. Diagnostic comparison replaces
only the recorded interpreter path and fixture-directory prefix.

For the additional comparisons recorded in this audit, extract only
`em-float-convert/qualification.json` from each original native artifact:

| Relative report path under `work_dir` | Native artifact ID | Report SHA-256 |
|---|---:|---|
| `native-long32/qualification.json` | `16717801285` | `f4e93402f46504eb56f086ee4cf7e4766e6cec4c66874311790d94f57219e23b` |
| `native-long64/qualification.json` | `16717616448` | `db594db1ea5248832d180e9b5d3e5217295c76274a821aabfdbab526c3dea36d` |

Use the [native audit](em-cff-native.json) and its original artifact
metadata to verify those ZIP identities. Pass both report paths to the
same SDK-verifier command:

```sh
  --native-report "$work_dir/native-long32/qualification.json" \
  --native-report "$work_dir/native-long64/qualification.json"
```

These arguments extend the command above; they are not standalone shell
commands. The comparison excludes the 66 predecessor-optimizer fixtures
and checks that all 816 current fixtures, runtime contracts, oracle records
and literal anchors agree. Native ABI and original-artifact qualification
remain the responsibility of the separate native verifier.

## Rechecking retained material

On success, the SDK verifier removes the original transient ZIPs. It keeps
`sdk/`, `package-check/`, the selected `em64-ci/em-float-convert/` subtree,
and each `*-extraction.json` record in the working directory. The records
bind every selected extracted file to its SHA-256 and retain original ZIP
size/digest and omission lists. The full em64 archive's 158 unrelated core
members were omitted; the selected CFF subtree contained no raw cores.

A repeat against that **same retained working directory** checks every
retained extracted file against the recorded extraction inventory. It
reuses the already completed `installed-replay/qualification.json` and
process receipt, rechecks its source/tool identities and observations, and
reruns the independent semantic verifier. It does not rerun the CFF
programs when that report already exists. Use a fresh work directory and
the original downloads for a new runtime execution.

The committed receipt, compressed reports and source inventory alone allow
inspection of the original run metadata, source and artifact identities,
reported outcomes, and dictionary comparisons. Retained fixture triples
from the local/native evidence can additionally support independent
oracle, byte-hash and runtime-contract checks. Those files do **not**
contain the SDK binary archive and are not by themselves a fresh SDK
execution. After deleting original ZIPs, retained-only verification cannot
rehash those original ZIP bytes or re-observe the historical GitHub run.
It also does not establish a new native ABI/browser run, package signature,
foreign-host or hardware execution, or SDK version-tag publication.
