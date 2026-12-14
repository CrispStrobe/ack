# Repeating the CFF native audit

The [native receipt](em-cff-native.json) qualifies the original
[long32/long64 run 49211987110](https://github.com/CrispStrobe/ack/actions/runs/49211987110).
Reviewed head `58095793a2a3d509ef2c5ce62856271aee976450` and synthetic
checkout `228d70af2ee8cc24499c3f3de49a5ab047d9ecf2` have tree
`7ccc7d10409f4d266a79a97a4eada37df435f236`.

Each profile passes 927 checks: 816 current runtime cases, 45 predecessor
interpreter observations and 66 predecessor-optimizer observations. The
verifier checks 3,252 fixture files per profile, including the original
encoded inputs to optimized routes, and independently validates all 7,332
oracle rows. The retained ABI probes include source and executable hashes,
compiler flags, ELF class and observed host `long` width.

## Audit the original ZIPs

Use Python 3 and an ACK checkout containing both source revisions above.
Set `audit` to this document's directory, and `work` to a fresh external
directory. Download the original Actions artifacts through
`GET /repos/CrispStrobe/ack/actions/artifacts/{id}/zip`:

| Filename in `work` | Artifact ID | Original bytes | SHA-256 |
| --- | ---: | ---: | --- |
| `32.zip` | 16717801285 | 20,740,406 | `f3783552bf8314a0ea00dc082402902addd146fd38e63579bb73d002b0cb3231` |
| `64.zip` | 16717616448 | 20,739,300 | `2726b2650774bdb9af7784f6031c6b0c2af5b4074926359e6d402f7584a2301f` |

Restore the original `metadata.json` from the
[safe bundle](em-cff-native.tar.xz). Its SHA-256 is
`59dce7ff7726ca8d464d72e36e88cd0f499afaa6fc324793cecb5c9b2eeeac4c`
and its size is 497,452 bytes. The metadata contains the original workflow,
complete job/step objects, artifact objects, reviewed head and CI checkout.
After verifying the bundle checksum, extract only the metadata:

```sh
tar -xJf "$audit/em-cff-native.tar.xz" -C "$work" metadata.json
python3 -B "$audit/verify-em-cff-native.py" "$work" \
  --output "$work/repeated-native-audit.json" \
  --retain "$work/selected-original-members"
```

The retain destination must not already exist. Run the command from the
repository root so its Git queries resolve the original commits. It verifies
the original ZIP digests, source inventory, job outcomes, ABI probes, fixture
bytes, numeric/warning contracts and predecessor controls. It also compares
all current fixture, oracle and runtime-contract dictionaries between the
two native profiles. No compiler build or native test execution is performed
by this audit.

## Verify the retained bundle

The [retention manifest](em-cff-native-manifest.json) binds the top-level
receipt, bundle and verifier. Its `metadata.json`, `verifier-controls.json`
and `native-full-push-comparison.json` entries refer to companion files
inside the bundle. The latter two record 18 rejected audit controls and
the successful comparison with the full-push Linux CFF report.

The archive also contains per-profile member manifests and all selected
original files. The following read-only example verifies those member
hashes and repeats the independent semantic checks without extracting
or executing the ABI-probe binaries:

```sh
python3 - "$audit" <<'PY'
import gzip, hashlib, json, runpy, sys, tarfile
from pathlib import Path
audit = Path(sys.argv[1])
helper = runpy.run_path(str(audit / 'verify-em-cff-native.py'))
receipt = json.loads((audit / 'em-cff-native.json').read_bytes())
with tarfile.open(audit / 'em-cff-native.tar.xz') as archive:
    files = {m.name: archive.extractfile(m).read()
             for m in archive.getmembers() if m.isfile()}
reports = []
for bits in ('32', '64'):
    profile = receipt['profiles'][bits]
    manifest = files[bits + '-members.json.gz']
    assert hashlib.sha256(manifest).hexdigest() == profile['retainedManifestSha256']
    for item in json.loads(gzip.decompress(manifest)):
        data = files[bits + '/' + item['path']]
        assert len(data) == item['bytes']
        assert hashlib.sha256(data).hexdigest() == item['sha256']
    prefix = bits + '/em-float-convert/'
    report = json.loads(files[prefix + 'qualification.json'])
    summary = helper['verify_report'](report, lambda n: files[prefix + n], baseline=True)
    for key, value in json.loads(json.dumps(summary)).items():
        assert profile[key] == value, key
    reports.append(report)
for key, value in helper['compare_reports'](reports).items():
    assert receipt[key] == value, key
print('Retained CFF native evidence verified')
PY
```

Check the top-level bundle and verifier hashes against the retention manifest
before this retained-only command. It rechecks saved files and reported
observations, not the omitted original ZIP bytes or a new native execution.
Native raw core bodies are absent by design; the audit checks numeric
register observations in the reports. The public artifact audit separately
checks its original returned core bytes. Installed SDK execution likewise
has its [own receipt and reproduction procedure](em-cff-installed-sdk-replay.md).
