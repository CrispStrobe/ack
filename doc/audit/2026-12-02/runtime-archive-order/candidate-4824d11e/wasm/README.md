# Combined-source WASM package qualification

Source `4824d11ee55cde078fabeabac2f33cccf014ff18` passed all 69 actual steps of
[WASM run 46932513879](https://github.com/CrispStrobe/ack/actions/runs/46932513879),
[job 143644976952](https://github.com/CrispStrobe/ack/actions/runs/46932513879/job/143644976952).
The independently downloaded package passed the retained-byte audit and a
fresh local compiler/emulator smoke run. These results qualify this candidate;
integration and any later source revision retain separate identities.

## Identity and scope

| Item | Result |
| --- | --- |
| [Actions artifact 15638330457](https://github.com/CrispStrobe/ack/actions/runs/46932513879/artifacts/15638330457) | 195,929,521 bytes; SHA-256 `f1a40da0bf91e6aa624aa3cac0d934ed7c3ab14e08a535e832df8d5c107d1d40` |
| Git source inventory | 9,147 files; SHA-256 `f971ca0e9b0e0173fcc0855fc3ea2e767251dfa446ebd0113b4996bf60869773` |
| Full package ZIP | 13,682,771 bytes; SHA-256 `eb5af890154db691112522d7cdc5595662b092d7629040f92b264f2d68365462` |
| Full package manifest | SHA-256 `bb9bfe3b374a33afa98ff7235668907c37a88b6dcb7fbea44fe15d8ee8f881fb` |
| Full package inventory | 146 files, 551 decoded payloads, 218 archives, 61 WASM modules |
| Isolated MIPS package | 58 files, 103 payloads, 10 archives, 17 WASM modules |
| Full / isolated MIPS comparison | All 103 common payloads and 17 common WASM modules byte-identical |

All 33,471 outer ZIP entries passed CRC and uniqueness checks. Every package
file and decoded payload was rehashed against its manifest, and every archive
was parsed with exact bounds, canonical metadata and zero odd-member padding.
Compared with the predecessor's 550/102 payload counts, the combined source
adds `/ack/share/ack/ego/i51.descr` from the incorporated PR #119.

The audit rehashed 4,200 matrix artifact references and directly compared
2,396 retained hosted/native executable pairs. Each full Node/Chromium/Firefox/
WebKit matrix records 592 byte matches, 408 checked executions and 184
explicitly unexecuted cells. The isolated MIPS matrix records 28 byte matches
and 28 checked executions per host. These are archived execution receipts,
not new browser executions during this audit.

All 2,460 original/regenerated EM member payloads and 34 complete archive
sets passed exact member-name, order, content and padding checks. All 2,528
recipes occur in both scheduled and executed logs. Raw archive metadata
differs as expected; independently normalized original/regenerated/staged/
packaged archive bytes match. The full/MIPS comparison covers separate builds
within one Linux job, not cross-host or whole-package reproducibility.

## Fresh local execution

`package-smoke.json`, `package-smoke.log` and `runner-build.json` record a new
run of `tests/wasm/brickwright-package.mjs` against the audited extracted
package, with Node v24.22.3 and the ACK runner built against clean pinned
`emu8051-stc` source `df59238dbd557083b1270a1f8d615099431b722a`:

- Four CP/M language programs compiled and executed with checked output.
- Ten C programs executed across the five 8051 targets at `-O0` and `-O1`.
- Both MINIX68K `execn`/`execnl` controls linked at `-O0` and `-O1`.

MINIX checks are link-only. CPU-emulator execution does not claim physical
hardware qualification. CI's Node version and browser runs remain recorded
in their own workflow receipts.

## Retained evidence and replay

`summary.json` is the independent audit result. The workflow, artifact and
download JSONs preserve the remote identity and actual step outcomes.
`retained-receipts.tar.xz` contains the original JSON package manifests/build
receipts, matrices, archive inventories, EM regeneration summary and status
inventory selected by the verifier. Its size and SHA-256 are recorded in
`retained-receipts.json`. The bundle does not contain all compiler or target
executable bytes; full byte-audit replay requires the exact linked Actions
artifact.

From the ACK repository root, with that artifact downloaded:

```sh
python3 -B doc/audit/2026-12-02/runtime-archive-order/verify_artifact.py \
  --repo . \
  --artifact /path/to/ack-wasm-4824d11e.zip \
  --output /path/to/replayed-candidate-audit \
  --revision 4824d11ee55cde078fabeabac2f33cccf014ff18 \
  --artifact-sha256 f1a40da0bf91e6aa624aa3cac0d934ed7c3ab14e08a535e832df8d5c107d1d40 \
  --artifact-bytes 195929521 \
  --artifact-id 15638330457 \
  --workflow-run 46932513879
```

The verifier writes `summary.json`, selected original receipts under `raw/`
and the verified full compiler distribution under `package/`. It does not
compile or execute programs. Its checks do not independently establish all
fixture semantics or language conformance; other runtime receipts receive
top-level status inspection only. The 184 unexecuted cells per full host,
mobile/webview coverage and cross-host reproducibility remain outside this
qualification.
