# Retained local DOS86/DOS386 qualification at 51c3e61b

This evidence is bound to clean compiler/harness source
`51c3e61b190763f50ec0fa6d0576d6bb7a2954ef`. The scoped native/Node matrix and
execution-adapter controls pass. **Both local attempts at the separate legacy
Occam DOS suite remain failed**: the first passes 63 of 64 cases and the one
unchanged retry passes 62 of 64. Remote qualification has its own receipts;
this archive does not turn a remote pass into a local pass.

The [source and result summary](summary.json) identifies each observation,
package, native toolchain and limitation. The [retention receipt](retention.json)
and [complete compressed inventory](retained-files.json.gz) account for every
retained file and its original permission mode.

## Archive identity and verification

`retained-evidence.tar.xz` is **5,725,384 bytes**, SHA-256
`adb2526e44d7e77c9309d89730d6618e2155607bebb4c75c4df924b3d6dfee19`.
It contains **3,377 regular files**, representing **38,163,826 original bytes**,
and 427 directory entries. It fits in one transport part;
[archive-parts.json](archive-parts.json) records that part and its identity.

After creating the archive, the retention check reopened it independently and
compared complete membership, every file's actual bytes and SHA-256, every
original file/directory permission mode, and the final transport bytes with
their originals. An independent canonical repack of the reopened archive was
byte-identical to the original compressed archive. Tar ownership and timestamps
are normalized to zero; source
and native executable modes are preserved. Synthetic parent directories use
mode `0755`. No symbolic links occur in the retained archive.

The complete 9,530-entry source inventory is reconstructed from pinned Git and
checked against the original package's source-inventory digest:
`50231e4a93615281f3fd17b208858b439fc3c0d603bdcbf75fe473ed066840f2`.
The 201-file native staging inventory, including modes, matches the original
manifest digest
`833ad2569174a9b4bedafa0e487bdcbf60fb4ecc74fc0db2d932955acf9e8392`.
Those inventories describe the measured revision, not later evidence commits.

The separate [portable replay](../audit/retained-replay/summary.json) passed
after extraction to a new directory. Its independent checks verify package and
native identities, all 104 matrix execution observations, all 16 real adapter
controls, both legacy Occam failures at their original 63/64 and 62/64 counts,
the focused diagnostic replay, and the selected historical comparison bytes.

## Included observations

| Archive path | Result and scope |
| --- | --- |
| `qualification/node/` | Complete 52-cell native/Node matrix: 52 hosted/native byte comparisons and 52 checked executions in each host, comprising 24 DOS86 and 28 DOS386 cells. All 104 execution observations and original guest files are retained. |
| `qualification/controls/` | All 32 protocol groups pass. Seven real DOS86 controls and nine real DOS386 controls pass, including actual protected-mode guest failures, timeout, nonzero installer termination, a zero-exit installer that installs no host, and stale-directory rejection. |
| `qualification/occam-dos-original/` | **Failed, 63/64.** DOS386 `deadlock -O1` times out at the unchanged 25-second bound, with empty guest stdout/stderr and no result file. |
| `qualification/occam-dos-retry/` | **Failed, 62/64.** The single unchanged full retry times out on DOS386 `bounds -O0` and `bounds -O1`; both deadlock cells pass. All source, native staging, dependency and configuration identities match the original attempt. |
| `diagnostic/` | One focused replay of the initially failed deadlock bytes passes in 16.8617 seconds with the same configuration and 25-second bound; original failed files remain unchanged. Exact diagnosis and replay JSON are retained. |
| `diagnostic/baseline/` | Selected independently verified raw DOS386 deadlock files and the original full Occam receipt from historical source `7da0314f`. Its launcher, CWSDPMI, batch and configuration match the current inputs; its executable keeps its separate build identity. |
| `package/ack-wasm.zip` | Matching scoped compiler package: 1,827,916 bytes, SHA-256 `07c70d5755b4274d39d20faf0419e733c97dbf59862eccc4b6c8ed9ea773b02f`; 60 package files and 115 decoded payloads for `msdos86` and `msdos386`. |
| `build/` | Exact build receipt and console log; independently reconstructed source inventory and native staging inventory checked against the original manifest. |
| `native/staging/`, `native/cpm-emu` | Matching native compiler/runtime staging with original modes and the ACK-owned CP/M emulator identified by the package manifest. |
| `dependencies/` | Original provisioning receipt, pinned dependency manifest, CWSDPMI notices and source origin described below. |

