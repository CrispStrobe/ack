# Reproducing the CIU public evidence

**All twelve required public steps passed.** The workflow was still running
when the first successful receipt was captured. The independent audit of the
original ZIP, package and per-engine results was pending at handoff. Preserve
the first receipt and record any later result separately.

The first receipt records the name and SHA-256 of its original raw API archive,
`em64-ciu-corrected-public-gates-reports.json.gz`. That archive became
unavailable after the workspace disconnected. A later GitHub job snapshot in
`em64-ciu-corrected-public-jobs.json` and new GitHub commit records support
review of the twelve outcomes and checkout identity. Their timestamps and
hashes belong to those later reads. They cannot reconstruct the original
API response bytes.

## Historical capture script

`capture-em64-ciu-public-gates.py` is the unchanged capture program, renamed for
publication. It was executed as `capture-public-gates.py` inside
`/tmp/ack-604bb2ca1be0-evidence/public-corrected/`. It resolves its working
directory from its own location and reads sibling inputs. Copying it into
`doc/audit/2026-12-13/` does not make that publication directory its original
working layout.

The table maps the capture program's inputs to the published evidence.

| Original relative input | Published source |
| --- | --- |
| `../reviewed-source.json`, field `requiredPublicSteps` | The twelve names in `em64-ciu-corrected-public-gates.json` |
| `initial-source-binding.json`, fields `reviewedCommit` and `expectedCheckoutCommit` | The corresponding GitHub commit fields in `em64-ciu-corrected-public-checkout.json` |
| `../native-corrected/source-tree-inventory.json.gz` | `em64-ciu-corrected-source-inventory.json.gz` |
| `../ciu-mask-fix/native/qualification.json` | Member `em64-ciu-mask-native.json` in `em64-ciu-mask-reports.tar.xz` |

Run the following code from an ACK checkout containing the published files. It
creates a fresh working directory and leaves historical evidence intact.

```python
import hashlib, json, shutil, tarfile, tempfile
from pathlib import Path

audit_dir = Path('doc/audit/2026-12-13').resolve()
replay_root = Path(tempfile.mkdtemp(prefix='ack-ciu-public-replay-'))
capture_dir = replay_root / 'public-corrected'
capture_dir.mkdir()
gate = json.loads((audit_dir / 'em64-ciu-corrected-public-gates.json').read_bytes())
commits = json.loads((audit_dir / 'em64-ciu-corrected-public-checkout.json').read_bytes())
assert commits['reviewedCommit']['sha'] == gate['source']['reviewedHead']
assert commits['expectedCheckoutCommit']['sha'] == gate['source']['expectedCheckout']
for commit_key in ('reviewedCommit', 'expectedCheckoutCommit'):
    assert commits[commit_key]['commit']['tree']['sha'] == gate['source']['reviewedTree']
(replay_root / 'reviewed-source.json').write_text(json.dumps({
    'requiredPublicSteps': [step['name'] for step in gate['requiredPublicSteps']]}))
(capture_dir / 'initial-source-binding.json').write_text(json.dumps({
    key: commits[key] for key in ('reviewedCommit', 'expectedCheckoutCommit')}))
inventory_dir = replay_root / 'native-corrected'
inventory_dir.mkdir()
shutil.copyfile(audit_dir / 'em64-ciu-corrected-source-inventory.json.gz',
                inventory_dir / 'source-tree-inventory.json.gz')
native_dir = replay_root / 'ciu-mask-fix/native'
native_dir.mkdir(parents=True)
with tarfile.open(audit_dir / 'em64-ciu-mask-reports.tar.xz', 'r:xz') as archive:
    native_bytes = archive.extractfile('em64-ciu-mask-native.json').read()
assert hashlib.sha256(native_bytes).hexdigest() == \
    gate['expectedArtifactContract']['derivedFromReportSha256']
(native_dir / 'qualification.json').write_bytes(native_bytes)
shutil.copyfile(audit_dir / 'capture-em64-ciu-public-gates.py',
                capture_dir / 'capture-public-gates.py')
print(capture_dir / 'capture-public-gates.py')
```

Running that new copy with Python contacts the current GitHub API and records a
new observation. It cannot reproduce the original clock time or revert the
workflow to its earlier state. Its `--final-workflow` option writes separate
final-workflow filenames. The historical receipt lists the step names and
conclusions observed at first success.

## Original artifact verification

The verifier checks the original ZIP and package against GitHub metadata and
the reviewed source inventory. It compares the native CIU fixtures against both
native host profiles and the local fixture report. It also checks each engine's
input hashes, outcomes, per-case ignore masks and five named controls.

The corrected native fixture archive retains full trees beneath
`retained/long32/em64-ciu/` and `retained/long64/em64-ciu/`. Supply the extracted
`retained/` directory to `--native-report-dir`. Use the reconstructed local
`qualification.json` above for `--local-report`. The source inventory and
`initial-source-binding.json` above also supply the verifier's corresponding
arguments. Capture actual metadata at download time. Do not infer an artifact
ID, digest or size from the earlier failed run or the first gate snapshot.

