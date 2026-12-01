# Combined main/WASM/MIPS reconciliation checkpoint

This evidence-only checkpoint preserves the package built from clean ACK commit `c8d8746cdd82163e4365132f6030e19a713abe2d` (Git tree `fa56f2b03dc1842f940e053052edb53ed9323dc2`). The implementation is in PR #68 at `cef738d19d1633d6d1c8f57536bf3c528af22afe` and its MIPS continuation PR #93 at `c8d8746cdd82163e4365132f6030e19a713abe2d`. This branch is archival evidence; it is not an implementation merge candidate.

## Concurrent integration boundary

After this package was built, PR #96 merged independently into main at `f3c8709f`. Its code-memory changes are outside this package qualification and require reconciliation plus fresh checks. Another session advanced PR #68 to `6e2c31b4`, whose tree exactly matches the tested `cef738d1` tree; that history is preserved. These events do not change the recorded source identity of this passing package.

## Files

- `ack-wasm.zip`: complete 146-file combined package, SHA-256 `d56708a7791121d4ddb97a1a6633d926ff4e73790e07c6f437eb2743cf2bb4e1`.
- `manifest.json` and `build-receipt.json`: source identity, build inputs, file inventories, and build evidence.
- `native-reconciliation-evidence.tar.xz`: original failed small-board native runs, successful final runs, targeted checks, logs, receipts, and staging identities.
- `initial-ci-snapshot.json`: remote CI state at the earlier audit; it is historical, not a live check.
- `summary.json`: counts, source boundaries, and artifact hashes.
- `combined-support-evidence.tar.xz`: combined-build log, assembly controls, and MIPS repeatability raw evidence.
- `i51-output-qualification.json` and `mips-repeatability-qualification.json`: browsable combined-source receipts.
- `independent-artifact-audit.md`: independent source/package/native evidence verification, with its observation time.
- `continuation-diff.json`: exact file identities between final PR #68 and its MIPS continuation.
- `latest-ci-snapshot.json`: latest archived CI observation, retaining actual job and deliberate-skip distinctions.

## Qualification boundaries

The full combined package was built successfully with Emscripten 4.0.23. The complete native/Node target matrix passed: 592 compilations per host, all 592 hosted/native byte comparisons, 408 checked executions per host, and 184 explicitly unexecuted cells per host. Its raw files are retained in `combined-matrix-evidence.tar.xz` and its browsable receipt is `matrix-qualification.json`. Fresh current-head browser qualification and all required remote CI remain mandatory before merging; old green runs retain their own source identities.

The native archive records 45 memory boundary cases plus five startup contracts, 40 interrupt checks, 18 Pascal output checks, and 104 compact profile checks on reconciled source `8e1014df`. At clean `cef738d1`, the final five-board native suites have 305 positive executions, 33 declared capacity exclusions, and two skips. The earlier failed `newdispose` receipts are retained. The capacity classifier fix recognizes only the declared Pascal heap diagnostic and does not count it as a pass.

The combined source adds the already reviewed MIPS continuation to that implementation. The source difference from final PR #68 is exactly 17 paths; the other 9,067 leaf entries agree. Fourteen dedicated MIPS implementation/evidence paths retain their original bytes; the two workflows and PLAN combine the MIPS changes with the later reconciliation. The original source-bound receipts are retained with their original identities. No separate 8051 assembler/Pascal work from other sessions was taken over.

The combined assembly gate passes all 75 controls: 72 positive native/WASM comparisons and three malformed-input rejections. MIPS table repeatability passes 12/12. The independent audit verifies 542 embedded payloads. Of those, 218 `.a` files intentionally have normalized archive metadata, so their package and native hashes differ; the declared hashes and normalization records verify.

See `doc/WASM-MAIN-RECONCILIATION-2026-12-01.md` and `PLAN.md` in the implementation commit for the conflict resolutions and acceptance gates.
