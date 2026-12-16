# Independent DOS86/DOS386 retained-evidence audit

The [original full-artifact audit](full-artifact/summary.json) and
[delivered-package comparison](package-comparison/comparison.json) passed for
clean source `51c3e61b190763f50ec0fa6d0576d6bb7a2954ef`, Actions run
`47036602915`, artifact `15687554174`. The original ZIP is 208,792,630 bytes,
SHA-256 `1d6d1f5463247a6a17c7cfba0b0055e88103fbe64445e989ff91ea1b9560a41d`.
Every full host has 592 successful compiles, 460 passed executions, 132 explicit
not-run cells and no failures. The independent audit checked 364 actual DOS
observations: 168 DOS86 and 196 DOS386, across all seven native/hosted observations.
All 16 real adapter controls and the separate remote 64-case Occam gate passed.
The isolated MIPS audit verified all 28 source-derived cells per native/Node
host and 28 actual byte matches. All 145 package assets, 551 decoded runtime
payloads and 218 normalized archives match the delivered predecessor byte for
byte; source manifests and raw native archive provenance remain distinct.

The [full retained replay](full-retained-replay/summary.json) also passed. It
verified all eight archive parts, 24,476 files, 5,247 directories, 455,835,425 raw
bytes and their permission modes, then repeated the required deep checks from a
fresh extraction. Its [actual read-set](full-retained-replay/required-original-members.json)
contains 10,686 original members totaling 373,240,243 bytes. All were present and
bound to the independently audited original inventory. The original Actions ZIP
and the 61,947,192-byte selected retained archive have separate identities.
The [retention controls](full-retained-replay/controls-summary.json) accepted the
completed replay and rejected a repaired-hash deletion from the full original
inventory and an unavailable required raw EM archive.

The verifier derives the full 592-cell catalog from pinned Git and reads the
original fixture inputs from a Git snapshot. It executes only the unchanged
`cases()` and `fixtures()` constructors, checking their source text and every
input they read against delivered baseline `5c3d21e9`. It does not import the
production DOS result evaluator or production matrix module.

Every selected report must contain all 24 DOS86 and 28 DOS386 cells for the
explicitly requested hosts. Executable bytes, raw hosted Base64 artifacts,
native comparisons, source/package identities, fixture membership, counts,
runner preparations, commands and complete per-cell DOS files are checked.
DOS386 additionally requires the pinned CWSDPMI copy, compiled startup probe,
exact startup batch order, a `READY` marker, an installed 32-bit DPMI host result
and no failure marker. Both routes require actual termination `00 00`, exact
source-derived stdout after CRLF-to-LF only and an existing empty stderr file.

## Replay the retained local evidence

Run from the checkout with a fresh external output directory:

```sh
python3 doc/audit/2026-12-03/dos386-matrix/audit/replay-local-retained.py \
  --evidence-dir doc/audit/2026-12-03/dos386-matrix/local-51c3e61b \
  --repo . --output /tmp/ack-dos386-retained-replay
```

The wrapper verifies every archive part, the reassembled archive, compressed
and decoded inventories, exact file/directory membership, raw bytes and Unix
permission modes. It extracts into the fresh output directory and invokes the
independent package, matrix, real-control and both legacy Occam attempt audits
using only relocated paths. It also checks the focused replay's actual guest
files against the failed original input bytes and authenticates the retained
predecessor comparison files against the Git-pinned prior inventory.

The expected source defaults to the full implementation revision
`51c3e61b190763f50ec0fa6d0576d6bb7a2954ef`; it is checked against retention
metadata. No original local path, SDK, browser or running emulator is required.
The checkout must contain that source revision and the delivered baseline Git
objects. The two failed Occam attempts remain explicit failed observations.

