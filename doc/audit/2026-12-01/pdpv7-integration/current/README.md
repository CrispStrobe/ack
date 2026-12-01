# Current WASM package after PDPV7 integration

The full package was rebuilt from clean `35bbd33c26fc5123370a0db77d47266d4d37d9b1`, Git tree `602c0ecb8c5d000026444091c8d60f24ba2db0bf`. It contains all 146 package files for 23 maintained targets and 148 language/target pairs. The ZIP is 11,468,483 bytes, SHA-256 `95a8bf0c2d46c4c1ed98ad16505d561a9063a141f5fb184b14025a68f3151fe5`.

## Integration and fresh checks

PR #97 changed exactly `plat/pdpv7/libsys/signal.s` and its new `tests/wasm/pdpv7/signal-errors.c` regression. Both incoming blobs were adopted without modification on top of the qualified code-memory implementation and MIPS continuation.

| Current-source check | Result |
| --- | --- |
| Full package build | Passed; clean source and complete manifest/build receipts retained |
| PDPV7 advertised matrix | 24/24 native compilations, 24/24 Node compilations, 24/24 byte comparisons |
| Signal-error fixture, O0/O1 | Two native and two Node compilations; both output pairs byte-identical |
| V7 execution | Not run: 24 matrix cells per host and four signal-fixture artifacts are explicitly unexecuted |
| Prospective PR #93 merge | Git tree exactly matches the current package source tree |

A qualified V7 guest environment was unavailable. The unrelated local apout stub cannot implement the required signal behavior and was not used. PR #97's reported V7 execution remains separately attributed to its author; these local results establish compiler/package integration and byte parity.

## Content comparison and reproducibility limit

All compiler/runner modules and other package files match the preceding `338200d4` package except the filesystem bundle and manifest. The PDPV7 system archive contains the intended signal repair. All i51 payloads remain byte-identical to their freshly qualified predecessors.

The strict expectation that every other embedded payload would be byte-identical did **not** pass. Thirty EM-model archives also differ. Independent parsing accounts for their differences as generated temporary source filenames in final EM source-message records and ignored archive-alignment padding. These are separate from archive-header metadata normalization. The original strict failure and detailed member comparisons are retained; whole-package byte reproducibility is not claimed. See the independent audit for exact counts, record semantics, source references and the signal object/index proof.

## Preserved qualification boundaries

The prior complete code-memory package at `338200d4` passed 87 native/WASM assembly controls, 120 native/Node comparisons and 120 executions per host on all five affected 8051 targets, 317 positive native-suite executions, 21 explicit capacity exclusions and two existing skips. It also passed 45 memory boundaries plus five startup contracts, 40 interrupt controls, 18 Pascal output cases, 104 compact profiles and 12 MIPS generation controls. Those receipts retain their original source identity; this content audit records which exact components are reused.

Those files are preserved under `doc/audit/2026-12-01/code-memory-reconciliation/current/` in checkpoint `b592b200`. The older full 592-cell native/Node matrix remains bound to pre-#96 source `c8d8746c`, with 408 checked executions and 184 explicit unexecuted cells per host, under `doc/audit/2026-12-01/main-reconciliation/current/` (checkpoint `29ab41a0`).

## Integration and CI state

PR #68 merged externally at 14:30:41 UTC as `919090f403c49f2df89ef40c3eafe16fbccf7ced`; its tree exactly matches reviewed head `ef523b07`. PR #93 is open at `35bbd33c`, now based on that main. Its prospective merge tree equals the package source tree. Default remains `92e02dc9` in the archived observation.

The closing snapshot observed refs at 14:52:17 UTC and jobs through 14:53:52 UTC on 1 December 2026. PR #93 has ten actual jobs: two running and eight queued, with four intentional duplicate-event skips. Main has six instantiated actual jobs (one running, five queued) plus an applicable Windows release build waiting for its source dependency. Former #68 has one passed Linux job, one dependency-setup failure, two running and six queued jobs. The previously missing same-head PR cuf64 run is now present.

The failed cuf64 push job stopped during Ubuntu APT downloads (HTTP 503/transport errors), before ACK build or tests. Its same-source PR job passed dependencies. One bounded retry was accepted at 14:55:46 UTC; its outcome is not claimed. The original failure and full log remain in the evidence archive. See `final-ci-snapshot.md`, `final-ci-snapshot.json`, and `dependency-retry.json` for exact job identities, observations and limitations.

Current applicable CI, full browser qualification and post-merge gates remain mandatory before the remaining merge/default alignment. This evidence branch is archival, not a merge candidate. The existing hourly delivery automation is retained; source and qualification states must be read freshly before any merge or ref update.
