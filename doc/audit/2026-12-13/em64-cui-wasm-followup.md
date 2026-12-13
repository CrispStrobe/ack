# CUI public artifact audit completed

**Status: original artifact and retained evidence independently verified.**
The earlier gate-only handoff is closed. [Wasm run 49148698820](https://github.com/CrispStrobe/ack/actions/runs/49148698820)
and job **151190328636** completed successfully at **2026-12-13 20:06:26 UTC**.
The original eleven required exact64 gate observations remain preserved in
`em64-cui-wasm-gates-reports.json.gz`; final run/job API records establish the
broader workflow completion separately.

## Exact source and original download

- Reviewed PR **#361** head: `cac7ad18f6b1cb816b8e531e287c58339168e862`.
- Reviewed and actual hosted Git tree: `dab5bf9163e23246453c7ca1dd099812a7f1a867`.
- Actual hosted checkout: `fc7120ec0c6ca8edbd2b626070f8a9e80c736dec`.
- Independently retained source inventory: **10,922 files**, SHA256
  `7de88d647089f9e2aeea8b2a66acf0eccecaa46fa739efb92b05eb9cc507d548`.
- Original artifact **16694815353**:
  `ack-wasm-targets-fc7120ec0c6ca8edbd2b626070f8a9e80c736dec`.
- Original ZIP: **245,643,004 bytes**, SHA256
  `a5b1adc8cb43ce535a646866dd89034ff0a03086c899195ead594ba377876b42`.

The original length and digest match the GitHub artifact API record. The
artifact binds to the reviewed PR head; its actual checkout commit API object
has the reviewed tree. The main package manifest, native report and build
receipt agree on that checkout and source inventory. The package was selected
from the same build root as the CUI native report, separately from the artifact's
MIPS package. Pinned Emscripten **4.0.23**, manifest bytes and every required
public interpreter/worker asset were checked against their recorded hashes.

## Observed execution results

The hosted native report passes **804 checks/images** and defines **792 runtime
contracts**. Every source, compact input and image agrees with both `long32`
and `long64` in the existing `em64-cui-native-reports.tar.xz` bundle; all 792
expectations agree. That original bundle remains **1,646,232 bytes**, SHA256
`046010f2cea2986028989a5596f77bdeffb05496604a6a3fafdd120b84441f64`.

| Engine | Executed EM22/44 cases | Explicit EM24 refusals | Controls | Original core results validated |
| --- | ---: | ---: | ---: | ---: |
| Node 22.16.0 | 517 | 275 | 4 | 279 |
| Chromium 151.0.7922.34 | 517 | 275 | 4 | 279 |
| Firefox 153.0 | 517 | 275 | 4 | 279 |
| WebKit 26.5 | 517 | 275 | 4 | 279 |

These are observed artifact counts: **3,168 case outcomes**, comprising
**2,068 executions** and **1,100 explicit EM24 refusals**. Browser observations
verify the public worker endpoint, responsive main-thread timer, no page errors
or external requests, and pinned Playwright **1.62.0**. Each engine passes all
four wrong-result/core-integrity/fresh-state controls. Image identities, exit
statuses, output bytes and diagnostics were checked independently against the
native expectations and original per-engine raw reports.

## Core validation and safe retention

Before transformation, the original verifier checks **1,116 core results**
(279 per engine): register/header consistency, exact length, image text identity
and required fatal-trap shape. Their duplicate occurrences in host and raw
reports account for **2,232 embedded payloads**.

The retention step removes those embedded payloads and omits **269 standalone
core files** elsewhere in the original ZIP. It retains each omitted payload's
byte length and SHA256, plus every original/transformed report identity. The
core bodies and temporary download references are not publication artifacts.
The complete ZIP central-directory inventory is retained separately. The original
ZIP was removed after both original and retained verification passed; no
unredacted report files were extracted. The cleanup receipt records its verified
identity and removal.

Ten result/package/receipt JSON files are retained; seven host/raw reports are
derived copies after core removal. Native fixtures are reused from the verified
existing bundle; runner inputs and compiler/Wasm binaries are not duplicated.
The safe reports bundle `em64-cui-wasm-reports.tar.xz` is **164,820 bytes**,
SHA256 `ea07a1b6cec48bd24e314cc15e703c3beedb521dea1961380f43699bb3889ba0`.

All three prepared helpers executed **unchanged** and passed:
`em64-cui-wasm-verify-original.py`, `em64-cui-wasm-retain.py`, and
`em64-cui-wasm-verify-retained.py`. The final independent offline verifier checks
the retained files, shared fixture identities, every engine result and explicit
omission provenance. It does not revalidate core bodies after their removal.

## Retained records

- `em64-cui-wasm.json`: completed source, workflow and observed-result summary.
- `em64-cui-wasm-artifact.json`, `em64-cui-wasm-checkout.json`,
  `em64-cui-wasm-final-run.json`, `em64-cui-wasm-final-jobs.json`: original API records.
- `em64-cui-wasm-artifact-audit.json.gz`: original ZIP/per-case validation.
- `em64-cui-wasm-retention.json.gz`: exact transformation and omission receipts.
- `em64-cui-wasm-zip-inventory.json.gz`: original ZIP central-directory inventory.
- `em64-cui-wasm-reports.tar.xz`: the ten safe retained JSON reports.
- `em64-cui-wasm-retained-verification.json`: completed offline verification.
- `em64-cui-wasm-cleanup.json`: verified original-ZIP removal after both audits.
- `em64-cui-wasm-publication-manifest.json`: exact publication filenames,
  lengths and SHA256 hashes, after scans for core payloads and signed URLs.

This completes the original CUI public-artifact follow-up. CIU and subsequent
compiler changes require their own source-bound qualification; this result does
not extend public EM24 admission or qualify a later SDK release candidate.