The [observed relocated replay](retained-replay-inventory-binding/summary.json) passed with all
3,377 retained files, 427 directories and 38,163,826 raw bytes verified.
Its [independent audit](retained-replay-inventory-binding/independent-audit-summary.json) passed
all 104 scoped matrix observations and 16 real controls, while preserving the
two Occam qualification failures at 63/64 and 62/64. The focused replay's
actual `86 00` termination result and diagnostic bytes matched the original
failed executable, and nine predecessor comparison files matched the pinned
prior retained inventory. The precise timeout cause remains unproven.
The [earlier replay](retained-replay/summary.json) remains unchanged. The later
replay and final auditor controls use the core verifier after adding the
original full-ZIP inventory binding; the retained local archive bytes are identical.

## Local scoped package and matrix

Supply the exact clean build revision and fresh output directory. In these
examples, `RETAINED` is a freshly extracted evidence directory, with original
receipt bytes unchanged and native staging file modes preserved. Recorded
absolute paths are compared within receipts; actual local inputs are supplied
by these explicit arguments. Multiple
`--local-matrix` arguments support separately retained Node/browser reports;
the hosted engines are explicit to prevent a missing engine from passing.

```sh
python3 doc/audit/2026-12-03/dos386-matrix/audit/verify-dos-artifact.py \
  --repo . --revision QUALIFIED_FULL_SHA \
  --local-matrix node=RETAINED/qualification/node \
  --package RETAINED/package/ack-wasm.zip \
  --build-receipt RETAINED/build/build-receipt.json \
  --staging RETAINED/native/staging \
  --cpm-emulator RETAINED/native/cpm-emu \
  --dependency-receipt RETAINED/dependencies/provisioning.json \
  --controls RETAINED/qualification/controls \
  --output .obj/dos386-local-audit
```

Local mode rehashes the complete actual package and native staging, compares
decoded runtime payloads with normalized native archives, and derives the
complete source inventory from the selected Git revision. It audits both DOS
targets' 52 cells, with no excluded execution cell permitted. It does not
qualify a full 23-target package solely from this scoped matrix.

The optional `--controls` argument deeply checks all 16 real positive/rejection
controls, including the actual startup-failure bytes and absence of guest output.
It also verifies the unchanged successful-directory inventory after the stale
directory refusal. The 32 dependency-free protocol groups retain their test
receipt separately from those real guest observations.

Use `--occam-evidence failed=DIR` or `--occam-evidence passed=DIR` for each
separate retained Occam attempt. The auditor derives all 64 cases' output and
exit expectations from pinned source and checks actual guest files. Each
attempt retains its own `qualificationStatus`; successful verification of a
failed receipt does not promote that attempt. These arguments can be repeated
to preserve an original failure and subsequent unchanged retry separately.

## Full remote artifact

Supply the original Actions artifact ZIP plus the size, digest, artifact ID,
run ID and source revision obtained independently from GitHub metadata:

```sh
python3 doc/audit/2026-12-03/dos386-matrix/audit/verify-dos-artifact.py \
  --repo . --revision QUALIFIED_FULL_SHA \
  --artifact .obj/dos386-full.zip \
  --artifact-sha256 EXPECTED_SHA256 --artifact-bytes EXPECTED_BYTES \
  --artifact-id EXPECTED_ARTIFACT_ID --workflow-run EXPECTED_RUN_ID \
  --output .obj/dos386-full-audit
```

Full mode requires all three complete browser reports: native/Node/Chromium,
native/Firefox and native/WebKit. It derives the successful/excluded totals
from actual complete cell membership and preserves the five remaining excluded
targets. It then runs the established full package, retained artifact and
EM-library regeneration verifier. The only adaptation to that prior verifier
replaces one obsolete explanatory count; its qualification checks remain intact.
The output preserves the exact adapted helper and its original/replacement hashes.
Full mode also deeply audits all 16 real DOS rejection controls and requires
the separate existing 64-case Occam gate to pass from its raw guest files.
It independently hashes every actual original ZIP file and saves
`original-files.json.gz`; the passed summary records that inventory's canonical
entry digest, file count, total bytes and compressed/decoded identities.

After the full artifact audit passes, compare its actual compiler package with
the delivered DOS86 package from `7da0314f`:

