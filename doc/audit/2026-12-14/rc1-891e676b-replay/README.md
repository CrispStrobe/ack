# Fresh Linux SDK replay for the conversion release candidate

These helpers are prepared for source
`891e676b8a97a133aae49a0d0fa030cb2c0bb7a4`, complete tree
`06c3fa36e86f3a44ef155035c48090ca208c4cd8`.
Preparing the helpers is not an execution result. They build no compiler,
download nothing and make no CI, tag or publication claim.

## Inputs and invocation

Use the exact clean candidate checkout and the extracted **release rehearsal**
Linux SDK. Keep the original `.tar.gz`, `.manifest.json` and `.sha256` files
together. The caller must independently verify the original GitHub artifact
ZIP and run/source metadata before using these inputs. The package check here
proves identity with the supplied manifest; it does not authenticate that
manifest or check a GitHub workflow.

Use a new output directory outside both the checkout and SDK:

```sh
python3 -B /workspace/scratch/eb75d2912d4a/rc1-replay-tools/replay_linux_sdk.py \
  --repo /workspace/scratch/eb75d2912d4a/ack \
  --sdk /workspace/scratch/eb75d2912d4a/rc1-891e676b/linux-sdk/ack \
  --manifest /workspace/scratch/eb75d2912d4a/rc1-891e676b/linux-package/ack-891e676b8a97a133aae49a0d0fa030cb2c0bb7a4-linux-x86_64.manifest.json \
  --output /tmp/ack-rc1-891e676b-replays
```

The optional `--with-c-frontend` flag recompiles and executes the retained 126
CFI/CFU C controls after the six suites. To run these controls separately,
use the same arguments with `replay_frontend.py` and a different fresh output
directory, for example `/tmp/ack-rc1-891e676b-cfrontend`. The frontend helper
verifies the old input archive, original numeric contracts and source hashes
first, under their original identities, using the unchanged historical
verifier. A new runner records the fresh compilations and executions; no
historical verifier constants are replaced.

The main helper defaults to the candidate revision and tree above. Both can
be passed explicitly with `--revision` and `--tree`, but the expected suite
counts and retained control formats are intentionally fixed to this scoped
increment. A later source needs a review of those expectations. The standalone
frontend entry point uses the main helper's fixed candidate defaults.

## Checked scope

Before execution, the helper binds the clean working files to the complete
Git tree, checks manifest and embedded `SOURCE.json` identities and commit
time, verifies the archive/checksum pair, and compares every installed file,
mode, directory and symlink with the archive. It requires the expected 928
installed files/links and fingerprints all relevant actual SDK tools. The
same source and entire installation are checked again after the replay.

| Existing suite | Checks/images | Runtime contracts | Independent verification |
| --- | ---: | ---: | --- |
| `scripts/test-apelod.py` | 74 checks | n/a | Existing Python PE byte/layout oracle, including `/dev/full`; installed mode only |
| `em64-cui.py` | 804 | 792 | New independent decoding of 1,347 recorded source/result byte rows and signed-limit flags; generic file/header/result binding |
| `em64-ciu.py` | 693 | 681 | Unchanged corrected CIU report/oracle/file verifier |
| `em64-integer-float.py` | 936 | 936 | Unchanged independent rational/IEEE validator, `baseline=False` |
| `em-float-convert.py` | 816 | 816 | Unchanged independent CFF validator, `baseline=False` |
| `em-float-int.py` | 1,191 | 1,191 | Unchanged independent CFI/CFU validator, `baseline=False` |

All three native models and the plain/`em_opt`/`em_opt2` routes remain in the
existing suites. No predecessor interpreter or optimizer is supplied. CUI
and CIU include 12 native FRA controls each outside their public runtime-case
sets. These replays do not establish browser execution or a native host-width
matrix.

An optional repeated `--reference SUITE=/path/to/qualification.json` compares
the new semantic fixtures, exact source/compact/image hashes, numeric oracles,
runtime contracts and normalized observations with a previous report. The
helper retains the previous report hash and source identity without
reassigning that earlier evidence to the candidate. CFF's old-optimizer
fixtures and all predecessor result rows are excluded from this comparison;
current candidate fixtures must still agree exactly. Obtain and verify those
historical reports separately. The independent numeric validators run even
when no reference is supplied.

## Outputs and failures

`replay.json` records package/source/tool identities, start/end timestamps,
commands, completed-suite counts, independent-verifier hashes and any error.
Each command has its own JSON receipt and exact binary stdout/stderr logs.
The original suite reports and fixtures are preserved without rewriting.
Source and installation inventories are compressed separately. Optional fresh
C results are in `c-frontend/qualification.json`; clearly named `historical-*`
reports keep the original input provenance alongside them.

The helper stops after the first failed command or verification. It preserves
the partial results and original stdout/stderr. Native host core dumps are
disabled. Any leftover interpreter `int.core` created in this output directory
is hashed and removed, with its omission recorded; this includes the older
CUI harness, which does not clean up that file itself. These are counts of
leftover files removed, **not** counts of all cores generated during a suite.
No raw interpreter core bodies are suitable for publication. Preserve this
helper and its optional frontend companion with the resulting evidence.

The local host may lack `libconfig.so.9`. These direct converter/compact
optimizer suites and C `-O0`/`-O1` controls do not qualify the EGO loader or
`-O2` and higher. Original relocated-package/runtime receipts retain their own
separate qualification. The fresh helper does not inherit them as local runs.

## Preparation verification

The main helper's syntax, help and read-only identity preflight passed against
the actual candidate source and extracted release package. That preflight
checked 11,117 source files with canonical SHA-256
`f809a1b0eb4ade610bb0e5efb5f06285996cb15edcf853f7e8647391c2e5729e`, and
928 installed entries with inventory SHA-256
`5ebad6155c4efab2853bdf48d90147287ab3a6569ba1a40639dd6dc1a2935504`.
The original tar is 24,371,236 bytes with SHA-256
`b66d82ffdebc6d11320f85d3e09ea53e0aa230435ca2d37fae1d8aaa745d8ad5`.
These are identity checks; the fresh run's own reports determine its result.