The original ZIP must be downloaded from GitHub by its recorded artifact ID and
checked against the API size and SHA-256 digest. The audit does not extract the
ZIP. It writes selected JSON reports with every `int.core` body replaced by its
byte length and SHA-256. `--delete-archive-after-retention` removes only the
transient ZIP after successful verification and safe retention. The sanitized
bundle preserves exact fixture expectations, runner identities and original
report hashes. Repeating the core body checks requires the original artifact
while GitHub still retains it.

## Executable handoff after upload

Use Python 3.12 or newer and an authenticated GitHub CLI with read access to
Actions artifacts. From the repository root, run the first Python block above,
then continue **in the same Python process** with the following block. This
captures the actual workflow and artifact metadata from GitHub, checks the
reviewed head and expected synthetic checkout, downloads the original ZIP
without unpacking or rewriting it, and invokes the published verifier. It stops
before download if the artifact is absent, ambiguous or expired. The raw ZIP
contains core bodies and should remain private. No signed download URL is
written to the retained evidence.

```python
import subprocess, sys

repo = 'CrispStrobe/ack'
run_id = 49161755702
head = '4160067e1ef91a4ac9ec4321be9442f726d28228'
checkout = 'fb7a5f94f86976a68714fc38e190a2bc10a9cb09'
api = ['gh', 'api']
run_path = f'repos/{repo}/actions/runs/{run_id}'
workflow = json.loads(subprocess.check_output(api + [run_path]))
assert workflow['id'] == run_id and workflow['head_sha'] == head
assert workflow['status'] == 'completed', 'broader workflow still running'
(capture_dir / 'final-run.json').write_text(json.dumps(workflow, indent=2))
subprocess.run([sys.executable, str(capture_dir / 'capture-public-gates.py'),
                '--final-workflow'], check=True)
metadata = json.loads(subprocess.check_output(
    api + [run_path + '/artifacts?per_page=100']))
assert metadata['total_count'] == len(metadata['artifacts']), 'paginate artifact API before continuing'
matches = [item for item in metadata['artifacts']
           if item['name'] == 'ack-wasm-targets-' + checkout
           and item['workflow_run']['id'] == run_id
           and item['workflow_run']['head_sha'] == head]
assert len(matches) == 1 and not matches[0]['expired'], 'no unique available original artifact'
artifact = matches[0]
metadata_path = capture_dir / 'original-artifacts.json'
metadata_path.write_text(json.dumps(metadata, indent=2))
archive_path = capture_dir / 'original-public.zip'
assert shutil.disk_usage(capture_dir).free > artifact['size_in_bytes'] + 64 * 1024**2
with archive_path.open('xb') as output:
    subprocess.run(api + [f"repos/{repo}/actions/artifacts/{artifact['id']}/zip"],
                   stdout=output, check=True)
assert archive_path.stat().st_size == artifact['size_in_bytes']
with archive_path.open('rb') as stream:
    assert 'sha256:' + hashlib.file_digest(stream, 'sha256').hexdigest() == artifact['digest']
with tarfile.open(audit_dir / 'em64-ciu-corrected-native-reports.tar.xz', 'r:xz') as native_archive:
    wanted = ('retained/long32/em64-ciu/', 'retained/long64/em64-ciu/')
    members = [member for member in native_archive if member.name.startswith(wanted)]
    native_archive.extractall(inventory_dir, members=members, filter='data')
verifier = audit_dir / 'verify-em64-ciu-corrected-public.py'
subprocess.run([sys.executable, str(verifier),
    '--archive', str(archive_path), '--artifact-metadata', str(metadata_path),
    '--artifact-id', str(artifact['id']),
    '--source-inventory', str(inventory_dir / 'source-tree-inventory.json.gz'),
    '--checkout-commit-metadata', str(capture_dir / 'initial-source-binding.json'),
    '--native-report-dir', str(inventory_dir / 'retained'),
    '--local-report', str(native_dir / 'qualification.json'),
    '--output', str(capture_dir / 'em64-ciu-corrected-public-artifact.json'),
    '--retained-bundle', str(capture_dir / 'em64-ciu-corrected-public-artifact-reports.json.gz'),
    '--delete-archive-after-retention'], check=True)
print(capture_dir)
```

Review the command's new completion receipt, final workflow conclusion and
sanitized bundle before publication. The expected contract per engine is 681
runtime fixtures, with 448 executed EM22/44 cases and 233 explicit EM24
refusals. Each engine must also pass five named controls. The native expectations imply 234 fatal cores per public engine,
including 18 with mask 1024. These are expected counts until the independent
artifact audit succeeds. The 12 native-only FRA checks are excluded from public
replay. Preserve any failed audit separately. A successful independent audit
is required to claim verified artifact results.
