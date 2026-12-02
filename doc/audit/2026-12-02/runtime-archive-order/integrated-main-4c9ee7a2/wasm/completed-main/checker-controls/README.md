# Supplemental checker controls

These are checker controls, **not qualification of current source `4c9ee7a2`**.
The real positive input is the already audited predecessor artifact
`15646048082`, from run `46946428844` at
`d2da1324bdf929dd35e86f4195ad20beeaf6c145`.

All three controls passed:

| Input | Existing full verifier | Supplemental checker |
| --- | --- | --- |
| Exact real predecessor artifact and original summary | Previously passed its separate complete audit | Passes |
| Isolated MIPS `stage-cem.wasm` has one changed byte; nested manifest, receipt, retained package copy and outer ZIP hashes are repaired | Passes while recording `stage-cem.wasm` in `differentWasmModules` | Rejects the actual full/MIPS module-byte difference |
| Isolated MIPS manifest has a duplicate `filesystemInventory` row; nested manifest, receipt and outer ZIP hashes are repaired | Passes because its inventory map collapses the duplicate row | Rejects the duplicate inventory path |

`checker-controls.json` binds all inputs, exact helper versions, retained
results and rejection reasons. The two retained `*-old-verifier-summary.json`
files describe deliberately altered synthetic artifacts. Their run and
artifact IDs are control-only placeholders `1`, and their repaired expected
digests were supplied locally; they are not GitHub API identities or real
workflow results. Those old-verifier passes demonstrate the concrete gaps
addressed by the supplemental checker.

The mutation builder is `../check-supplement-controls.py`. It invokes only
retained-byte audit helpers, with a separate scratch output for the large
synthetic ZIPs and extracted packages. It does not invoke compilers, emulators,
or browsers. The real input and both altered artifacts are distinct from the
separate original-main artifact.

Replay from the repository root with the exact downloaded predecessor ZIP:

```sh
python3 -B doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/wasm/completed-main/check-supplement-controls.py \
  --repo "$PWD" \
  --artifact /path/to/ack-wasm-d2da1324.zip \
  --summary doc/audit/2026-12-02/runtime-archive-order/integrated-main-d2da1324/wasm/summary.json \
  --scratch /path/to/isolated-control-scratch \
  --output /path/to/control-reports
```
