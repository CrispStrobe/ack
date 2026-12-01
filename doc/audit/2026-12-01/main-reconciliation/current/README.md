# Combined main/WASM/MIPS reconciliation checkpoint

This evidence-only checkpoint preserves the package built from clean ACK commit `c8d8746cdd82163e4365132f6030e19a713abe2d` (Git tree `fa56f2b03dc1842f940e053052edb53ed9323dc2`). The implementation is in PR #68 at `cef738d19d1633d6d1c8f57536bf3c528af22afe` and its MIPS continuation PR #93 at `c8d8746cdd82163e4365132f6030e19a713abe2d`. This branch is archival evidence; it is not an implementation merge candidate.

## Files

- `ack-wasm.zip`: complete 146-file combined package, SHA-256 `d56708a7791121d4ddb97a1a6633d926ff4e73790e07c6f437eb2743cf2bb4e1`.
- `manifest.json` and `build-receipt.json`: source identity, build inputs, file inventories, and build evidence.
- `native-reconciliation-evidence.tar.xz`: original failed small-board native runs, successful final runs, targeted checks, logs, receipts, and staging identities.
- `initial-ci-snapshot.json`: remote CI state at the earlier audit; it is historical, not a live check.
- `summary.json`: counts, source boundaries, and artifact hashes.

## Qualification boundaries

The full combined package was built successfully with Emscripten 4.0.23. The native/Node target matrix was still running when this checkpoint was recorded. Fresh current-head browser qualification and all required remote CI remain mandatory before merging; old green runs retain their own source identities.

The native archive records 45 memory boundary cases plus five startup contracts, 40 interrupt checks, 18 Pascal output checks, and 104 compact profile checks on reconciled source `8e1014df`. At clean `cef738d1`, the final five-board native suites have 305 positive executions, 33 declared capacity exclusions, and two skips. The earlier failed `newdispose` receipts are retained. The capacity classifier fix recognizes only the declared Pascal heap diagnostic and does not count it as a pass.

The combined source adds the already reviewed MIPS continuation to that implementation. The source difference from final PR #68 is exactly its 17 MIPS continuation/evidence paths; the other 9,067 leaf entries agree. No separate 8051 assembler/Pascal work from other sessions was taken over.

See `doc/WASM-MAIN-RECONCILIATION-2026-12-01.md` and `PLAN.md` in the implementation commit for the conflict resolutions and acceptance gates.
