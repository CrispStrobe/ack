# Completed macOS compiler qualification

Native workflow `47175863337`, attempt 2, completed successfully on
3 December 2026 at 20:26:46 UTC / 21:26:46 CET. Mac job `144561867921` passed
all 11 executed steps. Its actual checkout is clean
`d42044089a6b8bebc420cdc2eb4a7f6fe26cf385`, tree
`50332b29b07e97d3fb745a96b21e63cff1894ad8`, with parents
`81627adeed23d4f65bbe4de2fd6b3b76e74d815f` and
`68ea90ee35ea307e9a7d95fd6a3e03864f769403`.

`wide-constants-review.json` verifies 145 frontend cases: 97 accepted and
48 rejected with the required diagnostic. It independently rehashes all
145 source inputs, 290 captured streams and 97 readable EM outputs, verifies
the harness against Git, and preserves 42 stable compiler-file fingerprints.
These are frontend checks; no guest target execution was requested.

`artifact-review.json` verifies the three downloaded artifact digests and
actual payloads. It rehashes the complete 9,682-entry source inventory against
Git (9,674 regular files and eight symlink targets), then checks 90 C source
cells and all 37 comparison records, independently recomputing the 36
artifact-pair comparisons. The tool-stability comparison remains receipt-bound.
It also checks 42 Algol library members, four optimizer paths and
two deliberate binary-output corruptions, and 12 MIPS table-order controls.
All 1,492 original ZIP members remain available in the retained archives.

The reports contain no explicit host architecture, so `/opt/homebrew` and
runner paths are not used to infer Apple Silicon or an additional Intel host
qualification. Compiler executables and staged library archive bytes are not
in these Mac artifacts; their recorded hashes are not claimed independently
rehashed. This compiler-host result does not qualify a native full-runtime
port, fresh installation, package relocation or a release.

## Exact retained archives

`retained-archives.json` records each original ZIP's length and SHA-256, plus
its ordered retained pieces under `artifacts/`. The large archive is split
for transfer; concatenation reconstructs its exact original bytes. The
original GitHub metadata and download digest checks are retained separately.
Reconstruct and verify with:

```sh
python3 - <<'PY'
from pathlib import Path
import hashlib, json
root = Path('.')
manifest = json.loads((root / 'retained-archives.json').read_text())
for archive in manifest['archives']:
    pieces = []
    for part in archive['parts']:
        data = (root / part['path']).read_bytes()
        assert len(data) == part['bytes']
        assert hashlib.sha256(data).hexdigest() == part['sha256']
        pieces.append(data)
    data = b''.join(pieces)
    assert len(data) == archive['bytes']
    assert hashlib.sha256(data).hexdigest() == archive['sha256']
    (root / archive['filename']).write_bytes(data)
PY
python3 verify-macos-completed.py --directory . \
  --repo /absolute/ack-checkout --output artifact-review-rerun.json
python3 verify-native-artifact.py artifact-15769992054.zip \
  artifact-15769992054-metadata.json wide-constants-review-rerun.json \
  --job-id 144561867921 --job-name build-macos \
  --head d42044089a6b8bebc420cdc2eb4a7f6fe26cf385 \
  --tree 50332b29b07e97d3fb745a96b21e63cff1894ad8 \
  --repo /absolute/ack-checkout
```

The supplied repository must contain the recorded checkout object. The
scripts inspect retained bytes and Git objects; they do not execute a Mac
compiler. The newer main #148 and corrected W64 checkpoint `333e3903` require
their own current-source gates; this receipt remains bound to `68ea90ee`.