The failed executables are byte-identical to separately passed observations.
The observations establish local execution timeouts; they do not establish
their precise cause. The inherited `abort()` path's repeated unsuccessful
`raise(SIGABRT)` calls are a possible explanation based on source inspection,
not a causal timing profile. No runtime code, oracle or timeout was changed,
and neither failed full attempt is replaced by the focused replay.

## Portable retained-byte replay

From a repository checkout containing this evidence and the exact source
commit, use a fresh output directory:

```sh
python3 doc/audit/2026-12-03/dos386-matrix/audit/replay-local-retained.py \
  --evidence-dir doc/audit/2026-12-03/dos386-matrix/local-51c3e61b \
  --repo . \
  --output /tmp/ack-dos386-retained-replay
```

The helper verifies the archive, inventory and complete membership, extracts
the retained files with their modes, invokes the independent DOS artifact
auditor, and checks the focused replay's actual bytes. Original absolute paths
remain verbatim in the receipts as historical data; portable verification does
not require those original paths to exist. The verifier is described in the
[audit instructions](../audit/README.md).

The equivalent direct audit after verified extraction is:

```sh
python3 doc/audit/2026-12-03/dos386-matrix/audit/verify-dos-artifact.py \
  --repo . \
  --revision 51c3e61b190763f50ec0fa6d0576d6bb7a2954ef \
  --local-matrix node=/absolute/extracted/qualification/node \
  --controls /absolute/extracted/qualification/controls \
  --occam-evidence failed=/absolute/extracted/qualification/occam-dos-original \
  --occam-evidence failed=/absolute/extracted/qualification/occam-dos-retry \
  --package /absolute/extracted/package/ack-wasm.zip \
  --build-receipt /absolute/extracted/build/build-receipt.json \
  --staging /absolute/extracted/native/staging \
  --cpm-emulator /absolute/extracted/native/cpm-emu \
  --dependency-receipt /absolute/extracted/dependencies/provisioning.json \
  --output /tmp/ack-dos386-retained-audit
```

These commands verify retained evidence. They do not execute DOS or rebuild
ACK. A fresh execution needs the pinned external dependencies and a matching
clean checkout/package. The raw original commands, input identities and
timeouts are retained for that separate reproduction.

## CWSDPMI test evidence and notices

The raw guest directories retain the exact copied `CWSDPMI.EXE` input bytes.
They are external regression-test evidence, outside compiler/application
packages. `dependencies/cwsdpmi/` contains the unmodified `COPYING.CWS`, GPL
`COPYING`, `CWSDPMI.DOC`, upstream package metadata, version file and the
publisher's complete 91,059-byte `SOURCES.ZIP` (42 source/document files,
without binaries). The notices state their own conditions and are retained
verbatim, including original line endings.

The precise source location is the pinned
[official FreeDOS package](https://www.ibiblio.org/pub/micro/pc-stuff/freedos/files/repositories/1.4/tools/cwsdpmi.zip),
member `SOURCE/CWSDPMI/SOURCES.ZIP`. A fresh HTTP 200 readback of that complete
163,241-byte package matched SHA-256
`6ae65336f780e54dee889b5ac865992cf72738717aff5565ef84ccba3459e141`.
`dependencies/cwsdpmi/origin.json` records that check, every retained original
member identity, the binary identity and the upstream URL verbatim from the
publisher metadata. Source bytes accompany the evidence directly.

Host DOSBox-X, Emscripten SDK and host shared-library binaries are excluded.
Their identities remain in the original receipts and dependency manifest.
This archive adds no browser-side DOS execution, physical-hardware,
mobile/webview, language-wide conformance or cross-host reproducibility claim.
