# PR 121 original-source artifact audit

This audit verifies retained bytes from the completed [WASM run 46922891549](https://github.com/CrispStrobe/ack/actions/runs/46922891549), source `7dffb7982ff64109c60263814eb150064f5acef4`. It is not a new compiler/browser execution and does not qualify subsequent main or CI edits.

## Artifact identity

- [Artifact 15634637712](https://github.com/CrispStrobe/ack/actions/runs/46922891549/artifacts/15634637712), `ack-wasm-targets-7dffb7982ff64109c60263814eb150064f5acef4`.
- Outer archive: 196,027,997 bytes; SHA-256 `99b748514377fe0ce2a8c5e8e8929ea27d9dd24c8e341892438bf29eecc66a90`.
- All 33,471 outer ZIP entries and both inner ZIP CRCs pass.
- Full package: 13,694,983 bytes; SHA-256 `237b1bfcca1c9c1551164d30dc596c7a2cedddbafab19464bd71b80c6ce51dc6`.
- Isolated MIPS package: 1,714,774 bytes; SHA-256 `78b8fc711ea024a084bc8e36ecd34084a50ef46751e3147532ac59d508fc8214`.

The saved `github-snapshot.json` records actual job outcomes. Full WASM completed successfully with all 68 actual steps; Linux completed all 72 actual steps; numerical and both consumer jobs passed. macOS and Windows jobs were skipped. PR-event skips are same-repository push-run deduplication.

## Independent checks

- Both package manifests and build receipts identify clean source `7dffb798`.
- Independently read all 9,144 pinned Git blobs, modes and symlink targets; reconstructed inventory SHA-256 `a2fc3e15bcddfa486f4150cc08a080feb8499b2194e48683e6e0bdc070179725` matches both manifests.
- Verified all 146 full-package and 58 MIPS-package entries against nested ZIPs, retained extracted package bytes and receipt hashes.
- Decoded and rehashed all 550 full-package and 102 MIPS payloads; parsed all 218 full-package and 10 MIPS archives, including canonical metadata, exact bounds and zero odd-member padding.
- Rehashed 4,200 matrix artifact references and compared 2,396 actual hosted/native executable byte pairs, including the independent 28-pair MIPS matrix. Checked compile stage exits and recorded runtime output/termination expectations. Each full host records 592 comparisons, 408 successful executions and 184 explicitly unexecuted cells.
- Compared all 2,460 original/regenerated EM member payloads and all 34 original/regenerated/raw/staged/package archive sets. Exact member names/order/contents and padding match. All 2,528 recipes are present in both scheduled and executed command logs; retained log hashes match.
- Scanned 91 runtime/host qualification JSONs at top level; 63 have `status: passed`, 22 have `passed: true`, and eight contain neither top-level field. Some reports have both fields, so these counts are not additive.

## Independent full/subset build comparison

The full and isolated MIPS packages were built in different native staging directories during the same Linux CI job. All **102 common decoded payloads**, including **10 Linux MIPS archives**, and all **17 common WASM modules** match byte for byte.

The archives whose discovery order is fixed by this PR include:

| Payload | Bytes | SHA-256 |
| --- | ---: | --- |
| `linuxmips/libem.a` | 9,480 | `5c9ea4e3c2083187808ed9a2cba91c5a23f65e6900af7e58801437a1f6093045` |
| `linuxmips/libsys.a` | 14,604 | `4df23f4500e7219a50937501ffae6119c825ccd783da3c2e821ad9afefb2cfa3` |

No mismatch was found in that scope. This is not a cross-host or whole-package reproducibility claim. All 34 raw regenerated EM archives differ due to metadata as expected; independently normalized archive bytes match the original package exactly.

## Replay

Download the exact artifact above, retain this verifier and use an ACK checkout containing source `7dffb798`:

```sh
python3 verify_artifact.py \
  --repo /path/to/ack \
  --artifact /path/to/ack-pr121-7dffb798.zip \
  --output /path/to/replayed-audit
```

The verifier writes `summary.json`, selected original JSON receipts in `raw/`, and the verified full distribution in `package/`. It does not modify the repository or invoke compilation.

This evidence commit retains the compact audit, original workflow metadata,
archive inventories, qualification-status inventory and verifier. Replaying
the complete byte audit requires the exact linked Actions artifact; the large
ZIP and its extracted compiler distribution are not included in this commit.
The separately recorded `local-package-smoke.json` and `package-smoke.log`
describe fresh Node/CPU-emulator executions of that original package, rather
than replay of the archived execution receipts.

## Limits

Matrix expected outputs are checked against retained receipts; fixture semantics are not independently rerun. Native staging tool hashes and protected input inventories remain recorded evidence; this archive does not retain every original native staging byte. Other runtime reports receive top-level status inspection only. PC86 observes the terminal boot loop and then stops the emulator, without a guest exit status. Mobile/webview execution and cross-host/full-package reproducibility remain unqualified. Subsequent source changes need their own qualification.
