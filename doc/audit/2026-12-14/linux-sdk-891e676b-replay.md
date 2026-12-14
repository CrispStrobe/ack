# Fresh release Linux SDK replay at 891e676b

The actual Linux SDK from [release rehearsal 49237808513](https://github.com/CrispStrobe/ack/actions/runs/49237808513)
passed **4,440 conversion checks, 74 PE32 cases, and 126 fresh C compilations
and executions**. The SDK binaries were downloaded, not rebuilt locally.
The [increment receipt](linux-sdk-891e676b-increments.json),
[frontend receipt](linux-sdk-891e676b-frontend.json) and
[package identity](linux-sdk-891e676b-package.json) retain separate scopes.

| Identity | Value |
| --- | --- |
| Source revision | `891e676b8a97a133aae49a0d0fa030cb2c0bb7a4` |
| Complete source tree | `06c3fa36e86f3a44ef155035c48090ca208c4cd8` |
| Source inventory | 11,117 files; `f809a1b0eb4ade610bb0e5efb5f06285996cb15edcf853f7e8647391c2e5729e` |
| Original Linux artifact | `16727213918`, 24,304,279 bytes |
| Original ZIP SHA-256 | `68d1389a6e2b826e66a7f6cfe8dab2122a4dba3920cdbd3ad11022aaa86c4733` |
| Release tarball SHA-256 | `b66d82ffdebc6d11320f85d3e09ea53e0aa230435ca2d37fae1d8aaa745d8ad5` |
| Manifest SHA-256 | `a63087eebbd3cb5488c1f325b08b427b414b884a542be6ace4625c8c9cb4fed8` |
| Installed inventory | 928 files/links; `5ebad6155c4efab2853bdf48d90147287ab3a6569ba1a40639dd6dc1a2935504` |

Both helpers verify the clean source and complete installed package before
and after execution. They compare files, modes, directories and symlinks
with the actual archive, and bind tool hashes to the embedded `SOURCE.json`.
Every command retains its arguments, selected environment, timestamps,
return status and exact output files.

## Executed increments

| Increment | Fresh checks | Execution scope |
| --- | ---: | --- |
| PE32 converter #359 | 74 | Actual installed `apelod`, including failed buffered stdout |
| Unsigned-to-signed CUI #361 | 804 | EM22/24/44, plain assembly and both compact optimizers |
| Signed-to-unsigned CIU #363 | 693 | Same native models and optimizer routes |
| CIF/CUF #365 | 936 | Same native models and optimizer routes |
| CFF #368 | 816 | Same native models and optimizer routes |
| CFI/CFU #371 | 1,191 | Same native models and optimizer routes |

The five conversion suites retain 4,440 images and 4,416 public runtime
contracts; 24 CUI/CIU function-result diagnostics are native-only fixtures.
No predecessor interpreter or optimizer was supplied. CUI's 1,347 oracle
rows receive independent input/result byte and signed-limit checks. CIU,
CIF/CUF, CFF and CFI/CFU use the unchanged independent semantic verifiers
from their original audit records. PE32 uses the regression's independent
Python byte/layout expectations.

The separate C frontend run covers EM22/24/44 at `-O0` and `-O1`:
96 ordinary checks, six intentionally wrong-byte controls returning 41,
and 24 C/EM helper cases that clear and check the conversion mask before
the cast. All 126 new linked images match the independently verified
historical fixtures. Their source/numeric contracts retain implementation
identity `5438a910`; the new commands and SDK results have identity
`891e676b`. Historical predecessor observations were not re-executed.
These ordinary C89 types do not qualify default C `long long` admission.

## Replay from the original release package

Use a clean checkout of the exact candidate and a separately verified
extraction of its release tarball. Keep output directories outside both
source and SDK; each command requires a new output directory.

```sh
ack_source=/path/to/clean-891e676b-checkout
ack_sdk=/path/to/extracted/ack
ack_manifest=/path/to/ack-891e676b8a97a133aae49a0d0fa030cb2c0bb7a4-linux-x86_64.manifest.json
ack_helpers=/path/to/current-ack/doc/audit/2026-12-14/rc1-891e676b-replay

python3 -B "$ack_helpers/replay_linux_sdk.py" \
  --repo "$ack_source" --sdk "$ack_sdk" --manifest "$ack_manifest" \
  --output /path/to/new-increment-results
python3 -B "$ack_helpers/replay_frontend.py" \
  --repo "$ack_source" --sdk "$ack_sdk" --manifest "$ack_manifest" \
  --output /path/to/new-frontend-results
```

The manifest and its named tarball must be in the same directory. The
frontend helper reads source-bound inputs from the candidate's existing
`em-float-int-local.tar.xz`; it does not override historical verifier
constants or reuse previous execution results.

## Retention and limits

The [safe replay archive](release-linux-891e676b-replays.tar.xz) retains
17,856 exact output/helper files plus its manifest. Its size is 1,868,508
bytes, SHA-256
`cd092fc9745ddb0f56eebb3162518d0e27cb66f95438aabd6b5d39a1e5e58b41`.
The [retention receipt](release-linux-891e676b-replays.json) binds every
member's length and hash to the freshly executed outputs. The bundle
preserves reports, generated fixture bytes, command logs, source and
installation inventories, and the original helper versions.

Raw core bodies are absent. Existing regressions retain numerical trap
observations; the wrapper also hashes and removes any leftover `int.core`.
Its one leftover-core omission is not a count of every core produced by
the regressions. The archive excludes the SDK binaries and package tarball.
Rechecking member hashes establishes retained integrity; fresh execution
requires the original verified package and exact source checkout above.

These results qualify the selected Linux release bytes. Original hosted
relocation/runtime receipts, Mac and Windows execution, and public
Node/browser evidence have their own records. No local full-EGO loader
qualification, version tag or publication is claimed by these helpers.