```sh
python3 doc/audit/2026-12-03/dos386-matrix/audit/compare-delivered-package.py \
  --repo . --revision QUALIFIED_FULL_SHA \
  --artifact .obj/dos386-full.zip --new-audit .obj/dos386-full-audit \
  --output .obj/dos386-delivered-package-comparison
```

This command requires the completed full execution and package audit receipts,
rehashes the identified new outer artifact, authenticates the predecessor ZIP
from the Git-pinned retained multipart archive, and rehashes and byte-compares
both packages' 145 assets and 551 decoded runtime payloads, including 218
normalized archives. An optional `--previous-package PATH` can reuse an already
extracted predecessor ZIP; its exact bytes still must match the pinned prior
inventory and audit. The old and new source manifests are saved separately.
Raw native archive provenance differences are reported separately from actual
normalized payload comparisons. Any changed asset, payload or functional
manifest field fails this comparison.
The companion also derives the isolated MIPS matrix's complete 28-cell membership
from pinned source, checks native and Node artifacts/raw bytes, and verifies its
source-derived execution receipts and counts.

### Replay selected retained remote files

For the December 3 bundle, start in the [historical replay worktree](../../../README.md)
and use its retained archive directory as `REMOTE_RETENTION`.

```sh
python3 doc/audit/2026-12-03/dos386-matrix/audit/replay-full-retained.py \
  --repo . --revision QUALIFIED_FULL_SHA --evidence-dir REMOTE_RETENTION \
  --output /tmp/ack-dos386-full-retained-replay
```

This mode requires the complete original file inventory and the unchanged
passed original audit, each with a recorded digest. Every selected member must
match its original byte identity, and every original qualification report must
be present. The original passed audit independently binds the full inventory's
canonical digest, count and total bytes, including members omitted from the
selected archive. All files read by the deep DOS, package and EM regeneration checks
are mandatory. That includes all three raw EM rebuild tarballs, full and MIPS
package trees, the legacy package ZIP alias, and every matrix artifact used by
the original auditor.

The original Actions ZIP identity and selected retained archive identity remain
separate. The retained replay does not claim to reconstruct or rehash the absent
original ZIP. It adapts the source-pinned legacy package auditor by replacing
only its unavailable outer-container CRC check with the verified original-member
reader and renaming its member-count field. All package, payload, source, matrix,
EM regeneration and qualification-report checks in that body remain in place.
The adapted body and exact list of original members read are saved with the
replay output. The actual retained compiler package is also compared with the
authenticated delivered predecessor, keeping both source manifests distinct.

After a successful full retained replay, its two added retention guarantees can
be challenged without changing original evidence:

```sh
python3 doc/audit/2026-12-03/dos386-matrix/audit/check-full-retention-controls.py \
  --repo . --evidence-dir REMOTE_RETENTION \
  --passed-replay /tmp/ack-dos386-full-retained-replay \
  --output /tmp/ack-dos386-full-retention-controls
```

The original inventory deletion control repairs both compressed and decoded
hashes. The missing-archive control uses a reader that makes one required EM
input unavailable while preserving every original byte on disk. Both must fail;
the actual complete retained replay is the positive control.

## Auditor rejection controls

Run the controls against an actual passing local report after its independent
audit. These leave original evidence unchanged. Corruptions repair the relevant
file hashes and receipt copies before challenging the verifier:

```sh
python3 doc/audit/2026-12-03/dos386-matrix/audit/check-controls.py \
  --repo . --revision QUALIFIED_FULL_SHA --matrix RETAINED/qualification/node \
  --hosts node --dependency-receipt RETAINED/dependencies/provisioning.json \
  --output .obj/dos386-auditor-controls
```

The positive original must pass. Nonzero DOS86/DOS386 exits, wrong stdout,
absent DPMI proof, a host without 32-bit support, a wrong startup marker, an
omitted cell and a modified CWSDPMI copy must each fail. These are controls of
the independent auditor, separate from the real guest rejection-control suite.

