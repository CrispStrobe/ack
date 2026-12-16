# Installed SDK replay for the revised 6502 writer

This replay checks the downloaded Linux SDK from source
`76f563f8b7bdb3a8272ee7b8e3500b85b54dbb5a`, produced by push run
`49089656811`. It runs the source's `exercise6500` function against the
installed `bin/a65lod`; it does not rebuild the converter or compiler.
The expected result is 57 cases: 18 valid outputs and 39 refusals that
preserve the existing output file.

The helper takes explicit paths and can be copied to another directory.
Python 3.12 or later, Git, an ACK checkout containing the selected commit, and a Linux
x86-64 host capable of running the SDK are required.

## Invocation

Place the GitHub Actions SDK ZIP at `WORK/artifact.zip` and its saved
GitHub metadata at `WORK/github-metadata.json`. Keep the expected source
revision and artifact digest from the retained receipt.

```sh
python3 verify-a65lod-sdk.py \
  --repo /path/to/ack \
  --work /path/to/work \
  --revision 76f563f8b7bdb3a8272ee7b8e3500b85b54dbb5a \
  --run-id 49089656811 \
  --output /path/to/a65lod-installed-sdk-76f563f8.json \
  --expected-cases 57 --expected-valid 18 --expected-refusals 39
```

The helper verifies the ZIP digest, pins the native-package verifier and
image harness to the requested Git revision, verifies the archive and
embedded source identity, and matches the installed converter to the
package's recorded tool hash. Every converter call is retained with the
input digest, arguments, status, stdout, stderr and output digest. Small
outputs are also retained as bytes. The JSON receipt records the exact
helper hash and invocation. A companion `-reports.json.gz` file stores
the original GitHub metadata, package manifest and all observed calls.

To reconstruct the metadata input from that companion report:

```python
import gzip
import json
from pathlib import Path

work = Path('/path/to/work')
raw = json.loads(gzip.decompress(
    Path('/path/to/a65lod-installed-sdk-76f563f8-reports.json.gz').read_bytes()))
(work / 'github-metadata.json').write_text(
    json.dumps(raw['github'], indent=2) + '\n')
```

SDK artifacts may appear before the full push workflow finishes. The
receipt preserves the fetched job state and makes no wider CI acceptance
claim from the converter replay alone. Other host profiles remain covered
by their separate five-host gate. Earlier `f9dd14ae` receipts retain their
original 45-case Linux-only scope and are not overwritten.
