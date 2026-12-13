# CUI Wasm artifact audit follow-up

## Completed scope and current limit

All eleven exact64 public Node/browser steps in [Wasm run 49148698820](https://github.com/CrispStrobe/ack/actions/runs/49148698820), job **151190328636**, reported `completed/success`. The new CUI step completed at **2026-12-13 19:12:15 UTC**; the final relevant step completed at **19:15:42 UTC**. The first all-gates-passed snapshot was captured at **19:16:00.581 UTC**.

The latest retained snapshot is **2026-12-13 19:29:50.511 UTC**: the broader job was still in progress at step 72, “Compare every advertised language and target in Node and three browsers,” with no failed steps. Monitoring stopped after the required gates were accepted. The CI run was not cancelled. No claim of full workflow completion or independent Wasm per-case artifact validation is made here.

Reviewed PR **#361** head: `cac7ad18f6b1cb816b8e531e287c58339168e862`.

Reviewed Git tree: `dab5bf9163e23246453c7ca1dd099812a7f1a867`.

The raw run and job API payloads bind the successful steps to that head. `em64-cui-wasm-gates-reports.json.gz` retains those payloads and the reviewed Git commit object. `em64-cui-wasm-source-inventory.json.gz` independently records 10,922 reviewed source files with canonical source inventory SHA256 `7de88d647089f9e2aeea8b2a66acf0eccecaa46fa739efb92b05eb9cc507d548`. The actual hosted checkout revision/tree and package source inventory still require comparison with the artifact.

## Artifact and inputs to retrieve

Use read-only GitHub Actions API requests for run `49148698820` and its `/jobs?per_page=100` and `/artifacts?per_page=100` endpoints. Preserve the final run/job payloads and original artifact API record, including ID, name, size, digest and `workflow_run` source identity. The expected artifact name is `ack-wasm-targets-${github.sha}`; select it by the verified run/source metadata, not by an assumed synthetic PR-merge SHA.

The expected main-package paths, relative to the artifact's build-root prefix, are:

- `em64-cui-native/qualification.json`, with its source/compact/image fixtures.
- `em64-cui-hosts/chromium/qualification.json`, `node-raw.json`, `chromium-raw.json`, and `runner-cases.json`.
- `em64-cui-hosts/firefox/qualification.json`, `firefox-raw.json`, and `runner-cases.json`.
- `em64-cui-hosts/webkit/qualification.json`, `webkit-raw.json`, and `runner-cases.json`.
- `package/manifest.json`, `build-receipt.json`, and the runner module/Wasm assets named by that manifest.

The artifact also contains a separate MIPS-only package. Bind the manifest to the same parent build root as `em64-cui-native`; do not select a generic manifest suffix.

Reuse `em64-cui-native-reports.tar.xz` from this audit directory: **1,646,232 bytes**, SHA256 **`046010f2cea2986028989a5596f77bdeffb05496604a6a3fafdd120b84441f64`**. It already retains all 804 source/compact/image fixture sets for both native ABIs. The Wasm audit must first prove fixture/expectation equality before relying on this shared bundle.

## Pending checks

1. Download the original ZIP transiently and verify its byte length and SHA256 against the original artifact API record. Retain the record and a full ZIP central-directory inventory. Do not retain temporary signed download URLs or file-service tokens in published evidence.
2. Read the main package source revision; fetch its raw Git commit API object. Verify its tree is the reviewed tree, its source inventory hash/file count match the reviewed inventory, and native/package/build-receipt source identities agree. Verify the manifest and runner asset bytes against their recorded hashes.
3. Independently validate the original native report and all Node, Chromium, Firefox and WebKit case outcomes, expected outputs, diagnostics, source/image identities, controls and browser observations. Treat EM24 as an explicit API refusal. Counts of 804 native fixtures, 792 replay cases, 517 executed EM22/44 cases and 275 EM24 refusals per engine are the **expected harness contract**, not observed artifact counts in this delivery.
4. Check every original returned core payload before redaction: header/register consistency, input-image text identity, exact length and fatal trap shape. The prepared scripts expect 279 core results per engine and 2,232 duplicate embedded core occurrences across host/raw reports; these are unverified expectations until the original artifact audit passes.
5. Retain only the ten necessary result/package/receipt JSON files after safe transformation. Remove every standalone core dump and every embedded core payload, including `filesHex["int.core"]`; preserve unrelated output values. Record each omitted payload's byte length and SHA256, plus original and retained report hashes. Redacted reports are derived copies, not byte-identical originals. Reuse the native fixture bundle instead of duplicating fixtures, base64 runner inputs or compiler/Wasm binaries.
6. Run the independent retained-evidence verifier, scan every publication candidate for core bytes and signed download URLs, and publish a fresh manifest of exact filenames, lengths and SHA256 values. Record broader workflow completion separately from the already completed eleven-step gate.

## Prepared helpers

`em64-cui-wasm-verify-original.py`, `em64-cui-wasm-retain.py`, and `em64-cui-wasm-verify-retained.py` were reviewed and syntax checked. **They have not been executed against the original CI artifact.** Their assertions and expected counts must be reconciled with the actual retained data before recording an artifact-audit pass.

Example sequence after obtaining the raw artifact and checkout API records (replace paths and the numeric artifact ID):

```sh
python3 em64-cui-wasm-verify-original.py \
  --archive /path/to/transient/original-artifact.zip \
  --artifact-metadata em64-cui-wasm-artifact.json \
  --artifact-id ARTIFACT_ID \
  --checkout-commit-metadata em64-cui-wasm-checkout.json \
  --source-inventory em64-cui-wasm-source-inventory.json.gz \
  --native-bundle em64-cui-native-reports.tar.xz \
  --output /path/to/transient/original-audit.json
python3 em64-cui-wasm-retain.py \
  --archive /path/to/transient/original-artifact.zip \
  --audit /path/to/transient/original-audit.json \
  --output /path/to/fresh-safe-output
python3 em64-cui-wasm-verify-retained.py \
  --directory /path/to/fresh-safe-output \
  --native-bundle /path/to/em64-cui-native-reports.tar.xz \
  --output /path/to/fresh-safe-output/em64-cui-wasm-retained-verification.json
```

The retention helper writes `em64-cui-wasm-artifact-audit.json.gz`, `em64-cui-wasm-reports.tar.xz`, `em64-cui-wasm-zip-inventory.json.gz`, and `em64-cui-wasm-retention.json.gz` with explicit compressed/uncompressed audit hashes and report transformation receipts. Original ZIPs, unredacted host reports and download-tool responses stay transient. After the follow-up passes, update `em64-cui-wasm.json` and the documentation to name the observed artifact and per-engine results.