`audit-real-controls.py` and `audit-occam-evidence.py` are also standalone
replay entry points; their `--help` describes the explicit source, directory,
native-matrix and provisioning inputs. No historical failure receipt is edited.

## Limits

These are retained-byte checks, with no new compiler/browser/DOS executions.
Deep guest-file verification covers the two DOS targets. Other target receipts
and the full artifact's package/EM-regeneration checks retain their own scope.
Emulator/shared-library hashes are checked against source-bound provisioning
records; those external binaries are not shipped in the compiler package.
Browser-produced DOS artifacts execute in native DOSBox-X. No browser-side DOS
execution, physical hardware or language-wide conformance is inferred.

## Observed local qualification and audit receipts

The clean implementation revision is
`51c3e61b190763f50ec0fa6d0576d6bb7a2954ef`. The local package and scoped
matrix audit accepted 104 real DOS executions: 24 DOS86 and 28 DOS386 cells
for each of native and Node. All 16 real adapter controls and all nine
independent auditor controls passed. These claims are supported by the exact
JSON receipts below; they do not assert completion of the full browser matrix.

| Receipt | Observed result |
| --- | --- |
| [Combined local audit 3](development-receipts/local-audit-3-package-matrix-controls-original-occam.json) | Package/source inventory, all 104 matrix observations, 16 real controls and original failed Occam attempt independently verified. |
| [Final auditor controls](development-receipts/auditor-controls-inventory-binding.json) | Passing retained evidence accepted; all eight deliberately corrupted variants rejected, including repaired hashes; matches the core with full original-inventory binding. |
| [Earlier auditor controls](development-receipts/auditor-controls-final.json) | Earlier core's successful nine-control receipt preserved before the full original-inventory binding was added. |
| [Real controls](development-receipts/real-controls-audited.json) | Seven DOS86 and nine DOS386 controls checked from actual raw files. |
| [Original Occam attempt audit](development-receipts/occam-original-failure-audited.json) | Audit passed; qualification remains failed at 63/64. |
| [Occam retry audit](development-receipts/occam-retry-failure-audited.json) | Audit passed; qualification remains failed at 62/64. |
| [Earlier scoped audit 2](development-receipts/local-audit-2-scoped-package-matrix.json) | Earlier package/matrix audit passed before the separate control/Occam checks were added. |
| [Initial local audit failure](development-receipts/local-audit-1-failed-input-path.json) | Auditor invocation used a nonexistent dependency receipt path; corrected invocation is retained separately. |
| [Initial Occam auditor failure](development-receipts/occam-audit-1-failed-auditor-parser.json) | Auditor parser did not yet accept source literal byte repetition; corrected parser and audit are retained separately. |
| [Predecessor package authentication](development-receipts/previous-package-authentication-2.json) | Actual delivered package recovered from Git-pinned retained archive and all assets/payloads rehashed; this is preparation for the new remote comparison. |
| [Initial package-authentication helper failure](development-receipts/previous-package-authentication-1-failed-metadata-shape.json) | Compared whole metadata objects with different informational path fields; corrected comparison retains exact byte/digest checks. |
| [Isolated MIPS checker against prior evidence](development-receipts/isolated-mips-prior-retained-check.json) | Source-derived 28-cell membership per native/Node host and actual artifact/byte comparisons passed using the delivered predecessor's retained evidence. |

The development audit errors are auditor/input errors, not additional guest
qualification attempts. All receipts remain unchanged. The two real Occam
qualification failures remain separate failures; no successful audit or focused
replay changes their status. Their precise timeout cause is unproven.

To include both preserved Occam attempts in a relocated local replay, add:

```sh
  --occam-evidence failed=RETAINED/qualification/occam-dos-original \
  --occam-evidence failed=RETAINED/qualification/occam-dos-retry
```

The adjacent retained-evidence directory documents archive identities and the
concrete extraction command. No duplicate package or raw archive is stored here.
