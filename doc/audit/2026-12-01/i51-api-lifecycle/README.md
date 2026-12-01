# i51 API lifecycle and serialization review

This bundle records two independently reproduced defects in the one-shot i51 compatibility helper and the narrow repair. The clean baseline is commit `58dc17a134e2d9bd2e8a0bac7abf566d8efb38e4`; its adapter SHA256 is `8956c031c0373753af03dddc6df9abe510506952b046e04222c9452121f31e38`. The repaired adapter SHA256 is `da48a0fdb42aaa0b329700a5c1cb36956b4361d3b524bbcb89d6e2728d02af58`.

## Findings and controls

The one-shot helper waited for its manifest before forwarding cancellation and before snapshotting source bytes and defines. A pre-aborted or mid-load cancelled call therefore waited until the manifest timeout. Caller mutation immediately after a one-shot call also changed the eventual source and define arguments; an initially invalid object-valued define could be replaced with a scalar and incorrectly accepted.

The identical independent boundary driver produces **7/13 passing controls on the baseline, with the six expected failures retained, and 13/13 on the repaired adapter**. The six baseline failures are the one-shot/factory pre-abort and mid-manifest abort cases, the one-shot byte/define snapshot, and invalid-define mutation. The factory signal cases specify the new optional initialization-signal behavior. Other controls verify manifest timeout, closed HTTP responses, concurrent preload disposal, detached manifest metadata, disposed-client behavior, successful independent calls, ordinary facade snapshots, and malformed/accessor/symbol defines.

A request-property getter regression detected in an intermediate snapshot implementation is preserved separately. The final adapter keeps getter failures as structured unsuccessful responses, evaluates each original getter once, and runs no compiler stage for those failures. Define property descriptors and prototypes are preserved so the existing canonical validator remains authoritative.

## Exact scope

Cancellation, timeout, and preload-disposal controls use a real local HTTP server that holds manifest or asset responses; response closure is observed. Source/argument inspection and positive helper lifecycle controls use the explicitly labelled `fake.mjs` capture-stage fixture. **These receipts do not claim ACK compilation, native byte equivalence, or target execution.** The maintained `scripts/test-wasm-i51.py` gate separately compares actual canonical-package results against native artifacts and runs the HTTP controls in Node and each browser.

`maintained-http.json.gz` is supplementary evidence from the maintained held-manifest checker: the two cancellation cases fail before the repair and pass after it; its timeout control passes on both. It records real socket closure and an unchanged package. Its original receipt is preserved without upgrading its source identity claims.

## Reconstruction

`reproduction.json.gz` contains exact driver, private baseline/repaired sources, intermediate source, and fake fixture bytes with their paths and SHA256 hashes. Decode the files under their recorded `.obj` paths from an ACK repository root, verify their hashes, then run its two recorded Node commands. The baseline intentionally exits 1; the repaired run exits 0. No tracked repository source needs to be overwritten. `baseline-13.json.gz` and `final-13.json.gz` retain the complete observations and source hashes; `intermediate-controls.json.gz` preserves the earlier failures and staged repair results. `manifest.json` binds every file in this directory.

## Supplementary maintained checks

`maintained-http-bound.json.gz` adds the isolated before/after HTTP rerun with directly recorded source hashes: the old helper fails the two cancellation cases, while the repair passes all three initialization controls. `browser-http.json.gz` records the same three controls passing in Chromium, Firefox and WebKit (nine observations); these network checks execute no compiler stage.

`actual-compiler-preflight.json.gz` preserves the three-native-oracle preflight and its original aggregate failure. All three native/hosted images and the repaired source/define/accessor/recovery rows pass. Its ad-hoc A/B driver reused the held-response identifiers, so the second HTTP subgroup was nonqualifying; the isolated HTTP rerun above resolves that harness issue. This preflight does not replace the required 114-image/46-control final-package gate.
