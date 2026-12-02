# Completed original-main WASM audit

The original main-push [run 46960853697](https://github.com/CrispStrobe/ack/actions/runs/46960853697),
[job 143748137870](https://github.com/CrispStrobe/ack/actions/runs/46960853697/job/143748137870),
completed all **69 actual steps successfully** at exact source
`4c9ee7a2d19df66f12568a034bdc3f3c14e91806`. Its independently downloaded artifact
passes the full retained-byte verifier, source-derived matrix membership,
controlled supplemental membership checks, and direct comparison with the
separately audited published release package.

This records the original `4c9ee7a2` workflow. The separately audited
[documentation-source run at `2f2f75c6`](../../implementation-equivalent-2f2f75c6/README.md)
retains its own source and artifact identity.

## Source and artifact identity

| Item | Verified identity |
| --- | --- |
| Source revision | `4c9ee7a2d19df66f12568a034bdc3f3c14e91806` |
| Complete Git tree | `e27db8a8af3c55047fb039f924e5cc19737e8903` |
| Independently reconstructed source inventory | 9,148 leaves; SHA-256 `1bc60c269ef3cad9f8eb7508af450d0ed7270e028ddb377a0da440235b6f180c` |
| [Actions artifact 15659160158](https://github.com/CrispStrobe/ack/actions/runs/46960853697/artifacts/15659160158) | 195,957,982 bytes; SHA-256 `18266504fe1decb81f700dc85b6e091ff7254762972f9d35aa914ca79b78f772` |
| Full package ZIP | 13,682,859 bytes; SHA-256 `fb216ce791677c5e55ee0dcff14310fc81d1b768afe34e89fd6f56127cfa316e` |
| Full manifest | 208,290 bytes; SHA-256 `12699f2aef39beb34900d60b82ab6b24d5a3ccc2c0455967408959fe2dd3db97` |
| Isolated MIPS ZIP | 1,714,989 bytes; SHA-256 `ff7b5f48a0855fc4fa2761c7fc10896a0e76a477c86fa2df24bb326073405095` |

`workflow-run.json`, `workflow-jobs.json`, `artifact-metadata.json` and
`artifact-download.json` retain independent API and downloaded-byte identities.
The final workflow is the original main push, attempt 1, using
`.github/workflows/wasm.yml`; the raw job identifies the same full source SHA
and the `ubuntu-24.04` runner label. The clean package source inventory was
reconstructed from pinned Git blobs. Both full and MIPS manifests use the
same exclusion set and agree with that reconstruction. No separate checkout
observation from a full job-log download is claimed.

## Verified package and matrix evidence

[The full audit](summary.json) checks all 33,472 outer ZIP entries for CRCs and
uniqueness. The full inner package contains 146 entries, 61 WASM modules,
551 decoded filesystem payloads and 218 complete canonical runtime archives.
The isolated MIPS package contains 58 entries, 17 WASM modules, 103 payloads
and ten archives.

[Supplemental membership](supplemental-membership.json) requires unique flat
regular-file entries in both inner ZIPs, exact manifest and filesystem
membership, unique inventory rows, and matching declared bytes and hashes.
It compares the entire nonempty isolated-MIPS subset with the full package:
all 103 payloads, 17 WASM modules and ten complete archives match. An empty
intersection or a reported byte difference cannot pass this check.

[Source-derived matrix membership](matrix-membership.json) independently
reconstructs the advertised targets, language/profile combinations, fixture
bytes, expected output literals and optimization cells from pinned source.
It confirms **23 maintained targets, 148 language/target pairs, 26 fixture
definitions and 592 cells per full matrix**. The full verifier additionally
rehashes 4,200 retained executable references and directly compares 2,396
native/hosted executable pairs. These are reference and comparison counts;
repeated native observations are retained in the browser-specific reports.

| Matrix group | Cells compiled | Native byte matches | Checked executions | Explicitly not run |
| --- | ---: | ---: | ---: | ---: |
| Full Node | 592 | 592 | 408 | 184 |
| Full Chromium | 592 | 592 | 408 | 184 |
| Full Firefox | 592 | 592 | 408 | 184 |
| Full WebKit | 592 | 592 | 408 | 184 |
| Isolated MIPS Node | 28 | 28 | 28 | 0 |

Each full browser report also retains its native 592-cell oracle, with 408
checked executions and 184 explicitly unexecuted cells. The isolated MIPS
report covers **native and Node only**: 28 compiled cells and 28 checked
executions on each, with 28 native/Node byte comparisons. It does not add an
isolated MIPS browser matrix. The focused local-initializer replay in the
parent directory is separate from these matrix counts.

For EM library regeneration, all **2,460 original/regenerated member payloads**
match. All **34** original/regenerated/staged/packaged archive sets match after
the established metadata normalization, including exact member names, order,
payloads and zero padding. All **2,528** recipes appear in both scheduled and
executed logs. Raw metadata changed in all 34 rebuilt archives; those changes
remain visible. This regeneration count is distinct from the 218 delivered
archives checked elsewhere in the package audit.

The top-level scan covers 91 other qualification reports: 63 have explicit
passed statuses, 22 have passed booleans, and eight have neither status form.
The two passed-status forms overlap in some reports. This scan does not
deeply replay every runtime or helper case.

## Comparison with the published release

[The actual package comparison](release-package-comparison.json) uses the
separately verified package from release run `46961761423`, artifact
`15652061496`, at the same source `4c9ee7a2`. All **145 non-manifest package
files, 551 decoded payloads and 218 complete normalized archives** are byte
identical. Functional manifest metadata and normalized payload inventories
also agree. Both packages have the same full Git tree and 9,148-leaf source
inventory.

The two manifest byte streams retain distinct native staging provenance,
including 218 differing pre-normalization native archive hashes. The package
ZIPs also retain distinct bytes and hashes. The comparison establishes the
recorded delivered-content agreement across these two separate Linux builds.

The [completed release audit](../../brickwright-release/README.md) binds its
downloaded workflow artifact to public release `466878016`, the exact source
tag, and all four public asset sizes/digests. This comparison reuses that
independently audited package. Public API digests were checked against the
workflow artifact; no public asset is downloaded a second time here.

## Retained records and replay

`build-provenance.json` records exact helper digests, successful workflow/job
identity, source workflow bytes, the separate release-audit identity, commands
and the controlled supplement's evidence binding. The
[three checker controls](checker-controls/README.md) comprise a passing real
predecessor artifact and two deliberately altered inputs. They demonstrate
rejection of an actual full/MIPS module mismatch and a duplicate inventory
row that the older verifier accepted. They are checker evidence, separate
from this current-source qualification.

`retained-receipts.tar.xz` is **585,852 bytes**, SHA-256
`a959b678840d40a0b808db42e1175316c9eebf70f6ee9fa6bc213b236acba17b`.
It retains 17 files: original selected JSON receipts and matrix case inputs,
the pinned workflow, and computed archive/status inventories. Original gzip
wrappers were decompressed without changing their payload bytes. A verified
lossless round trip and each retained file's size/hash are recorded in
`retained-receipts.json`. The compact bundle does not contain all compiler
modules, target executables or full native staging bytes.

Replay the full byte audit against the exact linked Actions artifact:

```sh
python3 -B doc/audit/2026-12-02/runtime-archive-order/verify_artifact.py \
  --repo . \
  --artifact /path/to/ack-wasm-main-4c9ee7a2.zip \
  --output /path/to/audited-main \
  --revision 4c9ee7a2d19df66f12568a034bdc3f3c14e91806 \
  --artifact-sha256 18266504fe1decb81f700dc85b6e091ff7254762972f9d35aa914ca79b78f772 \
  --artifact-bytes 195957982 \
  --artifact-id 15659160158 \
  --workflow-run 46960853697
```

The source-membership, supplemental-membership and release-comparison commands
are retained in `build-provenance.json`, with their original inputs and
outputs. Replaying the direct package comparison requires both independently
audited extracted packages.

This is retained-byte verification of the recorded CI results; it does not
execute new compilers, emulators or browsers. Source-derived fixture/output
membership strengthens receipt validation without establishing independent
language conformance. The 184 unexecuted cells per full matrix host remain
outside the execution claim. Native-tool inventories cannot reconstruct
absent complete staging bytes. Physical hardware, mobile/webviews and
cross-host reproducibility remain separate qualification work.
